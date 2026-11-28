"""
The game folder: the one you name, else the one this machine says it is.

`--game` or `HEAT3D_R6_GAME` wins. Without either, the usual places are looked
at, in this order: the Ubisoft launcher's install records (the Windows registry,
`Ubisoft\\Launcher\\Installs\\<id>\\InstallDir`, read only), every Steam library
(`steamapps/common/Tom Clancy's Rainbow Six Siege`), then the launcher's default
`games` folder and `<drive>:\\Games` / `<drive>:\\Ubisoft` folders. A folder counts
when it holds the game's `.forge` archives; they are read read-only, and the
game itself (its processes, its anti-cheat) is never touched.
"""

from __future__ import annotations

import os
import string
import sys
from pathlib import Path

#: The game's folder name (the Ubisoft launcher's and Steam's).
FOLDER = "Tom Clancy's Rainbow Six Siege"
#: The launcher's install records, under HKLM (32-bit view first, where the launcher writes them).
REGISTRY_KEYS = (r"SOFTWARE\WOW6432Node\Ubisoft\Launcher\Installs", r"SOFTWARE\Ubisoft\Launcher\Installs")


def has_forge(p: Path) -> bool:
    """A folder that holds `.forge` archives (the game's data)."""
    try:
        return p.is_dir() and any(p.glob("*.forge"))
    except OSError:
        return False


def registry_dirs() -> list[Path]:
    """Every InstallDir the Ubisoft launcher recorded (Windows only; read only)."""
    if sys.platform != "win32":
        return []
    try:
        import winreg
    except ImportError:
        return []
    out: list[Path] = []
    for key in REGISTRY_KEYS:
        try:
            root = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key)
        except OSError:
            continue
        with root:
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(root, i)
                except OSError:
                    break
                i += 1
                try:
                    with winreg.OpenKey(root, sub) as k:
                        d = winreg.QueryValueEx(k, "InstallDir")[0]
                except OSError:
                    continue
                if isinstance(d, str) and d.strip():
                    out.append(Path(d.strip()))
    return out


def common_dirs() -> list[Path]:
    """The launcher's default games folder and the usual game folders on each drive."""
    out: list[Path] = []
    for env in ("ProgramFiles(x86)", "ProgramFiles"):
        if os.environ.get(env):
            out.append(Path(os.environ[env]) / "Ubisoft" / "Ubisoft Game Launcher" / "games" / FOLDER)
    if sys.platform == "win32":
        for drive in string.ascii_uppercase[2:]:
            for parent in ("Games", "Ubisoft", "Ubisoft Games"):
                out.append(Path(f"{drive}:\\") / parent / FOLDER)
    return out


def candidates() -> list[Path]:
    """Where the game may be, most trusted first (another Ubisoft game's record fails `is_game`)."""
    from .app import paths

    found = registry_dirs()
    try:
        found += paths.steam_game_dirs(FOLDER)
    except OSError:
        pass
    return found + common_dirs()


def is_game(p: Path) -> bool:
    """A Siege folder: it holds the game's map archives (`datapc64_pvp*.forge`)."""
    try:
        return p.is_dir() and any(p.glob("datapc64_pvp*.forge"))
    except OSError:
        return False


def game_folder(given: str | os.PathLike[str] | None = None) -> Path | None:
    """The folder given (or in `HEAT3D_R6_GAME`) when it holds `.forge` archives; without one, the first found."""
    chosen = given or os.environ.get("HEAT3D_R6_GAME")
    if chosen:
        p = Path(chosen)
        return p if has_forge(p) else None
    for p in candidates():
        if is_game(p):
            return p
    return None


def build(game: Path) -> str | None:
    """The installed build: the launcher's manifest id at the start of `uplay_install.state`, else None."""
    try:
        with open(game / "uplay_install.state", "rb") as f:
            head = f.read(64)
    except OSError:
        return None
    # Protobuf field 1 (tag 0x0a), its length, then the manifest id in hex.
    if len(head) > 2 and head[0] == 0x0A and 0 < head[1] <= len(head) - 2:
        text = head[2:2 + head[1]]
        if all(chr(c) in string.hexdigits for c in text):
            return text.decode("ascii").upper()
    return None
