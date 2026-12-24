"""Cube MetalHeart / Sauerbraten maps (.ogz, octree) -> OpenArena.   python -I tools/port_mh.py wake5

Reads the map from the user's cube-metalheart folder (never writes there), turns its cubes into brushes and its
entities into ours, compiles with q3map2 + mbspc, and writes zz_mh_<name>.pk3 into the demo. The format follows
Sauerbraten's engine/worldio.cpp. None of the original textures are used: walls, floors and sky are OpenArena's.
Only maps in CREDITS below (licensed for non-commercial reuse with changes) will port.
"""
import glob, gzip, itertools, math, os, random, shutil, struct, subprocess, sys, zipfile
from PIL import Image

SRC = 'C:/Games/cube-metalheart/packages/base/'
DEMO = 'C:/Games/openarena-demo'
MODELS = 'C:/Games/cube-metalheart/packages/models/'
S = 4                                               # Quake units per cube unit
LONGEST = 256                                       # longer joined faces overflow q3map2's vertex limit
SINK = 4                                            # how far a liquid's surface sits below its cell's top
SKYTILE = 2048                                      # the engine can't draw a sky cut into too many pieces
# name: licence, as its own readme states it
CREDITS = {n: 'CC BY-NC-SA' for n in 'core_transfer depot eternal_valley killcore3 masdm rm5 skrdm1 wake5'.split()}
CREDITS.update({n: 'CC BY-NC' for n in 'evilness forge hidden turbulence'.split()})

# OpenArena textures by what the face does; a texture slot keeps to one of them
FLOORS = ['base_floor/concrete', 'base_floor/clangdark', 'base_floor/diamond2c', 'base_floor/proto_grill', 'base_floor/clang_floor']
WALLS = ['base_wall/basewall01', 'base_wall/basewall03', 'base_wall/basewall02', 'base_wall/bluemetal2', 'base_wall/atech2_c', 'base_wall/bluemetal3']
CEILINGS = ['base_trim/pewter', 'base_support/plate2_5', 'base_trim/metal2_2']
SKY = 'mh/sky'

# entity types (shared/ents.h, fpsgame/game.h)
LIGHT, MAPMODEL, PLAYERSTART, SPOTLIGHT = 1, 2, 3, 7
TORCH = 93                                          # its number in data/default_map_models.cfg
TELEPORT, TELEDEST, JUMPPAD = 19, 20, 23
ITEMS = {8: 'weapon_shotgun', 9: 'weapon_plasmagun', 10: 'weapon_rocketlauncher', 11: 'weapon_railgun',
         12: 'weapon_grenadelauncher', 13: 'ammo_bullets', 14: 'item_health', 15: 'item_health_mega',
         16: 'item_armor_combat', 17: 'item_armor_body', 18: 'item_quad'}


class Reader:
    def __init__(self, data): self.d, self.i = data, 0
    def take(self, n):
        out = self.d[self.i:self.i + n]; assert len(out) == n, 'the file ends early'; self.i += n; return out
    def get(self, fmt): return struct.unpack('<' + fmt, self.take(struct.calcsize('<' + fmt)))
    def u8(self): return self.take(1)[0]
    def u16(self): return self.get('H')[0]
    def i32(self): return self.get('i')[0]


