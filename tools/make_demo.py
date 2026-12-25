"""A downsized demo copy of your OpenArena: the lost levels, the demo cast and the new models.
The ladder is tiers 0 to 2, with a main menu like the Quake III demo's; its Mission Pack button leads to
EntityPlus.  The original OpenArena folder is only read.
   python -I tools/make_demo.py      (re)builds Desktop/openarena-demo"""
import glob, os, re, shutil, subprocess, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_demo_tutorial, make_demo_deck, make_announcer, build_ui_oa

DESK = 'C:/Games/'
SRC, OUT = DESK + 'openarena-0.8.8/', DESK + 'openarena-demo/'
Q3 = 'C:/Program Files (x86)/Steam/steamapps/common/Quake 3 Arena/'
# sarge is the game's fall-back; beret (with its Headcrash skin) is along for variety; the rest are in the ladder
KEEP_PLAYERS = {'sarge', 'beret', 'assassin', 'major', 'sergei', 'skelebot', 'smarine', 'gargoyle'}
ALL_PLAYERS = KEEP_PLAYERS | {'angelyss', 'arachna', 'ayumi', 'dmo', 'gargoyle', 'grism', 'sorceress', 'hnt', 'kyonshi', 'liz', 'merman',
                              'neko', 'penguin', 'slshish', 'tony'}
NEW = ['baseq3/aa_ironranger_model', 'baseq3/aa_krusade_model', 'baseq3/aa_xray_model', 'baseq3/aa_flisk_model',
       'baseq3/aa_ironsnout_model',
       'baseq3/aa_ironsnout_visor_model', 'EntityPlus/zz_xan', 'EntityPlus/zz_zombie',
       'EntityPlus/zz_cyberliz']
# the lost levels are the demo's maps; make_demo_tutorial.py makes the first fight's map
MAP_PACKS = ['z_lostlevelspack.pk3']
# .RoQ files for Cinematics > Intro and End (End also plays on winning the last tier); greyed while None
INTRO = 'ep_dist/demo/intro.roq' if os.path.exists('ep_dist/demo/intro.roq') else None     # make_demo_intro.py
ENDING = 'ep_dist/demo/end.roq' if os.path.exists('ep_dist/demo/end.roq') else None           # make_demo_tiers.py
TIERS = [('ep_dist/demo/%s.roq' % n, n) for n in ('tier1', 'tier2', 'tier3') if os.path.exists('ep_dist/demo/%s.roq' % n)]
TIER0 = 'ep_dist/demo/tier0.roq' if os.path.exists('ep_dist/demo/tier0.roq') else None          # make_demo_tier0.py
SKIP_PACKS = ['z_oat_tutorial1-a5v3.pk3', 'z_oa-tutorial-a2.pk3']
ROOT_FILES = ['ioquake3.x86_64.exe', 'openarena.exe', 'SDL.dll', 'SDL264.dll', 'libogg-0.dll', 'libvorbis-0.dll',
              'libvorbisfile-3.dll', 'renderer_opengl1_x86_64.dll', 'renderer_opengl2_x86_64.dll', 'COPYING', 'CREDITS', 'README']


# Tier 1: map, its name, the opponents, frags to win; the last is the boss, on our Deck (make_demo_deck.py)
TIER1 = [('dm3ish', 'Abandoned Station', 'skelebot smarine', 10),
         ('void2', 'The Place With No Name', 'slammer', 10),
         ('dm4ish', 'A Very Bad Place', 'major', 10),
         ('demo_deck', 'The Deck', 'xan', 15)]
# names the game's own bot list lacks
BOTS = "".join('{\nname %s\nmodel %s\naifile bots/%s_c.c\n}\n' % bot for bot in
               (('Khrome', 'skelebot/khrome', 'khrome'), ('SMarine', 'smarine', 'grunt'), ('Slammer', 'sergei', 'sergei'), ('Xan', 'xan', 'sergei')))

