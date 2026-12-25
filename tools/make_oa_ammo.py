"""EntityPlus's own ammo boxes redone as OpenArena's: the same crate with its blinking lights and a triangle
emblem (OpenArena, GPL), a new emblem and light colour for each of ours.  files() -> {name in a pk3: data}

The Team Arena three are simply OpenArena's own boxes, put back over EntityPlus's."""
import io, struct, zipfile
from PIL import Image, ImageChops, ImageDraw
import make_temple_models as m

DEMO = 'C:/Games/openarena-demo/'
BOX = 'models/powerups/ammo/machinegunam.md3'


def shape(draw):
    """a pictogram drawn at four times the size, then smoothed down to 128 x 128"""
    mask = Image.new('L', (512, 512))
    d = ImageDraw.Draw(mask)
    at = lambda pts: [(x * 4, y * 4) for x, y in pts]
    draw(lambda pts, v=255: d.polygon(at(pts), fill=v), lambda box, v=255: d.ellipse([c * 4 for c in box], fill=v))
    return mask.resize((128, 128), Image.LANCZOS)


def rounds(poly, oval):
    """three fat rounds in a belt"""
    for x, top in ((48, 54), (64, 46), (80, 54)):
        poly([(x - 6, 66), (x - 4, top + 6), (x, top), (x + 4, top + 6), (x + 6, 66)])
        poly([(x - 6, 69), (x + 6, 69), (x + 6, 97), (x - 6, 97)])
    poly([(37, 77), (91, 77), (91, 87), (37, 87)], 0)
    poly([(37, 79), (91, 79), (91, 85), (37, 85)])


def cell(poly, oval):
    """a charge cell with a bolt on it"""
    poly([(48, 55), (80, 55), (80, 98), (48, 98)])
    poly([(57, 48), (71, 48), (71, 55), (57, 55)])
    poly([(53, 60), (75, 60), (75, 93), (53, 93)], 0)
    poly([(68, 61), (56, 79), (64, 79), (59, 92), (73, 73), (65, 73)])


def slime(poly, oval):
    """a fat drop and two splashes"""
    poly([(64, 42), (81, 74), (47, 74)])
    oval((46, 60, 82, 96))
    oval((55, 72, 63, 86), 0)
    oval((31, 84, 45, 98))
    oval((85, 82, 97, 94))


def flame(poly, oval):
    poly([(66, 40), (80, 62), (76, 66), (84, 74), (84, 84), (78, 94), (64, 99), (50, 94), (44, 84), (45, 72), (54, 58), (57, 68), (62, 62)])
    poly([(64, 70), (73, 84), (70, 92), (64, 94), (57, 90), (56, 83)], 0)


# our box's name in EntityPlus: (short name, colour, pictogram, its 2D icon)
OURS = {
    'hmgam': ('hmg', (255, 172, 36), rounds, 'icons/ammo_hmg'),
    'ep_pulse': ('pulse', (0, 222, 255), cell, 'icons/icona_ep_pulse'),
    'ep_slime': ('slime', (146, 255, 32), slime, 'icons/icona_ep_slime'),
    'fuelam': ('fuel', (255, 92, 10), flame, 'icons/icona_fuel'),
}
TEAM_ARENA = ('chaingunam', 'nailgunam', 'proxmineam')


def emblem(colour, pictogram):
    """OpenArena's triangle, emptied, coloured, with our picture in it -> (on black for the crate, cut out for icons)"""
    base = m.picture('models/powerups/ammo/machammo2')
    light = ImageChops.lighter(ImageChops.lighter(base.getchannel('R'), base.getchannel('G')), base.getchannel('B'))
    ImageDraw.Draw(light).polygon([(64, 24), (110, 103), (108, 105), (20, 105), (18, 103)], fill=0)
    light = ImageChops.lighter(light, shape(pictogram))
    flat = Image.merge('RGB', [light.point(lambda v, c=c: v * c // 255) for c in colour])
    cut = Image.new('RGBA', light.size, colour + (0,))
    cut.putalpha(light)
    return flat, cut


def renamed(data, names):
    """the md3 with its shader names changed, everything else untouched"""
    out = bytearray(data)
    count, = struct.unpack_from('<i', data, 84)
    o, = struct.unpack_from('<i', data, 100)
    for _ in range(count):
        shaders, = struct.unpack_from('<i', data, o + 76)
        first, = struct.unpack_from('<i', data, o + 92)
        for i in range(shaders):
            at = o + first + 68 * i
            old = data[at:at + 64].split(b'\0')[0].decode()
            out[at:at + 64] = names.get(old, old).encode().ljust(64, b'\0')
        o += struct.unpack_from('<i', data, o + 104)[0]
    return bytes(out)


def targa(im):
    data = io.BytesIO()
    im.save(data, 'TGA')
    return data.getvalue()


def files():
    have = set()
    for n in ('zz_coop_weapons', 'zz_ql_hmg', 'zz_ta_guns'):
        have |= set(zipfile.ZipFile('%sEntityPlus/%s.pk3' % (DEMO, n)).namelist())
    spots = lambda stem: ['models/powerups/ammo/%s%s.md3' % (stem, lod) for lod in ('', '_1', '_2')
                          if not lod or 'models/powerups/ammo/%s%s.md3' % (stem, lod) in have]
    out, shader = {}, ''
    for theirs, (short, colour, pictogram, icon) in OURS.items():
        crate, plate = 'models/powerups/ammo/t_%s' % short, 'models/powerups/ammo/t_%s2' % short
        box = renamed(m.read(BOX), {'models/powerups/ammo/machammo': crate, 'models/powerups/ammo/machammo2': plate})
        for spot in spots(theirs):
            out[spot] = box
        flat, cut = emblem(colour, pictogram)
        out[plate + '.tga'] = targa(flat)
        out[icon + '.tga'] = targa(cut)
        glow = ' '.join('%.2f' % (c / 255) for c in colour)
        shader += ('%s\n{\n\t{\n\t\tmap models/powerups/ammo/ammobox.tga\n\t\trgbGen lightingDiffuse\n\t}\n'
                   '\t{\n\t\tmap models/powerups/ammo/ammolights.tga\n\t\tblendfunc blend\n\t\trgbGen const ( %s )\n'
                   '\t\talphaGen wave sawtooth 0 1 0 1\n\t}\n}\n\n%s\n{\n\t{\n\t\tmap %s.tga\n\t\trgbGen identity\n\t}\n}\n\n'
                   % (crate, glow, plate, plate))
    for stem in TEAM_ARENA:
        for spot in spots(stem):
            out[spot] = m.read('models/powerups/ammo/%s.md3' % stem)
    out['scripts/zz_temple_ammo.shader'] = shader.encode()
    return out
