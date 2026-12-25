"""The Temple Of Notre Dame: EntityPlus's example map (GPL), rebuilt from its source with our changes.
   python -I tools/make_temple.py            -> work/temple/zz_temple.pk3   (set PLAIN=1 for the untouched map)
Stage one: the new name, Freedoomguy as the player, the obsidian Skelebots and stroggs, a wrecked AGM teleporter
where you arrive, the new weapons, more enemies and more to pick up, and a tougher Gargoyle."""
import math, os, random, re, struct, subprocess, sys, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, 'tools')
import demo_decor as decor, demo_hall as hall, make_demo_tutorial as tut

DEMO = tut.DEMO
SOURCE = 'ep_src/assets/entityplus/maps/ep_example.map'
WORK = 'work/temple/map'


def read_map(text):
    """-> [(keys in order, [brush or patch text])]"""
    ents, depth, keys, prims, block = [], 0, None, None, []
    for line in text.splitlines():
        l = line.strip()
        if not l or l.startswith('//'):
            continue
        if l == '{':
            depth += 1
            if depth == 1:
                keys, prims = {}, []
                continue
            if depth == 2:
                block = []
                continue
        if l == '}':
            depth -= 1
            if depth == 0:
                ents.append((keys, prims))
                continue
            if depth == 1:
                prims.append('\n'.join(block))
                continue
        if depth == 1:
            found = re.findall(r'"([^"]*)"', l)
            keys[found[0]] = found[1]
        else:
            block.append(line)
    return ents


def change(ents):
    b = zipfile.ZipFile(DEMO + 'EntityPlus/pak0.pk3').read('maps/ep_example.bsp')
    lump = lambda i: struct.unpack_from('<ii', b, 8 + 8 * i)

    def indoors(x, y, z):
        """is this inside the original map's walls?  (walk its tree to a leaf that can see something)"""
        node = 0
        while node >= 0:
            plane, front, back = struct.unpack_from('<3i', b, lump(3)[0] + 36 * node)
            nx, ny, nz, dist = struct.unpack_from('<4f', b, lump(2)[0] + 16 * plane)
            node = front if nx * x + ny * y + nz * z - dist >= 0 else back
        return struct.unpack_from('<i', b, lump(4)[0] + 48 * (-node - 1))[0] >= 0

    def point(cls, x, y, z, **kw):
        if indoors(x, y, z):
            ents.append((dict(classname=cls, origin='%d %d %d' % (x, y, z), **kw), []))
        else:
            print('left out, outside the walls:', cls, x, y, z)
    ents[0][0].update(message='Temple Of Notre Dame', playermodel='freedoomguy', playerheadmodel='freedoomguy')
    for keys, _ in ents:
        cls, who = keys['classname'], keys.get('clientname')
        if cls == 'target_botspawn':
            keys['clientname'] = {'visor': 'obsidian', 'gorre': 'strogg'}.get(who, who)
            if who == 'klesk':
                keys['health'] = '320'
                keys['armor'] = '76'
        if cls == 'weapon_plasmagun':
            keys['classname'] = 'weapon_taeongun'
        if cls == 'target_objective' and keys.get('message') == 'Defeat Klesk':
            keys['message'] = 'Defeat the Gargoyle'
        if cls == 'info_player_start' and keys.get('targetname') == 'firstspawn':
            keys['target'] = 'arrival_kit'

    # you come with a plasma pistol, and find the heavy minigun close by
    point('target_give', 800, -792, -340, targetname='arrival_kit', target='kit')
    point('weapon_plasmapistol', 800, -792, -340, targetname='kit', count='999', spawnflags='1')
    point('weapon_hmg', 800, -792, -340, targetname='kit')          # given after the pistol, so it is what you hold

    # more of them, at places the originals already walk
    for x, y, z, who, name, hp, angle in ((1280, -2304, 24, 'strogg', 'obj1', 45, 180), (1880, -1664, 24, 'obsidian', 'bs2', 40, 180),
                                          (1880, -848, 24, 'strogg', 'bs4', 60, 180), (1544, -1144, -136, 'obsidian', 'bs5', 40, 270)):
        point('target_botspawn', x, y, z, clientname=who, targetname=name, health=str(hp), angle=str(angle), spawnflags='4')

    # generous on the floor: a phone is harder to aim with
    for kind, x0, y0, z, dx, dy, n in (('item_armor_shard', 920, -2304, 24, 48, 0, 4), ('item_health_small', 1350, -1700, 24, 48, 0, 3),
                                       ('item_armor_shard', 2176, -1060, -40, 0, 48, 3), ('item_health_small', 1500, -808, 24, 0, -48, 2),
                                       ('item_armor_shard', 1164, -332, 184, 48, 0, 3), ('item_health_small', 1140, -96, -176, 48, 0, 3)):
        for i in range(n):
            point(kind, x0 + dx * i, y0 + dy * i, z)
    for kind, x, y, z in (('item_health', 1240, -2350, 24), ('ammo_hmg', 1000, -1700, 24), ('ammo_hmg', 2176, -940, -40),
                          ('ammo_taeon', 800, -152, -44), ('ammo_shells', 1760, -832, 24), ('item_health', 120, -800, 16)):
        point(kind, x, y, z)


