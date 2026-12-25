"""Khrome, the first fight of Tier 0: OpenArena's Skelebot in its own unused bare-silver textures (pm_skin1/2, GPL),
with a moving mirror reflection so it reads as liquid metal.   python -I tools/make_khrome.py [out.pk3]"""
import io, math, os, sys, zipfile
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
CHAT = {                                        # chat type -> lines; {0} is the other fighter's name
    'game_enter': ['KHROME: online.', 'Reforming complete.'], 'game_exit': ['Returning to liquid.'],
    'level_start': ['Target acquired.'], 'level_end': ['Cycle ended.'], 'level_end_victory': ['Termination confirmed.'],
    'level_end_lose': ['Shape lost. Not for long.'], 'hit_talking': ['Interruption noted.'],
    'hit_nodeath': ['That closes.', 'No damage that stays.'], 'hit_nokill': ['Do not run.'], 'enemy_suicide': ['Efficient, {0}.'],
    'death_telefrag': ['Merging.'], 'death_cratered': ['Splash. Reassembling.'], 'death_lava': ['Too hot. Too hot.'],
    'death_slime': ['Contaminated.'], 'death_drown': ['I sink.'], 'death_suicide': ['Fault.'], 'death_gauntlet': ['Cut. It heals.'],
    'death_rail': ['A hole. Temporary.'], 'death_bfg': ['Dispersed.'], 'death_insult': ['I will reform, {0}.'],
    'death_praise': ['Adequate, {0}.'], 'kill_rail': ['One shot.'], 'kill_gauntlet': ['By hand.'], 'kill_telefrag': ['I was already there.'],
    'kill_insult': ['{0}: terminated.'], 'kill_praise': ['You lasted.'], 'random_insult': ['{0}. I can hear you breathing.'],
    'random_misc': ['Searching.'],
}


def ai_files():
    from make_xan_chat import quoted
    blocks = ''
    for column, skill in enumerate((1, 4, 5)):
        rows = ['\tCHARACTERISTIC_NAME\t"Khrome"', '\tCHARACTERISTIC_GENDER\t"Male"',
                '\tCHARACTERISTIC_WEAPONWEIGHTS\t"bots/grunt_w.c"', '\tCHARACTERISTIC_ITEMWEIGHTS\t"bots/grunt_i.c"',
                '\tCHARACTERISTIC_CHAT_FILE\t"bots/khrome_t.c"', '\tCHARACTERISTIC_CHAT_NAME\t"khrome"',
                '\tCHARACTERISTIC_CHAT_CPM\t900']
        rows += ['\tCHARACTERISTIC_CHAT_%s\t%s' % (k, .25 if k in ('RANDOM', 'MISC') else .6) for k in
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
    return {'botfiles/bots/khrome_c.c': '#include "chars.h"\n\n' + blocks, 'botfiles/bots/khrome_t.c': chat}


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
        for name, text in ai_files().items():
            z.writestr(name, text)
    print('wrote', out)


if __name__ == '__main__':
    build(sys.argv[1] if len(sys.argv) > 1 else DEMO + 'zz_khrome.pk3')
