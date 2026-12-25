"""The Expansion's main menu for EntityPlus: a painted backdrop from the Temple itself and a menu (vm/ui.qvm) built
with TEMPLE_MENU.   python -I tools/make_temple_menu.py <out.pk3> [DEMO_MENU]
The code is ep_src/code/q3_ui/ui_menu.c; the picture is tools/manual_maps/temple.jpg, taken in the game."""
import io, math, os, random, subprocess, sys, zipfile
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

out = sys.argv[1]
random.seed(3)
W, H = 1280, 960
im = Image.open('tools/manual_maps/temple.jpg').convert('RGB')
k = max(W / im.width, H / im.height)
im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
im = im.crop(((im.width - W) // 2, (im.height - H) // 2, (im.width - W) // 2 + W, (im.height - H) // 2 + H))
im = Image.eval(im, lambda v: round(v * .72))


def shade(box, strength):
    global im
    m = Image.new('L', (W, H), 0)
    ImageDraw.Draw(m).rectangle(box, fill=strength)
    im = Image.composite(Image.new('RGB', (W, H), (6, 3, 3)), im, m.filter(ImageFilter.GaussianBlur(90)))


shade((-200, -200, W + 200, 270), 225)                  # behind the title
shade((-200, 450, 530, H + 200), 215)                   # behind the buttons
d = ImageDraw.Draw(im)
head = lambda s: ImageFont.truetype('C:/Windows/Fonts/impact.ttf', s)
d.text((W // 2, 120), 'TEMPLE OF NOTRE DAME', font=head(118), fill=(232, 222, 200), anchor='mm', stroke_width=5, stroke_fill=(20, 6, 4))
d.line((250, 196, W - 250, 196), fill=(214, 90, 40), width=5)
d.text((W // 2, 232), 'OPENARENA:TAEON   /   THE EXPANSION   /   EARLY VERSION', font=head(34), fill=(255, 143, 41), anchor='mm')
for _ in range(340):                                    # embers coming up off the lava
    x, y = random.uniform(0, W), H - abs(random.gauss(0, 330))
    r = random.uniform(1, 3.2)
    d.ellipse((x - r, y - r, x + r, y + r), fill=(255, random.randint(110, 210), 40))

# OpenArena's mark, burnt: black char, molten cracks, a rim still alight and sparks leaving it
S = 440
oa = zipfile.ZipFile('C:/Games/openarena-demo/baseoa/pak6-patch085.pk3').read('textures/cosmo_light/oa_logo01.tga')
mark = Image.open(io.BytesIO(oa)).convert('RGBA')
mark = mark.crop(mark.getbbox())
mark = mark.resize((S, round(mark.height * S / mark.width)), Image.LANCZOS)
# three see-through pictures, all the same square, for ui_menu.c to stack and animate
PAD = 60
C = S + 2 * PAD
mask = Image.new('L', (C, C), 0)
MX, MY = 750, 500                                        # where the mark sits on the 1280x960 page
mask.paste(mark.getchannel('A'), (PAD, (C - mark.height) // 2))


def grain(cell):
    g = Image.new('L', (C // cell + 2, C // cell + 2))
    g.putdata([random.randrange(256) for _ in range(g.width * g.height)])
    return g.resize((g.width * cell, g.height * cell), Image.BICUBIC).crop((0, 0, C, C))


def flat(colour):
    return Image.new('RGB', (C, C), colour)


char = Image.merge('RGB', [grain(9).point(lambda v: round(10 + v * k)) for k in (.13, .09, .08)])
cracks = ImageChops.difference(grain(30), grain(30)).point(lambda v: max(0, 255 - v * 17))
heat = grain(80).point(lambda v: max(0, min(255, (v - 70) * 3)))
molten = ImageChops.multiply(cracks, heat)
char = Image.composite(flat((255, 120, 18)), char, molten)
char = Image.composite(flat((255, 214, 90)), char, molten.point(lambda v: max(0, v - 150) * 2))
rim = ImageChops.subtract(mask, mask.filter(ImageFilter.MinFilter(9)))
rim = ImageChops.multiply(rim, grain(36).point(lambda v: max(0, min(255, (v - 40) * 2))))
char = Image.composite(flat((255, 150, 30)), char, rim)
halo = ImageChops.lighter(mask.filter(ImageFilter.GaussianBlur(26)).point(lambda v: min(255, v * 2)),
                          rim.filter(ImageFilter.GaussianBlur(9)))


def tga(colour, alpha):
    pic = colour.convert('RGBA')
    pic.putalpha(alpha)
    b = io.BytesIO()
    pic.resize((512, 512), Image.LANCZOS).save(b, 'TGA')
    return b.getvalue()


LAYERS = {'logo': tga(char, mask), 'glow': tga(flat((255, 112, 20)), halo), 'sheen': tga(flat((255, 244, 205)), mask)}
# the box ui_menu.c draws them in, in the menu's own 640x480
print('logo box:', (MX - PAD) / 2, (MY - (C - mark.height) / 2) / 2, C / 2)

pic = io.BytesIO()
im.resize((1024, 1024), Image.LANCZOS).save(pic, 'JPEG', quality=92)

# the way in: the same place, darker, with the title and why you are there
way = Image.open('tools/manual_maps/temple.jpg').convert('RGB').resize((W, H), Image.LANCZOS)
way = Image.eval(way.filter(ImageFilter.GaussianBlur(3)), lambda v: round(v * .34))
d = ImageDraw.Draw(way)
d.text((W // 2, 96), 'TEMPLE OF NOTRE DAME', font=head(96), fill=(232, 222, 200), anchor='mm', stroke_width=5, stroke_fill=(20, 6, 4))
d.line((300, 160, W - 300, 160), fill=(214, 90, 40), width=5)
story = ImageFont.truetype('C:/Windows/Fonts/georgiai.ttf', 34)
for i, line in enumerate(('The AGM teleporter did not survive your arrival. There is no way back.',
                          'Something with wings is awake, and it is not alone.')):
    d.text((W // 2, 216 + i * 48), line, font=story, fill=(222, 210, 190), anchor='mm')
d.text((W // 2, 356), 'HOW BAD SHOULD IT BE?', font=head(36), fill=(255, 143, 41), anchor='mm')
for _ in range(260):
    x, y = random.uniform(0, W), H - abs(random.gauss(0, 240))
    r = random.uniform(1, 2.8)
    d.ellipse((x - r, y - r, x + r, y + r), fill=(255, random.randint(110, 210), 40))
way_pic = io.BytesIO()
way.resize((1024, 1024), Image.LANCZOS).save(way_pic, 'JPEG', quality=92)

subprocess.run([sys.executable, '-I', 'tools/build_ui.py', 'ep_src', out, 'TEMPLE_MENU', *sys.argv[2:]], check=True)
with zipfile.ZipFile(out, 'a', zipfile.ZIP_DEFLATED) as z:
    z.writestr('menu/backgrounds/temple.jpg', pic.getvalue())
    z.writestr('menu/backgrounds/temple_way.jpg', way_pic.getvalue())
    for name, data in LAYERS.items():
        z.writestr('menu/temple/%s.tga' % name, data)
print('wrote', out)
