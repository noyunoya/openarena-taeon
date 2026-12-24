"""Give a recorded line an arena-announcer sound, in five layers so each can be judged by ear.
   python -I tools/announcer.py OUTDIR REFDIR line.mp3 ...
OUTDIR gets <line>_1.wav .. <line>_5.wav (each adds one effect to the one before) and
compare_<line>.wav: REFDIR/<line>.wav, then 1 to 5, with a pause between.

   --final OUTDIR files...   the approved robot-tinged recipe
   --stock OUTDIR files...   the recipe measured from OpenArena's own announcer
   --picked OUTDIR files...  the one to use: chosen by ear over the other two"""
import sys, os, glob, subprocess, array, math, wave

ff = os.path.abspath(glob.glob('dl_ffmpeg/**/ffmpeg.exe', recursive=True)[0])
SR = 44100
TRIM = 'silenceremove=start_periods=1:start_threshold=-42dB,areverse,silenceremove=start_periods=1:start_threshold=-42dB,areverse'
BASE = (TRIM + ',highpass=f=60,rubberband=pitch=0.82:pitchq=quality,bass=g=7:f=220,treble=g=-4:f=4500,lowpass=f=9000,'
        'acompressor=threshold=-22dB:ratio=5:attack=3:release=90:makeup=4')
DOUBLE = ',asplit[a][b];[b]rubberband=pitch=0.76,adelay=14,volume=0.6[c];[a][c]amix=inputs=2:normalize=0'
GRIT = ',volume=2.2,asoftclip=type=tanh'
METAL = ',chorus=0.8:0.9:18|27:0.35|0.3:0.25|0.4:1.6|2.1'
ROOM = ',apad=pad_dur=0.45,aecho=0.85:0.8:23|41|67|103:0.33|0.26|0.18|0.11'
LAYERS = [BASE, BASE + DOUBLE, BASE + DOUBLE + GRIT, BASE + DOUBLE + GRIT + METAL, BASE + DOUBLE + GRIT + METAL + ROOM]
# the tuning asked for after layer 5: higher, a metallic ring, a little echo, less room
HIGHER = BASE.replace('pitch=0.82', 'pitch=0.9')
RING = ',aecho=0.9:0.9:5|11:0.11|0.06'                     # very short repeats read as a robot
ECHO = ',apad=pad_dur=0.5,aecho=0.9:0.85:140:0.24'
SLIGHT = ',aecho=0.9:0.85:29|47|71:0.2|0.14|0.09'
FINAL = HIGHER + DOUBLE + GRIT + METAL.replace('0.35|0.3', '0.22|0.18') + RING + ECHO + SLIGHT
ROBOT = HIGHER + DOUBLE + GRIT + METAL + RING + ',aecho=0.8:0.85:7|14:0.5|0.35' + ECHO + SLIGHT

# STOCK: measured from OpenArena's own "accuracy", "excellent" and "perfect" (saved with Sound Forge 6.0; the tags
# name no effects).  They have no 140 ms echo: short reflections, a longer soft tail and far less middle.
REFLECT = ',apad=pad_dur=0.8,aecho=0.9:0.85:11|37|49|73|87:0.22|0.24|0.2|0.13|0.11'
TAIL = ',aecho=0.9:0.9:127|181|257|349:0.13|0.1|0.075|0.055'
EQ = ",firequalizer=gain_entry='entry(100,-10.6);entry(220,3.0);entry(420,2.7);entry(850,-3.1);entry(1700,-4.9);entry(3400,-3.4);entry(6800,1.6);entry(12000,1.9)'"   # fitted to the stock clips by work/voice_eq.py
STOCK = HIGHER + DOUBLE + GRIT + METAL.replace('0.35|0.3', '0.18|0.14') + REFLECT + TAIL + EQ

# the take they picked by ear (2026-12-24): no grit or chorus, a deeper voice lightly doubled, then the stock echo and tone
PICKED = (TRIM + ',highpass=f=60,rubberband=pitch=0.88:pitchq=quality,acompressor=threshold=-20dB:ratio=3:attack=4:release=90:makeup=2'
          ',asplit[a][b];[b]adelay=22,volume=0.45[c];[a][c]amix=inputs=2:normalize=0' + REFLECT + TAIL + EQ)

