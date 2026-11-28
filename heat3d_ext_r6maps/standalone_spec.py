"""
The standalone app's description of this tool (app/spec.py): the game folder
(the one you name, else the Ubisoft launcher's record, Steam or the usual
folders: install.py), the Oodle library, the installation's maps (new ones
after a game update are found by app/manifest.py), and its content (kit
contract 2026-11-28): the catalogue of operators, weapons and gadgets
(catalog.py), whose new items after an update are listed by id. `python -m heat3d_ext_r6maps.standalone_spec` runs
the app from a checkout; the release executable runs the same.
"""

from __future__ import annotations

import os
from pathlib import Path

from . import __version__
from .app.spec import Check, GameSpec, MapSource, Spec

SUBDIR = "r6"
#: Where 0.2.0 and 0.3.0 put the maps (`<levels>/r6siege`); maps found there count as built before.
LEGACY_SUBDIR = "r6siege"


def _find(given: str | None) -> Path | None:
    from .install import game_folder

    return game_folder(given)


def _build(game: Path) -> str | None:
    from .install import build

    return build(game)


def _existing(out: Path, m: MapSource) -> list[Path]:
    """A map's outputs in the levels folder, or where 0.2.0/0.3.0 put them."""
    legacy = out.parent / LEGACY_SUBDIR
    return [d / f"{m.id}{ext}" for d in (out, legacy) for ext in (".glb", ".json")]


def _maps(game: Path) -> list[MapSource]:
    from .mapexport import file_stem, map_of

    found: dict[str, tuple[str, list[Path]]] = {}
    for p in sorted(game.glob("datapc64_pvp*.forge")):
        m = map_of(p.name)
        if m:
            found.setdefault(m[1], (m[0], []))[1].append(p)
    return [MapSource(file_stem(name), name, files, note=key) for key, (name, files) in sorted(found.items())]


def _oodle(game: Path | None) -> Path | None:
    """HEAT3D_OODLE when set, else the Oodle library in the game folder you chose; never searched elsewhere."""
    given = os.environ.get("HEAT3D_OODLE", "").strip()
    if given:
        p = Path(given)
        p = p / "oo2core_9_win64.dll" if p.is_dir() else p
        return p if p.is_file() else None
    if game is None:
        return None
    return next(iter(sorted(game.glob("oo2core_*_win64.dll"), reverse=True)), None)


def _extract(game: Path, m: MapSource, out: Path, log) -> list[Path]:
    from . import mapexport

    lib = _oodle(game)
    if lib is None:
        raise RuntimeError("no Oodle library: set HEAT3D_OODLE to an oo2core_9_win64.dll from your own installation")
    code = mapexport.main([m.note, "--game", str(game), "--out", str(out), "--oodle", str(lib), "--force"])
    if code != 0:
        raise RuntimeError(f"heat3d-r6-maps map exited {code}")
    return [p for p in (out / f"{m.id}.glb", out / f"{m.id}.json") if p.is_file()]


# ------------------------------------------------------------- content (kit contract 2026-11-28)


def _content_source(cid: str, title: str, sources: list[Path], kind: str, note: str = "") -> MapSource:
    """A MapSource with `kind`, also with a kit that has no `kind` field yet (it is then an attribute)."""
    try:
        return MapSource(cid, title, sources, note=note, kind=kind)  # type: ignore[call-arg]
    except TypeError:
        m = MapSource(cid, title, sources, note=note)
        m.kind = kind  # type: ignore[attr-defined]
        return m


def _contents(game: Path) -> list[MapSource]:
    from .catalog import ARCHIVE

    src = game / ARCHIVE
    return [_content_source("catalog", "Operators, weapons and gadgets", [src], "catalog", "catalog.json")]         if src.is_file() else []


def _decompress(game: Path):
    from . import oodle

    lib = _oodle(game)
    if lib is None:
        raise RuntimeError("no Oodle library: set HEAT3D_OODLE to an oo2core_9_win64.dll from your own installation")
    oodle.load(str(lib))
    return oodle.decompress


def _extract_content(game: Path, m: MapSource, out: Path, log) -> list[Path]:
    from . import catalog

    if m.id != "catalog":
        raise ValueError(f"unknown content {m.id}")
    target = out / "catalog.json"
    cat = catalog.write(game, target, _decompress(game))
    counts = {k: len(v) for k, v in catalog.item_ids(cat).items()}
    log("catalogue: " + ", ".join(f"{n} {k}s" for k, n in sorted(counts.items())))
    return [target]


def _catalog_items(game: Path) -> dict[str, list[str]]:
    """The operator, weapon and gadget ids the install holds now (reads datapc64.forge; needs Oodle)."""
    from . import catalog

    return catalog.item_ids(catalog.from_install(game, _decompress(game)))


def _extracted_items(out: Path) -> dict[str, list[str]]:
    import json

    from . import catalog

    try:
        return catalog.item_ids(json.loads((out / "catalog.json").read_text(encoding="utf-8")))
    except (OSError, ValueError, KeyError):
        return {}


def _hooks(**hooks) -> dict:
    """The contract's GameSpec fields this kit knows (all of them once the kit is synced)."""
    known = getattr(GameSpec, "__dataclass_fields__", {})
    return {k: v for k, v in hooks.items() if k in known}


HOOKS = dict(contents=_contents, extract_content=_extract_content, catalog_items=_catalog_items,
             extracted_items=_extracted_items)


def _checks(found: dict, levels: Path) -> list[Check]:
    lib = _oodle(found.get("r6siege"))
    return [Check(
        "oodle", "Oodle library (from your own installation)", lib is not None,
        str(lib) if lib else "not found in the game folder you chose; set HEAT3D_OODLE to an "
        "oo2core_9_win64.dll from software you have installed. It is used where it is, never copied.",
    )]


SPEC = Spec(
    id="heat3d-r6-maps",
    name="3DHeat R6 Maps",
    repo="Holdi601/3DHeat-Ext-R6-Maps",
    version=__version__,
    tools={"heat3d-r6-maps": "heat3d_ext_r6maps.cli:main"},
    default_tool="heat3d-r6-maps",
    description="Rainbow Six Siege maps from your own installation as 3D levels for the 3DHeat viewer",
    module="heat3d_ext_r6maps.standalone_spec",
    games=[GameSpec(
        key="r6siege", label="Rainbow Six Siege", find=_find, subdir=SUBDIR, build=_build,
        maps=_maps, extract=_extract,
        existing_outputs=_existing,
        output_version="0.1.0",
        platforms=("windows-x64",),
        **_hooks(**HOOKS),
    )],
    checks=_checks,
    min_free_gb=20.0,
    notice="Not affiliated with or endorsed by Ubisoft. The levels stay on your machine for your personal analysis.",
)

if __name__ == "__main__":
    from . import update
    from .app.entry import main

    raise SystemExit(main(SPEC, apply_source=update.apply))
