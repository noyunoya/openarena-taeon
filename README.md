# OpenArena:Taeon

A demo-style single player ladder for OpenArena, with a green menu, new screens between tiers, extra fighters,
Freedoomguy, and an Android build you can add your own files to.

**[Read the manual](manual/OpenArena-Taeon_manual.pdf)**: fighters, Arena Lords, arenas, weapons, powerups and the story so far.

**Heads up:** the demo only has Tier 0 (the tutorial) and Tier 1 for now.

New in 0.1.0: an **early version of the Expansion, Temple Of Notre Dame**, comes with the game: press EXPANSION on the main menu. It has its own menu. Its textures, secrets and cutscenes are not
finished, and it has not been tried on a phone yet.

This repository holds the build scripts, our changes to other projects' source, and Freedoomguy. It holds **no game
data**: the scripts build the packs from your own copy of OpenArena and from the free packs named in CREDITS.md.

- `tools/make_demo.py`: builds the PC demo.
- `tools/oa_ui.patch`, `tools/oa_game.patch`: changes to https://github.com/OpenArena/gamecode, branch `oa-0.8.8`.
- `tools/make_temple.py`, `tools/make_temple_menu.py`, `tools/ep_temple.patch`: the Temple, its menu, and our changes
  to https://github.com/TheEnginesOfCreation/EntityPlus 1.1.11.
- `tools/build_oa_android.sh`, `tools/oa_android_folder.py`, `tools/android/`: the Android app, built from
  https://github.com/pelya/commandergenius (commit 7c75c47).
- `tools/make_fdg.py`, `tools/lq_anims.py`, `ep_assets/arena_models/`: the Freedoomguy and LibreRanger player models; the Rangers move with LibreQuake's own animations (`ep_assets/librequake/`, BSD).

The scripts expect the game folders under `C:/Games/`; edit the paths at the top of each script to match yours.
Some need tools that are not included (ffmpeg, the Quake III mod compilers in `ep_src/bin`, Blender's numpy).

## Licence

The Android app includes touch controls under GPL-3.0-or-later (COPYING.GPL3, CREDITS.md), so the APK is GPL-3.0.
Other code and patches: GPL-2.0-or-later, as the OpenArena and ioquake3 code they change (commandergenius keeps its own
licences). Art and sound: see CREDITS.md.
