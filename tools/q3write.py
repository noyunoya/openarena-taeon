"""VTF decoding and MD3 writing, shared with the Source map porters."""
import io, os, math, struct
from PIL import Image

def vtf(fs, path):
    d = fs.read('materials/%s.vtf' % path.replace('\\', '/'))
    if d is None: return None
    minor, = struct.unpack_from('<I', d, 8); hsize, = struct.unpack_from('<I', d, 12)
    w, h, flags, frames = struct.unpack_from('<HHIH', d, 16)
    fmt, mips = struct.unpack_from('<IB', d, 52); lfmt, = struct.unpack_from('<i', d, 57); lw, lh = d[61], d[62]
    bpp = {0: 32, 2: 24, 3: 24, 12: 32, 13: 4, 15: 8, 16: 32, 20: 4}[fmt]
    def size(w, h): return (max(1, (w+3)//4)*max(1, (h+3)//4)*(8 if bpp == 4 else 16)) if fmt in (13, 15, 20) else w*h*bpp//8
    off = None
    if minor >= 3:
        for i in range(struct.unpack_from('<I', d, 68)[0]):
            if d[80+i*8:83+i*8] == b'\x30\0\0': off, = struct.unpack_from('<I', d, 84+i*8)
    if off is None: off = hsize + (max(1, lw//4)*max(1, lh//4)*8 if lfmt == 13 else 0)
    for m in range(mips-1, 0, -1): off += size(max(1, w >> m), max(1, h >> m)) * max(1, frames)
    raw = d[off:off+size(w, h)]
    if fmt in (13, 15, 20):
        cc = b'DXT5' if fmt == 15 else b'DXT1'
        hdr = b'DDS ' + struct.pack('<7I', 124, 0x1007, h, w, len(raw), 0, 0) + bytes(44) + struct.pack('<2I4s5I', 32, 4, cc, 0, 0, 0, 0, 0) + struct.pack('<5I', 0x1000, 0, 0, 0, 0)
        return Image.open(io.BytesIO(hdr + raw)).convert('RGBA')
    mode, rm = {0: ('RGBA', 'RGBA'), 2: ('RGB', 'RGB'), 3: ('RGB', 'BGR'), 12: ('RGBA', 'BGRA'), 16: ('RGB', 'BGRX')}[fmt]
    return Image.frombytes(mode, (w, h), raw, 'raw', rm).convert('RGBA')

def write_md3(path, surfs, tags=()):
    """surfs: [(shader, [(pos, normal, uv)...])]   tags: [(name, origin[, nine axis values])]; surfs may carry a third item, the surface's name"""
    pad = lambda t: t.encode()[:63].ljust(64, b'\0')
    blobs, pts = [], []
    for si, (shader, tris, *named) in enumerate(surfs):
        verts, index, ids = [], [], {}
        for v in tris:
            if v not in ids: ids[v] = len(verts); verts.append(v)
            index.append(ids[v])
        assert len(verts) <= 4096 and len(index) <= 8192*3, path
        t = b''.join(struct.pack('<3i', *index[j:j+3]) for j in range(0, len(index), 3))
        sh = pad(shader) + struct.pack('<i', 0)
        st = b''.join(struct.pack('<2f', *v[2]) for v in verts)
        xyz = b''
        for pos_, n, uv in verts:
            pts.append(pos_)
            lat = int(round((math.atan2(n[1], n[0]) % (2*math.pi)) * 255 / (2*math.pi))) & 255
            lng = int(round(math.acos(max(-1, min(1, n[2]))) * 255 / (2*math.pi))) & 255
            xyz += struct.pack('<3hH', *(int(round(c*64)) for c in pos_), (lat << 8) | lng)
        o_t = 108; o_sh = o_t + len(t); o_st = o_sh + len(sh); o_xyz = o_st + len(st)
        blobs.append(b'IDP3' + pad(named[0] if named else 's%d' % si) + struct.pack('<10i', 0, 1, 1, len(verts), len(index)//3, o_t, o_sh, o_st, o_xyz, o_xyz + len(xyz)) + t + sh + st + xyz)
    lo = [min(p_[a] for p_ in pts) for a in range(3)]; hi = [max(p_[a] for p_ in pts) for a in range(3)]
    frame = struct.pack('<10f', *lo, *hi, 0, 0, 0, math.sqrt(sum(max(lo[a]*lo[a], hi[a]*hi[a]) for a in range(3)))) + bytes(16)
    body = b''.join(blobs)
    tg = b''.join(pad(n) + struct.pack('<12f', *o, *(ax[0] if ax else (1, 0, 0, 0, 1, 0, 0, 0, 1))) for n, o, *ax in tags)
    head = b'IDP3' + struct.pack('<i', 15) + pad('prop') + struct.pack('<9i', 0, 1, len(tags), len(blobs), 0, 108, 164, 164 + len(tg), 164 + len(tg) + len(body))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'wb').write(head + frame + tg + body)

