"""LibreQuake's own player animations (ep_assets/librequake/player.mdl, BSD 3-Clause) carried onto the arena rig.
The MDL is one skin of moving vertices; segments.npy says which limb each one belongs to (split by how rigidly they
move together).  Each limb's direction in a frame is read off the joints between those pieces, and our bones are
pointed the same way.  Quake has no crouching, swimming, jumping or taunting: those stay make_fdg.py's own."""
import struct
import numpy as np

MDL = 'ep_assets/librequake/player.mdl'
# segments.npy label -> limb (-1: the gun and the axe, which are separate pieces of the model)
LIMBS = {'head': [0], 'chest': [1, 12, 14], 'pelvis': [16, 10], 'uarm.R': [6, 17], 'farm.R': [7], 'uarm.L': [13, 15],
         'farm.L': [4], 'thigh.R': [11], 'shin.R': [2], 'foot.R': [9], 'thigh.L': [5], 'shin.L': [3], 'foot.L': [8]}
DEATHS = (('deatha', 50, 11), ('deathb', 61, 9), ('deathc', 70, 15))          # Quake's standard frame numbers
STAND, AXSTND, ROCKRUN, SHOTATT, AXATT = 12, 17, 6, 113, 119
unit = lambda v: v / (np.linalg.norm(v) or 1)


def load():
    d = open(MDL, 'rb').read()
    scale = np.array(struct.unpack_from('<3f', d, 8)); origin = np.array(struct.unpack_from('<3f', d, 20))
    nskin, sw, sh, nv, nt, nf = struct.unpack_from('<6i', d, 48)
    at = 84
    for _ in range(nskin):
        assert not struct.unpack_from('<i', d, at)[0]
        at += 4 + sw * sh
    at += 12 * nv
    tris = np.array([struct.unpack_from('<4i', d, at + 16 * i)[1:] for i in range(nt)]); at += 16 * nt
    frames = []
    for _ in range(nf):
        assert not struct.unpack_from('<i', d, at)[0]
        frames.append(np.frombuffer(d, np.uint8, nv * 4, at + 28).reshape(nv, 4)[:, :3] * scale + origin)
        at += 28 + 4 * nv
    return np.array(frames), tris


class Source:
    def __init__(self):
        self.F, tris = load()
        label = np.load('ep_assets/librequake/segments.npy')
        self.limb = {name: np.where(np.isin(label, ids))[0] for name, ids in LIMBS.items()}
        near = [set() for _ in range(len(label))]
        for t in tris:
            for a in t:
                near[a].update(int(x) for x in t)
        def joint(a, b):
            ia, ib = set(map(int, self.limb[a])), set(map(int, self.limb[b]))
            ids = [i for i in ib if near[i] & ia] + [i for i in ia if near[i] & ib]
            assert ids, (a, b)
            return ids
        J = {'neck': joint('chest', 'head'), 'waist': joint('pelvis', 'chest')}
        for s in 'LR':
            J.update({'shoulder.' + s: joint('chest', 'uarm.' + s), 'elbow.' + s: joint('uarm.' + s, 'farm.' + s),
                      'hip.' + s: joint('pelvis', 'thigh.' + s), 'knee.' + s: joint('thigh.' + s, 'shin.' + s),
                      'ankle.' + s: joint('shin.' + s, 'foot.' + s)})
            far = self.limb['farm.' + s]
            d = np.linalg.norm(self.F[STAND][far] - self.F[STAND][J['elbow.' + s]].mean(0), axis=1)
            J['hand.' + s] = list(far[d > np.percentile(d, 75)])
        self.J = J
        # the gun: the two biggest loose pieces; the muzzle end is the one further from the chest
        loose = np.where(label < 0)[0]
        root = {int(i): int(i) for i in loose}
        def find(a):
            while root[a] != a:
                root[a] = root[root[a]]; a = root[a]
            return a
        same = {}
        for i in loose:
            root[find(int(i))] = find(same.setdefault(tuple(np.round(self.F[:, i].ravel(), 1)), int(i)))
        for t in tris:
            if all(int(i) in root for i in t):
                for b in t[1:]:
                    root[find(int(b))] = find(int(t[0]))
        groups = {}
        for i in loose:
            groups.setdefault(find(int(i)), []).append(int(i))
        a, b = sorted(groups.values(), key=len, reverse=True)[:2]
        chest = self.F[STAND][self.limb['chest']].mean(0)
        far = lambda g: np.linalg.norm(self.F[STAND][g].mean(0) - chest)
        self.gun_back, self.gun_front = sorted((a, b), key=far)

    def at(self, f, name):
        return self.F[f][self.J[name]].mean(0)

    def turn(self, f, name):
        """the rigid turn of a limb since the standing frame"""
        ids = self.limb[name]
        P, Q = self.F[STAND][ids], self.F[f][ids]
        U, _, Vt = np.linalg.svd((P - P.mean(0)).T @ (Q - Q.mean(0)))
        d = np.sign(np.linalg.det(U @ Vt))
        return (U @ np.diag([1, 1, d]) @ Vt).T


