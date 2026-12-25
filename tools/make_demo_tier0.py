"""The Tier 0 screen (the Assassin's door, voiced) as a game video.
   python -I tools/make_demo_tier0.py      writes ep_dist/demo/tier0.roq, which make_demo.py picks up
The source is work/cinematic/Tier0_fog_voiced.mp4 (work/tier0_assemble.py, then work/mist_mix.py)."""
import array, glob, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_demo_intro as intro

SOURCE = 'work/cinematic/Tier0_q3.mp4'                # work/intro_polish.py
OUT = 'ep_dist/demo/tier0.roq'

if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        silent, sound = os.path.join(tmp, 'pictures.roq'), os.path.join(tmp, 'sound.raw')
        subprocess.run([intro.FFMPEG, '-v', 'error', '-y', '-i', SOURCE, '-an', '-vf', 'fps=30,scale=512:256:flags=lanczos',
                        '-c:v', 'roqvideo', '-f', 'roq', silent], check=True)
        subprocess.run([intro.FFMPEG, '-v', 'error', '-y', '-i', SOURCE, '-vn', '-ar', '22050', '-ac', '2', '-f', 's16le', sound], check=True)
        intro.pack(silent, array.array('h', open(sound, 'rb').read()), OUT)
    print('wrote', OUT, os.path.getsize(OUT))
