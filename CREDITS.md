# Credits

## OpenArena demo: Cube MetalHeart / Sauerbraten map ports

- `zz_mh_wake5.pk3`: the Sauerbraten map "wake5", CC BY-NC-SA, converted by tools/port_mh.py and retextured with OpenArena textures. The author's readme ships inside the pk3. Non-commercial only; share alike.

## OpenArena demo: MetalHeart guns (zz_mhguns.pk3)

- Revolver model and skin: Geartrooper, Cube MetalHeart, CC BY-NC 3.0. Converted to MD3; icon rendered from it. Non-commercial only.
- Revolver sound: Q009, Cube MetalHeart sound set, CC BY-SA. Converted to mono.
- Minigun (the Heavy Machinegun) model and skin: Geartrooper, CC BY-NC 3.0, barrels split off so they spin. Sound: Q009, CC BY-SA.
- Sniper rifle model and skin: Geartrooper, CC BY-NC 3.0, levelled and split into pieces. Sound: Q009, CC BY-SA.
- Seeker Launcher model and skin: Geartrooper, CC BY-NC 3.0, levelled, with the unmodelled top of the tube filled in. Sound: Q009, CC BY-SA.
- Impact Launcher model and skin: Geartrooper, CC BY-NC 3.0, far side mirrored from the near one. Sound: Q009, CC BY-SA.
- Double Barrel model and skin: Geartrooper, CC BY-NC 3.0, levelled, loose shells removed, far side mirrored. Sound: Q009, CC BY-SA.
- Muzzle flash model: OpenArena's machinegun flash (GPL).
- Game code: OpenArena 0.8.8 (GPL), with our changes in tools/oa_game.patch.
- `zz_dualpose.pk3`: two-gun torsos made by mirroring each demo fighter's own upper body (tools/make_dualpose.py). Each keeps the licence of the model it came from.
- `zz_hudheads.pk3`: the Iron Marine family's heads with the neck cut off, for the status bar (tools/make_hudheads.py). Licences of the models they came from.

## OpenArena:Taeon menu, app art and tutorial hall

- The OA emblem: OpenArena (GPL), from its textures and intro still; recoloured and corroded for the menu, app icon and tutorial.
- Tutorial hall pictures (console, screen, mirror, wiring, electricity, AGM signs): drawn by tools/demo_hall.py and tools/demo_decor.py. Sky: OpenArena textures (GPL).

## Freedoomguy, obsidian Skelebot, strogg Space Marine

- Freedoomguy (default, red, blue, phobos): Noyun's own models and skins (ep_assets/arena_models), made with Codex after the Freedoom marine sprites; animations by tools/make_fdg.py, the death copied from Freedoom's. Grunts from Freedoom (BSD, https://freedoom.github.io).
- LibreRanger, its open-face and zombie versions, and Wrack (zz_libreranger.pk3): Noyun's models, adapted from the LibreQuake player (BSD 3-Clause, Contributors to the LibreQuake project; licence in the pack's docs/librequake/); Wrack's look is after LibreQuake's and Quake III's. Their animations are LibreQuake's own player frames (ep_assets/librequake), retargeted by tools/lq_anims.py.
- Obsidian Skelebot and strogg Space Marine: reworked from OpenArena's Skelebot and Space Marine (GPL).


## Menu and touch button art

- Green menu buttons, frames and arrows: OpenArena's own art (GPL), recoloured. The wall behind the player model is our own (tools/make_taeon_menu.py).
- Android touch buttons: the themes shipped with pelya's commandergenius, recoloured at build time (tools/oa_android_folder.py).

## Touch controls (Android, in_touchLayout 1)

- The behaviour follows engine/client/input/in_touch.c from Xash3D FWGS (https://github.com/FWGS/xash3d-fwgs), "touchscreen support prototype" by mittorn, GPLv3 or later. Our code: tools/android/touch/cl_touch.c, GPLv3 or later, so the app built with it is distributed under GPLv3.

## Temple Of Notre Dame (early Expansion, in EntityPlus/)

- EntityPlus by Eraser (TheEnginesOfCreation) and contributors: https://github.com/TheEnginesOfCreation/EntityPlus .
  Its assets are CC BY-NC 4.0, some CC BY-NC-SA 3.0; their licence files are in EntityPlus/docs/. Its code is Quake III's, GPL.
- zz_temple.pk3 is EntityPlus's example map rebuilt with our changes (tools/make_temple.py); our code changes are in
  tools/ep_temple.patch, against EntityPlus 1.1.11.
- Heavy Machinegun: the Cube MetalHeart minigun (CC BY-NC 3.0 model, CC BY-SA sound). Obsidian and Strogg: reworked
  from OpenArena's Skelebot and Space Marine (GPL).
- zz_zdemo_menu.pk3: the Expansion's menu, its picture taken in the Temple.
