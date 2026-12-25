"""MetalHeart's guns for the OpenArena demo: our game code plus their models, icons and sounds, in one pk3.
   python -I tools/make_mhguns.py [out.pk3]        (default: the demo's baseoa/zz_mhguns.pk3)
Models are Geartrooper's (CC BY-NC), sounds Q009's (CC BY-SA); see CREDITS.md."""
import math
import os, re, sys, glob, math, shutil, zipfile, subprocess
from PIL import Image, ImageDraw, ImageFilter
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from q3write import write_md3
import build_oa_game
MH = 'C:/Games/cube-metalheart/packages/'
DEMO = 'C:/Games/openarena-demo/baseoa/'
WORK = os.path.join(ROOT, 'work', 'mhguns', 'pk3')

# name: (md5mesh, skin, sound, length in game units, where the back and the barrel line end up)
# ... and whether the mesh points backwards, and which joint is a spinning barrel
GUNS = {'mhrevolver': ('hudguns/pistol/revolver.md5mesh', 'hudguns/pistol/colt.png', 'q009/pistol.ogg', 17, -2.0, 3.0, 1, None),
        'mhrifle': ('hudguns/rifle/rifle.md5mesh', 'hudguns/rifle/sniper.png', 'q009/rifle.ogg', 40, -9.0, 1.5, 1, None),
        'mhminigun': ('hudguns/chaing/chaing.md5mesh', 'hudguns/chaing/m134.png', 'q009/minigun.ogg', 27, -5.0, -0.5, -1, 'Barrel'),
        'mhlauncher': ('hudguns/rocket/rl.md5mesh', 'hudguns/rocket/rl.png', 'q009/rlauncher.ogg', 42, -14.0, 2.5, 1, None),
        'mhimpact': ('hudguns/gl/gl.md5mesh', 'hudguns/gl/gl.png', 'q009/glauncher.ogg', 30, -7.0, 2.5, 1, None),
        'mhshotgun': ('hudguns/shotg/shotgun.md5mesh', 'hudguns/shotg/shotgun.png', 'q009/shotgun2.ogg', 34, -10.0, 2.0, 1, 'pump')}


def rot(q, v):
    x, y, z = q; w = -math.sqrt(max(0, 1 - x*x - y*y - z*z))
    tx, ty, tz = 2*(y*v[2]-z*v[1]), 2*(z*v[0]-x*v[2]), 2*(x*v[1]-y*v[0])
    return (v[0]+w*tx+y*tz-z*ty, v[1]+w*ty+z*tx-x*tz, v[2]+w*tz+x*ty-y*tx)


def md5(path, way):
    """rest pose: ([corner (pos, uv, joint name)...] three per triangle, {joint: pos}), turned so the barrel runs along +x"""
    t = open(path, errors='replace').read()
    joints = [(n, tuple(map(float, a.split())), tuple(map(float, b.split()))) for n, a, b in
              re.findall(r'"([^"]*)"\s+-?\d+\s+\(([^)]*)\)\s+\(([^)]*)\)', t.split('joints {')[1].split('}')[0])]
    turn = lambda p: (way*p[1], -way*p[0], p[2])
    corners = []
    for block in t.split('mesh {')[1:]:
        V = [(float(u), float(v), int(s), int(c)) for u, v, s, c in re.findall(r'vert\s+\d+\s+\(\s*(\S+)\s+(\S+)\s*\)\s+(\d+)\s+(\d+)', block)]
        W = [(int(j), float(b), tuple(map(float, p.split()))) for j, b, p in re.findall(r'weight\s+\d+\s+(\d+)\s+(\S+)\s+\(([^)]*)\)', block)]
        pts = []
        for u, v, s, c in V:
            p = [0, 0, 0]
            for j, bias, pos in W[s:s+c]:
                r = rot(joints[j][2], pos)
                for i in range(3): p[i] += (joints[j][1][i] + r[i]) * bias
            pts.append((turn(p), (u, v), joints[W[s][0]][0]))
        for tri in re.findall(r'tri\s+\d+\s+(\d+)\s+(\d+)\s+(\d+)', block):
            corners += [pts[int(k)] for k in tri]
    return corners, {n: turn(p) for n, p, q in joints}


