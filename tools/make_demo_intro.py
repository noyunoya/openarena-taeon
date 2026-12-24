"""The demo's intro, re-cut from the OpenArena REMIX one: the REMIX lettering goes, and the two stills of
fighters the demo does not have (Mynx, Phobos) become stills of its own.  The original is only read.
   python -I tools/make_demo_intro.py      writes ep_dist/demo/intro.roq, which make_demo.py picks up"""
import array, glob, io, json, math, os, struct, subprocess, sys, tempfile, wave, zipfile, random, re, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw
import make_snout as s
import demo_decay

PACK = 'C:/Games/oaremix/oremix/pak-oaremix.pk3'
OA = 'C:/Games/openarena-0.8.8/baseoa/'
OUT = 'ep_dist/demo/intro.roq'
SHARE = 'ep_dist/demo/OpenArena demo intro.mp4'
FLYOVER = 26                # the original's first shot, the corridor, is shown to its end before the hero
FFMPEG = glob.glob('dl_ffmpeg/**/ffmpeg.exe', recursive=True)[0]
# first and last frame (30 a second) of each still; Krusade's runs on over a gameplay clip so the gesture reads
HERO, MAJOR, KRUSADE = (4, 51), (117, 148), (149, 199)      # the hero takes the flyby before the cigar
DEAD = 29           # a Skelebot's BOTH_DEAD1 frame
LANDS = 26 / 47          # how far through the hero's shot his fist arrives
LOGO, FADE, END = 200, 318, 366     # REMIX shows under the logo from 200; the clean logo is held from there
LETTERS_TOP = 170
BLENDER = 'C:/Program Files (x86)/Steam/steamapps/common/Blender/blender.exe'


def unit(v):
    n = sum(x * x for x in v) ** 0.5 or 1
    return tuple(x / n for x in v)


def cross(a, b): return (a[1]*b[2] - a[2]*b[1], a[2]*b[0] - a[0]*b[2], a[0]*b[1] - a[1]*b[0])
def mix(a, b, t): return tuple(x + (y - x) * t for x, y in zip(a, b))
def ease(t): t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)


def turn_to(a, b):
    """the shortest rotation taking direction a to direction b"""
    a, b = unit(a), unit(b)
    q = (1 + sum(x * y for x, y in zip(a, b)),) + cross(a, b)
    n = sum(x * x for x in q) ** 0.5
    return tuple(x / n for x in q)


def turn(rig, pose, joint, q, pivot, to=None):
    """swing a joint and all that hangs from it about pivot, which ends up at 'to'"""
    for i in rig.below(rig.names[rig.names.index(joint)]):
        pos, rot = pose[i]
        pose[i] = (s.vadd(to or pivot, s.qrot(q, s.vsub(pos, pivot))), s.qmul(q, rot))


def stance(rig, pose):
    """stood easy: feet set apart, one a little forward, the free arm hanging"""
    at = lambda n: pose[rig.names.index(n)][0]
    turned = lambda axis, degrees: (math.cos(math.radians(degrees) / 2),) + tuple(k * math.sin(math.radians(degrees) / 2) for k in axis)
    for hip, foot, out, ahead in (('Hip.L', 'UpperFoot.L', 7, 0), ('Hip.R', 'UpperFoot.R', -12, -9)):
        q = s.qmul(turned((0, 1, 0), ahead), turned((1, 0, 0), out))
        turn(rig, pose, hip, q, at(hip))
        turn(rig, pose, foot, (q[0],) + tuple(-k for k in q[1:]), at(foot))         # the sole stays flat
    q, shoulder = turned((1, 0, 0), -17), at('UpperArm.L')
    for joint in ('UpperArm.L', 'HandGoal.L'):      # the hand hangs off the arm's solver, not off the arm
        turn(rig, pose, joint, q, at(joint), s.vadd(shoulder, s.qrot(q, s.vsub(at(joint), shoulder))))


def turned(yaw=0.0, pitch=0.0, roll=0.0):
    """a rotation about up, then side, then forward, in degrees"""
    q = (1.0, 0.0, 0.0, 0.0)
    for axis, degrees in (((0, 0, 1), yaw), ((0, 1, 0), pitch), ((1, 0, 0), roll)):
        half = math.radians(degrees) / 2
        q = s.qmul(q, (math.cos(half),) + tuple(k * math.sin(half) for k in axis))
    return q


def keyed(keys, t):
    """eased between (moment, values...) keys, each value a tuple"""
    n = max(i for i, k in enumerate(keys[:-1]) if k[0] <= max(0.0, t))
    part = ease((t - keys[n][0]) / (keys[n + 1][0] - keys[n][0]))
    return [mix(a, b, part) for a, b in zip(keys[n][1:], keys[n + 1][1:])]


def hand_way(rig, side):
    """which way an arm's hand points when standing idle"""
    idle = rig.world(rig.anim('idle')[0])
    wrist = idle[rig.names.index('HandGoal.' + side)][0]
    fingers = [p for p, m in zip(rig.skin(idle), rig.main) if rig.names[m].startswith('Finger') and '.' + side in rig.names[m]]
    return unit(s.vsub(tuple(sum(p[k] for p in fingers) / len(fingers) for k in range(3)), wrist))


def upper_body(rig, pose, body, head, sway=0.0):
    """twist and lean everything above the hips, then the head on top of that"""
    pivot = pose[rig.names.index('Spine1')][0]
    turn(rig, pose, 'Spine1', turned(*body), pivot, s.vadd(pivot, (0.0, sway, 0.0)))
    neck = pose[rig.names.index('Neck')][0]
    turn(rig, pose, 'Neck', turned(*head), neck)


def cutthroat(rig, t):
    """points, then draws the thumb across the throat; t runs 0 (standing) to 1 (done)"""
    breathing = rig.anim('idle')
    pose = rig.world(breathing[int(t * 40) % len(breathing)])
    stance(rig, pose)
    pointing, other = hand_way(rig, 'R'), hand_way(rig, 'L')
    # moment, where the wrist is, where the elbow sticks out, which way the hand points
    hang = ((-0.1, -2.05, 4.3), (-0.4, -1.0, -0.3), pointing)
    point = ((1.6, -2.55, 6.1), (0.0, -0.4, -1.0), (0.75, -0.65, 0.0))
    ready = ((1.1, -1.5, 6.35), (0.2, -1.0, 0.1), (0.1, 1.0, 0.15))
    slit = ((1.45, 0.3, 6.2), (0.2, -1.0, 0.1), (0.1, 1.0, 0.15))
    flick = ((1.5, -1.5, 5.2), (0.2, -1.0, -0.2), (0.4, -0.3, -1.0))
    target, pole, aim = keyed([(0.0,) + hang, (0.08,) + hang, (0.24,) + point, (0.46,) + point, (0.57,) + ready,
                               (0.64,) + ready, (0.8,) + slit, (0.85,) + slit, (1.0,) + flick], t)
    reach(rig, pose, 'R', target, pole, pointing, aim)
    free = lambda wrist: (wrist, (-0.4, 1.0, -0.2))
    target, pole = keyed([(0.0,) + free((-0.1, 2.3, 4.3)), (0.24,) + free((-0.7, 1.8, 4.2)), (0.46,) + free((-0.6, 1.9, 4.4)),
                          (0.64,) + free((0.4, 2.2, 4.9)), (0.82,) + free((-0.2, 2.6, 4.3)), (1.0,) + free((0.7, 3.0, 4.8))], t)
    reach(rig, pose, 'L', target, pole, other, other)
    # the body: turn away, swing in behind the point, cock the head, chin up, then draw across and glare
    body, head, sway = keyed([(0.0, (0, 0, 0), (0, 6, 0), (0.0,)), (0.09, (12, -4, 0), (-14, 2, 0), (0.12,)),
                              (0.25, (-17, 11, 3), (12, 8, -7), (-0.2,)), (0.46, (-12, 8, 2), (6, 5, 12), (-0.15,)),
                              (0.62, (15, -7, -5), (-11, -12, -12), (0.18,)), (0.82, (-16, 5, 5), (15, -3, 14), (-0.12,)),
                              (1.0, (-5, 13, 0), (0, 18, 0), (0.0,))], t)
    upper_body(rig, pose, body, head, sway[0])
    return pose


