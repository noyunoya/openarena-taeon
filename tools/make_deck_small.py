"""The demo's Deck: the Deck16][ port shrunk a little, with music and more small health and armour.

Scales utmaps/assets/deck/maps/ut_deck16.map, compiles it in work/deck_small, and writes work/deck_small/small.pk3
(the Unreal port's pk3 with the new bsp/aas). make_demo_deck.py builds the demo's map from that when it is there.
The port itself, and the copy installed in Quake III, are not touched.   python -I tools/make_deck_small.py
"""
import math, os, re, subprocess, zipfile

SRC = 'utmaps/assets/deck/maps/ut_deck16.map'
PORT = 'C:/Program Files (x86)/Steam/steamapps/common/Quake 3 Arena/baseq3/zz_ut_deck.pk3'
DEMO = 'C:/Games/openarena-demo'
WORK = 'work/deck_small'
F = 0.85                        # size against the port
MUSIC = 'music/oa05.ogg'
SHARDS, VIALS = 30, 20          # extra pickups

POINT = re.compile(r'\( (\S+) (\S+) (\S+) \)')
TEXSCALE = re.compile(r'(\] \S+ )(\S+) (\S+)( \S+ \S+ \S+\s*)$')


def parse(text):
    """[(keys, [brush lines, ...])]"""
    ents, depth = [], 0
    for line in text.splitlines():
        s = line.strip()
        if s == '{':
            depth += 1
            if depth == 1: ents.append(({}, []))
            else: ents[-1][1].append([])
        elif s == '}':
            depth -= 1
        elif depth == 1 and s.startswith('"'):
            k, v = re.match(r'"([^"]*)" "(.*)"', s).groups()
            ents[-1][0][k] = v
        elif depth == 2 and s:
            assert s.startswith('('), 'not a plain brush: ' + s
            ents[-1][1][-1].append(s)
    return ents


def shrink(ents):
    for keys, brushes in ents:
        for b in brushes:
            for i, line in enumerate(b):
                line = POINT.sub(lambda m: '( %f %f %f )' % tuple(float(c) * F for c in m.groups()), line)
                b[i] = TEXSCALE.sub(lambda m: '%s%f %f%s' % (m[1], float(m[2]) * F, float(m[3]) * F, m[4]), line)
        for k in ('origin',):
            if k in keys: keys[k] = ' '.join('%.0f' % (float(c) * F) for c in keys[k].split())
        for k in ('height', 'speed'):
            if keys['classname'] == 'func_plat' and k in keys: keys[k] = '%.0f' % (float(keys[k]) * F)
        if keys['classname'] == 'light' and 'light' in keys:
            keys['light'] = '%.0f' % (float(keys['light']) * F * F)     # closer lamps, so weaker ones
        # items and fighters must still clear the floor, which the shrink brought up to them (items drop to it)
        x = keys.get('classname', '')
        if x.startswith(('item_', 'weapon_', 'ammo_', 'info_player', 'team_CTF', 'misc_teleporter')):
            o = [float(c) for c in keys['origin'].split()]
            keys['origin'] = '%.0f %.0f %.0f' % (o[0], o[1], o[2] + 13)


def solids(ents):
    """every brush a player or item would hit, as (planes, is it a hurting floor)"""
    out = []
    for keys, brushes in ents:
        name = keys['classname']
        if name not in ('worldspawn', 'func_group', 'trigger_hurt', 'func_plat'): continue
        for b in brushes:
            if any(t in b[0] for t in ('/unseen', '/waterside')) and name != 'trigger_hurt': continue
            planes = []
            for line in b:
                p, q, r = [tuple(map(float, m)) for m in POINT.findall(line)[:3]]
                u = [r[i] - p[i] for i in range(3)]; v = [q[i] - p[i] for i in range(3)]
                n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
                size = math.sqrt(sum(c * c for c in n))
                n = tuple(c / size for c in n)
                planes.append((n, sum(n[i] * p[i] for i in range(3))))
            out.append(planes)
            out[-1] = (planes, name == 'trigger_hurt')
    return out