def level(corners, joints, muzzle, up):
    """turn the mesh so its long axis is +x and `up` (a direction, or a joint that hangs below the gun) points up"""
    pts = [c[0] for c in corners]
    mid = [sum(p[i] for p in pts) / len(pts) for i in range(3)]
    cov = [[sum((p[i]-mid[i]) * (p[j]-mid[j]) for p in pts) for j in range(3)] for i in range(3)]
    unit = lambda v: [c / math.sqrt(sum(x*x for x in v)) for c in v]
    dot = lambda a, b: sum(x*y for x, y in zip(a, b))
    x = [1.0, 0.0, 0.0]
    for _ in range(100): x = unit([dot(row, x) for row in cov])
    if dot(x, [joints[muzzle][i]-mid[i] for i in range(3)]) < 0: x = [-c for c in x]
    if isinstance(up, str): up = [mid[i]-joints[up][i] for i in range(3)]
    z = unit([up[i] - x[i]*dot(up, x) for i in range(3)])
    y = [z[1]*x[2]-z[2]*x[1], z[2]*x[0]-z[0]*x[2], z[0]*x[1]-z[1]*x[0]]
    turn = lambda p: (dot(p, x), dot(p, y), dot(p, z))
    return [(turn(p), uv, j) for p, uv, j in corners], {n: turn(p) for n, p in joints.items()}


def straighten(corners, joints):
    """pitch and yaw the mesh until the two ends of the tube are level with each other"""
    xs = [c[0][0] for c in corners]; low, high = min(xs), max(xs)
    def middle(a, b):
        pts = [c[0] for c in corners if a <= c[0][0] <= b]
        return [(min(p[i] for p in pts) + max(p[i] for p in pts)) / 2 for i in range(3)]
    back, front = middle(low, low + (high-low)*0.05), middle(high - (high-low)*0.05, high)
    sy, sz = (front[1]-back[1]) / (front[0]-back[0]), (front[2]-back[2]) / (front[0]-back[0])
    shear = lambda p: (p[0], p[1] - p[0]*sy, p[2] - p[0]*sz)         # a few degrees: a shear will do
    return [(shear(p), uv, j) for p, uv, j in corners], {n: shear(p) for n, p in joints.items()}


def close_tube(corners):
    """the top of the launcher's tube was never modelled (nobody sees it in first person): mirror the underside up"""
    xs = [c[0][0] for c in corners]
    front = [c[0] for c in corners if c[0][0] > max(xs) - (max(xs)-min(xs))*0.05]       # the muzzle ring
    yc, zc = [(min(p[i] for p in front) + max(p[i] for p in front)) / 2 for i in (1, 2)]
    radius = (max(p[1] for p in front) - min(p[1] for p in front)) / 2
    out = list(corners)
    for i in range(0, len(corners), 3):
        tri = corners[i:i+3]
        if sum(p[2] for p, uv, j in tri)/3 < zc and all(math.hypot(p[1]-yc, p[2]-zc) <= radius*1.1 for p, uv, j in tri):
            a, b, c = (((p[0], p[1], 2*zc - p[2]), uv, j) for p, uv, j in tri)
            out += [a, c, b]                                    # a mirrored face winds the other way
    return out


def prepare(name, corners, joints):
    """put right what is particular to one mesh"""
    if name == 'mhrifle':
        up = [joints['bolt_base'][i]-joints['trigger'][i] for i in range(3)]
        corners, joints = level(corners, joints, 'muzzle_flash', up)
        corners = mirror_half(corners, joints['muzzle_flash'][1])    # its right side is mostly holes
    if name == 'mhlauncher':
        corners, joints = level(corners, joints, 'Flash', 'Trigger')
        roll = lambda p: (p[0], -p[2], p[1])                    # its two handles came out sideways
        corners, joints = [(roll(p), uv, j) for p, uv, j in corners], {n: roll(p) for n, p in joints.items()}
        corners, joints = straighten(corners, joints)
        corners = close_tube(corners)
    if name == 'mhimpact': corners = mirror_half(corners, joints['Muzzle_Flash'][1])
    if name == 'mhshotgun':
        corners = [c for i in range(0, len(corners), 3) if not corners[i][2].startswith('shell') for c in corners[i:i+3]]
        up = [joints['action'][i]-joints['trigger'][i] for i in range(3)]
        corners, joints = level(corners, joints, 'flash', up)
        corners = mirror_half(corners, joints['flash'][1])
    if name == 'mhrevolver': corners = mirror_half(corners, joints['tag_flash'][1])
    return corners, joints