# closest so far: searched over eight words they and the announcer both say (work/voice_search.py)
MATCH = "silenceremove=start_periods=1:start_threshold=-42dB,areverse,silenceremove=start_periods=1:start_threshold=-42dB,areverse,highpass=f=60,asetrate=47187,aresample=44100,atempo=0.9346,rubberband=pitch=0.8785:formant=preserved:pitchq=quality,acompressor=threshold=-20dB:ratio=3:attack=4:release=90:makeup=2,volume=2.5,asoftclip=type=tanh,apad=pad_dur=0.8,aecho=0.9:0.85:11|37|49|73|87:0.22|0.24|0.2|0.13|0.11,aecho=0.9:0.9:127|181|257|349:0.13|0.1|0.075|0.055,aecho=0.9:0.9:19|29|41|61:0.3|0.25|0.2|0.15,firequalizer=gain_entry='entry(156,11.0);entry(240,9.3);entry(332,5.7);entry(433,1.9);entry(543,-0.0);entry(665,-1.1);entry(799,-3.7);entry(946,-5.6);entry(1107,-4.8);entry(1283,-2.8);entry(1478,-0.7);entry(1691,-0.5);entry(1925,-2.6);entry(2182,-3.5);entry(2464,-2.5);entry(2773,-0.7);entry(3113,1.3);entry(3486,2.6);entry(3896,3.0);entry(4346,2.9);entry(4840,2.5);entry(5382,1.7);entry(5977,-1.1);entry(6630,-5.0);entry(7347,-5.1);entry(8135,-2.1)'"


def render(source, chain):
    """samples of `source` through `chain`, brought to just under full scale"""
    raw = subprocess.run([ff, '-v', 'error', '-i', source, '-filter_complex', '[0:a]aresample=%d,%s' % (SR, chain),
                          '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    x = array.array('f'); x.frombytes(raw)
    gain = 0.97 / max(abs(v) for v in x)
    return array.array('h', (int(v * gain * 32767) for v in x))


def save(path, samples):
    with wave.open(path, 'wb') as w:
        w.setparams((1, 2, SR, 0, 'NONE', '')); w.writeframes(samples.tobytes())


def first_word(samples):
    """up to the first real pause, so a long line can be compared with a one word original"""
    step = SR // 100
    loud = [max(abs(v) for v in samples[i:i + step]) > 1600 for i in range(0, len(samples), step)]
    started, quiet = False, 0
    for i, on in enumerate(loud):
        started = started or on
        quiet = 0 if on else quiet + 1
        if started and quiet >= 18:
            return samples[:(i - 8) * step]
    return samples


if sys.argv[1] == '--final':          # announcer.py --final OUTDIR line.mp3 ...
    os.makedirs(sys.argv[2] + '/more_robot', exist_ok=True)
    for source in sys.argv[3:]:
        name = os.path.splitext(os.path.basename(source))[0]
        save('%s/%s.wav' % (sys.argv[2], name), render(source, FINAL))
        save('%s/more_robot/%s.wav' % (sys.argv[2], name), render(source, ROBOT))
        print(name, 'done')
    sys.exit()

if sys.argv[1] in ('--stock', '--picked', '--match'):          # announcer.py --picked OUTDIR line.mp3 ...
    os.makedirs(sys.argv[2], exist_ok=True)
    for source in sys.argv[3:]:
        name = os.path.splitext(os.path.basename(source))[0]
        save('%s/%s.wav' % (sys.argv[2], name), render(source, {'--stock': STOCK, '--picked': PICKED, '--match': MATCH}[sys.argv[1]]))
        print(name, 'done')
    sys.exit()

out, ref, lines = sys.argv[1], sys.argv[2], sys.argv[3:]
os.makedirs(out, exist_ok=True)
pause = array.array('h', [0] * int(SR * 0.7))
for source in lines:
    name = os.path.splitext(os.path.basename(source))[0]
    theirs = os.path.join(ref, name + '.wav')
    row = render(theirs, 'anull') if os.path.exists(theirs) else array.array('h')
    for n, chain in enumerate(LAYERS, 1):
        s = render(source, chain)
        save('%s/%s_%d.wav' % (out, name, n), s)
        row += pause + first_word(s)
    save('%s/compare_%s.wav' % (out, name), row)
    print(name, 'done, comparison %.1fs' % (len(row) / SR))
