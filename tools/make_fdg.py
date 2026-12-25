"""Noyun's arena models (ep_assets/arena_models: rigged GLBs and single-pose MD3s) turned into playable Quake III /
OpenArena player models: the animations are posed here, from the rig, piece by piece.
   freedoomguy      default, red, blue, phobos          (grunts: Freedoom's, BSD, from dl_freedoom/)
   libreranger      default, red, blue                  (LibreQuake's player, BSD; see its licence in the pack)
   rangeropen       default, red, blue (the zombies)
   wrack            default
   python -I tools/make_fdg.py          -> work/fdg/zz_freedoomguy.pk3 and work/fdg/zz_libreranger.pk3"""
import glob, io, json, math, os, struct, subprocess, sys, tempfile, wave, zipfile
sys.path.append('C:/Program Files (x86)/Steam/steamapps/common/Blender/5.2/python/lib/site-packages')   # numpy
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lq_anims
import lq_sleeves
from PIL import Image

SRC = 'ep_assets/arena_models/'
WAD = 'dl_freedoom/freedoom-0.13.0/freedoom2.wad'
DEST = 'models/players/freedoomguy/'
# model -> (where its meshes are, the rig's GLB, {skin: (source folder, source skin)})
MODELS = {
    'freedoomguy': ('fdg_custom', 'FreedoomGuy_Default', {'default': ('fdg_custom', 'default'), 'red': ('fdg_custom', 'red'),
                                                          'blue': ('fdg_custom', 'blue'), 'phobos': ('fdg_phobos', 'default')}),
    'libreranger': ('libreranger_custom', 'LibreRanger_Default', {'default': ('libreranger_custom', 'default'),
                                                                  'red': ('libreranger_custom', 'red'), 'blue': ('libreranger_custom', 'blue')}),
    'rangeropen': ('libreranger_open', 'LibreRanger_Open', {s: ('libreranger_open', s) for s in ('default', 'red', 'blue')}),
    'wrack': ('libreranger_wrack', 'LibreRanger_Wrack', {'default': ('libreranger_wrack', 'default')}),
}
PARTS = ('lower', 'upper', 'head')


# ---- reading --------------------------------------------------------------------------------------
def md3(folder, part):
    d = open(SRC + 'models/players/%s/%s.md3' % (folder, part), 'rb').read()
    nf, nt, ns = struct.unpack_from('<3i', d, 76)
    _, otags, o = struct.unpack_from('<3i', d, 92)
    tags = {d[otags + i * 112:otags + i * 112 + 64].split(b'\0')[0].decode(): np.array(struct.unpack_from('<3f', d, otags + i * 112 + 64))
            for i in range(nt)}
    surfaces = []
    for _ in range(ns):
        name = d[o + 4:o + 68].split(b'\0')[0].decode()
        _, _, nv, ntri, ot, _, ost, ov, end = struct.unpack_from('<9i', d, o + 72)
        raw = [struct.unpack_from('<3hH', d, o + ov + 8 * i) for i in range(nv)]
        lat = np.array([(r[3] >> 8) * math.tau / 255 for r in raw]); lng = np.array([(r[3] & 255) * math.tau / 255 for r in raw])
        surfaces.append({'name': name, 'pos': np.array([r[:3] for r in raw]) / 64.0,
                         'normal': np.stack([np.cos(lat) * np.sin(lng), np.sin(lat) * np.sin(lng), np.cos(lng)], 1),
                         'uv': d[o + ost:o + ost + 8 * nv], 'tris': d[o + ot:o + ot + 12 * ntri]})
        o += end
    return tags, surfaces


def rig(glb):
    """-> {bone: rest position}, {mesh: (vertex positions, bone of each)} in the game's axes"""
    d = open(SRC + 'GLB/%s.glb' % glb, 'rb').read()
    n = struct.unpack_from('<I', d, 12)[0]
    j = json.loads(d[20:20 + n]); blob = d[28 + n:]
    nodes = j['nodes']
    game = lambda p: np.array([p[2], p[0], p[1] - 24.0])                  # glTF is y up, facing +z

    def quat(q):
        x, y, z, w = q
        return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                         [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                         [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    world = {}

    def walk(i, r, t):
        node = nodes[i]
        t = t + r @ np.array(node.get('translation', (0, 0, 0)))
        r = r @ quat(node.get('rotation', (0, 0, 0, 1)))
        world[i] = game(t)
        for c in node.get('children', ()):
            walk(c, r, t)
    children = {c for x in nodes for c in x.get('children', ())}
    for i in range(len(nodes)):
        if i not in children:
            walk(i, np.eye(3), np.zeros(3))
    joints = j['skins'][0]['joints']

    def accessor(i):
        a = j['accessors'][i]; v = j['bufferViews'][a['bufferView']]
        kind = {5126: np.float32, 5123: np.uint16, 5121: np.uint8, 5125: np.uint32}[a['componentType']]
        k = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
        at = v.get('byteOffset', 0) + a.get('byteOffset', 0)
        step = v.get('byteStride', k * kind().itemsize)
        return np.array([np.frombuffer(blob, kind, k, at + step * e) for e in range(a['count'])])
    meshes = {}
    for m in j['meshes']:
        p = m['primitives'][0]['attributes']
        pos = np.array([game(v) for v in accessor(p['POSITION'])])
        which = accessor(p['JOINTS_0']); weight = accessor(p['WEIGHTS_0'])
        bone = [nodes[joints[w[np.argmax(q)]]]['name'] for w, q in zip(which, weight)]
        meshes[m['name'].split('_')[0]] = (pos, bone)       # head_open and head_wrack are heads
    bones = {nodes[i]['name']: world[i] for i in joints}
    return bones, meshes


# the game cuts "_x" off the end of a surface name (its detail-level suffix), so "arm_l" would lose its skin
game_name = lambda name: name.replace('_l', 'left').replace('_r', 'right')


# ---- posing ---------------------------------------------------------------------------------------
def rot(axis, deg):
    """x: roll, y: pitch (+ tips the head forward), z: yaw (+ turns left)"""
    a = math.radians(deg); c, s = math.cos(a), math.sin(a)
    return {'x': np.array([[1, 0, 0], [0, c, -s], [0, s, c]]), 'y': np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]),
            'z': np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])}[axis]