def reach(rig, pose, side_of, target, pole, pointing, aim):
    """bend an arm ('R' or 'L') so its wrist is at target, the elbow towards pole and the hand along aim"""
    at = lambda n: pose[rig.names.index(n)][0]
    shoulder, elbow, wrist = at('UpperArm.' + side_of), at('LowerArm.' + side_of), at('HandGoal.' + side_of)
    upper, lower = s.vsub(elbow, shoulder), s.vsub(wrist, elbow)
    a, b = (sum(x * x for x in v) ** 0.5 for v in (upper, lower))
    line = s.vsub(target, shoulder)
    d = max(abs(a - b) + 0.01, min(a + b - 0.01, sum(x * x for x in line) ** 0.5))
    line = unit(line)
    along = (a * a - b * b + d * d) / (2 * d)
    side = unit(s.vsub(pole, tuple(x * sum(p * q for p, q in zip(pole, line)) for x in line)))
    bent = tuple(shoulder[k] + line[k] * along + side[k] * max(0.0, a * a - along * along) ** 0.5 for k in range(3))
    end = tuple(shoulder[k] + line[k] * d for k in range(3))
    turn(rig, pose, 'UpperArm.' + side_of, turn_to(upper, s.vsub(bent, shoulder)), shoulder)
    lower_arm, hand = 'LowerArm.' + side_of, 'Hand.' + side_of
    turn(rig, pose, lower_arm, turn_to(s.vsub(at(hand), at(lower_arm)), s.vsub(end, bent)), at(lower_arm))
    turn(rig, pose, 'HandGoal.' + side_of, turn_to(pointing, aim), wrist, end)


def robot(rig, tex, t):
    """surfaces of the Krusade robot at one moment of the cutthroat"""
    return skinned(rig, tex, cutthroat(rig, t))


def skinned(rig, tex, pose):
    pts = rig.skin(pose)
    out = []
    for mesh, path in tex.items():
        faces = [f for f in rig.faces if f[3] == mesh]
        used = sorted({i for f in faces for i in f[:3]})
        new = {i: n for n, i in enumerate(used)}
        out.append({'tex': path, 'verts': [pts[i] for i in used], 'uv': [rig.uv[i] for i in used],
                    'tris': [[new[i] for i in f[:3]] for f in faces]})
    return out


# ---- the hero and the machinegun --------------------------------------------------------------------

def oa_files():
    files = {}
    for pack in sorted(glob.glob(OA + '*.pk3'), key=str.upper):
        z = zipfile.ZipFile(pack)
        for n in z.namelist():
            files[n.lower()] = (z, n)
    return files


def shader_image(files, name):
    """the first picture a shader of this name draws with"""
    for script, (z, n) in files.items():
        if script.endswith('.shader'):
            block = re.search(r'(?mi)^\s*%s\s*\{(?:[^{}]|\{[^{}]*\})*\}' % re.escape(name), z.read(n).decode('latin-1'))
            for image in re.findall(r'(?mi)^\s*map\s+(\S+)', block.group()) if block else []:
                if image.lower() in files:
                    return image.lower()


def md3(files, tmp, path, fallback=None):
    """-> (surfaces, tags) of a model's first frame, painted with the textures it names itself"""
    data = files[path][0].read(files[path][1])
    ntags, nsurf = struct.unpack_from('<2i', data, 80)
    otags, o = struct.unpack_from('<2i', data, 96)
    surfaces = []
    for _ in range(nsurf):
        _, _, nv, nt, ot, osh, ost, ov, oend = struct.unpack_from('<9i', data, o + 72)
        stem = os.path.splitext(data[o + osh:o + osh + 64].split(b'\0')[0].decode().lower())[0]
        found = next((stem + e for e in ('.tga', '.jpg', '.png') if stem + e in files), None)
        found = found or shader_image(files, stem) or fallback
        if found:
            png = os.path.join(tmp, found.replace('/', '_') + '.png').replace(os.sep, '/')
            Image.open(io.BytesIO(files[found][0].read(files[found][1]))).convert('RGB').save(png)
            surfaces.append({'tex': png,
                             'verts': [[c / 64 for c in struct.unpack_from('<3h', data, o + ov + 8 * i)] for i in range(nv)],
                             'uv': [struct.unpack_from('<2f', data, o + ost + 8 * i) for i in range(nv)],
                             'tris': [struct.unpack_from('<3i', data, o + ot + 12 * t) for t in range(nt)]})
        o += oend
    tags = {data[otags + 112 * k:otags + 112 * k + 64].split(b'\0')[0].decode().lower():
            struct.unpack_from('<3f', data, otags + 112 * k + 64) for k in range(ntags)}
    return surfaces, tags


def moved(surfaces, fn):
    return [dict(part, verts=[fn(v) for v in part['verts']]) for part in surfaces]


