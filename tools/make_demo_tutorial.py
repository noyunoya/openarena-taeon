"""Tier 0 of the demo: OpenArena's long tutorial (Neon_Knight, GPL) cut down to part of its arena, left to
rot (demo_decay.py), for a Quake III style first fight against one bot, with our own small starting room: a shotgun, armour,
green health, and fighters you will meet later standing in tubes.  Rebuilt from the map source
that ships with the tutorial.  Used by make_demo.py."""
import io, math, os, random, re, shutil, struct, subprocess, sys, zipfile
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mapkit, demo_decay as decay, demo_decor as decor, demo_hall as hall, demo_lessons as lessons

PACK = 'C:/Games/openarena-0.8.8/baseoa/z_oat_tutorial1-a5v3.pk3'
DEMO = 'C:/Games/openarena-demo/'
MAP = 'demo_tutorial'
X0, Y0, Z0, X1, Y1, Z1 = 2704, -1400, 640, 3344, -824, 864        # inside of the starting room, clear of the arena
FLOOR, WALL, CEIL = 'evil8_floor/e8clangfloor01', 'evil8_wall/e8_mtlwall2', 'evil8_base/e8_base1c'
TRIM, BASE, LAMP = 'evil8_trim/e8beam01', 'evil8_trim/e8bolttrim', 'evil8_trim/e8trimlight2_red'


# ---- the source map --------------------------------------------------------------------------------

def read_map(text):
    """-> [(keys, [brush and patch blocks])]"""
    ents, depth, keys, prims, block = [], 0, None, None, []
    for line in text.replace('\r', '').split('\n'):
        t = line.strip()
        if t.startswith('//'): continue
        if t == '{':
            depth += 1
            if depth == 1: keys, prims = {}, []
            elif depth >= 3: block.append(t)          # a patch's own braces
            continue
        elif t == '}':
            depth -= 1
            if depth == 0: ents.append((keys, prims)); continue
            if depth == 1: prims.append('\n'.join(block)); block = []
            else: block.append(t)
            continue
        if depth == 1:
            kv = re.match(r'"([^"]*)"\s+"([^"]*)"', t)
            if kv: keys[kv.group(1)] = kv.group(2)
        elif depth >= 2:
            block.append(t)
    return ents


def middle(prim):
    pts = [tuple(map(float, m)) for m in re.findall(r'\(\s*(-?[\d.]+) (-?[\d.]+) (-?[\d.]+)(?: -?[\d.]+ -?[\d.]+)?\s*\)', prim)]
    return tuple(sum(p[a] for p in pts) / len(pts) for a in range(3))


def old_place(p):
    """the lesson corridor, and the little room the lessons dropped you in"""
    return p[0] < -1500 or (1080 < p[0] < 1560 and -1040 < p[1] < -520 and p[2] > 300)


def arena_only(ents):
    out, arena_first = [], True
    rng = random.Random(7)
    for keys, prims in ents:
        kind = keys['classname']
        if kind == 'worldspawn':
            keys.update(message='Tutorial', _minlight='18', _ambient='16', _color='0.75 0.85 0.55')
            out.append((keys, [p for p in prims if not old_place(middle(p)) and not decay.grate(p)])); continue
        if kind == 'func_group':                        # most of the arena's detail is grouped
            prims = [p for p in prims if not old_place(middle(p)) and not decay.grate(p)]
            if prims: out.append((keys, prims))
            continue
        if kind.startswith(('target_', 'trigger_', 'func_', 'misc_teleporter_dest')): continue
        if 'origin' in keys:
            at = tuple(map(float, keys['origin'].split()))
            if old_place(at): continue
            if kind.startswith('item_health'): continue                    # health is for the starting room only
            if kind.startswith(('item_', 'weapon_', 'ammo_', 'info_player_deathmatch')) and not decay.inside(at[0], at[1]): continue
            if kind == 'item_armor_body': keys['origin'] = '0 8 0'          # out on the catwalk
        if not decay.dim(keys, rng): continue
        if kind == 'info_player_deathmatch':
            if keys.get('gametype') == 'single': continue
            for k in ('notsingle', 'nobots', 'nohumans', 'gametype', 'target', 'targetname', 'spawnflags'): keys.pop(k, None)
            if arena_first and at[0] < 0 and at[1] > 900:                    # your opponent starts across the hub
                keys.update(spawnflags='1', nohumans='1'); arena_first = False
        out.append((keys, prims))
    out.append(({'classname': 'misc_teleporter_dest', 'origin': '-384 -384 16', 'angle': '45', 'targetname': 'into_arena'}, []))
    for x, y in ((1024, 128), (1024, 1420)):
        out.append(({'classname': 'info_player_deathmatch', 'origin': '%d %d 16' % (x, y)}, []))
    for x, y in ((0, 160), (0, -160), (160, 160), (-160, -100)):           # the acid lights the hub from below
        out.append(({'classname': 'light', 'origin': '%d %d -40' % (x, y), 'light': '120', '_color': '0.45 1 0.1'}, []))
    # high risk, high reward: the chaingun sits on a stump out over the acid, a jump from the middle of the pit
    for kind, x, y, z in (('weapon_chaingun', -116, 0, -8), ('ammo_belt', 0, 34, -8), ('item_armor_shard', 0, -150, -8), ('item_armor_shard', 0, -120, -8),
                          ('ammo_belt', -250, 0, 0)):
        keys = {'classname': kind, 'origin': '%d %d %d' % (x, y, z)}
        if kind == 'weapon_chaingun':             # hidden until its button is pressed, and once per press
            keys.update(targetname='chaingun_release', wait='-1')
        out.append((keys, []))
    assert not arena_first, 'no start for the bot'
    return out