unit = lambda v: v / (np.linalg.norm(v) or 1)


def align(a, b):
    """the shortest turn taking direction a to direction b"""
    a, b = unit(a), unit(b)
    v = np.cross(a, b); c = float(a @ b)
    if c < -.999:
        return rot('y', 180)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k / (1 + c)


def reach(root, target, a, b, pole):
    """two bones of lengths a, b from root toward target, the joint bent toward pole -> (joint, end)"""
    d = target - root
    n = max(abs(a - b) + .01, min(a + b - .01, np.linalg.norm(d)))
    d = unit(d)
    along = (a * a - b * b + n * n) / (2 * n)
    side = unit(pole - d * (pole @ d))
    return root + d * along + side * math.sqrt(max(0, a * a - along * along)), root + d * n


class Body:
    def __init__(self, folder, glb):
        self.bones, meshes = rig(glb)
        self.parts = {p: md3(folder, p) for p in PARTS}
        torso = self.parts['lower'][0]['tag_torso']
        head = torso + self.parts['upper'][0]['tag_head']
        self.origin = {'lower': np.zeros(3), 'upper': torso, 'head': head}
        self.bone_of = {}
        for part, (_, surfaces) in self.parts.items():
            pos, bone = meshes[part]
            for s in surfaces:
                near = [np.argmin(((pos - (v + self.origin[part])) ** 2).sum(1)) for v in s['pos']]
                off = max(np.linalg.norm(pos[i] - (v + self.origin[part])) for i, v in zip(near, s['pos']))
                assert off < .2, (part, s['name'], off)
                self.bone_of[part, s['name']] = [bone[i] for i in near]
        b = self.bones
        side = lambda y: 'L' if b['arm.L'][1] * y > 0 else 'R'
        self.left, self.right = side(1), side(-1)                          # +y is the model's left

    # --- legs: pelvis placement and two feet ---
    def legs(self, drop=0, lean=0, roll=0, shift=(0, 0), feet=None, toe=(0, 0), twist=0):
        """feet: ((x, y, z) of left, right) ankle relative to where it stands at rest"""
        b = self.bones
        pr = rot('z', twist) @ rot('x', roll) @ rot('y', lean)
        hub = b['pelvis'] + np.array([shift[0], shift[1], -drop])
        tf = {'pelvis': (pr, b['pelvis'], hub), 'root': (pr, b['pelvis'], hub)}
        feet = feet or ((0, 0, 0), (0, 0, 0))
        for i, s in enumerate((self.left, self.right)):
            hip = hub + pr @ (b['thigh.' + s] - b['pelvis'])
            knee0, ankle0 = b['shin.' + s], b['foot.' + s]
            target = ankle0 + np.array(feet[i])
            knee, ankle = reach(hip, target, np.linalg.norm(knee0 - b['thigh.' + s]), np.linalg.norm(ankle0 - knee0),
                                pr @ np.array([1.0, 0, 0]))
            tf['thigh.' + s] = (align(knee0 - b['thigh.' + s], knee - hip), b['thigh.' + s], hip)
            tf['shin.' + s] = (align(ankle0 - knee0, ankle - knee), knee0, knee)
            tf['foot.' + s] = (rot('y', toe[i]), ankle0, ankle)
        torso = self.origin['upper']
        return tf, (hub + pr @ (torso - b['pelvis']), pr)

    def loose_legs(self, lean, hub, thighs, knees, roll=0, twist=0):
        """for falling and lying: each leg by its angles, carried by the pelvis"""
        b = self.bones
        pr = rot('z', twist) @ rot('x', roll) @ rot('y', lean)
        tf = {'pelvis': (pr, b['pelvis'], hub), 'root': (pr, b['pelvis'], hub)}
        for i, s in enumerate((self.left, self.right)):
            hip = hub + pr @ (b['thigh.' + s] - b['pelvis'])
            tr = pr @ rot('y', -thighs[i]); sr = tr @ rot('y', knees[i])
            knee = hip + tr @ (b['shin.' + s] - b['thigh.' + s])
            ankle = knee + sr @ (b['foot.' + s] - b['shin.' + s])
            tf['thigh.' + s] = (tr, b['thigh.' + s], hip)
            tf['shin.' + s] = (sr, b['shin.' + s], knee)
            tf['foot.' + s] = (sr, b['foot.' + s], ankle)
        return tf, (hub + pr @ (self.origin['upper'] - b['pelvis']), pr)

    # --- torso: chest turn, two hands, head ---
    def torso(self, hands=None, yaw=-22, pitch=4, roll=0, head=(0, 0), elbows=None, gun=(0, 0, 0)):
        """positions are relative to the waist; hands are (left, right)"""
        b, o = self.bones, self.origin['upper']
        tr = rot('z', yaw) @ rot('x', roll) @ rot('y', pitch)
        place = lambda p: o + tr @ (b[p] - o)
        tf = {'torso': (tr, o, o), 'pelvis': (tr, o, o), 'root': (tr, o, o)}
        hands = hands or ((15.0, -1.0, 9.5), (8.5, -6.5, 8.0))
        elbows = elbows or ((0, 1.0, -.8), (-.5, -1.0, -.6))
        ends = []
        for i, s in enumerate((self.left, self.right)):
            sh0, el0, ha0 = b['arm.' + s], b['forearm.' + s], b['hand.' + s]
            shoulder = place('arm.' + s)
            elbow, hand = reach(shoulder, o + np.array(hands[i], float), np.linalg.norm(el0 - sh0), np.linalg.norm(ha0 - el0),
                                np.array(elbows[i], float))
            ur = align(tr @ (el0 - sh0), elbow - shoulder) @ tr
            fr = align(ur @ (ha0 - el0), hand - elbow) @ ur
            tf['arm.' + s] = (ur, sh0, shoulder); tf['forearm.' + s] = (fr, el0, elbow); tf['hand.' + s] = (fr, ha0, hand)
            if 'pauldron.' + s in b:
                u, _, vt = np.linalg.svd(tr + ur)
                half = u @ vt
                tf['pauldron.' + s] = (half, b['pauldron.' + s], shoulder + half @ (b['pauldron.' + s] - sh0))
            ends.append((hand, fr))
        hr = rot('z', head[1]) @ rot('y', head[0])
        neck = place('head')
        gr = rot('z', gun[2]) @ rot('x', gun[1]) @ rot('y', gun[0])
        grip = ends[1][0] + gr @ np.array([1.5, .8, .5])
        return tf, {'tag_head': (neck - o, hr), 'tag_weapon': (grip - o, gr)}

    def pose(self, part, tf):
        """move a part's vertices; the result is in the part's own space"""
        out = []
        for s in self.parts[part][1]:
            pos, nor = np.empty_like(s['pos']), np.empty_like(s['normal'])
            for i, bone in enumerate(self.bone_of[part, s['name']]):
                r, was, now = tf[bone]
                pos[i] = now + r @ (s['pos'][i] + self.origin[part] - was) - self.origin[part]
                nor[i] = r @ s['normal'][i]
            out.append((pos, nor))
        return out


