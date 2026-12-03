import io
import json
import sys
from http.client import IncompleteRead
from pathlib import Path
from urllib.error import URLError

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import actualizaciones as updates  # noqa: E402
from version import VERSION  # noqa: E402


def test_versions():
    assert updates.version_key("v2.10.0") > updates.version_key("2.9.9")
    assert updates.version_key("2.1.0") > updates.version_key("2.1.0-rc.1")
    assert updates.version_key("2.1.0-rc.10") > updates.version_key("2.1.0-rc.2")
    assert updates.version_key("v2.1.0+build") == updates.version_key("2.1.0")


@pytest.mark.parametrize(("current", "expected"), [
    ("2.1.0", {"version": "v2.2.0", "notes": "Notes", "url": updates.RELEASE_PAGE + "latest"}),
    ("2.2.0", None),
    ("2.3.0", None),
])
def test_responses(monkeypatch, current, expected):
    release = {"tag_name": "v2.2.0", "body": "Notes", "assets": []}

    def response(request, timeout):
        assert timeout == 3
        assert request.full_url == "https://api.github.com/repos/BenReynor/MultiVoice/releases/latest"
        return io.BytesIO(json.dumps(release).encode())

    monkeypatch.setattr(updates, "urlopen", response)
    assert updates.check_latest(current) == expected


@pytest.mark.parametrize("error", [URLError("offline"), TimeoutError(), IncompleteRead(b"{")])
def test_network_errors(monkeypatch, error):
    def fail(*args, **kwargs):
        raise error

    monkeypatch.setattr(updates, "urlopen", fail)
    assert updates.check_latest() is None


@pytest.mark.parametrize("content", [b"broken JSON", b'{"tag_name": "latest"}'])
def test_invalid_response(monkeypatch, content):
    monkeypatch.setattr(updates, "urlopen", lambda request, timeout: io.BytesIO(content))
    assert updates.check_latest() is None


@pytest.mark.parametrize(("system", "machine", "target"), [
    ("linux", "aarch64", "linux-arm64"),
    ("linux", "x86_64", "linux-x86_64"),
    ("win32", "AMD64", "windows-x64"),
    ("linux", "riscv64", None),
])
def test_system_download(system, machine, target):
    prefix = updates.RELEASE_PAGE + "download/v2.2.0/"
    names = [f"multivoice-{platform}.zip"
             for platform in ("linux-arm64", "linux-x86_64", "windows-x64")]
    assets = [{"name": name, "browser_download_url": prefix + name} for name in names]
    release_page = updates.RELEASE_PAGE + "tag/v2.2.0"
    release = {"assets": assets, "html_url": release_page}
    expected = prefix + f"multivoice-{target}.zip" if target else release_page
    assert updates.download_url(release, system, machine) == expected


def test_pyinstaller_metadata_uses_app_version(monkeypatch):
    monkeypatch.chdir(ROOT)
    # PyInstaller's Windows loader evaluates this expression with its
    # resource constructors in scope. Use stand-ins for them on Linux.
    constructors = {
        "VSVersionInfo": dict,
        "FixedFileInfo": dict,
        "StringFileInfo": list,
        "StringTable": lambda language, strings: dict(strings),
        "StringStruct": lambda key, value: (key, value),
        "VarFileInfo": list,
        "VarStruct": lambda key, value: (key, value),
    }
    info = eval((ROOT / "packaging" / "version_info.txt").read_text(encoding="utf-8"), constructors)
    numbers = tuple(map(int, VERSION.split("."))) + (0,)
    assert info["ffi"]["filevers"] == info["ffi"]["prodvers"] == numbers
    assert info["kids"][0][0]["FileVersion"] == info["kids"][0][0]["ProductVersion"] == VERSION
