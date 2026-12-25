"""Icon, header and logo for the ModDB page, from the menu's own green corroded art.
   python -I tools/make_moddb_art.py       writes work/moddb/  (run make_taeon_icon.py and make_taeon_menu.py first)"""
import os, shutil
from PIL import Image, ImageChops, ImageDraw, ImageFilter

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.makedirs('work/moddb', exist_ok=True)


def glowing(art, colour=(40, 150, 40), size=18):
    """a soft green light round a picture with transparency"""
    pad = Image.new('RGBA', (art.width + size * 4, art.height + size * 4))
    pad.alpha_composite(art, (size * 2, size * 2))
    soft = pad.getchannel('A').filter(ImageFilter.GaussianBlur(size))
    under = Image.new('RGBA', pad.size, colour + (0,))
    under.putalpha(soft.point(lambda v: min(255, v * 3 // 2)))
    under.alpha_composite(pad)
    return under


def fit(art, w, h):
    k = min(w / art.width, h / art.height)
    return art.resize((round(art.width * k), round(art.height * k)), Image.LANCZOS)


emblem = Image.open('tools/android/logo.png').convert('RGBA')
emblem = emblem.crop(emblem.getchannel('A').point(lambda v: 255 if v > 30 else 0).getbbox())
title = Image.open('work/taeon_menu/menu/taeon/title.tga').convert('RGBA')
name = title.crop((0, 160, 1024, 256))                                     # just the lettering
name = name.crop(name.getchannel('A').point(lambda v: 255 if v > 30 else 0).getbbox())
back = Image.open('work/taeon_menu/menu/taeon/back.tga').convert('RGB')

Image.open('tools/android/icon.png').save('work/moddb/icon.png')

# the logo, see-through: emblem above the name
logo = Image.new('RGBA', (1024, 640))
mark, word = fit(emblem, 760, 420), fit(name, 960, 120)
logo.alpha_composite(mark, (512 - mark.width // 2, 40))
logo.alpha_composite(word, (512 - word.width // 2, 490))
glowing(logo).crop((36, 36, 36 + 1024, 36 + 640)).save('work/moddb/logo.png')

# the header.  ModDB does not scale it: it shows the top left 950x175 as they are, and its title bar and tabs lie over
# everything below about y=75, so the emblem and name sit in the strip above that
W, H = 950, 175
head = back.resize((W, W), Image.LANCZOS).crop((0, 560, W, 560 + H)).convert('RGBA')
mark, word = glowing(fit(emblem, 130, 62), size=5), glowing(fit(name, 560, 50), size=5)
left = (W - mark.width - word.width - 8) // 2
head.alpha_composite(mark, (left, 38 - mark.height // 2))
head.alpha_composite(word, (left + mark.width + 8, 38 - word.height // 2))
head.convert('RGB').save('work/moddb/header.png')

# one sheet to look at them together
sheet = Image.new('RGB', (1920, 480 + 660), (90, 90, 90))
sheet.paste(head.convert('RGB'), (0, 0))
sheet.paste(Image.open('work/moddb/icon.png').convert('RGB'), (80, 550))
sheet.paste(logo, (760, 490), logo)
sheet.resize((960, 570), Image.LANCZOS).save('work/moddb/preview.png')