# ---- the animations -------------------------------------------------------------------------------
smooth = lambda t: t * t * (3 - 2 * t)
keys = lambda t, *k: tuple(np.interp(t, [a for a, _ in k], [v[i] for _, v in k]) for i in range(len(k[0][1])))


def deaths(b):
    """Freedoom's own death (sprites PLAYH..N): hit and staggering, down onto the knees with the arms hanging, slumping,
    flat on his face.  Quake wants three, so each settles at its own angle -> list of (legs, torso), 30 frames + lying"""
    rest, floor = b.bones['pelvis'][2], -24.0
    #      t    pelvis x, height        lean  thighs    knees     chest head | hands: forward, out, up (from the waist)
    path = ((0.00, 0, rest,            0,    0,  0,    0,   0,    4,   0,   None),
            (0.14, -2.5, rest - 2,     -9,   28, -6,   48,  14,   -16, -24, (7, 14, 9)),        # H: the hit
            (0.33, -1, floor + 17,     6,    52, 24,   108, 84,   16,  12,  (11, 12, -1)),      # I: the legs give
            (0.52, 0, floor + 15,      4,    8,  4,    98,  94,   4,   8,   (4, 14, -3)),       # J: kneeling
            (0.66, 1, floor + 15,      10,   12, 8,    100, 96,   14,  28,  (6, 13, -3)),       # K: the head drops
            (0.80, 6, floor + 10,      54,   42, 36,   72,  66,   16,  10,  (3, 14, 0)),        #    going over
            (0.92, 11, floor + 5,      90,   2,  -3,   8,   14,   -2,  -14, (1, 14, 1)),        # L-N: flat
            (1.00, 11, floor + 4.6,    90,   0,  -4,   5,   10,   0,   -10, (0, 15, 0)))
    out = []
    for kind, (speed, settle, look) in enumerate(((1.0, 0, 35), (1.12, -38, -40), (0.94, 55, 45))):
        for f in range(31):
            t = 1.0 if f == 30 else min(1.0, f / 25 * speed)
            i = next(i for i in range(1, len(path)) if t <= path[i][0])
            lo, hi = path[i - 1], path[i]
            k = smooth((t - lo[0]) / (hi[0] - lo[0]))
            mix = lambda n: lo[n] + (hi[n] - lo[n]) * k
            gun_side = ((15.0, -1.0, 9.5), (8.5, -6.5, 8.0))
            def hands(key):
                return gun_side if key[10] is None else ((key[10][0], key[10][1], key[10][2]), (key[10][0], -key[10][1], key[10][2]))
            both = tuple(tuple(a + (c - a) * k for a, c in zip(x, y)) for x, y in zip(hands(lo), hands(hi)))
            turned = settle * smooth(max(0, (t - .55) / .45))
            legs = b.loose_legs(mix(3), np.array([mix(1), 0, mix(2)]), (mix(4), mix(5)), (mix(6), mix(7)), twist=turned)
            loose = smooth(min(1, t / .14))
            torso = b.torso(both, yaw=-22 * (1 - loose), pitch=mix(8), head=(mix(9), look * smooth(max(0, (t - .8) / .2))),
                            elbows=((-.3, 1, -.2), (-.3, -1, -.2)), gun=(50 * loose, 0, 0))
            out.append((legs, torso))
    return out


