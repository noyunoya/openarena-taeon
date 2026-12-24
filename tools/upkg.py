"""Reader for Unreal Engine 1 packages (UT99): names/imports/exports, textures, sounds, LodMesh."""
import struct

class Reader:
    def __init__(self, pkg, pos): self.p, self.d, self.pos = pkg, pkg.d, pos
    def raw(self, n): v = self.d[self.pos:self.pos+n]; self.pos += n; return v
    def get(self, f): v = struct.unpack_from('<' + f, self.d, self.pos); self.pos += struct.calcsize('<' + f); return v if len(v) > 1 else v[0]
    def ci(self):
        b = self.get('B'); neg = b & 0x80; v = b & 0x3f
        if b & 0x40:
            shift = 6
            while True:
                b = self.get('B'); v |= (b & 0x7f) << shift; shift += 7
                if not b & 0x80: break
        return -v if neg else v
    def name(self): return self.p.names[self.ci()]
    def array(self, f): return [f() for _ in range(self.ci())]
    def lazy(self, f):
        if self.p.ver > 61: self.get('i')
        return self.array(f)
    def props(self):
        out = {}
        while True:
            n = self.name()
            if n == 'None': return out
            info = self.get('B'); typ = info & 15; code = (info >> 4) & 7
            if typ == 10: self.ci()
            size = {0: 1, 1: 2, 2: 4, 3: 12, 4: 16}.get(code)
            if size is None: size = self.get({5: 'B', 6: 'H', 7: 'I'}[code])
            idx = 0
            if typ == 3: out[n] = bool(info & 0x80); continue
            if info & 0x80: idx = self.get('B')
            v = self.raw(size)
            if typ == 5: v = Reader(self.p, self.pos - size).ci()
            out[n if not idx else '%s[%d]' % (n, idx)] = v

class Package:
    def __init__(self, path):
        d = self.d = open(path, 'rb').read()
        tag, self.ver, lic, flags, nn, no, en, eo, im, io = struct.unpack_from('<IHHIiiiiii', d, 0)
        assert tag == 0x9E2A83C1
        r = Reader(self, no); self.names = []
        for _ in range(nn):
            if self.ver >= 64: n = r.raw(r.ci())[:-1]
            else: e = d.index(b'\0', r.pos); n = r.raw(e - r.pos + 1)[:-1]
            r.get('I'); self.names.append(n.decode('latin1'))
        r = Reader(self, io); self.imports = []
        for _ in range(im):
            cp, cn = r.name(), r.name(); pk = r.get('i'); self.imports.append((cp, cn, pk, r.name()))
        r = Reader(self, eo); self.exports = []
        for _ in range(en):
            cls, sup = r.ci(), r.ci(); group = r.get('i'); name = r.name(); fl = r.get('I'); size = r.ci()
            off = r.ci() if size > 0 else 0
            self.exports.append(dict(cls=cls, group=group, name=name, flags=fl, size=size, off=off))
    def ref_name(self, i):
        if i == 0: return None
        return self.exports[i-1]['name'] if i > 0 else self.imports[-i-1][3]
    def classname(self, e): return self.ref_name(e['cls']) or 'Class'
    def find(self, cls, name=None):
        return [e for e in self.exports if self.classname(e) == cls and (name is None or e['name'].lower() == name.lower())]

    # ---- objects
    def texture(self, e):
        """-> (width, height, rgba bytes)"""
        r = Reader(self, e['off']); pr = r.props()
        assert r.get('B') >= 1
        if self.ver >= 63: r.get('i')
        data = r.raw(r.ci()); w, h = r.get('ii')
        pal = self.exports[pr['Palette'] - 1]
        q = Reader(self, pal['off']); q.props(); n = q.ci(); cols = q.raw(4*n)
        out = bytearray(w*h*4)
        for i, c in enumerate(data[:w*h]): out[4*i:4*i+4] = cols[4*c:4*c+3] + b'\xff'
        return w, h, bytes(out), data[:w*h]
    def sound(self, e):
        r = Reader(self, e['off']); r.props(); fmt = r.name()
        if self.ver >= 63: r.get('i')
        return r.raw(r.ci())

def lodmesh(pkg, e):
    r = Reader(pkg, e['off']); r.props()
    box = lambda: r.raw(25); sphere = lambda: r.raw(16 if pkg.ver > 61 else 12); vec = lambda: r.get('3f')
    box(); sphere()
    m = {}
    m['verts'] = r.lazy(lambda: r.get('I'))
    r.lazy(lambda: (r.get('3H6BIi')))
    def seq():
        name, group = r.name(), r.name(); start, num = r.get('ii'); r.array(lambda: (r.get('f'), r.ci())); return name, start, num, r.get('f')
    m['seqs'] = r.array(seq)
    r.lazy(lambda: r.get('ii'))                       # connects
    box(); sphere()
    r.lazy(lambda: r.get('i'))                        # vertlinks
    m['textures'] = [pkg.ref_name(i) for i in r.array(r.ci)]
    r.array(box); r.array(sphere)
    m['frameverts'], m['frames'] = r.get('ii'); r.get('II')
    m['scale'] = vec(); m['origin'] = vec(); m['rot'] = r.get('3i'); r.get('ii')
    if pkg.ver >= 65: r.array(lambda: r.get('f'))
    elif pkg.ver == 64: r.get('f')
    r.array(lambda: r.get('H')); r.array(lambda: r.get('H'))
    m['faces'] = r.array(lambda: r.get('4H'))         # 3 wedges, material
    r.array(lambda: r.get('H'))
    m['wedges'] = r.array(lambda: r.get('HBB'))
    m['materials'] = r.array(lambda: r.get('Ii'))
    m['specialfaces'] = r.array(lambda: r.get('4H'))
    m['modelverts'], m['specialverts'] = r.get('ii')
    m['end'] = r.pos
    return m
