"""The Expansion's main menu for EntityPlus: a painted backdrop from the Temple itself and a menu (vm/ui.qvm) built
with TEMPLE_MENU.   python -I tools/make_temple_menu.py <out.pk3> [DEMO_MENU]
The code is ep_src/code/q3_ui/ui_menu.c; the picture is tools/manual_maps/temple.jpg, taken in the game."""
import io, math, os, random, subprocess, sys, zipfile
from PIL import Image, ImageDraw, ImageFilter, ImageFont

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
pic = io.BytesIO()
im.resize((1024, 1024), Image.LANCZOS).save(pic, 'JPEG', quality=92)

subprocess.run([sys.executable, '-I', 'tools/build_ui.py', 'ep_src', out, 'TEMPLE_MENU', *sys.argv[2:]], check=True)
with zipfile.ZipFile(out, 'a', zipfile.ZIP_DEFLATED) as z:
    z.writestr('menu/backgrounds/temple.jpg', pic.getvalue())
print('wrote', out)
