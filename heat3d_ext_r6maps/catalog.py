"""
heat3d-r6-maps catalog: the operators, their weapons and gadgets, from your own
installation's game data (`datapc64.forge`), as the viewer's catalogue
(`3dheat-catalog`, version 1).

    heat3d-r6-maps catalog --game <your game folder> --out <levels>/r6/catalog.json --oodle <dll>

What the archive holds, worked out here from the installed game's files (no
other reader used or copied): the game data is a graph of typed records, each
a resource whose payload starts `kind:u32, id:u64` (forge.head). Records point
at each other by their 64-bit resource ids. Names are strings stored as
`4d ce c9 5f, length:u32, bytes` (the game's own working names: "!!ASH",
"G36C", "BARBED WIRE DESC" ...; the shipped display texts are elsewhere).

    operator      kind 11a20649: points at its ability record (named after the
                  operator), its weapon slots and its gadget slots
    ability       kind d0ec9ccc: the operator's name and the unique gadget's
    weapon slot   kind 1c5c0e2d -> weapon  (kind 7642a4e9: name, description)
    gadget slot   kind 963a496d -> gadget  (kind 39fa6e4a: name, description)
    roster        kind 2ab3ef6b: a playlist's operator records; the standard
                  ones name nearly every operator, arcade and event ones a few
                  (with their own loadouts and pretend classes): only the
                  standard rosters are read

A defender's gadget slots include "REINFORCE WALL"; an operator without it is
an attacker. A few newer operators are still called by a working name in the
data (PUBLIC_NAMES gives their public one, matched by loadout). Only weapons and gadgets some operator carries are listed (the
rest are templates and test records). An operator record whose name is still
empty is listed as unnamed with its resource id, so a new operator shows up
before the game names it. The kinds are the game's own type ids; when an
update renames them the catalogue comes out empty and says so.
"""

from __future__ import annotations

import argparse
import json
import re
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import __version__, forge

GAME = "r6siege"
ARCHIVE = "datapc64.forge"
OPERATOR, ABILITY = 0x11A20649, 0xD0EC9CCC
WEAPON_SLOT, WEAPON = 0x1C5C0E2D, 0x7642A4E9
GADGET_SLOT, GADGET = 0x963A496D, 0x39FA6E4A
#: A playlist's roster: the operator records of one mode (the standard one names the most operators).
ROSTER = 0x2AB3EF6B
KINDS = {OPERATOR, ABILITY, WEAPON_SLOT, WEAPON, GADGET_SLOT, GADGET, ROSTER}
NAME = re.compile(rb"\x4d\xce\xc9\x5f(.{4})", re.S)
#: The defenders' own gadget slot.
DEFENDER_GADGET = "REINFORCE WALL"
#: Empty slots, not items.
PLACEHOLDERS = {"none", "gadget", "null-weapon"}
#: Operators the game data still calls by a working name, and names it spells without accents: the
#: public name. The working names were matched to the released operators by their loadouts (Panache
#: carries the POF9, XK23 and 417; Heist the Scorpion EVO 3 and FMG-9; Fireworks the ALDA and the
#: Bailiff; Diamond the F2 and the TACIT .45). The working name stays in `codename`.
PUBLIC_NAMES = {"panache": "Sens", "heist": "Denari", "fireworks": "Noor", "diamond": "Solid Snake",
                "nokk": "Nøkk", "capitao": "Capitão", "jager": "Jäger", "tubarao": "Tubarão"}
_SUFFIX = re.compile(r"(?i)(?:[ _]*(?:short)?(?:name|desc|description|type|techname|hardcoded)|[ _]+gadget)$")


def names(body: bytes) -> list[str]:
    """The name strings of a record, in order (printable ASCII only)."""
    out = []
    for m in NAME.finditer(body):
        n = struct.unpack("<I", m.group(1))[0]
        s = body[m.end():m.end() + n]
        if 0 < n < 256 and len(s) == n and all(32 <= c < 127 for c in s):
            out.append(s.decode("ascii"))
    return out


def text_id(body: bytes) -> int | None:
    """The shipped-text id after a record's first, empty name (`4d ce c9 5f, 0:u32, id:u64`); None for none."""
    m = NAME.search(body)
    if m is None or struct.unpack("<I", m.group(1))[0] != 0 or m.end() + 8 > len(body):
        return None
    v = struct.unpack_from("<Q", body, m.end())[0]
    return None if v in (0, 0xFFFFFFFFFFFFFFFF) else v


def clean(raw: str) -> str:
    """A working name as a readable one: "!!AA12 DESC" -> "AA12", "!!STF12ShortName" -> "STF12"."""
    s = raw.strip().lstrip("!$").strip()
    while True:
        t = _SUFFIX.sub("", s).strip()
        if t == s or not t:
            break
        s = t
    return s


