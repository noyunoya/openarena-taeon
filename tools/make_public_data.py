"""The data the Android app downloads on first start: the demo's baseoa, without what may not be passed on.
   python -I tools/make_public_data.py      writes ep_dist/release/taeon-data.zip
Left out: id Software's announcer calls (zz_demo.pk3) and the intro video (footage of the OpenArena REMIX and Quake III)."""
import glob, io, os, zipfile

DEMO = 'C:/Games/openarena-demo/'
OUT = 'ep_dist/release/taeon-data.zip'
LEFT_OUT = {'zz_demo.pk3': lambda n: n.startswith('sound/player/announce/'),
            'zz_demo_video.pk3': lambda n: n.lower() == 'video/intro.roq'}


def filtered(path, gone):
    old, new = zipfile.ZipFile(path), io.BytesIO()
    with zipfile.ZipFile(new, 'w', zipfile.ZIP_STORED) as z:
        for n in old.namelist():
            if not gone(n): z.writestr(n, old.read(n))
    return new.getvalue()


def id_files():
    """size and checksum of everything in your own Quake III, to make sure none of it goes out"""
    found = set()
    for pattern in ('C:/Program Files (x86)/Steam/steamapps/common/Quake 3 Arena/baseq3/pak*.pk3', 'C:/Games/*/baseq3/pak*.pk3'):
        for p in glob.glob(pattern):
            found |= {(i.file_size, i.CRC) for i in zipfile.ZipFile(p).infolist() if i.file_size > 64}
    return found


if __name__ == '__main__':
    theirs = id_files()
    assert theirs, 'no Quake III found to compare with'
    with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED) as out:
        for p in sorted(glob.glob(DEMO + 'baseoa/*.pk3')):
            name = os.path.basename(p)
            data = filtered(p, LEFT_OUT[name]) if name in LEFT_OUT else open(p, 'rb').read()
            same = [i.filename for i in zipfile.ZipFile(io.BytesIO(data)).infolist() if (i.file_size, i.CRC) in theirs]
            if same: print('SAME AS QUAKE III in', name, len(same), same[:6])
            out.writestr('baseoa/' + name, data)
        for f in ('COPYING', 'CREDITS'):
            out.write(DEMO + f, 'baseoa/' + f + '.txt')
        # the early Temple Of Notre Dame: EntityPlus as its authors give it out (CC BY-NC, their licence files with it),
        # the fix that lets its example map run in OpenArena, and our rebuild of that map
        for f in ('pak0.pk3', 'pak1_openarena.pk3', 'zz_temple.pk3', 'zz_zdemo_menu.pk3'):
            data = open(DEMO + 'EntityPlus/' + f, 'rb').read()
            same = [i.filename for i in zipfile.ZipFile(io.BytesIO(data)).infolist() if (i.file_size, i.CRC) in theirs]
            if same: print('SAME AS QUAKE III in', f, len(same), same[:6])
            out.writestr('EntityPlus/' + f, data)
        for f in sorted(glob.glob('ep_src/assets/entityplus/docs/*.txt')):
            out.write(f, 'EntityPlus/docs/' + os.path.basename(f))
        # last on purpose: the app takes this file as the sign that everything before it arrived (TaeonUpdate.java)
        version = open('tools/oa_android_folder.py').read().split('/releases/download/')[1].split('/')[0]
        out.writestr('baseoa/taeon-version.txt', version + '\n')
    print('wrote', OUT, os.path.getsize(OUT) // 1000000, 'MB')