def pickups(ents):
    world = solids(ents)
    # which side of a plane is inside depends on the winding, so ask a point we know is empty
    spawns = [tuple(map(float, k['origin'].split())) for k, _ in ents if k['classname'] == 'info_player_deathmatch']
    def hits(p, sign):
        return [hurt for planes, hurt in world
                if all(sign * (sum(n[i] * p[i] for i in range(3)) - d) <= 0.1 for n, d in planes)]
    sign = min((1, -1), key=lambda s: sum(bool(hits(p, s)) for p in spawns))
    assert not any(hits(p, sign) for p in spawns), 'spawn points test as solid'

    def floor_under(x, y, z):
        """the floor's height if an item fits here, safely"""
        if any(hits((x + dx, y + dy, z + dz), sign) for dx in (-15, 0, 15) for dy in (-15, 0, 15) for dz in (-4, 12)):
            return None
        for down in range(8, 49, 4):
            under = hits((x, y, z - down), sign)
            if under:
                if any(under): return None
                # solid all round, so it isn't on a ledge's lip
                if all(hits((x + dx, y + dy, z - down - 2), sign) for dx in (-24, 24) for dy in (-24, 24)):
                    return z - down
                return None
        return None

    # a few of the port's own pickups are tucked into a wall: move each to the nearest free spot
    def stuck(p):
        return any(hits((p[0] + dx, p[1] + dy, p[2] + dz), sign) for dx in (-16, 0, 16) for dy in (-16, 0, 16) for dz in (-15, 0, 16))
    moves = sorted(((dx, dy, dz) for dx in range(-40, 41, 4) for dy in range(-40, 41, 4) for dz in range(0, 29, 4)),
                   key=lambda m: math.hypot(*m))
    moved = 0
    for k, _ in ents:
        if not k['classname'].startswith(('item_', 'weapon_', 'ammo_')): continue
        o = tuple(map(float, k['origin'].split()))
        if stuck(o):
            free = next((q for q in (tuple(o[i] + m[i] for i in range(3)) for m in moves) if not stuck(q)), None)
            if free: k['origin'] = '%.0f %.0f %.0f' % free; moved += 1
    print(moved, 'stuck pickups moved')

    taken = [tuple(map(float, k['origin'].split())) for k, _ in ents
             if k['classname'].startswith(('item_', 'weapon_', 'ammo_', 'info_player'))]
    anchors = [tuple(map(float, k['origin'].split())) for k, _ in ents
               if k['classname'].startswith(('weapon_', 'ammo_', 'info_player_deathmatch'))]
    made = []
    for kind, count in (('item_armor_shard', SHARDS), ('item_health_small', VIALS)):
        have = 0
        order = anchors[0 if kind == 'item_armor_shard' else 1::2] + anchors[::-1]
        for ax, ay, az in order:
            if have >= count: break
            # a short row of up to three, running whichever way there is floor
            for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                row = []
                for step in (80, 128, 176):
                    x, y = ax + dx * step, ay + dy * step
                    floor = floor_under(x, y, az)
                    if floor is None or any(math.dist((x, y, az), t) < 44 for t in taken): break
                    # nothing may stand between it and the item it sits by, or it could be outside the map
                    if any(hits((ax + dx * d, ay + dy * d, az + 8), sign) for d in range(0, step + 1, 8)): break
                    row.append((x, y, floor + 24))
                if len(row) >= 2:
                    for p in row[:count - have]:
                        made.append(({'classname': kind, 'origin': '%.0f %.0f %.0f' % p}, []))
                        taken.append(p); have += 1
                    break
        print(have, kind, 'added')
    ents.extend(made)


# scaling opens one hairline crack where a floor meets two walls; fill it (found with q3map2 -leaktest)
PLUG = ((-885, 610, 415), (-875, 620, 426))


def plug(ents):
    lo, hi = PLUG
    tex = 'utm_deck/rclfwl1a'                               # the walls' own concrete
    out = []
    for axis in range(3):
        for side, at in ((-1, lo[axis]), (1, hi[axis])):
            i, j = (axis + 1) % 3, (axis + 2) % 3
            p0 = [0, 0, 0]; p0[axis] = at
            p1, p2 = list(p0), list(p0)
            p1[i if side < 0 else j] += 64
            p2[j if side < 0 else i] += 64
            axes = ('[ 0 1 0 0 ] [ 0 0 -1 0 ]', '[ 1 0 0 0 ] [ 0 0 -1 0 ]', '[ 1 0 0 0 ] [ 0 -1 0 0 ]')[axis]
            out.append('%s %s %s 0 1 1 0 0 0' % (' '.join('( %g %g %g )' % tuple(v) for v in (p0, p1, p2)), tex, axes))
    ents[0][1].append(out)


def main():
    os.makedirs(WORK + '/maps', exist_ok=True)
    ents = parse(open(SRC).read())
    shrink(ents)
    ents[0][0]['music'] = MUSIC
    pickups(ents)
    plug(ents)
    path = WORK + '/maps/ut_deck16.map'
    with open(path, 'w', newline='\n') as f:
        f.write(''.join('{\n' + ''.join('"%s" "%s"\n' % kv for kv in k.items()) +
                        ''.join('{\n%s\n}\n' % '\n'.join(b) for b in bs) + '}\n' for k, bs in ents))
    with zipfile.ZipFile(PORT) as port:                     # its shader and textures, for the lighting
        for n in port.namelist():
            if n.startswith(('textures/', 'scripts/')): port.extract(n, WORK + '/pak')
    bsp = WORK + '/maps/ut_deck16.bsp'
    q3map2 = [os.path.abspath('nr_dl/nr/q3map2.exe'), '-game', 'quake3', '-fs_basepath', DEMO, '-fs_game', 'baseoa',
              '-fs_pakpath', os.path.abspath(WORK + '/pak')]
    for step, args in (('meta', ['-meta', path]), ('vis', ['-vis', '-saveprt', bsp]),
                       ('light', ['-light', '-fast', '-patchshadows', '-samples', '2', '-filter', '-bounce', '4', bsp])):
        print(step, flush=True)
        with open('%s/%s.log' % (WORK, step), 'w') as log:
            subprocess.run(q3map2 + args, stdout=log, stderr=log, check=True)
    assert 'leaked' not in open(WORK + '/meta.log').read(), 'the map leaks'
    with open(WORK + '/aas.log', 'w') as log:
        subprocess.run([os.path.abspath('nr_dl/nr/mbspc.exe'), '-forcesidesvisible', '-bsp2aas', os.path.abspath(bsp),
                        '-output', os.path.abspath(WORK + '/maps')], stdout=log, stderr=log, cwd=WORK)
    assert os.path.exists(WORK + '/maps/ut_deck16.aas'), 'no bot navigation'
    with zipfile.ZipFile(PORT) as port, zipfile.ZipFile(WORK + '/small.pk3', 'w', zipfile.ZIP_DEFLATED) as out:
        for n in port.namelist():
            if n not in ('maps/ut_deck16.bsp', 'maps/ut_deck16.aas'): out.writestr(n, port.read(n))
        for ext in ('bsp', 'aas'):
            out.write('%s/maps/ut_deck16.%s' % (WORK, ext), 'maps/ut_deck16.' + ext)
    print('wrote', WORK + '/small.pk3')


if __name__ == '__main__':
    main()