def torso_anims(b):
    """-> (name, frames, loop frames, fps, poses)"""
    stand = b.torso()
    gesture = []
    for f in range(30):                                      # a fist pumped in the air, the gun held low
        t = f / 29 ; up = smooth(min(1, t * 4)) * (1 - smooth(max(0, t - .75) * 4))
        pump = math.sin(t * math.tau * 3) * up
        left = tuple(a + (c - a) * up for a, c in zip((15, -1, 9.5), (6 + 2 * pump, 13, 24 + 4 * pump)))
        right = tuple(a + (c - a) * up for a, c in zip((8.5, -6.5, 8), (6, -11, 4)))
        gesture.append(b.torso((left, right), yaw=-22 * (1 - up), pitch=4 - 8 * up, head=(-10 * up, 0),
                               elbows=((0, 1, -.4 + .9 * up), (-.5, -1, -.6)), gun=(30 * up, 0, 0)))
    kick = (0, -2.4, -1.6, -.9, -.4, 0)
    attack = [b.torso(((15 + k, -1, 9.5 - k * .3), (8.5 + k, -6.5, 8 - k * .3)), pitch=4 + k, gun=(k * 3, 0, 0)) for k in kick]
    punch = [b.torso(((10, 4, 8), r), yaw=y, pitch=p) for r, y, p in
             (((2, -12, 10), -32, 0), ((8, -10, 11), -22, 4), ((18, -4, 11), 14, 10), ((17, -2, 10), 18, 10), ((12, -6, 9), -4, 6), ((8.5, -6.5, 8), -22, 4))]
    lowered = lambda k: b.torso(((15 - 5 * k, -1 + 3 * k, 9.5 - 8 * k), (8.5 - 2 * k, -6.5 - k, 8 - 7 * k)), yaw=-22 + 8 * k, gun=(55 * k, 0, 0))
    drop = [lowered(i / 4) for i in range(5)]
    raise_ = [lowered(1 - (i + 1) / 4) for i in range(4)]
    melee_stand = b.torso(((9, 7, 7), (9, -10, 7)), yaw=-10)
    return [('TORSO_GESTURE', 30, 0, 17, gesture), ('TORSO_ATTACK', 6, 0, 15, attack), ('TORSO_ATTACK2', 6, 0, 15, punch),
            ('TORSO_DROP', 5, 0, 20, drop), ('TORSO_RAISE', 4, 0, 20, raise_), ('TORSO_STAND', 1, 1, 15, [stand]),
            ('TORSO_STAND2', 1, 1, 15, [melee_stand])]