# the single player ladder; "training" makes the entry Quake III's tier 0
LADDER = """{
map "demo_assassin"
longname "The Assassin"
bots "assassin"
fraglimit 7
type "single ffa tourney"
special "training"
}
{
map "demo_khrome"
longname "Proving Ground"
bots "Khrome"
fraglimit 5
type "single ffa tourney"
special "warmup"
}
""" + ''.join("""{
map "%s"
longname "%s"
bots "%s"
fraglimit %d
type "single ffa tourney"
}
""" % fight for fight in TIER1)


def write_credits():
    """the CREDITS the main menu points at: everything borrowed, then OpenArena's own list"""
    ours = open('CREDITS.md', encoding='utf-8').read()
    theirs = open(SRC + 'CREDITS', encoding='utf-8', errors='replace').read()
    open(OUT + 'CREDITS', 'w', encoding='utf-8').write(ours + '\n\n---- OpenArena ----\n\n' + theirs)


def borrowed(packs):
    """Textures the kept fighters' skins take from another fighter's folder (Sarge wears one of Grism's)."""
    found = set()
    for pack in packs:
        z = zipfile.ZipFile(pack)
        for n in z.namelist():
            m = re.match(r'(?i)models/players/([^/]+)/[^/]+\.skin$', n)
            if m and m.group(1).lower() in KEEP_PLAYERS:
                for line in z.read(n).decode('latin1').lower().split():
                    texture = line.partition(',')[2]
                    if texture: found.add(os.path.splitext(texture)[0])
    return found


def wanted(name, maps, spare=()):
    n = name.lower()
    if os.path.splitext(n)[0] in spare: return True
    m = re.match(r'(?:models|sound)/players?/([^/]+)/', n)
    if m and m.group(1) in ALL_PLAYERS - KEEP_PLAYERS: return False
    m = re.match(r'(?:maps|levelshots)/([^/.]+)', n)
    if m and m.group(1) not in maps: return False
    if n.startswith('demos/'): return False
    if n.startswith('scripts/') and (n.endswith('.arena') or n.endswith('arenas.txt')):
        return n == 'scripts/lostlevels.arena'
    return True


def size(folder):
    return sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(folder) for f in fs) / 1e6


