"""Local Piper voice catalogue and verified, cancellable downloads."""
import hashlib
import json
import os
import platform
from pathlib import Path
import re
import shutil
import sys
import tarfile
import tempfile
import urllib.parse
import urllib.request
import zipfile

import platform_utils
from idioma import t
from library import fmt_size

# The Hub provides a SHA-256 LFS OID for each model. Configs are ordinary
# Git blobs, so their SHA-256 values were calculated from this same snapshot
# after cross-checking each config against its official catalogue digest.
REVISION = "670c4b326e8dfbdbbe6c14a9c5f56d4bb93dcd05"
HUB = "https://huggingface.co"
REPO = "rhasspy/piper-voices"
BASE = f"{HUB}/{REPO}/resolve/{REVISION}/"
RELEASE = "https://github.com/rhasspy/piper/releases/download/2023.11.14-2/"
CATALOGUE = BASE + "voices.json"
VOICE_ID = re.compile(r"[\w-]+")


class Cancelled(Exception):
    pass


def data_dir():
    home = Path.home()
    if platform_utils.IS_WIN:
        base = Path(os.environ.get("LOCALAPPDATA") or home / "AppData" / "Local")
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or home / ".local" / "share")
    return base / "MultiVoice" / "piper"


def _check_cancel(cancel):
    if cancel is not None and cancel.is_set():
        raise Cancelled()


def fetch_catalogue(opener=None, *, cancel=None):
    opener = opener or urllib.request.urlopen
    _check_cancel(cancel)
    with opener(CATALOGUE, timeout=15) as response:
        data = json.load(response)
    _check_cancel(cancel)
    voices = []
    for key, item in data.items():
        files = item.get("files", {})
        model = next((p for p in files if p.endswith(".onnx")), None)
        config = model + ".json" if model else None
        if not config or config not in files or not VOICE_ID.fullmatch(key):
            continue
        language = item.get("language", {})
        size = files[model].get("size_bytes", 0) + files[config].get("size_bytes", 0)
        voices.append(_voice_info(key, language.get("name_english", ""),
                                  item.get("quality", ""), size) |
                      {"locale": language.get("code", ""), "model": model})
    return sorted(voices, key=lambda voice: voice["label"])


def load_catalogue(*, cancel=None, progress=None):
    cache = data_dir() / f"catalogue-{REVISION}.json"
    _check_cancel(cancel)
    try:
        return json.loads(cache.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        voices = fetch_catalogue(cancel=cancel)
    try:
        cache.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=cache.parent) as tmp:
            staged = Path(tmp) / cache.name
            staged.write_text(json.dumps(voices), encoding="utf-8")
            staged.replace(cache)
    except OSError:
        pass  # The catalogue is still available for this session.
    return voices


def download(url, destination, sha256, cancel=None, progress=None, opener=None):
    """Download atomically; a failed or cancelled transfer never replaces a file."""
    _check_cancel(cancel)
    opener = opener or urllib.request.urlopen
    if not re.fullmatch(r"[a-fA-F0-9]{64}", sha256):
        raise ValueError(t("Missing SHA-256 checksum."))
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=destination.parent, prefix=".download-")
    digest = hashlib.sha256()
    try:
        with os.fdopen(fd, "wb") as out, opener(url, timeout=15) as response:
            total = int(response.headers.get("Content-Length", 0))
            count = 0
            while True:
                _check_cancel(cancel)
                chunk = response.read1(65536)
                if not chunk:
                    break
                out.write(chunk)
                digest.update(chunk)
                count += len(chunk)
                if progress:
                    progress(count, total)
        _check_cancel(cancel)
        if digest.hexdigest().lower() != sha256.lower():
            raise ValueError(t("The SHA-256 checksum does not match."))
        os.replace(name, destination)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def _voice_dir(voice_id, root=None):
    if not VOICE_ID.fullmatch(voice_id):
        raise ValueError(t("Invalid Piper voice ID."))
    return Path(root or data_dir()) / "voices" / voice_id


def model_path(voice_id, root=None):
    return _voice_dir(voice_id, root) / (voice_id + ".onnx")


def _voice_info(voice_id, language, quality, size):
    return {"id": voice_id, "engine": "piper", "language": language,
            "quality": quality, "size": size,
            "label": f"{voice_id} / {language} / {quality} / {fmt_size(size)}"}


def installed_voices(root=None):
    voices = []
    for folder in (Path(root or data_dir()) / "voices").glob("*"):
        if not VOICE_ID.fullmatch(folder.name):
            continue
        model = model_path(folder.name, root)
        try:
            config_size = model.with_suffix(".onnx.json").stat().st_size
            size = model.stat().st_size + config_size
            info = json.loads((folder / "voice.json").read_text(encoding="utf-8"))
            voices.append(_voice_info(folder.name, info["language"], info["quality"], size))
        except (OSError, KeyError, ValueError, TypeError):
            continue
    return sorted(voices, key=lambda voice: voice["id"])


