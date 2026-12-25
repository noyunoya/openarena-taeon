"""The Tier 1, 2, Zeta and ending screens as game videos, cut from the voiced reel (work/mist_mix.py).
   python -I tools/make_demo_tiers.py      writes ep_dist/demo/{tier1,tier2,tier3,end}.roq, which make_demo.py picks up"""
import array, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_demo_intro as intro

SOURCE = 'work/cinematic/OpenArena_Mist_q3.mp4'        # work/intro_polish.py
# (name, frames) in the order they sit in the reel, at 30 fps; the first is Tier 0, made by make_demo_tier0.py
REEL = (('tier0', 366), ('tier1', 366), ('tier2', 326), ('tier3', 396), ('end', 1995))

if __name__ == '__main__':
    at = 0
    for name, frames in REEL:
        start, length, at = at / 30, frames / 30, at + frames
        if name == 'tier0':
            continue
        with tempfile.TemporaryDirectory() as tmp:
            silent, sound, out = os.path.join(tmp, 'pictures.roq'), os.path.join(tmp, 'sound.raw'), 'ep_dist/demo/%s.roq' % name
            cut = [intro.FFMPEG, '-v', 'error', '-y', '-ss', '%.6f' % start, '-t', '%.6f' % length, '-i', SOURCE]
            subprocess.run(cut + ['-an', '-vf', 'fps=30,scale=512:256:flags=lanczos', '-c:v', 'roqvideo', '-f', 'roq', silent], check=True)
            subprocess.run(cut + ['-vn', '-ar', '22050', '-ac', '2', '-f', 's16le', sound], check=True)
            intro.pack(silent, array.array('h', open(sound, 'rb').read()), out)
        print('wrote', out, os.path.getsize(out))
