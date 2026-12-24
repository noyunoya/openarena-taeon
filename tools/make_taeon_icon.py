"""The OpenArena:Taeon app icon: the logo still from the demo intro, green and corroded.
   python -I tools/make_taeon_icon.py      writes tools/android/icon.png and banner.png"""
import glob, os, random, subprocess, tempfile
from PIL import Image, ImageChops, ImageDraw, ImageFilter

ffmpeg = glob.glob('dl_ffmpeg/**/ffmpeg.exe', recursive=True)[0]
with tempfile.TemporaryDirectory() as tmp:
    still = os.path.join(tmp, 'still.png')
    subprocess.run([ffmpeg, '-v', 'error', '-i', 'ep_dist/demo/intro.roq', '-vf', r'select=eq(n\,290)',
                    '-frames:v', '1', '-update', '1', still], check=True)
    light = Image.open(still).convert('RGB').split()[1]          # the logo is cyan on black
light = light.crop(light.point(lambda v: 255 if v > 35 else 0).getbbox())
S = 1024
w = int(S * 0.82)
h = round(light.height * w / light.width)
mask = light.resize((w, h), Image.BICUBIC).filter(ImageFilter.GaussianBlur(5)).point(lambda v: max(0, min(255, (v - 46) * 12)))
shape = Image.new('L', (S, S))
shape.paste(mask, ((S - w) // 2, (S - h) // 2))


def noise(rng, cells):
    n = Image.frombytes('L', (cells, cells), bytes(rng.randrange(256) for _ in range(cells * cells)))
    return n.resize((S, S), Image.BICUBIC)


rng = random.Random(4)
# pits: ragged holes clean through, and bites out of the edges
holes = Image.new('L', (S, S))
draw = ImageDraw.Draw(holes)
solid = [(x, y) for x in range(0, S, 6) for y in range(0, S, 6) if shape.getpixel((x, y)) > 128]
for x, y in rng.sample(solid, 30):
    r = rng.choice((6, 8, 10, 12, 15, 20))
    draw.ellipse((x - r, y - r, x + r, y + r), fill=255)
holes = ImageChops.add(holes.filter(ImageFilter.GaussianBlur(5)), noise(rng, 90), 1.0, -128)
holes = holes.point(lambda v: 255 if v > 120 else 0).filter(ImageFilter.GaussianBlur(1.2))
eaten = ImageChops.multiply(shape, ImageChops.invert(holes))

# mottled green, darker and browner round the holes
green = Image.composite(Image.new('RGB', (S, S), (120, 214, 70)), Image.new('RGB', (S, S), (38, 112, 40)),
                        noise(rng, 14).point(lambda v: max(0, min(255, (v - 80) * 2))))
green = Image.composite(Image.new('RGB', (S, S), (168, 190, 58)), green, noise(rng, 40).point(lambda v: max(0, (v - 165) * 4)))
grain = noise(rng, 300)
green = ImageChops.multiply(green, Image.merge('RGB', [grain.point(lambda v: 190 + v // 4)] * 3))
rim = holes.filter(ImageFilter.GaussianBlur(9)).point(lambda v: min(255, v * 4))
green = Image.composite(Image.new('RGB', (S, S), (52, 44, 12)), green, rim)

glow = eaten.filter(ImageFilter.GaussianBlur(26))
back = Image.composite(Image.new('RGB', (S, S), (24, 74, 26)), Image.new('RGB', (S, S), (3, 8, 4)), glow)
icon = Image.composite(green, back, eaten)

os.makedirs('tools/android', exist_ok=True)
Image.merge('RGBA', (*green.split(), eaten)).save('tools/android/logo.png')      # alone, for the menu and loading screen
icon.resize((512, 512), Image.LANCZOS).save('tools/android/icon.png')
banner = Image.new('RGBA', (320, 180), (3, 8, 4, 255))
banner.paste(icon.resize((180, 180), Image.LANCZOS), (70, 0))
banner.save('tools/android/banner.png')
