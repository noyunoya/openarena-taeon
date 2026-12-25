"""Khrome, the first fight of Tier 0: OpenArena's Skelebot in its own unused bare-silver textures (pm_skin1/2, GPL),
with a moving mirror reflection so it reads as liquid metal.   python -I tools/make_khrome.py [out.pk3]"""
import io, math, sys, zipfile
from PIL import Image, ImageEnhance, ImageFilter

DEMO = 'C:/Games/openarena-demo/baseoa/'
DEST = 'models/players/skelebot/'


def targa(im):
    out = io.BytesIO(); im.save(out, 'TGA'); return out.getvalue()


def reflection():
    """what the chrome mirrors: a bright sky, a hard horizon, a dim floor, and a few soft lamps"""
    stops = ((0, (235, 245, 255)), (.42, (120, 135, 150)), (.5, (18, 22, 28)), (.56, (90, 120, 100)), (.8, (40, 46, 44)), (1, (160, 175, 170)))
    col = Image.new('RGB', (1, 256))
    for y in range(256):
        t = y / 255
        for (a, ca), (b, cb) in zip(stops, stops[1:]):
            if a <= t <= b:
                col.putpixel((0, y), tuple(int(p + (q - p) * (t - a) / (b - a)) for p, q in zip(ca, cb)))
    im = col.resize((256, 256))
    for x, y in ((40, 50), (170, 34), (222, 150)):
        lamp = Image.new('L', (256, 256))
        lamp.paste(255, (x, y, x + 22, y + 46))
        im = Image.composite(Image.new('RGB', im.size, (255, 255, 255)), im, lamp.filter(ImageFilter.GaussianBlur(7)))
    return ImageEnhance.Contrast(im).enhance(1.2)


def build(out):
    src = zipfile.ZipFile(DEMO + 'pak2-players.pk3')
    names = {n.lower(): n for n in src.namelist()}
    read = lambda n: src.read(names[n.lower()])
    shader = ''
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for i in (1, 2):
            skin = Image.open(io.BytesIO(read(DEST + 'pm_skin%d.tga' % i))).convert('RGB').resize((512, 512), Image.LANCZOS)
            skin = ImageEnhance.Contrast(skin).enhance(1.15).filter(ImageFilter.UnsharpMask(2, 80, 2))
            z.writestr(DEST + 'khrome%d.tga' % i, targa(skin))
            # the reflection is the surface, the silver skin shades it (twice multiplied), and a last glint on top
            env = DEST + 'khrome_env.tga'
            shader += ('%skhrome%d\n{\n\t{\n\t\tmap %s\n\t\ttcGen environment\n\t\ttcMod scroll 0.02 0.06\n\t\trgbGen identityLighting\n\t}\n'
                       '\t{\n\t\tmap %skhrome%d.tga\n\t\tblendfunc GL_DST_COLOR GL_SRC_COLOR\n\t\trgbGen lightingDiffuse\n\t}\n'
                       '\t{\n\t\tmap %s\n\t\tblendfunc add\n\t\ttcGen environment\n\t\trgbGen const ( 0.22 0.24 0.27 )\n\t}\n}\n\n' % (DEST, i, env, DEST, i, env))
        z.writestr(DEST + 'khrome_env.tga', targa(reflection()))
        for part in ('head', 'upper', 'lower'):
            text = read(DEST + '%s_metal.skin' % part).decode()
            text = text.replace('skin1metal.tga', 'khrome1').replace('skin2metal.tga', 'khrome2')
            z.writestr(DEST + '%s_khrome.skin' % part, text)
        icon = Image.open(io.BytesIO(read(DEST + 'icon_metal.tga'))).convert('RGBA')
        silver = ImageEnhance.Contrast(icon.convert('L')).enhance(1.35).convert('RGBA')
        silver.putalpha(icon.getchannel('A'))
        z.writestr(DEST + 'icon_khrome.tga', targa(silver))
        z.writestr('scripts/zz_khrome.shader', '\n// Khrome\n\n' + shader)
    print('wrote', out)


if __name__ == '__main__':
    build(sys.argv[1] if len(sys.argv) > 1 else DEMO + 'zz_khrome.pk3')
