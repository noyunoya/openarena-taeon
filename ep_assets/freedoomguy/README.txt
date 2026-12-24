FREEDOOMGUY   /   ARENA PLAYER MODEL

Open Freedoomguy.blend for the editable model. The scene selector at the top
right switches between 01 Freedoomguy and 02 Phobos. The scenes share the
same mesh data, UVs and skeleton. Both diffuse maps are packed into the file.

Model
-----
The character stands 56 units high in a neutral A-pose. The arms are set about
30 degrees below horizontal. Three triangulated meshes form one character.

    lower       444 triangles     hips, belt, legs and boots
    upper       580 triangles     torso, back plate, shoulders, arms and hands
    head        172 triangles     helmet, visor and jaw guard
    total     1,196 triangles     656 mesh vertices before export splits

The default skin follows the attached Freedoom sprites. The Phobos-inspired
skin uses orange armor, a gold visor and darker metal on the limbs. Both
512 x 512 diffuse maps contain the lighting accents, grime and panel lines.
Mirrored limbs share UV space. Some caps and plate rims reuse swatches.

Posing in Blender
-----------------
Enable Viewport Overlays, select the Freedoomguy armature in the Outliner and
enter Pose Mode. Enable In Front in the armature viewport display settings
to see bones through the armor. The 16-bone FK rig uses rigid weights for
the separate pieces. The root moves the entire figure. Both scenes use the
same pose. Check the joint overlaps when creating extreme poses.

Attachment tags are hidden in the Outliner for a clean opening view.
The source is Z-up and faces -Y. It was saved in Blender 5.2.6. Both GLBs
include the rig and an embedded texture for interchange.

MD3 rest pose
-------------
The models/players/freedoomguy folder contains the three single-frame MD3
segments, two 24-bit TGA maps and default and phobos skin mappings. Keep the
models directory in place for relative texture paths. The MD3 files face +X
and use +Z up. The soles are 24 units below the lower origin.

Attach upper to tag_torso on lower. Attach head to tag_head on upper.
The tag_weapon locator on upper marks the right hand in the rest pose.

These files are an animation starting point. For gameplay, author and bake the
player animations, align the weapon in those poses and supply a matching
animation.cfg. The package has no gameplay clips or game installation scripts.

The preview and turnaround show the actual textured geometry. PNG copies of
the diffuse maps are in textures for repainting.