def mirror_half(corners, c):
    """keep the half on the +y side of the plane y = c and add its mirror image: the first-person mesh leaves
    out most of the other side, which shows on a gun held in the left hand or seen by someone else"""
    out = []
    for i in range(0, len(corners), 3):
        tri, kept = corners[i:i+3], []
        for k in range(3):                                      # cut the triangle at the plane
            a, b = tri[k], tri[(k+1) % 3]
            da, db = a[0][1] - c, b[0][1] - c
            if da >= 0: kept.append(a)
            if da * db < 0:
                f = da / (da - db)
                kept.append((tuple(a[0][n] + (b[0][n]-a[0][n])*f for n in range(3)),
                             tuple(a[1][n] + (b[1][n]-a[1][n])*f for n in range(2)), a[2]))
        for k in range(1, len(kept) - 1):
            half = [kept[0], kept[k], kept[k+1]]
            other = [((p[0], 2*c - p[1], p[2]), uv, j) for p, uv, j in half]
            out += half + [other[0], other[2], other[1]]        # a mirrored face winds the other way
    return out


def normals(corners):
    acc = {}
    for i in range(0, len(corners), 3):
        a, b, c = (corners[i+k][0] for k in range(3))
        u = [b[k]-a[k] for k in range(3)]; v = [c[k]-a[k] for k in range(3)]
        n = (v[1]*u[2]-v[2]*u[1], v[2]*u[0]-v[0]*u[2], v[0]*u[1]-v[1]*u[0])          # MD3 faces wind clockwise
        for p in (a, b, c):
            s = acc.setdefault(p, [0, 0, 0])
            for k in range(3): s[k] += n[k]
    return {p: tuple(c / (math.sqrt(sum(x*x for x in s)) or 1) for c in s) for p, s in acc.items()}


def icon(corners, skin):
    """side view on a transparent square, barrel to the right"""
    W = 512
    xs = [p[0] for p, uv, j in corners]; zs = [p[2] for p, uv, j in corners]
    k = W * 0.94 / max(max(xs)-min(xs), max(zs)-min(zs))
    cx, cz = (max(xs)+min(xs))/2, (max(zs)+min(zs))/2
    im = Image.new('RGBA', (W, W)); d = ImageDraw.Draw(im); tex = skin.convert('RGB'); tw, th = tex.size
    tris = [corners[i:i+3] for i in range(0, len(corners), 3)]
    for tri in sorted(tris, key=lambda t: -sum(p[1] for p, uv, j in t)):                  # far side (+y) first
        u = sum(uv[0] for p, uv, j in tri)/3; v = sum(uv[1] for p, uv, j in tri)/3
        col = tuple(min(255, int(c*1.9+80)) for c in tex.getpixel((int(u % 1*tw), int(v % 1*th))))
        d.polygon([(W/2+(p[0]-cx)*k, W/2-(p[2]-cz)*k) for p, uv, j in tri], fill=col+(255,))
    rim = Image.new('RGBA', (W, W), (255, 190, 60, 0))                                 # outline, so it reads on the HUD
    rim.putalpha(im.getchannel('A').filter(ImageFilter.MaxFilter(21)))
    rim.alpha_composite(im)
    return rim.resize((64, 64), Image.LANCZOS)


def six(poly, oval):
    """a cylinder seen end on, its six chambers"""
    oval((36, 44, 92, 100))
    for k in range(6):
        x, y = 64 + 17 * math.cos(k * math.tau / 6), 72 + 17 * math.sin(k * math.tau / 6)
        oval((x - 7, y - 7, x + 7, y + 7), 0)
    oval((60, 68, 68, 76), 0)


