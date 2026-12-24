"""The demo's two IronSnouts: the hero in Quake's Ranger colours, and the boss Krusade.
Same meshes and animations as make_snout.py, repainted by us.
   python -I tools/make_snout_cast.py"""
import os, random, sys
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_snout as s

TEAM = {'red': (200, 45, 35), 'blue': (50, 95, 215)}


def ramp(v, stops):
    """brightness 0..1 -> a colour along the stops"""
    x = max(0.0, min(0.999, v)) * (len(stops) - 1)
    i = int(x)
    return tuple(int(a + (b - a) * (x - i)) for a, b in zip(stops[i], stops[i + 1]))


def repaint(im, kind, skin):
    """the original is green armour, grey-black joints, and bright lights and visor"""
    hsv, rgb = im.convert('HSV').load(), im.load()
    edges = im.convert('L').filter(ImageFilter.FIND_EDGES).load()
    out = Image.new('RGB', im.size)
    px = out.load()
    noise = random.Random(7)
    rough = Image.new('L', (64, 64))
    rough.putdata([noise.randrange(256) for _ in range(64 * 64)])
    rough = rough.resize(im.size, Image.BICUBIC).load()
    for y in range(im.size[1]):
        for x in range(im.size[0]):
            h, sat, v = hsv[x, y]
            r, g, b = rgb[x, y]
            lum = (r * 3 + g * 6 + b) / 2550
            light = sat > 140 and v > 150                  # lamps, pads and the visor
            armour = sat > 55 and not light
            if kind == 'ranger':
                if light: c = ramp(lum * 1.2, ((90, 45, 10), (200, 120, 30), (255, 205, 110)))        # amber, brass
                elif armour:                                                                         # rusty brown and tan
                    c = ramp(lum * 1.9, ((28, 17, 10), (98, 58, 30), (150, 100, 55), (196, 158, 105)))
                    if rough[x, y] > 165: c = tuple(int(k * f) for k, f in zip(c, (0.95, 0.75, 0.55)))
                else: c = ramp(lum * 1.4, ((10, 8, 5), (52, 46, 28), (105, 98, 66)))                  # dull olive undersuit
                if skin in TEAM and (armour or light): c = tuple((k + t * lum * 2) // 2 for k, t in zip(c, TEAM[skin]))
            else:
                lamp = TEAM['blue'] if skin == 'blue' else (190, 8, 6)
                if light: c = ramp(lum * 1.5, ((60, 0, 0) if skin != 'blue' else (0, 0, 60), lamp,
                                               tuple(min(255, k + 45) for k in lamp)))
                elif armour:                                                                         # blackened gunmetal
                    c = ramp(lum * 1.5, ((6, 6, 8), (34, 36, 42), (68, 72, 80), (130, 134, 142)))
                    if edges[x, y] > 100 and rough[x, y] > 150: c = (150, 152, 158)                   # paint worn to steel
                else: c = ramp(lum, ((5, 5, 6), (40, 40, 44), (80, 80, 86)))
            px[x, y] = tuple(int(k) for k in c)
    return out


def slit(im, visor_paint):
    """put the visor edit's single slit on the clean paint: its eyes go dark, its slit lights up"""
    box = (115, 50, 250, 105)                      # where the face is on the 512 texture
    base = im.crop(box); hsv = base.convert('HSV')
    dark = Image.new('RGB', base.size, (14, 14, 16))
    base.paste(dark, mask=hsv.split()[1].point(lambda v: 255 if v > 140 else 0))
    edit = visor_paint.crop(box); eh, es, ev = edit.convert('HSV').split()
    bright = Image.new('L', base.size)
    bright.putdata([255 if a > 150 and b > 190 else 0 for a, b in zip(es.getdata(), ev.getdata())])
    base.paste(edit, mask=bright)
    out = im.copy(); out.paste(base, box[:2])
    return out


def cross_at(p, n):
    """is this point of the body under one of Krusade's painted crosses?  p, n = position and facing, rig units"""
    def cross(a, b, high, wide, thick):
        return (abs(a) < thick and abs(b) < high) or (abs(a) < wide and abs(b - high * 0.3) < thick)
    if n[0] > 0.35 and p[0] > 0 and cross(p[1], p[2] - 5.55, 0.62, 0.42, 0.13): return True             # chest
    return (n[0] > 0.2 or n[2] > 0.4) and p[1] > 0.9 and cross(p[1] - 1.5, p[2] - 6.2, 0.38, 0.27, 0.09)               # left shoulder


def texels(rig, pts, mesh, size):
    """every texel of one mesh's texture: (x, y, position, facing)"""
    for a, b, c, number in rig.faces:
        if number != mesh: continue
        uv = [(rig.uv[i][0] % 1 * size, rig.uv[i][1] % 1 * size) for i in (a, b, c)]
        e1, e2 = s.vsub(pts[b], pts[a]), s.vsub(pts[c], pts[a])
        n = (e2[1]*e1[2] - e2[2]*e1[1], e2[2]*e1[0] - e2[0]*e1[2], e2[0]*e1[1] - e2[1]*e1[0])
        length = sum(k * k for k in n) ** 0.5 or 1
        n = tuple(k / length for k in n)
        area = (uv[1][1]-uv[2][1])*(uv[0][0]-uv[2][0]) + (uv[2][0]-uv[1][0])*(uv[0][1]-uv[2][1])
        if not area: continue
        for y in range(int(min(q[1] for q in uv)), min(size, int(max(q[1] for q in uv)) + 1)):
            for x in range(int(min(q[0] for q in uv)), min(size, int(max(q[0] for q in uv)) + 1)):
                l0 = ((uv[1][1]-uv[2][1])*(x+.5-uv[2][0]) + (uv[2][0]-uv[1][0])*(y+.5-uv[2][1])) / area
                l1 = ((uv[2][1]-uv[0][1])*(x+.5-uv[2][0]) + (uv[0][0]-uv[2][0])*(y+.5-uv[2][1])) / area
                l2 = 1 - l0 - l1
                if min(l0, l1, l2) < -0.02: continue
                yield x, y, tuple(pts[a][k]*l0 + pts[b][k]*l1 + pts[c][k]*l2 for k in range(3)), n, (l0, l1, l2), (a, b, c)


def crosses(rig, images):
    pts = rig.skin(rig.world(rig.anim('idle')[0]))
    chips = random.Random(3)
    for mesh, im in images.items():
        px = im.load()
        for x, y, p, n, _, _ in texels(rig, pts, mesh, im.size[0]):
            if cross_at(p, n) and chips.random() > 0.12:
                shade = chips.randrange(185, 225)
                px[x, y] = (shade, shade, shade - 8)


def portrait(rig, images, size=128, half=1.15, drop=0.15):
    """a head-and-shoulders picture of this very mesh and paint, seen from the front"""
    pts = rig.skin(rig.world(rig.anim('idle')[0]))
    top = max(p[2] for p in pts)
    depth, im = {}, Image.new('RGB', (size, size))
    to = lambda p: ((p[1] / half + 1) * size / 2, (top + drop - p[2]) / (2 * half) * size)
    for a, b, c, mesh in rig.faces:
        q = [to(pts[i]) for i in (a, b, c)]
        area = (q[1][1]-q[2][1])*(q[0][0]-q[2][0]) + (q[2][0]-q[1][0])*(q[0][1]-q[2][1])
        if not area: continue
        tex = images[mesh]
        e1, e2 = s.vsub(pts[b], pts[a]), s.vsub(pts[c], pts[a])
        n = (e2[1]*e1[2] - e2[2]*e1[1], e2[2]*e1[0] - e2[0]*e1[2], e2[0]*e1[1] - e2[1]*e1[0])
        shade = 0.55 + 0.75 * abs(n[0]) / ((sum(k * k for k in n) ** 0.5) or 1)
        for y in range(max(0, int(min(k[1] for k in q))), min(size, int(max(k[1] for k in q)) + 1)):
            for x in range(max(0, int(min(k[0] for k in q))), min(size, int(max(k[0] for k in q)) + 1)):
                l0 = ((q[1][1]-q[2][1])*(x+.5-q[2][0]) + (q[2][0]-q[1][0])*(y+.5-q[2][1])) / area
                l1 = ((q[2][1]-q[0][1])*(x+.5-q[2][0]) + (q[0][0]-q[2][0])*(y+.5-q[2][1])) / area
                l2 = 1 - l0 - l1
                if min(l0, l1, l2) < 0: continue
                d = pts[a][0]*l0 + pts[b][0]*l1 + pts[c][0]*l2
                if d <= depth.get((x, y), -1e9): continue
                depth[x, y] = d
                u = sum(rig.uv[i][0] * w for i, w in zip((a, b, c), (l0, l1, l2))) % 1
                v = sum(rig.uv[i][1] * w for i, w in zip((a, b, c), (l0, l1, l2))) % 1
                px = tex.getpixel((int(u * tex.size[0]), int(v * tex.size[1])))
                im.putpixel((x, y), tuple(min(255, int(k * shade)) for k in px))
    return im


if __name__ == '__main__':
    mh, js = s.BUILDS[0][2], s.BUILDS[1][2]
    s.build('ironranger', 'Ranger Snout', mh, 'aa_ironranger_model', paint='ranger')
    s.build('krusade', 'Krusade', js, 'aa_krusade_model', paint='krusade')
