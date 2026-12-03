import json
import sys
from pathlib import Path
import zipfile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import packs  # noqa: E402


@pytest.fixture
def config():
    return {
        "profiles": {
            "Voice": {
                "engine": "edge",
                "voice": "en-US",
                "rate": 0,
                "pitch": 0,
                "volume": 0,
                "metal": 0,
                "efectos": [{"id": "eco", "intensidad": 50}],
            }
        },
        "phrases": {"Hello": [{"text": "Hi", "profile": "Voice"}]},
        "pronunciacion": {"enabled": True, "rules": [{"text": "xd", "say": "hello", "whole": True}]},
        "soundboard": [{"name": "Bell", "file": "bell.wav"}],
        "api_key": "secret",
        "library": "/private/library",
    }


def test_roundtrip(tmp_path, config):
    (tmp_path / "bell.wav").write_bytes(b"audio")
    path = tmp_path / "test.mvpack"
    packs.export_pack(path, config, ["Voice"], tmp_path, True)
    data, files = packs.read_pack(path)
    assert b"secret" not in files["pack.json"] and b"/private" not in files["pack.json"]
    target = {"profiles": {}, "phrases": {}, "pronunciacion": {"enabled": True, "rules": []}, "soundboard": []}
    packs.import_pack(target, (data, files), tmp_path / "out")
    assert target["profiles"]["Voice"]["efectos"] == config["profiles"]["Voice"]["efectos"]
    assert target["phrases"] == config["phrases"]
    assert target["pronunciacion"] == config["pronunciacion"]
    assert (tmp_path / "out" / target["soundboard"][0]["file"]).read_bytes() == b"audio"


@pytest.mark.parametrize("policy", ["rename", "replace", "skip"])
def test_collisions(tmp_path, config, policy):
    (tmp_path / "bell.wav").write_bytes(b"audio")
    path = tmp_path / "test.mvpack"
    packs.export_pack(path, config, ["Voice"], tmp_path, True)
    pack = packs.read_pack(path)
    assert all(packs.conflicts(config, pack[0]).values())
    packs.import_pack(config, pack, tmp_path / "out", policy)
    if policy == "rename":
        assert config["phrases"]["Hello (2)"][0]["profile"] == "Voice (2)"
        assert len(config["soundboard"]) == 2
    else:
        assert len(config["profiles"]) == len(config["phrases"]) == len(config["soundboard"]) == 1


@pytest.mark.parametrize("name", ["../escape", "/absolute", "C:/escape", "sounds/../../escape", "sounds\\evil"])
def test_rejects_bad_paths(tmp_path, name):
    path = tmp_path / "bad.mvpack"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(name, b"bad")
        z.writestr("pack.json", "{}")
    with pytest.raises(ValueError):
        packs.read_pack(path)


def test_corrupt_and_oversized(tmp_path):
    path = tmp_path / "bad.mvpack"
    path.write_bytes(b"not a zip")
    with pytest.raises(ValueError):
        packs.read_pack(path)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("pack.json", json.dumps({}))
        z.writestr("bomb", b"0" * (packs.LIMIT + 1))
    with pytest.raises(ValueError):
        packs.read_pack(path)
