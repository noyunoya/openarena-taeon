"""Third-person stance for two Revolvers: every fighter's torso with the gun arm mirrored onto the other side.
   python -I tools/make_dualpose.py [out.pk3]        (default: the demo's baseoa/zz_dualpose.pk3)
One frame per fighter, taken from their standing pose.  Made from their own models, so their licences apply;
run it again after adding a fighter."""
import os, sys, glob, math, struct, shutil, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from q3write import write_md3
from make_mhguns import mirror_half, normals, DEMO
WORK = os.path.join(ROOT, 'work', 'mhguns', 'dual')
TORSO_STAND = 11                                            # its line in animation.cfg
# Most standing poses are turned sideways, and mirroring one as it is doubles the belly or pinches the chest.
# (degrees to square the torso up, where its own middle then lies), measured by how well it matches its mirror image.
TURN = {'sarge': (55, -3.0), 'oa_zombie': (55, -3.0), 'flisk': (29, -3.0), 'major': (15, -1.0), 'ironvisor': (28, -0.4),
        'krusade': (28, -0.4), 'ironranger': (30, -1.0), 'ironsnout': (30, -1.0), 'sergei': (-60, 0.0), 'xan': (30, -0.3),
        'assassin': (20, 0.0), 'freedoomguy': (22, 0.0), 'libreranger': (22, 0.0), 'rangeropen': (22, 0.0), 'wrack': (22, 0.0), 'beret': (55, 0.0), 'oa_cyberliz': (17, -2.3)}


def turned(p, degrees):
    a = math.radians(degrees)
    return (p[0]*math.cos(a) - p[1]*math.sin(a), p[0]*math.sin(a) + p[1]*math.cos(a), p[2])


def pieces(tris):
    """[[triangle numbers]...]: the triangles that hang together, biggest first"""
    root = {}
    def find(a):
        while root.setdefault(a, a) != a:
            root[a] = a = root[root[a]]
        return a
    for t in tris:
        for p in t[1:]: root[find(p)] = find(t[0])
    out = {}
    for i, t in enumerate(tris): out.setdefault(find(t[0]), []).append(i)
    return sorted(out.values(), key=len, reverse=True)


# The free arm reaches across to steady the gun, and mirroring would double whatever it leaves on the kept side into
# a lump between the two hands.  It takes two tests, before and after mirroring, since on some fighters it is a mesh
# of its own and on others it hangs from the far shoulder.  (The kept side is +y here, +x is forward.)
def free_arm(tris, hand, middle):
    """before (never the piece that holds the gun): separate meshes that start out in front of the gun hand, or reach from the far side to out there"""
    drop, hand_x, all_pieces = set(), hand[0], pieces(tris)
    gun = min(all_pieces, key=lambda piece: min(sum((p[i]-hand[i])**2 for i in range(3)) for n in piece for p in tris[n]))
    for n, piece in enumerate(all_pieces):
        pts = [p for i in piece for p in tris[i]]
        lo = min(p[0] for p in pts)
        if n and piece is not gun and (lo > hand_x + 1.5 or (min(p[1] for p in pts) < middle - 0.3 and max(p[0] for p in pts) > hand_x + 3)):
            drop.update(piece)
    return drop


def loose_hand(tris, hand_x, middle):
    """after: whatever came loose, lies wholly out by the hands and crosses the middle"""
    drop = set()
    for n, piece in enumerate(pieces(tris)):
        pts = [p for i in piece for p in tris[i]]
        if n and min(abs(p[1] - middle) for p in pts) < 0.5 and min(p[0] for p in pts) > hand_x - 1.5:
            drop.update(piece)
    return drop


