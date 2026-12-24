"""The starting room as a training hall, after Quake III's tutorial room but in OpenArena's paint: a console with the
OA emblem turning over it, a mirror in the middle with a flickering OPENARENA screen above, a hole to the sky,
torn wall panels and electricity.  Every picture is drawn here; the emblem is OpenArena's own (GPL)."""
import io, math, random, zipfile
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import demo_decor as decor

LOGO = ('pak6-patch085.pk3', 'textures/cosmo_light/oa_logo01.tga')


def pictures(demo):
    """-> {name: picture}; demo is the folder that holds baseoa"""
    rnd = random.Random(7)
    logo = Image.open(io.BytesIO(zipfile.ZipFile(demo + 'baseoa/' + LOGO[0]).read(LOGO[1]))).convert('RGBA')
    mask = logo.getchannel('A')
    mask = mask.crop(mask.getbbox())
    out = {}

    def emblem(canvas, centre, width, colour):
        m = mask.resize((width, width * mask.height // mask.width), Image.LANCZOS)
        canvas.paste(Image.new('RGB', m.size, colour), (centre[0] - m.width // 2, centre[1] - m.height // 2), m)

    # the console's top, drawn as you stand at it, then turned to suit the floor projection
    top = Image.new('RGB', (256, 256), (9, 11, 12))
    glow = Image.new('RGB', (256, 256))
    for im in (top, glow):
        d = ImageDraw.Draw(im)
        for x, y, r, c in ((54, 190, 36, (190, 45, 30)), (128, 186, 48, (50, 210, 160)), (202, 190, 36, (190, 45, 30))):
            for ring, gap in ((r, 20), (r * 2 // 3, 70)):
                for a in range(0, 360, 90):
                    d.arc((x - ring, y - ring, x + ring, y + ring), a + gap / 2 + ring, a + 90 - gap / 2 + ring, fill=c, width=r // 6)
            d.ellipse((x - 7, y - 7, x + 7, y + 7), fill=c)
        for col, c in ((20, (60, 190, 150)), (148, (170, 60, 45))):
            for row in range(9):
                x = col
                while x < col + 80:
                    w = rnd.randrange(5, 18)
                    d.line((x, 24 + row * 11, min(x + w, col + 90), 24 + row * 11), fill=c, width=3)
                    x += w + 6
        emblem(im, (128, 62), 76, (60, 220, 170))
    out['console'] = top.rotate(-90)
    out['console_glow'] = glow.rotate(-90)

    # the emblem in the air over it, and the light it stands in
    holo = Image.new('RGB', (256, 256))
    emblem(holo, (128, 128), 210, (190, 255, 215))
    halo = holo.filter(ImageFilter.GaussianBlur(9))
    out['holo_logo'] = Image.merge('RGB', [Image.eval(a, lambda v: v) for a in holo.split()])
    out['holo_logo'] = Image.blend(halo, holo, .7)
    orb = Image.new('RGB', (128, 128))
    d = ImageDraw.Draw(orb)
    for r in range(60, 0, -2):
        k = (1 - r / 60) ** 1.6
        d.ellipse((64 - r, 64 - r, 64 + r, 64 + r), fill=(int(30 * k), int(170 * k), int(95 * k)))
    out['orb'] = orb

    # a faint cold tint and two glints on the mirror, already multiplied by their own strength
    mirror = Image.new('RGBA', (256, 256), (6, 10, 16, 26))
    d = ImageDraw.Draw(mirror)
    for x, w in ((60, 26), (112, 9)):
        d.polygon([(x, 0), (x + w, 0), (x + w - 90, 256), (x - 90, 256)], fill=(22, 26, 32, 30))
    d.rectangle((0, 0, 255, 255), outline=(30, 60, 80, 120), width=5)
    out['mirror'] = mirror

    black = mask.resize((232, 232 * mask.height // mask.width), Image.LANCZOS)    # the emblem, stencilled in black
    back = Image.new('RGBA', (256, 256))
    back.paste((8, 8, 8, 255), (12, 128 - black.height // 2), black)
    out['back_logo'] = back

    # the screen: four frames of snow, the name, and the blue line that climbs it
    for n in range(4):
        snow = Image.new('RGB', (128, 128))
        snow.putdata([(rnd.randrange(34), rnd.randrange(30), rnd.randrange(46)) for _ in range(128 * 128)])
        out['static%d' % n] = snow.resize((256, 256), Image.NEAREST)
    name = Image.new('RGB', (512, 224))
    emblem(name, (256, 56), 150, (255, 150, 40))
    d = ImageDraw.Draw(name)
    font = ImageFont.truetype('C:/Windows/Fonts/impact.ttf', 104)
    word = Image.new('L', (900, 160))
    ImageDraw.Draw(word).text((10, 10), 'OPENARENA', font=font, fill=255)
    word = word.crop(word.getbbox()).resize((476, 100), Image.LANCZOS)
    paint = Image.new('RGB', word.size)
    for y in range(word.height):
        ImageDraw.Draw(paint).line((0, y, word.width, y), fill=(255, 190 - y, 60 - y // 2) if y % 6 else (150, 90, 30))
    name.paste(paint, (18, 112), word)
    out['screen_name'] = name.resize((256, 256), Image.LANCZOS)
    line = Image.new('RGB', (16, 256))
    d = ImageDraw.Draw(line)
    for y in range(-22, 23):
        k = max(0, 1 - abs(y) / 22) ** 2
        d.line((0, 128 + y, 15, 128 + y), fill=(int(60 * k), int(150 * k), int(255 * k)))
    d.rectangle((0, 127, 15, 130), fill=(190, 230, 255))
    out['screen_line'] = line

    # the lit rungs up the mirror's pillars
    bar = Image.new('RGB', (64, 256), (34, 30, 28))
    d = ImageDraw.Draw(bar)
    for y in range(6, 256, 22):
        d.rectangle((14, y, 49, y + 9), fill=(236, 226, 190), outline=(90, 70, 40), width=2)
    out['lightbar'] = bar

    # a torn-open wall panel full of cable
    panel = Image.new('RGBA', (256, 256))
    d = ImageDraw.Draw(panel)
    hole = [(128 + (104 + rnd.randrange(-18, 20)) * math.cos(a / 18 * math.tau), 128 + (104 + rnd.randrange(-18, 20)) * math.sin(a / 18 * math.tau)) for a in range(18)]
    d.polygon(hole, fill=(8, 8, 10, 255))
    for i in range(13):
        c = rnd.choice(((150, 40, 30), (190, 150, 40), (40, 90, 150), (70, 70, 74), (60, 120, 70)))
        y = 56 + i * 12
        pts = [(34 + k * 47, y + rnd.randrange(-22, 23)) for k in range(5)]
        d.line(pts, fill=c + (255,), width=rnd.choice((4, 6, 8)), joint='curve')
    inside = Image.new('L', (256, 256))
    ImageDraw.Draw(inside).polygon(hole, fill=255)
    panel.putalpha(inside)
    d = ImageDraw.Draw(panel)
    d.line(hole + hole[:1], fill=(150, 140, 125, 255), width=6)
    out['wiring'] = panel

    for n in range(6):                                                     # electricity: six jagged frames
        arc = Image.new('RGB', (256, 64))
        d = ImageDraw.Draw(arc)
        pts = [(0, 32)] + [(x, 32 + rnd.randrange(-22, 23)) for x in range(20, 250, 20)] + [(255, 32)]
        d.line(pts, fill=(60, 130, 255), width=7)
        for x, y in rnd.sample(pts[1:-1], 3):
            d.line((x, y, x + rnd.randrange(8, 30), y + rnd.randrange(-26, 27)), fill=(60, 130, 255), width=3)
        arc = arc.filter(ImageFilter.GaussianBlur(3))
        ImageDraw.Draw(arc).line(pts, fill=(215, 240, 255), width=2)
        out['arc%d' % n] = arc
    return out


def _plain(name, stages, extra=''):
    return 'textures/demo/%s\n{\n\tqer_editorimage textures/demo/%s\n\tsurfaceparm nolightmap\n\tsurfaceparm nonsolid\n\tsurfaceparm trans\n%s%s}\n' % (
        name, stages.split('textures/demo/')[1].split()[0], extra, stages)


def _stage(line, *more):
    return '\t{\n' + ''.join('\t\t%s\n' % x for x in (line,) + more) + '\t}\n'


ADD = 'blendfunc add'
SHADER = (
    'textures/demo/console\n{\n' + _stage('map $lightmap', 'rgbGen identity') +
    _stage('map textures/demo/console.tga', 'blendfunc filter') +
    _stage('map textures/demo/console_glow.tga', ADD, 'rgbGen wave sin 0.7 0.3 0 0.4') + '}\n' +
    _plain('holo_logo', _stage('clampmap textures/demo/holo_logo.tga', ADD, 'rgbGen wave sin 0.85 0.15 0 2'),
           '\tdeformVertexes autosprite\n') +
    _plain('orb', _stage('clampmap textures/demo/orb.tga', ADD), '\tdeformVertexes autosprite\n') +
    'textures/demo/mirror\n{\n\tqer_editorimage textures/demo/mirror.tga\n\tsurfaceparm nolightmap\n\tportal\n' +
    _stage('map textures/demo/mirror.tga', 'blendfunc GL_ONE GL_ONE_MINUS_SRC_ALPHA', 'depthwrite') + '}\n' +
    'textures/demo/screen\n{\n\tsurfaceparm nolightmap\n' +
    _stage('animMap 14 textures/demo/static0.tga textures/demo/static1.tga textures/demo/static2.tga textures/demo/static3.tga') +
    _stage('map textures/demo/screen_name.tga', ADD, 'rgbGen wave square 0.5 0.5 0 0.45') +
    _stage('map textures/demo/screen_line.tga', ADD, 'tcMod scroll 0 0.55') + '}\n' +
    'textures/demo/lightbar\n{\n\tsurfaceparm nolightmap\n\tq3map_surfacelight 250\n' +
    _stage('map textures/demo/lightbar.tga') + '}\n' +
    _plain('wiring', _stage('map textures/demo/wiring.tga', 'alphaFunc GE128', 'depthWrite'), '\tpolygonOffset\n') +
    _plain('back_logo', _stage('map textures/demo/back_logo.tga', 'alphaFunc GE128', 'depthWrite'), '\tpolygonOffset\n') +
    _plain('arc', _stage('animMap 11 ' + ' '.join('textures/demo/arc%d.tga' % n for n in range(6)), ADD,
                         'rgbGen wave noise 0.6 0.6 0 9'), '\tcull disable\n') +
    'textures/demo/sky\n{\n\tqer_editorimage textures/skies/topclouds.tga\n\tsurfaceparm noimpact\n\tsurfaceparm nolightmap\n'
    '\tsurfaceparm sky\n\tq3map_surfacelight 60\n\tskyParms - 512 -\n' +
    _stage('map textures/skies/stars.tga', 'tcMod scale 3 3') +
    _stage('map textures/skies/topclouds.tga', ADD, 'rgbGen const ( 0.45 0.5 0.7 )', 'tcMod scroll -0.01 0.012', 'tcMod scale 2 2') + '}\n')


def hall(box, spark, X0, Y0, Z0, X1, Y1, Z1):
    """-> (detail brushes, mirror and screen brushes, entities)"""
    world, flat, ents = [], [], []
    cx = (X0 + X1) // 2
    point = lambda cls, x, y, z, **kw: ents.append((dict(classname=cls, origin='%d %d %d' % (x, y, z), **kw), []))

    # ---- the console on the right wall ----
    px, py = X1 - 46, Y0 + 320
    world.append(box(px - 22, py - 24, Z0, px + 22, py + 24, Z0 + 6, 'demo/metal'))
    world.append(box(px - 9, py - 11, Z0 + 6, px + 13, py + 11, Z0 + 32, 'demo/metal'))
    x0, x1, y0, y1 = px - 30, px + 26, py - 38, py + 38
    pts = [(x0, y0, Z0 + 28), (x1, y0, Z0 + 28), (x1, y1, Z0 + 28), (x0, y1, Z0 + 28),
           (x0, y0, Z0 + 36), (x1, y0, Z0 + 56), (x1, y1, Z0 + 56), (x0, y1, Z0 + 36)]
    wedge = decor.solid(pts, ((0, 1, 2), (4, 5, 6), (0, 1, 5), (1, 2, 6), (2, 3, 7), (3, 0, 4)), 'demo/metal').split('\n')
    sx, sy = (x1 - x0) / 256, (y1 - y0) / 256
    wedge[1] = wedge[1].replace('demo/metal 0 0 0 0.25 0.25', 'demo/console %.3f %.3f 0 %.6f %.6f' % (-x0 / sx % 256, y1 / sy % 256, sx, sy))
    world.append('\n'.join(wedge))
    for r, shader, dx in ((30, 'demo/orb', 1), (20, 'demo/holo_logo', 0)):
        flat.append(decor.fitted(box, px - 6 + dx, py - r, Z0 + 90 - r, px - 5 + dx, py + r, Z0 + 90 + r, shader, 'common/nodraw', ('x0',)))
    point('light', px - 30, py, Z0 + 90, light='90', _color='0.3 1 0.6')
    ring = []                                                                    # the two brackets circling the emblem
    for start in (-55, 125):
        arc = [(px - 6 + 31 * math.cos(math.radians(a)), py, Z0 + 90 + 31 * math.sin(math.radians(a))) for a in range(start, start + 111, 22)]
        ring += [decor.strut(p, q, 2.5, 'demo/metal') for p, q in zip(arc, arc[1:])]
        mid = arc[len(arc) // 2]
        ring.append(box(int(mid[0]) - 5, py - 4, int(mid[2]) - 8, int(mid[0]) + 5, py + 4, int(mid[2]) + 8, 'demo/metal'))
    ring.append(box(px - 14, py - 8, Z0 + 82, px + 2, py + 8, Z0 + 98, 'common/origin'))
    ents.append(({'classname': 'func_rotating', 'speed': '55'}, ring))

    # ---- the mirror in the middle, its pillars, and the screen over it ----
    my = Y0 + 330
    world.append(box(cx - 58, my + 1, Z0, cx + 58, my + 14, Z0 + 136, 'demo/metal'))
    flat.append(box(cx - 56, my, Z0 + 6, cx + 56, my + 1, Z0 + 134, 'common/caulk', {'y0': 'demo/mirror'}))
    flat.append(decor.fitted(box, cx - 56, my + 14, Z0 + 16, cx + 56, my + 15, Z0 + 128, 'demo/back_logo', 'common/nodraw', ('y1',)))
    point('misc_portal_surface', cx, my - 24, Z0 + 70)
    for side in (-1, 1):
        a, b = sorted((cx + side * 56, cx + side * 78))
        world.append(box(a, my - 8, Z0, b, my + 18, Z0 + 144, 'demo/metal'))
        flat.append(decor.fitted(box, a + 4, my - 9, Z0 + 10, b - 4, my - 8, Z0 + 134, 'demo/lightbar', 'demo/metal', ('y0',)))
    world.append(box(cx - 80, my - 10, Z0 + 136, cx + 80, my + 20, Z0 + 148, 'demo/metal'))
    world.append(box(cx - 80, my - 10, Z0, cx + 80, my + 20, Z0 + 5, 'demo/metal'))
    world.append(box(cx - 72, my - 6, Z0 + 150, cx + 72, my + 10, Z0 + 210, 'demo/metal'))
    flat.append(decor.fitted(box, cx - 68, my - 8, Z0 + 154, cx + 68, my - 6, Z0 + 206, 'demo/screen', 'demo/metal', ('y0',)))
    flat.append(decor.fitted(box, cx - 68, my + 10, Z0 + 154, cx + 68, my + 12, Z0 + 206, 'demo/screen', 'demo/metal', ('y1',)))
    for x in (cx - 60, cx + 60):
        world.append(decor.strut((x, my + 2, Z0 + 210), (x, my + 2, Z1), 3, 'demo/metal'))
    point('light', cx, my - 56, Z0 + 180, light='70', _color='1 0.55 0.3')

    # ---- torn panels and electricity ----
    rnd = random.Random(3)

    def arc(p, q, width=16):
        """one flat quad of lightning from p to q, hanging upright"""
        dx, dy = q[0] - p[0], q[1] - p[1]
        if abs(dx) >= abs(dy):
            flat.append(decor.fitted(box, min(p[0], q[0]), p[1], p[2] - width, max(p[0], q[0]), p[1] + 1, p[2] + width, 'demo/arc', 'common/nodraw', ('y0',)))
        else:
            flat.append(decor.fitted(box, p[0], min(p[1], q[1]), p[2] - width, p[0] + 1, max(p[1], q[1]), p[2] + width, 'demo/arc', 'common/nodraw', ('x0',)))

    for wall, face, out in ((X0, 'x1', 1), (X1, 'x0', -1)):
        for n, (y, z) in enumerate(((Y0 + 108, Z0 + 64), (Y0 + 512, Z0 + 96))):
            a, b = sorted((wall, wall + out))
            flat.append(decor.fitted(box, a, y - 48, z - 40, b, y + 48, z + 40, 'demo/wiring', 'common/nodraw', (face,)))
            arc((wall + out * 4, y - 36, z + rnd.randrange(-12, 13)), (wall + out * 4, y + 36, z), 18)
            for k in (-14, 16):                                              # cable spilling out to the floor
                world.append(decor.strut((wall + out * 2, y + k, z - 24), (wall + out * 20, y + k + 8, Z0 + 2), 1.5, 'demo/metal'))
            point('light', wall + out * 28, y, z, light='55', _color='0.35 0.6 1')
        arc((wall + out * 10, Y0 + 40, Z0 + 164), (wall + out * 10, Y1 - 40, Z0 + 164), 9)    # along the red strip
    arc((cx - 140, Y1 - 30, Z0 + 150), (cx + 140, Y1 - 30, Z0 + 150), 14)                    # across the gate
    return world, flat, ents


def skylight(box, X0, Y0, Z0, X1, Y1, Z1, ceiling, wall):
    """the ceiling with a torn hole in it, a short shaft and the sky at the top of it -> (brushes, detail brushes, entities)"""
    W = 'common/caulk'
    cx = (X0 + X1) // 2
    a, b, c, d = cx - 72, cx + 72, Y0 + 136, Y0 + 248
    solid = [box(x0, y0, Z1, x1, y1, Z1 + 16, W, {'z0': ceiling, **edge})
             for x0, y0, x1, y1, edge in ((X0 - 16, Y0 - 16, X1 + 16, c, {'y1': wall}), (X0 - 16, d, X1 + 16, Y1 + 16, {'y0': wall}),
                                          (X0 - 16, c, a, d, {'x1': wall}), (b, c, X1 + 16, d, {'x0': wall}))]
    top = Z1 + 72
    solid += [box(a - 16, c, Z1 + 16, a, d, top, W, {'x1': wall}), box(b, c, Z1 + 16, b + 16, d, top, W, {'x0': wall}),
              box(a - 16, c - 16, Z1 + 16, b + 16, c, top, W, {'y1': wall}), box(a - 16, d, Z1 + 16, b + 16, d + 16, top, W, {'y0': wall}),
              box(a - 16, c - 16, top, b + 16, d + 16, top + 16, W, {'z0': 'demo/sky'})]
    rnd, torn = random.Random(11), []
    for i in range(14):                                                          # bent metal round the edge
        along = rnd.random()
        x, y = ((a + along * (b - a), c if i % 4 == 0 else d) if i % 2 == 0 else (a if i % 4 == 1 else b, c + along * (d - c)))
        tip = (x + (cx - x) * rnd.uniform(.12, .34), y + ((c + d) / 2 - y) * rnd.uniform(.12, .34), Z1 - rnd.uniform(2, 22))
        torn.append(decor.spike((x, y, Z1 + 1), tip, rnd.uniform(4, 9), 'demo/metal'))
    lamp = [({'classname': 'light', 'origin': '%d %d %d' % (cx, (c + d) // 2, Z1 + 24), 'light': '160', '_color': '0.55 0.65 1'}, [])]
    return solid, torn, lamp
