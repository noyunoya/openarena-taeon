"""The Assassin's grunts with the hiss taken out (OpenArena's own, GPL): jump1 had a faint fwoosh behind the voice.
   python -I tools/make_assassin_sounds.py [out.pk3]      (default: the demo's baseoa/zz_assassin.pk3)"""
import glob, os, subprocess, sys, tempfile, zipfile

DEMO = 'C:/Games/openarena-demo/baseoa/'
FFMPEG = glob.glob('dl_ffmpeg/**/ffmpeg.exe', recursive=True)[0]
# hard on the jump, which you hear all match; a light touch on the rest.  highpass takes the rumble under the voice
HARD = 'highpass=f=90,afftdn=nr=30:nf=-28:tn=1,agate=threshold=0.03:ratio=3:attack=2:release=60,afade=t=in:d=0.012'
LIGHT = 'highpass=f=60,afftdn=nr=12:nf=-35'


def build(out):
    src = zipfile.ZipFile(DEMO + 'pak2-players.pk3')
    names = [n for n in src.namelist() if n.lower().startswith('sound/player/assassin/') and n.lower().endswith('.wav')]
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for n in names:
            a, b = os.path.join(tmp, 'a.wav'), os.path.join(tmp, 'b.wav')
            open(a, 'wb').write(src.read(n))
            subprocess.run([FFMPEG, '-v', 'error', '-y', '-i', a, '-af', HARD if 'jump' in n.lower() else LIGHT,
                            '-acodec', 'pcm_s16le', '-ar', '22050', '-ac', '1', b], check=True)
            z.write(b, n)
    print('wrote', out, len(names), 'sounds')


if __name__ == '__main__':
    build(sys.argv[1] if len(sys.argv) > 1 else DEMO + 'zz_assassin.pk3')
