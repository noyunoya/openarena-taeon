"""The temple map's own fighters, built from OpenArena's GPL models: an obsidian, up-armoured Skelebot and a
strogg-like Space Marine (half a human head in a respirator, a gatling for an arm).  New skins, and real extra
geometry welded to the old meshes so it moves with them.

python -I tools/make_temple_models.py  ->  work/temple/temple_models.pk3  (not installed anywhere by itself)
"""
import glob, io, math, os, random, struct, sys, zipfile
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

SOURCE = 'C:/Games/openarena-demo/baseoa/'
OUT = 'work/temple/temple_models.pk3'

FILES = {}
for _p in sorted(glob.glob(SOURCE + '*.pk3'), key=str.upper):
    _z = zipfile.ZipFile(_p)
    for _n in _z.namelist():
        FILES[_n.lower()] = (_z, _n)


def read(name):
    z, n = FILES[name.lower()]
    return z.read(n)


def picture(stem):
    for ext in ('.tga', '.jpg', '.png'):
        if stem + ext in FILES:
            return Image.open(io.BytesIO(read(stem + ext))).convert('RGB')
    raise KeyError(stem)


# ---- little vector things --------------------------------------------------------------------------

add = lambda a, b: tuple(x + y for x, y in zip(a, b))
sub = lambda a, b: tuple(x - y for x, y in zip(a, b))
mul = lambda a, k: tuple(x * k for x in a)
dot = lambda a, b: sum(x * y for x, y in zip(a, b))
cross = lambda a, b: (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
unit = lambda a: mul(a, 1 / (math.sqrt(dot(a, a)) or 1))
mean = lambda pts: mul(tuple(map(sum, zip(*pts))), 1 / len(pts))


# ---- md3 ------------------------------------------------------------------------------------------

def normal_of(code):
    lat, lng = (code >> 8) * math.tau / 255, (code & 255) * math.tau / 255
    return (math.cos(lat) * math.sin(lng), math.sin(lat) * math.sin(lng), math.cos(lng))


def code_of(n):
    n = unit(n)
    lng = int(round(math.acos(max(-1, min(1, n[2]))) * 255 / math.tau)) & 255
    lat = int(round(math.atan2(n[1], n[0]) * 255 / math.tau)) & 255
    return lat << 8 | lng


class Md3:
    def __init__(self, data):
        self.name = data[8:72]
        nframes, ntags, nsurf = struct.unpack_from('<3i', data, 76)
        oframes, otags, osurf = struct.unpack_from('<3i', data, 92)
        self.nframes, self.ntags = nframes, ntags
        self.frames = data[oframes:oframes + 56 * nframes]
        self.tags = data[otags:otags + 112 * ntags * nframes]
        self.surfaces, o = {}, osurf
        for _ in range(nsurf):
            name = data[o + 4:o + 68].split(b'\0')[0].decode()
            _, _, nv, nt, ot, _, ost, ov, end = struct.unpack_from('<9i', data, o + 72)
            raw = [[struct.unpack_from('<3hH', data, o + ov + (f * nv + i) * 8) for i in range(nv)] for f in range(nframes)]
            self.surfaces[name] = {
                'pos': [[(x / 64, y / 64, z / 64) for x, y, z, _ in fr] for fr in raw],
                'normal': [[n for *_, n in fr] for fr in raw],
                'uv': [struct.unpack_from('<2f', data, o + ost + 8 * i) for i in range(nv)],
                'tris': [struct.unpack_from('<3i', data, o + ot + 12 * i) for i in range(nt)]}
            o += end

    def write(self):
        blobs = []
        for name, s in self.surfaces.items():
            nv, nt = len(s['uv']), len(s['tris'])
            tris = b''.join(struct.pack('<3i', *t) for t in s['tris'])
            uv = b''.join(struct.pack('<2f', *t) for t in s['uv'])
            xyz = b''.join(struct.pack('<3hH', *(int(round(c * 64)) for c in p), n)
                           for pos, nor in zip(s['pos'], s['normal']) for p, n in zip(pos, nor))
            a = 108
            b = a + 68
            c = b + len(tris)
            d = c + len(uv)
            blobs.append(b'IDP3' + name.encode().ljust(64, b'\0') + struct.pack('<10i', 0, self.nframes, 1, nv, nt, b, a, c, d, d + len(xyz))
                         + b''.ljust(68, b'\0') + tris + uv + xyz)
        frames = 108
        tags = frames + len(self.frames)
        surf = tags + len(self.tags)
        body = b''.join(blobs)
        head = b'IDP3' + struct.pack('<i', 15) + self.name + struct.pack('<9i', 0, self.nframes, self.ntags, len(blobs), 0,
                                                                        frames, tags, surf, surf + len(body))
        return head + self.frames + self.tags + body

    def drop(self, surface, gone):
        """take the pieces (whole connected shells) named by gone(points) out of a surface, judged in frame gone[0]"""
        s, frame, test = self.surfaces[surface], gone[0], gone[1]
        key = [tuple(round(c, 1) for c in p) for p in s['pos'][frame]]
        parent = {k: k for k in key}

        def find(k):
            while parent[k] != k:
                parent[k] = parent[parent[k]]
                k = parent[k]
            return k
        for t in s['tris']:
            a = find(key[t[0]])
            for v in t[1:]:
                parent[find(key[v])] = a
        shells = {}
        for i, k in enumerate(key):
            shells.setdefault(find(k), []).append(i)
        out = {i for shell in shells.values() if test([s['pos'][frame][i] for i in shell]) for i in shell}
        keep = [i for i in range(len(key)) if i not in out]
        place = {old: new for new, old in enumerate(keep)}
        s['tris'] = [tuple(place[v] for v in t) for t in s['tris'] if not out & set(t)]
        s['uv'] = [s['uv'][i] for i in keep]
        s['pos'] = [[fr[i] for i in keep] for fr in s['pos']]
        s['normal'] = [[fr[i] for i in keep] for fr in s['normal']]
        print('  removed', len(out), 'vertices from', surface)

    def shell(self, surface, source, keep, frame, thick, colour):
        """armour grown from the body itself: the triangles keep() picks (judged in 'frame'), lifted off along the
        skin's own normals, with a lip turned back down to it.  It bends exactly as the body does."""
        src = self.surfaces[source]
        pos = src['pos'][frame]
        tris = [t for t in src['tris'] if keep(mean([pos[v] for v in t]))]
        if not tris:
            print('  nothing to armour on', source)
            return
        key = lambda v: tuple(round(c, 1) for c in pos[v])
        first, around = {}, {}
        for t in tris:
            for v in t:
                first.setdefault(key(v), v)
        edges = {}
        for t in tris:
            for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
                k = frozenset((key(a), key(b)))
                edges[k] = None if k in edges else (key(a), key(b))
        order = list(first)
        index = {k: i for i, k in enumerate(order)}
        dest = self.surfaces.setdefault(surface, {'pos': [[] for _ in range(self.nframes)],
                                                  'normal': [[] for _ in range(self.nframes)], 'uv': [], 'tris': []})
        base, n = len(dest['uv']), len(order)
        for f in range(self.nframes):
            normals = {k: [0, 0, 0] for k in order}
            for i in range(len(src['uv'])):                      # one smooth normal where seams split a corner
                k = key(i)
                if k in normals:
                    normals[k] = add(normals[k], normal_of(src['normal'][f][i]))
            for lift in (thick, -.15):
                for k in order:
                    nor = unit(normals[k])
                    dest['pos'][f].append(add(src['pos'][f][first[k]], mul(nor, lift)))
                    dest['normal'][f].append(code_of(nor))
        for lift in range(2):
            dest['uv'] += [(colour + .09 * math.sin(i * 2.4), .5 + .45 * math.cos(i * 1.7)) for i in range(n)]
        for t in tris:
            dest['tris'].append(tuple(base + index[key(v)] for v in t))
        for edge in edges.values():
            if edge:
                a, b = (base + index[k] for k in edge)
                dest['tris'] += [(a, a + n, b + n), (a, b + n, b)]

    def slim(self, k):
        """narrower from side to side, the joints between the parts with it"""
        for s in self.surfaces.values():
            s['pos'] = [[(x, y * k, z) for x, y, z in fr] for fr in s['pos']]
        tags = bytearray(self.tags)
        for n in range(len(tags) // 112):
            y, = struct.unpack_from('<f', tags, n * 112 + 68)
            struct.pack_into('<f', tags, n * 112 + 68, y * k)
        self.tags = bytes(tags)

    def deflate(self, d, spare=()):
        """every surface drawn in towards its own middle by d units, so limbs thin while the joints stay put;
        points sharing a spot move together, so no seam opens.  spare = (surface, frame, centre, radius): places
        left their own size (thinned fingers turn to spikes)"""
        for name, s in self.surfaces.items():
            keep = [1.0] * len(s['uv'])
            for surface, frame, centre, radius in spare:
                if surface == name:
                    keep = [min(k, max(0.0, min(1.0, (math.dist(q, centre) - radius) / 3))) for k, q in zip(keep, s['pos'][frame])]
            shared = {}
            for i, p in enumerate(s['pos'][0]):
                shared.setdefault(tuple(round(c * 8) for c in p), []).append(i)
            for pos, nor in zip(s['pos'], s['normal']):
                for same in shared.values():
                    way = tuple(sum(c) for c in zip(*(normal_of(nor[i]) for i in same)))
                    if dot(way, way) < 1e-6:
                        continue
                    step = mul(unit(way), -d * min(keep[i] for i in same))
                    for i in same:
                        pos[i] = add(pos[i], step)

    def pieces(self, surface, frame):
        """the surface's separate shells, as lists of vertex numbers"""
        s = self.surfaces[surface]
        key = [tuple(round(c, 1) for c in p) for p in s['pos'][frame]]
        parent = {k: k for k in key}

        def find(k):
            while parent[k] != k:
                parent[k] = parent[parent[k]]
                k = parent[k]
            return k
        for t in s['tris']:
            a = find(key[t[0]])
            for v in t[1:]:
                parent[find(key[v])] = a
        out = {}
        for i, k in enumerate(key):
            out.setdefault(find(k), []).append(i)
        return list(out.values())

    def nudge(self, surface, verts, frame, move):
        """shift some vertices by 'move' as seen in 'frame', turning with them in every other frame"""
        pos = self.surfaces[surface]['pos']
        pts = [pos[frame][i] for i in verts]
        a = verts[0]
        b = max(verts, key=lambda i: math.dist(pos[frame][i], pos[frame][a]))
        line = unit(sub(pos[frame][b], pos[frame][a]))
        c = max(verts, key=lambda i: math.hypot(*cross(line, sub(pos[frame][i], pos[frame][a]))))
        ref = (surface, a, b, c)
        _, axes = self.basis(ref, frame)
        local = tuple(dot(move, x) for x in axes)
        shifted = []
        for f in range(self.nframes):
            _, axes = self.basis(ref, f)
            shifted.append(add(add(mul(axes[0], local[0]), mul(axes[1], local[1])), mul(axes[2], local[2])))
        for f in range(self.nframes):
            for i in verts:
                pos[f][i] = add(pos[f][i], shifted[f])

    def reshape(self, surface, verts, frame, change):
        """give some vertices a new shape: change(point) -> point as seen in 'frame'; the difference turns with the
        part in every other frame"""
        pos = self.surfaces[surface]['pos']
        base = pos[frame]
        a = verts[0]
        b = max(verts, key=lambda i: math.dist(base[i], base[a]))
        line = unit(sub(base[b], base[a]))
        c = max(verts, key=lambda i: math.hypot(*cross(line, sub(base[i], base[a]))))
        ref = (surface, a, b, c)
        _, axes = self.basis(ref, frame)
        moves = {i: tuple(dot(sub(change(base[i]), base[i]), x) for x in axes) for i in verts}
        turns = [self.basis(ref, f)[1] for f in range(self.nframes)]          # all read before anything moves
        for f, axes in enumerate(turns):
            for i, d in moves.items():
                pos[f][i] = add(pos[f][i], add(add(mul(axes[0], d[0]), mul(axes[1], d[1])), mul(axes[2], d[2])))

    # -- new parts, rigid on whatever is nearest ----------------------------------------------------

    def anchor(self, at, frame, where=None):
        """three vertices of one surface around 'at' that will carry whatever is hung there"""
        best = None
        for name, s in self.surfaces.items():
            if where and name not in where:
                continue
            if name.startswith('x_'):
                continue
            for i, p in enumerate(s['pos'][frame]):
                d = math.dist(p, at)
                if best is None or d < best[0]:
                    best = (d, name, i)
        _, name, i = best
        pts = self.surfaces[name]['pos'][frame]
        near = sorted(range(len(pts)), key=lambda k: math.dist(pts[k], pts[i]))
        j = next(k for k in near if math.dist(pts[k], pts[i]) > .8)
        line = unit(sub(pts[j], pts[i]))
        k = next(k for k in near if math.dist(pts[k], pts[i]) > .8 and math.hypot(*cross(line, sub(pts[k], pts[i]))) > .7)
        return name, i, j, k

    def basis(self, ref, frame):
        name, i, j, k = ref
        p = self.surfaces[name]['pos'][frame]
        x = unit(sub(p[j], p[i]))
        z = unit(cross(x, sub(p[k], p[i])))
        return p[i], (x, cross(z, x), z)

    def attach(self, surface, mesh, at, frame, where=None):
        """mesh = (points, normals, uvs, tris) given as they should look in 'frame'"""
        points, normals, uvs, tris = mesh
        ref = self.anchor(at, frame, where)
        o, axes = self.basis(ref, frame)
        local = [tuple(dot(sub(p, o), a) for a in axes) for p in points]
        turned = [tuple(dot(n, a) for a in axes) for n in normals]
        s = self.surfaces.setdefault(surface, {'pos': [[] for _ in range(self.nframes)],
                                               'normal': [[] for _ in range(self.nframes)], 'uv': [], 'tris': []})
        base = len(s['uv'])
        for f in range(self.nframes):
            o, axes = self.basis(ref, f)
            back = lambda v: add(add(mul(axes[0], v[0]), mul(axes[1], v[1])), mul(axes[2], v[2]))
            s['pos'][f] += [add(o, back(v)) for v in local]
            s['normal'][f] += [code_of(back(v)) for v in turned]
        s['uv'] += uvs
        s['tris'] += [tuple(base + v for v in t) for t in tris]


# ---- shapes to hang on them ------------------------------------------------------------------------

# the parts texture: four stripes
STEEL, DARK, RED, FLESH = .125, .375, .625, .875


def facet(out, pts, colour, centre):
    """a flat face, wound and lit to face away from 'centre'"""
    points, normals, uvs, tris = out
    n = unit(cross(sub(pts[2], pts[0]), sub(pts[1], pts[0])))            # the game's front faces wind this way
    if dot(n, sub(mean(pts), centre)) < 0:
        pts, n = pts[::-1], mul(n, -1)
    base = len(points)
    for i, p in enumerate(pts):
        points.append(p); normals.append(n)
        uvs.append((colour + (.08 if i % 2 else -.08), (i % 3) / 2.2))
    for i in range(1, len(pts) - 1):
        tris.append((base, base + i, base + i + 1))


def ring(at, axis, r, sides, twist=0.0):
    a = unit(cross(axis, (0, 0, 1) if abs(unit(axis)[2]) < .9 else (1, 0, 0)))
    b = unit(cross(axis, a))
    return [add(at, add(mul(a, r * math.cos(twist + i * math.tau / sides)), mul(b, r * math.sin(twist + i * math.tau / sides))))
            for i in range(sides)]


def tube(p, q, r, colour, sides=6, r2=None, out=None):
    out = out if out is not None else ([], [], [], [])
    axis, centre = sub(q, p), mul(add(p, q), .5)
    a, b = ring(p, axis, r, sides), ring(q, axis, r if r2 is None else max(r2, .02), sides)
    for i in range(sides):
        j = (i + 1) % sides
        facet(out, [a[i], a[j], b[j], b[i]], colour, centre)
    facet(out, a, colour, centre)
    facet(out, b, colour, centre)
    return out


def spike(p, q, r, colour, out=None):
    return tube(p, q, r, colour, 4, .02, out)


def curve(path, r0, r1, colour, sides=10, out=None):
    """a smoothly shaded horn or bar bending through 'path', thick at the start"""
    out = out if out is not None else ([], [], [], [])
    points, normals, uvs, tris = out
    pts = []                                                       # a rounded line through the given places
    for i in range(len(path) - 1):
        a, b, c, d = path[max(i - 1, 0)], path[i], path[i + 1], path[min(i + 2, len(path) - 1)]
        for k in range(4):
            t = k / 4
            pts.append(tuple(.5 * (2 * b[j] + (c[j] - a[j]) * t + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * t * t
                                   + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * t ** 3) for j in range(3)))
    pts.append(path[-1])
    base = len(points)
    for i, p in enumerate(pts):
        along = unit(sub(pts[min(i + 1, len(pts) - 1)], pts[max(i - 1, 0)]))
        u = unit(cross(along, (0, 0, 1) if abs(along[2]) < .9 else (1, 0, 0)))
        v = cross(along, u)
        r = r0 + (r1 - r0) * i / (len(pts) - 1)
        for k in range(sides):
            n = add(mul(u, math.cos(k * math.tau / sides)), mul(v, math.sin(k * math.tau / sides)))
            points.append(add(p, mul(n, r))); normals.append(n)
            uvs.append((colour + .08 * math.sin(k * 1.9), i / len(pts)))
    for i in range(len(pts) - 1):
        for k in range(sides):
            a, b = base + i * sides + k, base + i * sides + (k + 1) % sides
            tris += [(a, a + sides, b + sides), (a, b + sides, b)]
    for ring_start, flip in ((base, False), (base + (len(pts) - 1) * sides, True)):
        for k in range(1, sides - 1):
            t = (ring_start, ring_start + k, ring_start + k + 1)
            tris.append(t[::-1] if flip else t)
    return out


def dome(centre, rx, ry, rz, colour, out=None, sides=16, rows=6, skirt=-.35):
    """a smooth rounded cap, a little more than half an egg, so it wraps what it sits on"""
    out = out if out is not None else ([], [], [], [])
    points, normals, uvs, tris = out
    base = len(points)
    for r in range(rows + 1):
        lat = skirt + (math.pi / 2 - skirt) * r / rows
        for k in range(sides):
            a = k * math.tau / sides
            d = (math.cos(lat) * math.cos(a), math.cos(lat) * math.sin(a), math.sin(lat))
            points.append(add(centre, (d[0] * rx, d[1] * ry, d[2] * rz)))
            normals.append(unit((d[0] / rx, d[1] / ry, d[2] / rz)))
            uvs.append((colour + .08 * math.sin(k * 1.9), r / (rows + 1)))
    for r in range(rows):
        for k in range(sides):
            a, b = base + r * sides + k, base + r * sides + (k + 1) % sides
            tris += [(a, a + sides, b + sides), (a, b + sides, b)]
    return out


def plate(corners, out_dir, thick, colour, out=None):
    """a flat piece of armour: corners in order, pushed 'thick' along out_dir"""
    out = out if out is not None else ([], [], [], [])
    top = [add(c, mul(unit(out_dir), thick)) for c in corners]
    centre = mean(corners + top)
    facet(out, list(top), colour, centre)
    facet(out, list(corners), colour, centre)
    for i in range(len(corners)):
        j = (i + 1) % len(corners)
        facet(out, [corners[i], corners[j], top[j], top[i]], colour, centre)
    return out


def parts_texture(steel, dark, red, flesh):
    rng = random.Random(5)
    im = Image.new('RGB', (256, 64))
    d = ImageDraw.Draw(im)
    for i, c in enumerate((steel, dark, red, flesh)):
        for x in range(i * 64, i * 64 + 64):
            for y in range(64):
                k = rng.uniform(.75, 1.2) if i != 2 else rng.uniform(.9, 1.1)
                d.point((x, y), fill=tuple(min(255, int(v * k)) for v in c))
    for _ in range(40):                                              # sinew in the flesh, scratches in the steel
        x, y = rng.randrange(192, 250), rng.randrange(64)
        d.line((x, y, x + rng.randint(3, 12), y + rng.randint(-4, 4)), fill=rng.choice(((60, 6, 8), (170, 90, 80))))
        x, y = rng.randrange(0, 56), rng.randrange(64)
        d.line((x, y, x + rng.randint(3, 9), y), fill=(150, 154, 160))
    return im


# ---- painting by where on the body a texel is -------------------------------------------------------

def paint(im, md3, surface, frame, colour):
    """colour(position, (r, g, b)) -> (r, g, b) or None, for every texel the surface uses"""
    s, px = md3.surfaces[surface], im.load()
    was = im.copy().load()                  # read the untouched picture: neighbouring triangles overlap a little
    w, h = im.size
    for tri in s['tris']:
        uv = [(s['uv'][v][0] * w, s['uv'][v][1] * h) for v in tri]
        pos = [s['pos'][frame][v] for v in tri]
        (x0, y0), (x1, y1), (x2, y2) = uv
        area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(area) < 1e-6:
            continue
        for y in range(int(min(y0, y1, y2)) - 1, int(max(y0, y1, y2)) + 2):
            for x in range(int(min(x0, x1, x2)) - 1, int(max(x0, x1, x2)) + 2):
                b = ((x + .5 - x0) * (y2 - y0) - (x2 - x0) * (y + .5 - y0)) / area
                c = ((x1 - x0) * (y + .5 - y0) - (x + .5 - x0) * (y1 - y0)) / area
                if b < -.04 or c < -.04 or b + c > 1.04:
                    continue
                at = tuple(pos[0][k] + b * (pos[1][k] - pos[0][k]) + c * (pos[2][k] - pos[0][k]) for k in range(3))
                new = colour(at, was[x % w, y % h])
                if new:
                    px[x % w, y % h] = tuple(max(0, min(255, int(v))) for v in new)


def blotch(at, scale, seed):
    """smooth noise in space, so patches carry across texture seams"""
    def corner(i, j, k):
        return ((i * 73856093 ^ j * 19349663 ^ k * 83492791 ^ seed * 2654435761) % 1009) / 1009
    p = [c / scale for c in at]
    i = [math.floor(c) for c in p]
    f = [c - b for c, b in zip(p, i)]
    f = [t * t * (3 - 2 * t) for t in f]
    total = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                total += corner(i[0] + dx, i[1] + dy, i[2] + dz) * (f[0] if dx else 1 - f[0]) * (f[1] if dy else 1 - f[1]) * (f[2] if dz else 1 - f[2])
    return total


# ---- the obsidian Skelebot --------------------------------------------------------------------------

def obsidian_paint(rgb):
    r, g, b = rgb
    if b > 190 and g > 140 and r < 150:                                  # its blue lamps burn red now
        return (255, 46 + r // 3, 20)
    lum = .3 * r + .59 * g + .11 * b
    gloss = max(0, lum - 105) * 1.45
    base = 6 + lum * .13
    return (base + gloss * .86, base * .93 + gloss * .82, base * 1.35 + gloss * 1.02)


def obsidian(pack):
    base = 'models/players/skelebot/'
    stand = 175 - 1
    upper, head, lower = (Md3(read(base + p + '.md3')) for p in ('upper', 'head', 'lower'))
    cfg = [int(l.split()[0]) for l in read(base + 'animation.cfg').decode('latin-1').splitlines() if l.strip()[:1].isdigit()]
    stand = cfg[11]
    idle = cfg[22] - (cfg[13] - cfg[6])

    skins = {}
    for n in ('skin1', 'skin2'):
        im = picture(base + n)
        im.putdata([tuple(int(min(255, v)) for v in obsidian_paint(c)) for c in im.getdata()])
        skins[n] = im
    for md3, frame in ((upper, stand), (lower, idle)):                   # thin veins of heat through the glass
        for surface in list(md3.surfaces):
            tex = skins['skin2' if surface == 'u_arms' else 'skin1']
            paint(tex, md3, surface, frame,
                  lambda at, c: (min(255, c[0] + 120), c[1] + 14, c[2]) if abs(blotch(at, 2.6, 11) - .5) < .012 else None)

    # horns, crest and eyes: curved, and rooted inside the skull so they grow from it
    skull = head.surfaces['h_head']['pos'][0]
    top = max(skull, key=lambda p: p[2])
    front = max(p[0] for p in skull)
    mid = mean(skull)
    for side in (-1, 1):
        root = max((p for p in skull if p[1] * side > 1 and p[2] > top[2] - 4), key=lambda p: p[1] * side)
        inside = add(root, mul(unit(sub(mid, root)), .9))
        head.attach('x_extra', curve([inside, root, add(root, (-.9, side * 1.5, 1.4)), add(root, (-.4, side * 2.0, 3.3)),
                                      add(root, (1.3, side * 1.6, 4.8))], 1.0, .06, DARK), root, 0)
        eye = [p for p in skull if p[0] > front - 2.2 and .5 < p[1] * side < 2.2 and 1 < p[2] < top[2] - 3]
        if eye:
            e = mean(eye)
            head.attach('x_extra', tube((front - 1.5, side * 1.05, e[2]), (front - .35, side * 1.05, e[2]), .42, RED, 8), e, 0)
    for k in range(3):                                                    # a swept crest down the skull
        x = top[0] + 1.6 - k * 1.7
        root = (x, 0, top[2] - .9 - k * .5)
        head.attach('x_extra', curve([root, add(root, (-.3, 0, 1.3)), add(root, (-1.3, 0, 2.3 - k * .3)), add(root, (-2.6, 0, 2.6 - k * .4))],
                                     .55, .05, STEEL), root, 0)

    # armour grown off the body: breastplate, shoulders, forearms and shins
    torso = upper.surfaces['u_torso']['pos'][stand]
    zs = [p[2] for p in torso]
    low, span = min(zs), max(zs) - min(zs)
    chest = max(p[0] for p in torso if .35 < (p[2] - low) / span < .75)
    upper.shell('x_extra', 'u_torso', lambda c: c[0] > chest - 2.6 and .42 < (c[2] - low) / span < .8, stand, .28, DARK)
    for side in (-1, 1):
        lamp = (chest + .1, side * 1.6, low + span * .6)
        upper.attach('x_extra', curve([lamp, add(lamp, (.8, 0, 0))], .6, .42, RED), lamp, stand, ('u_torso',))
    arms = upper.surfaces['u_arms']['pos'][stand]
    for side in (-1, 1):
        mine = [p for p in arms if p[1] * side > 4]
        high, bottom = max(p[2] for p in mine), min(p[2] for p in mine)
        upper.shell('x_extra', 'u_arms', lambda c: c[1] * side > 4 and bottom + 3 < c[2] < bottom + 8, stand, .25, DARK)
        cap = [p for p in mine if p[2] > high - 3.5]
        lo = [min(p[i] for p in cap) for i in range(3)]
        hi = [max(p[i] for p in cap) for i in range(3)]
        c = tuple((a + b) / 2 for a, b in zip(lo, hi))
        half = [(b - a) / 2 for a, b in zip(lo, hi)]                     # one rounded pauldron that swallows the joint
        shoulder = (c[0], c[1], high - 2.4)
        upper.attach('x_extra', dome(shoulder, half[0] + .15, half[1] + .15, 2.3, DARK), shoulder, stand, ('u_arms',))
        upper.attach('x_extra', curve([add(shoulder, (half[0] + .3, 0, -.6)), add(shoulder, (0, side * (half[1] + .45), -.8)),
                                       add(shoulder, (-half[0] - .3, 0, -.6))], .28, .28, RED), shoulder, stand, ('u_arms',))
        for k, x in enumerate((1.3, -.4, -2.1)):                           # horns growing out of the pauldron
            root = (c[0] + x, c[1] + side * .7, high - .6)
            upper.attach('x_extra', curve([add(root, (0, 0, -1.2)), add(root, (-.2, side * .6, .9)), add(root, (-.9, side * 1.5, 1.9)),
                                           add(root, (-1.9, side * 2.3, 2.4 - k * .3))], .85, .05, DARK), root, stand, ('u_arms',))
        fore = [p for p in mine if bottom + 3 < p[2] < bottom + 9]
        if fore:
            f = mean(fore)
            edge = max(p[1] * side for p in fore) * side
            root = (f[0], edge - side * .7, f[2] - 1.4)
            upper.attach('x_extra', curve([root, add(root, (-.6, side * 1.0, 1.4)), add(root, (-2.2, side * 1.3, 3.0)),
                                           add(root, (-4.4, side * 1.2, 3.8))], .7, .05, DARK), root, stand, ('u_arms',))
    legs = lower.surfaces['l_legs']['pos'][idle]
    floor = min(p[2] for p in legs)
    for side in (-1, 1):
        shin = [p for p in legs if p[1] * side > .5 and floor + 5 < p[2] < floor + 13]
        x, y = max(p[0] for p in shin), mean(shin)[1]
        lower.shell('x_extra', 'l_legs', lambda c: c[1] * side > .5 and floor + 4.5 < c[2] < floor + 13 and c[0] > x - 2.4, idle, .25, DARK)
        root = (x - .9, y, floor + 11.6)
        lower.attach('x_extra', dome(add(root, (0, 0, -.4)), 1.25, 1.35, 1.5, DARK), root, idle)
        lower.attach('x_extra', curve([root, add(root, (1.3, 0, .5)), add(root, (2.2, 0, 1.9)), add(root, (2.3, 0, 3.4))], .65, .05, DARK),
                     root, idle)

    dest = 'models/players/obsidian/'
    pack.writestr(dest + 'animation.cfg', read(base + 'animation.cfg'))
    for n, im in skins.items():
        save(pack, dest + n + '.tga', im)
    save(pack, dest + 'parts.tga', parts_texture((96, 98, 116), (24, 22, 34), (255, 40, 16), (110, 30, 30)))
    icon(pack, dest, base, obsidian_paint)
    for low in FILES:                                                    # it keeps the Skelebot's own voice
        if low.startswith('sound/player/skelebot/') and low.endswith('.wav'):
            pack.writestr('sound/player/obsidian/' + low.rsplit('/', 1)[1], read(low))
    for part, md3 in (('upper', upper), ('head', head), ('lower', lower)):
        pack.writestr(dest + part + '.md3', md3.write())
        lines = []
        for surface in md3.surfaces:
            tex = 'parts' if surface == 'x_extra' else 'skin2' if surface in ('u_arms', 'h_head') else 'skin1'
            lines.append('%s,%s%s.tga' % (surface, dest, tex))
        pack.writestr(dest + part + '_default.skin', '\n'.join(lines) + '\ntag_head,\ntag_torso,\ntag_weapon,\n')


# ---- the strogg Space Marine ------------------------------------------------------------------------

def steel_paint(at, c, seed=3):
    """green paint off, bare worn metal on, rust where it pits"""
    r, g, b = c
    lum = .3 * r + .59 * g + .11 * b
    v = 30 + lum * .9 + (blotch(at, 1.1, seed) - .5) * 16
    out = (v * .93, v * .95, v * .84)
    rust = blotch(at, 3.4, seed + 1) * .7 + blotch(at, 1.2, seed + 2) * .3
    if rust > .74:
        k = min(.85, (rust - .6) * 7)
        out = tuple(o * (1 - k) + t * k for o, t in zip(out, (96 + lum * .5, 52 + lum * .25, 30 + lum * .12)))
    return out


def meat(at, c, seed=21):
    n = blotch(at, .8, seed)
    wet = max(0, blotch(at, .45, seed + 1) - .72) * 500
    return (92 + n * 110 + wet, 14 + n * 34 + wet * .7, 16 + n * 30 + wet * .7)


def strogg_legs(lower, idle, tex):
    """trousers: one piece from the belt down into his boots, the hips part of them; -> (boot picture, trouser picture)"""
    s = lower.surfaces['l_legs']
    P = list(s['pos'][idle])
    floor = min(p[2] for p in P)
    parent = list(range(len(P)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for t in s['tris']:
        for v in t[1:]:
            parent[find(v)] = find(t[0])
    shells = {}
    for i in range(len(P)):
        shells.setdefault(find(i), []).append(i)
    kinds = {}                                                  # (what, side) -> vertices
    for q in shells.values():
        low, high = min(P[i][2] for i in q) - floor, max(P[i][2] for i in q) - floor
        if mean([(*s['uv'][i], 0) for i in q])[1] > .47:        # the lower half of the picture is the legs
            what = 'shin' if low < 5 and high < 17.5 else 'knee' if high < 17.5 else 'thigh'
        else:
            what = 'hips' if low > 20 else 'boot'
        side = 0 if what == 'hips' else 1 if mean([P[i] for i in q])[1] > 0 else -1
        kinds.setdefault((what, side), []).extend(q)

    ramp = lambda v: max(0.0, min(1.0, v))
    hips_x = mean([P[i] for i in kinds['hips', 0]])[0]
    ankle, knee = {}, {}
    for side in (-1, 1):
        ankle[side] = mean([P[i] for i in kinds['shin', side] if P[i][2] - floor < 4.7])
        knee[side] = mean([P[i] for i in kinds['knee', side]])

    # the old hip plate and thigh tubes say how the new cloth must move, then they go
    def carrier(verts):
        a = verts[0]
        b = max(verts, key=lambda i: math.dist(P[i], P[a]))
        line = unit(sub(P[b], P[a]))
        c = max(verts, key=lambda i: math.hypot(*cross(line, sub(P[i], P[a]))))
        return 'l_legs', a, b, c

    def follow(ref):
        o0, x0 = lower.basis(ref, idle)
        frames = [lower.basis(ref, f) for f in range(lower.nframes)]

        def at(p, f):
            local = tuple(dot(sub(p, o0), x) for x in x0)
            o, x = frames[f]
            return add(o, add(add(mul(x[0], local[0]), mul(x[1], local[1])), mul(x[2], local[2])))
        return at
    pelvis = follow(carrier(kinds['hips', 0]))
    thighs = {side: follow(carrier(kinds['thigh', side])) for side in (-1, 1)}

    points, weights, legs_of, uvs, tris = [], [], [], [], []          # weight: 0 rides the hips, 1 the thigh

    def put(p, weight, leg, uv):
        points.append(p); weights.append(weight); legs_of.append(leg); uvs.append(uv)
        return len(points) - 1

    def join(upper_row, lower_row):
        for i in range(len(upper_row) - 1):
            a, b, c, d = upper_row[i], upper_row[i + 1], lower_row[i + 1], lower_row[i]
            tris.extend(((a, b, c), (a, c, d)))

    def half(side, h, deep, wide, j):                               # front middle, out round the side, to the back middle
        phi = math.pi * j / 8
        c, sn = math.cos(phi), math.sin(phi)
        return (hips_x + deep * math.copysign(abs(c) ** .75, c), side * wide * abs(sn) ** .75, floor + h)
    waist = ((34.0, 4.3, 4.6), (31.4, 4.5, 4.9), (27.4, 4.9, 5.7))       # height, half depth, half width
    for side in (-1, 1):
        rows = []
        for n, (h, deep, wide) in enumerate(waist):                  # the seat of the trousers
            rows.append([put(half(side, h, deep, wide, j), .22 * math.sin(math.pi * j / 8) if n == 2 else 0, side,
                             (.5 * (side > 0) + j / 16.5, (34.0 - h) / 6.6 * .2)) for j in range(9)])
        join(rows[0], rows[1]); join(rows[1], rows[2])

        # each leg: the lower edge of the seat plus the seam between the legs, run down to the knee
        deep, wide = waist[2][1:]
        ring = [half(side, waist[2][0], deep, wide, j) for j in range(9)]
        ring += [(hips_x - deep * .62, 0, floor + 24.4), (hips_x, 0, floor + 23.0), (hips_x + deep * .62, 0, floor + 24.4)]
        ride = [.22 * math.sin(math.pi * j / 8) for j in range(9)] + [0, 0, 0]
        angle = [math.radians(a) for a in [-40 + j * 32.5 for j in range(9)] + [247, 270, 293]]
        hip = (hips_x, side * 2.9, floor + 27)

        def tube_at(h, r, a):
            t = ramp((floor + h - knee[side][2]) / (hip[2] - knee[side][2]))
            cx, cy = (knee[side][k] + (hip[k] - knee[side][k]) * t for k in (0, 1))
            return (cx + r * 1.1 * math.cos(a), cy + side * r * math.sin(a), floor + h)
        levels = [(ring, ride)]
        for h, r, w in ((21.0, 2.85, .75), (17.6, 2.45, 1), (13.6, 1.85, 1)):
            levels.append(([tube_at(h, r, a) for a in angle], [w] * 12))
        rows = []
        for n, (loop, carry) in enumerate(levels):
            rows.append([put(loop[j % 12], carry[j % 12], side, (.5 * (side > 0) + j / 25, .24 + .75 * n / 3)) for j in range(13)])
        for upper_row, lower_row in zip(rows, rows[1:]):
            join(upper_row, lower_row)

    face_normal = lambda p, t: cross(sub(p[t[2]], p[t[0]]), sub(p[t[1]], p[t[0]]))      # the game's front faces
    for side in (-1, 1):                                             # turn each leg's cloth right side out
        mine = [n for n, t in enumerate(tris) if legs_of[t[0]] == side]
        volume = sum(dot(sub(mean([points[v] for v in tris[n]]), (hips_x, side * 2.9, floor + 24)),
                         face_normal(points, tris[n])) for n in mine)
        if volume < 0:
            for n in mine:
                tris[n] = (tris[n][0], tris[n][2], tris[n][1])

    spot = [tuple(round(c, 1) for c in p) for p in points]
    pos, normal = [], []
    for f in range(lower.nframes):
        now = []
        for p, w, side in zip(points, weights, legs_of):
            a, b = pelvis(p, f), thighs[side](p, f)
            now.append(tuple(x + (y - x) * w for x, y in zip(a, b)))
        sums = {}
        for t in tris:
            n = face_normal(now, t)
            for v in t:
                sums[spot[v]] = add(sums.get(spot[v], (0, 0, 0)), n)
        pos.append(now)
        normal.append([code_of(sums.get(k, (0, 0, 1))) for k in spot])

    for side in (-1, 1):
        def shin(p, ankle=ankle[side], knee=knee[side]):
            t = ramp((p[2] - floor - 2) / 12)
            cx, cy = (ankle[k] + (knee[k] - ankle[k]) * t for k in (0, 1))
            k = .64 + .27 * t
            x = p[0]
            if p[2] - floor > 11 and x > knee[0] + 1.2:                  # the old knee guard's point, laid flat
                x = knee[0] + 1.2 + (x - knee[0] - 1.2) * .3
            return (cx + (x - cx) * k, cy + (p[1] - cy) * k, p[2])
        lower.reshape('l_legs', kinds['shin', side], idle, shin)
        lower.reshape('l_legs', kinds['knee', side], idle,                    # the old knee points laid down flat
                      lambda p, c=knee[side]: (c[0] + (p[0] - c[0]) * (.62 if p[0] > c[0] else .86), c[1] + (p[1] - c[1]) * .86,
                                               c[2] + (p[2] - c[2]) * .72))
    lower.surfaces['x_pants'] = {'uv': uvs, 'tris': tris, 'pos': pos, 'normal': normal}
    gone = {i for (what, _), verts in kinds.items() if what in ('hips', 'thigh') for i in verts}
    keep = [i for i in range(len(P)) if i not in gone]
    place = {old: new for new, old in enumerate(keep)}
    s['tris'] = [tuple(place[v] for v in t) for t in s['tris'] if t[0] not in gone]
    s['uv'] = [s['uv'][i] for i in keep]
    s['pos'] = [[fr[i] for i in keep] for fr in s['pos']]
    s['normal'] = [[fr[i] for i in keep] for fr in s['normal']]
    kinds = {k: [place[i] for i in v] for k, v in kinds.items() if k[0] not in ('hips', 'thigh')}

    lum = lambda c: .3 * c[0] + .59 * c[1] + .11 * c[2]

    def cloth(at, c):
        x, y, h = at[0], abs(at[1]), at[2] - floor
        spot = (x, y, h)
        (ax, ay, az), (kx, ky, kz) = ankle[1], knee[1]
        if h < kz - floor:
            t = ramp((h - 2) / (kz - floor - 2))
            cx, cy = ax + (kx - ax) * t, ay + (ky - ay) * t
        else:
            t = ramp((h - kz + floor) / (floor + 27 - kz))
            cx, cy = kx + (hips_x - kx) * t, ky + (2.9 - ky) * t
        bunch = .25 + max(0, 1 - abs(h - 4.5) / 3.5) + max(0, 1 - abs(h - 14) / 5) + max(0, 1 - abs(h - 25) / 4) * .7
        crease = math.sin(h * 2.3 + blotch(spot, 2.2, 91) * 7 + x * .6) * 13 * bunch          # folds gather there
        weave = (blotch(spot, .2, 92) - .5) * 24
        k = .8 + lum(c) / 800
        base = (86 * k, 80 * k, 58 * k)
        outer = y > cy
        if 27.4 < h < 29.4:                                             # his belt, just under the armour
            if x > hips_x + 3.0 and y < 1.25:
                return (168, 146, 90) if y > .55 or abs(h - 28.4) > .55 else (70, 60, 40)
            base, crease = (40, 32, 24), 0
        elif 11.3 < h < 16.2 and x > kx + .7:                           # a doubled knee, stitched round
            base, crease = (58, 55, 43), crease * .4
            if (h < 11.7 or h > 15.8) and int(y * 2.6) % 2:
                base = (138, 128, 98)
        elif 17.5 < h < 22.5 and outer and abs(x - cx) < 1.7:           # thigh pocket and its flap
            base = (96 * k, 89 * k, 64 * k)
            if h > 21.2 or abs(x - cx) > 1.45 or h < 17.9:
                base = (50, 46, 34)
        elif y < .17 and 23.5 < h < 27.4:                               # fly and seat seams
            base = (48, 44, 32)
        elif outer and abs(x - cx) < .22 and h < 28:                    # the side seam
            base = (50, 46, 34)
        out = [v + crease + weave for v in base]
        if blotch(spot, 2.8, 93) > .68 or h < 3.5 + blotch(spot, 1.0, 94) * 3:     # mud, mostly round the ankles
            out = [v * .55 + m_ * .45 for v, m_ in zip(out, (78, 58, 38))]
        return tuple(out)

    def boot(at, c):
        h = at[2] - floor
        if h < 1.2:
            return (20, 19, 18)
        if at[0] > 5.6:                                                 # steel toes
            return steel_paint(at, c)
        v = 20 + lum(c) * .3 + (blotch(at, .5, 96) - .5) * 20
        return (v * 1.08, v, v * .9)

    tex = tex.resize((tex.width * 2, tex.height * 2), Image.LANCZOS)
    whole = s['tris']
    for colour, what in ((cloth, ('shin', 'knee')), (boot, ('boot',))):
        own = {i for (kind, _), verts in kinds.items() if kind in what for i in verts}
        s['tris'] = [t for t in whole if t[0] in own]
        paint(tex, lower, 'l_legs', idle, colour)
    s['tris'] = whole
    pants = Image.new('RGB', (512, 512), (78, 72, 52))
    paint(pants, lower, 'x_pants', idle, cloth)
    return tex, pants


def strogg(pack):
    base, face = 'models/players/smarine/', 'models/players/beret/'
    cfg = [int(l.split()[0]) for l in read(base + 'animation.cfg').decode('latin-1').splitlines() if l.strip()[:1].isdigit()]
    stand = cfg[11]
    idle = cfg[22] - (cfg[13] - cfg[6])
    upper, lower, head = Md3(read(base + 'upper.md3')), Md3(read(base + 'lower.md3')), Md3(read(face + 'head.md3'))
    torso_tex, legs_tex = picture(base + '2u_torso'), picture(base + '2l_legs')

    # no stacks on his back, and narrower: broad enough to be armoured, not a tank
    upper.drop('u_torso', (stand, lambda q: max(p[0] for p in q) < -3.5))
    upper.slim(.72)
    lower.slim(.85)
    # the gun arm sat clear of the shoulder: push it home into the socket
    P = upper.surfaces['u_torso']['pos'][stand]
    U = upper.surfaces['u_torso']['uv']
    arm = [q for q in upper.pieces('u_torso', stand) if mean([P[i] for i in q])[1] < -4 and max(U[i][0] % 1 for i in q) < .45]
    upper.nudge('u_torso', [i for q in arm for i in q], stand, (0, 1.0, -.5))
    P = upper.surfaces['u_torso']['pos'][stand]
    root = max((q for q in arm if max(P[i][0] for i in q) < 8), key=len)       # its shoulder end: down inside the socket
    for fr in upper.surfaces['u_torso']['pos']:
        cx, cy = (sum(fr[i][k] for i in root) / len(root) for k in range(2))
        low = min(fr[i][2] for i in root)
        for i in root:
            fr[i] = (cx + (fr[i][0] - cx) * .82, cy + (fr[i][1] - cy) * .82, low + (fr[i][2] - low) * .7)
    P = upper.surfaces['u_torso']['pos'][stand]
    others = [q for q in upper.pieces('u_torso', stand) if mean([P[i] for i in q])[1] > 3]
    left_arm = set(max(others, key=len))                                   # the arm he was born with
    pauldron = set(max((q for q in others if not set(q) & left_arm), key=len))
    # which vertices are the gun: they use the left strip of the torso picture
    s = upper.surfaces['u_torso']
    gun = [i for i, (u, v) in enumerate(s['uv']) if u % 1 < .39]
    pts = [s['pos'][stand][i] for i in gun]
    front = max(p[0] for p in pts)
    lip = [p for p in pts if p[0] > front - 4.5]                          # the whole mouth, not just its top edge
    muzzle = tuple((min(p[k] for p in lip) + max(p[k] for p in lip)) / 2 for k in range(3))
    rear = mean([p for p in pts if p[0] < min(q[0] for q in pts) + 4])
    axis = unit(sub(muzzle, rear))
    print('gun', len(gun), 'muzzle', [round(c, 1) for c in muzzle], 'rear', [round(c, 1) for c in rear])

    def gun_paint(at, c):
        lum = .3 * c[0] + .59 * c[1] + .11 * c[2]
        along = dot(sub(at, rear), axis)
        if along < 2.5 + (blotch(at, 1.0, 5) - .5) * 5:                # where it was stitched on
            return meat(at, c)
        v = 14 + lum * .34
        if int(along / 2.2) % 3 == 0:
            v *= 1.55                                                  # banding, so it reads as a gun and not a tube
        return (v, v * 1.02, v * 1.08)

    def body_paint(at, c):
        if math.dist(at, rear) < 3.6 + (blotch(at, 1.3, 9) - .5) * 4:
            return meat(at, c)
        return steel_paint(at, c)

    def arm_paint(at, c):
        lum = .3 * c[0] + .59 * c[1] + .11 * c[2]
        if at[2] < -2.5:                                                   # bracer and glove stay armour
            return steel_paint(at, c)
        if at[2] > 8.5 + (blotch(at, 1.0, 71) - .5) * 4 or -2.5 <= at[2] < -1.4:   # raw where metal bites in
            return meat(at, c)
        k = lum * .55 + 62 + (blotch(at, 1.8, 72) - .5) * 30
        return (k * 1.22, k * .91, k * .76)

    # paint the body first and the gun second, each over its own triangles only
    whole, gunset = s['tris'], set(gun)
    s['tris'] = [t for t in whole if not all(v in gunset for v in t)]
    paint(torso_tex, upper, 'u_torso', stand, body_paint)
    # the arm gets a picture of its own, so bare skin cannot bleed onto the chest
    arm_tris = [t for t in whole if all(v in left_arm for v in t)]
    s['tris'] = arm_tris
    arm_tex = torso_tex.copy()
    paint(arm_tex, upper, 'u_torso', stand, arm_paint)
    s['tris'] = [t for t in whole if all(v in gunset for v in t)]
    paint(torso_tex, upper, 'u_torso', stand, gun_paint)
    s['tris'] = whole
    legs_tex, pants_tex = strogg_legs(lower, idle, legs_tex)
    # split that arm off into its own surface, to carry its own picture
    used = sorted({v for t in arm_tris for v in t})
    place = {v: i for i, v in enumerate(used)}
    upper.surfaces['u_arm'] = {'uv': [s['uv'][v] for v in used], 'tris': [tuple(place[v] for v in t) for t in arm_tris],
                               'pos': [[fr[v] for v in used] for fr in s['pos']], 'normal': [[fr[v] for v in used] for fr in s['normal']]}
    drawn = set(arm_tris)
    s['tris'] = [t for t in s['tris'] if t not in drawn]
    # shoulders: not armour domes any more but the man's own, grown round what was bolted into them
    caps = sorted(pauldron)
    for fr in s['pos']:
        cx, cy, cz = (sum(fr[v][k] for v in caps) / len(caps) for k in range(3))
        low = min(fr[v][2] for v in caps)
        for v in caps:
            x, y, z = fr[v]
            fr[v] = (cx + (x - cx) * .74, cy + (y - cy) * .7 - .5, low + (z - low) * .7)

    def shoulder_paint(at, c):
        lum = .3 * c[0] + .59 * c[1] + .11 * c[2]
        metal = blotch(at, 2.4, 81)
        if metal > .6:                                                  # plates set into him
            return steel_paint(at, c)
        if metal > .582:
            return (112, 66, 58)
        k = lum * .45 + 74 + (blotch(at, 1.8, 72) - .5) * 30
        return (k * 1.22, k * .91, k * .76)
    keep = s['tris']
    s['tris'] = [t for t in keep if all(v in pauldron for v in t)]
    paint(arm_tex, upper, 'u_torso', stand, shoulder_paint)
    cap_tris = s['tris']
    s['tris'] = keep
    # the other shoulder, mirrored over the gun's socket
    P = s['pos'][stand]
    mesh, where = ([], [], [], []), {}
    for t in s['tris']:
        if all(v in pauldron for v in t):
            for v in (t[0], t[2], t[1]):                                    # mirrored, so wound the other way
                where[v] = len(mesh[0])
                n = normal_of(s['normal'][stand][v])
                mesh[0].append((P[v][0], -P[v][1], P[v][2])); mesh[1].append((n[0], -n[1], n[2])); mesh[2].append(s['uv'][v])
            mesh[3].append((where[t[0]], where[t[1]], where[t[2]]))
    print('  socket plate', len(mesh[3]), 'faces, arm', len(arm_tris))
    upper.attach('x_socket', mesh, (0, -8, 12), stand, ('u_torso',))
    for fr, nor in ((s['pos'], s['normal']),):                          # the left one carries the skin picture too
        cap_used = sorted({v for t in cap_tris for v in t})
        spot = {v: i for i, v in enumerate(cap_used)}
        upper.surfaces['x_cap'] = {'uv': [s['uv'][v] for v in cap_used], 'tris': [tuple(spot[v] for v in t) for t in cap_tris],
                                   'pos': [[f[v] for v in cap_used] for f in fr], 'normal': [[f[v] for v in cap_used] for f in nor]}
    s['tris'] = [t for t in s['tris'] if t not in set(cap_tris)]
    bolts = ([], [], [], [])
    for side in (-1, 1):                                                # rivets through the shoulder plates
        mid = mean([(P[v][0], side * abs(P[v][1]), P[v][2]) for v in pauldron])
        for i, v in enumerate(sorted(pauldron)):
            at = (P[v][0], side * abs(P[v][1]), P[v][2])
            if i % 7 == 0 and at[2] > mid[2]:
                way = unit(sub(at, mid))
                tube(sub(at, mul(way, .2)), add(at, mul(way, .55)), .34, STEEL, 6, out=bolts)
    upper.attach('x_bolts', bolts, (0, -8, 12), stand, ('u_torso',))
    socket = tube((.2, -5.8, 9.8), (.2, -8.0, 9.6), 2.9, DARK, 10)          # the socket the gun arm plugs into
    tube((.2, -6.6, 9.7), (.2, -7.3, 9.65), 3.3, STEEL, 10, out=socket)
    upper.attach('x_socketring', socket, (0, -8, 12), stand, ('u_torso',))

    # six barrels, two clamps and an ammunition feed, welded to the cannon's mouth
    side1 = unit(cross(axis, (0, 0, 1)))
    side2 = cross(axis, side1)
    around = lambda i, r, along: add(add(muzzle, mul(axis, along)), add(mul(side1, r * math.cos(i * math.tau / 6)), mul(side2, r * math.sin(i * math.tau / 6))))
    barrels = ([], [], [], [])
    for i in range(6):
        tube(around(i, 1.9, -1.5), around(i, 1.9, 10.2), .62, STEEL, 6, out=barrels)     # they start deep inside the arm
        tube(around(i, 1.9, 10.2), around(i, 1.9, 10.4), .36, DARK, 6, out=barrels)
    for along, r in ((4.0, 2.75), (8.3, 2.75)):
        tube(add(muzzle, mul(axis, along)), add(muzzle, mul(axis, along + .8)), r, DARK, 10, out=barrels)
    tube(add(muzzle, mul(axis, -.5)), add(muzzle, mul(axis, 2.3)), 2.95, DARK, 10, out=barrels)        # the socket's rim
    upper.attach('x_extra', barrels, muzzle, stand, ('u_torso',))
    for k, (off, r) in enumerate((((0, 2.6, 1.2), .55), ((-.8, -1.8, 2.4), .4), ((.6, 1.0, -2.6), .45))):   # sinew across the join
        a = add(rear, mul((off[0], off[1], off[2]), 1.0))
        b = add(add(rear, mul(axis, 5.5)), mul(off, .75))
        upper.attach('x_extra', tube(a, b, r, FLESH, 5), rear, stand, ('u_torso',))
    rng = random.Random(12)                                                  # raw, lumpy flesh gripping the root of the gun
    collar = add(rear, mul(axis, 1.6))
    for i in range(18):
        a0 = i * math.tau / 18
        rim = lambda ang, along, r: add(add(collar, mul(axis, along)), add(mul(side1, r * math.cos(ang)), mul(side2, r * math.sin(ang))))
        upper.attach('x_extra', curve([rim(a0, rng.uniform(-1.4, -.2), 2.3), rim(a0 + .2, rng.uniform(-.3, .9), 2.75 + rng.uniform(-.3, .3)),
                                       rim(a0 + .45, rng.uniform(.6, 2.6), 2.2)], rng.uniform(.5, .85), .15, FLESH, 6), collar, stand, ('u_torso',))

    # the head: half a man, half a breathing machine.  +y is its left
    skin_name = dict(l.strip().split(',', 1) for l in read(face + 'head_default.skin').decode('latin-1').splitlines() if ',' in l)
    surface = 'h_face'                                                    # the other mesh is the beret
    face_tex = picture(os.path.splitext(skin_name[surface].strip().lower())[0]).resize((512, 512), Image.LANCZOS)
    for part in head.surfaces.values():                                  # bigger and higher, clear of that collar
        part['pos'] = [[(x * 1.45 + .9, y * 1.45, z * 1.45 + 1.0) for x, y, z in fr] for fr in part['pos']]
    hp = head.surfaces[surface]['pos'][0]
    nose = max(hp, key=lambda p: p[0])
    height = max(p[2] for p in hp) - min(p[2] for p in hp)
    crown = max(p[2] for p in hp)

    def head_paint(at, c):
        """a man's own skin all over; only what is bolted on (mask, eye, staples) is metal"""
        lum = .3 * c[0] + .59 * c[1] + .11 * c[2]
        crown_hair = at[2] > nose[2] + height * .33
        back_hair = at[0] < nose[0] - 5.6 and at[2] > nose[2] + height * .2
        if crown_hair or back_hair:
            v = 112 + (blotch((at[0] * .16, at[1], at[2]), .22, 61) - .5) * 70
            return (v, v, v * 1.03)
        return (lum * .80 + 52, lum * .66 + 28, lum * .56 + 14)                  # warm, living skin
    paint(face_tex, head, surface, 0, head_paint)
    mouth = (nose[0] - .9, 0, nose[2] - height * .15)
    # the respirator is his whole lower face: the jaw's own shape again in steel, standing proud of it
    face_mesh, shell, mid_y = head.surfaces[surface], ([], [], [], []), mean(hp)
    for t in face_mesh['tris']:
        pts = [face_mesh['pos'][0][v] for v in t]
        low = mean(pts)[2] < nose[2] + .1 and max(p[2] for p in pts) < nose[2] + .9                 # nose down to chin
        flank = mean(pts)[1] > 1.5 and mean(pts)[2] < nose[2] + height * .2                        # and up one side
        if (low or flank) and min(p[0] for p in pts) > mid_y[0] - .9:
            pushed = [add(p, mul(unit((p[0] - mid_y[0] + 1.5, p[1], 0)), .42)) for p in pts]
            facet(shell, pushed, STEEL if mean(pts)[2] > mouth[2] - 1.0 else DARK, (mid_y[0] - 2, 0, mean(pts)[2]))
    print('  respirator', len(shell[3]), 'faces')
    head.attach('x_extra', shell, mouth, 0, (surface,))
    mask = tube(add(mouth, (-.2, 0, .1)), add(mouth, (1.5, 0, -.2)), 1.35, DARK, 8, 1.0)
    for k in (-.5, 0, .5):                                                     # a grille over the mouthpiece
        tube(add(mouth, (1.5, -.8, k - .2)), add(mouth, (1.5, .8, k - .2)), .12, STEEL, 4, out=mask)
    tube(add(mouth, (1.4, 0, -.2)), add(mouth, (1.55, 0, -.22)), .7, STEEL, 8, out=mask)
    for side in (-1, 1):
        a = add(mouth, (.1, side * 1.5, -.5))
        tube(a, add(a, (.9, side * .9, -.5)), .72, STEEL, 8, out=mask)        # filter cans
        tube(add(a, (.9, side * .9, -.5)), add(a, (1.1, side * 1.1, -.6)), .5, DARK, 8, out=mask)
        tube(add(a, (-.3, side * .2, -.4)), add(a, (-3.2, side * 1.2, -2.0)), .42, DARK, 5, out=mask)   # hoses to the back
    head.attach('x_extra', mask, mouth, 0)
    eye = (nose[0] - 1.25, 1.35, nose[2] + height * .09)
    lens = tube(add(eye, (-.7, 0, 0)), add(eye, (.75, 0, 0)), .95, STEEL, 8)
    tube(add(eye, (.7, 0, 0)), add(eye, (.95, 0, 0)), .55, RED, 8, out=lens)
    head.attach('x_extra', lens, eye, 0)
    good = (nose[0] - 1.0, -1.3, eye[2] + .65)                                  # the eye he was born with, narrowed
    lid = curve([add(good, (-.3, .8, .2)), add(good, (.22, 0, .32)), add(good, (-.3, -.85, .42))], .27, .22, STEEL, 8)
    curve([add(good, (-.3, .75, -.26)), add(good, (.14, 0, -.3)), add(good, (-.3, -.8, -.14))], .2, .17, STEEL, 8, out=lid)
    head.attach('x_lid', lid, good, 0, (surface,))
    # the whole other side of his head is plate, bolted straight onto him
    face_mesh, side_mid = head.surfaces[surface], mean(hp)
    P, N = face_mesh['pos'][0], face_mesh['normal'][0]
    xs, zs = [p[0] for p in hp], [p[2] for p in hp]
    plate_mesh = ([], [], [], [])
    for t in face_mesh['tris']:
        mid = mean([P[v] for v in t])
        if not (mid[1] > .3 and mid[2] > nose[2] - height * .3):
            continue
        first = len(plate_mesh[0])
        for v in t:
            out_way = unit(add(normal_of(N[v]), unit(sub(P[v], side_mid))))
            q = add(P[v], mul(out_way, .38))
            plate_mesh[0].append(q); plate_mesh[1].append(normal_of(N[v]))
            plate_mesh[2].append(((q[0] - min(xs)) / (max(xs) - min(xs)), (max(zs) - q[2]) / (max(zs) - min(zs))))
        plate_mesh[3].append((first, first + 1, first + 2))
    print('  face plate', len(plate_mesh[3]), 'faces')
    head.attach('x_plate', plate_mesh, mouth, 0, (surface,))

    rim = []                                                                   # up the middle and back over the skull
    for k in range(8):
        z = mouth[2] + k * (crown - .5 - mouth[2]) / 7
        near = [p for p in hp if abs(p[2] - z) < 1.1 and abs(p[1]) < 1.8]
        if near:
            rim.append((max(p[0] for p in near) + .28, .3 + (.3 if k % 2 else -.15), z))
    for k in range(1, 7):
        x = max(xs) - 1.5 - k * (max(xs) - min(xs) - 2) / 7
        near = [p for p in hp if abs(p[0] - x) < 1.2 and abs(p[1]) < 1.8]
        if near:
            rim.append((x, .3 + (.3 if k % 2 else -.1), max(p[2] for p in near) + .3))
    head.attach('x_extra', curve(rim, .26, .2, FLESH, 6), mouth, 0, (surface,))
    for a, b in zip(rim[1::2], rim[2::2]):                                      # stitches dragged across it
        at = mul(add(a, b), .5)
        lift = unit(sub(at, side_mid))
        over = add(at, mul(lift, .22))
        head.attach('x_extra', tube(add(over, (0, -.62, 0)), add(over, (0, .62, .18)), .1, STEEL, 4), at, 0, (surface,))

    # hair: locks combed back off a ragged hairline, not a cap
    del head.surfaces['h_hat']
    roots = []
    for t in face_mesh['tris']:
        a, b, c = (P[v] for v in t)
        area = math.sqrt(dot(cross(sub(b, a), sub(c, a)), cross(sub(b, a), sub(c, a)))) / 2
        for _ in range(int(area * 2.2 + rng.random())):
            u, v = rng.random(), rng.random()
            if u + v > 1:
                u, v = 1 - u, 1 - v
            q = add(a, add(mul(sub(b, a), u), mul(sub(c, a), v)))
            line = nose[2] + height * (.33 + .05 * math.sin(q[1] * 2.7) + .03 * rng.random())
            top = q[2] > line and q[1] <= .2
            back = q[0] < nose[0] - 5.4 and q[2] > nose[2] + height * .16 and q[1] <= .2
            if top or back:
                roots.append((q, unit(sub(q, (side_mid[0] - .5, side_mid[1], side_mid[2])))))
    rng.shuffle(roots)
    roots = roots[:330]
    print('  hair locks', len(roots))
    for n in range(0, len(roots), 110):
        locks = ([], [], [], [])
        for root, out_way in roots[n:n + 110]:
            sweep = unit((-1, rng.uniform(-.22, .22), rng.uniform(-.25, .12)))
            long = rng.uniform(1.0, 2.3)
            mid = add(root, add(mul(out_way, rng.uniform(.3, .6)), mul(sweep, long * .5)))
            tip = add(root, add(mul(out_way, rng.uniform(.12, .5)), mul(sweep, long)))
            wide = mul(unit(cross(sweep, out_way)), rng.uniform(.16, .27))
            shade = (rng.randrange(8) + .5) / 8
            pts = [sub(root, wide), add(root, wide), add(mid, mul(wide, .7)), sub(mid, mul(wide, .7)), tip]
            for order in (((0, 1, 2), (0, 2, 3), (3, 2, 4)), ((0, 2, 1), (0, 3, 2), (3, 4, 2))):     # both faces
                first = len(locks[0])
                locks[0].extend(pts); locks[1].extend([out_way] * 5)
                locks[2].extend((shade, k / 4) for k in range(5))
                locks[3].extend(tuple(first + k for k in t) for t in order)
        head.attach('x_hair%d' % (n // 110), locks, (side_mid[0], 0, crown), 0, (surface,))

    # a white brow drawn down over the good eye
    brow_z = nose[2] + height * .09 + 1.15
    brow = tube((nose[0] - .95, -.35, brow_z - .25), (nose[0] - 1.35, -2.3, brow_z + .3), .2, STEEL, 5)
    head.attach('x_hair', brow, (nose[0] - 1.2, -1.3, brow_z), 0, (surface,))

    dest = 'models/players/strogg/'
    pack.writestr(dest + 'animation.cfg', read(base + 'animation.cfg'))
    save(pack, dest + 'torso.tga', torso_tex)
    save(pack, dest + 'arm.tga', arm_tex)
    save(pack, dest + 'legs.tga', legs_tex)
    save(pack, dest + 'pants.tga', pants_tex)
    save(pack, dest + 'face.tga', face_tex)
    rng = random.Random(33)
    locks_tex = Image.new('RGB', (128, 128))                                  # eight greys, each with its own strands
    d = ImageDraw.Draw(locks_tex)
    for band, v in enumerate((82, 120, 96, 136, 108, 76, 128, 90)):
        d.rectangle((band * 16, 0, band * 16 + 15, 127), fill=(v, v, v + 6))
        for _ in range(10):
            x, k = band * 16 + rng.randrange(16), rng.randrange(-38, 40)
            d.line((x, 0, x, 127), fill=(min(255, v + k), min(255, v + k), min(255, v + k + 6)))
    save(pack, dest + 'locks.tga', locks_tex)
    iron = Image.new('RGB', (256, 256))                                        # the plate over his face
    iron.putdata([tuple(int(max(0, min(255, a + grit))) for a in steel_paint((x / 18, y / 18, 0), (88, 92, 80)))
                  for y in range(256) for x in range(256) for grit in (rng.randrange(-14, 15),)])
    d = ImageDraw.Draw(iron)
    for seam_line in ([(0, 78), (90, 96), (170, 70), (255, 92)], [(0, 170), (120, 150), (255, 184)], [(150, 0), (132, 120), (162, 255)]):
        d.line(seam_line, fill=(24, 24, 28), width=6)
        d.line([(x, y + 5) for x, y in seam_line], fill=(164, 164, 170), width=2)
        for x, y in seam_line[:-1]:
            for off in ((14, -13), (30, 15)):
                d.ellipse((x + off[0] - 6, y + off[1] - 6, x + off[0] + 6, y + off[1] + 6), fill=(150, 150, 156), outline=(26, 26, 30), width=2)
    for _ in range(34):
        x, y = rng.randrange(256), rng.randrange(256)
        d.line((x, y, x + rng.randint(-20, 20), y + rng.randint(-5, 5)), fill=rng.choice(((170, 172, 178), (104, 56, 34), (40, 40, 44))))
    save(pack, dest + 'plate.tga', iron)
    hair = Image.new('RGB', (64, 64), (150, 152, 156))
    d = ImageDraw.Draw(hair)
    for x in range(0, 64, 3): d.line((x, 0, x + 5, 63), fill=(96, 98, 106))
    save(pack, dest + 'hair.tga', hair)
    save(pack, dest + 'lid.tga', Image.new('RGB', (16, 16), (150, 118, 106)))
    save(pack, dest + 'parts.tga', parts_texture((112, 112, 114), (40, 40, 44), (255, 36, 20), (140, 30, 34)))
    icon(pack, dest, base, lambda c: steel_paint((c[0] / 40, c[1] / 40, c[2] / 40), c))
    worn = steel_paint((3.0, 1.0, 9.0), (88, 92, 80))
    save(pack, dest + 'headparts.tga', parts_texture(tuple(int(v) for v in worn), tuple(int(v * .48) for v in worn),
                                                     (255, 36, 20), (140, 30, 34)))
    for part, md3, tex in (('upper', upper, 'torso'), ('lower', lower, 'legs'), ('head', head, 'face')):
        pack.writestr(dest + part + '.md3', md3.write())
        lines = []
        for name in md3.surfaces:
            if name == 'x_pants':
                lines.append('%s,%spants.tga' % (name, dest))
            elif name in ('u_arm', 'x_socket', 'x_cap'):
                lines.append('%s,%sarm.tga' % (name, dest))
            elif name == 'x_lid':
                lines.append('%s,%slid.tga' % (name, dest))
            elif name.startswith('x_hair') and name != 'x_hair':
                lines.append('%s,%slocks.tga' % (name, dest))
            elif name == 'x_hair':
                lines.append('%s,%shair.tga' % (name, dest))
            elif name == 'x_plate':
                lines.append('%s,%splate.tga' % (name, dest))
            elif name in ('x_extra', 'x_bolts', 'x_socketring'):
                lines.append('%s,%s%s.tga' % (name, dest, 'headparts' if part == 'head' else 'parts'))
            elif part != 'head' or name == surface:
                lines.append('%s,%s%s.tga' % (name, dest, tex))
            else:
                lines.append('%s,%scap.tga' % (name, dest))
        pack.writestr(dest + part + '_default.skin', '\n'.join(lines) + '\ntag_head,\ntag_torso,\ntag_weapon,\n')


def save(pack, name, im):
    data = io.BytesIO()
    im.save(data, 'TGA')
    pack.writestr(name, data.getvalue())


def icon(pack, dest, source, colour):
    """the scoreboard picture: the game will not use a model that has none"""
    im = picture(source + 'icon_default').convert('RGBA')
    im.putdata([(*(int(max(0, min(255, v))) for v in colour(p[:3])), p[3]) for p in im.getdata()])
    save(pack, dest + 'icon_default.tga', im)


def split_big(files):
    """the engine draws at most 999 vertices a surface: cut larger ones up, and give each part the same skin line"""
    for name in [n for n in files if n.endswith('.md3')]:
        md3 = Md3(files[name])
        parts, grew = {}, {}
        for surface, s in md3.surfaces.items():
            chunks, used, tris = [], {}, []
            for t in s['tris']:
                if len(used) + len(set(t) - set(used)) > 999 or len(tris) >= 1999:
                    chunks.append((used, tris)); used, tris = {}, []
                tris.append(tuple(used.setdefault(v, len(used)) for v in t))
            chunks.append((used, tris))
            if len(chunks) == 1:
                parts[surface] = s
                continue
            grew[surface] = []
            for i, (used, tris) in enumerate(chunks):
                new = surface if not i else '%s_%d' % (surface, i)
                parts[new] = {'pos': [[fr[v] for v in used] for fr in s['pos']], 'normal': [[fr[v] for v in used] for fr in s['normal']],
                              'uv': [s['uv'][v] for v in used], 'tris': tris}
                grew[surface].append(new)
        if not grew:
            continue
        md3.surfaces = parts
        files[name] = md3.write()
        skin = name[:-4] + '_default.skin'
        lines, text = [], files[skin]
        for line in (text if isinstance(text, str) else text.decode()).splitlines():
            surface, _, tex = line.partition(',')
            lines += ['%s,%s' % (new, tex) for new in grew.get(surface, [surface])]
        files[skin] = '\n'.join(lines) + '\n'
        print('split', name, grew)


class Basket(dict):
    """collects the files, so they can be looked over before they are packed"""
    def writestr(self, name, data):
        self[name] = data


if __name__ == '__main__':
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    pack = Basket()
    obsidian(pack)
    strogg(pack)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    sys.modules.setdefault('make_temple_models', sys.modules[__name__])
    import make_fdg
    make_fdg.build(pack)
    split_big(pack)
    with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED) as out:
        for name, data in pack.items():
            out.writestr(name, data)
    print('wrote', OUT, os.path.getsize(OUT))