# ---- the starting room -----------------------------------------------------------------------------

def box(x0, y0, z0, x1, y1, z1, tex, faces=None):
    return mapkit.box(x0, y0, z0, x1, y1, z1, tex, faces).strip()[1:-1].strip()


def brush(text):
    return '\n'.join(l for l in text.split('\n') if l)


def prism(cx, cy, r, z0, z1, side, cap='common/nodraw', sides=8):
    """an upright many-sided column"""
    pts = [(round(cx + r * math.cos((i + .5) * math.tau / sides)), round(cy + r * math.sin((i + .5) * math.tau / sides))) for i in range(sides)]
    mid = (cx, cy, (z0 + z1) / 2)

    def face(a, b, c, tex):                       # wound so that (c-a)x(b-a) points out of the column
        u, v = [c[i] - a[i] for i in range(3)], [b[i] - a[i] for i in range(3)]
        n = (u[1]*v[2] - u[2]*v[1], u[2]*v[0] - u[0]*v[2], u[0]*v[1] - u[1]*v[0])
        if sum(n[i] * (a[i] - mid[i]) for i in range(3)) < 0: b, c = c, b
        return '%s %s %s %s 0 0 0 0.5 0.5 0 0 0' % (*('( %d %d %d )' % p for p in (a, b, c)), tex)
    lines = [face((*pts[i], z0), (*pts[(i + 1) % sides], z0), (*pts[i], z1), side) for i in range(sides)]
    for z in (z0, z1):
        lines.append(face((*pts[0], z), (*pts[sides // 3], z), (*pts[2 * sides // 3], z), cap))
    return '\n'.join(lines)


def spark(x, y, z, shader):
    """a little square that always turns to face you"""
    return box(x, y - 11, z - 11, x + 1, y + 11, z + 11, 'common/nodraw', {'x1': shader})


def room(said):
    """-> (world brushes, entities)"""
    W = 'common/caulk'
    world = [box(X0 - 16, Y0 - 16, Z0 - 16, X1 + 16, Y1 + 16, Z0, W, {'z1': FLOOR}),
             box(X0 - 16, Y0, Z0, X0, Y1, Z1, W, {'x1': WALL}), box(X1, Y0, Z0, X1 + 16, Y1, Z1, W, {'x0': WALL}),
             box(X0, Y0 - 16, Z0, X1, Y0, Z1, W, {'y1': WALL}), box(X0, Y1, Z0, X1, Y1 + 16, Z1, W, {'y0': WALL})]
    cx = (X0 + X1) // 2
    roof, torn, sky_light = hall.skylight(box, X0, Y0, Z0, X1, Y1, Z1, CEIL, WALL)
    world += roof + decor.detail(torn)
    for x in (X0, X1 - 8):                                  # a red light strip high on each side wall
        world.append(box(x, Y0 + 32, Z0 + 176, x + 8, Y1 - 32, Z0 + 184, LAMP))
    world.append(decor.pool(box, cx - 60, Y1 - 6, Z0 - 10, cx + 60, Y1, Z0 + 134, 'y0', 'demo/portal_gate'))    # round, sunk into the floor
    ents = [({'classname': 'trigger_teleport', 'target': 'into_arena'}, [box(cx - 56, Y1 - 10, Z0, cx + 56, Y1 - 6, Z0 + 128, 'common/trigger')])]
    # the door across the gate: stays shut until the target is shot, then sinks and stays down
    ents.append(({'classname': 'func_door', 'targetname': 'target', 'angle': '-2', 'lip': '0', 'wait': '100000'},
                 [box(cx - 66, Y1 - 24, Z0, cx + 66, Y1 - 22, Z0 + 138, 'demo/rust/evil8_base_e8metal03b')]))
    point = lambda cls, x, y, z, **kw: ents.append((dict(classname=cls, origin='%d %d %d' % (x, y, z), **kw), []))
    point('info_player_deathmatch', cx, Y0 + 64, Z0 + 32, angle='90', spawnflags='1', nobots='1')
    point('weapon_shotgun', cx, Y0 + 184, Z0 + 16)
    ax, ay = cx - 140, Y0 + 324                                  # the armor's plinth, across the hall from the terminal: eight sided like the tubes'
    world += decor.detail([prism(ax, ay, 46, Z0, Z0 + 8, BASE, TRIM),          # a low step round the foot
                           prism(ax, ay, 30, Z0 + 8, Z0 + 32, BASE, BASE),     # the waist
                           prism(ax, ay, 38, Z0 + 32, Z0 + 38, TRIM, 'demo/pad')])
    world += decor.detail(decor.hoop((ax, ay, Z0 + 8), 34, 34, 'z', 0, 3, 3, LAMP, sides=16))
    for dy in (-12, 12):                                        # and its power lead, run off to the wall
        world += decor.detail([decor.strut((ax - 40, ay + dy, Z0 + 3), (X0 + 56, ay + dy * 2, Z0 + 3), 3, TRIM)])
    point('item_armor_combat', cx - 140, Y0 + 324, Z0 + 54)
    jump_world, jump_ents = lessons.jump_spot(box, said, cx - 140, Y0 + 248, Z0)
    world += jump_world
    ents += jump_ents
    for dx in (-72, -24, 24, 72):
        point('item_health_small', cx + dx, Y0 + 424, Z0 + 16)
    for dx in (-48, 48):
        point('ammo_shells', cx + dx, Y0 + 184, Z0 + 16)

    for name, x, y, face in (('skelebot', X0 + 72, Y0 + 232, 0), ('xray', X1 - 72, Y0 + 232, 180),
                             ('krusade', X0 + 72, Y0 + 408, 0), (None, X1 - 72, Y0 + 408, 180)):
        world.append(prism(x, y, 42, Z0, Z0 + 16, BASE, 'demo/pad'))                 # plinth and cap
        world.append(prism(x, y, 42, Z0 + 112, Z0 + 128, BASE, TRIM))
        world.append(prism(x, y, 12, Z0 + 128, Z1, TRIM, TRIM))                      # the feed pipe to the ceiling
        ents.append(({'classname': 'func_group'}, [prism(x, y, 38, Z0 + 16, Z0 + 112, 'common/playerclip', 'common/playerclip')]))
        if name:
            world.append(prism(x, y, 34, Z0 + 16, Z0 + 112, 'demo/tube_glass'))
            point('misc_model', x, y, Z0 + 40, model='models/demo/tube_%s.md3' % name, angle=str(face))
            point('light', x, y, Z0 + 106, light='110', _color='0.35 1 0.55')
            fx = x + (20 if face == 0 else -20)                                       # sparks off the worked-on side
            world.append(spark(fx, y - 9, Z0 + 62, 'demo/spark_a'))
            world.append(spark(fx - (6 if face == 0 else -6), y + 13, Z0 + 38, 'demo/spark_b'))
        else:                                                                        # one of them got out
            for i, h in enumerate((30, 14, 22, 8, 40, 18)):
                a = (i + .5) * math.tau / 8 + (math.pi if face == 0 else 0)
                sx, sy = x + 31 * math.cos(a), y + 31 * math.sin(a)
                world.append(prism(sx, sy, 6, Z0 + 16, Z0 + 16 + h, 'demo/tube_glass', sides=3))
            point('light', x, y, Z0 + 106, light='90', _color='1 0.15 0.1')
            world.append(spark(x, y, Z0 + 108, 'demo/spark_b'))
    ents += sky_light
    fittings, screens, more_ents = hall.hall(box, spark, X0, Y0, Z0, X1, Y1, Z1)
    world += decor.detail(fittings + screens)
    ents += [(k, decor.detail(p) if p else p) for k, p in more_ents]
    extra_world, extra_ents = lessons.furniture(box, said, X0, Y0, Z0, X1, Y1)
    world += extra_world
    ents += extra_ents
    for y in (Y0 + 80, Y0 + 300, Y1 - 80):
        point('light', cx, y, Z1 - 32, light='170', _color='1 0.93 0.85')
    point('light', cx, Y1 - 48, Z0 + 80, light='130', _color='1 0.3 0.2')
    return world, ents


# ---- the chaingun's button and the portals in the dead ends ------------------------------------------

PORTAL_ENDS = (5, 3)                # the bulkheads with a portal, on the side you find once you are past the fallen one


def extras(brushes):
    """-> (world brushes, entities)"""
    world, ents, ends = [], [], []
    for n in PORTAL_ENDS:
        axis, a, b, at = decay.SEALS[n]
        u = (a + b) // 2
        spot = lambda across, out: (across, at + out) if axis == 'y' else (at + out, across)
        side = -next(k for k in (1, -1) if decay.inside(*spot(u, k * 60)))          # the face the arena does not see
        floor = int(decay.floor_at(brushes, *spot(u, side * 60), 120))
        angle = (90 if side > 0 else 270) if axis == 'y' else (0 if side > 0 else 180)

        def slab(u0, u1, d0, d1, z0, z1, tex, spot=spot, side=side):
            (x0, y0), (x1, y1) = spot(u0, side * d0), spot(u1, side * d1)
            return box(min(x0, x1), min(y0, y1), z0, max(x0, x1), max(y0, y1), z1, tex)
        ends.append((spot(u, side * 110), floor, angle, slab(a + 40, b - 40, 22, 48, floor, floor + 128, 'common/trigger')))
        (x0, y0), (x1, y1) = spot(u - 66, side * 23), spot(u + 66, side * 25)
        face = ('y1' if side > 0 else 'y0') if axis == 'y' else ('x1' if side > 0 else 'x0')
        world.append(decor.pool(box, min(x0, x1), min(y0, y1), floor - 8, max(x0, x1), max(y0, y1), floor + 140, face, 'demo/portal_far'))
        # a round frame proud of the pool, with a lit ring inside it
        for r0, r1, near, thick, tex in ((0, 14, 24, 12, 'demo/metal'), (-2, 3, 36, 3, 'demo/glow')):
            hx, hy = spot(u, near if side > 0 else -near - thick)
            world += decor.detail(decor.hoop((hx, hy, floor + 66), 62, 72, axis, r0, r1, thick, tex, floor=floor))
        for kind, across, out in ((('item_armor_combat', 0, 200), ('ammo_shells', -60, 170), ('ammo_shells', 60, 170)) if n == 5 else
                                  (('item_armor_shard', -48, 180), ('item_armor_shard', 48, 180), ('ammo_bullets', 0, 220))):
            x, y = spot(u + across, side * out)
            ents.append(({'classname': kind, 'origin': '%d %d %d' % (x, y, floor + 24)}, []))
        print('portal', axis, at, 'floor', floor, 'faces', angle)
    for here, there, name in ((0, 1, 'portal_a'), (1, 0, 'portal_b')):
        (x, y), floor, angle, _ = ends[there]
        ents.append(({'classname': 'trigger_teleport', 'target': name}, [ends[here][3]]))
        ents.append(({'classname': 'misc_teleporter_dest', 'targetname': name, 'angle': str(angle),
                      'origin': '%d %d %d' % (x, y, floor + 32)}, []))
    stand = int(decay.floor_at(brushes, 1024, 1590, 120))
    ents.append(({'classname': 'weapon_revolver', 'origin': '1024 1590 %d' % (stand + 24)}, []))
    for dx in (-56, 56):                                                        # its rounds, either side
        x = 1024 + dx
        ents.append(({'classname': 'ammo_revolver', 'origin': '%d 1590 %d' % (x, int(decay.floor_at(brushes, x, 1590, 120)) + 24)}, []))
    for x, y in ((-176, 72), (1024, 1520)):                                     # some more health out in the arena
        ents.append(({'classname': 'item_health', 'origin': '%d %d %d' % (x, y, int(decay.floor_at(brushes, x, y, 120)) + 24)}, []))
    print('revolver floor', stand)
    floor = int(decay.floor_at(brushes, -236, 72, 120))
    ents.append(({'classname': 'func_button', 'angle': '-2', 'lip': '4', 'wait': '30', 'target': 'chaingun_release'},
                 [box(-252, 56, floor, -220, 88, floor + 28, 'demo/rust/evil8_floor_e8warning256')]))
    print('button floor', floor)
    return world, ents


# ---- the fighters in the tubes ---------------------------------------------------------------------

def tags(d, frame):
    n, = struct.unpack_from('<i', d, 80); o, = struct.unpack_from('<i', d, 96)
    res = {}
    for i in range(n):
        p = o + (frame * n + i) * 112
        v = struct.unpack_from('<12f', d, p + 64)
        unit = lambda a: tuple(c / (math.sqrt(sum(x * x for x in a)) or 1) for c in a)   # as the renderer does
        res[d[p:p + 64].split(b'\0')[0].decode()] = (v[:3], (unit(v[3:6]), unit(v[6:9]), unit(v[9:12])))
    return res


def apply(t, v, move=True):
    o, ax = t
    return tuple((o[k] if move else 0) + sum(ax[i][k] * v[i] for i in range(3)) for k in range(3))


def compose(a, b):
    return apply(a, b[0]), tuple(apply(a, x, False) for x in b[1])


def pitched(t, deg):
    """the same place, nodding forward"""
    c, n = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return compose(t, ((0, 0, 0), ((c, 0, -n), (0, 1, 0), (n, 0, c))))


HOLES = ((.72, .50), (.60, .82), (.34, .30), (.66, .12))       # height and width, as fractions of the body


def damage(body, images):
    """shoot the plating full of holes, on copies of the skins; -> a glow layer for each copy"""
    random.seed(len(body))
    every = [p for s in body for p in s['points']]
    lo, hi = [min(a) for a in zip(*every)], [max(a) for a in zip(*every)]
    glows = {k: Image.new('RGB', im.size) for k, im in images.items()}
    for high, across in HOLES:
        aim = (hi[0], lo[1] + across * (hi[1] - lo[1]), lo[2] + high * (hi[2] - lo[2]))
        best = None
        for s in body:
            for tri in s['tris']:
                mid = [sum(s['points'][v][a] for v in tri) / 3 for a in range(3)]
                far = (mid[1] - aim[1]) ** 2 + (mid[2] - aim[2]) ** 2 + .15 * (mid[0] - aim[0]) ** 2    # the front, if it can
                if best is None or far < best[0]: best = (far, s, tri)
        _, s, tri = best
        im, glow = images[s['tex']], glows[s['tex']]
        w, h = im.size
        x, y = (sum(s['st'][v][a] for v in tri) / 3 % 1 * size for a, size in ((0, w), (1, h)))
        r = w / 17
        edge = [(x + r * random.uniform(.55, 1.25) * math.cos(i * math.tau / 11),
                 y + r * random.uniform(.55, 1.25) * math.sin(i * math.tau / 11)) for i in range(11)]
        ImageDraw.Draw(im).polygon(edge, fill=(8, 7, 6), outline=(150, 140, 125))
        d = ImageDraw.Draw(glow)
        d.line(edge + edge[:1], fill=(255, 140, 30), width=max(2, int(r / 3)))
        for _ in range(3):                                      # live wiring inside
            d.line([(x + random.uniform(-r, r) * .6, y + random.uniform(-r, r) * .6) for _ in range(3)], fill=(60, 220, 255), width=max(1, w // 128))
    return glows


def standing(name, out, dead=False, head_off=False):
    """one fighter from the demo's own packs, slumped in for repairs and welded into a single one-frame model.
    Writes it with its holed skins into out and returns the shaders for them."""
    packs = [zipfile.ZipFile(DEMO + 'baseoa/' + f) for f in sorted(os.listdir(DEMO + 'baseoa')) if f.endswith('.pk3')]
    root = 'models/players/%s/' % name

    def read(n, need=True):
        for z in reversed(packs):                   # the game does not care about capitals
            real = next((x for x in z.namelist() if x.lower() == n.lower()), None)
            if real: return z.read(real)
        if need: raise SystemExit('missing ' + n)

    def picture(path):
        stem = os.path.splitext(path)[0]
        data = read(path, False) or read(stem + '.tga', False) or read(stem + '.jpg', False) or read(stem + '.png')
        return Image.open(io.BytesIO(data)).convert('RGB').resize((256, 256), Image.LANCZOS)
    rows = [l.split() for l in read(root + 'animation.cfg').decode('latin-1').splitlines() if l.strip()[:1].isdigit()]
    torso, legs = int(rows[11][0]), int(rows[22][0]) - (int(rows[13][0]) - int(rows[6][0]))
    lower, upper, head = (read(root + p + '.md3') for p in ('lower', 'upper', 'head'))
    ident = ((0, 0, 0), ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
    if dead: torso = legs = int(rows[1][0])                     # lying as they fell
    chest = pitched(compose(ident, tags(lower, legs)['tag_torso']), 0 if dead else 34)
    neck = pitched(compose(chest, tags(upper, torso)['tag_head']), 0 if dead else 36)
    body, images, names = [], {}, {}
    for part, d, frame, t in (('lower', lower, legs, ident), ('upper', upper, torso, chest), ('head', head, 0, neck))[:2 if head_off else 3]:
        skin = dict(l.strip().split(',', 1) for l in read(root + part + '_default.skin').decode('latin-1').split('\n') if ',' in l)
        n, = struct.unpack_from('<i', d, 84); o, = struct.unpack_from('<i', d, 100)
        for _ in range(n):
            nv, nt, ot, _, ost, ov, end = struct.unpack_from('<7i', d, o + 80)
            surf = d[o + 4:o + 68].split(b'\0')[0].decode()
            xyz, points = b'', []
            for i in range(nv):
                x, y, z, lng, lat = struct.unpack_from('<3h2B', d, o + ov + (frame * nv + i) * 8)
                la, ln = lat * math.tau / 255, lng * math.tau / 255
                p = apply(t, (x / 64, y / 64, z / 64))
                m = apply(t, (math.cos(la) * math.sin(ln), math.sin(la) * math.sin(ln), math.cos(ln)), False)
                points.append(p)
                xyz += struct.pack('<3h2B', *(int(round(c * 64)) for c in p),
                                   int(round(math.acos(max(-1, min(1, m[2]))) * 255 / math.tau)) & 255,
                                   int(round(math.atan2(m[1], m[0]) * 255 / math.tau)) & 255)
            tex = skin.get(surf, '').strip()
            if tex:
                if dead and part == 'head':                     # its own copy, so the face can be taken away
                    tex += '#face'
                if tex not in names:
                    names[tex] = 'models/demo/tube_%s%s%s_%d' % ('dead_' if dead else '', name, '_nh' if head_off else '', len(names))
                    images[tex] = picture(tex.split('#')[0])
                    if dead:                                    # nobody should recognise who they will meet later
                        if tex.endswith('#face'):
                            images[tex] = images[tex].resize((6, 6), Image.BILINEAR).resize((256, 256), Image.BILINEAR)
                        images[tex] = images[tex].convert('L').convert('RGB').point(lambda v: v * (16 if tex.endswith('#face') else 30) // 100)
                body.append({'surf': surf, 'tex': tex, 'nv': nv, 'nt': nt, 'xyz': xyz, 'points': points,
                             'raw_tris': d[o + ot:o + ot + 12 * nt], 'raw_st': d[o + ost:o + ost + 8 * nv],
                             'tris': [struct.unpack_from('<3i', d, o + ot + 12 * i) for i in range(nt)],
                             'st': [struct.unpack_from('<2f', d, o + ost + 8 * i) for i in range(nv)]})
            o += end

    glows, shaders = damage(body, images), ''
    if dead:                                                    # and nothing left alight on them
        glows = {k: Image.new('RGB', g.size) for k, g in glows.items()}
    model = ('dead_' if dead else '') + name + ('_headless' if head_off else '')
    for tex, new in names.items():
        images[tex].save(out + '/' + new + '.tga')
        glows[tex].save(out + '/' + new + '_glow.tga')
        shaders += """
%s
{
	{
		map %s.tga
		rgbGen exactVertex
	}
	{
		map %s_glow.tga
		blendfunc add
		rgbGen wave sin 0.75 0.25 0 0.7
	}
}
""" % (new, new, new)

    blob = []
    for s in body:
        a, b = 108, 176
        c = b + len(s['raw_tris']); e = c + len(s['raw_st'])
        blob.append(b'IDP3' + s['surf'].encode().ljust(64, b'\0') + struct.pack('<10i', 0, 1, 1, s['nv'], s['nt'], b, a, c, e, e + len(s['xyz']))
                    + (names[s['tex']] + '.tga').encode().ljust(64, b'\0') + struct.pack('<i', 0) + s['raw_tris'] + s['raw_st'] + s['xyz'])
    data = b''.join(blob)
    frame = struct.pack('<10f', -40, -40, -24, 40, 40, 48, 0, 0, 0, 64) + b'stand'.ljust(16, b'\0')
    header = b'IDP3' + struct.pack('<i', 15) + name.encode().ljust(64, b'\0') + struct.pack('<9i', 0, 1, 0, len(blob), 0, 108, 164, 164, 164 + len(data))
    open(out + '/models/demo/tube_%s.md3' % model, 'wb').write(header + frame + data)
    return shaders


# ---- the Assassin's way in -------------------------------------------------------------------------

def shaft(said):
    """-> (world brushes, entities): the second fight of Tier 0 starts with a long drop down a lit tube into a portal,
    which puts you out in the arena.  The fall gives the bot time to arrive; the line is said as you go through."""
    cx, cy, r = (X0 + X1) // 2, (Y0 + Y1) // 2, 96
    top = Z0 + 2000
    wall = lambda x0, y0, x1, y1, face: box(x0, y0, Z0 - 16, x1, y1, top + 16, 'common/caulk', {face: WALL})
    world = [wall(cx - r - 16, cy - r - 16, cx - r, cy + r + 16, 'x1'), wall(cx + r, cy - r - 16, cx + r + 16, cy + r + 16, 'x0'),
             wall(cx - r, cy - r - 16, cx + r, cy - r, 'y1'), wall(cx - r, cy + r, cx + r, cy + r + 16, 'y0'),
             box(cx - r, cy - r, Z0 - 16, cx + r, cy + r, Z0, 'common/caulk', {'z1': FLOOR}),
             box(cx - r, cy - r, top, cx + r, cy + r, top + 16, 'common/caulk', {'z0': CEIL})]
    ents, trim = [], []
    for sx, sy in ((-1, -1), (-1, 1), (1, -1), (1, 1)):                      # ribs in the corners, so it reads as a tube
        x, y = cx + sx * (r - 14), cy + sy * (r - 14)
        world.append(prism(x, y, 20, Z0, top, TRIM, TRIM))
    for n, z in enumerate(range(Z0 + 150, top - 120, 170)):                  # rings of light rushing past
        trim += decor.hoop((cx, cy, z), r - 12, r - 12, 'z', 0, 7, 6, 'demo/glow' if n % 2 else LAMP, sides=16)
        ents.append(({'classname': 'light', 'origin': '%d %d %d' % (cx, cy, z + 30), 'light': '150',
                      '_color': '0.3 1 0.5' if n % 2 else '1 0.35 0.2'}, []))
        side = 1 if n % 4 < 2 else -1
        trim.append(spark(cx - side * (r - 8), cy + (-30 if n % 2 else 30), z + 80, 'demo/spark_a' if n % 2 else 'demo/spark_b'))
    for dx, dy in ((r - 3, 0), (-r + 1, 0), (0, r - 3), (0, -r + 1)):        # lit seams running the whole way down
        trim.append(box(cx + dx, cy + dy, Z0 + 24, cx + dx + 2, cy + dy + 2, top - 40, 'demo/glow'))
    for x0, y0, x1, y1, face in ((-r + 2, -40, -r + 3, 40, 'x1'), (r - 3, -40, r - 2, 40, 'x0'),
                                 (-40, -r + 2, 40, -r + 3, 'y1'), (-40, r - 3, 40, r - 2, 'y0')):      # energy streaming up past you
        trim.append(box(cx + x0, cy + y0, Z0 + 4, cx + x1, cy + y1, top - 4, 'common/nodraw', {face: 'demo/warp'}))
    trim.append(decor.fitted(box, cx - 80, cy - 80, Z0, cx + 80, cy + 80, Z0 + 2, 'demo/portal', 'common/nodraw', ('z1',)))
    trim += decor.hoop((cx, cy, Z0 + 4), 84, 84, 'z', 0, 9, 6, 'demo/metal', sides=16)
    for z in (Z0 + 24, Z0 + 90):
        ents.append(({'classname': 'light', 'origin': '%d %d %d' % (cx, cy, z), 'light': '190', '_color': '1 0.45 0.15'}, []))
    world += decor.detail(trim)
    ents.append(({'classname': 'info_player_deathmatch', 'origin': '%d %d %d' % (cx, cy, top - 80), 'angle': '90',
                  'spawnflags': '1', 'nobots': '1'}, []))
    mouth = [box(cx - r, cy - r, Z0 + 4, cx + r, cy + r, Z0 + 120, 'common/trigger')]      # caught before you can hit the floor
    ents.append(({'classname': 'trigger_teleport', 'target': 'into_arena'}, mouth))
    ents.append(({'classname': 'trigger_multiple', 'target': 'assassin', 'wait': '-1'}, mouth))
    ents += lessons.play('assassin', said, (cx, cy, Z0 + 140), .4)
    return world, ents


# ---- build -----------------------------------------------------------------------------------------

def pictures():
    """the glass of the tubes and the swirl in the gate"""
    random.seed(5)
    glass = Image.new('RGB', (128, 128), (6, 16, 14))
    d = ImageDraw.Draw(glass)
    for x, w, c in ((18, 7, (60, 110, 100)), (34, 2, (90, 150, 140)), (86, 12, (30, 60, 56)), (112, 3, (70, 120, 110))):
        d.rectangle((x, 0, x + w, 127), fill=c)
    swirl = Image.new('RGB', (128, 128))
    d = ImageDraw.Draw(swirl)
    for _ in range(260):
        x, y, r = random.randrange(128), random.randrange(128), random.randint(2, 11)
        c = random.choice(((150, 20, 8), (220, 70, 12), (90, 6, 4), (255, 170, 60)))
        for ox in (-128, 0, 128):                       # so it repeats without a seam
            for oy in (-128, 0, 128): d.ellipse((x + ox - r, y + oy - r, x + ox + r, y + oy + r), fill=c)
    pics = {'glass': glass.filter(ImageFilter.GaussianBlur(2)), 'portal': swirl.filter(ImageFilter.GaussianBlur(3))}
    grate = Image.new('RGB', (64, 64), (45, 150, 105))        # a lit grate under each robot
    d = ImageDraw.Draw(grate)
    for k in range(0, 64, 8): d.rectangle((k, 0, k + 2, 63), fill=(10, 40, 32))
    pics['pad'] = grate
    for n in range(8):                                        # a burst every so often, dark in between
        im = Image.new('RGB', (64, 64))
        d = ImageDraw.Draw(im)
        if n in (0, 1, 4):
            for _ in range(14 if n != 1 else 8):
                a, r0 = random.uniform(0, math.tau), random.uniform(0, 8)
                r1 = r0 + random.uniform(6, 24 if n != 1 else 30)
                d.line((32 + r0 * math.cos(a), 32 + r0 * math.sin(a), 32 + r1 * math.cos(a), 32 + r1 * math.sin(a)),
                       fill=random.choice(((255, 230, 150), (255, 170, 60), (170, 225, 255))), width=1)
            if n != 1: d.ellipse((28, 28, 36, 36), fill=(255, 250, 220))
        pics['spark%d' % n] = im
    return pics


# the compiler has no definition for these two, and would build them as solid walls of test pattern
MISSING = """textures/common/playerclip
{
	surfaceparm nodraw
	surfaceparm nolightmap
	surfaceparm nomarks
	surfaceparm trans
	surfaceparm nonsolid
	surfaceparm playerclip
}

textures/common/lavacaulk
{
	surfaceparm nodraw
	surfaceparm nolightmap
	surfaceparm nomarks
	surfaceparm trans
	surfaceparm slime
}
"""

# (the leading lines matter: the game joins all shader files, and the one before can swallow our first line)
SHADER = """
// the demo's own

textures/demo/warp
{
	surfaceparm nolightmap
	surfaceparm nonsolid
	surfaceparm trans
	surfaceparm nomarks
	cull none
	{
		map textures/demo/portal.tga
		blendfunc add
		tcMod scale 2 0.5
		tcMod scroll 0.05 -1.8
		rgbGen wave sin 0.55 0.15 0 0.6
	}
	{
		map textures/demo/glass.tga
		blendfunc add
		tcMod scale 3 0.25
		tcMod scroll -0.03 -3.2
	}
}

textures/demo/tube_glass
{
	qer_trans 0.3
	surfaceparm trans
	surfaceparm nonsolid
	surfaceparm nolightmap
	cull none
	{
		map textures/demo/glass.tga
		blendfunc add
		tcGen environment
	}
}

textures/demo/pad
{
	surfaceparm nomarks
	q3map_surfacelight 120
	{
		map textures/demo/pad.tga
		rgbGen wave sin 0.8 0.2 0 0.7
	}
}

textures/demo/spark_a
{
	surfaceparm nolightmap
	surfaceparm nonsolid
	surfaceparm trans
	deformVertexes autosprite
	cull none
	{
		animMap 11 textures/demo/spark0.tga textures/demo/spark1.tga textures/demo/spark2.tga textures/demo/spark3.tga textures/demo/spark4.tga textures/demo/spark5.tga textures/demo/spark6.tga textures/demo/spark7.tga
		blendfunc add
	}
}

textures/demo/spark_b
{
	surfaceparm nolightmap
	surfaceparm nonsolid
	surfaceparm trans
	deformVertexes autosprite
	cull none
	{
		animMap 7 textures/demo/spark3.tga textures/demo/spark5.tga textures/demo/spark6.tga textures/demo/spark0.tga textures/demo/spark7.tga textures/demo/spark2.tga textures/demo/spark5.tga textures/demo/spark4.tga
		blendfunc add
	}
}

textures/demo/portal
{
	surfaceparm nolightmap
	surfaceparm nonsolid
	surfaceparm trans
	q3map_surfacelight 300
	{
		map textures/demo/portal.tga
		tcMod scroll 0.04 0.3
	}
	{
		map textures/demo/portal.tga
		blendfunc add
		tcMod rotate 25
	}
}
"""


def make(out_pk3):
    src = zipfile.ZipFile(PACK)
    work = os.path.abspath('work/demo_tutorial'); shutil.rmtree(work, ignore_errors=True)
    extra = work + '/q3'                                    # what the compiler needs beyond the demo's own packs
    os.makedirs(extra + '/scripts'); os.makedirs(extra + '/textures/demo'); os.makedirs(extra + '/models/demo')
    for n, im in list(pictures().items()) + list(decor.pictures().items()) + list(hall.pictures(DEMO).items()): im.save(extra + '/textures/demo/%s.tga' % n)
    base = zipfile.ZipFile(DEMO + 'baseoa/pak0.pk3').read('scripts/shaderlist.txt').decode('latin-1')
    have = {n.lower() for f in os.listdir(DEMO + 'baseoa') if f.endswith('.pk3') for n in zipfile.ZipFile(DEMO + 'baseoa/' + f).namelist()}
    names = [n for n in base.split() if 'scripts/%s.shader' % n.lower() in have]        # the compiler stops at a missing one
    for n in base.split():                                  # it also reads the game's own list: fill its gaps
        if 'scripts/%s.shader' % n.lower() not in have:
            open(extra + '/scripts/%s.shader' % n, 'w').write('// listed by the game, never shipped\n')
    open(extra + '/scripts/shaderlist.txt', 'w').write('\n'.join(names + ['itembases', 'demo_tutorial']) + '\n')
    open(extra + '/scripts/itembases.shader', 'wb').write(src.read('scripts/itembases.shader'))
    for i in src.infolist():
        if i.filename.startswith(('textures/', 'models/')) and not i.is_dir():
            src.extract(i, extra)
    shaders = SHADER + ''.join(standing(name, extra) for name in ('skelebot', 'xray', 'krusade'))
    shaders += ''.join(standing(name, extra, dead=True) for name in sorted({b[0] for b in decor.BODIES} | {f[0] for f in decor.TUTORIAL_FALLEN if f[4]}))
    shaders += ''.join(standing(name, extra, dead=True, head_off=True) for name in sorted({f[0] for f in decor.TUTORIAL_FALLEN if not f[4]})) + decor.SHADER + hall.SHADER
    ents = arena_only(read_map(src.read('sources/oat_tutorial1.map').decode('latin-1')))
    used = {'evil8_base/e8metal03b', 'evil8_trim/e8bolttrim', 'evil8_trim/e8beam01', 'evil8_floor/e8warning256'}
    ents = [(keys, [decay.repaint(p, used) for p in prims]) for keys, prims in ents]
    packs = [zipfile.ZipFile(DEMO + 'baseoa/' + f) for f in sorted(os.listdir(DEMO + 'baseoa')) if f.endswith('.pk3')] + [src]
    shaders += decay.textures(used, packs, extra) + lessons.SHADER
    open(extra + '/scripts/demo_tutorial.shader', 'w').write(shaders + MISSING)
    said = lessons.voices(extra)
    for n, im in lessons.pictures().items(): im.save(extra + '/textures/demo/%s.tga' % n)
    arena = ents
    for name in (MAP, 'demo_assassin'):
        ents = [(dict(keys), list(prims)) for keys, prims in arena]
        world, more = shaft(said) if name != MAP else room(said)
        world += decay.bulkheads(box) + decay.pit(box)
        world += decay.rubble(prism, decay.solids([p for keys, prims in ents if keys['classname'] in ('worldspawn', 'func_group') for p in prims] + [brush(b) for b in world]))
        portals, gadgets = extras(decay.solids([p for keys, prims in ents if keys['classname'] in ('worldspawn', 'func_group') for p in prims]))
        world += portals
        more += gadgets
        floors = decay.solids([p for keys, prims in ents if keys['classname'] in ('worldspawn', 'func_group') for p in prims] + [brush(b) for b in world])
        junk, fallen = decor.arena(box, prism, floors, decay.floor_at)
        world += decor.detail(junk)
        more += fallen
        if name == MAP:                                         # the lesson room's own furnishings
          world += decor.detail(decor.room(box, prism, X0, Y0, Z0, X1, Y1, Z1))
          machine, lamps = decor.gate(box, spark, (X0 + X1) // 2, Y1, Z0, Z1)
          world += decor.detail(machine)
          more += lamps
          scars, bodies = decor.ruin(box, X0, Y0, Z0, X1, Y1)
          world += decor.detail(scars + decor.branding(box, X0, Y0, Z0, X1, Y1))
          more += bodies
          came, hum = decor.arrival(box, prism, spark, (X0 + X1) // 2, Y0 + 64, Z0, Y0)
          world += decor.detail(came)
          more += hum
        ents[0][1].extend(brush(b) for b in world)
        more.sort(key=lambda e: e[0]['classname'] != 'info_player_deathmatch')
        text = ''
        for keys, prims in ents[:1] + more + ents[1:]:          # our spawn comes first, so you start in the room
            text += '{\n' + ''.join('"%s" "%s"\n' % kv for kv in keys.items()) + ''.join('{\n%s\n}\n' % p for p in prims) + '}\n'
        path = '%s/%s.map' % (work, name)
        open(path, 'w', newline='\n').write(text)

        q3map2 = [os.path.abspath('nr_dl/nr/q3map2.exe'), '-game', 'quake3', '-fs_basepath', DEMO.rstrip('/'), '-fs_game', 'baseoa', '-fs_pakpath', extra]
        bsp = '%s/%s.bsp' % (work, name)
        for step, args in (('meta', ['-meta', path]), ('vis', ['-vis', '-saveprt', bsp]),
                           ('light', ['-light', '-fast', '-dirty', '-filter', '-patchshadows', '-bounce', '2', '-gamma', '1.5', '-samples', '2', bsp])):
            with open('%s/%s_%s.log' % (work, name, step), 'w') as log:
                subprocess.run(q3map2 + args, stdout=log, stderr=log, check=True)
        assert 'leaked' not in open('%s/%s_meta.log' % (work, name)).read(), 'the map leaks'
        subprocess.run([os.path.abspath('nr_dl/nr/mbspc.exe'), '-forcesidesvisible', '-bsp2aas', bsp, '-output', work],
                       cwd=work, check=True, capture_output=True)


    bsp = '%s/%s.bsp' % (work, MAP)

    with zipfile.ZipFile(out_pk3, 'w', zipfile.ZIP_DEFLATED) as out:
        out.write(bsp, 'maps/%s.bsp' % MAP)
        out.write('%s/%s.aas' % (work, MAP), 'maps/%s.aas' % MAP)
        out.writestr('scripts/demo_tutorial.shader', shaders)
        for folder in ('textures/demo', 'textures/demo/rust', 'models/demo', 'sound/demo'):
            for f in sorted(os.listdir(extra + '/' + folder)):
                if f.endswith(('.tga', '.wav')): out.write('%s/%s/%s' % (extra, folder, f), '%s/%s' % (folder, f))
        for i in src.infolist():
            if i.filename.startswith(('textures/', 'models/', 'COPYING')) or i.filename == 'scripts/itembases.shader':
                if not i.is_dir(): out.writestr(i.filename, src.read(i))
        shot = io.BytesIO()                                   # our own picture of the arena, for the menus
        Image.open('tools/demo_tutorial_shot.jpg').convert('RGB').resize((512, 512), Image.LANCZOS).save(shot, 'TGA')
        room_shot = io.BytesIO()                              # Khrome's fight shows the lesson room, the Assassin's the arena
        Image.open('tools/demo_room_shot.jpg').convert('RGB').resize((512, 512), Image.LANCZOS).save(room_shot, 'TGA')
        out.writestr('levelshots/%s.tga' % MAP, room_shot.getvalue())
        out.writestr('levelshots/demo_assassin.tga', shot.getvalue())
        out.write('%s/demo_assassin.bsp' % work, 'maps/demo_assassin.bsp')
        out.write('%s/demo_assassin.aas' % work, 'maps/demo_assassin.aas')