def display(s: str, operator: bool = False) -> str:
    """Capitals to title case where they are words ("BARBED WIRE" -> "Barbed Wire"), acronyms kept."""
    if not s.isupper() and not operator:
        return s
    words = []
    for w in s.split(" "):
        if w.isalpha() and (len(w) > 3 or (operator and len(w) > 2)):
            words.append(w.capitalize())
        else:
            words.append(w)
    return " ".join(words)


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def _sentence(s: str) -> bool:
    return s.endswith((" ", ".")) or len(s.split()) > 4


def best_name(strings: list[str]) -> str:
    """The record's name: the first string that is no description sentence and not just "Desc"."""
    for s in strings[:3]:
        c = clean(s)
        if c and not _sentence(s) and c.lower() not in ("desc", "description"):
            return c
    return ""


def refs(body: bytes, known: np.ndarray) -> list[int]:
    """The resource ids (of the sorted array `known`) a record points at, in order, each once (any byte offset)."""
    hits = []
    n = len(body)
    for a in range(min(8, max(0, n - 7))):
        k = (n - a) // 8
        v = np.frombuffer(body, dtype="<u8", count=k, offset=a)
        pos = np.searchsorted(known, v)
        pos[pos >= len(known)] = 0
        for i in np.nonzero(known[pos] == v)[0] if len(known) else ():
            hits.append((a + 8 * int(i), int(v[i])))
    out: list[int] = []
    seen: set[int] = set()
    for _, rid in sorted(hits):
        if rid not in seen:
            seen.add(rid)
            out.append(rid)
    return out


@dataclass
class Records:
    """The records of the kinds read, by resource id: kind and bytes."""

    kind: dict[int, int] = field(default_factory=dict)
    body: dict[int, bytes] = field(default_factory=dict)
    _known: np.ndarray | None = None

    def add(self, rid: int, body: bytes) -> None:
        k = forge.head(body)[0]
        if k in KINDS:
            self.kind[rid] = k
            self.body[rid] = body
            self._known = None

    def of(self, kind: int) -> list[int]:
        return sorted(r for r, k in self.kind.items() if k == kind)

    def points(self, rid: int, kind: int) -> list[int]:
        if self._known is None:
            self._known = np.array(sorted(self.kind), dtype=np.uint64)
        return [r for r in refs(self.body[rid], self._known) if r != rid and self.kind.get(r) == kind]


def read(archive: Path, decompress: forge.Decompress) -> Records:
    """Every record of the catalogue's kinds in one archive."""
    recs = Records()
    with forge.Forge(archive) as f:
        for e in f.entries(decompress):
            try:
                for rid, body in forge.resources(f.data, e, decompress):
                    recs.add(rid, body)
            except (forge.ForgeError, ValueError, struct.error):
                continue
    return recs


def _ability_name(recs: Records, o: int) -> str:
    a = next(iter(recs.points(o, ABILITY)), None)
    return (names(recs.body[a]) or [""])[0] if a is not None else ""


def standard_operators(recs: Records) -> list[int]:
    """
    The operator records of the standard rosters: those naming at least half as many operators as the
    largest (the arcade and event rosters are small and carry other loadouts and pretend classes). Each
    operator's records come from the largest standard roster that holds it. Every operator record when
    the archive has no roster.
    """
    rosters = []
    for ro in recs.of(ROSTER):
        ops = recs.points(ro, OPERATOR)
        by_name: dict[str, list[int]] = {}
        for o in ops:
            if any(recs.points(slot, WEAPON) for slot in recs.points(o, WEAPON_SLOT)):
                by_name.setdefault(_ability_name(recs, o), []).append(o)
        rosters.append((len(by_name), ro, by_name))
    if not rosters:
        return recs.of(OPERATOR)
    top = max(r[0] for r in rosters)
    chosen: dict[str, list[int]] = {}
    for _, _, by_name in sorted((r for r in rosters if 2 * r[0] >= top), key=lambda r: (-r[0], -r[1])):
        for name, ops in by_name.items():
            chosen.setdefault(name, ops)
    return sorted(o for ops in chosen.values() for o in ops)


