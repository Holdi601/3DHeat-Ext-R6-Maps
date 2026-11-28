"""The catalogue reader, install detection and content hooks on synthetic records (no game data)."""

from __future__ import annotations

import json
import struct
from pathlib import Path

from heat3d_ext_r6maps import catalog, install, standalone_spec
from heat3d_ext_r6maps.app.spec import MapSource

MARK = bytes.fromhex("4dcec95f")


def name(s: str) -> bytes:
    b = s.encode()
    return MARK + struct.pack("<I", len(b)) + b + b"\x00"


def text_ref(v: int) -> bytes:
    return MARK + struct.pack("<IQ", 0, v)


def ref(rid: int) -> bytes:
    return b"\x01\x00" + struct.pack("<Q", rid) + b"\x00\x00\x00"


def record(kind: int, rid: int, *parts: bytes) -> bytes:
    payload = struct.pack("<IQ", kind, rid) + b"".join(parts) + b"\x00" * 8
    tag = b"rec"
    return struct.pack("<HH", len(tag), 0) + tag + struct.pack("<I", len(payload)) + payload


def build_records(rows: list[tuple[int, int, list[bytes]]]) -> catalog.Records:
    recs = catalog.Records()
    for kind, rid, parts in rows:
        recs.add(rid, record(kind, rid, *parts))
    return recs


def synthetic() -> catalog.Records:
    rows = [
        # weapons and gadgets
        (catalog.WEAPON, 1001, [name("G36C"), name("SWAT compact assault rifle ")]),
        (catalog.WEAPON, 1002, [name("!!AA12 DESC"), name("Automatic shotgun ")]),
        (catalog.WEAPON, 1003, [text_ref(0x3A50C)]),  # only a shipped-text id: listed unnamed
        (catalog.WEAPON, 1004, [MARK + struct.pack("<I", 0) + b"\xff" * 8]),  # an empty slot
        (catalog.GADGET, 2001, [name("BARBED WIRE"), name("BARBED WIRE")]),
        (catalog.GADGET, 2002, [name("REINFORCE WALL")]),
        (catalog.GADGET, 2003, [name("Claymore description")]),
        (catalog.GADGET, 2004, [name("NONE")]),
        # slots
        (catalog.WEAPON_SLOT, 3001, [ref(1001)]),
        (catalog.WEAPON_SLOT, 3002, [ref(1002), ref(1004)]),
        (catalog.WEAPON_SLOT, 3003, [ref(1003)]),
        (catalog.GADGET_SLOT, 4001, [ref(2001)]),
        (catalog.GADGET_SLOT, 4002, [ref(2002)]),
        (catalog.GADGET_SLOT, 4003, [ref(2003), ref(2004)]),
        # abilities (the operator's name)
        (catalog.ABILITY, 5001, [name("!!MUTE"), name("Desc")]),
        (catalog.ABILITY, 5002, [name("DEIMOS"), name("DEIMOS GADGET DESC")]),
        (catalog.ABILITY, 5003, [name("Hostage_Legacy")]),
        (catalog.ABILITY, 5004, [name("!!")]),
        (catalog.ABILITY, 5005, [name("!!RAMBO!!")]),
        (catalog.ABILITY, 5006, [name("!!SMOKE")]),
        (catalog.ABILITY, 5007, [name("!!ASH")]),
        (catalog.ABILITY, 5008, [name("PANACHE")]),
        (catalog.ABILITY, 5009, [name("MapRun_Keres")]),
        # operators: a defender, an attacker, a hostage (no loadout), one without a name yet
        (catalog.OPERATOR, 6001, [ref(5001), ref(3002), ref(4001), ref(4002)]),
        (catalog.OPERATOR, 6002, [ref(5002), ref(3001), ref(3003), ref(4003)]),
        (catalog.OPERATOR, 6003, [ref(5003)]),
        (catalog.OPERATOR, 6004, [ref(5004), ref(3001), ref(4002)]),
        (catalog.OPERATOR, 6005, [ref(5005), ref(3002), ref(4003)]),  # an arcade class
        (catalog.OPERATOR, 6006, [ref(5006), ref(3002), ref(4002)]),
        (catalog.OPERATOR, 6007, [ref(5007), ref(3001), ref(4003)]),
        (catalog.OPERATOR, 6008, [ref(5008), ref(3001), ref(4003)]),  # a working name with a public one
        (catalog.OPERATOR, 6009, [ref(5009), ref(3001)]),  # a scripted runner: weapons, no gadgets
        (catalog.OPERATOR, 6011, [ref(5001), ref(3001), ref(4002)]),  # Mute in the arcade roster
        # rosters: the standard one and a small arcade one
        (catalog.ROSTER, 7001, [ref(6001), ref(6002), ref(6003), ref(6004), ref(6006), ref(6007), ref(6008), ref(6009)]),
        (catalog.ROSTER, 7002, [ref(6005), ref(6011)]),
    ]
    return build_records(rows)


def test_names_and_cleaning():
    assert catalog.names(name("G36C") + name("a\nb")) == ["G36C"]  # non-printable names are skipped
    assert catalog.names(MARK + struct.pack("<I", 10) + b"!!DOKKAEBI") == ["!!DOKKAEBI"]  # length 10 = "\n"
    assert catalog.clean("!!AA12 DESC") == "AA12"
    assert catalog.clean("!!STF12ShortName") == "STF12"
    assert catalog.clean("MK249NameHARDCODED") == "MK249"
    assert catalog.clean("Drone Wall gadget description") == "Drone Wall"
    assert catalog.display("BARBED WIRE") == "Barbed Wire"
    assert catalog.display("UMP 45") == "UMP 45"
    assert catalog.display("IQ", operator=True) == "IQ"
    assert catalog.display("THERMITE", operator=True) == "Thermite"


