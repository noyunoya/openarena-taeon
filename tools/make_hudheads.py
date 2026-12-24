"""Portrait heads without the neck stub: the status bar shows a head with no body to hide the neck in.
   python -I tools/make_hudheads.py [out.pk3]        (default: the demo's baseoa/zz_hudheads.pk3)
Writes models/players/<name>/head_hud.md3, which our cgame draws in the status bar; the body keeps head.md3."""
import os, sys, glob, shutil, struct, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from q3write import write_md3
from make_mhguns import normals, DEMO
WORK = os.path.join(ROOT, 'work', 'mhguns', 'hud')
# fighter: faces reaching below this height are the neck
NECK = {'ironranger': 2.5, 'ironsnout': 2.5, 'ironvisor': 2.5, 'krusade': 2.5}


def build(out):
    files = {}
    for p in sorted(glob.glob(DEMO + '*.pk3')):
        if os.path.basename(p) == os.path.basename(out): continue
        z = zipfile.ZipFile(p)
        for n in z.namelist(): files[n.lower()] = (z, n)
    shutil.rmtree(WORK, ignore_errors=True)
    for name, cut in NECK.items():
        z, n = files['models/players/%s/head.md3' % name]
        d = z.read(n)
        nf, nt, ns = struct.unpack_from('<3i', d, 76); otg, osf = struct.unpack_from('<2i', d, 96)
        tags = [(d[o:o+64].split(b'\0')[0].decode(), struct.unpack_from('<3f', d, o+64), struct.unpack_from('<9f', d, o+76))
                for o in (otg + i*112 for i in range(nt))]
        surfs = []
        for s in range(ns):
            surface = d[osf+4:osf+68].split(b'\0')[0].decode()
            _, _, nsh, nv, ntr, otri, osh, ost, oxyz, end = struct.unpack_from('<10i', d, osf+68)
            shader = d[osf+osh:osf+osh+64].split(b'\0')[0].decode(errors='replace') if nsh else ''
            v = [tuple(c/64 for c in struct.unpack_from('<3h', d, osf+oxyz+i*8)) for i in range(nv)]
            st = [struct.unpack_from('<2f', d, osf+ost+i*8) for i in range(nv)]
            corners = []
            for t in range(ntr):
                face = struct.unpack_from('<3i', d, osf+otri+t*12)
                if min(v[k][2] for k in face) >= cut: corners += [(v[k], st[k], '') for k in face]
            normal = normals(corners)
            body = [(p, normal[p], uv) for p, uv, j in corners]
            surfs += [(shader, body[i:i+900], surface) for i in range(0, len(body), 900)]
            osf += end
        write_md3(os.path.join(WORK, 'models', 'players', name, 'head_hud.md3'), surfs, tags)
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for base, _, names in os.walk(WORK):
            for f in names:
                p = os.path.join(base, f); z.write(p, os.path.relpath(p, WORK).replace('\\', '/'))
    print('wrote', out, ' '.join(NECK))


if __name__ == '__main__':
    build(sys.argv[1] if len(sys.argv) > 1 else DEMO + 'zz_hudheads.pk3')
