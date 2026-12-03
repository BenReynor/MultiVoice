"""Portable voice packs with bounded, validated ZIP contents."""

import copy
import json
import math
import zlib
import ntpath
import os
import uuid
import zipfile
from pathlib import PurePosixPath

import perfiles
import soundboard

LIMIT = 50 * 1024 * 1024


def _safe_path(name):
    return (
        isinstance(name, str)
        and name
        and "\\" not in name
        and not name.startswith("/")
        and not ntpath.splitdrive(name)[0]
        and all(p not in ("", ".", "..") for p in name.split("/"))
    )


def _name(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 10000:
        raise ValueError("Invalid name or text")
    return value


def _validate(data, files):
    if (
        not isinstance(data, dict)
        or data.keys() != {"version", "profiles", "phrases", "dictionary", "sounds"}
        or data["version"] != 1
    ):
        raise ValueError("Invalid pack manifest")
    profiles, phrases, dictionary, sounds = (data[k] for k in ("profiles", "phrases", "dictionary", "sounds"))
    if (
        not isinstance(profiles, dict)
        or not isinstance(phrases, dict)
        or not isinstance(dictionary, list)
        or not isinstance(sounds, list)
    ):
        raise ValueError("Invalid pack contents")
    for name, profile in profiles.items():
        _name(name)
        if not isinstance(profile, dict) or set(profile) - {
            "engine",
            "voice",
            "rate",
            "pitch",
            "volume",
            "metal",
            "efectos",
            "push_to_talk_key",
        }:
            raise ValueError("Invalid profile")
        if not isinstance(profile.get("engine"), str) or not isinstance(profile.get("voice"), str):
            raise ValueError("Invalid profile")
        if any("/" in profile[k] or "\\" in profile[k] for k in ("engine", "voice")):
            raise ValueError("Profile contains a path")
        for key in ("rate", "pitch", "volume", "metal"):
            if (
                not isinstance(profile.get(key), (int, float))
                or isinstance(profile[key], bool)
                or not math.isfinite(profile[key])
            ):
                raise ValueError("Invalid profile")
        if "efectos" in profile and (
            not isinstance(profile["efectos"], list)
            or any(
                not isinstance(e, dict)
                or set(e) != {"id", "intensidad"}
                or not isinstance(e["id"], str)
                or not isinstance(e["intensidad"], (int, float))
                or not math.isfinite(e["intensidad"])
                for e in profile["efectos"]
            )
        ):
            raise ValueError("Invalid effects")
        if "push_to_talk_key" in profile and not isinstance(profile["push_to_talk_key"], str):
            raise ValueError("Invalid profile")
    for category, entries in phrases.items():
        _name(category)
        if not isinstance(entries, list):
            raise ValueError("Invalid phrases")
        for entry in entries:
            if (
                not isinstance(entry, dict)
                or set(entry) != {"text", "profile"}
                or not isinstance(entry["profile"], str)
            ):
                raise ValueError("Invalid phrase")
            _name(entry["text"])
    for rule in dictionary:
        if (
            not isinstance(rule, dict)
            or set(rule) != {"text", "say", "whole"}
            or not isinstance(rule["say"], str)
            or not isinstance(rule["whole"], bool)
        ):
            raise ValueError("Invalid dictionary rule")
        _name(rule["text"])
    used = set()
    for sound in sounds:
        if not isinstance(sound, dict) or set(sound) != {"name", "file"}:
            raise ValueError("Invalid sound")
        _name(sound["name"])
        path = sound["file"]
        if (
            not isinstance(path, str)
            or not _safe_path(path)
            or not path.startswith("sounds/")
            or len(PurePosixPath(path).parts) != 2
            or not path.lower().endswith(".wav")
            or path not in files
            or path in used
        ):
            raise ValueError("Invalid sound file")
        used.add(path)
    if set(files) != used | {"pack.json"}:
        raise ValueError("Unexpected files")
    return data


def export_pack(path, cfg, selected, sound_dir, include_sounds=False):
    profiles = {n: perfiles.normalizar(cfg["profiles"][n]) for n in selected if n in cfg.get("profiles", {})}
    phrases = {
        str(cat): [{"text": str(f["text"]), "profile": str(f.get("profile", ""))} for f in entries]
        for cat, entries in cfg.get("phrases", {}).items()
    }
    rules = [
        {"text": str(r["text"]), "say": str(r["say"]), "whole": bool(r["whole"])}
        for r in cfg.get("pronunciacion", {}).get("rules", [])
    ]
    data = {"version": 1, "profiles": profiles, "phrases": phrases, "dictionary": rules, "sounds": []}
    files = {}
    if include_sounds:
        for index, sound in enumerate(cfg.get("soundboard", [])):
            source = soundboard.ruta_sonido(sound_dir, sound)
            if not source or not os.path.isfile(source) or os.path.islink(source):
                raise ValueError("Missing or unsafe sound file")
            if os.path.getsize(source) > LIMIT:
                raise ValueError("Pack exceeds 50 MB")
            with open(source, "rb") as f:
                content = f.read(LIMIT + 1)
            name = f"sounds/{index}.wav"
            files[name] = content
            data["sounds"].append({"name": sound["name"], "file": name})
    manifest = json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")
    files["pack.json"] = manifest
    _validate(data, files)
    if sum(map(len, files.values())) > LIMIT:
        raise ValueError("Pack exceeds 50 MB")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    if os.path.getsize(path) > LIMIT:
        os.remove(path)
        raise ValueError("Pack exceeds 50 MB")


def read_pack(path):
    try:
        if os.path.getsize(path) > LIMIT:
            raise ValueError("Pack exceeds 50 MB")
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            names = [i.filename for i in infos]
            if (
                len(names) != len(set(names))
                or any(not _safe_path(n) for n in names)
                or sum(i.file_size for i in infos) > LIMIT
                or any(i.is_dir() or (i.external_attr >> 16) & 0o170000 == 0o120000 for i in infos)
            ):
                raise ValueError("Unsafe pack")
            files = {i.filename: archive.read(i) for i in infos}
        data = json.loads(files["pack.json"].decode("utf-8"))
        return _validate(data, files), files
    except (
        OSError,
        KeyError,
        UnicodeError,
        json.JSONDecodeError,
        zipfile.BadZipFile,
        RuntimeError,
        OverflowError,
        NotImplementedError,
        zlib.error,
    ) as exc:
        raise ValueError("Invalid or corrupt pack") from exc


def conflicts(cfg, data):
    return {
        "profiles": [n for n in data["profiles"] if n in cfg.get("profiles", {})],
        "phrases": [n for n in data["phrases"] if n in cfg.get("phrases", {})],
        "dictionary": [
            r["text"]
            for r in data["dictionary"]
            if any(x["text"].casefold() == r["text"].casefold() for x in cfg.get("pronunciacion", {}).get("rules", []))
        ],
        "sounds": [s["name"] for s in data["sounds"] if any(x["name"] == s["name"] for x in cfg.get("soundboard", []))],
    }


def _unique(name, existing):
    candidate, i = name, 2
    while candidate.casefold() in {x.casefold() for x in existing}:
        candidate = f"{name} ({i})"
        i += 1
    return candidate


def import_pack(cfg, pack, sound_dir, policy="rename"):
    if policy not in ("rename", "replace", "skip"):
        raise ValueError("Invalid conflict policy")
    data, files = pack
    _validate(data, files)
    result = copy.deepcopy(cfg)
    profiles = result.setdefault("profiles", {})
    mapping = {}
    for name, profile in data["profiles"].items():
        target = name
        if name in profiles:
            if policy == "skip":
                mapping[name] = name
                continue
            if policy == "rename":
                target = _unique(name, profiles)
        profiles[target] = copy.deepcopy(profile)
        mapping[name] = target
    phrases = result.setdefault("phrases", {})
    for name, entries in data["phrases"].items():
        target = name
        if name in phrases:
            if policy == "skip":
                continue
            if policy == "rename":
                target = _unique(name, phrases)
        phrases[target] = copy.deepcopy(entries)
        for phrase in phrases[target]:
            phrase["profile"] = mapping.get(phrase["profile"], phrase["profile"])
    rules = result.setdefault("pronunciacion", {"enabled": True, "rules": []})["rules"]
    for rule in data["dictionary"]:
        item = copy.deepcopy(rule)
        matches = [r for r in rules if r["text"].casefold() == item["text"].casefold()]
        if matches:
            if policy == "skip":
                continue
            if policy == "replace":
                rules[:] = [r for r in rules if r not in matches]
            else:
                item["text"] = _unique(item["text"], [r["text"] for r in rules])
        rules.append(item)
    sounds = result.setdefault("soundboard", [])
    created = []
    try:
        for sound in data["sounds"]:
            name = sound["name"]
            matches = [s for s in sounds if s["name"] == name]
            if matches:
                if policy == "skip":
                    continue
                if policy == "replace":
                    sounds[:] = [s for s in sounds if s not in matches]
                else:
                    name = _unique(name, [s["name"] for s in sounds])
            os.makedirs(sound_dir, exist_ok=True)
            filename = f"snd_{uuid.uuid4().hex}.wav"
            dest = os.path.join(sound_dir, filename)
            with open(dest, "xb") as f:
                created.append(dest)
                f.write(files[sound["file"]])
            sounds.append({"name": name, "file": filename})
    except Exception:
        for path in created:
            os.remove(path)
        raise
    cfg.clear()
    cfg.update(result)
