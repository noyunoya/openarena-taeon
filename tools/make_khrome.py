"""Khrome, the first fight of Tier 0: OpenArena's Skelebot body in its own unused bare-silver textures (pm_skin1/2, GPL),
with a moving mirror reflection so it reads as liquid metal.   python -I tools/make_khrome.py [out.pk3]"""
import glob, io, math, os, re, struct, sys, wave, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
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


# his AI: a machine that walks at you and does not stop.  No jumping, no ducking, no running away; slow to notice and
# to turn, so the first fight stays a first fight.  (The game blends skill 1, 4 and 5 for the levels between.)
CHARACTER = {                                   # characteristic: (skill 1, skill 4, skill 5)
    'ATTACK_SKILL': (.2, .7, .9), 'AIM_SKILL': (.2, .6, .9), 'AIM_ACCURACY': (.2, .6, .9), 'VIEW_FACTOR': (.3, .6, .9),
    'VIEW_MAXCHANGE': (60, 150, 300), 'REACTIONTIME': (2.5, 1.2, .5), 'CROUCHER': (0, 0, 0), 'JUMPER': (0, 0, .1),
    'WALKER': (.7, .4, .2), 'WEAPONJUMPING': (0, 0, 0), 'GRAPPLE_USER': (0, 0, 0), 'AGGRESSION': (.9, 1, 1),
    'SELFPRESERVATION': (.05, .2, .3), 'VENGEFULNESS': (.5, .8, 1), 'CAMPER': (0, 0, 0), 'EASY_FRAGGER': (1, 1, 1),
    'ALERTNESS': (.4, .7, 1), 'FIRETHROTTLE': (.5, .7, .9),
}
from khrome_lines import CHAT, REPLIES


# what he walks out of his way for: armor above all, then the plasma gun and its cells.  (A "case N" holds below N,
# and the game blends between them.)  OpenArena's own armor weights grow as a bot gets more armor, so these replace them
WANTS = {
    'item_armor_body': ('INVENTORY_ARMOR', ((50, 420), (100, 320), (150, 200)), 60),
    'item_armor_combat': ('INVENTORY_ARMOR', ((50, 360), (100, 260), (150, 150)), 40),
    'item_armor_shard': ('INVENTORY_ARMOR', ((50, 180), (100, 130), (150, 80)), 20),
    'weapon_plasmagun': ('INVENTORY_PLASMAGUN', ((1, 400),), 1),
    'ammo_cells': ('INVENTORY_CELLS', ((20, 220), (60, 150), (120, 60)), 10),
}


def bot_file(name):
    """the newest copy of one of the game's own bot files"""
    for pack in sorted(glob.glob(DEMO + '*.pk3'), key=str.upper, reverse=True):
        if os.path.basename(pack).startswith('zz_khrome'):        # our own, being written
            continue
        z = zipfile.ZipFile(pack)
        for n in z.namelist():
            if n.lower() == 'botfiles/' + name:
                return z.read(n).decode('latin-1')
    raise KeyError(name)


