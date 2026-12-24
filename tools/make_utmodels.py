"""The other classic-format Unreal Tournament player meshes -> Quake III player models, from the user's own install.
   python -I tools/make_utmodels.py <assets_out_dir>      (generalised from make_xan.py)"""
import sys, os, math, struct, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image
from upkg import Package, lodmesh

UT = 'C:/UnrealTournament/'
OUT = sys.argv[1] if __name__ == "__main__" else None      # importers set it
HEIGHT = 58.0      # Quake units, feet to crown


def add(a, b): return (a[0]+b[0], a[1]+b[1], a[2]+b[2])
def sub(a, b): return (a[0]-b[0], a[1]-b[1], a[2]-b[2])
def mul(a, k): return (a[0]*k, a[1]*k, a[2]*k)
def dot(a, b): return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]
def cross(a, b): return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])
def unit(a): l = math.sqrt(dot(a, a)) or 1; return mul(a, 1/l)
def centre(ps): return mul((sum(p[0] for p in ps), sum(p[1] for p in ps), sum(p[2] for p in ps)), 1/len(ps))

def signed(v, bits): return v - (1 << bits) if v >= 1 << (bits-1) else v
def pad(t): return t.encode()[:63].ljust(64, b"\0")

def normals(v, fl):
    acc = {}
    for ids, _, _ in fl:
        a, b, c = (v[i] for i in ids)
        nrm = cross(sub(c, a), sub(b, a))
        for i in ids: acc[i] = add(acc.get(i, (0, 0, 0)), nrm)
    return {i: unit(n_) for i, n_ in acc.items()}


def chunks(verts, index):
    """Quake III takes under 1000 points and 2000 triangles a surface; detailed meshes are cut to fit"""
    if len(verts) < 1000 and len(index) < 6000:
        return [(verts, index)]
    out, used, v, i = [], {}, [], []
    for j in range(0, len(index), 3):
        if len(v) > 996 or len(i) >= 5997:
            out.append((v, i)); used, v, i = {}, [], []
        for k in index[j:j+3]:
            if k not in used:
                used[k] = len(v); v.append(verts[k])
            i.append(used[k])
    return out + [(v, i)]


