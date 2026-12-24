"""Years of neglect for the demo's tutorial arena: a smaller fighting area behind collapsed bulkheads, an
acid pit in the middle of the hub, rusted copies of every surface and rubble.
Used by make_demo_tutorial.py."""
import io, math, os, random, re, zipfile
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter

# ---- a smaller arena -------------------------------------------------------------------------------

def inside(x, y):
    """the part still open: the hub, the west corridor, the walkway room and the south corridor"""
    return x < 1500 and -488 < y < 1500 and not (x < -260 and y > 500) and not (x < 260 and y > 1140)


SEALS = (('y', -528, -256, 504), ('y', -264, 8, -496), ('y', 248, 520, -496), ('y', -8, 264, 1144),
         ('y', 888, 1160, 1504), ('x', 888, 1160, 1504))           # across which axis, from, to, at


OPEN = 4                                                  # this one has given way: the revolver is behind it


def bulkheads(box):
    out = []
    for i, (axis, a, b, at) in enumerate(SEALS):
        if i == OPEN: continue
        def slab(u0, u1, d0, d1, z0, z1, tex):
            out.append(box(u0, at + d0, z0, u1, at + d1, z1, tex) if axis == 'y' else box(at + d0, u0, z0, at + d1, u1, z1, tex))
        slab(a, b, -12, 12, -300, 420, 'demo/rust/evil8_base_e8metal03b')
        rng = random.Random(at + a)
        for side in (-22, 12):                                      # buckled ribs across both faces
            for z in (-30, 40, 110):
                z += rng.randint(-14, 14)
                slab(a, b, side, side + 10, z, z + 14, 'demo/rust/evil8_trim_e8bolttrim')
            for u in (a + (b - a) // 3, a + 2 * (b - a) // 3):
                slab(u - 8, u + 8, side, side + 10, -40, rng.randint(90, 200), 'demo/rust/evil8_trim_e8beam01')
    return out


PIT = 192           # half the width of the hole under the hub's old grate; its floor level is -24


def pit(box):
    """the acid pit: steps out on the east side and a narrow catwalk to the armour in the middle"""
    deck, trim = 'demo/rust/evil8_floor_e8warning256', 'demo/rust/evil8_trim_e8bolttrim'
    # the rim stands at -16, so five even steps lead up to it from the bottom
    out = [box(112 + 16 * i, -64, -112, 128 + 16 * i if i < 4 else PIT, 64, -92 + 16 * i, trim) for i in range(5)]
    out += [box(-28, -PIT, -36, 28, -96, -24, deck), box(-24, -80, -36, 24, -32, -24, deck),      # one plank has gone
            box(-48, -32, -36, 48, 48, -24, deck), box(-14, -6, -112, 14, 22, -36, trim),
            box(-8, -64, -112, 8, -48, -36, trim), box(-8, -152, -112, 8, -136, -36, trim)]      # posts, so nothing hangs in the air
    # what is left of the west side of the grate: a stump out over the acid, for the chaingun
    out += [box(-140, -24, -36, -96, 24, -24, deck), box(-126, -8, -112, -110, 8, -36, trim)]
    return out


def grate(prim):
    """the grate, its clip and its painted armour sign, which covered the pit"""
    pts = [tuple(map(float, m)) for m in re.findall(r'\(\s*(-?[\d.]+) (-?[\d.]+) (-?[\d.]+)\s*\)', prim)]
    return bool(pts) and all(abs(x) <= PIT and abs(y) <= PIT and -40 <= z <= -24 for x, y, z in pts)


# ---- rust ------------------------------------------------------------------------------------------

KEEP = ('common/', 'sfx/', 'skies/', 'liquids/', 'itembases/', 'dsi/', 'demo/')
TEXTURE = re.compile(r'(\)\s+)([A-Za-z][\w\-/]+)(?=\s+-?[\d.])')
PATCH = re.compile(r'(patchDef2\s*\{\s*)([\w\-/]+)')


def rusted_name(tex):
    if tex.startswith('liquids/lava'): return 'demo/acid'
    return tex if tex.startswith(KEEP) else 'demo/rust/' + tex.replace('/', '_')


def repaint(prim, used):
    """the same brush or patch, wearing the rusted copies"""
    def swap(m):
        new = rusted_name(m.group(2))
        if new.startswith('demo/rust/'): used.add(m.group(2))
        return m.group(1) + new
    return PATCH.sub(swap, TEXTURE.sub(swap, prim))


def noise(rng, size, cells):
    """soft blotches that repeat without a seam"""
    small = Image.frombytes('L', (cells, cells), bytes(rng.randrange(256) for _ in range(cells * cells)))
    tiled = Image.new('L', (cells * 3, cells * 3))
    for x in range(3):
        for y in range(3): tiled.paste(small, (x * cells, y * cells))
    return tiled.resize((size * 3, size * 3), Image.BICUBIC).crop((size, size, size * 2, size * 2))


def weather(im, seed, concrete):
    rng = random.Random(seed)
    n = 256
    im = im.resize((n, n), Image.LANCZOS).convert('RGB')
    im = ImageEnhance.Color(im).enhance(0.45)
    im = ImageChops.multiply(im, Image.new('RGB', (n, n), (220, 200, 172)))
    blot = ImageChops.add(ImageChops.add(noise(rng, n, 4), noise(rng, n, 13), 2), noise(rng, n, 48), 2)
    cut = 150 if concrete else 134
    mask = blot.point(lambda v: max(0, min(230, (v - cut) * 9)))
    rust = Image.merge('RGB', [noise(rng, n, 56).point(lambda v, lo=lo, hi=hi: lo + v * (hi - lo) // 255)
                               for lo, hi in ((62, 150), (30, 76), (14, 34))])
    detail = ImageEnhance.Contrast(im.convert('L')).enhance(1.3).point(lambda v: min(255, 90 + v))
    im = Image.composite(ImageChops.multiply(rust, Image.merge('RGB', [detail] * 3)), im, mask)
    streak = Image.frombytes('L', (64, 1), bytes(rng.randrange(256) for _ in range(64))).resize((n, n), Image.BILINEAR)
    streak = ImageChops.multiply(streak.point(lambda v: max(0, v - 120) * 2), noise(rng, n, 7))
    im = Image.composite(Image.new('RGB', (n, n), (32, 20, 12)), im, streak.point(lambda v: min(200, v * 2)))
    d = ImageDraw.Draw(im)
    for _ in range(9 if concrete else 3):                      # cracks and gouges
        x, y = rng.randrange(n), rng.randrange(n)
        line = [(x, y)]
        for _ in range(rng.randint(4, 9)):
            x += rng.randint(-18, 18); y += rng.randint(-6, 20); line.append((x, y))
        d.line(line, fill=(26, 20, 16), width=1 if concrete else 2)
    for _ in range(220):                                       # pitting
        x, y, r = rng.randrange(n), rng.randrange(n), rng.choice((0, 1, 1, 2))
        d.ellipse((x - r, y - r, x + r, y + r), fill=rng.choice(((45, 26, 14), (150, 82, 36), (28, 24, 20))))
    return im


def textures(used, packs, out):
    """write the rusted copies of the textures the arena uses into out; -> their shaders"""
    files = {os.path.splitext(n)[0].lower(): (z, n) for z in packs for n in z.namelist() if n.lower().endswith(('.tga', '.jpg', '.png'))}
    os.makedirs(out + '/textures/demo/rust', exist_ok=True)
    shaders = ''
    for i, tex in enumerate(sorted(used)):
        z, n = files['textures/' + tex.lower()]
        src = Image.open(io.BytesIO(z.read(n)))
        new = 'textures/demo/rust/' + tex.replace('/', '_')
        worn = weather(src, tex, 'concrete' in tex or 'crete' in tex)
        if 'bgrate' in tex:                                   # keep the holes in the grating
            worn.putalpha(src.convert('RGBA').split()[3].resize(worn.size))
            shaders += ('\n%s\n{\n\tsurfaceparm alphashadow\n\tsurfaceparm metalsteps\n\tsurfaceparm trans\n\tcull none\n\t{\n\t\tmap %s.tga\n'
                        '\t\talphaFunc GE128\n\t\tdepthWrite\n\t\trgbGen identity\n\t}\n\t{\n\t\tmap $lightmap\n\t\tblendfunc filter\n\t\tdepthFunc equal\n\t}\n}\n') % (new, new)
        elif 'trimlight' in tex:                              # the last of the emergency lighting, on its way out
            glow = ImageEnhance.Brightness(src.convert('RGB').resize(worn.size)).enhance(0.7)
            glow.save('%s/%s_glow.tga' % (out, new))
            shaders += ('\n%s\n{\n\tsurfaceparm nomarks\n\tq3map_lightimage %s_glow.tga\n\tq3map_surfacelight 120\n\t{\n\t\tmap $lightmap\n\t}\n\t{\n\t\tmap %s.tga\n'
                        '\t\tblendfunc filter\n\t}\n\t{\n\t\tmap %s_glow.tga\n\t\tblendfunc add\n\t\trgbGen wave noise 0.45 0.55 0 6\n\t}\n}\n') % (new, new, new, new)
        elif 'floor' in tex:
            shaders += '\n%s\n{\n\tsurfaceparm metalsteps\n\t{\n\t\tmap $lightmap\n\t}\n\t{\n\t\tmap %s.tga\n\t\tblendfunc filter\n\t}\n}\n' % (new, new)
        worn.save('%s/%s.tga' % (out, new))

    rng = random.Random(3)
    acid = Image.new('RGB', (256, 256), (30, 96, 8))
    for colour, cells, floor in (((110, 200, 12), 6, 120), ((190, 255, 60), 14, 165), ((10, 52, 4), 9, 150)):
        acid = Image.composite(Image.new('RGB', (256, 256), colour), acid, noise(rng, 256, cells).point(lambda v: max(0, min(255, (v - floor) * 5))))
    d = ImageDraw.Draw(acid)
    for _ in range(45):                                        # bubbles
        x, y, r = rng.randrange(10, 246), rng.randrange(10, 246), rng.randint(2, 7)
        d.ellipse((x - r, y - r, x + r, y + r), outline=(215, 255, 120))
    acid.save(out + '/textures/demo/acid.tga')
    rubble = weather(Image.new('RGB', (256, 256), (120, 112, 100)), 'rubble', True)
    rubble.save(out + '/textures/demo/rubble.tga')
    return shaders + SHADER


SHADER = """
textures/demo/acid
{
	qer_editorimage textures/demo/acid.tga
	q3map_lightimage textures/demo/acid.tga
	q3map_globaltexture
	q3map_surfacelight 180
	surfaceparm slime
	surfaceparm nonsolid
	surfaceparm trans
	surfaceparm noimpact
	surfaceparm nolightmap
	surfaceparm nomarks
	cull none
	deformVertexes wave 100 sin 1 1.5 0 0.4
	{
		map textures/demo/acid.tga
		tcMod turb 0 0.08 0 0.12
		tcMod scroll 0.01 0.015
	}
	{
		map textures/demo/acid.tga
		blendfunc add
		tcMod scale -0.6 0.6
		tcMod scroll 0.02 0.01
		rgbGen wave sin 0.25 0.1 0 0.3
	}
}

textures/demo/rubble
{
	surfaceparm nonsolid
	surfaceparm nomarks
	{
		map $lightmap
	}
	{
		map textures/demo/rubble.tga
		blendfunc filter
	}
}
"""


# ---- rubble and light ------------------------------------------------------------------------------

HEAPS = ((-470, -440, -24), (-460, 300, -24), (420, -380, -24), (430, -60, -24), (-200, 470, -24), (-120, -430, -24),
         (30, 560, -24), (200, 900, -24), (-110, 950, -24), (600, 60, -24), (1100, 40, -24), (1400, 190, -24),
         (920, 420, -24), (880, 1420, 24), (1420, 960, -24))


def solids(prims):
    """the brushes something can rest on, as lists of (normal, distance) planes"""
    out = []
    for p in prims:
        if 'patchDef' in p: continue
        tex = [m.group(2) for m in TEXTURE.finditer(p)]
        if all(t.startswith(('common/', 'sfx/')) and t != 'common/caulk' for t in tex) or 'demo/acid' in tex: continue
        planes = []
        for line in p.split('\n'):
            v = [tuple(map(float, m)) for m in re.findall(r'\(\s*(-?[\d.]+) (-?[\d.]+) (-?[\d.]+)\s*\)', line)]
            if len(v) < 3: continue
            u, w = [v[2][i] - v[0][i] for i in range(3)], [v[1][i] - v[0][i] for i in range(3)]
            n = (u[1]*w[2] - u[2]*w[1], u[2]*w[0] - u[0]*w[2], u[0]*w[1] - u[1]*w[0])
            planes.append((n, sum(n[i] * v[0][i] for i in range(3))))
        out.append(planes)
    return out


def floor_at(brushes, x, y, below):
    """the highest surface under (x, y) that is not above 'below', or None"""
    best = None
    for planes in brushes:
        lo, hi = -1e9, 1e9
        for n, d in planes:
            rest = d - n[0] * x - n[1] * y
            if n[2] > 1e-6: hi = min(hi, rest / n[2])
            elif n[2] < -1e-6: lo = max(lo, rest / n[2])
            elif rest < 0: hi = -1e9
        if lo < hi <= below and (best is None or hi > best): best = hi
    return best


def rubble(prism, brushes):
    """small heaps, each piece set on whatever floor is really under it (none over a drop or an edge)"""
    out = []
    rng = random.Random(11)
    for x, y, z in HEAPS:
        for _ in range(9):
            r = rng.randint(5, 18)
            px, py = x + rng.randint(-34, 34), y + rng.randint(-34, 34)
            sides = rng.choice((3, 4, 5))
            height = rng.randint(2, r)
            under = [floor_at(brushes, px + dx, py + dy, z + 40) for dx, dy in ((0, 0), (r, 0), (-r, 0), (0, r), (0, -r))]
            if None in under or max(under) - min(under) > 6: continue
            base = int(min(under))
            out.append(prism(px, py, r, base - 2, base + height, 'demo/rubble', 'demo/rubble', sides=sides))
    return out


def dim(keys, rng):
    """-> False for a lamp that has died altogether"""
    if keys['classname'] == 'light':
        if rng.random() < .22: return False
        keys['light'] = str(int(float(keys.get('light', '300')) * rng.uniform(.7, 1.0)))
    return True