def pickups():
    fuzzy = bot_file('fuzi.c')
    for item, (inventory, steps, rest) in WANTS.items():
        rows = ''.join('\t\tcase %d: return balance(%d, %d, %d);\n' % (n, w, w * 3 // 4, w * 5 // 4) for n, w in steps)
        block = 'weight "%s"\n{\n\tswitch(%s)\n\t{\n%s\t\tdefault: return %d;\n\t}\n}' % (item, inventory, rows, rest)
        fuzzy, n = re.subn(r'weight\s+"%s".*?\n\}' % item, lambda _: block, fuzzy, count=1, flags=re.S)
        assert n == 1, item
    items = bot_file('bots/grunt_i.c').replace('"fuzi.c"', '"khrome_fuzi.c"')
    weapons, n = re.subn(r'(#define PGW\s+)\d+', r'\g<1>420', bot_file('bots/grunt_w.c'))
    assert n == 1 and 'khrome_fuzi.c' in items
    return {'botfiles/khrome_fuzi.c': fuzzy, 'botfiles/bots/khrome_i.c': items, 'botfiles/bots/khrome_w.c': weapons}


def replies():
    """the game's own answers, with his in front.  Only a bot called Khrome can use them"""
    blocks = ''
    for words, lines in REPLIES:
        keys = ', '.join('"%s"' % w for w in words)
        blocks += '[&<"Khrome">, %s] = 9\n{\n%s}\n\n' % (keys, ''.join('\t"%s";\n' % x for x in lines))
    return {'botfiles/rchat.c': '// Khrome\n' + blocks + bot_file('rchat.c')}


def ai_files():
    from make_xan_chat import quoted
    blocks = ''
    for column, skill in enumerate((1, 4, 5)):
        rows = ['\tCHARACTERISTIC_NAME\t"Khrome"', '\tCHARACTERISTIC_GENDER\t"Male"',
                '\tCHARACTERISTIC_WEAPONWEIGHTS\t"bots/khrome_w.c"', '\tCHARACTERISTIC_ITEMWEIGHTS\t"bots/khrome_i.c"',
                '\tCHARACTERISTIC_CHAT_FILE\t"bots/khrome_t.c"', '\tCHARACTERISTIC_CHAT_NAME\t"khrome"',
                '\tCHARACTERISTIC_CHAT_CPM\t900']
        rows += ['\tCHARACTERISTIC_CHAT_%s\t%s' % (k, 1.0 if k == 'REPLY' else .6 if k in ('RANDOM', 'MISC') else .8) for k in
                 ('INSULT', 'MISC', 'STARTENDLEVEL', 'ENTEREXITGAME', 'KILL', 'DEATH', 'ENEMYSUICIDE', 'HITTALKING', 'HITNODEATH',
                  'HITNOKILL', 'RANDOM', 'REPLY')]
        for name, values in CHARACTER.items():
            v = values[column]
            rows.append('\tCHARACTERISTIC_%s\t%s' % (name, v if name == 'VIEW_MAXCHANGE' else '%.2f' % v))
        for gun in ('MACHINEGUN', 'SHOTGUN', 'ROCKETLAUNCHER', 'GRENADELAUNCHER', 'LIGHTNING', 'PLASMAGUN', 'RAILGUN', 'BFG10K'):
            rows.append('\tCHARACTERISTIC_AIM_ACCURACY_%s\t%.2f' % (gun, CHARACTER['AIM_ACCURACY'][column]))
        for gun in ('ROCKETLAUNCHER', 'GRENADELAUNCHER', 'PLASMAGUN', 'BFG10K'):
            rows.append('\tCHARACTERISTIC_AIM_SKILL_%s\t%.2f' % (gun, CHARACTER['AIM_SKILL'][column]))
        blocks += 'skill %d\n{\n%s\n}\n\n' % (skill, '\n'.join(rows))
    chat = 'chat "khrome"\n{\n\t#include "teamplay.h"\n' + ''.join(
        '\ttype "%s"\n\t{\n%s\t}\n' % (kind, ''.join('\t\t%s\n' % quoted(l) for l in lines)) for kind, lines in CHAT.items()) + '}\n'
    return {'botfiles/bots/khrome_c.c': '#include "chars.h"\n\n' + blocks, 'botfiles/bots/khrome_t.c': chat, **pickups(), **replies()}


MODEL = 'models/players/skelebot/'


def taunt():
    """a struck-metal chord that slides up and wobbles, for every Skelebot"""
    rate = 22050
    n = int(rate * 1.25)
    out, phase = bytearray(), [0.0] * 6
    for i in range(n):
        t = i / rate
        bend = 1 + .55 * min(1.0, t / .5) ** 2 + .035 * math.sin(2 * math.pi * 11 * t) * min(1.0, t / .3)
        v = 0.0
        for k, (ratio, level, decay) in enumerate(((1, 1.0, 2.2), (1.48, .7, 2.8), (2.09, .6, 3.0), (2.76, .45, 4.0), (4.07, .3, 5.5), (5.43, .2, 7.0))):
            phase[k] += 2 * math.pi * 172 * ratio * bend / rate
            v += level * math.exp(-decay * t) * math.sin(phase[k] + 1.8 * math.exp(-3 * t) * math.sin(phase[0] * 1.41))
        ring = v * (.72 + .28 * math.sin(2 * math.pi * 63 * t))
        v = ring * min(1.0, t / .006) * min(1.0, (1.25 - t) / .2)
        out += struct.pack('<h', int(max(-1, min(1, v * .42)) * 32000))
    data = io.BytesIO()
    with wave.open(data, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(bytes(out))
    return data.getvalue()


def theirs(folder):
    """{file name: data} of a folder of the game's, the newest copy of each"""
    found = {}
    for pack in sorted(glob.glob(DEMO + '*.pk3'), key=str.upper):
        if os.path.basename(pack).startswith('zz_khrome'):
            continue
        z = zipfile.ZipFile(pack)
        for n in z.namelist():
            if n.lower().startswith(folder) and not n.endswith('/'):
                found[n.lower()[len(folder):]] = z.read(n)
    return found


def build(out):
    body = theirs('models/players/skelebot/')
    shader = ''
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for i in (1, 2):
            skin = Image.open(io.BytesIO(body['pm_skin%d.tga' % i])).convert('RGB').resize((512, 512), Image.LANCZOS)
            skin = ImageEnhance.Contrast(skin).enhance(1.15).filter(ImageFilter.UnsharpMask(2, 80, 2))
            z.writestr(MODEL + 'khrome%d.tga' % i, targa(skin))
            # the reflection is the surface, the silver skin shades it (twice multiplied), and a last glint on top
            env = MODEL + 'khrome_env.tga'
            shader += ('%skhrome%d\n{\n\t{\n\t\tmap %s\n\t\ttcGen environment\n\t\ttcMod scroll 0.02 0.06\n\t\trgbGen identityLighting\n\t}\n'
                       '\t{\n\t\tmap %skhrome%d.tga\n\t\tblendfunc GL_DST_COLOR GL_SRC_COLOR\n\t\trgbGen lightingDiffuse\n\t}\n'
                       '\t{\n\t\tmap %s\n\t\tblendfunc add\n\t\ttcGen environment\n\t\trgbGen const ( 0.22 0.24 0.27 )\n\t}\n}\n\n' % (MODEL, i, env, MODEL, i, env))
        z.writestr(MODEL + 'khrome_env.tga', targa(reflection()))
        for part in ('head', 'upper', 'lower'):
            text = body['%s_metal.skin' % part].decode()
            text = text.replace('models/players/skelebot/skin1metal.tga', MODEL + 'khrome1')
            text = text.replace('models/players/skelebot/skin2metal.tga', MODEL + 'khrome2')
            z.writestr(MODEL + '%s_khrome.skin' % part, text)
        icon = Image.open(io.BytesIO(body['icon_metal.tga'])).convert('RGBA')
        silver = ImageEnhance.Contrast(icon.convert('L')).enhance(1.35).convert('RGBA')
        silver.putalpha(icon.getchannel('A'))
        z.writestr(MODEL + 'icon_khrome.tga', targa(silver))
        z.writestr('sound/player/skelebot/taunt.wav', taunt())      # the Skelebot had none and borrowed Sarge's
        z.writestr('scripts/zz_khrome.shader', '\n// Khrome\n\n' + shader)
        for name, text in ai_files().items():
            z.writestr(name, text)
    print('wrote', out)


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else DEMO + 'zz_khrome.pk3'
    build(out + '.part')                                        # a failed build must not leave a broken pack behind
    os.replace(out + '.part', out)
