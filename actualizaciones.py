"""Check GitHub releases without depending on the graphical interface."""
import json
import platform
import re
import sys
from http.client import HTTPException
from urllib.request import Request, urlopen

from version import VERSION

REPOSITORY = "BenReynor/MultiVoice"
RELEASE_URL = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
RELEASE_PAGE = f"https://github.com/{REPOSITORY}/releases/"
REQUEST_TIMEOUT = 3
_MAX_RESPONSE_BYTES = 1024 * 1024
_VERSION_PATTERN = re.compile(
    r"v?(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
    r"(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
)


def version_key(value):
    """Sort numeric versions and their SemVer prereleases."""
    match = _VERSION_PATTERN.fullmatch(value.strip())
    if not match:
        raise ValueError("Invalid version")
    major, minor, patch, pre = match.groups()
    parts = tuple((0, int(p)) if p.isdigit() else (1, p) for p in pre.split(".")) if pre else ()
    return int(major), int(minor), int(patch), pre is None, parts


def download_url(release, system=None, machine=None):
    system = system or sys.platform
    machine = (machine or platform.machine()).lower()
    if system.startswith("win"):
        target = "windows-x64"
    elif system.startswith("linux"):
        targets = {"arm64": "linux-arm64", "aarch64": "linux-arm64",
                   "x86_64": "linux-x86_64", "amd64": "linux-x86_64"}
        target = targets.get(machine)
    else:
        target = None
    if target:
        asset_name = f"multivoice-{target}.zip"
        for asset in release.get("assets") or []:
            if not isinstance(asset, dict) or asset.get("name") != asset_name:
                continue
            url = asset.get("browser_download_url")
            if isinstance(url, str) and url.startswith(RELEASE_PAGE + "download/"):
                return url
    url = release.get("html_url", "")
    if isinstance(url, str) and url.startswith(RELEASE_PAGE + "tag/"):
        return url
    return RELEASE_PAGE + "latest"


def check_latest(current=VERSION):
    try:
        request = Request(RELEASE_URL, headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "MultiVoice",
        })
        with urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            content = response.read(_MAX_RESPONSE_BYTES + 1)
        if len(content) > _MAX_RESPONSE_BYTES:
            return None
        release = json.loads(content)
        tag = release["tag_name"]
        if version_key(tag) <= version_key(current):
            return None
        notes = release.get("body")
        return {"version": tag, "notes": notes if isinstance(notes, str) else "",
                "url": download_url(release)}
    except (OSError, HTTPException, ValueError, TypeError, KeyError, AttributeError):
        return None
