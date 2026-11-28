# Changelog

## 0.4.0

- The game is found without being named: the Ubisoft launcher's install record (the registry, read
  only), the Steam libraries, then the usual `Games` / `Ubisoft` folders; `--game` and `HEAT3D_R6_GAME`
  still win. 0.3.0 reported the game as not found unless its folder was chosen.
- The game's build (the launcher's manifest id) in `status`, so a game update is noticed.
- Maps go to `<levels>/r6`, the folder the viewer and the replay reader use (0.2.0 and 0.3.0 wrote
  `<levels>/r6siege`; maps there or untracked in `r6` are listed as built by an older version, never
  rebuilt without asking).
- `catalog`: the operators (side, weapons, gadgets), their weapons and their gadgets from the game's
  own data (`datapc64.forge`), as `<levels>/r6/catalog.json` (`3dheat-catalog`). Working names as the
  game data holds them; an operator or item without a name yet is listed as `unnamed-<id>`.
- New-content hooks for the extractor kit: the catalogue as content (`contents`, `extract_content`) and
  the install's item ids by kind (`catalog_items`: operator, weapon, gadget), so new operators and
  gadgets after a game update are listed.
- The shared app (3DHeat extractor kit) with new-content detection: `status --json` reports the content
  entries (catalogue, models) and the install's new items beside the maps, `extract --content` /
  `extract content:<id>`, and `check-new [--json] [--auto-extract]`, the unattended check that skips the
  game while it runs or updates and extracts only what is new (never replaces files).
- Maps extracted before the extract record (`.heat3d-extract.json`) existed are no longer all called
  outdated: when every output is newer than the game files it was made from it counts as current
  (`"untracked": true` in `status --json`, not recorded), otherwise outdated. A game file rewritten
  within the same second as its record is compared by its content.

## 0.3.0

- Its own icon: the 3DHeat cube with a text badge for its game (letters in 3DHeat's colours), as the
  program, window, taskbar and docs icon.
- A new window: the 3DHeat look in dark and light (follows the system, switchable), the logo and
  icon, sharp at any display scaling. Four steps: find the game (each requirement with its fix),
  choose (maps ticked when there is something to do, filters, search; jobs with their fields
  inline), work (progress, time left, cancel), done (open in 3DHeat, open the output folder, and
  for a failure what went wrong and what to do, copy details, report a problem).
- No console window on Windows: the program is a window program. From a terminal it still prints
  as before; `heat3d-r6-maps-cli.cmd` beside it waits for it in a terminal and passes its exit code.
- The update offer in the same look: Update now / Later / Skip this version, and "Update
  automatically" from the dialog.
- CI draws every page and dialog of the window (on Linux under a virtual display) and checks the
  Windows build is a window program.

## 0.2.0

- A standalone program for Windows (no Python needed), built by CI with a `SHA256SUMS` file. Without
  arguments it opens a window: the game folder you choose (nothing is searched for), what is missing (the
  folder, the Oodle library from that installation, disk space), the maps as new / changed by a game update /
  built by an older version / up to date, and building the picked ones one at a time into the 3DHeat levels
  folder (`<levels>/r6siege`).
- Each built map is recorded in `<levels>/r6siege/.heat3d-extract.json` (extractor version, size and SHA-256 of
  its archives), so maps that are new after a game update are found and only those built: `status --json`,
  `extract --new` / `--changed` / `--outdated` / `<map>...`, `--progress-json`.
- Updates ask first (update now / later / skip this version) unless automatic updates were chosen
  (`--auto-update`, the window's checkbox, or `HEAT3D_AUTO_UPDATE=1`).
- The version is written in the package (`__version__`), so the built program knows it too.
- Docs: no example install paths; you give your own folder.

## 0.1.0

- `heat3d-r6-maps`: reads your own installation of Rainbow Six Siege, for interoperability and personal analysis, and builds its maps as 3D levels for the 3DHeat viewer (formerly part of the R6 replay reader, 3DHeat-Ext-R6).
- `map`: the maps of the installation you name (`--game`) as 3D levels (`r6_<Map>.glb` + `.json`) in the replays' frame: floors, stairs and walls exact, each breakable object its own part named by the level-object id that marks' `surface` uses, the wide untextured ground plates their own part, detailed props simplified (`--full` keeps them). The map's world id names its version. Oodle comes from a library whose path you pass (`--oodle`, `HEAT3D_OODLE`); none is included or looked for.
- `check`: how far the players' feet are from the floors of a level, and how often they stand inside something.
- `unpack` and `probe`: the archives' resources as plain files on your machine, and a look inside them, for development.
- Notice: not affiliated with Ubisoft; levels stay on your machine and are not to be shared; non-commercial; no AI training; rights-holder contact.
- The updater lives in this tool's package (`heat3d_ext_r6maps.update`), checking Holdi601/3DHeat-Ext-R6-Maps.
- Docs: a documentation site (`docs/`: before you start, maps, terms, command reference), `LICENSES.md`.
- Installs with one pip line from the release zip, no Git needed; a pip install knows its version and updates itself with pip when a newer release is out.
- The version comes from the package's metadata when there is no VERSION file (a pip install).
- README: a quick start for new users.