def leg_anims(b):
    def gait(n, stride, lift, drop, lean, width=0.0, back=False, bob=.7):
        out = []
        for f in range(n):
            p = f / n * math.tau * (-1 if back else 1)
            feet, toe = [], []
            for s, w in ((0, width), (math.pi, -width)):
                q = p + s
                air = max(0.0, -math.sin(q)) if not back else max(0.0, math.sin(q))
                feet.append((stride * math.cos(q), w, lift * air))
                toe.append(22 * air)
            out.append(b.legs(drop - bob * math.cos(2 * p), lean, 3 * math.sin(p) * .6, feet=feet, toe=toe, twist=5 * math.cos(p)))
        return out
    swim = []
    for f in range(12):
        p = f / 12 * math.tau
        swim.append(b.loose_legs(24, b.bones['pelvis'] + np.array([0, 0, .6 * math.sin(p)]),
                                 (22 * math.sin(p) - 8, -22 * math.sin(p) - 8), (25 + 20 * math.cos(p), 25 - 20 * math.cos(p))))
    def jump(back):
        out = []
        for f in range(8):
            t = smooth(min(1, f / 4))
            lead = ((5, 0, 9), (-5, 0, 3)) if not back else ((-5, 0, 7), (3, 0, 2))
            feet = [tuple(v * t for v in p) for p in lead]
            out.append(b.legs(-1.0 * t, (8 if not back else -8) * t, feet=feet, toe=(20 * t, 30 * t)))
        return out
    land = [b.legs(d, 6, feet=((2, 1, 0), (-2, -1, 0))) for d in (6.0, 3.0)]
    idle = [b.legs(.8 + .25 * math.sin(f / 10 * math.tau), 0, feet=((1.5, 1.2, 0), (-1.5, -1.2, 0))) for f in range(10)]
    crouch = [b.legs(11 + .25 * math.sin(f / 8 * math.tau), 14, feet=((6, 2, 0), (-5, -2, 0))) for f in range(8)]
    turn = [b.legs(1.2, 0, feet=((1.5, 1.2, 3 * max(0, math.sin(f / 8 * math.tau))), (-1.5, -1.2, 3 * max(0, -math.sin(f / 8 * math.tau)))),
                   twist=6 * math.sin(f / 8 * math.tau)) for f in range(8)]
    crawl = []
    for f in range(12):
        p = f / 12 * math.tau
        crawl.append(b.legs(11, 15, feet=[(5 * math.cos(p + s), w, 3.5 * max(0.0, -math.sin(p + s))) for s, w in ((0, 2), (math.pi, -2))]))
    return [('LEGS_WALKCR', 12, 12, 20, crawl), ('LEGS_WALK', 12, 12, 20, gait(12, 7, 4, 1.2, 4)),
            ('LEGS_RUN', 12, 12, 20, gait(12, 10, 7.5, 2.2, 12, bob=1.2)), ('LEGS_BACK', 10, 10, 18, gait(10, 8, 5, 2, -7, back=True)),
            ('LEGS_SWIM', 12, 12, 15, swim), ('LEGS_JUMP', 8, 0, 15, jump(False)), ('LEGS_LAND', 2, 0, 20, land),
            ('LEGS_JUMPB', 8, 0, 15, jump(True)), ('LEGS_LANDB', 2, 0, 20, land), ('LEGS_IDLE', 10, 10, 8, idle),
            ('LEGS_IDLECR', 8, 8, 8, crouch), ('LEGS_TURN', 8, 8, 15, turn)]


# ---- writing --------------------------------------------------------------------------------------
def write_md3(part, surfaces, frames, tags):
    """frames: per frame a list of (pos, normal) per surface; tags: per frame {name: (origin, rotation)}"""
    nf, names = len(frames), list(tags[0])
    blobs = []
    for k, s in enumerate(surfaces):
        nv, nt = len(s['pos']), len(s['tris']) // 12
        xyz = bytearray()
        for fr in frames:
            pos, nor = fr[k]
            for p, n in zip(pos, nor):
                n = unit(n)
                lng = int(round(math.acos(max(-1, min(1, n[2]))) * 255 / math.tau)) & 255
                lat = int(round(math.atan2(n[1], n[0]) * 255 / math.tau)) & 255
                xyz += struct.pack('<3hH', *(int(round(c * 64)) for c in p), lat << 8 | lng)
        a = 108; b = a + 68; c = b + len(s['tris']); d = c + len(s['uv'])
        blobs.append(b'IDP3' + game_name(s['name']).encode().ljust(64, b'\0') + struct.pack('<10i', 0, nf, 1, nv, nt, b, a, c, d, d + len(xyz))
                     + b''.ljust(68, b'\0') + s['tris'] + s['uv'] + bytes(xyz))
    info = b''
    for fr in frames:
        every = np.concatenate([p for p, _ in fr])
        info += struct.pack('<10f', *every.min(0), *every.max(0), 0, 0, 0, float(np.linalg.norm(every, axis=1).max())) + b''.ljust(16, b'\0')
    tagdata = b''.join(n.encode().ljust(64, b'\0') + struct.pack('<12f', *t[n][0], *t[n][1][:, 0], *t[n][1][:, 1], *t[n][1][:, 2])
                       for t in tags for n in names)
    o = 108; ot = o + len(info); os_ = ot + len(tagdata); body = b''.join(blobs)
    head = b'IDP3' + struct.pack('<i', 15) + (DEST + part).encode().ljust(64, b'\0') + struct.pack(
        '<9i', 0, nf, len(names), len(blobs), 0, o, ot, os_, os_ + len(body))
    return head + info + tagdata + body


def sound(lump):
    data = open(WAD, 'rb').read()
    _, n, at = struct.unpack_from('<4sii', data, 0)
    for i in range(n):
        o, size, name = struct.unpack_from('<ii8s', data, at + 16 * i)
        if name.split(b'\0')[0].decode('latin-1') == lump:
            d = data[o:o + size]
            _, rate, count = struct.unpack_from('<HHI', d, 0)
            out = io.BytesIO()
            with wave.open(out, 'wb') as w:
                w.setnchannels(1); w.setsampwidth(1); w.setframerate(rate); w.writeframes(d[24:8 + count - 16])
            return out.getvalue()
    raise KeyError(lump)


