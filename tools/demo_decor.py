"""Dressing for the demo's tutorial: barrels, crates and dead fighters in the arena, and more to look at in the
starting room.  Used by make_demo_tutorial.py."""
import math, random, re
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import demo_decay as decay

STEEL, BAND, BEAM = 'demo/barrel', 'demo/rust/evil8_trim_e8bolttrim', 'demo/rust/evil8_trim_e8beam01'


def pictures():
    """the side of a barrel and of a crate"""
    rng = random.Random(9)
    barrel = Image.new('RGB', (64, 64), (74, 92, 40))
    d = ImageDraw.Draw(barrel)
    for x in range(-64, 64, 16): d.polygon([(x, 40), (x + 8, 40), (x + 20, 28), (x + 12, 28)], fill=(196, 160, 30))
    for _ in range(420):
        x, y = rng.randrange(64), rng.randrange(64)
        d.line((x, y, x, y + rng.randrange(5)), fill=rng.choice(((92, 48, 20), (60, 32, 16), (38, 44, 24))))
    soft = Image.frombytes('L', (128, 128), bytes(rng.randrange(256) for _ in range(128 * 128))).filter(ImageFilter.GaussianBlur(3))
    metal = Image.merge('RGB', [soft.point(lambda v, k=k: max(0, min(255, k + (v - 128) // 2))) for k in (62, 60, 60)])
    return {'barrel': barrel, 'crate': crate_side(), 'pcb': board(), 'metal': metal,
            'wire': Image.new('RGB', (16, 16), (34, 30, 30)), 'glow': Image.new('RGB', (16, 16), (90, 225, 255)),
            'oval': oval(), 'agm_transit': agm('TRANSIT\nDIVISION', wide=3), 'agm_gate': agm('GATE 0', wide=3),
            'agm_labs': agm('ARENA\nLABS'), 'agm_badge': agm('', wide=1), 'agm_floor': agm('PROPERTY', stencil=True), 'scorch': damage('scorch', 3), 'claw': damage('claw', 5), 'blood': damage('blood', 8), 'ripple_gate': ripple((30, 190, 255), (190, 255, 240), 2), 'ripple_far': ripple((170, 60, 255), (255, 170, 250), 7)}


def crate_side():
    rng = random.Random(4)
    n = 256
    im = Image.new('RGB', (n, n), (104, 76, 42))
    d = ImageDraw.Draw(im)

    def plank(box, along):
        x0, y0, x1, y1 = box
        tone = rng.randint(-10, 10)
        d.rectangle(box, fill=(112 + tone, 82 + tone, 46 + tone), outline=(48, 33, 18), width=2)
        for _ in range(26):                                     # grain
            if along == 'x':
                y, x = rng.randint(y0 + 3, y1 - 3), rng.randint(x0, x1 - 20)
                d.line((x, y, min(x1 - 2, x + rng.randint(14, 90)), y + rng.randint(-1, 1)), fill=rng.choice(((88, 62, 34), (134, 101, 60))))
            else:
                x, y = rng.randint(x0 + 3, x1 - 3), rng.randint(y0, y1 - 20)
                d.line((x, y, x + rng.randint(-1, 1), min(y1 - 2, y + rng.randint(14, 90))), fill=rng.choice(((88, 62, 34), (134, 101, 60))))
    for k in range(5): plank((20 + k * 43, 20, 62 + k * 43, 235), 'y')
    for o in range(-13, 14):                                    # the diagonal brace
        d.line((26, 229 + o, 229 + o, 26), fill=(126, 94, 54), width=2)
    d.line((26, 215, 215, 26), fill=(50, 34, 18), width=3); d.line((40, 229, 229, 40), fill=(50, 34, 18), width=3)
    for box_, along in (((0, 0, 255, 26), 'x'), ((0, 229, 255, 255), 'x'), ((0, 26, 26, 229), 'y'), ((229, 26, 255, 229), 'y')):
        plank(box_, along)
    for x, y in ((0, 0), (206, 0), (0, 206), (206, 206)):      # iron corners and their bolts
        d.rectangle((x, y, x + 49, y + 49), fill=(74, 76, 78), outline=(30, 30, 32), width=3)
        for bx, by in ((13, 13), (36, 13), (13, 36), (36, 36)):
            d.ellipse((x + bx - 5, y + by - 5, x + bx + 5, y + by + 5), fill=(160, 160, 156), outline=(34, 34, 36), width=2)
    return im


def board():
    """a circuit board"""
    rng = random.Random(12)
    im = Image.new('RGB', (256, 256), (10, 62, 40))
    d = ImageDraw.Draw(im)
    for _ in range(70):                                         # traces, at right angles and forty five degrees
        x, y = rng.randrange(8, 248, 8), rng.randrange(8, 248, 8)
        line = [(x, y)]
        for _ in range(3):
            step = rng.randrange(16, 56, 8)
            dx, dy = rng.choice(((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1)))
            x, y = x + dx * step, y + dy * step
            line.append((x, y))
        d.line(line, fill=(46, 150, 92), width=3)
        for px, py in (line[0], line[-1]): d.ellipse((px - 4, py - 4, px + 4, py + 4), fill=(214, 178, 80), outline=(10, 62, 40))
    for _ in range(9):                                          # chips and their legs
        x, y, w, h = rng.randrange(20, 190), rng.randrange(20, 200), rng.randrange(28, 58), rng.randrange(18, 40)
        for k in range(x + 4, x + w - 2, 7): d.rectangle((k, y - 5, k + 3, y + h + 5), fill=(188, 188, 180))
        d.rectangle((x, y, x + w, y + h), fill=(22, 22, 26), outline=(70, 70, 76))
        d.ellipse((x + 4, y + 4, x + 9, y + 9), fill=(120, 120, 130))
    for _ in range(14):
        x, y = rng.randrange(10, 240), rng.randrange(10, 240)
        d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=rng.choice(((255, 90, 60), (90, 235, 255), (255, 210, 70))))
    d.rectangle((0, 0, 255, 255), outline=(120, 120, 112), width=7)
    return im


def oval():
    """the pool of a portal: solid in the middle, soft at the rim, clear outside"""
    n = 256
    mask = Image.new('L', (n, n))
    ImageDraw.Draw(mask).ellipse((6, 6, n - 7, n - 7), fill=255)
    im = Image.new('RGBA', (n, n), (8, 10, 24, 0))
    im.putalpha(mask.filter(ImageFilter.GaussianBlur(3)))
    return im


def ripple(deep, bright, seed):
    """liquid turning about its middle: wavering arms and rings, gone to black by the rim so it can rotate"""
    rng = random.Random(seed)
    n = 256
    wob = [Image.frombytes('L', (16, 16), bytes(rng.randrange(256) for _ in range(256))).resize((n, n), Image.BICUBIC).load() for _ in range(2)]
    im = Image.new('RGB', (n, n))
    px = im.load()
    for y in range(n):
        for x in range(n):
            dx, dy = (x - 127.5) / 127.5, (y - 127.5) / 127.5
            r = math.hypot(dx, dy)
            if r >= 1:
                continue
            a = math.atan2(dy, dx) + (wob[0][x, y] - 128) / 170
            arm = .5 + .5 * math.sin(a * 3 + r * 11 + (wob[1][x, y] - 128) / 45)
            band = .5 + .5 * math.sin(r * 24 - a * 2 + (wob[0][x, y] - 128) / 30)
            heart = max(0, 1 - r * 3.2)
            fade = min(1, (1 - r) * 3.5)
            px[x, y] = tuple(min(255, int(fade * (d * (.18 + .7 * arm) + b * (band ** 6 * .75 + heart * 1.4)))) for d, b in zip(deep, bright))
    return im


def pool(box, x0, y0, z0, x1, y1, z1, face, tex):
    """an oval of liquid on one face of a thin brush"""
    return fitted(box, x0, y0, z0, x1, y1, z1, tex, rest='common/nodraw', faces=(face,))


def damage(kind, seed):
    """what was done to a wall: 'scorch' is a burst of soot, 'claw' deep scrapes, 'blood' a splash that ran"""
    rng = random.Random(seed)
    n = 256
    mask, colour = Image.new('L', (n, n)), Image.new('RGB', (n, n), (10, 8, 6))
    d = ImageDraw.Draw(mask)
    if kind == 'scorch':
        for _ in range(260):
            a, r = rng.uniform(0, math.tau), abs(rng.gauss(0, 42))
            x, y, s = 128 + r * math.cos(a), 128 + r * math.sin(a) * .9, rng.uniform(5, 22) * max(.25, 1 - r / 120)
            d.ellipse((x - s, y - s, x + s, y + s), fill=rng.randint(120, 235))
        for _ in range(38):                                     # streaks thrown outward
            a, r = rng.uniform(0, math.tau), rng.uniform(40, 70)
            d.line((128 + r * math.cos(a), 128 + r * math.sin(a), 128 + (r + rng.uniform(15, 55)) * math.cos(a),
                    128 + (r + 30) * math.sin(a)), fill=rng.randint(80, 190), width=rng.randint(2, 6))
        mask = mask.filter(ImageFilter.GaussianBlur(4))
    elif kind == 'claw':
        bright = ImageDraw.Draw(colour)
        for k in range(4):
            x, y = 50 + k * 42 + rng.randint(-8, 8), 30 + rng.randint(-10, 30)
            path = [(x + j * 9 + rng.randint(-5, 5), y + j * 36 + rng.randint(-6, 6)) for j in range(6)]
            d.line(path, fill=235, width=9)
            bright.line([(a + 3, b) for a, b in path], fill=(176, 170, 158), width=3)     # bare metal along one lip
        mask = mask.filter(ImageFilter.GaussianBlur(1))
    else:
        colour = Image.new('RGB', (n, n), (84, 6, 6))
        for _ in range(150):
            a, r = rng.uniform(0, math.tau), abs(rng.gauss(0, 30))
            x, y, s = 128 + r * math.cos(a), 92 + r * math.sin(a), rng.uniform(2, 17) * max(.2, 1 - r / 90)
            d.ellipse((x - s, y - s, x + s, y + s), fill=rng.randint(170, 245))
        for _ in range(9):
            x, y = rng.randint(92, 168), rng.randint(92, 118)
            end = y + rng.randint(40, 130)
            d.line((x, y, x, end), fill=215, width=rng.randint(3, 7)); d.ellipse((x - 4, end - 4, x + 4, end + 5), fill=230)
        mask = mask.filter(ImageFilter.GaussianBlur(1.2))
    im = colour.convert('RGBA'); im.putalpha(mask)
    return im


def mark(box, wall, at, z, size, tex, x0, x1, y0, y1):
    """a picture of damage on one of the room's four walls, 'at' along it and z up"""
    r = size // 2
    if wall in ('west', 'east'):
        a, b = (x0, x0 + 1) if wall == 'west' else (x1 - 1, x1)
        return pool(box, a, at - r, z - r, b, at + r, z + r, 'x1' if wall == 'west' else 'x0', tex)
    a, b = (y0, y0 + 1) if wall == 'south' else (y1 - 1, y1)
    return pool(box, at - r, a, z - r, at + r, b, z + r, 'y1' if wall == 'south' else 'y0', tex)


def agm(words, stencil=False, wide=2):
    """the company's mark: a hexagon round its initials, 'words' beside it, worn.  Drawn wide, stored square.
    stencil: paint alone, clear round it, for floors and bare walls"""
    rng = random.Random(len(words) * 7 + wide)
    w, h = 256 * wide, 256
    paint_, ground = (226, 164, 30), (26, 28, 32)
    im = Image.new('RGB', (w, h), ground)
    mask = Image.new('L', (w, h), 0 if stencil else 255)
    for target, ink in ((ImageDraw.Draw(im), paint_), (ImageDraw.Draw(mask), 255)):
        hexagon = [(128 + 112 * math.cos(math.tau * (k + .5) / 6), 128 + 112 * math.sin(math.tau * (k + .5) / 6)) for k in range(6)]
        target.line(hexagon + hexagon[:2], fill=ink, width=16, joint='curve')
        target.text((128, 130), 'AGM', fill=ink, anchor='mm', font=ImageFont.load_default(84))
        if wide > 1:
            lines = words.split('\n')
            size = min(int((w - 290) / (.62 * max(map(len, lines)))), 76)
            for i, line in enumerate(lines):
                target.text((270 + (w - 290) / 2, 128 + (i - (len(lines) - 1) / 2) * size * 1.25), line, fill=ink, anchor='mm',
                            font=ImageFont.load_default(size))
    if not stencil:
        ImageDraw.Draw(im).rectangle((4, 4, w - 5, h - 5), outline=(150, 150, 140), width=8)
    d, dm = ImageDraw.Draw(im), ImageDraw.Draw(mask)
    for _ in range(70 * wide):                                   # flaked and scratched
        x, y, r = rng.randrange(w), rng.randrange(h), rng.randint(1, 6)
        d.ellipse((x - r, y - r, x + r, y + r), fill=rng.choice(((70, 44, 30), (44, 46, 50), (18, 16, 14))))
        if stencil: dm.ellipse((x - r, y - r, x + r, y + r), fill=0)
    for _ in range(14 * wide):
        x, y = rng.randrange(w), rng.randrange(h)
        d.line((x, y, x + rng.randint(-60, 60), y + rng.randint(-20, 20)), fill=(120, 116, 106), width=1)
    im = im.resize((256, 256), Image.LANCZOS)
    if stencil:
        im = im.convert('RGBA'); im.putalpha(mask.resize((256, 256), Image.LANCZOS))
    return im


def branding(box, X0, Y0, Z0, X1, Y1):
    """-> world brushes: the company's signs about the starting room and on its machines"""
    cx = (X0 + X1) // 2
    out = []

    def sign(x0, y0, z0, x1, y1, z1, face, tex):
        out.append(fitted(box, x0, y0, z0, x1, y1, z1, tex, rest='demo/metal', faces=(face,)))
    sign(cx - 64, Y0, Z0 + 150, cx + 64, Y0 + 3, Z0 + 198, 'y1', 'demo/agm_transit')       # over the arrival machine
    sign(cx - 58, Y1 - 3, Z0 + 176, cx + 58, Y1, Z0 + 216, 'y0', 'demo/agm_gate')          # over the way out
    return out


def barrel(prism, x, y, z):
    return [prism(x, y, 15, z, z + 42, STEEL, BAND)] + [prism(x, y, 16, z + h, z + h + 4, BAND, BAND) for h in (0, 19, 38)]


def fitted(box, x0, y0, z0, x1, y1, z1, tex, rest='common/caulk', faces=('x0', 'x1', 'y0', 'y1', 'z1')):
    """a brush showing one whole 256 pixel picture on each of the named faces"""
    text = box(x0, y0, z0, x1, y1, z1, rest, {f: 'FACE_' + f for f in faces})
    for f in faces:
        u0, u1, top, bottom = {'x': (y0, y1, z1, z0), 'y': (x0, x1, z1, z0), 'z': (x0, x1, y1, y0)}[f[0]]
        sx, sy = (u1 - u0) / 256, (top - bottom) / 256
        start = u0
        if f in ('x0', 'y1'):                                   # these two would otherwise read backwards
            sx, start = -sx, u1
        text = text.replace('FACE_%s 0 0 0 0.5 0.5' % f, '%s %.3f %.3f 0 %.6f %.6f' % (tex, -start / sx % 256, top / sy % 256, sx, sy))
    return text


def crate(box, x, y, z, size):
    r = size // 2
    return [fitted(box, x - r, y - r, z, x + r, y + r, z + size, 'demo/crate')]


def detail(brushes):
    """mark decoration as detail: the visibility pass ignores it, or every little bar cuts the map up further"""
    return [re.sub(r' 0 0 0$', ' 134217728 0 0', b, flags=re.M) for b in brushes]


def solid_at(brushes, x, y, z):
    return any(all(n[0] * x + n[1] * y + n[2] * z <= d + 1e-3 for n, d in planes) for planes in brushes)


def against_wall(brushes, x, y, dx, dy, floor):
    """walk from x, y until something solid stands in the way; -> the place 20 units short of it, or None"""
    for _ in range(80):
        if solid_at(brushes, x + dx * 24, y + dy * 24, floor + 30): return x, y
        x, y = x + dx * 4, y + dy * 4


# where to look for a wall: (from x, from y, towards x, towards y, what)
ARENA = ((-400, -200, -1, 0, 'barrels'), (-200, -440, 0, -1, 'crates'), (420, -200, 1, 0, 'barrels'),
         (200, -440, 0, -1, 'barrel'), (-380, 420, -1, 0, 'crates'), (700, 100, 0, -1, 'barrels'),
         (1200, 100, 0, 1, 'crates'), (1300, 100, 0, -1, 'barrel'), (60, 700, -1, 0, 'barrels'),
         (500, 900, 1, 0, 'barrel'), (1700, 1024, 0, 1, 'barrels'), (1024, 1580, 1, 0, 'crates'),
         (128, 1400, -1, 0, 'barrel'))
# fallen fighters: (model, x, y, the way they lie)
BODIES = (('sarge', -360, -90, 30), ('major', 640, 70, 200), ('skelebot', 90, 800, 110),
          ('sarge', 1110, 1560, 250), ('major', 1740, 970, 320))


def arena(box, prism, brushes, floor_at):
    """-> (world brushes, entities)"""
    world, ents, taken = [], [], []
    for x, y, dx, dy, what in ARENA:
        floor = floor_at(brushes, x, y, 120)
        if floor is None: continue
        floor = int(floor)
        spot = against_wall(brushes, x, y, dx, dy, floor)
        if spot is None: continue
        x, y = spot
        sx, sy = abs(dy), abs(dx)                                       # along the wall
        under = [floor_at(brushes, x + sx * k, y + sy * k, floor + 40) for k in (-16, 0, 40)]
        if None in under or max(under) - min(under) > 4: continue       # not over a step or a drop
        taken += [(x, y), (x + sx * 36, y + sy * 36)]
        if what == 'crates':
            world += crate(box, x, y, floor, 40) + crate(box, x + sx * 36, y + sy * 36, floor, 28)
        else:
            world += barrel(prism, x, y, floor)
            if what == 'barrels': world += barrel(prism, x + sx * 33, y + sy * 33, floor)
    for model, x, y, angle in BODIES:
        spot = clear_floor(brushes, floor_at, taken, x, y)
        if spot is None:
            print('no clear floor for a body near', x, y)
            continue
        x, y, floor = spot
        taken.append((x, y))
        ents.append(({'classname': 'misc_model', 'model': 'models/demo/tube_dead_%s.md3' % model,
                      'origin': '%d %d %d' % (x, y, floor + 25), 'angle': str(angle)}, []))
    return world, ents


def clear_floor(brushes, floor_at, taken, x, y):
    """the nearest place to x, y where a body lies flat: well away from every box and barrel, nothing standing in it"""
    around = [(0, 0)] + [(r * math.cos(k * math.tau / 12), r * math.sin(k * math.tau / 12)) for r in (32, 64, 96, 128, 176) for k in range(12)]
    for dx, dy in around:
        px, py = round(x + dx), round(y + dy)
        floor = floor_at(brushes, px, py, 120)
        if floor is None or any(math.hypot(px - tx, py - ty) < 88 for tx, ty in taken):
            continue
        floor = int(floor)
        ring = [(px + 40 * math.cos(k * math.tau / 8), py + 40 * math.sin(k * math.tau / 8)) for k in range(8)]
        under = [floor_at(brushes, a, b, floor + 40) for a, b in ring]
        if None in under or max(under) - floor > 3 or floor - min(under) > 3:
            continue
        if any(solid_at(brushes, a, b, floor + 12) for a, b in ring):
            continue
        return px, py, floor


# the men who did not get out (for the temple map; the tutorial has TUTORIAL_FALLEN): (model, from the room's west and south walls, the way they lie, head still on)
FALLEN = (('ironvisor', 190, 150, 40, True), ('ironsnout', 470, 205, 150, False), ('ironsnout', 185, 470, 290, True),
          ('ironvisor', 455, 500, 215, False))


TUTORIAL_FALLEN = ()


def ruin(box, X0, Y0, Z0, X1, Y1):
    """-> (world brushes, entities): the scars of the night it went wrong"""
    out, ents, cx = [], [], (X0 + X1) // 2
    for wall, at, z, size, tex in (('west', Y0 + 120, 60, 96, 'scorch'), ('south', X0 + 150, 70, 110, 'scorch'),
                                   ('east', Y0 + 470, 80, 72, 'claw')):
        x0, x1 = (X0, X1)
        out.append(mark(box, wall, at, Z0 + z, size, 'demo/' + tex, x0, x1, Y0, Y1))
    for i, (model, x, y, angle, head) in enumerate(TUTORIAL_FALLEN):
        px, py = X0 + x, Y0 + y
        ents.append(({'classname': 'misc_model', 'model': 'models/demo/tube_dead_%s%s.md3' % (model, '' if head else '_headless'),
                      'origin': '%d %d %d' % (px, py, Z0 + 25), 'angle': str(angle)}, []))
        pad = 34 + 6 * (i % 2)
        out.append(pool(box, px - pad, py - pad, Z0, px + pad, py + pad, Z0 + 1, 'z1', 'demo/pool'))
    return out, ents


def room(box, prism, X0, Y0, Z0, X1, Y1, Z1):
    """-> world brushes: beams, ribs, pipes, cables and stores in the corners of the starting room"""
    out = []
    for y in (Y0 + 150, Y0 + 340, Y0 + 500):
        out.append(box(X0, y - 10, Z1 - 16, X1, y + 10, Z1, BEAM))             # ceiling beam
    for y in (Y0 + 150, Y0 + 500):
        for x0 in (X0, X1 - 14):
            out.append(box(x0, y - 14, Z0, x0 + 14, y + 14, Z1 - 16, BEAM))     # and the rib holding it up
    for x in (X0 + 18, X1 - 18):
        for y in (Y0 + 18, Y1 - 18):
            out.append(prism(x, y, 9, Z0, Z1, BAND, BAND))                      # corner pipes
            out += [prism(x, y, 12, Z0 + h, Z0 + h + 6, BEAM, BEAM) for h in (8, 120)]
    for x0 in (X0, X1 - 6):                                                     # a conduit along each wall
        out.append(box(x0, Y0 + 32, Z0 + 132, x0 + 6, Y1 - 32, Z0 + 140, BAND))
    for x0, y0, x1, y1 in ((X0 + 14, Y0 + 226, X0 + 30, Y0 + 232), (X1 - 30, Y0 + 402, X1 - 14, Y0 + 408)):
        out.append(box(x0, y0, Z0, x1, y1, Z0 + 3, 'demo/rust/evil8_base_e8metal03b'))     # cables to the tubes
    out.append(box((X0 + X1) // 2 - 88, Y1 - 64, Z0, (X0 + X1) // 2 + 88, Y1 - 40, Z0 + 1, 'common/caulk', {'z1': 'evil8_floor/e8warning256'}))
    out += barrel(prism, X0 + 56, Y0 + 40, Z0) + barrel(prism, X0 + 90, Y0 + 34, Z0)
    out += crate(box, X1 - 66, Y0 + 44, Z0, 44) + crate(box, X1 - 66, Y0 + 44, Z0 + 44, 28) + crate(box, X1 - 112, Y0 + 34, Z0, 32)
    return out


def solid(points, faces, tex):
    """a convex brush from its corners; faces lists three or more corner numbers each"""
    mid = [sum(p[i] for p in points) / len(points) for i in range(3)]
    lines = []
    for f in faces:
        p, q, r = points[f[0]], points[f[1]], points[f[2]]
        u, v = [r[i] - p[i] for i in range(3)], [q[i] - p[i] for i in range(3)]
        n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        if sum(n[i] * (p[i] - mid[i]) for i in range(3)) < 0: q, r = r, q
        lines.append('%s %s %s %s 0 0 0 0.25 0.25 0 0 0' % (*('( %.3f %.3f %.3f )' % t for t in (p, q, r)), tex))
    return '\n'.join(lines)


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def square(at, along, r):
    """four corners of a square of half width r, facing along"""
    size = math.dist(along, (0, 0, 0))
    d = [c / size for c in along]
    a = cross(d, (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0))
    k = math.dist(a, (0, 0, 0))
    a = [c / k for c in a]
    b = cross(d, a)
    return [tuple(at[i] + r * (s * a[i] + t * b[i]) for i in range(3)) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


BAR = ((0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))


def strut(p, q, r, tex):
    """a square bar from p to q"""
    along = [q[i] - p[i] for i in range(3)]
    return solid(square(p, along, r) + square(q, along, r), BAR, tex)


def spike(base, tip, r, tex):
    along = [tip[i] - base[i] for i in range(3)]
    return solid(square(base, along, r) + [tip], ((0, 1, 2), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)), tex)


def pipe(p, q, r, tex, r2=None, sides=8):
    """a round bar from p to q, narrowing to r2"""
    along = [q[i] - p[i] for i in range(3)]
    d = [c / math.dist(along, (0, 0, 0)) for c in along]
    a = cross(d, (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0))
    a = [c / math.dist(a, (0, 0, 0)) for c in a]
    b = cross(d, a)
    end = lambda at, r: [tuple(at[i] + r * (a[i] * math.cos(k * math.tau / sides) + b[i] * math.sin(k * math.tau / sides)) for i in range(3))
                         for k in range(sides)]
    faces = [tuple(range(sides)), tuple(range(sides, 2 * sides))]
    faces += [(k, (k + 1) % sides, sides + (k + 1) % sides, sides + k) for k in range(sides)]
    return solid(end(p, r) + end(q, r if r2 is None else r2), faces, tex)


def bend(points, r0, r1, tex, sides=8):
    """a tapering curved arm through the points"""
    n = len(points) - 1
    return [pipe(points[k], points[k + 1], r0 + (r1 - r0) * k / n, tex, r0 + (r1 - r0) * (k + 1) / n, sides) for k in range(n)]


def wire(p, q, sag, r=1.2, tex='demo/wire', steps=10):
    """a cable hanging between two places"""
    at = [tuple(p[i] + (q[i] - p[i]) * k / steps - (sag * 4 * (k / steps) * (1 - k / steps) if i == 2 else 0) for i in range(3))
          for k in range(steps + 1)]
    return [pipe(at[k], at[k + 1], r, tex, sides=6) for k in range(steps)]


def hoop(centre, rx, ry, up, r0, r1, thick, tex, sides=28, floor=None):
    """a smooth ring of bar: flat on the ground (up='z'), or standing, facing along y or along x"""
    cx, cy, cz = centre

    def at(i, grow, depth):
        a = i * math.tau / sides
        u, v = (rx + grow) * math.cos(a), (ry + grow) * math.sin(a)
        p = (cx + u, cy + v, cz + depth) if up == 'z' else (cx + u, cy + depth, cz + v) if up == 'y' else (cx + depth, cy + u, cz + v)
        return p if floor is None else (p[0], p[1], max(p[2], floor + (grow - r0) * .05))
    out = []
    for i in range(sides):
        pts = [at(i, r0, 0), at(i, r1, 0), at(i + 1, r1, 0), at(i + 1, r0, 0),
               at(i, r0, thick), at(i, r1, thick), at(i + 1, r1, thick), at(i + 1, r0, thick)]
        if floor is not None and max(p[2] for p in pts) <= floor + 1:
            continue
        out.append(solid(pts, BAR, tex))
    return out


def gate(box, spark, cx, Y1, Z0, Z1):
    """-> (world brushes, entities): the round teleporter in the far wall, and the wires about the room"""
    out, ents = [], []
    light = lambda x, y, z, amount, colour: ents.append(({'classname': 'light', 'origin': '%d %d %d' % (x, y, z),
                                                          'light': str(amount), '_color': colour}, []))
    mid = Z0 + 62
    # the frame: thick rounded rings one behind another, a lit one between them
    out += hoop((cx, Y1 - 30, mid), 60, 72, 'y', 2, 20, 8, 'demo/metal')
    out += hoop((cx, Y1 - 22, mid), 60, 72, 'y', 14, 30, 22, 'demo/metal')
    out += hoop((cx, Y1 - 33, mid), 60, 72, 'y', 0, 4, 3, 'demo/glow', sides=36)
    out += hoop((cx, Y1 - 36, mid), 60, 72, 'y', 17, 19, 6, 'demo/wire', sides=36)
    # curved claws round the rim, reaching in and out toward you
    for deg in (20, 62, 118, 160, 200, 340):
        a = math.radians(deg)
        p = lambda grow, depth: (cx + (60 + grow) * math.cos(a), Y1 - depth, mid + (72 + grow) * math.sin(a))
        out += bend([p(22, 28), p(19, 40), p(10, 50), p(-4, 55)], 5.5, 1.0, 'demo/metal')
        out.append(pipe(p(18, 36), p(18, 42), 7, 'demo/wire'))
    # coils either side, and cables swagging from them into the frame
    for s in (-1, 1):
        x = cx + s * 120
        out.append(pipe((x, Y1 - 12, Z0), (x, Y1 - 12, Z0 + 108), 6, 'demo/metal'))
        for k in range(7):
            out += hoop((x, Y1 - 12, Z0 + 22 + k * 11), 6, 6, 'z', 0, 7, 4, 'demo/metal', sides=14)
        out += hoop((x, Y1 - 12, Z0 + 102), 6, 6, 'z', 0, 5, 3, 'demo/glow', sides=14)
        out.append(pipe((x, Y1 - 12, Z0 + 108), (x, Y1 - 12, Z0 + 122), 10, 'demo/metal', 3))
        out += wire((x, Y1 - 12, Z0 + 112), (cx + s * 66, Y1 - 24, mid + 58), 20, 2.2)
        out += wire((x, Y1 - 14, Z0 + 46), (cx + s * 84, Y1 - 24, mid - 6), 22, 2.2)
        out += wire((x, Y1 - 14, Z0 + 14), (cx + s * 66, Y1 - 36, Z0 + 3), 2, 1.8)
        out += wire((x, Y1 - 10, Z0 + 120), (cx + s * 190, Y1 - 60, Z1 - 2), 14, 1.4)
        out.append(spark(x, Y1 - 24, Z0 + 112, 'demo/spark_b'))
        light(x, Y1 - 40, Z0 + 96, 55, '0.35 0.85 1')
    # a lens over the arch, fed from the ceiling
    out.append(pipe((cx, Y1 - 36, mid + 88), (cx, Y1 - 20, mid + 88), 13, 'demo/metal'))
    out.append(pipe((cx, Y1 - 38, mid + 88), (cx, Y1 - 36, mid + 88), 8, 'demo/glow'))
    for s in (-1, 1):
        out += wire((cx + s * 12, Y1 - 28, mid + 92), (cx + s * 90, Y1 - 80, Z1 - 2), 8, 1.6)
    out.append(spark(int(cx) - 34, Y1 - 44, mid + 56, 'demo/spark_a'))
    out.append(spark(int(cx) + 40, Y1 - 44, mid - 30, 'demo/spark_b'))
    light(cx, Y1 - 48, mid, 120, '0.3 0.8 1')
    # loose wiring under the ceiling
    for k, (y0, y1, sag) in enumerate(((150, 340, 26), (340, 500, 34), (20, 150, 18))):
        for s, lean in ((-1, 196), (1, 214)):
            out += wire((cx + s * lean, Y1 - 576 + y0, Z1 - 16), (cx + s * (lean + 40 - 30 * k), Y1 - 576 + y1, Z1 - 16), sag)
    out += wire((cx - 300, Y1 - 426, Z1 - 20), (cx + 300, Y1 - 236, Z1 - 20), 30, 1.5, steps=16)
    out.append(spark(cx + 2, Y1 - 331, Z1 - 52, 'demo/spark_a'))
    return out, ents


def arrival(box, prism, spark, cx, cy, Z0, wall):
    """-> (world brushes, entities): the machine you step out of, after the fashion of a laboratory teleporter.
    wall is the face of the wall behind it."""
    out, ents = [], []
    light = lambda x, y, z, amount, colour: ents.append(({'classname': 'light', 'origin': '%d %d %d' % (x, y, z),
                                                          'light': str(amount), '_color': colour}, []))
    out.append(prism(cx, cy, 56, Z0, Z0 + 2, 'demo/metal', 'demo/metal', sides=24))
    out += hoop((cx, cy, Z0 + 2), 40, 40, 'z', 0, 4, 1, 'demo/glow')
    out += hoop((cx, cy, Z0 + 1), 52, 52, 'z', 0, 6, 4, 'demo/metal')
    for deg in (45, 135, 225, 315):                                          # four arms closing over your head
        a = math.radians(deg)
        p = lambda r, z: (cx + r * math.cos(a), cy + r * math.sin(a), Z0 + z)
        out.append(pipe(p(62, 0), p(62, 12), 11, 'demo/metal', 8))
        out += bend([p(62, 10), p(68, 46), p(62, 82), p(48, 108), p(30, 118)], 6, 3, 'demo/metal')
        out.append(pipe(p(30, 118), p(20, 114), 4, 'demo/glow', 1))
        for z in (30, 56):
            out.append(pipe(p(66, z), p(68, z + 6), 9, 'demo/wire'))
        out += wire(p(66, 80), (cx + (cx + 76 * math.cos(a) - cx) * 1.6, wall + 4, Z0 + 150), 10, 1.6)
    out += hoop((cx, cy, Z0 + 118), 30, 30, 'z', 0, 9, 7, 'demo/metal')
    out += hoop((cx, cy, Z0 + 116), 24, 24, 'z', 0, 4, 3, 'demo/glow')
    for s in (-1, 1):
        out += wire((cx + s * 20, cy, Z0 + 125), (cx + s * 70, wall + 6, Z0 + 200), 6, 2)
    # the generator on the wall behind
    out += hoop((cx, wall, Z0 + 72), 34, 34, 'y', 0, 12, 10, 'demo/metal')
    out += hoop((cx, wall, Z0 + 72), 20, 20, 'y', 0, 5, 14, 'demo/wire')
    out += hoop((cx, wall, Z0 + 72), 12, 12, 'y', 0, 4, 17, 'demo/glow', sides=20)
    for deg in range(0, 360, 45):
        a = math.radians(deg)
        out.append(pipe((cx + 46 * math.cos(a), wall + 5, Z0 + 72 + 46 * math.sin(a)),
                        (cx + 22 * math.cos(a), wall + 11, Z0 + 72 + 22 * math.sin(a)), 3.5, 'demo/metal'))
    # two consoles that run it
    for s in (-1, 1):
        x = cx + s * 112
        out.append(box(x - 22, wall, Z0, x + 22, wall + 24, Z0 + 34, 'demo/metal'))
        out.append(fitted(box, x - 20, wall, Z0 + 36, x + 20, wall + 6, Z0 + 76, 'demo/pcb', faces=('y1',)))
        out.append(box(x - 24, wall, Z0 + 34, x + 24, wall + 8, Z0 + 36, 'demo/metal'))
        for k, dx in enumerate((-12, 0, 12)):
            out.append(pipe((x + dx, wall + 16, Z0 + 34), (x + dx, wall + 16, Z0 + 37), 3, 'demo/glow' if k == 1 else 'demo/wire'))
        out += wire((x, wall + 8, Z0 + 76), (cx + s * 34, wall + 8, Z0 + 92), 10, 1.8)
        out += wire((x - s * 20, wall + 20, Z0 + 6), (cx + s * 52, cy - 14, Z0 + 3), 1, 2)
    out.append(spark(int(cx) - 44, cy + 44, Z0 + 108, 'demo/spark_a'))
    out.append(spark(int(cx) + 30, wall + 18, Z0 + 96, 'demo/spark_b'))
    light(cx, cy, Z0 + 100, 90, '0.35 0.9 1')
    return out, ents


FLAT = """
textures/demo/%s
{
	surfaceparm nonsolid
%s	{
		map $lightmap
	}
	{
		map textures/demo/%s.tga
		blendfunc filter
	}
%s}
"""
GLOW = """	{
		map textures/demo/%s.tga
		blendfunc add
		rgbGen wave sin %s 0.15 0 0.6
	}
"""
SHADER = (''.join("""
textures/demo/%s
{
	{
		map $lightmap
	}
	{
		map textures/demo/%s.tga
		blendfunc filter
	}
}
""" % (n, n) for n in ('barrel', 'crate'))
    + FLAT % ('pcb', '', 'pcb', GLOW % ('pcb', '0.3'))
    + FLAT % ('metal', '', 'metal', '') + FLAT % ('wire', '', 'wire', '')
    + """
textures/demo/glow
{
	surfaceparm nonsolid
	surfaceparm nolightmap
	q3map_surfacelight 60
%s}
""" % (GLOW % ('glow', '0.8'))
    + ''.join("""
textures/demo/%s
{
	surfaceparm nolightmap
	surfaceparm nonsolid
	surfaceparm trans
	q3map_lightimage textures/demo/%s.tga
	q3map_surfacelight 220
	{
		clampmap textures/demo/oval.tga
		blendfunc blend
	}
	{
		clampmap textures/demo/%s.tga
		blendfunc add
		tcMod rotate %d
	}
	{
		clampmap textures/demo/%s.tga
		blendfunc add
		rgbGen wave sin 0.35 0.2 0 0.4
		tcMod rotate %d
		tcMod stretch sin 1.04 0.05 0 0.3
	}
}
""" % (name, tex, tex, spin, tex, -spin // 2) for name, tex, spin in (('portal_gate', 'ripple_gate', 34), ('portal_far', 'ripple_far', -46)))
    + ''.join("""
textures/demo/%s
{
	surfaceparm nonsolid
	surfaceparm trans
	surfaceparm nomarks
	surfaceparm nolightmap
	polygonOffset
	{
		clampmap textures/demo/%s.tga
		blendfunc blend
		rgbGen vertex
	}
}
""" % (n, t) for n, t in (('scorch', 'scorch'), ('claw', 'claw'), ('blood', 'blood'), ('pool', 'blood'), ('burn', 'scorch'), ('agm_floor', 'agm_floor')))
    + ''.join(FLAT % (n, '', n, '') for n in ('agm_transit', 'agm_gate', 'agm_labs', 'agm_badge')))