def _model_checksum(path, opener):
    folder = urllib.parse.quote(str(Path(path).parent.as_posix()))
    url = f"{HUB}/api/models/{REPO}/tree/{REVISION}/{folder}"
    with opener(url, timeout=15) as response:
        entries = json.load(response)
    return next((entry.get("lfs", {}).get("oid", "") for entry in entries
                 if entry["path"] == path), "")


def install_voice(voice, *, cancel=None, progress=None, root=None, opener=None):
    """Publish the model and config together, after both SHA-256 checks."""
    opener = opener or urllib.request.urlopen
    voice_id = voice["id"]
    dest = _voice_dir(voice_id, root)
    if dest.exists():
        return
    _check_cancel(cancel)
    model = voice["model"]
    model_sha = _model_checksum(model, opener)
    from piper_checksums import CONFIG_SHA256
    manifest = CONFIG_SHA256
    config_sha = manifest.get(voice_id, "")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".voice-", dir=dest.parent) as tmp:
        staged = Path(tmp) / voice_id
        onnx = staged / (voice_id + ".onnx")

        def advance(count, total):
            if progress:
                progress(count, voice["size"])

        download(BASE + urllib.parse.quote(model), onnx, model_sha, cancel, advance, opener)
        model_size = onnx.stat().st_size

        def advance_config(count, total):
            advance(model_size + count, total)

        download(BASE + urllib.parse.quote(model + ".json"), onnx.with_suffix(".onnx.json"),
                 config_sha, cancel, advance_config, opener)
        (staged / "voice.json").write_text(json.dumps({
            "language": voice["language"], "quality": voice["quality"],
        }), encoding="utf-8")
        _check_cancel(cancel)
        staged.rename(dest)


def delete_voice(voice_id, root=None):
    shutil.rmtree(_voice_dir(voice_id, root))


RUNTIMES = {
    ("linux", "x86_64"): (
        "piper_linux_x86_64.tar.gz", "a50cb45f355b7af1f6d758c1b360717877ba0a398cc8cbe6d2a7a3a26e225992"),
    ("linux", "aarch64"): (
        "piper_linux_aarch64.tar.gz", "fea0fd2d87c54dbc7078d0f878289f404bd4d6eea6e7444a77835d1537ab88eb"),
    ("win32", "amd64"): (
        "piper_windows_amd64.zip", "f3c58906402b24f3a96d92145f58acba6d86c9b5db896d207f78dc80811efcea"),
}


def runtime_asset(system=None, machine=None):
    system = system or sys.platform
    machine = (machine or platform.machine()).lower()
    if machine in ("amd64", "x86_64"):
        machine = "amd64" if system == "win32" else "x86_64"
    elif machine == "arm64":
        machine = "aarch64"
    return RUNTIMES.get((system, machine))


def runtime_path(root=None):
    name = "piper.exe" if platform_utils.IS_WIN else "piper"
    return Path(root or data_dir()) / "runtime" / "piper" / name


def install_runtime(*, cancel=None, progress=None, root=None, opener=None):
    binary = runtime_path(root)
    if binary.is_file():
        return binary
    asset = runtime_asset()
    if asset is None:
        raise RuntimeError(t("Piper is unavailable on this system."))
    filename, checksum = asset
    binary.parent.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".runtime-", dir=binary.parent.parent) as tmp:
        archive = Path(tmp) / filename
        download(RELEASE + filename, archive, checksum, cancel, progress, opener)
        if progress:
            progress(0, 0)
        if filename.endswith(".zip"):
            with zipfile.ZipFile(archive) as bundle:
                for member in bundle.infolist():
                    _check_cancel(cancel)
                    bundle.extract(member, tmp)
        else:
            with tarfile.open(archive) as bundle:
                for member in bundle:
                    _check_cancel(cancel)
                    bundle.extract(member, tmp, filter="data")
        staged = Path(tmp) / "piper"
        if not (staged / binary.name).is_file():
            raise RuntimeError(t("Piper executable missing from the archive."))
        _check_cancel(cancel)
        staged.rename(binary.parent)
    return binary


def is_model(model):
    return (model.suffix == ".onnx" and model.is_file()
            and model.with_suffix(".onnx.json").is_file())


def installed_models():
    voices = data_dir() / "voices"
    models = (*voices.glob("*.onnx"), *voices.glob("*/*.onnx"))
    return sorted((model for model in models if is_model(model)),
                  key=lambda model: (model.stem.casefold(), str(model)))


def executable():
    name = "piper.exe" if platform_utils.IS_WIN else "piper"
    bundled = data_dir() / "runtime" / "piper" / name
    return str(bundled) if bundled.is_file() else shutil.which(name)
