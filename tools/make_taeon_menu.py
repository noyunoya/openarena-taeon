"""The OpenArena:Taeon menu art: dark green backdrop and the corroded OA logo and name.  The logo is
tools/android/logo.png (tools/make_taeon_icon.py); the buttons keep OpenArena's own solid lettering.
   python -I tools/make_taeon_menu.py <folder>      writes the pictures and shaders there; build_ui_oa packs them"""
import glob, io, os, random, sys, zipfile
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def noise(rng, size, cells):
    cw, ch = cells, max(2, cells * size[1] // size[0])
    n = Image.frombytes('L', (cw, ch), bytes(rng.randrange(256) for _ in range(cw * ch)))
    return n.resize(size, Image.BICUBIC)


def corrode(rng, shape, holes, radii):
    """shape is a mask; -> (green metal picture, the mask with pits eaten through it)"""
    size = shape.size
    pits = Image.new('L', size)
    d = ImageDraw.Draw(pits)
    px = shape.load()
    solid = [(x, y) for x in range(0, size[0], 3) for y in range(0, size[1], 3) if px[x, y] > 128]
    for x, y in rng.sample(solid, min(holes, len(solid))):
        r = rng.choice(radii)
        d.ellipse((x - r, y - r, x + r, y + r), fill=255)
    pits = ImageChops.add(pits.filter(ImageFilter.GaussianBlur(radii[0] * .6)), noise(rng, size, size[0] // 8), 1.0, -128)
    pits = pits.point(lambda v: 255 if v > 120 else 0).filter(ImageFilter.GaussianBlur(.8))
    eaten = ImageChops.multiply(shape, ImageChops.invert(pits))
    flat = lambda c: Image.new('RGB', size, c)
    green = Image.composite(flat((150, 235, 96)), flat((54, 138, 48)), noise(rng, size, 22).point(lambda v: max(0, min(255, (v - 80) * 2))))
    green = Image.composite(flat((186, 204, 70)), green, noise(rng, size, 60).point(lambda v: max(0, (v - 165) * 4)))
    rim = pits.filter(ImageFilter.GaussianBlur(radii[0])).point(lambda v: min(255, v * 3))
    return Image.composite(flat((78, 62, 18)), green, rim), eaten


def make(out):
    rng = random.Random(9)
    for d in ('menu/taeon', 'scripts'):
        os.makedirs(os.path.join(out, d), exist_ok=True)
    logo = Image.open(os.path.join(ROOT, 'tools/android/logo.png')).convert('RGBA')
    logo = logo.crop(logo.getchannel('A').point(lambda v: 255 if v > 30 else 0).getbbox())

    # the title: the emblem, and the name under it
    title = Image.new('RGBA', (1024, 256))
    mark = logo.resize((logo.width * 158 // logo.height, 158), Image.LANCZOS)
    title.alpha_composite(mark, (512 - mark.width // 2, 0))
    font = ImageFont.truetype('C:/Windows/Fonts/impact.ttf', 92)
    word = Image.new('L', (1600, 160))
    ImageDraw.Draw(word).text((10, 10), 'OPENARENA:TAEON', font=font, fill=255, spacing=4)
    word = word.crop(word.getbbox()).resize((880, 86), Image.LANCZOS)
    shape = Image.new('L', (1024, 256))
    shape.paste(word, (72, 164))
    green, eaten = corrode(rng, shape, 70, (3, 4, 5))
    edge = eaten.filter(ImageFilter.MaxFilter(5))                        # a dark outline so the name stands out
    title.alpha_composite(Image.merge('RGBA', (*Image.new('RGB', title.size, (6, 20, 6)).split(), edge)))
    title.alpha_composite(Image.merge('RGBA', (*green.split(), eaten)))
    title.save(os.path.join(out, 'menu/taeon/title.tga'))

    alpha = title.getchannel('A')
    light = ImageChops.multiply(title.convert('RGB'), Image.merge('RGB', [alpha] * 3))
    light = Image.blend(light, Image.merge('RGB', [alpha.point(lambda v: v * k // 100) for k in (80, 100, 70)]), .55)
    light.save(os.path.join(out, 'menu/taeon/shine.tga'))                # what the passing shine lights up
    soft = ImageChops.add(alpha.filter(ImageFilter.GaussianBlur(8)), alpha.filter(ImageFilter.GaussianBlur(22)))
    Image.merge('RGB', [soft.point(lambda v: v * k // 255) for k in (60, 200, 50)]).save(os.path.join(out, 'menu/taeon/glow.tga'))

    # the backdrop
    size = (1024, 1024)
    back = Image.composite(Image.new('RGB', size, (14, 42, 20)), Image.new('RGB', size, (3, 14, 8)),
                           noise(rng, size, 9).point(lambda v: max(0, min(255, (v - 70) * 2))))
    back = ImageChops.multiply(back, Image.merge('RGB', [noise(rng, size, 340).point(lambda v: 185 + v * 70 // 255)] * 3))
    big = logo.getchannel('A').resize((900, 900 * logo.height // logo.width), Image.LANCZOS)
    back.paste(Image.new('RGB', big.size, (22, 62, 28)), (330, 420), big.point(lambda v: v * 45 // 100))
    dark = Image.radial_gradient('L').resize(size).point(lambda v: max(0, v - 90))
    back = Image.composite(Image.new('RGB', size, (1, 5, 3)), back, dark)
    back.save(os.path.join(out, 'menu/taeon/back.tga'))

    # the cursor: OpenArena's arrow, filled solid and sharp; its point stays in the middle, where the menu clicks
    big = Image.new('RGBA', (512, 512))
    arrow = [(248, 248), (440, 408), (318, 418), (248, 484)]
    d = ImageDraw.Draw(big)
    d.polygon(arrow, fill=(96, 224, 52, 255))
    d.polygon([arrow[0], arrow[2], arrow[3]], fill=(58, 160, 34, 255))          # one facet in shade
    d.line(arrow + arrow[:2], fill=(6, 30, 6, 255), width=14)
    big.resize((128, 128), Image.LANCZOS).save(os.path.join(out, 'menu/taeon/cursor.tga'))

    stage = lambda name, *extra: 'menu/taeon/%s\n{\n\tnopicmip\n\tnomipmaps\n\t{\n%s\t}\n}\n' % (
        name, ''.join('\t\t%s\n' % x for x in ('map menu/taeon/%s.tga' % name,) + extra))
    open(os.path.join(out, 'scripts/zz_taeon_menu.shader'), 'w').write(
        stage('back') + stage('wall', 'blendfunc blend') + stage('cursor', 'blendfunc blend') + stage('title', 'blendfunc blend', 'rgbGen vertex') +
        stage('shine', 'blendfunc add', 'rgbGen vertex') + stage('glow', 'blendfunc add', 'rgbGen vertex'))


def green_art(out):
    """OpenArena's blue buttons, frames and arrows, turned our green: same names, so they take their places"""
    found = {}
    for path in sorted(glob.glob('C:/Games/openarena-demo/baseoa/pak*.pk3'), key=str.upper):
        pack = zipfile.ZipFile(path)
        for name in pack.namelist():
            if name.lower().startswith('menu/art_blueish/') and name.lower().endswith(('.tga', '.png', '.jpg')):
                found[name] = pack, name
    for name, (pack, _) in found.items():
        im = Image.open(io.BytesIO(pack.read(name))).convert('RGBA')
        tinted = ImageOps.colorize(im.convert('L'), black=(0, 6, 0), mid=(48, 140, 36), white=(214, 255, 196)).convert('RGBA')
        tinted.putalpha(im.getchannel('A'))
        to = os.path.join(out, name)
        os.makedirs(os.path.dirname(to), exist_ok=True)
        tinted.save(to) if not name.lower().endswith('.jpg') else tinted.convert('RGB').save(to, quality=95)


def wall(out):
    """behind the player model: a wall of green metal plates, corroded like the logo"""
    rng = random.Random(23)
    size = (512, 512)
    green, eaten = corrode(rng, Image.new('L', size, 255), 110, (3, 4, 6, 8))
    metal = Image.composite(green, Image.new('RGB', size, (10, 26, 8)), eaten)
    metal = ImageChops.multiply(metal, Image.merge('RGB', [noise(rng, size, 200).point(lambda v: 150 + v * 105 // 255)] * 3))
    metal = metal.point(lambda v: v * 46 // 100)                       # dim, so the model stands out in front of it
    d = ImageDraw.Draw(metal)
    seam = lambda *ends: d.line(ends, fill=(2, 10, 3), width=6)
    for y in (0, 170, 341, 509):
        seam(0, y, 511, y)
        d.line((0, y + 4, 511, y + 4), fill=(58, 112, 40), width=2)
    for x, top, bottom in ((2, 0, 512), (509, 0, 512), (320, 0, 170), (150, 170, 341), (356, 341, 512)):
        seam(x, top, x, bottom)
    for y in (16, 154, 186, 325, 357, 495):
        for x in (18, 132, 302, 374, 494):
            d.ellipse((x - 6, y - 6, x + 6, y + 6), fill=(8, 22, 6))
            d.ellipse((x - 4, y - 5, x + 3, y + 2), fill=(92, 150, 58))
    # only a small patch of it shows, behind the model, where a faint light falls on it
    spot = Image.new('L', size)
    ImageDraw.Draw(spot).ellipse((245, 170, 465, 440), fill=255)
    spot = spot.filter(ImageFilter.GaussianBlur(55))
    lit = ImageChops.multiply(metal, Image.merge('RGB', [spot.point(lambda v: 120 + v * 250 // 255)] * 3))
    lit = ImageChops.add(lit, Image.merge('RGB', [spot.point(lambda v: v * k // 255) for k in (22, 58, 16)]))
    wall = lit.convert('RGBA')
    wall.putalpha(spot.point(lambda v: v * 235 // 255))
    wall.save(os.path.join(out, 'menu/taeon/wall.tga'))


if __name__ == '__main__':
    make(sys.argv[1])
    green_art(sys.argv[1])
    wall(sys.argv[1])
