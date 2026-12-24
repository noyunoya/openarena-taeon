"""Noyun's announcer as its own pk3 for the demo.  python -I tools/make_voice_pack.py [out.pk3]
The lines come from work/voice/announcer (work/voice_apply.py).  Delete the pk3 to get the old voices back."""
import glob, os, subprocess, sys, tempfile, zipfile
SRC = 'work/voice/announcer/'
MUSIC = 'C:/Games/openarena-demo/baseoa/pak6-patch088.pk3'
OUT = sys.argv[1] if len(sys.argv) > 1 else 'C:/Games/openarena-demo/baseoa/zz_voice.pk3'
CALLS = {}
for stock, mine in (('1_frag', '1frag'), ('2_frags', '2frags'), ('3_frags', '3frags'), ('1_minute', '1minute'), ('5_minute', '5minute'),
                    ('accuracy', 'accuracy'), ('assist', 'assist'), ('defense', 'defense'), ('denied', 'denied'), ('excellent', 'excellent'),
                    ('excellent_a', 'excellent'), ('fight', 'fight'), ('frags', 'frags'), ('gauntlet', 'gauntlet'), ('humiliation', 'humiliation'),
                    ('impressive', 'impressive'), ('impressive_a', 'impressive'), ('lostlead', 'leadlost'), ('takenlead', 'leadtaken'),
                    ('one', 'one'), ('two', 'two'), ('three', 'three'), ('perfect', 'perfect'), ('prepare', 'prepare'),
                    ('sudden_death', 'suddendeath'), ('teamstied', 'teamstied'), ('tiedlead', 'tiedlead'), ('voc_holyshit', 'holyshit'),
                    ('youwin', 'youwin'), ('voc_youwin', 'youwin'), ('youlose', 'youlose'), ('voc_youlose', 'youlose')):
    CALLS['sound/feedback/%s.wav' % stock] = mine
CALLS['sound/teamplay/voc_red_scores.wav'] = 'redscores'
CALLS['sound/teamplay/voc_blue_scores.wav'] = 'bluescores'
# the names called as fighters join ("slammer" is the sergei model)
FIGHTERS = 'assassin skelebot smarine major xan flisk sarge xray headcrash krusade kregore gak ranger ignis beret'.split()
for who in FIGHTERS:
    CALLS['sound/player/announce/%s.wav' % who] = who
CALLS['sound/player/announce/sergei.wav'] = 'slammer'
# the two tutorial lines that say the same thing as theirs
CALLS['sound/demo/welcome0.wav'] = 'welcometoOA'
CALLS['sound/demo/goal0.wav'] = 'huntdownassassin'
CALLS['sound/player/announce/youwin.wav'] = 'youwin'                   # the menu calls this when you take the match
CALLS['sound/items/quaddamage.wav'] = 'quaddamage'                      # shouted when Quad Damage is picked up
for item, take in (('haste', 'haste'), ('regeneration', 'regen'), ('invisibility', 'invisibility'), ('flight', 'flight'),
                   ('protect', 'bsuit'), ('scout', 'scout'), ('guard', 'guard'), ('doubler', 'doubler'), ('ammoregen', 'ammoregen')):
    CALLS['sound/items/%s.wav' % item] = take                          # the other powerups, on pickup
missing = sorted({v for v in CALLS.values() if not os.path.exists(SRC + v + '.wav')} | ({'win'} if not os.path.exists(SRC + 'win.wav') else set()))
assert not missing, 'not recorded: %s' % missing

FFMPEG = glob.glob('dl_ffmpeg/**/ffmpeg.exe', recursive=True)[0]
LOUDER = 'volume=4.5dB,alimiter=limit=0.97:level=disabled'              # a bit more presence, peaks held


def ffmpeg(args, data=None):
    # to a real file: through a pipe the wav header has no lengths and the game can't read it
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, 'o.wav')
        subprocess.run([FFMPEG, '-loglevel', 'error'] + args + ['-map_metadata', '-1', '-fflags', '+bitexact',
                       '-acodec', 'pcm_s16le', out], input=data, check=True)
        with open(out, 'rb') as f:
            return f.read()


def louder(path):
    return ffmpeg(['-i', path, '-af', LOUDER])


with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED) as z:
    for path, name in CALLS.items():
        # the whisper is left out of the boost, or it stops being one
        z.writestr(path, ffmpeg(['-i', SRC + name + '.wav']) if name == 'invisibility' else louder(SRC + name + '.wav'))
    # "<name> wins", called over the podium: the name, then "wins"
    names = [(w, w) for w in FIGHTERS] + [('sergei', 'slammer')]
    for file, take in names:
        both = ffmpeg(['-i', SRC + take + '.wav', '-i', SRC + 'win.wav', '-filter_complex',
                       '[0]silenceremove=stop_periods=1:stop_duration=0.15:stop_threshold=-40dB[a];[a][1]concat=n=2:v=0:a=1,' + LOUDER])
        z.writestr('sound/player/announce/%s_wins.wav' % file, both)
    # the podium's two stings, cut from OpenArena's own music
    for sting, track in (('win', 'oa02'), ('loss', 'oa07')):
        with zipfile.ZipFile(MUSIC) as m:
            song = m.read(next(n for n in m.namelist() if n.lower() == 'music/%s.ogg' % track))     # (its case varies)
        z.writestr('music/%s.wav' % sting, ffmpeg(['-i', 'pipe:0', '-t', '8', '-af', 'afade=t=in:d=0.1,afade=t=out:st=5:d=3',
                                                   '-ar', '22050'], song))
    count = len(z.namelist())
print('wrote', OUT, count, 'sounds')
