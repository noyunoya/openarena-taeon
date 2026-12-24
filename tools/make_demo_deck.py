"""Deck16][ in OpenArena's textures, for the demo's Xan fight: the geometry and lighting of the ut_deck16 port
(tools/port_ut.py) with every Unreal texture swapped for an OpenArena one.  make_demo.py calls build()."""
import io, os, zipfile
from PIL import Image

PORT = 'C:/Program Files (x86)/Steam/steamapps/common/Quake 3 Arena/baseq3/zz_ut_deck.pk3'
# the port's texture -> OpenArena's (textures/base_...); the water already draws with slime OpenArena has
SWAP = {
    'base1c': 'floor/dirt', 'base2a': 'floor/concrete', 'dceiling4': 'light/baslt4_1', 'dclgbas2': 'trim/pewter',
    'dev_hazzardstripe01a': 'trim/yellow_rustb', 'dhull2a': 'wall/basewall01', 'dmesh1am': 'floor/pjgrate1',
    'dmesh1m': 'floor/pjgrate2', 'dmflor1c': 'floor/clang_floor', 'dsewer1c': 'trim/metal2_2',
    'dslimebs': 'floor/clangdark_ow', 'dwall51': 'support/cable', 'dwalla3': 'support/plate2_5',
    'dwindow4': 'floor/manhole', 'floor8e': 'floor/clangdark', 'light5': 'light/xlight5', 'lopanelb': 'floor/proto_grill',
    'rclfbox': 'support/x_support', 'rclfbox2': 'support/x_support2', 'rclfbsb2': 'wall/bluemetal2',
    'rclfclg2': 'floor/metalbridge06', 'rclfflr9x': 'floor/diamond2c', 'rclflit2x': 'light/light5',
    'rclftrm3': 'trim/slots1_1', 'rclfwl1a': 'wall/basewall03', 'rclfwl2': 'wall/bluemetal3',
    'rclfwl3': 'wall/bluemetalsupport2', 'rclfwl5x': 'wall/basewall02', 'rclfwl7': 'wall/atech2_c',
    'rnd_lite2': 'light/proto_light'}

# the shrunk one with music and more pickups, when make_deck_small.py has made it
SMALL = 'work/deck_small/small.pk3'


def build(out, packs, levelshot=None):
    """out: the pk3 to write; packs: OpenArena's pk3s, to take the textures from"""
    files = {}
    for p in sorted(packs, key=str.upper):
        z = zipfile.ZipFile(p)
        for n in z.namelist():
            files[n.lower()] = (z, n)

    def picture(name):
        stem = name.split('/')
        stem = 'textures/base_%s/%s' % (stem[0], stem[1])
        found = next((stem + e for e in ('.tga', '.jpg', '.png') if stem + e in files), None)
        if found is None:
            matches = sorted(n for n in files if n.startswith(stem) and n.endswith(('.tga', '.jpg', '.png')))
            found = matches[0]
        z, n = files[found]
        return Image.open(io.BytesIO(z.read(n)))

    port = zipfile.ZipFile(SMALL if os.path.exists(SMALL) else PORT)
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as pk3:
        for ext in ('bsp', 'aas'):
            pk3.writestr('maps/demo_deck.' + ext, port.read('maps/ut_deck16.' + ext))
        pk3.writestr('scripts/utm_deck.shader', port.read('scripts/utm_deck.shader'))
        for n in port.namelist():
            if not n.startswith('textures/utm_deck/'):
                continue
            leaf = n.split('/')[-1][:-4]
            old = Image.open(io.BytesIO(port.read(n)))
            if leaf in SWAP:
                new = picture(SWAP[leaf]).convert(old.mode).resize(old.size, Image.LANCZOS)
            else:                                           # plain black, plain green: nothing of Unreal's to swap
                assert leaf in ('black', 'ff_green_water', 'sky'), 'no OpenArena texture chosen for ' + leaf
                new = old
            data = io.BytesIO()
            new.save(data, 'TGA')
            pk3.writestr(n, data.getvalue())
        if levelshot:
            pk3.write(levelshot, 'levelshots/demo_deck.jpg')