def ammo_box(work):
    """the Revolver's ammo: OpenArena's crate with its own emblem and light (tools/make_oa_ammo.py)"""
    import make_oa_ammo as a
    crate, plate, colour = 'models/powerups/ammo/t_revolver', 'models/powerups/ammo/t_revolver2', (232, 214, 150)
    os.makedirs(os.path.join(work, 'models/powerups/ammo'), exist_ok=True)
    os.makedirs(os.path.join(work, 'icons'), exist_ok=True)
    os.makedirs(os.path.join(work, 'scripts'), exist_ok=True)
    box = a.renamed(a.m.read(a.BOX), {'models/powerups/ammo/machammo': crate, 'models/powerups/ammo/machammo2': plate})
    open(os.path.join(work, 'models/powerups/ammo/revolveram.md3'), 'wb').write(box)
    flat, cut = a.emblem(colour, six)
    flat.save(os.path.join(work, plate + '.tga'))
    cut.save(os.path.join(work, 'icons/icona_revolver.tga'))
    glow = ' '.join('%.2f' % (c / 255) for c in colour)
    open(os.path.join(work, 'scripts/zz_revolver_ammo.shader'), 'w').write(
        '%s\n{\n\t{\n\t\tmap models/powerups/ammo/ammobox.tga\n\t\trgbGen lightingDiffuse\n\t}\n'
        '\t{\n\t\tmap models/powerups/ammo/ammolights.tga\n\t\tblendfunc blend\n\t\trgbGen const ( %s )\n'
        '\t\talphaGen wave sawtooth 0 1 0 1\n\t}\n}\n\n%s\n{\n\t{\n\t\tmap %s.tga\n\t\trgbGen identity\n\t}\n}\n'
        % (crate, glow, plate, plate))


def build(out):
    shutil.rmtree(WORK, ignore_errors=True); os.makedirs(WORK)
    ffmpeg = glob.glob(os.path.join(ROOT, 'dl_ffmpeg', '**', 'ffmpeg.exe'), recursive=True)[0]
    stock = zipfile.ZipFile(DEMO + 'pak0.pk3')
    for name, (mesh, skinfile, sound, length, back, barrel, way, spin) in GUNS.items():
        d = 'models/weapons2/%s/' % name
        os.makedirs(os.path.join(WORK, d)); os.makedirs(os.path.join(WORK, 'icons'), exist_ok=True)
        corners, joints = md5(MH + 'models/' + mesh, way)
        corners, joints = prepare(name, corners, joints)
        muzzle = next(v for n, v in joints.items() if n.lower() in ('tag_flash', 'muzzle_flash', 'flash'))
        xs = [p[0] for p, uv, jn in corners]
        k = length / (max(xs) - min(xs))
        line = joints[spin] if spin else muzzle                 # what sits on the y = 0 line
        shift = (back - min(xs)*k, -line[1]*k, barrel - line[2]*k)
        place = lambda p: tuple(p[i]*k + shift[i] for i in range(3))
        corners = [(place(p), uv, jn) for p, uv, jn in corners]
        n = normals(corners)
        tags = [('tag_flash', place(muzzle))]
        body = [(p, n[p], uv) for p, uv, jn in corners if jn != spin]
        if spin:                                                # its own model, turned by the game around tag_barrel
            hub = place(joints[spin])
            tags.append(('tag_barrel', hub))
            moving = [(tuple(p[i] - hub[i] for i in range(3)), n[p], uv) for p, uv, jn in corners if jn == spin]
            write_md3(os.path.join(WORK, d, name + '_barrel.md3'), [(d + 'skin', moving[i:i+900]) for i in range(0, len(moving), 900)])
        write_md3(os.path.join(WORK, d, name + '.md3'), [(d + 'skin', body[i:i+900]) for i in range(0, len(body), 900)], tags)     # the engine takes 999 points a piece
        skin = Image.open(MH + 'models/' + skinfile)
        skin.convert('RGB').save(os.path.join(WORK, d, 'skin.jpg'), quality=92)
        icon(corners, skin).save(os.path.join(WORK, 'icons', 'iconw_%s.tga' % name))
        open(os.path.join(WORK, d, name + '_flash.md3'), 'wb').write(stock.read('models/weapons2/machinegun/machinegun_flash.md3'))
        s = os.path.join(WORK, 'sound', 'weapons', name); os.makedirs(s)
        subprocess.run([ffmpeg, '-y', '-loglevel', 'error', '-i', MH + 'sounds/' + sound, '-ac', '1', '-ar', '22050',
                        '-c:a', 'pcm_s16le', '-fflags', '+bitexact', os.path.join(s, 'fire.wav')], check=True)
    ammo_box(WORK)
    code = os.path.join(ROOT, 'work', 'oa_build', 'code.pk3')
    build_oa_game.build(code)
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        with zipfile.ZipFile(code) as c:
            for n in c.namelist(): z.writestr(n, c.read(n))
        for base, _, files in os.walk(WORK):
            for f in files:
                p = os.path.join(base, f); z.write(p, os.path.relpath(p, WORK).replace('\\', '/'))
    print('wrote', out)


if __name__ == '__main__':
    build(sys.argv[1] if len(sys.argv) > 1 else DEMO + 'zz_mhguns.pk3')
