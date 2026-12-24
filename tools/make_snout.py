"""IronSnout X10K (John 'geartrooper' Siar, CC-BY 3.0) -> two Quake III player models, from your own copies of
Cube MetalHeart (the original) and Just Shoot (Megagun's visor edit). Skeletal .md5 mesh and animations, baked
to per-frame vertices.
   python -I tools/make_snout.py     writes ep_dist/entityplus/aa_ironsnout*_model.pk3 and installs them"""
import array, io, math, os, re, shutil, sys, wave, zipfile
from PIL import Image, ImageEnhance
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_utmodels

Q3 = 'C:/Program Files (x86)/Steam/steamapps/common/Quake 3 Arena'
DESK = 'C:/Games/'
BUILDS = [('ironsnout', 'IronSnout', DESK + 'cube-metalheart/packages/models/', 'aa_ironsnout_model'),
          ('ironvisor', 'IronVisor', DESK + 'Just Shoot/packages/models/', 'aa_ironsnout_visor_model')]
# the games give every player Aard's voice (public domain); the pig grunts are theirs too, and he is part pig
VOICE = {'death1': 'aard/die1', 'death2': 'aard/die2', 'death3': 'free/piggrunt2', 'jump1': 'aard/jump',
         'fall1': 'aard/land', 'pain25_1': 'aard/pain1', 'pain50_1': 'aard/pain2', 'pain75_1': 'aard/pain3',
         'pain100_1': 'aard/pain4', 'falling1': 'aard/pain5', 'gasp': 'aard/pain6', 'drown': 'aard/pain6',
         'taunt': 'free/piggrunt1'}
METAL = ('jump1', 'pain25_1', 'pain75_1')                       # these get a lighter, tinny ring
NUM = r'(-?[\d.]+(?:e-?\d+)?)'
VEC = r'\(\s*%s\s+%s\s+%s\s*\)' % (NUM, NUM, NUM)


