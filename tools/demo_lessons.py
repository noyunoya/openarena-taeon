"""The demo tutorial's starting room, made to teach: lit pads that talk when you walk onto them, a target to
shoot, spoken lines with matching subtitles, and Quake III's kind of welcome.  All plain map entities.
Used by make_demo_tutorial.py."""
import glob, math, os, random, re, struct, subprocess, wave
from PIL import Image, ImageDraw

# ---- the voices ------------------------------------------------------------------------------------

def speak(path, text, style):
    """say text with the Windows speech engine, then dress it as the arena announcer or the tired facility"""
    raw = path + '.raw.wav'
    ps = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
          "$f = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(22050, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, "
          "[System.Speech.AudioFormat.AudioChannel]::Mono); $s.SetOutputToWaveFile('%s', $f); $s.Speak('%s'); $s.Dispose()") % (
              raw.replace("'", "''"), text.replace("'", "''"))
    subprocess.run(['powershell', '-NoProfile', '-Command', ps], check=True)
    with wave.open(raw) as w:
        a = [v / 32768 for v in struct.unpack('<%dh' % w.getnframes(), w.readframes(w.getnframes()))]
    os.remove(raw)
    loud = [i for i, v in enumerate(a) if abs(v) > .01]
    a = a[loud[0]:loud[-1] + 1]                                          # trim the engine's silences
    big = style == 'announcer'
    rate = .8 if big else .92                                            # deeper and slower
    a = [a[int(i * rate)] for i in range(int((len(a) - 1) / rate))] + [0.0] * (9000 if big else 4000)
    rng = random.Random(1)
    out, low = [], 0.0
    for i, v in enumerate(a):
        if not big: v *= .75 + .25 * math.sin(math.tau * 55 * i / 22050)  # metallic buzz
        low += (.6 if big else .45) * (v - low)                          # a worn-out loudspeaker
        v = math.tanh((2.8 if big else 2.2) * low) * .8 + (0 if big else (rng.random() - .5) * .012)
        for delay, gain in (((260, .3), (3100, .38), (6900, .22)) if big else ((190, .35), (2400, .2))):
            if i >= delay: v += out[i - delay] * gain
        out.append(v)
    peak = max(map(abs, out))
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050)
        w.writeframes(struct.pack('<%dh' % len(out), *(int(v / peak * 30000) for v in out)))
    return len(out) / 22050


# ---- the lessons: (spoken, shown on screen, voice) -------------------------------------------------

F, A = 'facility', 'announcer'
LESSONS = {
    'welcome': [('Welcome to Open Arena.', 'WELCOME TO OPENARENA', A),
                ('Walk over an item to pick it up.', 'Walk over an item\\nto pick it up', F),
                ('Shoot the target on the left to open the door.', 'Shoot the target on the left\\nto open the door', F)],
    'goal': [('Hunt down Khrome to win this arena.', 'Hunt down Khrome\nto win this arena!', F)],
    'assassin': [('Hunt down the Assassin to win this arena.', 'Hunt down the Assassin\nto win this arena!', F)],
    'gladiator': [("The Gladiators goal is to get the most frags or kills.", "The Gladiator's goal is to get the most\\nfrags or kills to win the match", F)],
    'jump': [('Jump here to reach the armor.', 'Jump here to reach the armor', F)],
}


# the user's own takes, by their file names, for the lines they stand in for
TAKES = {'welcome0': 'welcometoOA', 'welcome1': 'walkoveranitem', 'welcome2': 'shootthetargetonthelefttoopenthedoor',
         'gladiator0': 'gladiatorsgoal', 'jump0': 'jumphere', 'goal0': 'huntdownkhrome', 'assassin0': 'huntdownassassin'}