ANCHOR = (800, -792, -340)     # the prop model hangs from here: its origin has to be indoors


def props(ents):
    """The torches, skulls and gargoyles: their model files aren't around, but their triangles are baked into the
    original compiled map, so lift them out of it and hand them back to the compiler as one model."""
    b = zipfile.ZipFile(DEMO + 'EntityPlus/pak0.pk3').read('maps/ep_example.bsp')
    lump = lambda i: struct.unpack_from('<ii', b, 8 + 8 * i)
    names = [b[lump(1)[0] + 72 * i:lump(1)[0] + 72 * i + 64].split(b'\0')[0].decode() for i in range(lump(1)[1] // 72)]
    surfaces = []
    for i in range(lump(13)[1] // 104):
        f = struct.unpack_from('<7i', b, lump(13)[0] + 104 * i)
        if f[2] == 3 and names[f[0]].startswith('models/'):
            verts = [struct.unpack_from('<10f', b, lump(10)[0] + 44 * (f[3] + v)) for v in range(f[4])]
            idx = struct.unpack_from('<%di' % f[6], b, lump(11)[0] + 4 * f[5])
            surfaces.append((names[f[0]], verts, [idx[j:j + 3] for j in range(0, len(idx), 3)]))
    mats = sorted({s[0] for s in surfaces})
    out = ['*3DSMAX_ASCIIEXPORT 200', '*MATERIAL_LIST {', '*MATERIAL_COUNT %d' % len(mats)]
    for i, m in enumerate(mats):
        out += ['*MATERIAL %d {' % i, '*MATERIAL_NAME "%s"' % m, '*MAP_DIFFUSE {', '*BITMAP "%s"' % m, '}', '}']
    out.append('}')
    for n, (shader, verts, tris) in enumerate(surfaces):
        out += ['*GEOMOBJECT {', '*NODE_NAME "p%d"' % n, '*MESH {', '*MESH_NUMVERTEX %d' % len(verts),
                '*MESH_NUMFACES %d' % len(tris), '*MESH_VERTEX_LIST {']
        out += ['*MESH_VERTEX %d %f %f %f' % ((i,) + tuple(a - o for a, o in zip(v[:3], ANCHOR))) for i, v in enumerate(verts)] + ['}', '*MESH_FACE_LIST {']
        out += ['*MESH_FACE %d: A: %d B: %d C: %d' % (i, t[0], t[2], t[1]) for i, t in enumerate(tris)] + ['}']
        out += ['*MESH_NUMTVERTEX %d' % len(verts), '*MESH_TVERTLIST {']
        out += ['*MESH_TVERT %d %f %f 0' % (i, v[3], 1 - v[4]) for i, v in enumerate(verts)] + ['}']
        out += ['*MESH_NUMTVFACES %d' % len(tris), '*MESH_TFACELIST {']
        out += ['*MESH_TFACE %d %d %d %d' % (i, t[0], t[2], t[1]) for i, t in enumerate(tris)] + ['}', '*MESH_NORMALS {']
        for i, t in enumerate(tris):
            out.append('*MESH_FACENORMAL %d 0 0 1' % i)
            out += ['*MESH_VERTEXNORMAL %d %f %f %f' % ((v,) + verts[v][7:10]) for v in (t[0], t[2], t[1])]
        out += ['}', '}', '*MATERIAL_REF %d' % mats.index(shader), '}']
    os.makedirs(WORK + '/extra/models/temple', exist_ok=True)
    open(WORK + '/extra/models/temple/props.ase', 'w').write('\n'.join(out) + '\n')
    ents[:] = [e for e in ents if not (e[0]['classname'] == 'misc_model' and e[0].get('model', '').startswith('models/mapobjects'))]
    ents.append(({'classname': 'misc_model', 'origin': '%d %d %d' % ANCHOR, 'model': 'models/temple/props.ase'}, []))
    print(len(surfaces), 'prop surfaces carried over')


def game_code():
    """EntityPlus's game code from ep_src (the list is each module's own .q3asm) -> {name in the pk3: path}"""
    bin_ = os.path.abspath('ep_src/bin')
    built = {}
    for mod, name in (('game', 'qagame'), ('cgame', 'cgame')):
        work = 'work/temple/code/' + mod
        os.makedirs(work, exist_ok=True)
        rel = lambda p: os.path.relpath(p, work).replace('\\', '/')     # lcc cannot take paths with spaces
        asm = []
        for entry in open('ep_src/code/%s/%s.q3asm' % (mod, mod)).read().split():
            if entry.startswith(('-', '"', '\\')):
                continue
            stem = entry.replace('\\', '/').split('/')[-1]
            source = next((p for d in (mod, 'game', 'qcommon') for p in ['ep_src/code/%s/%s.c' % (d, stem)] if os.path.exists(p)), None)
            if stem.endswith('_syscalls'):
                asm.append(rel('ep_src/code/%s/%s' % (mod, stem)))
                continue
            r = subprocess.run([bin_ + '\\lcc.exe', '-DQ3_VM', '-S', '-Wf-target=bytecode', '-Wf-g', '-I../../../../ep_src/code/cgame',
                                '-I../../../../ep_src/code/game', '-I../../../../ep_src/code/q3_ui', '-o', stem + '.asm', rel(source)],
                               cwd=work, env=dict(os.environ, PATH=bin_ + os.pathsep + os.environ['PATH']), capture_output=True, text=True)
            assert r.returncode == 0 or 'Do not use in VM' in r.stdout + r.stderr, stem + '\n' + (r.stdout + r.stderr)[:1500]
            if r.returncode == 0:
                asm.append(stem)
        out = os.path.join(work, name + '.qvm')
        if os.path.exists(out):
            os.remove(out)
        r = subprocess.run([bin_ + '\\q3asm.exe', '-o', name] + asm, cwd=work, capture_output=True, text=True)
        assert os.path.exists(out), (r.stdout + r.stderr)[-1500:]
        built['vm/%s.qvm' % name] = out
    return built


def heavy_minigun():
    """MetalHeart's minigun (from the demo's OpenArena side) in the place of EntityPlus's heavy machinegun"""
    guns, stock = zipfile.ZipFile(DEMO + 'baseoa/zz_mhguns.pk3'), zipfile.ZipFile(DEMO + 'baseoa/pak0.pk3')
    mine, theirs = 'models/weapons2/mhminigun/', 'models/weapons3/hmg/'
    files = {theirs + 'hmg' + part + '.md3': guns.read(mine + 'mhminigun' + part + '.md3') for part in ('', '_barrel', '_flash')}
    files[theirs + 'hmg_hand.md3'] = stock.read('models/weapons2/shotgun/shotgun_hand.md3')
    files[mine + 'skin.jpg'] = guns.read(mine + 'skin.jpg')
    files['icons/weap_hmg.tga'] = guns.read('icons/iconw_mhminigun.tga')
    for i in range(1, 5):
        files['sound/weapons/hmg/machgf%db.wav' % i] = guns.read('sound/weapons/mhminigun/fire.wav')
    return files


def wreck(box, spark):
    """what is left of the teleporter you arrived by, just behind where you stand -> (brushes, entities)"""
    cx, cy, floor = 800, -744, -394
    rnd, out, ents = random.Random(4), [], []
    out.append(decor.fitted(box, cx - 90, cy - 80, floor, cx + 90, cy + 60, floor + 1, 'demo/blast', 'common/nodraw', ('z1',)))
    out += decor.hoop((cx, cy, floor + 2), 46, 40, 'z', 0, 9, 5, 'demo/metal', sides=18)           # the foot of the ring
    for a0, a1, lean in ((150, 215, 0), (-25, 70, 6)):                                             # two stumps of the arch
        pts = [(cx + 52 * math.cos(math.radians(a)), cy + lean, floor + 56 + 58 * math.sin(math.radians(a))) for a in range(a0, a1, 13)]
        out += [decor.strut(p, q, 6, 'demo/metal') for p, q in zip(pts, pts[1:])]
        out.append(decor.spike(pts[-1], (pts[-1][0] + rnd.uniform(-14, 14), cy - 16, pts[-1][2] + 10), 6, 'demo/metal'))
    for _ in range(16):                                                                            # pieces of it everywhere
        x, y = cx + rnd.uniform(-95, 95), cy + rnd.uniform(-75, 45)
        tip = (x + rnd.uniform(-14, 14), y + rnd.uniform(-14, 14), floor + rnd.uniform(1, 9))
        out.append(decor.spike((x, y, floor + 1), tip, rnd.uniform(2, 6), 'demo/metal'))
    for dx, dy, dz, sh in ((-48, 0, 70, 'demo/spark_a'), (46, 4, 100, 'demo/spark_b'), (8, -20, 8, 'demo/spark_a')):
        out.append(spark(cx + dx, cy + dy, floor + dz, sh))
    ents.append(({'classname': 'light', 'origin': '%d %d %d' % (cx, cy - 10, floor + 50), 'light': '110', '_color': '0.3 0.8 1'}, []))
    return out, ents


def main():
    plain = os.environ.get('PLAIN')
    os.makedirs(WORK + '/extra/scripts', exist_ok=True); os.makedirs(WORK + '/extra/textures/demo', exist_ok=True)
    ents = read_map(open(SOURCE, encoding='latin-1').read())
    props(ents)
    pictures = dict(decor.pictures())
    from PIL import Image, ImageDraw, ImageFilter
    blast = Image.new('RGBA', (256, 256))                                    # a burnt star on the floor
    d, rnd = ImageDraw.Draw(blast), random.Random(9)
    for i in range(46):
        a = rnd.random() * math.tau
        r = rnd.uniform(70, 126)
        d.polygon([(128 + math.cos(a + .12) * 30, 128 + math.sin(a + .12) * 30), (128 + math.cos(a) * r, 128 + math.sin(a) * r),
                   (128 + math.cos(a - .12) * 30, 128 + math.sin(a - .12) * 30)], fill=(4, 4, 4, rnd.randrange(130, 230)))
    d.ellipse((66, 66, 190, 190), fill=(6, 5, 4, 240))
    pictures['blast'] = blast.filter(ImageFilter.GaussianBlur(3))
    for n, im in pictures.items():
        im.save(WORK + '/extra/textures/demo/%s.tga' % n)
    shader = decor.SHADER + ('textures/demo/blast\n{\n\tsurfaceparm nonsolid\n\tsurfaceparm trans\n\tpolygonOffset\n'
                             '\t{\n\t\tmap textures/demo/blast.tga\n\t\tblendfunc blend\n\t\trgbGen vertex\n\t}\n}\n')
    if not plain:
        change(ents)
        brushes, more = wreck(tut.box, tut.spark)
        ents.append(({'classname': 'func_group'}, decor.detail(brushes)))
        ents += more
    open(WORK + '/extra/scripts/zz_temple.shader', 'w').write(shader)
    have = {n.lower() for d in ('baseoa', 'EntityPlus') for f in os.listdir(DEMO + d) if f.endswith('.pk3')
            for n in zipfile.ZipFile('%s%s/%s' % (DEMO, d, f)).namelist()}
    listed = zipfile.ZipFile(DEMO + 'baseoa/pak0.pk3').read('scripts/shaderlist.txt').decode('latin-1').split()
    for n in listed:                                                        # the compiler reads this: fill its gaps
        if 'scripts/%s.shader' % n.lower() not in have:
            open(WORK + '/extra/scripts/%s.shader' % n, 'w').write('// listed by the game, never shipped\n')
    open(WORK + '/extra/scripts/shaderlist.txt', 'w').write('\n'.join(listed + ['ep_openarena', 'zz_temple']) + '\n')
    path = os.path.abspath(WORK + '/ep_example.map')
    with open(path, 'w', newline='\n', encoding='latin-1') as f:
        for keys, prims in ents:
            f.write('{\n' + ''.join('"%s" "%s"\n' % kv for kv in keys.items()) + ''.join('{\n%s\n}\n' % p for p in prims) + '}\n')
    q3map2 = [os.path.abspath('nr_dl/nr/q3map2.exe'), '-game', 'quake3', '-fs_basepath', DEMO.rstrip('/'), '-fs_game', 'EntityPlus',
              '-fs_pakpath', os.path.abspath(WORK + '/extra'),
              '-fs_pakpath', DEMO + 'baseoa']
    bsp = path[:-3] + 'bsp'
    for step, args in (('meta', ['-meta', path]), ('vis', ['-vis', bsp]), ('light', ['-light', '-fast', '-samples', '2', '-filter', '-bounce', '1', bsp])):
        with open('%s/%s.log' % (WORK, step), 'w') as log:
            subprocess.run(q3map2 + args, stdout=log, stderr=log, check=True)
        print(step, 'done', flush=True)
    assert 'leaked' not in open(WORK + '/meta.log').read(), 'the map leaks'
    subprocess.run([os.path.abspath('nr_dl/nr/mbspc.exe'), '-forcesidesvisible', '-bsp2aas', bsp, '-output', os.path.abspath(WORK)],
                   cwd=WORK, check=True, capture_output=True)
    with zipfile.ZipFile('work/temple/zz_temple.pk3', 'w', zipfile.ZIP_DEFLATED) as out:
        out.write(bsp, 'maps/ep_example.bsp')
        out.write(path[:-3] + 'aas', 'maps/ep_example.aas')
        out.writestr('scripts/zz_temple.shader', shader)
        for n in pictures:
            out.write(WORK + '/extra/textures/demo/%s.tga' % n, 'textures/demo/%s.tga' % n)
        if not plain:
            for n, path_ in game_code().items():
                out.write(path_, n)
            for n, data in heavy_minigun().items():
                out.writestr(n, data)
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import make_oa_ammo
            for n, data in make_oa_ammo.files().items():
                out.writestr(n, data)
            out.writestr('scripts/ep_example.arena', '{\nmap "ep_example"\nlongname "Temple Of Notre Dame"\ntype "ffa"\n}\n')
            out.writestr('scripts/zz_temple.bot', ''.join(
                '{\nname\t\t%s\nfunname\t\t%s\nmodel\t\t%s\nheadmodel\t%s\naifile\t\tbots/%s\n}\n\n' % (n, f, m, m, ai)
                for n, f, m, ai in (('Obsidian', 'Obsidian', 'obsidian', 'skelebot_c.c'), ('Strogg', 'Strogg', 'strogg', 'grunt_c.c'))))
            models = zipfile.ZipFile('work/temple/temple_models.pk3')
            for i in models.infolist():
                out.writestr(i.filename, models.read(i))
    print('built work/temple/zz_temple.pk3')


if __name__ == '__main__':
    main()
