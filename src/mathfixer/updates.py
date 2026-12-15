"""Opt-in stable release notifications. No automatic download or execution."""

import json
import re
from urllib.request import Request, urlopen

from . import __version__

API = "https://api.github.com/repos/MahdiMazinani/MathFixer/releases/latest"
RELEASES = "https://github.com/MahdiMazinani/MathFixer/releases/latest"


def latest(*, progress=None):
    request = Request(
        API, headers={"User-Agent": "MathFixer", "Accept": "application/vnd.github+json"}
    )
    with urlopen(request, timeout=6) as response:
        release = json.loads(response.read(256 * 1024))
    tag = release["tag_name"].removeprefix("v")
    if release.get("prerelease") or release.get("draft") or not re.fullmatch(r"\d+\.\d+\.\d+", tag):
        raise ValueError("Invalid stable version")
    if tuple(map(int, tag.split("."))) > tuple(map(int, __version__.split("."))):
        return tag
    return ""