def convert(dirname, package, meshname, sex, skinpack, sets, faceicon, neck=0.85, waistline=0.52, source=None):
    DIR = 'models/players/%s/' % dirname
    if source:                      # a mesh someone else has already unpacked (the skeletal ones)
        m, NV, SV, seq, raw = source['m'], source['NV'], 0, source['seq'], source['raw']
    else:
        pkg = Package(UT + 'System/%s.u' % package); m = lodmesh(pkg, pkg.find('LodMesh', meshname)[0])
        NV, SV = m['frameverts'], m['specialverts']
        seq = {q[0]: (q[1], q[2], q[3]) for q in m['seqs']}

        def raw(f):
            out = []
            for i in range(NV):
                v = m['verts'][f*NV + i]
                out.append(tuple((c - m['origin'][a]) * m['scale'][a] for a, c in enumerate((signed(v & 2047, 11), signed(v >> 11 & 2047, 11), signed(v >> 22, 10)))))
            return out
    # most meshes are stored y-up and turned by the engine; the bonus Cow and Skaarj are already z-up
    axes = (lambda p: (p[2], -p[0], p[1])) if m['rot'][2] else (lambda p: (p[0], -p[1], p[2]))
    REF = seq['Breath1L'][0]
    ys = [axes(p)[2] for p in raw(seq['Breath1'][0])[SV:]]
    tall = (source or {}).get('height', HEIGHT)     # monsters come in other sizes
    FLOOR, SCALE = min(ys), tall / (max(ys) - min(ys))
    if source: axes = lambda p: p
    cache = {}
    def frame(f):
        if f not in cache: cache[f] = [(q[0]*SCALE, q[1]*SCALE, (q[2]-FLOOR)*SCALE - 24) for q in map(axes, raw(f))]
        return cache[f]

    faces = [([m['wedges'][k][0] + SV for k in f[:3]], [(m['wedges'][k][1]/255.0, m['wedges'][k][2]/255.0) for k in f[:3]], m['materials'][f[3]][1]) for f in m['faces']]
    ref = frame(REF)
    def level(f): return (sum(ref[i][2] for i in f[0]) / 3 + 24) / tall
    skull = source['head'] if source else None
    def is_head(f): return all(i in skull for i in f[0]) if skull else level(f) > neck
    hips = source.get('legs') if source else None                 # a rigged mesh knows which points are legs
    def is_legs(f): return sum(i in hips for i in f[0]) >= 2 if hips else level(f) <= waistline
    part_faces = {'head': [f for f in faces if is_head(f)], 'lower': [f for f in faces if not is_head(f) and is_legs(f)],
                  'upper': [f for f in faces if not is_head(f) and not is_legs(f)]}
    lower_ids = sorted({i for f in part_faces['lower'] for i in f[0]})
    head_core = sorted({i for f in part_faces['head'] for i in f[0]})     # what the head is steered by
    head_ids = sorted({i for f in part_faces['head'] for i in f[0]})
    zmax = max(ref[i][2] for i in lower_ids)
    waist_ids = [i for i in lower_ids if ref[i][2] > zmax - 7]
    def waist(f): return centre([frame(f)[i] for i in waist_ids])
    hz = sorted(head_ids, key=lambda i: ref[i][2]); hx = sorted(head_ids, key=lambda i: ref[i][0])
    n = max(1, len(head_ids) // 4)
    UP_IDS, DOWN_IDS, FRONT_IDS, BACK_IDS = hz[-n:], hz[:n], hx[-n:], hx[:n]
    def basis(v):
        up = unit(sub(centre([v[i] for i in UP_IDS]), centre([v[i] for i in DOWN_IDS])))
        fw = sub(centre([v[i] for i in FRONT_IDS]), centre([v[i] for i in BACK_IDS]))
        fw = unit(sub(fw, mul(up, dot(fw, up))))
        return (fw, cross(up, fw), up)
    RB = basis(ref)
    RC = centre([ref[i] for i in head_ids])
    NECK = (RC[0] - 1, RC[1], min(ref[i][2] for i in head_ids) + 1)
    def head_tag(f):
        v = frame(f); B = basis(v); C = centre([v[i] for i in head_ids])
        def turn(p): return tuple(sum(B[a][c] * dot(RB[a], p) for a in range(3)) for c in range(3))
        return add(C, turn(sub(NECK, RC))), (turn((1, 0, 0)), turn((0, 1, 0)), turn((0, 0, 1)))
    def weapon_tag(f):
        if source:
            o, ax = source['weapon'](f)
            return (o[0]*SCALE, o[1]*SCALE, (o[2]-FLOOR)*SCALE - 24), ax
        a, b, c = frame(f)[:3]
        fw = unit(sub(b, c)); up = sub(a, c); up = unit(sub(up, mul(fw, dot(up, fw))))
        return add(mul(add(a, c), 0.5), mul(fw, 2)), (fw, cross(up, fw), up)

    def run(*names, count=None):
        name = next(x for x in names if x in seq)
        s_, num, _ = seq[name]; return [s_ + i for i in range(num if count is None else min(count, num))]
    idle = run('Breath1'); aim = run('Breath1L'); fire = run('StillLgFr', count=6)
    d1 = run('Dead1', 'Dead2'); d2 = run('Dead2'); d3 = run('Dead4', 'Dead3')
    BOTH = [('BOTH_DEATH1', d1, 0, 15), ('BOTH_DEAD1', d1[-1:], 0, 15), ('BOTH_DEATH2', d2, 0, 18), ('BOTH_DEAD2', d2[-1:], 0, 18),
            ('BOTH_DEATH3', d3, 0, 18), ('BOTH_DEAD3', d3[-1:], 0, 18)]
    TORSO = [('TORSO_GESTURE', run('Taunt1'), 0, 12), ('TORSO_ATTACK', fire, 0, 15), ('TORSO_ATTACK2', run('Thrust', count=6), 0, 15),
             ('TORSO_DROP', [aim[0]]*2 + run('AimDnSm')*3, 0, 20), ('TORSO_RAISE', run('AimDnSm')*2 + [aim[0]]*2, 0, 20),
             ('TORSO_STAND', aim, 7, 6), ('TORSO_STAND2', idle, 7, 6)]
    LEGS = [('LEGS_WALKCR', run('DuckWlkL'), 15, 18), ('LEGS_WALK', run('WalkLg'), 15, 18), ('LEGS_RUN', run('RunLg'), 10, 17),
            ('LEGS_BACK', run('BackRun'), 10, 17), ('LEGS_SWIM', run('SwimLg'), 15, 15),
            ('LEGS_JUMP', run('JumpLgFr')*8, 0, 15), ('LEGS_LAND', run('LandLgFr')*2 + idle[:1], 0, 15),
            ('LEGS_JUMPB', run('DodgeB')*8, 0, 15), ('LEGS_LANDB', run('LandLgFr')*2 + idle[:1], 0, 15),
            ('LEGS_IDLE', idle, 7, 6), ('LEGS_IDLECR', run('DuckIdle', 'DuckWlkL', count=1)*8, 8, 8), ('LEGS_TURN', run('TurnLg')*3, 6, 15)]
    frames_of = lambda anims: [f for a in anims for f in a[1]]
    both, torso, legs = frames_of(BOTH), frames_of(TORSO), frames_of(LEGS)

    if source and source.get('whole'):      # a beast with no waist or neck to speak of: it moves as one piece
        speck = ([lower_ids[0]] * 3, [(0.0, 0.0)] * 3, faces[0][2])    # the other two parts can't be empty
        part_faces = {'lower': faces, 'upper': [speck], 'head': [speck]}
    elif source and source.get('overlap'):     # let the parts share a rim, so no gaps open as they move apart
        inside = {k: {i for f in v for i in f[0]} for k, v in part_faces.items()}
        neck_rim = [f for f in part_faces['head'] if any(i in inside['upper'] for i in f[0])]
        high_rim = [f for f in part_faces['upper'] if any(i in inside['lower'] for i in f[0])]
        part_faces['upper'] = part_faces['upper'] + neck_rim
        part_faces['lower'] = part_faces['lower'] + high_rim
    vol = sum(dot(ref[f[0][0]], cross(ref[f[0][1]], ref[f[0][2]])) for f in faces)
    if vol > 0: part_faces = {p: [([i[0], i[2], i[1]], [u[0], u[2], u[1]], t) for i, u, t in fl] for p, fl in part_faces.items()}
    os.makedirs(os.path.join(OUT, DIR), exist_ok=True)
    def md3(name, fl, frames, local, tags):
        """local(frame) -> vertex positions for this part; tags = [(name, fn(frame) -> (origin, axis))]"""
        surfs = []
        for tex in sorted({f[2] for f in fl}):
            verts, index, ids = [], [], {}
            for vi, uvs, t in fl:
                if t != tex: continue
                for i, uv in zip(vi, uvs):
                    if (i, uv) not in ids: ids[i, uv] = len(verts); verts.append((i, uv))
                    index.append(ids[i, uv])
            surfs.extend((tex, v, i) for v, i in chunks(verts, index))
        names = ['%s%d' % (name[0], s_[0]+1) + ('abcdefghijklmnopqrstuvwxyz'[k] if [x[0] for x in surfs].count(s_[0]) > 1 else '') for k, s_ in enumerate(surfs)]     # not _1, _2: Quake III trims those
        pts = [local(f) for f in frames]
        nrm = [normals(p, fl) for p in pts]
        fr = b''; tg = b''
        for f, p in zip(frames, pts):
            used = [p[i] for s in surfs for i, _ in s[1]]
            lo = [min(q[a] for q in used) for a in range(3)]; hi = [max(q[a] for q in used) for a in range(3)]
            fr += struct.pack('<10f', *lo, *hi, 0, 0, 0, max(math.sqrt(dot(q, q)) for q in used)) + pad(name)[:16]
            for tname, fn in tags:
                o, ax = fn(f); tg += pad(tname) + struct.pack('<12f', *o, *ax[0], *ax[1], *ax[2])
        body = b''
        for sname, (tex, verts, index) in zip(names, surfs):
            t = b''.join(struct.pack('<3i', *index[j:j+3]) for j in range(0, len(index), 3))
            sh = pad(DIR + 't/%d.tga' % (tex+1)) + struct.pack('<i', 0)
            st = b''.join(struct.pack('<2f', *uv) for _, uv in verts)
            xyz = b''
            for p, nn in zip(pts, nrm):
                for i, _ in verts:
                    x = nn[i]
                    lat = int(round((math.atan2(x[1], x[0]) % (2*math.pi)) * 255 / (2*math.pi))) & 255
                    lng = int(round(math.acos(max(-1, min(1, x[2]))) * 255 / (2*math.pi))) & 255
                    xyz += struct.pack('<3hH', *(int(round(c*64)) for c in p[i]), (lat << 8) | lng)
            o_sh = 108 + len(t); o_st = o_sh + len(sh); o_xyz = o_st + len(st)
            body += b'IDP3' + pad(sname) + struct.pack('<10i', 0, len(frames), 1, len(verts), len(index)//3, 108, o_sh, o_st, o_xyz, o_xyz + len(xyz)) + t + sh + st + xyz
        o_fr = 108; o_tg = o_fr + len(fr); o_sf = o_tg + len(tg)
        head = b'IDP3' + struct.pack('<i', 15) + pad(name) + struct.pack('<9i', 0, len(frames), len(tags), len(surfs), 0, o_fr, o_tg, o_sf, o_sf + len(body))
        with open(os.path.join(OUT, DIR, name + '.md3'), 'wb') as fh: fh.write(head + fr + tg + body)
        return [(n_, s_[0]+1) for n_, s_ in zip(names, surfs)], [t[0] for t in tags]

    IDENT = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    def rel(f): w = waist(f); return [sub(p, w) for p in frame(f)]
    def head_local(f): return [sub(p, NECK) for p in ref]
    def torso_tag(f): return waist(f), IDENT
    def upper_head(f): o, ax = head_tag(f); return sub(o, waist(f)), ax
    def upper_weapon(f): o, ax = weapon_tag(f); return sub(o, waist(f)), ax
    parts = {'lower': md3('lower', part_faces['lower'], both + legs, frame, [('tag_torso', torso_tag)]),
             'upper': md3('upper', part_faces['upper'], both + torso, rel, [('tag_head', upper_head), ('tag_weapon', upper_weapon), ('tag_torso', lambda f: ((0, 0, 0), IDENT))]),
             'head': md3('head', part_faces['head'], [REF], head_local, [])}

    # animation.cfg: the legs' frame numbers carry on after the torso's (the game takes the difference off)
    lines = ['sex %s' % sex, 'footsteps %s' % ((source or {}).get('footsteps', 'mech')), 'headoffset 0 0 0', '']
    at = 0
    for name, fr, loop, fps in BOTH + TORSO + LEGS:
        lines.append('%d %d %d %d // %s' % (at, len(fr), min(loop, len(fr)), fps, name)); at += len(fr)     # never loop past the end
    open(os.path.join(OUT, DIR, 'animation.cfg'), 'w', newline='\n').write('\n'.join(lines) + '\n')


    if source and 'finish' in source:       # a mesh from another game brings its own skins
        source['finish'](DIR, parts)
        return
    skins = Package(UT + ('System/' + skinpack if skinpack.endswith('.u') else 'Textures/%s.utx' % skinpack))
    have = {e['name'].lower(): e for e in skins.exports if skins.classname(e) == 'Texture'}
    def keep(name):
        rel_ = DIR + 't/%s.tga' % name.lower()
        if not os.path.exists(os.path.join(OUT, rel_)):
            os.makedirs(os.path.join(OUT, DIR, 't'), exist_ok=True)
            tex(name).save(os.path.join(OUT, rel_))
        return rel_
    def tex(name):
        w, h, rgba, _ = skins.texture(have[name.lower()])
        return Image.frombytes('RGBA', (w, h), rgba).convert('RGB').point(lambda x: int(255*(x/255)**0.72 + 0.5))
    def pick(prefix, i, team):
        """<set><n>[<face>][T_<team>], whichever of those this set really has"""
        face = faceicon.lower()
        for name in ('%s%d%st_%s' % (prefix, i, face, team), '%s%dt_%s' % (prefix, i, team), '%s%d%s' % (prefix, i, face), '%s%d' % (prefix, i)):
            if team is None and 't_' in name: continue
            if name.lower() in have: return name
        any_ = sorted(n for n in have if n.startswith('%s%d' % (prefix.lower(), i)) and 't_' not in n)
        return any_[0] if any_ else None
    used = sorted({f[2] for f in faces})
    skinlist = [('default', None), ('red', '0'), ('blue', '1')] + [(k, k) for k in sets.get('extra', {})]
    # every other face this mesh's skin package has: <set>5<face> is the face, <set><n>[<face>] the body
    wear = {}
    if sets.get('allfaces'):
        for n in sorted(have):
            hit = re.match(r'^([a-z]+)5([a-z]+)$', n)
            if hit and not (hit.group(1) == sets['prefix'].lower() and hit.group(2) == faceicon.lower()):
                wear[hit.group(2)] = hit.group(1)
        skinlist += [(k, k) for k in sorted(wear)]
    for skin, team in skinlist:
        paths = {}
        for t in used:
            entry = sets['tex'][t]
            if team in wear:
                base = '%s%d' % (wear[team], t + 1)
                name = next((x for x in (base + team, base) if x in have),
                            next(iter(sorted(x for x in have if x.startswith(base) and 't_' not in x)), None))
            elif team in sets.get('extra', {}):
                e = sets['extra'][team]
                name = e.get(t) if isinstance(e, dict) else e
                if name is None: name = pick(sets['prefix'], t + 1, None) if entry is None else entry[0]
            else: name = pick(sets['prefix'], t + 1, team) if entry is None else entry[0 if team is None else 1 + int(team)]
            if name is None: raise SystemExit('%s: no texture %s%d' % (dirname, sets['prefix'], t + 1))
            paths[t + 1] = keep(name)
        for part, (surfs, tags) in parts.items():
            txt = ''.join(t_ + ',\n' for t_ in tags) + ''.join('%s,%s\n' % (s_, paths[i]) for s_, i in surfs)
            open(os.path.join(OUT, DIR, '%s_%s.skin' % (part, skin)), 'w', newline='\n').write(txt)
        own = '%s5%s' % (wear[skin], skin) if skin in wear else sets.get('faces', {}).get(skin)
        face = tex(own or sets['icon']).resize((128, 128), Image.LANCZOS)
        if team in ('0', '1') and not own:
            tint = (255, 90, 80) if skin == 'red' else (90, 130, 255)
            grey = face.convert('L').point(lambda x: min(255, int(x*1.5)))
            face = Image.merge('RGB', [grey.point(lambda x, c=c: x*c//255) for c in tint])
        face.save(os.path.join(OUT, DIR, 'icon_%s.tga' % skin))
    print(dirname, 'skins', len(skinlist), 'frames', len(both + legs), len(both + torso), {p: len(f) for p, f in part_faces.items()})


def human(prefix, face): return {'prefix': prefix, 'tex': [None] * 4, 'icon': '%s5%s' % (prefix, face), 'allfaces': True}


MODELS = [
    ('utcommando', 'Botpack', 'Commando', 'm', 'commandoskins', human('cmdo', 'Blake'), 'Blake', 'Commando'),
    ('utsoldier', 'Botpack', 'Soldier', 'm', 'Soldierskins', human('blkt', 'Malcom'), 'Malcom', 'Soldier'),
    ('utfcommando', 'Botpack', 'FCommando', 'f', 'FCommandoSkins', human('goth', 'Freylis'), 'Freylis', 'Valkyrie'),
    ('utsgirl', 'Botpack', 'SGirl', 'f', 'SGirlSkins', human('fbth', 'Annaka'), 'Annaka', 'Ranger Girl'),
    ('utcow', 'epiccustommodels', 'TCowMesh', 'm', 'tcowmeshskins',
     {'prefix': '', 'tex': [None, ('warcow', 'T_cow_0', 'T_cow_1'), ('cowpack', 'cowpack', 'cowpack')], 'icon': 'warcowface',
      'extra': {'atomic': {1: 'atomiccow'}}, 'faces': {'atomic': 'atomiccowface'}}, '', 'War Cow'),
    ('utnali', 'epiccustommodels', 'tnalimesh', 'm', 'tnalimeshskins',
     {'prefix': '', 'tex': [('Ouboudah', 'T_Nali_0', 'T_Nali_1')], 'icon': 'nali-face',
      'extra': {'priest': {0: 'Priest'}}, 'faces': {'priest': 'priest-face'}}, '', 'Nali'),
    ('utskaarj', 'epiccustommodels', 'TSkM', 'm', 'tskmskins', human('PitF', 'Skrilax'), 'Skrilax', 'Skaarj'),
]
for name, package, mesh, sex, pack, sets, face, title in (MODELS if __name__ == '__main__' else []):
    convert(name, package, mesh, sex, pack, sets, face)

if __name__ == '__main__':
    os.makedirs(os.path.join(OUT, 'scripts'), exist_ok=True)
    with open(os.path.join(OUT, 'scripts/ut_models.bot'), 'w', newline='\n') as f:
        for name, package, mesh, sex, pack, sets, face, title in MODELS:
            f.write('{\nname "%s"\nmodel %s/default\nheadmodel %s/default\nteam_model %s\ngender %s\naifile bots/sarge_c.c\n}\n\n'
                    % (title.replace(' ', '_'), name, name, name, 'female' if sex == 'f' else 'male'))