def voices(out):
    """record every line into out/sound/demo; -> {lesson: [(sound, seconds, subtitle)]}"""
    os.makedirs(out + '/sound/demo', exist_ok=True)
    res = {}
    for name, lines in LESSONS.items():
        res[name] = []
        for i, (say, show, style) in enumerate(lines):
            sound = 'sound/demo/%s%d.wav' % (name, i)
            own = recording(TAKES.get('%s%d' % (name, i), '%s%d' % (name, i)), out + '/' + sound)
            res[name].append((sound, own or speak(out + '/' + sound, say, style), show))
    return res


def recording(name, out):
    """the user's take of a line with the announcer effect on it (work/voice_apply.py makes those) replaces the
    speech engine; -> its length in seconds, or None.  A take that has no effect yet is never used raw."""
    src = 'work/voice/announcer/%s.wav' % name
    if not os.path.exists(src):
        if glob.glob(os.path.expanduser('~/Downloads/%s.*' % name)):
            print('NOT USED, run work/voice_apply.py on it first:', name)
        return None
    ffmpeg = glob.glob('dl_ffmpeg/**/ffmpeg.exe', recursive=True)[0]
    subprocess.run([ffmpeg, '-v', 'error', '-y', '-i', src, '-af', 'volume=4.5dB,alimiter=limit=0.97:level=disabled',  # as loud as the other calls
                    '-ac', '1', '-ar', '22050', '-acodec', 'pcm_s16le', out], check=True)
    with wave.open(out) as w:
        return w.getnframes() / w.getframerate()


def play(name, said, at, delay, private=False):
    """the entities that run one lesson's lines in turn once something targets 'name'"""
    ents, t = [], delay
    for i, (sound, seconds, show) in enumerate(said[name]):
        step = '%s%d' % (name, i)
        spot = '%d %d %d' % at
        ents.append(({'classname': 'target_delay', 'origin': spot, 'targetname': name, 'target': step, 'wait': '%.2f' % t}, []))
        ents.append(({'classname': 'target_speaker', 'origin': spot, 'targetname': step, 'noise': sound, 'spawnflags': '8' if private else '4'}, []))
        ents.append(({'classname': 'target_print', 'origin': spot, 'targetname': step, 'message': show.replace('\n', '\\n'),
                      **({'spawnflags': '4'} if private else {})}, []))
        t += seconds + .15
    return ents


# ---- the room's furniture --------------------------------------------------------------------------

def decal(box, x0, y0, z0, x1, y1, z1, face, tex, rest='common/nodraw'):
    """a brush showing one whole picture, 64 units square, on one face"""
    ox, oy = (-x0 * 2, y1 * 2) if face == 'z1' else (-y0 * 2, z1 * 2)
    return box(x0, y0, z0, x1, y1, z1, rest, {face: tex}).replace(
        '%s 0 0 0 0.5 0.5' % tex, '%s %d %d 0 0.5 0.5' % (tex, ox % 128, oy % 128))