def test_catalogue_from_records():
    cat = catalog.build_catalog(synthetic(), game_build="ABC", source="test")
    assert cat["format"] == "3dheat-catalog" and cat["game"] == "r6siege" and cat["gameBuild"] == "ABC"
    by = {(i["kind"], i["id"]): i for i in cat["items"]}
    ids = catalog.item_ids(cat)
    assert ids["operator"] == ["ash", "deimos", "mute", "sens", "smoke", "unnamed-6004"]
    assert by[("operator", "sens")]["name"] == "Sens" and by[("operator", "sens")]["codename"] == "Panache"  # no hostage, no arcade class
    mute, deimos = by[("operator", "mute")], by[("operator", "deimos")]
    assert mute["side"] == "defender" and mute["name"] == "Mute"
    assert mute["weapons"] == ["aa12"] and mute["gadgets"] == ["barbed-wire", "reinforce-wall"]
    assert deimos["side"] == "attacker" and deimos["weapons"] == ["g36c", "unnamed-1003"]
    assert deimos["gadgets"] == ["claymore"]  # "NONE" is an empty slot
    assert by[("operator", "unnamed-6004")]["unnamed"] is True
    assert by[("weapon", "unnamed-1003")]["unnamed"] is True
    assert by[("weapon", "g36c")]["description"] == "SWAT compact assault rifle"
    assert "6011" not in mute["aliases"]  # the arcade roster's loadout is not read
    assert ids["weapon"] == ["aa12", "g36c", "unnamed-1003"]


def test_without_rosters_every_operator_counts():
    recs = synthetic()
    for rid in [r for r, k in recs.kind.items() if k == catalog.ROSTER]:
        del recs.kind[rid], recs.body[rid]
    recs._known = None
    ids = catalog.item_ids(catalog.build_catalog(recs))["operator"]
    assert "rambo" in ids and "mute" in ids


def test_install_detection_order(tmp_path, monkeypatch):
    reg, steam, common = tmp_path / "reg", tmp_path / "steam", tmp_path / "common"
    other = tmp_path / "other-ubisoft-game"
    for d in (reg, steam, common, other):
        d.mkdir()
    (other / "datapc64.forge").write_bytes(b"x")  # forge files but no map archives: not Siege
    for d in (reg, steam, common):
        (d / "datapc64_pvp01_house.forge").write_bytes(b"x")
    monkeypatch.delenv("HEAT3D_R6_GAME", raising=False)
    from heat3d_ext_r6maps.app import paths

    monkeypatch.setattr(install, "registry_dirs", lambda: [tmp_path / "gone", other, reg])
    monkeypatch.setattr(paths, "steam_game_dirs", lambda name: [steam])
    monkeypatch.setattr(install, "common_dirs", lambda: [common])
    assert install.game_folder() == reg
    monkeypatch.setattr(install, "registry_dirs", lambda: [])
    assert install.game_folder() == steam
    monkeypatch.setattr(paths, "steam_game_dirs", lambda name: [])
    assert install.game_folder() == common
    assert install.game_folder(str(other)) == other  # a folder given is taken when it holds archives


def test_build_from_launcher_state(tmp_path):
    (tmp_path / "uplay_install.state").write_bytes(b"\x0a\x28" + b"2494adb3dad53552fb864066d2926bb5e7bd13a2" + b"\x10\x35")
    assert install.build(tmp_path) == "2494ADB3DAD53552FB864066D2926BB5E7BD13A2"
    (tmp_path / "uplay_install.state").write_bytes(b"junk")
    assert install.build(tmp_path) is None
    assert install.build(tmp_path / "missing") is None


def test_content_hooks(tmp_path, monkeypatch):
    game = tmp_path / "game"
    game.mkdir()
    assert standalone_spec._contents(game) == []
    (game / "datapc64.forge").write_bytes(b"scimitar\x00")
    (c,) = standalone_spec._contents(game)
    assert c.id == "catalog" and c.kind == "catalog" and c.sources == [game / "datapc64.forge"]

    out = tmp_path / "levels" / "r6"
    monkeypatch.setattr(standalone_spec, "_decompress", lambda g: None)
    monkeypatch.setattr(catalog, "read", lambda archive, d: synthetic())
    files = standalone_spec._extract_content(game, c, out, lambda t: None)
    assert files == [out / "catalog.json"]
    written = json.loads((out / "catalog.json").read_text(encoding="utf-8"))
    assert written["source"].startswith("heat3d-r6-maps ")
    assert standalone_spec._extracted_items(out) == standalone_spec._catalog_items(game)
    assert standalone_spec._extracted_items(tmp_path / "none") == {}


def test_maps_go_to_r6_and_old_outputs_count(tmp_path):
    g = standalone_spec.SPEC.games[0]
    assert g.subdir == "r6"
    out = tmp_path / "levels" / "r6"
    m = MapSource("r6_Bank", "Bank", [])
    assert all(p.parent in (out, tmp_path / "levels" / "r6siege") for p in g.existing_outputs(out, m))
    assert out / "r6_Bank.glb" in g.existing_outputs(out, m)
    assert tmp_path / "levels" / "r6siege" / "r6_Bank.glb" in g.existing_outputs(out, m)


def test_no_operators_is_an_error(tmp_path, monkeypatch):
    monkeypatch.setattr(catalog, "read", lambda archive, d: catalog.Records())
    try:
        catalog.write(tmp_path, tmp_path / "catalog.json", lambda b, n: b)
    except RuntimeError as e:
        assert "layout changed" in str(e)
    else:
        raise AssertionError("an empty catalogue must not be written")
    assert not (tmp_path / "catalog.json").exists()