if __name__ == '__main__':
    if os.path.exists(OUT):
        assert os.path.exists(OUT + 'made_by_make_demo.txt'), OUT + ' was not made by this tool; not touching it'
        shutil.rmtree(OUT)
    os.makedirs(OUT + 'baseoa')
    open(OUT + 'made_by_make_demo.txt', 'w').write('Rebuilt by tools/make_demo.py; anything added here by hand is lost.\n')
    for f in ROOT_FILES:
        if os.path.exists(SRC + f): shutil.copy(SRC + f, OUT + f)
    write_credits()
    maps = {n[5:-4].lower() for p in MAP_PACKS for n in zipfile.ZipFile(SRC + 'baseoa/' + p).namelist() if n.lower().endswith('.bsp')}
    spare = borrowed(glob.glob(SRC + 'baseoa/*.pk3'))
    for pack in sorted(glob.glob(SRC + 'baseoa/*.pk3')):
        base = os.path.basename(pack)
        if base in SKIP_PACKS: continue
        src = zipfile.ZipFile(pack)
        keep = [i for i in src.infolist() if not i.is_dir() and wanted(i.filename, maps, spare)]
        if not keep: continue
        with zipfile.ZipFile(OUT + 'baseoa/' + base, 'w', zipfile.ZIP_DEFLATED) as out:
            for i in keep: out.writestr(i.filename, src.read(i))
    for p in NEW:
        shutil.copy(Q3 + p + '.pk3', OUT + 'baseoa/')
    # the model menu finds fighters by listing folders, so the packs must name each folder and not just its files
    players = {n.split('/')[2] for f in glob.glob(OUT + 'baseoa/*.pk3') for n in zipfile.ZipFile(f).namelist()
               if re.match(r'(?i)models/players/[^/]+/icon_', n)}
    with zipfile.ZipFile(OUT + 'baseoa/zz_demo.pk3', 'w') as out:
        out.writestr('scripts/arenas.txt', LADDER)                      # the old ladder's list named maps that are gone
        out.writestr('scripts/demo.bot', BOTS)
        for name, data in make_announcer.lines().items():                 # the announcer calls them in (id's: private)
            out.writestr('sound/player/announce/%s.wav' % name, data)
        for name in sorted(players):
            out.writestr('models/players/%s/' % name, '')
    make_demo_tutorial.make(OUT + 'baseoa/zz_demo_tutorial.pk3')
    make_demo_deck.build(OUT + 'baseoa/zz_demo_deck.pk3', glob.glob(OUT + 'baseoa/*.pk3'),
                         'tools/demo_deck_shot.jpg' if os.path.exists('tools/demo_deck_shot.jpg') else None)
    build_ui_oa.build(OUT + 'baseoa/zz_demo_ui.pk3')                  # the demo's main menu and Cinematics
    subprocess.run([sys.executable, '-I', 'tools/make_voice_pack.py', OUT + 'baseoa/zz_voice.pk3'], check=True)   # their announcer
    subprocess.run([sys.executable, '-I', 'tools/make_leth.py'], check=True)                          # Leth, Major's black skin
    subprocess.run([sys.executable, '-I', 'tools/make_xan_chat.py'], check=True)                      # Xan talks like Xan
    subprocess.run([sys.executable, '-I', 'tools/make_mhguns.py', OUT + 'baseoa/zz_mhguns.pk3'], check=True)
    subprocess.run([sys.executable, '-I', 'tools/make_fdg.py'], check=True)                           # Noyun's Freedoomguy and Rangers
    for f in ('zz_freedoomguy.pk3', 'zz_libreranger.pk3'):
        shutil.copy('work/fdg/' + f, OUT + 'baseoa/')
    subprocess.run([sys.executable, '-I', 'tools/make_khrome.py', OUT + 'baseoa/zz_khrome.pk3'], check=True)     # liquid metal
    subprocess.run([sys.executable, '-I', 'tools/make_assassin_sounds.py', OUT + 'baseoa/zz_assassin.pk3'], check=True)
    subprocess.run([sys.executable, '-I', 'tools/make_khrome_map.py', OUT + 'baseoa/zz_demo_khrome.pk3'], check=True)  # Aggressor
    subprocess.run([sys.executable, '-I', 'tools/make_dualpose.py', OUT + 'baseoa/zz_dualpose.pk3'], check=True)   # after every fighter is in
    subprocess.run([sys.executable, '-I', 'tools/make_hudheads.py', OUT + 'baseoa/zz_hudheads.pk3'], check=True)   # no neck in the portrait
    if INTRO or ENDING or TIER0:
        with zipfile.ZipFile(OUT + 'baseoa/zz_demo_video.pk3', 'w', zipfile.ZIP_STORED) as out:
            for video, name in ((INTRO, 'intro'), (ENDING, 'end'), (TIER0, 'tier0'), *TIERS):
                if video: out.write(video, 'video/%s.RoQ' % name)
    # Mission Pack: the EntityPlus build already in your OpenArena, with a way back to the demo on its menu
    os.makedirs(OUT + 'EntityPlus')
    for f in glob.glob(SRC + 'EntityPlus/*.pk3'):
        shutil.copy(f, OUT + 'EntityPlus/')
    # the OpenArena fix for EntityPlus's example map (Temple Escape)
    shutil.copy('extras/pak1_openarena.pk3', OUT + 'EntityPlus/')
    subprocess.run([sys.executable, '-I', 'tools/build_ui.py', 'ep_src', OUT + 'EntityPlus/zz_zdemo_menu.pk3', 'DEMO_MENU'], check=True, capture_output=True)
    open(OUT + 'Play Demo.bat', 'w', newline='\r\n').write(
        '@echo off\ncd /d "%~dp0"\nstart "" ioquake3.x86_64.exe +set com_basegame baseoa +set com_homepath OpenArenaDemo +set com_hunkMegs 512 %*\n')
    print('maps', len(maps), ' demo %.0f MB (baseoa %.0f), original %.0f MB' % (size(OUT), size(OUT + 'baseoa'), size(SRC)))
