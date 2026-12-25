FREEDOOMGUY  /  LIBRERANGER
Arena model set  /  11 looks

BLENDER
Open FreedoomGuy_Custom.blend or LibreRanger_Custom.blend. Use the scene
selector at the top right to change skins. Textures are packed into the files.

                     01         02     03      04        05
FreedoomGuy          Default    Red    Blue    Phobos
LibreRanger          Default    Red    Blue    Wrack     Open

LibreRanger also includes scenes 06 Zombie Red and 07 Zombie Blue. Both
use the same open head as 05 Open. Each has a separate team helmet map,
with the same zombie face across the two colors. The red and blue visored
versions remain in scenes 02 and 03.

Each project opens in a relaxed standing pose. Select the armature in the
Outliner and choose Armature Data Properties > Rest Position for the neutral
A-pose. Return to Pose Position to pose the 18-bone rig. The shoulder plates
have separate controls. Use the viewport Overlays toggle to see the bones.

Default, Red and Blue share one head mesh per character. Their material
assignments are separate. Editing the shared mesh affects all three. The
Phobos and Wrack versions have independent head meshes.

SKINS
Both team sets carry the helmet and armor color through the pants, front
and back. The default suits keep green and rust-orange fabric. Both models
have slimmer limbs and a single faceted fist with a tucked thumb per hand.

FreedoomGuy has an intact, slightly muted cobalt visor. Only Red and Blue
show a cracked lens and a single white eye beneath the glass. The helmet
shell and chin guard carry the team color. Phobos retains his original
orange helmet and intact amber visor.

LibreRanger has a smoke-tinted visor with visible eyes. The team skins tint
the crown and side plates while keeping the dark visor surround and filter.
Open uses Ranger's regular armor with an exposed face. Wrack has his own
gold-trimmed helmet, darker complexion, beard and asymmetric smile. His
unlit cigar is part of the head mesh and follows the head bone.

GEOMETRY             LOWER    UPPER    HEAD    TRIANGLES
FreedoomGuy            644      612     172        1428
Phobos                 644      612     172        1428
LibreRanger            514      546     278        1338
Open and both zombies  514      546     204        1264
Wrack                  514      546     264        1324

FILES
GLB/ contains one rigged A-pose export for each look, with embedded textures.
textures/ contains 512 x 512 PNG diffuse maps. Files ending in _head cover
the head. The corresponding body map covers both upper and lower meshes.
Source/Wrack_Zombie_Face.png contains the unwrapped 512 x 512 face paint
based on Wrack. The open_red_head and open_blue_head atlases contain the
helmet, with the face fitted to the same UVs as the original open Ranger.
Arena_Custom.png and Arena_Helmets.png show the original nine looks.
LibreRanger_Zombie.png shows the two additional skins and boot details.
Arena_Teams.png shows the matched uniforms, hand details and Wrack.
Turnarounds.png and Topology.png show the models from additional angles.

MD3
The models/players/ directories contain single-frame A-pose exports.
Each directory includes lower.md3, upper.md3, head.md3, matching .skin
files and the 512 x 512 TGA diffuse maps they reference.

  fdg_custom           default, red, blue
  fdg_phobos           default
  libreranger_custom   default, red, blue
  libreranger_open     default (human), red and blue (zombie)
  libreranger_wrack    default

Use tag_torso on lower to attach upper. Use tag_head on upper to attach
head. The right-hand attachment is tag_weapon. Preserve the paths starting
at models/players/ when integrating the .skin files into a project.
The MD3s are sources for animation. In-game use requires animated frames
and a matching animation.cfg. No gameplay animation set is included.

REFERENCES AND CREDITS
The supplied Freedoom sprites and LibreQuake player informed the character
designs. Quake III references guided proportions and the zombie look.
The new custom face follows Wrack's facial structure and shading, with
red eyes, pale skin, scars and a clenched jaw. It uses no Q3 texture pixels.
The Ranger variants adapt assets from the supplied LibreQuake player.
See LibreQuake/ for the original credits, license and accompanying notices.