def build_catalog(recs: Records, *, game_build: str | None = None, source: str = "") -> dict:
    ops: dict[str, dict] = {}
    gear: dict[tuple[str, str], dict] = {}
    unnamed: dict[tuple, str] = {}  # one entry per loadout: the records of an operator still without a name

    def item(kind: str, rid: int) -> str | None:
        strings = names(recs.body[rid])
        name = best_name(strings)
        iid = slug(name)
        if iid in PLACEHOLDERS:
            return None
        if not iid:
            # No working name, only the id of its shipped text: listed by its resource id.
            if text_id(recs.body[rid]) is None:
                return None  # an empty slot
            iid = f"unnamed-{rid}"
        it = gear.setdefault((kind, iid), {"id": iid, "kind": kind, "name": display(name),
                                           "raw": strings[0] if strings else "", "description": "", "aliases": []})
        if not name:
            it["unnamed"] = True
        if str(rid) not in it["aliases"]:
            it["aliases"].append(str(rid))
        desc = next((s.strip() for s in strings[1:3] if _sentence(s)), "")
        if desc and not it["description"]:
            it["description"] = desc
        return iid

    for o in standard_operators(recs):
        weapons: list[str] = []
        gadgets: list[str] = []
        for slot in recs.points(o, WEAPON_SLOT):
            for w in recs.points(slot, WEAPON):
                iid = item("weapon", w)
                if iid and iid not in weapons:
                    weapons.append(iid)
        raw_gadgets = []
        for slot in recs.points(o, GADGET_SLOT):
            for g in recs.points(slot, GADGET):
                raw_gadgets += names(recs.body[g])[:1]
                iid = item("gadget", g)
                if iid and iid not in gadgets:
                    gadgets.append(iid)
        if not weapons or not gadgets:
            continue  # hostages, scripted characters: no loadout
        ability = next(iter(recs.points(o, ABILITY)), None)
        raw = (names(recs.body[ability]) or [""])[0] if ability is not None else ""
        name = clean(raw)
        named = bool(slug(name))
        public = PUBLIC_NAMES.get(slug(name)) if named else None
        if public:
            oid = slug(public.replace("ø", "o").replace("ã", "a").replace("ä", "a"))
        else:
            oid = slug(name) if named else unnamed.setdefault((tuple(weapons), tuple(gadgets)), f"unnamed-{o}")
        op = ops.setdefault(oid, {
            "id": oid, "kind": "operator", "name": public or (display(name, operator=True) if named else ""),
            "raw": raw, "side": "defender" if DEFENDER_GADGET in {clean(g) for g in raw_gadgets} else "attacker",
            "weapons": [], "gadgets": [], "aliases": [],
        })
        if public and slug(name) != oid:
            op["codename"] = display(name, operator=True)
        if not named:
            op["unnamed"] = True
        op["aliases"] += [a for a in (str(o), str(ability) if ability is not None else "") if a and a not in op["aliases"]]
        op["weapons"] += [w for w in weapons if w not in op["weapons"]]
        op["gadgets"] += [g for g in gadgets if g not in op["gadgets"]]
    items = sorted(ops.values(), key=lambda i: (i["side"], i["id"]))
    items += sorted(gear.values(), key=lambda i: (i["kind"], i["id"]))
    return {"format": "3dheat-catalog", "version": 1, "game": GAME, "gameBuild": game_build or "",
            "source": source, "items": items}


def item_ids(catalog: dict) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for it in catalog.get("items", []):
        out.setdefault(it["kind"], []).append(it["id"])
    return {k: sorted(v) for k, v in out.items()}


def from_install(game: Path, decompress: forge.Decompress) -> dict:
    from .install import build

    recs = read(game / ARCHIVE, decompress)
    return build_catalog(recs, game_build=build(game), source=f"heat3d-r6-maps {__version__}")


def write(game: Path, out: Path, decompress: forge.Decompress) -> dict:
    cat = from_install(game, decompress)
    if not any(i["kind"] == "operator" for i in cat["items"]):
        raise RuntimeError(f"no operators found in {game / ARCHIVE}: the game's data layout changed; "
                           "update heat3d-r6-maps")
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps(cat, indent=1, ensure_ascii=False), encoding="utf-8")
    tmp.replace(out)
    return cat


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="heat3d-r6-maps catalog", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--game", help="your Rainbow Six Siege installation's folder (or set HEAT3D_R6_GAME)")
    ap.add_argument("--out", required=True, help="the catalogue file to write (<levels>/r6/catalog.json)")
    ap.add_argument("--oodle", help="path of an oo2core_9_win64.dll from software you have installed (or set HEAT3D_OODLE)")
    args = ap.parse_args(argv)
    from . import install, oodle

    game = install.game_folder(args.game)
    if game is None:
        print("Rainbow Six Siege was not found: name its folder with --game <folder> (or HEAT3D_R6_GAME).",
              file=sys.stderr)
        return 1
    try:
        oodle.load(args.oodle)
    except oodle.OodleUnavailable as e:
        print(e, file=sys.stderr)
        return 1
    try:
        cat = write(game, Path(args.out), oodle.decompress)
    except (OSError, RuntimeError, forge.ForgeError) as e:
        print(e, file=sys.stderr)
        return 1
    counts = {k: len(v) for k, v in item_ids(cat).items()}
    print(f"{args.out}: " + ", ".join(f"{n} {k}s" for k, n in sorted(counts.items())))
    return 0
