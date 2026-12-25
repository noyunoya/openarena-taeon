"""Khrome's arena: the Tier 0 lesson room (tubes, target, door, lessons) opening onto OpenArena's Aggressor (GPL).
   python -I tools/make_khrome_map.py [out.pk3]      (default: the demo's baseoa/zz_demo_khrome.pk3)
Run tools/make_demo_tutorial.py first: the room is lifted out of the map it writes (work/demo_tutorial), and uses the
textures and models packed in zz_demo_tutorial.pk3.  Aggressor is turned back into map source and built with it."""
import glob, os, re, struct, subprocess, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_demo_tutorial as tut

OA = 'C:/Games/openarena-0.8.8/baseoa/'
DEMO = 'C:/Games/openarena-demo/'
MAP = 'demo_khrome'
# the lesson room stands on its own, well clear of the arena it came with and of Aggressor
ROOM = ((tut.X0 - 250, tut.Y0 - 250, tut.Z0 - 250), (tut.X1 + 250, tut.Y1 + 250, tut.Z1 + 500))


def theirs(name):
    """the newest copy of one of OpenArena's files, or None"""
    for pack in sorted(glob.glob(OA + '*.pk3'), key=str.upper, reverse=True):
        z = zipfile.ZipFile(pack)
        for n in z.namelist():
            if n.lower() == name:
                return z.read(n)


def in_room(points):
    return bool(points) and all(ROOM[0][k] <= p[k] <= ROOM[1][k] for p in points for k in range(3))


def points_of(block):
    """the points a brush or patch block is made of"""
    if 'patchDef' in block:
        return [tuple(map(float, m[:3])) for m in re.findall(r'\(\s*(-?[\d.]+) (-?[\d.]+) (-?[\d.]+) -?[\d.]+ -?[\d.]+\s*\)', block)]
    return [tuple(map(float, m)) for m in re.findall(r'\(\s*(-?[\d.]+) (-?[\d.]+) (-?[\d.]+)\s*\)', block)]


def q3map2(*args):
    return [os.path.abspath('nr_dl/nr/q3map2.exe'), '-game', 'quake3', '-fs_basepath', DEMO.rstrip('/'), '-fs_game', 'baseoa',
            '-fs_pakpath', os.path.abspath('work/demo_tutorial/q3'), *args]


def build(out):
    work = os.path.abspath('work/khrome_map'); os.makedirs(work, exist_ok=True)
    # Aggressor, back into source (the classic format, the same the room is written in)
    open(work + '/aggressor.bsp', 'wb').write(theirs('maps/aggressor.bsp'))
    subprocess.run(q3map2('-convert', '-format', 'map', work + '/aggressor.bsp'), check=True, capture_output=True)
    arena = tut.read_map(open(work + '/aggressor_converted.map', encoding='latin-1').read())
    room = tut.read_map(open('work/demo_tutorial/demo_tutorial.map', encoding='latin-1').read())

    world = [p for p in room[0][1] if in_room(points_of(p))]
    ents = []
    for keys, prims in room[1:]:
        origin = [tuple(map(float, keys['origin'].split()))] if 'origin' in keys else []
        where = [p for block in prims for p in points_of(block)] or origin
        if in_room(where) and keys.get('targetname') != 'into_arena':
            ents.append((keys, prims))
    assert world and any(k['classname'] == 'trigger_teleport' and k.get('target') == 'into_arena' for k, _ in ents), 'no room found'

    # the gate puts you out at one of Aggressor's own starting spots
    spawns = [k for k, _ in arena if k['classname'] == 'info_player_deathmatch']
    way_in = spawns[0]
    ents.append(({'classname': 'misc_teleporter_dest', 'targetname': 'into_arena', 'origin': way_in['origin'],
                  'angle': way_in.get('angle', '0')}, []))

    # a finished map keeps no lamps: hang new ones over everything worth walking to, and lift the darkest corners
    spots = []
    for k, _ in arena[1:]:
        if 'origin' in k and re.match(r'info_player|item_|weapon_|ammo_|misc_teleporter', k['classname']):
            p = tuple(map(float, k['origin'].split()))
            if all(sum((a - b) ** 2 for a, b in zip(p, q)) > 230 ** 2 for q in spots):
                spots.append(p)
    for x, y, z in spots:
        ents.append(({'classname': 'light', 'origin': '%d %d %d' % (x, y, z + 40), 'light': '260', '_color': '1 0.93 0.8'}, []))
    keys, prims = arena[0]
    keys = dict(keys, message='Proving Ground', _minlight='16')
    everything = [(keys, prims + world)] + ents + arena[1:]          # the room's start first: you begin there
    text = ''
    for keys, prims in everything:
        text += '{\n' + ''.join('"%s" "%s"\n' % kv for kv in keys.items()) + ''.join('{\n%s\n}\n' % p for p in prims) + '}\n'
    path = '%s/%s.map' % (work, MAP)
    open(path, 'w', encoding='latin-1', newline='\n').write(text)
    print('room: %d pieces, %d things; Aggressor: %d pieces' % (len(world), len(ents), len(prims) if False else len(arena[0][1])))

    bsp = '%s/%s.bsp' % (work, MAP)
    for step, args in (('meta', ['-meta', path]), ('vis', ['-vis', '-saveprt', bsp]),
                       ('light', ['-light', '-fast', '-filter', '-patchshadows', '-bounce', '3', '-gamma', '1.6', '-compensate', '1.3',
                                  '-samples', '2', bsp])):
        with open('%s/%s.log' % (work, step), 'w') as log:
            subprocess.run(q3map2(*args), stdout=log, stderr=log, check=True)
    assert 'leaked' not in open(work + '/meta.log').read(), 'the map leaks'
    subprocess.run([os.path.abspath('nr_dl/nr/mbspc.exe'), '-forcesidesvisible', '-bsp2aas', bsp, '-output', work],
                   cwd=work, check=True, capture_output=True)

    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(bsp, 'maps/%s.bsp' % MAP)
        z.write('%s/%s.aas' % (work, MAP), 'maps/%s.aas' % MAP)
        for ext in ('jpg', 'tga'):
            shot = theirs('levelshots/aggressor.' + ext)
            if shot:
                z.writestr('levelshots/%s.%s' % (MAP, ext), shot)
                break
    print('wrote', out)


if __name__ == '__main__':
    build(sys.argv[1] if len(sys.argv) > 1 else DEMO + 'baseoa/zz_demo_khrome.pk3')