def salute(tmp):
    """-> a function of t: Major stood straight with a railgun in her left hand; her right salutes, points and goes bang"""
    raw = fighter('major', tmp, 154)                # TORSO_STAND2: upright, both arms hanging clear of her
    high = [v[2] for part in raw for v in part['verts']]
    size = 1.75 / (max(high) - min(high))            # for one Quake unit
    base = stand([raw], 1.75)[0]
    head = [v for part in base if part['part'] == 'head' for v in part['verts']]
    brow = (max(v[0] for v in head) * 0.85, -0.085, max(v[2] for v in head) - 0.035)
    upper = [v for part in base if part['part'] == 'upper' for v in part['verts']]
    middle = lambda pts: tuple(sum(p[k] for p in pts) / len(pts) for k in range(3))
    joints = {}
    for side in (-1, 1):                             # right, left
        arm = [v for v in upper if v[1] * side > 0.17 and v[2] < 1.45]
        low = min(v[2] for v in arm)
        hand = middle([v for v in arm if v[2] < low + 0.08])
        shoulder = (middle(arm)[0], side * 0.165, 1.43)
        elbow = middle([v for v in arm if abs(v[2] - (shoulder[2] + hand[2]) / 2) < 0.06])
        joints[side] = (shoulder, elbow, hand)

    def arm(side, up, fore, verts):
        """-> the verts with that arm's upper part along up and its forearm along fore, and where the hand ended"""
        shoulder, elbow, hand = joints[side]
        q1, bent = turn_to(s_(elbow, shoulder), up), None
        bent = s.vadd(shoulder, s.qrot(q1, s_(elbow, shoulder)))
        q2 = turn_to(s_(hand, elbow), fore)

        def off(v, a, b):
            """how far v is from the bone a-b"""
            ab, av = s_(b, a), s_(v, a)
            k = max(0.0, min(1.0, sum(x * y for x, y in zip(ab, av)) / sum(x * x for x in ab)))
            return sum((av[i] - ab[i] * k) ** 2 for i in range(3)) ** 0.5

        def pose(v):
            if v[1] * side <= 0.09 or v[2] >= 1.49 or min(off(v, shoulder, elbow), off(v, elbow, hand)) > 0.085 and v[2] > 1.02:
                return v                                  # her side, not the arm
            weight = min(1.0, max(0.0, (v[1] * side - 0.12) / 0.04)) if v[2] > 1.34 else 1.0
            weight *= min(1.0, (1.49 - v[2]) / 0.07)
            lower = min(1.0, max(0.0, (elbow[2] + 0.04 - v[2]) / 0.08))
            a = s.vadd(shoulder, s.qrot(q1, s_(v, shoulder)))
            b = s.vadd(bent, s.qrot(q2, s_(v, elbow)))
            return mix(v, mix(a, b, lower), weight)
        return [pose(v) for v in verts], s.vadd(bent, s.qrot(q2, s_(hand, elbow)))

    s_ = s.vsub
    files = oa_files()
    gun, _ = md3(files, tmp, 'models/weapons2/railgun/railgun.md3')
    shoulder, elbow, hand = joints[-1]
    rest = (unit(s_(elbow, shoulder)), unit(s_(hand, elbow)))
    out_up = (0.2, -0.95, -0.12)
    to_brow = unit(s_(brow, s.vadd(shoulder, tuple(k * sum(x * x for x in s_(elbow, shoulder)) ** 0.5 for k in unit(out_up)))))
    saluting = (out_up, to_brow)
    pointing = ((0.7, -0.7, -0.04), (0.82, -0.55, 0.06))
    bang = ((0.3, -0.75, -0.6), (0.3, -0.12, 0.95))
    keys = [(0, rest), (2, rest), (10, saluting), (14, saluting), (20, pointing), (23, pointing), (28, bang), (31, bang)]

    def at(t):
        f = t * 31
        up, fore = keyed([(k,) + v for k, v in keys], f)
        kick, = keyed([(0, (0,)), (23, (0,)), (27, (1,)), (31, (0.3,))], f)         # she rocks back off the shot
        verts_of = {}
        out = []
        for part in base:
            verts = part['verts']
            if part['part'] == 'upper':
                verts, _ = arm(-1, up, fore, verts)
                verts, grip = arm(1, (-0.05, 0.3, -1.0), (0.4, 0.3, -0.85), verts)       # the gun arm, held low
            if part['part'] != 'lower':
                lean = math.radians(-6 * kick[0])
                c, n = math.cos(lean), math.sin(lean)
                verts = [((v[0] * c + (v[2] - 1.0) * n), v[1], 1.0 - v[0] * n + (v[2] - 1.0) * c) for v in verts]
            out.append(dict(part, verts=verts))
        low = turned(42, 24, 0)                      # muzzle down and off to her side
        held = lambda v: s.vadd(grip, s.qrot(low, tuple(c * size * 0.62 for c in v)))
        return out + moved(gun, held)
    return at


def orbit(look, angle, away, lift=0.0):
    """a camera that far from look, so many degrees round from straight ahead (towards screen right)"""
    a = math.radians(angle)
    return (look[0] + away * math.cos(a), look[1] + away * math.sin(a), look[2] + lift)


def major_shot(tmp, frames):
    pose = salute(tmp)
    out = []
    for f in range(frames):
        t = f / (frames - 1)
        near = ease(t / 0.6)
        look = mix((0.0, 0.0, 0.95), (0.1, -0.05, 1.3), near)
        out.append({'surfaces': pose(t), 'look': look, 'cam': orbit(look, 40 - 58 * ease(t), 3.8 - 1.45 * near, 0.25 - 0.2 * near)})
    return out


def rotted(tmp, part_tex, seed):
    """a copy of a skin, rusted through and splashed with blood"""
    path = '%s_rot%d.png' % (part_tex[:-4], seed)
    if not os.path.exists(path):
        rng = random.Random(seed)
        im = demo_decay.weather(Image.open(part_tex), seed, False)
        im = Image.blend(Image.open(part_tex).convert('RGB').resize(im.size), im, 0.8)
        d = ImageDraw.Draw(im)
        for _ in range(14):
            x, y, r = rng.randrange(256), rng.randrange(256), rng.randint(5, 17)
            d.ellipse((x - r, y - r, x + r, y + r), fill=(96, 6, 4))
            d.line((x, y, x + rng.randint(-5, 5), y + rng.randint(12, 60)), fill=(80, 4, 3), width=rng.randint(2, 5))
        im.save(path)
    return path


def posed(parts, where, yaw=0.0, pitch=0.0, roll=0.0):
    """a set of surfaces, turned about its own middle and set down at where"""
    every = [v for x in parts for v in x['verts']]
    middle = [(min(v[i] for v in every) + max(v[i] for v in every)) / 2 for i in range(3)]
    q = turned(yaw, pitch, roll)
    return moved(parts, lambda v: s.vadd(where, s.qrot(q, s.vsub(v, middle))))


def pool(x, y, z, r, seed):
    """a flat, ragged puddle of blood"""
    rng = random.Random(seed)
    rim = [(x + r * rng.uniform(0.5, 1.3) * math.cos(i * math.tau / 14), y + r * rng.uniform(0.5, 1.3) * math.sin(i * math.tau / 14), z)
           for i in range(14)]
    return {'blood': True, 'verts': [(x, y, z)] + rim, 'tris': [(0, 1 + i, 1 + (i + 1) % 14) for i in range(14)]}