def furniture(box, said, X0, Y0, Z0, X1, Y1):
    """-> (world brushes, entities) for the lessons; the room runs from X0,Y0 to X1,Y1 above Z0"""
    world, ents = [], []
    cx = (X0 + X1) // 2

    def zone(name, x0, y0, x1, y1, pad=True):
        ents.append(({'classname': 'trigger_multiple', 'target': name, 'wait': '-1'}, [box(x0, y0, Z0, x1, y1, Z0 + 96, 'common/trigger')]))
        ents.extend(play(name, said, ((x0 + x1) // 2, (y0 + y1) // 2, Z0 + 140), {'welcome': 1.2, 'goal': .8}.get(name, .2)))
        if pad:
            px, py = (x0 + x1) // 2, (y0 + y1) // 2
            world.append(decal(box, px - 32, py - 32, Z0, px + 32, py + 32, Z0 + 1, 'z1', 'demo/marker'))

    zone('welcome', X0 + 96, Y0 + 8, X1 - 96, Y0 + 120, pad=False)          # where you appear
    # the terminal on the right wall, between the tubes, with a lit pad to stand on
    ty = Y0 + 320
    world.append(decal(box, X1 - 150, ty - 32, Z0, X1 - 86, ty + 32, Z0 + 1, 'z1', 'demo/marker'))     # before the console
    ents.append(({'classname': 'trigger_multiple', 'target': 'gladiator', 'wait': '8'}, [box(X1 - 150, ty - 32, Z0, X1 - 76, ty + 32, Z0 + 96, 'common/trigger')]))
    ents.extend(play('gladiator', said, (X1 - 118, ty, Z0 + 140), .2))
    # in the gate's mouth, just ahead of the teleporter: the line is heard once you are through, in the arena
    zone('goal', cx - 56, Y1 - 20, cx + 56, Y1 - 10, pad=False)             # behind the door

    # the target: a shootable plate on the left wall; it opens the door across the gate
    ents.append(({'classname': 'func_button', 'angle': '180', 'health': '1', 'wait': '100000', 'lip': '4', 'target': 'target'},
                 [decal(box, X0, -1088, Z0 + 24, X0 + 10, -1024, Z0 + 88, 'x1', 'demo/target', 'common/caulk')]))
    return world, ents


def jump_spot(box, said, x, y, floor):
    """-> (world brushes, entities): the marked place to jump for the armour.  Only whoever steps on it is told,
    so your opponent crossing it does not use it up."""
    world = [decal(box, x - 32, y - 32, floor, x + 32, y + 32, floor + 1, 'z1', 'demo/marker')]
    ents = [({'classname': 'trigger_multiple', 'target': 'jump', 'wait': '-1'}, [box(x - 32, y - 32, floor, x + 32, y + 32, floor + 48, 'common/trigger')])]
    return world, ents + play('jump', said, (x, y, floor + 64), .1, private=True)


def pictures():
    """the bullseye and the lit floor pad"""
    target = Image.new('RGB', (128, 128), (40, 36, 30))
    d = ImageDraw.Draw(target)
    for r, c in ((60, (225, 220, 200)), (47, (190, 30, 20)), (34, (225, 220, 200)), (21, (190, 30, 20)), (8, (255, 220, 60))):
        d.ellipse((64 - r, 64 - r, 64 + r, 64 + r), fill=c)
    marker = Image.new('RGB', (128, 128))
    d = ImageDraw.Draw(marker)
    for r, c, w in ((60, (40, 200, 255), 6), (44, (20, 90, 130), 3)):
        d.ellipse((64 - r, 64 - r, 64 + r, 64 + r), outline=c, width=w)
    for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):                       # arrows pointing in
        tip, back = (64 + dx * 16, 64 + dy * 16), (64 + dx * 36, 64 + dy * 36)
        d.polygon([tip, (back[0] + dy * 12, back[1] + dx * 12), (back[0] - dy * 12, back[1] - dx * 12)], fill=(60, 220, 255))
    screen = Image.new('RGB', (128, 128), (30, 28, 24))
    d = ImageDraw.Draw(screen)
    d.rectangle((10, 12, 117, 100), fill=(4, 30, 34), outline=(40, 200, 255), width=3)
    for r, w in ((26, 3), (11, 4)):                                          # a crosshair
        d.ellipse((64 - r, 50 - r, 64 + r, 50 + r), outline=(90, 235, 255), width=w)
    d.line((64, 18, 64, 82), fill=(90, 235, 255), width=2); d.line((30, 50, 98, 50), fill=(90, 235, 255), width=2)
    for y in (88, 94): d.line((32, y, 96, y), fill=(40, 160, 190), width=2)
    for x in range(22, 108, 14): d.rectangle((x, 108, x + 8, 116), fill=(150, 120, 70))
    return {'target': target, 'marker': marker, 'terminal': screen}


SHADER = """
textures/demo/marker
{
	qer_editorimage textures/demo/marker.tga
	surfaceparm nolightmap
	surfaceparm nonsolid
	surfaceparm trans
	surfaceparm nomarks
	polygonOffset
	{
		map textures/demo/marker.tga
		blendfunc add
		rgbGen wave sin 0.7 0.3 0 0.8
	}
}
"""