def robot(path, slow=0.82, glitch=False, buzz_depth=0.7, ring=0.68, delay=0.0042, steps=24):
    """a sound through a speaker grille: lower, buzzing, ringing like a tin can; glitch = it also stutters and cuts out"""
    with wave.open(path) as w:
        chans, width, rate, raw = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.readframes(w.getnframes())
    assert width in (1, 2), path
    data = [(b - 128) / 128 for b in raw] if width == 1 else [v / 32768 for v in array.array('h', raw)]
    data = [sum(data[i:i + chans]) / chans for i in range(0, len(data), chans)]
    out_rate = 22050
    n = int(len(data) / rate / slow * out_rate)
    dry = []
    for i in range(n):
        at = i * rate * slow / out_rate
        j = int(at)
        dry.append(data[j] + (data[min(j + 1, len(data) - 1)] - data[j]) * (at - j) if j < len(data) else 0)
    dry += [0.0] * (out_rate // 8)                          # room for the ring to die away
    buzz = [x * (1 - buzz_depth + buzz_depth * math.sin(2 * math.pi * 70 * i / out_rate)) for i, x in enumerate(dry)]
    pipe = int(out_rate * delay)
    for i in range(pipe, len(buzz)): buzz[i] += ring * buzz[i - pipe]
    crushed = [round(buzz[i - i % 3] * steps) / steps for i in range(len(buzz))]      # fewer steps, held samples
    if glitch: crushed = broken(crushed, out_rate)
    peak = max(map(abs, crushed)) or 1
    out = io.BytesIO()
    with wave.open(out, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(out_rate)
        w.writeframes(array.array('h', (int(x / peak * 29000) for x in crushed)).tobytes())
    return out.getvalue()


def broken(x, rate):
    """a failing voice box: one slice sticks and repeats, a gap, then a slice jumps up an octave"""
    at = lambda f: int(len(x) * f)
    stuck = x[at(.22):at(.22) + int(rate * .045)]
    high = x[at(.55):at(.55) + int(rate * .09):2]
    return x[:at(.22)] + stuck * 3 + x[at(.22):at(.45)] + [0.0] * int(rate * .035) + x[at(.45):at(.55)] + high * 2 + x[at(.62):]


def quat(x, y, z):
    return (-math.sqrt(max(0.0, 1 - x*x - y*y - z*z)), x, y, z)


def qmul(a, b):
    aw, ax, ay, az = a; bw, bx, by, bz = b
    return (aw*bw - ax*bx - ay*by - az*bz, aw*bx + ax*bw + ay*bz - az*by,
            aw*by - ax*bz + ay*bw + az*bx, aw*bz + ax*by - ay*bx + az*bw)


def qconj(q): return (q[0], -q[1], -q[2], -q[3])
def qrot(q, v): return qmul(qmul(q, (0.0,) + tuple(v)), qconj(q))[1:]
def vadd(a, b): return tuple(x + y for x, y in zip(a, b))
def vsub(a, b): return tuple(x - y for x, y in zip(a, b))


def load_mesh(path):
    text = open(path, encoding='latin-1').read()
    joints = [(n, int(p)) for n, p in re.findall(r'"([^"]*)"\s+(-?\d+)\s+\(', text.split('mesh {')[0])]
    verts, faces, wedges_uv, textures = [], [], [], []
    for number, block in enumerate(text.split('mesh {')[1:]):
        first = len(verts)
        weights = [(int(j), float(b), (float(x), float(y), float(z))) for j, b, x, y, z in
                   re.findall(r'weight\s+\d+\s+(\d+)\s+%s\s+%s' % (NUM, VEC), block)]
        for u, v, start, count in re.findall(r'vert\s+\d+\s+\(\s*%s\s+%s\s*\)\s+(\d+)\s+(\d+)' % (NUM, NUM), block):
            verts.append(weights[int(start):int(start) + int(count)]); wedges_uv.append((float(u), float(v)))
        faces += [(first + int(a), first + int(b), first + int(c), number)
                  for a, b, c in re.findall(r'tri\s+\d+\s+(\d+)\s+(\d+)\s+(\d+)', block)]
        textures.append('lower' if number == 0 else 'upper')
    return joints, verts, wedges_uv, faces


def load_anim(path, names):
    """-> one list per frame of (position, rotation) for every joint, relative to its parent"""
    text = open(path, encoding='latin-1').read()
    tree = [(n, int(p), int(f), int(s)) for n, p, f, s in re.findall(r'"([^"]*)"\s+(-?\d+)\s+(\d+)\s+(\d+)', text)]
    base = [tuple(map(float, m)) for m in re.findall(VEC + r'\s+' + VEC, text.split('baseframe {')[1].split('}')[0])]
    assert [t[0] for t in tree] == names, path
    frames = []
    for block in re.findall(r'frame\s+\d+\s*\{([^}]*)\}', text):
        values = [float(x) for x in block.split()]
        pose = []
        for (name, parent, flags, at), start in zip(tree, base):
            c = list(start)
            for bit in range(6):
                if flags >> bit & 1:
                    c[bit] = values[at]; at += 1
            pose.append((tuple(c[:3]), quat(*c[3:])))
        frames.append(pose)
    return frames


class Rig:
    def __init__(self, models):
        self.joints, self.verts, self.uv, self.faces = load_mesh(models + 'snoutx10k/snoutx10k.md5mesh')
        self.names = [n for n, _ in self.joints]
        self.parent = [p for _, p in self.joints]
        self.dir = models + 'mrfixit/'
        self.cache = {}
        self.main = [max(w, key=lambda x: x[1])[0] for w in self.verts]     # the joint that moves each point most

    def anim(self, name):
        if name not in self.cache: self.cache[name] = load_anim(self.dir + name + '.md5anim', self.names)
        return self.cache[name]

    def below(self, joint):
        j = self.names.index(joint); found = {j}
        for i, p in enumerate(self.parent):
            if p in found: found.add(i)
        return found

    def world(self, local, bends=()):
        """parent-relative pose -> model space; bends = [(joint, degrees about the side axis)], applied in order"""
        out = []
        for (pos, rot), p in zip(local, self.parent):
            if p < 0: out.append((pos, rot))
            else: out.append((vadd(out[p][0], qrot(out[p][1], pos)), qmul(out[p][1], rot)))
        for joint, degrees in bends:
            half = math.radians(degrees) / 2
            turn = (math.cos(half), 0.0, math.sin(half), 0.0)
            pivot = out[self.names.index(joint)][0]
            for i in self.below(joint):
                out[i] = (vadd(pivot, qrot(turn, vsub(out[i][0], pivot))), qmul(turn, out[i][1]))
        return out

    def skin(self, joints):
        pts = []
        for weights in self.verts:
            p = [0.0, 0.0, 0.0]
            for j, bias, offset in weights:
                q = vadd(joints[j][0], qrot(joints[j][1], offset))
                for a in range(3): p[a] += q[a] * bias
            pts.append(tuple(p))
        return pts


def spread(frames, count):
    """count frames taken evenly across an animation"""
    return [frames[i * len(frames) // count] for i in range(count)]


def build(model, title, models, pack, paint=None):
    rig = Rig(models)
    idle = rig.anim('idle')
    upper = rig.below('Spine1')
    def torso(name):                        # arms and chest from a weapon animation, legs standing
        return [[a[i] if i in upper else idle[0][i] for i in range(len(rig.names))] for a in rig.anim(name)]
    def crouch(pose):                       # the rig has no crouch of its own, so bend the knees
        bends = [('Spine1', 14)]
        for side in 'LR':
            bends += [('Thigh.' + side, -62), ('Shin.' + side, 112), ('UpperFoot.' + side, -50)]
        joints = rig.world(pose, bends)
        feet = [rig.names.index(n) for n in ('LowerFoot.L', 'LowerFoot.R')]
        drop = min(joints[i][0][2] for i in feet) - min(rig.world(pose)[i][0][2] for i in feet)
        return [((p[0], p[1], p[2] - drop), r) for p, r in joints]

    poses, seq = [], {}
    def add(name, frames, ready=False):
        seq[name] = (len(poses), len(frames), 24)
        poses.extend(frames if ready else [rig.world(f) for f in frames])

    walk = rig.anim('forward')
    add('Breath1', spread(idle, 7))
    add('Breath1L', torso('shotgun_idle')[:1])
    add('StillLgFr', spread(torso('shotgun_shoot'), 6))
    add('Thrust', spread(torso('chainsaw_attack'), 6))
    add('Taunt1', spread(torso('taunt'), 20))
    add('AimDnSm', torso('idle')[:1])
    add('WalkLg', spread(walk, 26)[:13])
    add('RunLg', spread(walk, 20)[:10])
    add('BackRun', spread(rig.anim('backward'), 20)[:10])
    add('SwimLg', spread(rig.anim('swim'), 15))
    add('TurnLg', spread(walk, 26)[:13:4][:3])
    add('JumpLgFr', rig.anim('jump')[:1])
    add('LandLgFr', rig.anim('jump')[:1])
    add('DodgeB', rig.anim('jump')[:1])
    add('Dead1', spread(rig.anim('dying'), 16))
    add('Dead2', spread(rig.anim('dying2'), 20))
    add('Dead4', spread(rig.anim('dying'), 16))
    add('DuckIdle', [crouch(idle[0])], ready=True)
    add('DuckWlkL', [crouch(f) for f in spread(walk, 20)[:10]], ready=True)

    nv = len(rig.verts)
    wedges = [(i, rig.uv[i][0] * 255, rig.uv[i][1] * 255) for i in range(nv)]
    faces = [(a, b, c, number) for a, b, c, number in rig.faces]
    named = lambda *keys: {i for i, j in enumerate(rig.main) if rig.names[j].split('.')[0] in keys}
    head = named('Head', 'Ear', 'Neck')
    legs = named('Hips', 'Hip', 'Thigh', 'Shin', 'UpperFoot', 'LowerFoot')

    cache = {}
    def raw(f):
        if f not in cache: cache[f] = rig.skin(poses[f])
        return cache[f]

    hand = rig.names.index('Weapon')
    held = poses[seq['Breath1L'][0]][hand][1]          # in this pose the gun points straight ahead
    def weapon(f):
        pos, rot = poses[f][hand]
        turn = qmul(rot, qconj(held))
        return pos, tuple(qrot(turn, a) for a in ((1, 0, 0), (0, 1, 0), (0, 0, 1)))

    import make_snout_cast as cast
    out = 'work/%s_assets' % model
    shutil.rmtree(out, ignore_errors=True)

    def finish(folder, parts):
        os.makedirs(os.path.join(out, folder, 't'), exist_ok=True)
        for skin, suffix in (('default', ''), ('red', '_r'), ('blue', '_b')):
            images = {}
            for mesh, part_name in enumerate(('lower', 'upper')):
                # our repaints all start from the green original, so they know what is armour and what is a lamp
                im = Image.open(models + 'snoutx10k/%s%s.png' % (part_name, '' if paint else suffix)).convert('RGB')
                if paint == 'krusade':      # its own repaint is full of painted glows: start from the clean original
                    clean = Image.open(BUILDS[0][2] + 'snoutx10k/%s.png' % part_name).convert('RGB').resize((512, 512), Image.LANCZOS)
                    im = im.resize((512, 512), Image.LANCZOS)
                    im = cast.slit(clean, im) if part_name == 'upper' else clean
                im = im.resize((512, 512), Image.LANCZOS)
                if paint: im = cast.repaint(im, paint, skin)
                images[mesh] = ImageEnhance.Brightness(im).enhance(1.25)
            if paint == 'krusade': cast.crosses(rig, images)
            for mesh, part_name in enumerate(('lower', 'upper')):
                images[mesh].save(os.path.join(out, folder, 't/%s%s.tga' % (part_name, suffix)))
            for part, (surfs, tags) in parts.items():
                with open(os.path.join(out, folder, '%s_%s.skin' % (part, skin)), 'w', newline='\n') as fh:
                    fh.write(''.join(t + ',\n' for t in tags) +
                             ''.join('%s,%st/%s%s.tga\n' % (s, folder, 'lower' if i == 1 else 'upper', suffix) for s, i in surfs))
            # the game's preview picture only shows the eared helmet, so draw each one's own portrait
            face = cast.portrait(rig, images)
            face.save(os.path.join(out, folder, 'icon_%s.tga' % skin))

    # the converter numbers textures from the material list: 0 = legs mesh, 1 = body mesh
    source = {'m': {'faces': faces, 'wedges': wedges, 'materials': [(0, 0), (0, 1)], 'rot': (0, 0, 0), 'seqs': []},
              'NV': nv, 'seq': seq, 'raw': raw, 'head': head, 'legs': legs, 'overlap': True, 'weapon': weapon,
              'footsteps': 'mech', 'finish': finish}
    make_utmodels.OUT = out
    make_utmodels.convert(model, None, None, 'm', None, None, None, source=source)
    pk3 = 'ep_dist/entityplus/%s.pk3' % pack
    with zipfile.ZipFile(pk3, 'w', zipfile.ZIP_DEFLATED) as z:
        for root, _, names in os.walk(out):
            for n in names:
                path = os.path.join(root, n)
                z.write(path, os.path.relpath(path, out).replace('\\', '/'))
        sounds = models + '../sounds/'
        for ours, theirs in VOICE.items():
            if paint == 'krusade':          # all machine, no pig: deeper, and every sound through the grille
                theirs = {'death3': 'aard/die1', 'taunt': 'aard/grunt1'}.get(ours, theirs)
                name = 'sound/player/%s/%s.wav' % (model, ours)
                z.writestr(name, robot(BUILDS[0][2] + '../sounds/' + theirs + '.wav', slow=0.7,
                                       glitch=ours.startswith('death'), ring=0.72, delay=0.0055))
                continue
            ext = next(e for e in ('.wav', '.ogg') if os.path.exists(sounds + theirs + e))
            name = 'sound/player/%s/%s%s' % (model, ours, ext)
            if 'piggrunt' in theirs: z.writestr(name, robot(sounds + theirs + ext))
            elif 'die' in theirs: z.writestr(name.replace('.ogg', '.wav'), robot(sounds + theirs + ext, slow=0.9, glitch=True))
            elif ours in METAL:
                wav = sounds + theirs + '.wav'
                if not os.path.exists(wav): wav = BUILDS[0][2] + '../sounds/' + theirs + '.wav'     # same voice, readable copy
                z.writestr(name.replace('.ogg', '.wav'),
                           robot(wav, slow=0.95, buzz_depth=0.45, ring=0.74, delay=0.0024, steps=48))
            else: z.write(sounds + theirs + ext, name)
        z.writestr('scripts/%s.bot' % model, '{\nname "%s"\nmodel %s/default\ngender male\naifile bots/sarge_c.c\n}\n' % (title.replace(' ', '_'), model))
    shutil.copy(pk3, Q3 + '/baseq3/')
    print('installed', pk3, len(poses), 'poses')


if __name__ == '__main__':
    for args in BUILDS: build(*args)