def basis(left, up):
    """columns: forward, left, up"""
    z = unit(up); y = unit(left - z * (left @ z))
    return np.stack([np.cross(y, z), y, z], 1)


class Retarget:
    def __init__(self, body, align):
        self.b, self.align, self.s = body, align, Source()
        b = body.bones
        length = lambda a, c: np.linalg.norm(b[a] - b[c])
        ours = length('thigh.L', 'shin.L') + length('shin.L', 'foot.L')
        s = self.s
        theirs = np.linalg.norm(s.at(STAND, 'hip.L') - s.at(STAND, 'knee.L')) + np.linalg.norm(s.at(STAND, 'knee.L') - s.at(STAND, 'ankle.L'))
        self.scale = ours / theirs

    def pose(self, f, lower=0.0):
        """-> ((legs tf, (waist place, waist turn)), (torso tf, tags)) for MDL frame f.  lower: 0..1, the gun dropped"""
        s, b, align = self.s, self.b.bones, self.align
        o = self.b.origin['upper']
        side = {'L': self.b.left, 'R': self.b.right}
        hips = (s.at(f, 'hip.L') + s.at(f, 'hip.R')) / 2
        pr = basis(s.at(f, 'hip.L') - s.at(f, 'hip.R'), s.at(f, 'waist') - hips)
        cr = basis(s.at(f, 'shoulder.L') - s.at(f, 'shoulder.R'), s.at(f, 'neck') - s.at(f, 'waist'))
        ourhips = (b['thigh.L'] + b['thigh.R']) / 2
        mine = np.array([hips[0] * self.scale * .6, hips[1] * self.scale * .6, -24 + (hips[2] + 24) * self.scale])
        hub = b['pelvis'] + (mine - ourhips) - (pr @ (ourhips - b['pelvis']) - (ourhips - b['pelvis']))
        legs = {'pelvis': (pr, b['pelvis'], hub), 'root': (pr, b['pelvis'], hub)}
        for k, ours in side.items():
            hip = hub + pr @ (b['thigh.' + ours] - b['pelvis'])
            d1 = unit(s.at(f, 'knee.' + k) - s.at(f, 'hip.' + k))
            d2 = unit(s.at(f, 'ankle.' + k) - s.at(f, 'knee.' + k))
            v1, v2 = b['shin.' + ours] - b['thigh.' + ours], b['foot.' + ours] - b['shin.' + ours]
            tr = align(pr @ v1, d1) @ pr
            knee = hip + tr @ v1
            sr = align(tr @ v2, d2) @ tr
            ankle = knee + sr @ v2
            legs['thigh.' + ours] = (tr, b['thigh.' + ours], hip)
            legs['shin.' + ours] = (sr, b['shin.' + ours], knee)
            legs['foot.' + ours] = (s.turn(f, 'foot.' + k), b['foot.' + ours], ankle)
        waist = hub + pr @ (o - b['pelvis'])

        chest = {'torso': (cr, o, waist), 'pelvis': (cr, o, waist), 'root': (cr, o, waist)}
        hands = {}
        for k, ours in side.items():
            sh0, el0, ha0 = b['arm.' + ours], b['forearm.' + ours], b['hand.' + ours]
            shoulder = waist + cr @ (sh0 - o)
            d1 = unit(s.at(f, 'elbow.' + k) - s.at(f, 'shoulder.' + k))
            d2 = unit(s.at(f, 'hand.' + k) - s.at(f, 'elbow.' + k))
            if lower:
                d1 = unit(d1 + np.array([0, 0, -.6 * lower])); d2 = unit(d2 + np.array([0, 0, -1.1 * lower]))
            ur = align(cr @ (el0 - sh0), d1) @ cr
            elbow = shoulder + ur @ (el0 - sh0)
            fr = align(ur @ (ha0 - el0), d2) @ ur
            hand = elbow + fr @ (ha0 - el0)
            chest['arm.' + ours] = (ur, sh0, shoulder); chest['forearm.' + ours] = (fr, el0, elbow); chest['hand.' + ours] = (fr, ha0, hand)
            if 'pauldron.' + ours in b:
                u, _, vt = np.linalg.svd(cr + ur)
                half = u @ vt
                chest['pauldron.' + ours] = (half, b['pauldron.' + ours], shoulder + half @ (b['pauldron.' + ours] - sh0))
            hands[k] = hand
        hr = s.turn(f, 'head')
        neck = waist + cr @ (b['head'] - o)
        muzzle = unit(s.F[f][s.gun_front].mean(0) - s.F[f][s.gun_back].mean(0))
        if AXSTND <= f < 29 or f >= AXATT:                       # axe frames: the gun is on his back; follow the arm
            muzzle = unit(s.at(f, 'hand.R') - s.at(f, 'elbow.R'))
        if lower:
            muzzle = unit(muzzle + np.array([0, 0, -1.2 * lower]))
        up = unit(np.array([0, 0, 1.0]) - muzzle * muzzle[2]) if abs(muzzle[2]) < .95 else np.array([1.0, 0, 0])
        gr = np.stack([muzzle, np.cross(up, muzzle), up], 1)
        grip = hands['R'] + gr @ np.array([1.5, .8, .5])

        # nothing through the floor
        low = min((now + r @ (v + self.b.origin['lower'] - was))[2]
                  for part in ('lower',) for surf, bones in ((sf, self.b.bone_of[part, sf['name']]) for sf in self.b.parts[part][1])
                  for v, (r, was, now) in ((v, legs[bn]) for v, bn in zip(surf['pos'], bones)))
        lift = np.array([0, 0, max(0.0, -24 - low)])
        legs = {n: (r, was, now + lift) for n, (r, was, now) in legs.items()}
        waist = waist + lift

        # the upper body in the waist's own space, as the game hangs it on tag_torso
        inv = pr.T
        local = lambda p: o + inv @ (p + lift - waist)
        torso = {n: (inv @ r, was, local(now)) for n, (r, was, now) in chest.items()}
        tags = {'tag_head': (local(neck) - o, inv @ hr), 'tag_weapon': (local(grip) - o, inv @ gr)}
        return (legs, (waist, pr)), (torso, tags)

    def deaths(self):
        return [[self.pose(first + i) for i in range(n)] for _, first, n in DEATHS]

    def torso_anims(self, own):
        """own: make_fdg.py's list; Quake's frames replace everything it has a match for"""
        upper = lambda f, lower=0.0: self.pose(f, lower)[1]
        theirs = {'TORSO_ATTACK': (6, 0, 15, [upper(SHOTATT + i) for i in range(6)]),
                  'TORSO_ATTACK2': (6, 0, 15, [upper(AXATT + i) for i in range(6)]),
                  'TORSO_DROP': (5, 0, 20, [upper(STAND, i / 4) for i in range(5)]),
                  'TORSO_RAISE': (4, 0, 20, [upper(STAND, 1 - (i + 1) / 4) for i in range(4)]),
                  'TORSO_STAND': (1, 1, 15, [upper(STAND)]), 'TORSO_STAND2': (1, 1, 15, [upper(AXSTND)])}
        return [(name, *theirs.get(name, (n, loop, fps, poses))) for name, n, loop, fps, poses in own]

    def leg_anims(self, own):
        lower = lambda f: self.pose(f)[0]
        run = [lower(ROCKRUN + i) for i in range(6)]
        theirs = {'LEGS_WALK': (6, 6, 8, run), 'LEGS_RUN': (6, 6, 11, run), 'LEGS_BACK': (6, 6, 10, run[::-1]),
                  'LEGS_IDLE': (5, 5, 8, [lower(STAND + i) for i in range(5)])}
        return [(name, *theirs.get(name, (n, loop, fps, poses))) for name, n, loop, fps, poses in own]