def render(body, posed, texture, size, box, yaw=0.0):
    """a plain software picture of the posed model, for the icons and for looking at the animations.
    posed: list of (part, [(pos in world)]); box: (left, bottom, width) in model units, seen from the front"""
    img = np.zeros((size, size, 4), np.uint8)
    depth = np.full((size, size), -1e9)
    turn = rot('z', yaw)
    for part, verts in posed:
        for s, (pos, nor) in zip(body.parts[part][1], verts):
            tex = np.asarray(texture[s['name']].convert('RGB'), float)
            p = pos @ turn.T; n = nor @ turn.T
            uv = np.frombuffer(s['uv'], '<f4').reshape(-1, 2)
            sx = (p[:, 1] - box[0]) / box[2] * size                        # facing the viewer: +y (model left) on the right
            sy = size - (p[:, 2] - box[1]) / box[2] * size
            for t in np.frombuffer(s['tris'], '<i4').reshape(-1, 3):
                x, y = sx[t], sy[t]
                area = (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0])
                if abs(area) < 1e-6: continue
                x0, x1 = max(0, int(x.min())), min(size - 1, int(x.max()) + 1)
                y0, y1 = max(0, int(y.min())), min(size - 1, int(y.max()) + 1)
                if x0 > x1 or y0 > y1: continue
                gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + .5, np.arange(y0, y1 + 1) + .5)
                w1 = ((gx - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (gy - y[0])) / area
                w2 = ((x[1] - x[0]) * (gy - y[0]) - (gx - x[0]) * (y[1] - y[0])) / area
                w0 = 1 - w1 - w2
                inside = (w0 >= -.002) & (w1 >= -.002) & (w2 >= -.002)
                z = w0 * p[t[0], 0] + w1 * p[t[1], 0] + w2 * p[t[2], 0]
                view = depth[y0:y1 + 1, x0:x1 + 1]
                win = inside & (z > view)
                if not win.any(): continue
                view[win] = z[win]
                u = (w0 * uv[t[0], 0] + w1 * uv[t[1], 0] + w2 * uv[t[2], 0]) % 1
                v = (w0 * uv[t[0], 1] + w1 * uv[t[1], 1] + w2 * uv[t[2], 1]) % 1
                light = .72 + .4 * max(0, unit(n[t].mean(0)) @ unit(np.array([1.0, -.3, .5])))
                col = tex[(v * (tex.shape[0] - 1)).astype(int), (u * (tex.shape[1] - 1)).astype(int)] * light
                patch = img[y0:y1 + 1, x0:x1 + 1]
                patch[win] = np.concatenate([np.clip(col[win], 0, 255), np.full((win.sum(), 1), 255)], 1).astype(np.uint8)
    return Image.fromarray(img, 'RGBA')


def skin_of(folder, skin):
    """the source .skin files -> {surface: picture}"""
    out = {}
    for part in PARTS:
        for line in open(SRC + 'models/players/%s/%s_%s.skin' % (folder, part, skin)).read().split():
            surface, _, path = line.partition(',')
            if path:
                out[surface] = path
    return out


# the game's name for a sound -> LibreQuake's (Quake has no taunt: a sharp breath stands in)
VOICE = {'pain25_1': 'pain1', 'pain50_1': 'pain2', 'pain75_1': 'pain3', 'pain100_1': 'pain4', 'death1': 'death1', 'death2': 'death2',
         'death3': 'death3', 'jump1': 'pain1', 'fall1': 'land2', 'falling1': 'death4', 'gasp': 'gasp1', 'drown': 'drown1',
         'taunt': 'gasp2'}


def librequake_voice(pack, model, pitch):
    ffmpeg = glob.glob('dl_ffmpeg/**/ffmpeg.exe', recursive=True)[0]
    with tempfile.TemporaryDirectory() as tmp:
        for name, theirs in VOICE.items():
            out = os.path.join(tmp, name + '.wav')
            deeper = 'asetrate=%d,' % int(22050 * pitch) if pitch != 1 else ''
            filters = 'aresample=22050,%saresample=22050' % deeper
            if name == 'jump1':                             # Quake's jump file is a faint rattle: a short "hup" instead
                filters += ',atrim=0:0.2,asetrate=24700,aresample=22050,volume=0.8,afade=t=out:st=0.11:d=0.07'
            subprocess.run([ffmpeg, '-v', 'error', '-y', '-i', 'ep_assets/librequake/sound/%s.wav' % theirs, '-af',
                            filters, '-ac', '1', '-acodec', 'pcm_s16le', out], check=True)
            pack.write(out, 'sound/player/%s/%s.wav' % (model, name))


def build(pack, model='freedoomguy'):
    folder, glb, skins = MODELS[model]
    dest = 'models/players/%s/' % model
    pack.writestr(dest, '')                                     # the model menu only lists folders the pack names
    b = Body(folder, glb)
    torso = torso_anims(b)
    legs = leg_anims(b)
    if model == 'freedoomguy':                              # Freedoom's death, and our own moves
        dead = [deaths(b)[i * 31:(i + 1) * 31] for i in range(3)]
        dead_fps = 25
    else:                                                   # the Rangers move as LibreQuake's player does
        quake = lq_anims.Retarget(b, align)
        dead, torso, legs = quake.deaths(), quake.torso_anims(torso), quake.leg_anims(legs)
        dead_fps = 10
    lines = ['sex m', '', '// first frame, frames, looping frames, frames per second']
    at = 0
    upper_poses, lower_poses = [], []
    for i, fall in enumerate(dead):
        n = len(fall) - 1
        lines += ['%d %d 0 %d // BOTH_DEATH%d' % (at, n, dead_fps, i + 1), '%d 1 0 %d // BOTH_DEAD%d' % (at + n, dead_fps, i + 1)]
        at += n + 1
        upper_poses += [t for _, t in fall]
        lower_poses += [l for l, _ in fall]
    for name, n, loop, fps, poses in torso:
        assert len(poses) == n
        lines.append('%d %d %d %d // %s' % (at, n, loop, fps, name)); at += n; upper_poses += poses
    for name, n, loop, fps, poses in legs:                  # the game counts these on from the torso's, then takes them off again
        assert len(poses) == n
        lines.append('%d %d %d %d // %s' % (at, n, loop, fps, name)); at += n; lower_poses += poses
    frames = {'lower': [b.pose('lower', tf) for tf, _ in lower_poses], 'upper': [b.pose('upper', tf) for tf, _ in upper_poses]}
    tags = {'lower': [{'tag_torso': waist} for _, waist in lower_poses], 'upper': [t for _, t in upper_poses]}
    for part in ('lower', 'upper'):
        pack.writestr(dest + part + '.md3', write_md3(part, b.parts[part][1], frames[part], tags[part]))
    pack.writestr(dest + 'head.md3', write_md3('head', b.parts['head'][1], [b.pose('head', {'head': (np.eye(3), np.zeros(3), np.zeros(3))})], [{}]))
    pack.writestr(dest + 'animation.cfg', '\n'.join(lines) + '\n')

    written, pictures = set(), {}
    head_still = [('head', b.pose('head', {'head': (np.eye(3), np.zeros(3), np.zeros(3))}))]
    for skin, (source, name) in skins.items():
        textures = skin_of(source, name)
        # LibreQuake's sleeves and steel plates on the Rangers; the zombies (the open face's team skins) stay bare
        sleeves = model == 'libreranger' or (model == 'rangeropen' and skin == 'default')
        upper_body = textures.get('torso')
        made = {}
        for surface, path in textures.items():
            picture = Image.open(SRC + path).convert('RGB')
            if sleeves and path == upper_body:
                teams = [Image.open(SRC + 'models/players/libreranger_custom/%s.tga' % n) for n in ('libre', 'libre_red', 'libre_blue')]
                picture = made.setdefault(path, made.get(path) or lq_sleeves.paint(picture, b, skin, teams))
            pictures.setdefault(skin, {})[surface] = picture
            file = path.split('/')[-1]
            if file not in written:
                data = io.BytesIO(); picture.save(data, 'TGA')
                pack.writestr(dest + file, data.getvalue()); written.add(file)
        for part in PARTS:
            rows = ['%s,%s%s' % (game_name(s['name']), dest, textures[s['name']].split('/')[-1]) for s in b.parts[part][1]]
            rows += [t + ',' for t in ('tag_head', 'tag_torso', 'tag_weapon')]
            pack.writestr('%s%s_%s.skin' % (dest, part, skin), '\n'.join(rows) + '\n')
        hp = np.concatenate([p for p, _ in head_still[0][1]])
        wide = max(hp[:, 1].max() - hp[:, 1].min(), hp[:, 2].max() - hp[:, 2].min()) * 1.15
        box = (-wide / 2, (hp[:, 2].max() + hp[:, 2].min()) / 2 - wide / 2, wide)
        icon = render(b, head_still, pictures[skin], 256, box, yaw=18).resize((128, 128), Image.LANCZOS)
        out = io.BytesIO(); icon.save(out, 'TGA')
        pack.writestr(dest + 'icon_%s.tga' % skin, out.getvalue())

    if model != 'freedoomguy':                              # the Rangers speak with LibreQuake's player voice
        librequake_voice(pack, model, 0.86 if model == 'wrack' else 1.0)          # Wrack's, a little deeper
    if model == 'freedoomguy':
        for name, lump in (('pain25_1', 'DSPLPAIN'), ('pain50_1', 'DSPLPAIN'), ('pain75_1', 'DSPLPAIN'), ('pain100_1', 'DSPLPAIN'),
                           ('death1', 'DSPLDETH'), ('death2', 'DSPLDETH'), ('death3', 'DSPDIEHI'),
                           ('jump1', 'DSOOF'), ('fall1', 'DSOOF'), ('falling1', 'DSPDIEHI'), ('gasp', 'DSOOF'), ('drown', 'DSPDIEHI'), ('taunt', 'DSOOF')):
            pack.writestr('sound/player/freedoomguy/%s.wav' % name, sound(lump))
    return b, lower_poses, upper_poses, pictures


def sheet(b, lower, upper, skins, out):
    """a few poses side by side, legs and torso together, to look at"""
    def whole(li, ui, yaw):
        tf, (waist, wr) = lower[li]
        ttf, tags = upper[ui]
        lp = b.pose('lower', tf)
        up = [(waist + p @ wr.T, n @ wr.T) for p, n in b.pose('upper', ttf)]
        neck, hr = tags['tag_head']
        hp = [(waist + wr @ neck + p @ (wr @ hr).T, n @ (wr @ hr).T) for p, n in b.pose('head', {'head': (np.eye(3), np.zeros(3), np.zeros(3))})]
        return render(b, [('lower', lp), ('upper', up), ('head', hp)], skins['default'], 300, (-36, -28, 72), yaw)
    stand, idle = 93 + 30 + 6 + 6 + 5 + 4, 93 + 12 + 12 + 12 + 10 + 12 + 8 + 2 + 8 + 2
    run = 93 + 12 + 12
    shots = [whole(idle, stand, 0), whole(idle, stand, 60), whole(idle, stand, 90), whole(run + 1, stand, 90), whole(run + 7, stand, 60),
             whole(93 + 12 + 12 + 12 + 10 + 12 + 8 + 2 + 8 + 2 + 10 + 2, stand, 70), whole(idle, 93 + 12, 20), whole(idle, 93 + 30 + 6 + 2, 70),
             whole(30, 30, 90), whole(61, 61, 90), whole(92, 92, 0), whole(12, 12, 75)]
    page = Image.new('RGB', (1200, 900), (60, 62, 70))
    for i, s in enumerate(shots):
        page.paste(s, (i % 4 * 300, i // 4 * 300), s)
    page.save(out)
    strip = Image.new('RGB', (1800, 600), (60, 62, 70))
    for i, f in enumerate((0, 4, 9, 14, 17, 21, 24, 30)):
        for row, (yaw, kind) in enumerate(((20, 0), (80, 0))):
            s = whole(f, f, yaw)
            strip.paste(s.resize((225, 300), Image.LANCZOS) if False else s.resize((225, 225)), (i * 225, row * 300 + 40), s.resize((225, 225)))
    strip.save(out.replace('.png', '_death.png'))


def strip(b, lower, upper, pictures, out):
    """frames spread through everything, legs and torso of the same number where there are both"""
    head = b.pose('head', {'head': (np.eye(3), np.zeros(3), np.zeros(3))})
    def whole(li, ui, yaw=70):
        tf, (waist, wr) = lower[li]
        ttf, tags = upper[ui]
        neck, hr = tags['tag_head']
        up = [(waist + p @ wr.T, n @ wr.T) for p, n in b.pose('upper', ttf)]
        hp = [(waist + wr @ neck + p @ (wr @ hr).T, n @ (wr @ hr).T) for p, n in head]
        return render(b, [('lower', b.pose('lower', tf)), ('upper', up), ('head', hp)], pictures['default'], 240, (-36, -28, 72), yaw)
    dead = 36                                                # 11 + 9 + 15 frames of falling, plus none
    torso_stand = len(upper) - 1 - 1                         # the last two torso frames are the two stands
    run = dead + 0
    picks = [(i, i) for i in (0, 4, 7, 10, 14, 19, 25, 34)]
    stand_u = next(i for i in range(len(upper)) if i == len(upper) - 2)
    leg_extra = len(lower) - dead
    picks += [(dead + int(leg_extra * k / 8), stand_u) for k in range(8)]
    page = Image.new('RGB', (1920, 480), (60, 62, 70))
    for i, (li, ui) in enumerate(picks):
        s = whole(min(li, len(lower) - 1), min(ui, len(upper) - 1))
        page.paste(s, (i % 8 * 240, i // 8 * 240), s)
    page.save(out)


if __name__ == '__main__':
    os.makedirs('work/fdg', exist_ok=True)
    for pk3, models in (('zz_freedoomguy', ['freedoomguy']), ('zz_libreranger', ['libreranger', 'rangeropen', 'wrack'])):
        with zipfile.ZipFile('work/fdg/%s.pk3' % pk3, 'w', zipfile.ZIP_DEFLATED) as z:
            for model in models:
                made = build(z, model)
                try:                                        # a look at the poses; never worth failing a build over
                    (sheet if model == 'freedoomguy' else strip)(*made, 'work/fdg/poses_%s.png' % model)
                except OSError as e:
                    print('no preview:', e)
                print('built', model)
            if pk3 == 'zz_libreranger':                     # the licence travels with it
                for f in ('COPYING.txt', 'CREDITS.txt', 'README-IMPORTANT-LICENCE-INFO.txt'):
                    z.write(SRC + 'LibreQuake/' + f, 'docs/librequake/' + f)