def corpse(tmp):
    """a dead Slammer (the sergei model in blue), dim and bloodied enough to pass for a zombie, hung by the feet
    with both arms dangling straight down"""
    # frame 15 of his death has both arms flung clear of him, so they are easy to take hold of; legs from the end
    lain = fighter('sergei', tmp, 15, legs=27, skin='blue')
    every = lambda parts, name: [v for x in parts if x['part'] == name for v in x['verts']]
    centre = lambda parts, name: tuple(sum(v[i] for v in every(parts, name)) / len(every(parts, name)) for i in range(3))
    q = turn_to(s.vsub(centre(lain, 'head'), centre(lain, 'lower')), (0.0, 0.0, 1.0))         # stood upright, facing us
    front = s.qrot(q, (1.0, 0.0, 0.0))
    q = s.qmul(turned(-math.degrees(math.atan2(front[1], front[0]))), q)
    lain = stand([moved(lain, lambda v: s.qrot(q, v))], 1.45)[0]
    upper = [v for x in lain if x['part'] == 'upper' for v in x['verts']]
    mid = lambda pts: tuple(sum(p[i] for p in pts) / len(pts) for i in range(3))
    head = mid([v for x in lain if x['part'] == 'head' for v in x['verts']])
    height = head[2] - 0.2
    arms = {}
    for side in (-1, 1):
        arm = [v for v in upper if (v[1] - head[1]) * side > 0.17]
        shoulder = (head[0], head[1] + side * 0.16, height)
        far = lambda v: math.dist(v, shoulder)
        reach_of = max(map(far, arm))
        hand = mid([v for v in arm if far(v) > reach_of * 0.9])
        elbow = mid([v for v in arm if abs(far(v) - reach_of * 0.5) < reach_of * 0.08])
        arms[side] = (shoulder, elbow, hand, (0.0, side * 0.1, 1.0))           # "up" now is down once he is hung

    def off(v, a, b):
        ab, av = s.vsub(b, a), s.vsub(v, a)
        k = max(0.0, min(1.0, sum(x * y for x, y in zip(ab, av)) / sum(x * x for x in ab)))
        return math.dist(av, tuple(x * k for x in ab))

    def dangle(v):
        side = 1 if v[1] > head[1] else -1
        out = (v[1] - head[1]) * side
        if out <= 0.14 or v[2] < height - 0.45:
            return v
        shoulder, elbow, hand, up = arms[side]
        q1 = turn_to(s.vsub(elbow, shoulder), up)
        bent = s.vadd(shoulder, s.qrot(q1, s.vsub(elbow, shoulder)))
        if off(v, elbow, hand) < off(v, shoulder, elbow):
            new = s.vadd(bent, s.qrot(turn_to(s.vsub(hand, elbow), up), s.vsub(v, elbow)))
        else:
            new = s.vadd(shoulder, s.qrot(q1, s.vsub(v, shoulder)))
        return mix(v, new, min(1.0, (out - 0.14) / 0.05))
    flip = turned(0, 0, 180)                                                # strung up by the feet
    man = moved([dict(x, verts=[dangle(v) for v in x['verts']]) if x['part'] == 'upper' else x for x in lain],
                lambda v: s.qrot(flip, v))
    out, rng = [], random.Random(21)
    for part in man:
        path = part['tex'][:-4] + '_corpse.png'
        if not os.path.exists(path):
            skin = Image.open(part['tex']).convert('RGB')
            im = Image.blend(skin, skin.convert('L').convert('RGB'), 0.3).point(lambda v: int(v * 0.6))
            d = ImageDraw.Draw(im)
            w = im.width
            for _ in range(12):
                x, y, r = rng.randrange(w), rng.randrange(im.height), rng.randint(w // 50, w // 16)
                d.ellipse((x - r, y - r, x + r, y + r), fill=(90, 8, 6))
                d.line((x, y, x + rng.randint(-4, 4), y + rng.randint(w // 16, w // 4)), fill=(72, 5, 4), width=max(2, w // 80))
            im.save(path)
        out.append(dict(part, tex=path))
    return out


def gore(tmp, files):
    """what hangs about Krusade's pit: husks on chains, skulls and worse on stakes, heaps and blood"""
    hung = corpse(tmp)
    bit = {}
    for name in ('skull', 'abdomen', 'arm', 'leg', 'fist', 'chest'):
        if 'models/gibs/%s.md3' % name in files:
            raw, _ = md3(files, tmp, 'models/gibs/%s.md3' % name, 'models/gibs/genericgibmeat.tga')
            bit[name] = moved(raw, lambda v: tuple(c * 0.03 for c in v))
    out, rng = [], random.Random(13)
    for x, y, z, yaw in ((-1.9, -1.65, 1.35, 25), (-2.1, 1.7, 1.55, -30), (-2.6, -0.85, 1.95, 8)):      # on hooks, on chains
        out += posed(hung, (x, y, z), yaw, rng.uniform(-5, 5), rng.uniform(-7, 7))
        top = z + 0.5
        out.append({'shadow': True, 'verts': [(x, y - 0.014, top), (x, y + 0.014, top), (x, y + 0.014, 3.6), (x, y - 0.014, 3.6)],
                    'tris': [(0, 1, 2), (0, 2, 3)]})
        out.append(pool(x + 0.15, y, -0.27, 0.38, int(10 * z)))
    for x, y, h, what in ((-1.25, -1.45, 0.95, 'skull'), (-1.6, -1.05, 1.3, 'abdomen'), (-1.3, 1.4, 0.85, 'skull'),
                          (-1.7, 1.05, 1.2, 'skull'), (-0.5, -1.85, 0.7, 'arm'), (-0.4, 1.9, 0.75, 'leg'), (-2.3, 0.6, 1.5, 'skull')):
        ring = [(x + 0.035 * math.cos(i * math.tau / 6), y + 0.035 * math.sin(i * math.tau / 6)) for i in range(6)]
        out.append({'shadow': True, 'verts': [(a, b, -0.3) for a, b in ring] + [(x, y, h + 0.12)],
                    'tris': [(i, (i + 1) % 6, 6) for i in range(6)]})
        if what in bit:
            out += posed(bit[what], (x, y, h), rng.uniform(-40, 40), rng.uniform(-25, 25), rng.uniform(-30, 30))
        out.append(pool(x, y, -0.268, 0.2, int(100 * h)))
    for cx, cy in ((-1.15, -0.95), (-1.05, 1.0), (-0.1, -1.55), (-1.75, 0.0)):                        # heaps
        for i, name in enumerate(rng.sample(sorted(bit), min(4, len(bit)))):
            out += posed(bit[name], (cx + rng.uniform(-0.25, 0.25), cy + rng.uniform(-0.25, 0.25), -0.18 + 0.05 * i),
                         rng.uniform(0, 360), rng.uniform(-60, 60), rng.uniform(-60, 60))
        out.append(pool(cx, cy, -0.266, 0.42, int(1000 + cy * 10 + cx)))
    return out


def krusade_shot(tmp, frames):
    rig = s.Rig(s.BUILDS[1][2])
    tex = {}
    for mesh, part in ((0, 'lower'), (1, 'upper')):
        tex[mesh] = os.path.join(tmp, 'krusade_%s.png' % part).replace(os.sep, '/')
        Image.open('work/krusade_assets/models/players/krusade/t/%s.tga' % part).convert('RGB').save(tex[mesh])
    files = oa_files()
    gun, _ = md3(files, tmp, 'models/weapons/nailgun/nailgun.md3' if 'models/weapons/nailgun/nailgun.md3' in files
                 else 'models/weapons2/nailgun/nailgun.md3')
    spine = rig.names.index('Spine1')
    upright = cutthroat(rig, 0.0)[spine][1]
    slung = turned(0, -62, 0)                       # barrel up over his left shoulder
    slung = s.qmul(turned(0, 0, -28), slung)

    def armed(t):
        pose = cutthroat(rig, t)
        at, rot = pose[spine]
        q = s.qmul(rot, (upright[0],) + tuple(-k for k in upright[1:]))     # how the chest has turned since
        on_back = lambda v: s.vadd(at, s.qrot(q, s.vadd((-1.1, 1.25, 1.85), s.qrot(slung, tuple(c * 0.18 for c in v)))))
        return skinned(rig, tex, pose) + moved(gun, on_back)
    shots = stand([armed(f / (frames - 1)) for f in range(frames)], 2.05)
    horrors = gore(tmp, files)
    out = []
    for f, surfaces in enumerate(shots):
        t = f / (frames - 1)
        round_it, close = ease(t / 0.85), ease((t - 0.83) / 0.17)     # circles him low, then lunges at the face
        look = mix(mix((0.0, 0.0, 0.95), (0.0, -0.05, 1.18), round_it), (0.1, 0.0, 1.6), close)
        away = 4.0 - 1.1 * round_it - 1.25 * close
        out.append({'surfaces': horrors + surfaces, 'look': look,
                    'cam': orbit(look, -40 + 50 * round_it, away, -0.45 + 0.5 * round_it)})
    return out


def brawl(rig, t):
    """gun held out in the right hand; he leans back from the zombie's swipe, then winds up the left and punches.
    t is 0..1 through the shot"""
    pose = rig.world(rig.anim('idle')[0])
    stance(rig, pose)
    gun, other = hand_way(rig, 'R'), hand_way(rig, 'L')
    reach(rig, pose, 'R', (1.0, -1.25, 4.9), (-0.3, -1.0, -0.4), gun, (1.0, 0.1, -0.1))
    guard = ((0.8, 1.3, 5.0), (-0.2, 1.0, -0.6))
    wound = ((-1.1, 2.3, 5.7), (-1.0, 1.0, 0.1))
    punch = ((2.3, 0.5, 6.1), (0.0, 1.0, -0.3))
    target, pole = keyed([(0.0,) + guard, (0.36,) + guard, (LANDS - 0.085,) + wound, (LANDS,) + punch, (LANDS + 0.1,) + punch,
                          (0.82,) + guard, (1.0,) + guard], t)
    reach(rig, pose, 'L', target, pole, other, (1.0, -0.2, 0.0))
    body, = keyed([(0.0, (0, 0, 0)), (0.2, (0, 0, 0)), (0.3, (10, -21, -4)), (0.38, (12, -23, -5)), (LANDS - 0.085, (28, -7, 0)),
                   (LANDS, (-24, 13, 0)), (LANDS + 0.1, (-20, 10, 0)), (0.83, (0, 3, 0)), (1.0, (0, 0, 0))], t)
    upper_body(rig, pose, body, (-body[0], -body[1] * 0.6 + 6, 0))         # his eyes stay on it
    return pose


def droplet(at, r):
    x, y, z = at
    return {'blood': True, 'verts': [(x+r, y, z), (x-r, y, z), (x, y+r, z), (x, y-r, z), (x, y, z+r*1.6), (x, y, z-r*1.6)],
            'tris': [(a, b, c) for a in (0, 1) for b in (2, 3) for c in (4, 5)]}


def remains(tmp, door):
    """one dead Skelebot slumped in the doorway behind the fight"""
    raw = fighter('skelebot', tmp, 'TORSO_STAND')
    size = 1.05 / (max(v[2] for x in raw for v in x['verts']) - min(v[2] for x in raw for v in x['verts']))
    body = [dict(x, tex=rotted(tmp, x['tex'], 5)) for x in fighter('skelebot', tmp, DEAD, legs=DEAD)]
    body = moved(body, lambda v: tuple(c * size for c in v))
    spot = lambda across, high, deep: tuple(door['at'][i] + door['right'][i] * across + door['back'][i] * deep + (high if i == 2 else 0)
                                            for i in range(3))
    facing = math.degrees(math.atan2(-door['back'][1], -door['back'][0]))
    # lying on its back, shoulders propped on the jamb so it can be seen
    every = [v for x in body for v in x['verts']]
    middle = [(min(v[i] for v in every) + max(v[i] for v in every)) / 2 for i in range(3)]
    q = s.qmul(turned(facing - 90), turned(0, 0, 68))
    where = spot(-0.62, 0.46, 0.15)
    out = moved(body, lambda v: s.vadd(where, s.qrot(q, s.vsub(v, middle))))
    return out + [pool(*spot(-0.45, 0.012, 0.15), 0.34, 4)]


def hero_shot(tmp, frames):
    """-> the surfaces, camera, lights and blood of every frame of the hero's shot"""
    files = oa_files()
    rig = s.Rig(s.BUILDS[0][2])
    tex = {}
    for mesh, part in ((0, 'lower'), (1, 'upper')):
        tex[mesh] = os.path.join(tmp, 'ranger_%s.png' % part).replace(os.sep, '/')
        Image.open('work/ironranger_assets/models/players/ironranger/t/%s.tga' % part).convert('RGB').save(tex[mesh])
    first = skinned(rig, tex, brawl(rig, 0.0))
    low = min(v[2] for part in first for v in part['verts'])
    k = 1.9 / (max(v[2] for part in first for v in part['verts']) - low)
    to_hall = lambda v: (v[0] * k, v[1] * k, (v[2] - low) * k)

    base = 'models/weapons2/machinegun/machinegun'
    gun, tags = md3(files, tmp, base + '.md3')
    barrel, _ = md3(files, tmp, base + '_barrel.md3')
    size = 0.15                                     # robot units for one Quake unit

    hit = round(LANDS * (frames - 1))               # the frame the fist lands
    snap = frames - 13                              # the last ones dive at the face
    landed = brawl(rig, hit / (frames - 1))
    wrist = landed[rig.names.index('HandGoal.L')][0]
    fist = to_hall(s.vadd(wrist, (0.55, -0.1, 0.0)))

    # standing, then the frames of its second attack: a lashing swipe
    swings = (151, 132, 137, 138, 139, 140)
    poses = dict(zip(swings, stand([fighter('oa_zombie', tmp, n, extra=['ep_dist/entityplus/zz_zombie.pk3'])
                                    for n in swings], 1.9)))
    facing = lambda v, c=math.cos(math.radians(196)), n=math.sin(math.radians(196)): (v[0] * c - v[1] * n, v[0] * n + v[1] * c, v[2])
    zombie = moved(poses[151], facing)
    # frame of the shot -> the zombie's pose, and how much further off than where the fist finds it
    swipe = [(0, 151, 0.80), (6, 151, 0.45), (10, 137, 0.20), (14, 137, 0.08), (17, 138, 0.08), (19, 139, 0.14),
             (21, 140, 0.22), (23, 151, 0.22), (hit, 151, 0.0)]

    def lunging(f):
        n = max(i for i, k in enumerate(swipe[:-1]) if k[0] <= f)
        (f0, from_pose, far0), (f1, to_pose, far1) = swipe[n], swipe[n + 1]
        part = min(1.0, (f - f0) / (f1 - f0))
        body = [dict(x, verts=[mix(v, w, part) for v, w in zip(x['verts'], y['verts'])])
                for x, y in zip(poses[from_pose], poses[to_pose])]
        # the animation swipes at chest height, under the frame: swing its right arm up from the shoulder as well,
        # high over its head and down across his visor
        lift, hop = keyed([(0, (0,), (0,)), (7, (0,), (0,)), (10, (88,), (0.2,)), (12, (80,), (0.3,)), (15, (44,), (0.3,)),
                           (18, (-12,), (0.18,)), (22, (0,), (0,)), (47, (0,), (0,))], f)
        raised = math.radians(lift[0])

        def claw(v):
            x, z = v[0] - 0.05, v[2] - 1.36
            weight = min(1.0, max(0.0, x / 0.25)) if v[1] < -0.08 or v[0] > 0.42 else 0.0
            a = raised * weight
            return (0.05 + x * math.cos(a) - z * math.sin(a), v[1], 1.36 + x * math.sin(a) + z * math.cos(a))
        body = [dict(x, verts=[claw(v) for v in x['verts']]) if x['part'] == 'upper' else x for x in body]
        return moved(body, lambda v: facing((v[0], v[1], v[2] + hop[0]))), far0 + (far1 - far0) * part      # it springs up at him
    skull = [v for part in zombie if part['part'] == 'head' for v in part['verts']]
    skull = tuple(sum(v[i] for v in skull) / len(skull) for i in range(3))
    neck = (skull[0], skull[1], skull[2] - 0.16)

    def about(v, pivot, degrees):                   # tip in the plane of the punch; positive falls away from him
        a = math.radians(degrees)
        x, z = v[0] - pivot[0], v[2] - pivot[2]
        return (pivot[0] + x * math.cos(a) + z * math.sin(a), v[1], pivot[2] - x * math.sin(a) + z * math.cos(a))
    lunge = -13.0                                   # leaning in at him
    leaning = about(skull, (0.0, 0.0, 0.0), lunge)
    shift = (fist[0] + 0.14 - leaning[0], fist[1] - leaning[1], fist[2] - leaning[2])

    rng = random.Random(7)
    gibs = []
    for name in ('skull', 'arm', 'abdomen', 'leg', 'fist', 'foot', 'arm', 'fist'):
        parts, _ = md3(files, tmp, 'models/gibs/%s.md3' % name, 'models/gibs/genericgibmeat.tga')
        gibs.append((parts, (rng.uniform(0.2, 2.2), rng.uniform(-1.6, 1.6), rng.uniform(-0.2, 1.8)),
                     rng.uniform(4, 11), rng.uniform(4, 11)))
    spray = [(rng.uniform(-0.3, 2.6), rng.uniform(-1.5, 1.5), rng.uniform(-0.6, 1.8), rng.uniform(0.008, 0.026))
             for _ in range(70)]

    head_at = to_hall(landed[rig.names.index('Head')][0])
    splats = [(0.07, 0.11, 0.050), (0.02, 0.13, 0.024), (0.115, 0.085, 0.018), (-0.10, 0.05, 0.030),
              (-0.085, 0.015, 0.014), (0.05, -0.01, 0.022), (0.052, -0.045, 0.012), (0.05, -0.072, 0.008),
              (-0.03, 0.16, 0.017), (0.15, 0.02, 0.026)]                    # y and z from the head, size

    view = 52.0                                     # the camera stands off his left side, so the punch crosses the frame
    back = (-math.cos(math.radians(view)), -math.sin(math.radians(view)), 0.0)
    right = (-back[1], back[0], 0.0)
    right = (back[1], -back[0], 0.0)
    place = lambda deep, across: (back[0] * deep + right[0] * across, back[1] * deep + right[1] * across, 0.0)
    door = {'at': place(3.4, -0.5), 'right': right, 'back': back}
    fallen = remains(tmp, door)

    out = []
    for f in range(frames):
        t = f / (frames - 1)
        pose = brawl(rig, t)
        hero = [dict(part, hero=True) for part in moved(skinned(rig, tex, pose), to_hall)]
        grip = s.vadd(pose[rig.names.index('HandGoal.R')][0], (0.45, 0.15, 0.05))
        held = lambda v: to_hall(tuple(grip[i] + v[i] * size for i in range(3)))
        spin = f * 1.3 if f < hit else 0.0
        parts = fallen + hero + moved(gun, held)
        parts += moved(barrel, lambda v: held((v[0] + tags['tag_barrel'][0],
                                               v[1] * math.cos(spin) - v[2] * math.sin(spin) + tags['tag_barrel'][1],
                                               v[1] * math.sin(spin) + v[2] * math.cos(spin) + tags['tag_barrel'][2])))

        body, coming = lunging(f)                                           # it closes in and swipes, then is thrown
        thrown = ease((f - hit) / 9.0)
        for part in body:
            verts = part['verts']
            if part['part'] == 'head':
                verts = [about(v, neck, 62 * ease((f - hit + 1) / 3.0)) for v in verts]
            verts = [about(v, (0.0, 0.0, 0.0), lunge + 46 * thrown) for v in verts]
            parts.append(dict(part, verts=[(v[0] + shift[0] + coming + 0.8 * thrown, v[1] + shift[1],
                                            v[2] + shift[2]) for v in verts]))
        since = (f - hit) / 30.0
        if f >= hit:
            for gib, speed, ra, rb in gibs:
                centre = (fist[0] + 0.2 + speed[0] * since, fist[1] + speed[1] * since,
                          fist[2] + speed[2] * since - 2.6 * since * since)
                a, b = ra * since, rb * since

                def tumble(v):
                    x, y, z = (c * 0.026 for c in v)
                    x, y = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
                    y, z = y * math.cos(b) - z * math.sin(b), y * math.sin(b) + z * math.cos(b)
                    return (centre[0] + x, centre[1] + y, centre[2] + z)
                parts += moved(gib, tumble)
            for vx, vy, vz, r in spray:
                parts.append(droplet((fist[0] + 0.1 + vx * since, fist[1] + vy * since,
                                      fist[2] + vz * since - 2.0 * since * since), r))
        tip = held(tags['tag_flash'])
        firing = f < int(0.2 * frames) and f % 3 != 2
        if firing:
            ring = [((0.035 if i % 2 else 0.10 + 0.05 * ((f + i) % 3)), f * 0.9 + i * math.pi / 6) for i in range(12)]
            verts = [(tip[0] + 0.04, tip[1] + r * math.cos(a), tip[2] + r * math.sin(a)) for r, a in ring]
            verts.append((tip[0] + 0.16, tip[1], tip[2]))
            parts.append({'glow': (1.0, 0.62, 0.15), 'verts': verts, 'tris': [(i, (i + 1) % 12, 12) for i in range(12)]})

        push = ease(f / hit)
        near = ease((f - snap) / 7.0)               # fast, then it settles and creeps
        creep = max(0.0, (f - snap - 7) / 5.0)
        jolt = (0.0, 0.09, 0.05, -0.04, 0.02)[f - hit + 1] if 0 <= f - hit + 1 < 5 else 0.0
        head = to_hall(pose[rig.names.index('Head')][0])
        look = mix((0.62, 0.12, 1.40), (head[0] + 0.1, head[1], head[2] + 0.02), near)
        look = (look[0], look[1], look[2] + jolt)
        away = 2.3 - 0.3 * push - 0.75 * near - 0.08 * creep
        flash = tip if firing else (fist[0], fist[1] - 0.2, fist[2] + 0.2)
        out.append({'surfaces': parts, 'door': door, 'look': look,
                    'cam': orbit(look, view - 36 * near, away, 0.18 * (1 - near)),
                    'flash': 1.0 if firing or f in (hit, hit + 1) else 0.0,
                    'muzzle': (flash[0] + 0.15, flash[1] - 0.15, flash[2] + 0.1),
                    'splats': [[head_at[1] + y, head_at[2] + z - 0.085, r * min(1.0, (f - hit) / 3.0)] for y, z, r in splats]
                    if f > hit else []})
    return out


def stand(shots, height):
    """scale a fighter to the given height, with the feet of the first pose on the pedestal"""
    first = [v for part in shots[0] for v in part['verts']]
    low, high = min(v[2] for v in first), max(v[2] for v in first)
    feet = [v for v in first if v[2] < low + (high - low) * 0.04]
    cx, cy = (sum(v[k] for v in feet) / len(feet) for k in (0, 1))
    k = height / (high - low)
    return [[dict(part, verts=[((v[0] - cx) * k, (v[1] - cy) * k, (v[2] - low) * k) for v in part['verts']])
             for part in surfaces] for surfaces in shots]


def render(tmp, theme, shots, first):
    """Blender draws the shots as intro frames first, first+1, ...  A shot is its surfaces, or a dict of more"""
    shots = [shot if isinstance(shot, dict) else {'surfaces': shot} for shot in shots]
    job = {'theme': theme, 'frames': [
        dict(shot, zoom=i / max(1, len(shots) - 1),
             out=os.path.join(tmp, 'f%04d.png' % (first + i)).replace(os.sep, '/')) for i, shot in enumerate(shots)]}
    path = os.path.join(tmp, theme + '.json')
    json.dump(job, open(path, 'w'))
    subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '-P', 'tools/blender_still.py', '--', path],
                   check=True, stdout=subprocess.DEVNULL)


def sound(data, seconds):
    """the intro's own sound, with its closing hit held in a big hall and left to die away.
    (On its own it is gone a second after the hit, with a click at the very end.)"""
    step = [v * v if v < 128 else -(v - 128) ** 2 for v in range(256)]
    out, at = [], 8
    while at + 8 <= len(data):
        ident, size, arg = struct.unpack_from('<HIH', data, at)
        if ident == 0x1021:
            last = [((arg & 0xff00) ^ 0x8000) - 0x8000, (((arg & 0xff) << 8) ^ 0x8000) - 0x8000]
            for i, b in enumerate(data[at + 8:at + 8 + size]):
                last[i & 1] = max(-32768, min(32767, last[i & 1] + step[b]))
                out.append(last[i & 1])
        at += 8 + size
    rate = 22050
    total = int(seconds * rate) * 2
    start, feed_end = int(6.7 * rate) * 2, int(8.0 * rate) * 2
    wet = [0.0] * total
    for d in (0.0297, 0.0371, 0.0411, 0.0437, 0.0533, 0.0613):               # a hall of combs, left and right alike
        n = int(d * rate) * 2
        gain, line, low = 10 ** (-3 * d / 9.0), [0.0] * total, [0.0, 0.0]
        for i in range(start, total):
            old = line[i - n] if i - n >= start else 0.0
            low[i & 1] += 0.55 * (old - low[i & 1])
            line[i] = (out[i] if i < feed_end else 0) + gain * low[i & 1]
            wet[i] += old
    for d in (0.0053, 0.0017):                                               # and two all-passes to smear them
        n, line = int(d * rate) * 2, [0.0] * total
        for i in range(start, total):
            old = line[i - n] if i - n >= start else 0.0
            line[i] = wet[i] + 0.6 * old
            wet[i] = old - 0.6 * line[i]
    # the hall's own dying away is uneven and quick, so its loudness is set by hand: halving every second
    step_len = rate // 10 * 2
    level = [(sum(v * v for v in wet[i:i + step_len]) / step_len) ** 0.5 for i in range(0, total, step_len)]
    start_level = (sum(v * v for v in out[int(7.0 * rate) * 2:int(7.4 * rate) * 2]) / (0.4 * rate * 2)) ** 0.5
    gains = [start_level * 0.5 ** max(0.0, n / 10 + 0.05 - 7.6) / max(v, 1.0) for n, v in enumerate(level)]
    mixed = array.array('h')
    for i in range(total):
        t = i // 2 / rate
        over = min(1.0, max(0.0, (t - 7.3) / 0.4))                           # the song hands over to the hall
        v = out[i] * (1 - over) if over < 1 else 0
        if over:
            at = max(0.0, t * 10 - 0.5)                                      # glide between the tenth-second gains
            n = min(int(at), len(gains) - 2)
            v += wet[i] * over * (gains[n] + (gains[n + 1] - gains[n]) * min(1.0, at - n))
        v *= min(1.0, max(0.0, (seconds - 0.3 - t) / 1.8))
        mixed.append(max(-32768, min(32767, int(v))))
    return mixed


def beat(pcm):
    """the length, in 30ths of a second, of the stretch about a second long that the music best repeats after"""
    mono = [abs(pcm[i]) + abs(pcm[i + 1]) for i in range(0, len(pcm) - 1, 2)]
    env = [sum(mono[i:i + 147]) for i in range(0, len(mono) - 147, 147)]            # 150 a second
    a, b = int(1.5 * 150), int(5.5 * 150)
    mean = sum(env[a:b]) / (b - a)
    like = lambda lag: sum((env[i] - mean) * (env[i - lag] - mean) for i in range(a, b))
    return max(range(26, 37), key=lambda n: like(n * 5))


def longer(pcm, at, n):
    """pcm (stereo, 22050) with the n 30ths of a second before 'at' seconds played a second time"""
    at, size, blend = int(at * 22050) * 2, n * 735 * 2, 441 * 2
    out = array.array('h', pcm[:at])
    again = array.array('h', pcm[at - size:])
    for i in range(blend):                                  # a short crossfade over the join
        k = i / blend
        again[i] = int(pcm[at + i] * (1 - k) + again[i] * k)
    return out + again


def pack(video, pcm, out):
    """the pictures of an ffmpeg RoQ with pcm (stereo, 22050) laid in the way the game expects, as in the original:
    8 frames of sound ahead of the first picture, then one more frame's worth before each of the others.
    (ffmpeg puts a picture first, and the game then drops most of the first seconds.)"""
    data, at, head, frames, group = open(video, 'rb').read(), 8, [], [], b''
    while at + 8 <= len(data):
        ident, size = struct.unpack_from('<HI', data, at)
        chunk = data[at:at + 8 + size]
        at += 8 + size
        if ident == 0x1001:
            head.append(chunk)
        elif ident in (0x1002, 0x1011):
            group += chunk
            if ident == 0x1011:
                frames.append(group)
                group = b''
    last, per, done = [0, 0], 735 * 2, 0

    def audio(count):
        nonlocal done
        for c in (0, 1):
            last[c] = ((last[c] & 0xff00) ^ 0x8000) - 0x8000       # a chunk only carries the high bytes over
        arg = (last[0] & 0xff00) | ((last[1] >> 8) & 0xff)
        codes = bytearray()
        for i in range(done, done + count):
            diff = (pcm[i] if i < len(pcm) else 0) - last[i & 1]
            sign = -1 if diff < 0 else 1
            code = min(127, int(abs(diff) ** 0.5 + 0.5))
            while not -32768 <= last[i & 1] + sign * code * code <= 32767:
                code -= 1
            last[i & 1] += sign * code * code
            codes.append(code | (128 if sign < 0 and code else 0))
        done += count
        return struct.pack('<HIH', 0x1021, len(codes), arg) + codes

    with open(out, 'wb') as f:
        f.write(data[:8] + b''.join(head) + audio(8 * per))
        for n, frame in enumerate(frames):
            f.write((audio(per) if n else b'') + frame)


def fighter(name, tmp, torso, facing=0.0, extra=(), legs=None, skin='default'):
    """surfaces of an OpenArena fighter: legs, torso (at pose torso) and head put together on their tags"""
    files = {}
    for pack in sorted(glob.glob(OA + '*.pk3'), key=str.upper) + list(extra):
        z = zipfile.ZipFile(pack)
        for n in z.namelist():
            files[n.lower()] = (z, n)
    read = lambda n: files[n.lower()][0].read(files[n.lower()][1])
    base = 'models/players/%s/' % name
    # animation.cfg lines in the game's order: TORSO_STAND is the 12th, LEGS_WALKCR the 14th, LEGS_IDLE the 23rd;
    # leg frames are numbered as if the torso-only ones came first
    cfg = [int(l.split()[0]) for l in read(base + 'animation.cfg').decode('latin-1').splitlines() if l.strip()[:1].isdigit()]
    poses = {'TORSO_STAND2': cfg[12], 'TORSO_GESTURE': cfg[6], 'TORSO_ATTACK': cfg[7], 'TORSO_DROP': cfg[9], 'TORSO_STAND': cfg[11]}
    frames = {'lower': cfg[22] - (cfg[13] - cfg[6]) if legs is None else legs, 'upper': poses.get(torso, torso), 'head': 0}
    surfaces, place, images = [], ((0, 0, 0), ((1, 0, 0), (0, 1, 0), (0, 0, 1))), {}

    def move(at, p):
        origin, axis = at
        return tuple(origin[k] + sum(p[i] * axis[i][k] for i in range(3)) for k in range(3))

    for part, tag in (('lower', 'tag_torso'), ('upper', 'tag_head'), ('head', None)):
        md3 = read(base + part + '.md3')
        wears = dict(l.strip().lower().split(',', 1) for l in read(base + part + '_%s.skin' % skin).decode('latin-1').splitlines()
                    if ',' in l)
        frame = frames[part]
        nframes, ntags, nsurf = struct.unpack_from('<3i', md3, 76)
        otags, osurf = struct.unpack_from('<2i', md3, 96)
        o = osurf
        for _ in range(nsurf):
            surface = md3[o + 4:o + 68].split(b'\0')[0].decode().lower()
            _, _, nv, nt, ot, _, ost, ov, oend = struct.unpack_from('<9i', md3, o + 72)
            path = wears.get(surface, '').strip()
            stem = os.path.splitext(path)[0]
            found = next((stem + e for e in ('.tga', '.jpg', '.png') if stem + e in files), None)
            found = found or (shader_image(files, stem) if stem else None)          # some skins name a shader
            if found:
                if found not in images:
                    images[found] = os.path.join(tmp, '%s_%d.png' % (name, len(images))).replace(os.sep, '/')
                    Image.open(io.BytesIO(read(found))).convert('RGB').save(images[found])
                surfaces.append({
                    'part': part,
                    'tex': images[found],
                    'verts': [move(place, [c / 64 for c in struct.unpack_from('<3h', md3, o + ov + (frame * nv + i) * 8)])
                              for i in range(nv)],
                    'uv': [struct.unpack_from('<2f', md3, o + ost + 8 * i) for i in range(nv)],
                    'tris': [struct.unpack_from('<3i', md3, o + ot + 12 * t) for t in range(nt)]})
            o += oend
        for k in range(ntags if tag else 0):
            at = otags + (frame * ntags + k) * 112
            if md3[at:at + 64].split(b'\0')[0].decode().lower() == tag:
                v = struct.unpack_from('<12f', md3, at + 64)
                axis = [move((( 0, 0, 0), place[1]), unit(v[3 + 3 * i:6 + 3 * i])) for i in range(3)]      # as the game does
                place = (move(place, v[:3]), axis)
                break
    a = math.radians(facing)
    for part in surfaces:
        part['verts'] = [(v[0] * math.cos(a) - v[1] * math.sin(a), v[0] * math.sin(a) + v[1] * math.cos(a), v[2])
                         for v in part['verts']]
    return surfaces


if __name__ == '__main__':
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, 'original.roq')
        data = zipfile.ZipFile(PACK).read('video/intro.roq')
        open(src, 'wb').write(data)
        subprocess.run([FFMPEG, '-v', 'quiet', '-i', src, os.path.join(tmp, 'f%04d.png')])
        frame = lambda i: os.path.join(tmp, 'f%04d.png' % i)
        count = len(glob.glob(os.path.join(tmp, 'f*.png')))
        assert count == 298, 'not the intro this was cut for: %d frames' % count
        logo = Image.open(frame(LOGO)).convert('RGB')
        logo.paste((0, 0, 0), (0, LETTERS_TOP, 512, 256))
        for i in range(LOGO, END + 1):          # hold the logo while the sound rings out, then fade
            Image.blend(logo, Image.new('RGB', logo.size), max(0.0, (i - FADE) / (END - FADE))).save(frame(i))

        opening = [os.path.join(tmp, 'o%04d.png' % i) for i in range(1, FLYOVER + 1)]
        for i, path in enumerate(opening):              # kept before the hero's frames are drawn over them
            shutil.copy(frame(i + 1), path)
        # the music goes round one more time (a second or so), which the flyover and a slower salute share out
        pcm = sound(data, END / 30)
        extra = beat(pcm)
        slower = extra - (FLYOVER - HERO[0] + 1)
        assert slower >= 0

        first, last = HERO
        render(tmp, 'arena', hero_shot(tmp, last - first + 1), first)

        first, last = MAJOR
        render(tmp, 'green', major_shot(tmp, last - first + 1 + slower), 1001)

        first, last = KRUSADE
        render(tmp, 'red', krusade_shot(tmp, last - first + 1), first)

        order = opening + [frame(i) for i in range(HERO[0], MAJOR[0])] + \
            [frame(i) for i in range(1001, 1001 + MAJOR[1] - MAJOR[0] + 1 + slower)] + [frame(i) for i in range(MAJOR[1] + 1, END + 1)]
        pcm = longer(pcm, 85 / 30, extra)
        final = os.path.join(tmp, 'final')
        os.makedirs(final)
        for n, path in enumerate(order):
            shutil.copy(path, os.path.join(final, 'f%04d.png' % (n + 1)))
        assert len(order) == END + extra
        pictures = os.path.join(final, 'f%04d.png')
        silent = os.path.join(tmp, 'pictures.roq')
        subprocess.run([FFMPEG, '-v', 'error', '-y', '-framerate', '30', '-i', pictures,
                        '-c:v', 'roqvideo', '-f', 'roq', silent], check=True)
        pack(silent, pcm, OUT)
        wav = os.path.join(tmp, 'sound.wav')                  # and a copy to show people, 4:3 as the game shows it
        with wave.open(wav, 'wb') as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(22050); w.writeframes(pcm.tobytes())
        subprocess.run([FFMPEG, '-v', 'error', '-y', '-framerate', '30', '-i', pictures, '-i', wav,
                        '-vf', 'scale=960:720:flags=lanczos,setsar=1', '-c:v', 'libx264', '-crf', '17', '-pix_fmt', 'yuv420p',
                        '-c:a', 'aac', '-b:a', '160k', '-shortest', SHARE], check=True)
        print('%d more frames, %.1f s in all; %s' % (extra, len(order) / 30, SHARE))
    print('wrote', OUT, os.path.getsize(OUT))