def load(path):
    f = Reader(gzip.open(path).read())
    magic, version, header, size, numents, numpvs, lightmaps, blendmap, numvars, numvslots = f.get('4s9i')
    assert magic == b'OCTA' and version in (32, 33), 'map version %d is not handled' % version
    for _ in range(numvars):
        kind = f.u8(); f.take(f.u16())
        if kind == 2: f.take(f.u16())
        else: f.take(4)
    f.take(f.u8() + 1)                              # the game's name
    extra_per_ent = f.u16(); f.take(f.u16())
    assert extra_per_ent == 0
    for _ in range(f.u16()): f.u16()                # recently used textures
    ents = [f.get('3f5h2B') for _ in range(numents)]
    ents = [{'o': e[:3], 'attr': e[3:8], 'type': e[8]} for e in ents]
    while numvslots > 0:                            # texture variations: only skipped over
        changed = f.i32()
        if changed < 0: numvslots += changed; continue
        f.i32(); numvslots -= 1
        if changed & 1:
            for _ in range(f.u16()): f.take(f.u16()); f.take(16)
        for bit, n in ((1, 4), (2, 4), (3, 8), (4, 8), (5, 4), (6, 8), (7, 12)):
            if changed & (1 << bit): f.take(n)
    cubes = []                                      # (origin, size, edges or None when whole, textures)
    liquids = []                                    # (origin, size, 'water' or 'lava')

    def children(origin, size):
        for i in range(8):
            cube((origin[0] + (i & 1) * size, origin[1] + (i >> 1 & 1) * size, origin[2] + (i >> 2 & 1) * size), size)

    def cube(at, size):
        flags = f.u8(); kind = flags & 7
        if kind == 0: children(at, size // 2); return
        edges = f.take(12) if kind == 3 else None
        assert kind <= 4, 'garbage in the octree'
        tex = f.get('6H')
        if flags & 0x40:                                        # material: only water and lava are kept
            raw = f.take(1 if version <= 32 else 2)
            volume = raw[0] & 7 if version <= 32 else int.from_bytes(raw, 'little') >> 2 & 7
            if volume in (1, 2) and kind in (1, 3): liquids.append((at, size, 'water' if volume == 1 else 'lava'))
        if flags & 0x80: f.u8()
        if flags & 0x20:                                        # lighting data we have no use for
            mask = f.u8(); f.u8()
            for face in range(6):
                if not mask & (1 << face): continue
                _, _, vertmask, numverts = f.get('4B')
                n, dup = numverts & 15, numverts & 0x80
                if not n * (2 if dup else 1): continue
                xyz, uv, norm = vertmask & 0x04, vertmask & 0x40, vertmask & 0x80
                if n == 4:
                    if xyz and vertmask & 0x01: f.take(8); xyz = 0
                    if uv and vertmask & 0x02: f.take(16 if dup else 8); uv = 0
                if norm and vertmask & 0x08: f.take(2); norm = 0
                if xyz or uv or norm: f.take(n * ((4 if xyz else 0) + (4 if uv else 0) + (2 if norm else 0)))
                if dup and uv: f.take(n * 4)
        if kind == 4: children(at, size // 2); return           # a detail-reduced cube: its children are the shape
        if kind == 2 or edges: cubes.append((at, size, edges, tex))

    children((0, 0, 0), size // 2)
    return size, ents, cubes, liquids


def corners(at, size, edges):
    """the 8 corners of a pushed-about cube; an edge byte holds where it starts and ends, in eighths"""
    def get(d, a, b, end): return edges[d * 4 + b * 2 + a] >> (4 * end) & 15
    out = []
    for x, y, z in itertools.product((0, 1), repeat=3):
        p = (get(0, y, z, x), get(1, z, x, y), get(2, x, y, z))
        out.append(tuple((at[i] + p[i] * size / 8) * S for i in range(3)))
    return out


def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def hull(points):
    """outward faces of the convex hull: [(normal, three points)]"""
    pts = sorted(set(points))
    faces = {}
    for a, b, c in itertools.combinations(pts, 3):
        n = cross(sub(b, a), sub(c, a))
        length = math.sqrt(dot(n, n))
        if length < 1e-6: continue
        n = tuple(v / length for v in n)
        side = [dot(n, sub(p, a)) for p in pts]
        if max(side) > 0.01:
            if min(side) < -0.01: continue
            n, b, c = tuple(-v for v in n), c, b
        elif min(side) >= -0.01:
            return []                               # flat: no volume
        faces.setdefault((tuple(round(v, 3) for v in n), round(dot(n, a), 1)), (n, a, b, c))
    return [(n, (a, b, c)) for n, a, b, c in faces.values()]


def merge(boxes):
    """join whole cubes of the same textures: fewer, bigger brushes"""
    for axis in (0, 1, 2):
        rows = {}
        o1, o2 = [a for a in (0, 1, 2) if a != axis]
        for lo, hi, tex in boxes:
            rows.setdefault((lo[o1], hi[o1], lo[o2], hi[o2], tex), []).append((lo, hi))
        boxes = []
        for key, row in rows.items():
            row.sort(key=lambda b: b[0][axis])
            lo, hi = row[0]
            for l, h in row[1:]:
                if l[axis] == hi[axis] and h[axis] - lo[axis] <= LONGEST: hi = h
                else: boxes.append((lo, hi, key[4])); lo, hi = l, h
            boxes.append((lo, hi, key[4]))
    return boxes


def texture(slot, normal):
    if slot == 0: return SKY                        # Sauerbraten's first slot is the sky
    if normal[2] > 0.6: return FLOORS[slot % len(FLOORS)]
    if normal[2] < -0.6: return CEILINGS[slot % len(CEILINGS)]
    return WALLS[slot % len(WALLS)]


def line(n, tri, tex, detail=True, scale=0.5):
    # q3map2 wants the three points clockwise seen from outside
    a, b, c = tri
    pts = ' '.join('( %g %g %g )' % p for p in (a, c, b))
    axis = max(range(3), key=lambda i: abs(n[i]))
    axes = ('[ 0 1 0 0 ] [ 0 0 -1 0 ]', '[ 1 0 0 0 ] [ 0 0 -1 0 ]', '[ 1 0 0 0 ] [ 0 -1 0 0 ]')[axis]
    return '%s %s %s 0 %g %g %d 0 0' % (pts, tex, axes, scale, scale, 134217728 if detail else 0)


def box_brush(lo, hi, tex_of, detail=True, scale=0.5):
    out = []
    for axis in range(3):
        for sign in (-1, 1):
            i, j = (axis + 1) % 3, (axis + 2) % 3
            a = list(lo if sign < 0 else hi); b, c = list(a), list(a)
            if sign > 0: b[i] += 64; c[j] += 64
            else: b[j] += 64; c[i] += 64
            n = [0, 0, 0]; n[axis] = sign
            out.append(line(n, (tuple(a), tuple(b), tuple(c)), tex_of(axis * 2 + (sign > 0), n), detail, scale))
    return '{\n%s\n}' % '\n'.join(out)


def brushes(cubes):
    whole, odd = [], []
    for at, size, edges, tex in cubes:
        if edges is None:
            whole.append((tuple(v * S for v in at), tuple((v + size) * S for v in at), tex))
            continue
        faces = hull(corners(at, size, edges))
        if len(faces) >= 4:
            odd.append('{\n%s\n}' % '\n'.join(
                line(n, tri, texture(tex[max(range(3), key=lambda i: abs(n[i])) * 2 +
                                          (n[max(range(3), key=lambda i: abs(n[i]))] > 0)], n))
                for n, tri in faces))
    boxes = merge(whole)
    print(len(whole), 'whole cubes ->', len(boxes), 'brushes, plus', len(odd), 'shaped ones')
    return [box_brush(lo, hi, lambda face, n: texture(tex[face], n)) for lo, hi, tex in boxes] + odd


def pools(liquids):
    """water and lava: only the surface is drawn, a touch below the lip as the original does"""
    step = min(size for _, size, _ in liquids) if liquids else 1
    cells = {}
    for at, size, kind in liquids:
        for d in itertools.product(range(size // step), repeat=3):
            cells[tuple(at[i] // step + d[i] for i in range(3))] = kind
    runs = []                                       # one box per unbroken column, so no surfaces inside a pool
    for (x, y, z), kind in cells.items():
        if cells.get((x, y, z - 1)) == kind: continue
        top = z + 1
        while cells.get((x, y, top)) == kind: top += 1
        g = step * S
        runs.append(((x * g, y * g, z * g), ((x + 1) * g, (y + 1) * g, top * g), kind))
    boxes = merge(runs)
    out = []
    for lo, hi, kind in boxes:
        hi = (hi[0], hi[1], hi[2] - SINK)
        out.append(box_brush(lo, hi, lambda face, n, kind=kind: 'mh/%s%s' % (kind, '' if face == 5 else '_in'),
                             scale=1.5 if kind == 'lava' else 0.5))
    print(len(liquids), 'liquid cubes ->', len(boxes), 'pools')
    return out


def decorations(ents, pak):
    """the map models we are allowed to bring: makkE's torch (CC BY-NC-SA), each given a flame"""
    flames, placed = [], []
    torches = [e for e in ents if e['type'] == MAPMODEL and e['attr'][1] == TORCH]
    skipped = sum(e['type'] == MAPMODEL and e['attr'][1] != TORCH for e in ents)
    if skipped: print('left out', skipped, 'map models of other kinds')
    if not torches: return flames, placed
    os.makedirs(pak + '/models/mh', exist_ok=True)
    md3 = bytearray(open(MODELS + 'objects/torch/tris.md3', 'rb').read())
    surface = struct.unpack_from('<i', md3, 100)[0]
    nshaders, verts = struct.unpack_from('<i', md3, surface + 76)[0], struct.unpack_from('<i', md3, surface + 80)[0]
    at_shader = surface + struct.unpack_from('<i', md3, surface + 92)[0]
    for k in range(nshaders):
        md3[at_shader + 68 * k:at_shader + 68 * k + 64] = b'models/mh/torch'.ljust(64, b'\0')
    open(pak + '/models/mh/torch.md3', 'wb').write(md3)
    shutil.copy(MODELS + 'objects/torch/skin.jpg', pak + '/models/mh/torch.jpg')
    xyz = surface + struct.unpack_from('<i', md3, surface + 100)[0]
    points = [tuple(c / 64 for c in struct.unpack_from('<3h', md3, xyz + 8 * k)) for k in range(verts)]
    top = max(q[2] for q in points)
    head = [q for q in points if q[2] > top - 4]
    head = tuple(sum(q[i] for q in head) / len(head) for i in (0, 1))
    for e in torches:
        angle = (e['attr'][0] + 90) % 360
        o = tuple(v * S for v in e['o'])
        placed.append(ent(classname='misc_model', model='models/mh/torch.md3', origin='%.0f %.0f %.0f' % o,
                          modelscale=S, angle=angle))
        c, sn = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        x = o[0] + (head[0] * c - head[1] * sn) * S
        y = o[1] + (head[0] * sn + head[1] * c) * S
        z = o[2] + (top - 7) * S                            # sat down into the torch's head
        for dx, dy in ((1, 0), (0, 1)):                     # two crossed sheets of fire
            rows = []
            for i, u in enumerate((0, 0.5, 1)):
                rows.append('( %s )' % ' '.join('( %g %g %g %g %g )' % (x + dx * (i - 1) * 16, y + dy * (i - 1) * 16,
                            z + 52 * (1 - v), u, v) for v in (0, 0.5, 1)))
            flames.append('{\npatchDef2\n{\nmh/flame\n( 3 3 0 0 0 )\n(\n%s\n)\n}\n}' % '\n'.join(rows))
    print(len(torches), 'torches')
    return flames, placed


def paint_sky(folder, size=256):
    """our own storm sky over a red horizon (the original's evilsky states no licence)"""
    os.makedirs(folder, exist_ok=True)
    rnd = random.Random(7)
    grid = [rnd.random() for _ in range(32 ** 3)]
    def noise(x, y, z):
        xi, yi, zi = math.floor(x), math.floor(y), math.floor(z)
        xf, yf, zf = (v * v * (3 - 2 * v) for v in (x - xi, y - yi, z - zi))
        g = lambda i, j, k: grid[((xi + i) % 32) * 1024 + ((yi + j) % 32) * 32 + (zi + k) % 32]
        mix = lambda a, b, t: a + (b - a) * t
        return mix(mix(mix(g(0, 0, 0), g(1, 0, 0), xf), mix(g(0, 1, 0), g(1, 1, 0), xf), yf),
                   mix(mix(g(0, 0, 1), g(1, 0, 1), xf), mix(g(0, 1, 1), g(1, 1, 1), xf), yf), zf)
    def colour(x, y, z):
        d = math.sqrt(x * x + y * y + z * z); x, y, z = x / d, y / d, z / d
        cloud = sum(noise(x * f + 9, y * f + 9, z * f * 2 + 9) / k for f, k in ((3, 2), (6, 4), (12, 8), (24, 16))) / 0.9375
        cloud = max(0, min(1, (cloud - 0.35) * 2.4))
        base = (12 + 96 * cloud, 9 + 72 * cloud, 8 + 56 * cloud)
        glow = max(0, 1 - max(z, 0) / 0.32) ** 2            # the burning horizon
        red = (150, 40, 10)
        return tuple(int(base[i] * (1 - glow) + red[i] * glow) for i in range(3))
    faces = {'rt': lambda a, b: (1, -a, b), 'lf': lambda a, b: (-1, a, b), 'bk': lambda a, b: (a, 1, b),
             'ft': lambda a, b: (-a, -1, b), 'up': lambda a, b: (-b, -a, 1), 'dn': lambda a, b: (b, -a, -1)}
    for face, ray in faces.items():
        img = Image.new('RGB', (size, size))
        img.putdata([colour(*ray(2 * i / (size - 1) - 1, 1 - 2 * j / (size - 1))) for j in range(size) for i in range(size)])
        img.save('%s/evil_%s.tga' % (folder, face))


def ent(**kv): return '{\n' + ''.join('"%s" "%s"\n' % i for i in kv.items()) + '}'


def entities(ents, size):
    out, count = [], {}
    at = lambda o, up=0: '%.0f %.0f %.0f' % (o[0] * S, o[1] * S, o[2] * S + up)
    dests = {}
    for e in ents:
        if e['type'] == TELEDEST:
            name = 'tele%d' % e['attr'][1]
            if name not in dests:
                dests[name] = True
                out.append(ent(classname='misc_teleporter_dest', targetname=name, origin=at(e['o'], 40),
                               angle=(e['attr'][0] + 90) % 360))
    for k, e in enumerate(ents):
        t, a, o = e['type'], e['attr'], e['o']
        if t == PLAYERSTART:
            out.append(ent(classname='info_player_deathmatch', origin=at(o, 40), angle=(a[0] + 90) % 360))
        elif t in ITEMS:
            out.append(ent(classname=ITEMS[t], origin=at(o, 24)))
        elif t in (LIGHT, SPOTLIGHT):
            if t == SPOTLIGHT: continue
            radius = a[0] * S if a[0] > 0 else 600
            rgb = [max(0, c) / 255 for c in a[1:4]]
            if a[2] == 0 and a[3] == 0: rgb = [1, 1, 1]        # only the first given: a grey of that strength
            top = max(rgb) or 1
            out.append(ent(classname='light', origin=at(o), light='%.0f' % (radius * 0.6 * top),
                           _color='%.3f %.3f %.3f' % tuple(c / top for c in rgb)))
        elif t == TELEPORT and 'tele%d' % a[0] in dests:
            lo = tuple(v * S - 24 for v in o[:2]) + (o[2] * S - 24,)
            hi = tuple(v * S + 24 for v in o[:2]) + (o[2] * S + 56,)
            out.append('{\n"classname" "trigger_teleport"\n"target" "tele%d"\n%s\n}' %
                       (a[0], box_brush(lo, hi, lambda face, n: 'common/trigger', False)))
        elif t == JUMPPAD:
            # the push is a velocity; aim at the top of the arc it gives
            vz, vy, vx = a[0] * 10 * S / 4, a[1] * 10 * S / 4, a[2] * 10 * S / 4
            rise = max(a[0], 1) * 10 * S / 4
            flight = rise / 800
            target = (o[0] * S + vx * flight, o[1] * S + vy * flight, o[2] * S + rise * flight / 2)
            lo = tuple(v * S - 24 for v in o[:2]) + (o[2] * S - 8,)
            hi = tuple(v * S + 24 for v in o[:2]) + (o[2] * S + 16,)
            out.append(ent(classname='target_position', targetname='jump%d' % k, origin='%.0f %.0f %.0f' % target))
            out.append('{\n"classname" "trigger_push"\n"target" "jump%d"\n%s\n}' %
                       (k, box_brush(lo, hi, lambda face, n: 'common/trigger', False)))
        else:
            continue
        count[t] = count.get(t, 0) + 1
    print('entities by type:', count)
    return out


SHADERS = """textures/mh/sky
{
	qer_editorimage textures/base_wall/basewall01
	surfaceparm sky
	surfaceparm noimpact
	surfaceparm nolightmap
	surfaceparm nomarks
	q3map_sun 1 0.6 0.45 50 40 55
	q3map_surfacelight 45
	skyparms env/mh/evil - -
}
textures/mh/lava
{
	qer_editorimage textures/liquids/lavahell3
	q3map_lightimage textures/liquids/lavahell3
	q3map_surfacelight 140
	surfaceparm lava
	surfaceparm nonsolid
	surfaceparm trans
	surfaceparm nolightmap
	surfaceparm nomarks
	cull none
	tessSize 128
	deformVertexes wave 100 sin 1 1.5 0 0.15
	{
		map textures/liquids/lavahell4
		tcMod turb 0 0.08 0 0.04
		tcMod scroll 0.008 0.012
		rgbGen identity
	}
	{
		map textures/liquids/lavahell3
		blendFunc add
		tcMod turb 0 0.12 0.5 0.05
		tcMod scroll -0.01 0.006
		rgbGen wave sin 0.28 0.08 0 0.2
	}
}
textures/mh/water
{
	qer_editorimage textures/liquids/pool3d_3
	surfaceparm water
	surfaceparm nonsolid
	surfaceparm trans
	surfaceparm nolightmap
	surfaceparm nomarks
	cull none
	{
		map $whiteimage
		blendFunc filter
		rgbGen const ( 0.35 0.6 0.62 )
	}
	{
		map textures/liquids/pool3d_3
		blendFunc add
		tcMod scroll 0.02 0.03
		rgbGen const ( 0.05 0.14 0.16 )
	}
}
textures/mh/flame
{
	surfaceparm nonsolid
	surfaceparm trans
	surfaceparm nolightmap
	surfaceparm nomarks
	cull none
	{
		animmap 10 textures/sfx/flame1.tga textures/sfx/flame2.tga textures/sfx/flame3.tga textures/sfx/flame4.tga textures/sfx/flame5.tga textures/sfx/flame6.tga textures/sfx/flame7.tga textures/sfx/flame8.tga
		blendFunc add
		rgbGen identity
	}
}
textures/mh/lava_in
{
	surfaceparm lava
	surfaceparm nodraw
	surfaceparm nonsolid
	surfaceparm trans
	surfaceparm nolightmap
}
textures/mh/water_in
{
	surfaceparm water
	surfaceparm nodraw
	surfaceparm nonsolid
	surfaceparm trans
	surfaceparm nolightmap
}
"""


def main(name):
    assert name in CREDITS, '%s has no licence that lets us change it' % name
    size, ents, cubes, liquids = load(SRC + name + '.ogz')
    print(name, 'world', size, 'entities', len(ents), 'solid cubes', len(cubes))
    work = 'work/mh/' + name
    os.makedirs(work + '/pak/scripts', exist_ok=True); os.makedirs(work + '/maps', exist_ok=True)
    open(work + '/pak/scripts/mh.shader', 'w').write(SHADERS)
    open(work + '/pak/scripts/shaderlist.txt', 'w').write('mh\n')      # or q3map2 never reads it
    world = brushes(cubes) + pools(liquids)
    torches, placed = decorations(ents, work + '/pak')
    world += torches
    paint_sky(work + '/pak/env/mh')
    w = size * S                                    # a sky box round the whole world, so nothing leaks
    sky = lambda face, n: SKY
    for axis in range(3):
        for low in (True, False):
            lo, hi = [-64] * 3, [w + 64] * 3
            if low: hi[axis] = 0
            else: lo[axis] = w
            i, j = (a for a in (0, 1, 2) if a != axis)       # in tiles: q3map2 chokes on faces this big
            edges = [-64] + list(range(0, w, SKYTILE))[1:] + [w + 64]
            for k in range(len(edges) - 1):
                for m in range(len(edges) - 1):
                    l, h = list(lo), list(hi)
                    l[i], h[i], l[j], h[j] = edges[k], edges[k + 1], edges[m], edges[m + 1]
                    world.append(box_brush(tuple(l), tuple(h), sky, False))
    mapname = 'mh_' + name
    path = '%s/maps/%s.map' % (work, mapname)
    head = '"classname" "worldspawn"\n"message" "%s"\n"music" "music/oa04.ogg"\n"_minlight" "14"\n"mapversion" "220"\n' % name
    open(path, 'w', newline='\n').write('{\n' + head + '\n'.join(world) + '\n}\n' + '\n'.join(entities(ents, size) + placed) + '\n')
    q3map2 = [os.path.abspath('nr_dl/nr/q3map2.exe'), '-game', 'quake3', '-fs_basepath', DEMO, '-fs_game', 'baseoa',
              '-fs_pakpath', os.path.abspath(work + '/pak')]
    bsp = '%s/maps/%s.bsp' % (work, mapname)
    for step, args in (('meta', ['-meta', path]), ('vis', ['-vis', '-saveprt', '-fast', bsp]),
                       ('light', ['-light', '-fast', '-samples', '2', '-filter', '-bounce', '2', '-gamma', '1.2', '-scale', '0.9', bsp])):
        print(step, flush=True)
        with open('%s/%s.log' % (work, step), 'w') as log:
            subprocess.run(q3map2 + args, stdout=log, stderr=log, check=True)
    assert 'leaked' not in open(work + '/meta.log').read(), 'the map leaks'
    with open(work + '/aas.log', 'w') as log:
        subprocess.run([os.path.abspath('nr_dl/nr/mbspc.exe'), '-forcesidesvisible', '-bsp2aas', os.path.abspath(bsp),
                        '-output', os.path.abspath(work + '/maps')], stdout=log, stderr=log, cwd=work)
    out = DEMO + '/baseoa/zz_mh_%s.pk3' % name
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for ext in ('bsp', 'aas'):
            f = '%s/maps/%s.%s' % (work, mapname, ext)
            if os.path.exists(f): z.write(f, 'maps/%s.%s' % (mapname, ext))
            else: print('no', ext)
        z.writestr('scripts/mh.shader', SHADERS)
        for folder in ('env/mh', 'models/mh'):              # the sky, and the torch's skin
            for p in glob.glob('%s/pak/%s/*' % (work, folder)):
                if not p.endswith('.md3'): z.write(p, folder + '/' + os.path.basename(p))
        if placed: z.writestr('CREDITS_models.txt', 'Torch model and skin by Markus "makkE" Bekel, CC BY-NC-SA 2.5.\n\n' +
                              open(MODELS + 'objects/license.txt', errors='replace').read())
        z.writestr('scripts/%s.arena' % mapname, '{\n\tmap "%s"\n\tlongname "%s"\n\ttype "ffa tourney"\n}\n' % (mapname, name))
        z.writestr('CREDITS_%s.txt' % name, '%s: a Cube 2: Sauerbraten map, converted for OpenArena and retextured.\n'
                   'Licence %s; the author\'s own readme follows.\n\n' % (name, CREDITS[name]) +
                   ''.join(open(p, errors='replace').read() for p in glob.glob(SRC + name + '*.txt')))
    print('wrote', out, os.path.getsize(out) // 1024, 'KB')


if __name__ == '__main__':
    main(sys.argv[1])
