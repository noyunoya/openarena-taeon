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
mask = Image.new('L', (W, H), 0)
MX, MY = 750, 500
mask.paste(mark.getchannel('A'), (MX, MY))


def grain(cell):
    g = Image.new('L', (W // cell + 2, H // cell + 2))
    g.putdata([random.randrange(256) for _ in range(g.width * g.height)])
    return g.resize((g.width * cell, g.height * cell), Image.BICUBIC).crop((0, 0, W, H))


def black(colour):
    return Image.new('RGB', (W, H), colour)


halo = mask.filter(ImageFilter.GaussianBlur(34)).point(lambda v: min(255, v * 2))
im = ImageChops.screen(im, Image.composite(black((190, 62, 6)), black((0, 0, 0)), halo))
char = Image.merge('RGB', [grain(9).point(lambda v: round(10 + v * k)) for k in (.13, .09, .08)])
cracks = ImageChops.difference(grain(30), grain(30)).point(lambda v: max(0, 255 - v * 17))
heat = grain(80).point(lambda v: max(0, min(255, (v - 70) * 3)))
molten = ImageChops.multiply(cracks, heat)
char = Image.composite(black((255, 120, 18)), char, molten)
char = Image.composite(black((255, 214, 90)), char, molten.point(lambda v: max(0, v - 150) * 2))
im = Image.composite(char, im, mask)
rim = ImageChops.subtract(mask, mask.filter(ImageFilter.MinFilter(9)))
rim = ImageChops.multiply(rim, grain(36).point(lambda v: max(0, min(255, (v - 40) * 2))))
im = Image.composite(black((255, 150, 30)), im, rim)
im = ImageChops.screen(im, Image.composite(black((200, 90, 10)), black((0, 0, 0)), rim.filter(ImageFilter.GaussianBlur(9))))
d = ImageDraw.Draw(im)
for _ in range(190):                                    # sparks drifting up and off it
    rise = abs(random.gauss(0, 120))
    x = random.gauss(MX + S / 2 + rise * .35, 110 + rise * .3)
    y = MY + mark.height * .5 - rise
    r = random.uniform(.8, 3.4) * max(.35, 1 - rise / 420)
    d.ellipse((x - r, y - r, x + r, y + r), fill=(255, random.randint(120, 225), 45))

pic = io.BytesIO()
im.resize((1024, 1024), Image.LANCZOS).save(pic, 'JPEG', quality=92)

subprocess.run([sys.executable, '-I', 'tools/build_ui.py', 'ep_src', out, 'TEMPLE_MENU', *sys.argv[2:]], check=True)
with zipfile.ZipFile(out, 'a', zipfile.ZIP_DEFLATED) as z:
    z.writestr('menu/backgrounds/temple.jpg', pic.getvalue())
print('wrote', out)