def build(out):
    files = {}
    for p in sorted(glob.glob(DEMO + '*.pk3')):
        if os.path.basename(p) == os.path.basename(out): continue
        z = zipfile.ZipFile(p)
        for n in z.namelist(): files[n.lower()] = (z, n)
    read = lambda n: files[n][0].read(files[n][1])
    shutil.rmtree(WORK, ignore_errors=True)
    done, skipped = [], []
    for upper in sorted(n for n in files if n.startswith('models/players/') and n.endswith('/upper.md3')):
        folder = upper.rsplit('/', 1)[0]
        try:
            lines = [l.split() for l in read(folder + '/animation.cfg').decode(errors='replace').splitlines() if l.strip()[:1].isdigit()]
            frame = int(lines[TORSO_STAND][0])
            d = read(upper)
            nf, nt, ns = struct.unpack_from('<3i', d, 76); ofr, otg, osf = struct.unpack_from('<3i', d, 92)
            frame = min(frame, nf - 1)
            tags, (turn, shift) = {}, TURN.get(folder.split('/')[-1], (0, None))
            for i in range(nt):
                o = otg + (frame*nt + i)*112
                v = struct.unpack_from('<12f', d, o + 64)
                tags[d[o:o+64].split(b'\0')[0].decode()] = (turned(v[:3], turn), v[3:])     # places turn, aim stays
            if shift is None: shift = tags['tag_head'][0][1]
            # bring the body's middle to the model's, over the legs, and the head with it
            moved = lambda p: (p[0], p[1] - shift, p[2])
            tags = {k: (moved(v), a) for k, (v, a) in tags.items()}
            tags['tag_head'] = ((tags['tag_head'][0][0], 0.0, tags['tag_head'][0][2]), tags['tag_head'][1])
            hand, ax = tags['tag_weapon']
            middle = 0.0
            side = 1 if hand[1] >= middle else -1           # the side that holds the gun is the one kept
            parts = []
            for s in range(ns):
                name = d[osf+4:osf+68].split(b'\0')[0].decode()
                _, _, nsh, nv, ntr, otri, osh, ost, oxyz, end = struct.unpack_from('<10i', d, osf + 68)
                shader = d[osf+osh:osf+osh+64].split(b'\0')[0].decode(errors='replace') if nsh else ''
                v = [moved(turned(tuple(c/64 for c in struct.unpack_from('<3h', d, osf+oxyz+(frame*nv+i)*8)), turn)) for i in range(nv)]
                st = [struct.unpack_from('<2f', d, osf+ost+i*8) for i in range(nv)]
                corners = [((v[k][0], v[k][1]*side, v[k][2]), st[k], '') for t in range(ntr) for k in struct.unpack_from('<3i', d, osf+otri+t*12)]
                parts.append((shader, name, corners))
                osf += end
            faces = lambda parts: [[c[0] for c in cs[i:i+3]] for _, _, cs in parts for i in range(0, len(cs), 3)]
            arm, at, mirrored = free_arm(faces(parts), (hand[0], hand[1]*side, hand[2]), middle*side), 0, []
            for shader, name, corners in parts:
                left_in = [c for i in range(0, len(corners), 3) if at + i//3 not in arm for c in corners[i:i+3]]
                at += len(corners) // 3
                if side < 0:                                    # folding y over turned every face inside out
                    left_in = [c for i in range(0, len(left_in), 3) for c in (left_in[i], left_in[i+2], left_in[i+1])]
                both = mirror_half(left_in, middle*side)
                both = [((p[0], p[1]*side, p[2]), uv, j) for p, uv, j in both]
                if side < 0:
                    both = [c for i in range(0, len(both), 3) for c in (both[i], both[i+2], both[i+1])]
                mirrored.append((shader, name, both))
            parts = mirrored
            drop = loose_hand([[(p[0], p[1]*side, p[2]) for p in t] for t in faces(parts)], hand[0], middle*side)
            surfs, at = [], 0
            for shader, name, both in parts:
                left_in = [c for i in range(0, len(both), 3) if at + i//3 not in drop for c in both[i:i+3]]
                at += len(both) // 3
                if not left_in: continue
                n = normals(left_in)
                body = [(p, n[p], uv) for p, uv, j in left_in]
                surfs += [(shader, body[i:i+900], name) for i in range(0, len(body), 900)]
            if arm or drop: print('%s: cut %d + %d faces of the reaching hand' % (folder.split('/')[-1], len(arm), len(drop)))
            # the second hand: the first one's place and aim, seen in the mirror
            flip = lambda q: (q[0], -q[1], q[2])                     # a direction
            fwd, upv = flip(ax[0:3]), flip(ax[6:9])
            left = (upv[1]*fwd[2]-upv[2]*fwd[1], upv[2]*fwd[0]-upv[0]*fwd[2], upv[0]*fwd[1]-upv[1]*fwd[0])
            out_tags = [(k, o, a) for k, (o, a) in tags.items()] + [('tag_weapon2', (hand[0], 2*middle - hand[1], hand[2]), fwd + left + upv)]
            write_md3(os.path.join(WORK, folder, 'upper_akimbo.md3'), surfs, out_tags)
            done.append(folder.split('/')[-1])
        except (KeyError, IndexError, ValueError, AssertionError, struct.error) as e:
            skipped.append((folder.split('/')[-1], repr(e)))
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for base, _, names in os.walk(WORK):
            for f in names:
                p = os.path.join(base, f); z.write(p, os.path.relpath(p, WORK).replace('\\', '/'))
    print('wrote', out, len(done), 'fighters:', ' '.join(done))
    if skipped: print('skipped:', skipped)


if __name__ == '__main__':
    build(sys.argv[1] if len(sys.argv) > 1 else DEMO + 'zz_dualpose.pk3')
