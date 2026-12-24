"""Leth: Major's unused black skin, given a face of her own and made into a bot (our Daemia).

Writes zz_leth.pk3 into the demo. Delete that file to undo. Run: python -I tools/make_leth.py
The painted textures are also left in work/leth/ to look at or edit.
"""
import io, os, sys, zipfile
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter

OA = 'C:/Games/openarena-0.8.8/baseoa/'
PK3 = 'C:/Games/openarena-demo/baseoa/zz_leth.pk3'
WORK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work', 'leth')


def original(name):
    with zipfile.ZipFile(OA + 'pak2-players.pk3') as z:
        return Image.open(io.BytesIO(z.read(name))).convert('RGB')


def soft(size, draw, blur):
    mask = Image.new('L', size, 0)
    draw(ImageDraw.Draw(mask))
    return mask.filter(ImageFilter.GaussianBlur(blur))


def tint(img, rgb, mask, strength=1.0):
    """recolour under the mask, keeping the painted light and shade"""
    grey = img.convert('L')
    colour = Image.merge('RGB', [grey.point(lambda v, c=c: min(255, v * c // 128)) for c in rgb])
    return Image.composite(colour, img, mask.point(lambda v: int(v * strength)))


def face():
    img = original('models/players/major/head.tga').resize((512, 512))
    r, g, b = img.split()
    # skin is the only warm, light thing on the sheet
    skin = ImageChops.subtract(r, b).point(lambda v: 255 if v > 30 else 0).filter(ImageFilter.GaussianBlur(1.5))
    pale = ImageEnhance.Brightness(ImageEnhance.Color(img).enhance(0.22)).enhance(1.08)
    img = Image.composite(pale, img, skin)
    # a black band of paint across the eyes, ragged at the ends
    band = soft(img.size, lambda d: d.polygon([(150, 160), (200, 166), (238, 176), (274, 166), (326, 158),
                                              (312, 180), (330, 190), (280, 196), (240, 188), (196, 197),
                                              (150, 190), (168, 178)], fill=255), 2.5)
    img = tint(img, (34, 30, 40), band, 0.9)
    # red eyes
    for x, y in ((205, 180), (271, 180)):
        iris = soft(img.size, lambda d: d.ellipse((x - 7, y - 6, x + 7, y + 6), fill=255), 1.2)
        img = Image.composite(Image.new('RGB', img.size, (235, 40, 30)), img, iris)
        ImageDraw.Draw(img).ellipse((x - 2, y - 3, x + 2, y + 3), fill=(20, 0, 0))
        ImageDraw.Draw(img).point((x - 3, y - 3), fill=(255, 220, 210))
    # dark lips
    lips = soft(img.size, lambda d: d.ellipse((215, 236, 262, 266), fill=255), 3)
    img = tint(img, (80, 30, 46), lips, 0.85)
    # an old scar, brow to cheek
    scar = soft(img.size, lambda d: (d.line([(285, 146), (279, 165)], fill=255, width=2),
                                     d.line([(268, 196), (258, 226)], fill=255, width=2)), 0.8)
    img = Image.composite(Image.new('RGB', img.size, (140, 84, 86)), img, scar.point(lambda v: v * 6 // 10))
    # one white lock in the black hair
    lock = soft(img.size, lambda d: d.polygon([(262, 0), (292, 0), (300, 60), (288, 128), (270, 122), (276, 56)],
                                              fill=255), 4)
    lit = img.convert('L').point(lambda v: min(255, int(70 + v * 2.6)))
    img = Image.composite(Image.merge('RGB', (lit, lit, lit)), img,
                          ImageChops.multiply(lock, ImageChops.invert(skin)))
    return img


def build(icon=None):
    os.makedirs(WORK, exist_ok=True)
    head = face()
    head.save(WORK + '/leth_head.png')
    tga = io.BytesIO()
    head.save(tga, 'TGA')
    with zipfile.ZipFile(PK3, 'w', zipfile.ZIP_DEFLATED) as out:
        out.writestr('models/players/major/leth_head.tga', tga.getvalue())
        out.writestr('models/players/major/head_leth.skin', 'h_head,models/players/major/leth_head.tga\ntag_head,\n')
        if os.path.exists(WORK + '/icon_leth.png'):
            icon = io.BytesIO()
            Image.open(WORK + '/icon_leth.png').convert('RGBA').save(icon, 'TGA')
            out.writestr('models/players/major/icon_leth.tga', icon.getvalue())
        out.writestr('scripts/leth.bot', '{\nname Leth\nmodel major/leth\naifile bots/major_c.c\n}\n')
    print('wrote', PK3)


if __name__ == '__main__':
    build()
