import gzip, os, random, re, shutil, struct, subprocess
TOOLS = os.path.dirname(os.path.abspath(__file__))
os.chdir(os.path.expanduser('~/oa-android/commandergenius'))
def sub(path, old, new):
    s = open(path).read()
    if new in s: return
    assert s.count(old) == 1, (path, old); open(path, 'w').write(s.replace(old, new))
DATA_ZIP = 'https://github.com/noyunoya/OpenArena-Taeon/releases/download/v0.0.4/taeon-data.zip'   # tools/make_public_data.py
cfg = 'project/jni/application/openarena/AndroidAppSettings.cfg'
s = open(cfg).read()
for key, value in (('AppName', '"OpenArena:Taeon"'), ('AccessSdCard', 'y'), ('ReadObbFile', 'n'),
                   ('AppDataDownloadUrl', '"!Game logic|:baseoa/pak7-android.pk3:pak7-android.pk3^!OpenArena:Taeon data (373 MB)|' + DATA_ZIP + '"'),
                   ('AppCmdline', "'openarena +set fs_homepath /storage/emulated/0/OpenArena'")):
    s, n = re.subn(r'(?m)^%s=.*$' % key, lambda m: '%s=%s' % (key, value), s); assert n == 1, key
open(cfg, 'w').write(s)
sub('project/java/DataDownloader.java', '''		String [] downloadFiles = Globals.DataDownloadUrl;
		int total = 0;''', '''		// The game lives in OpenArena at the top of the phone's storage, where its owner can add and change files
		if( android.os.Build.VERSION.SDK_INT >= 30 )
		{
			while( !Environment.isExternalStorageManager() )
			{
				Status.setText("Allow \\"All files access\\" for OpenArena, then come back here");
				try { Thread.sleep(500); } catch( InterruptedException e ) {}
			}
		}
		File openFolder = new File(Environment.getExternalStorageDirectory(), "OpenArena");
		new File(openFolder, "baseoa").mkdirs();
		Globals.DataDir = openFolder.getAbsolutePath();
		outFilesDir = Globals.DataDir;

		String [] downloadFiles = Globals.DataDownloadUrl;
		int total = 0;''')
# SDL 1.2 counts mouse buttons from 1; starting at 0 shifts by -1, which new compilers turn into a startup crash
sub('project/jni/sdl-1.2/src/events/SDL_mouse.c', 'for ( i = 0; i < sizeof(SDL_ButtonState)*8; ++i ) {',
    'for ( i = 1; i <= sizeof(SDL_ButtonState)*8; ++i ) {')
# PNG headers sit at any address in the file; unpacked, new compilers read two fields at once, which 32-bit ARM faults on
for name in ('PNG_ChunkHeader', 'PNG_Chunk_IHDR'):
    sub('project/jni/application/openarena/engine/code/renderer/tr_image_png.c',
        'struct %s\n{' % name, 'struct __attribute__((packed)) %s\n{' % name)
# "Get custom content": the screen that installs mods and maps (tools/android/TaeonContent.java)
shutil.copy(os.path.join(TOOLS, 'android', 'TaeonContent.java'), 'project/java/')
shutil.copy(os.path.join(TOOLS, '..', 'extras', 'pak1_openarena.pk3'),
            'project/jni/application/openarena/AndroidData/entityplus-fix.pk3')
# the touch buttons, turned the same corroded green.  Each file is a gzipped count, then pictures: width, height, format
# (big-endian) and the pixels.  Always starts from the untouched file in git, so running this again changes nothing
def green_buttons(data):
    rng = random.Random(5)
    grain = [[rng.random() for _ in range(64)] for _ in range(64)]
    stops = ((0, (0, 14, 0)), (.5, (58, 150, 40)), (1, (205, 255, 170)))
    def tint(x, y, r, g, b):
        lum = (r * 30 + g * 59 + b * 11) / 25500
        for (a, ca), (z, cz) in zip(stops, stops[1:]):
            if lum <= z: break
        c = [p + (q - p) * (lum - a) / (z - a) for p, q in zip(ca, cz)]
        u, v = x / 11, y / 11                                        # soft blotches, not speckle
        i, j, u, v = int(u) % 63, int(v) % 63, u % 1, v % 1
        n = (grain[j][i] * (1 - u) + grain[j][i + 1] * u) * (1 - v) + (grain[j + 1][i] * (1 - u) + grain[j + 1][i + 1] * u) * v
        if n > .72: c = [c[0] * .8 + 45, c[1] * .72, c[2] * .45]     # rust
        elif n < .28: c = [k * .5 for k in c]                        # pits
        return [max(0, min(255, int(v))) for v in c]
    out, pos = bytearray(data), 4
    while pos < len(data):
        w, h, kind = struct.unpack_from('>III', data, pos); pos += 12
        for y in range(h):
            for x in range(w):
                if kind == 2:
                    out[pos:pos + 3] = bytes(tint(x, y, *data[pos:pos + 3])); pos += 4
                    continue
                v = struct.unpack_from('<H', data, pos)[0]
                if kind == 1:
                    r, g, b = tint(x, y, (v >> 12) * 17, (v >> 8 & 15) * 17, (v >> 4 & 15) * 17)
                    v = (r >> 4) << 12 | (g >> 4) << 8 | (b >> 4) << 4 | (v & 15)
                else:
                    r, g, b = tint(x, y, (v >> 11) * 255 // 31, (v >> 6 & 31) * 255 // 31, (v >> 1 & 31) * 255 // 31)
                    v = (r >> 3) << 11 | (g >> 3) << 6 | (b >> 3) << 1 | (v & 1)
                struct.pack_into('<H', out, pos, v); pos += 2
    assert pos == len(data), 'button file not understood'
    return bytes(out)

for name in subprocess.check_output(['git', 'ls-files', 'project/res/raw/*.raw'], text=True).split():
    packed = subprocess.check_output(['git', 'show', 'HEAD:' + name])
    open(name, 'wb').write(gzip.compress(green_buttons(gzip.decompress(packed)), 9, mtime=0))
    print('green buttons', name)

# part of the app itself, reached by the button on the start screen: no icon of its own
manifest = 'project/AndroidManifestTemplate.xml'
text = open(manifest).read()
open(manifest, 'w').write(re.sub(r'\t\t<activity android:name="TaeonContent".*?</activity>\n', '', text, flags=re.S))
sub(manifest, '\t\t<activity android:name="RestartMainActivity"',
    '\t\t<activity android:name="TaeonContent" android:label="Get custom content" android:exported="false"\n'
    '\t\t\t\t  android:process=":content" android:theme="@android:style/Theme.DeviceDefault" />\n'
    '\t\t<activity android:name="RestartMainActivity"')
# two-finger gestures start turned off; a phone that already saved them on is switched off once, then left to its owner
settings = 'project/java/Settings.java'
sub(settings, """		for( int i = 0; i < Globals.MultitouchGesturesUsed.length; i++ )
			Globals.MultitouchGesturesUsed[i] = true;
""", """		for( int i = 0; i < Globals.MultitouchGesturesUsed.length; i++ )
			Globals.MultitouchGesturesUsed[i] = false;
		p.getSharedPreferences("taeon", 0).edit().putBoolean("gesturesOff", true).apply();
""")
sub(settings, """			Log.i("SDL", "libSDL: Settings.LoadConfig(): loaded settings successfully");
""", """			if( !p.getSharedPreferences("taeon", 0).getBoolean("gesturesOff", false) )
			{
				for( int i = 0; i < Globals.MultitouchGesturesUsed.length; i++ )
					Globals.MultitouchGesturesUsed[i] = false;
				p.getSharedPreferences("taeon", 0).edit().putBoolean("gesturesOff", true).apply();
			}
			Log.i("SDL", "libSDL: Settings.LoadConfig(): loaded settings successfully");
""")
# the data zip is left alone when the folder already holds all of it (copied by hand, or fetched before): never write
# over someone's own files.  zz_zombie.pk3 is the last pack in the zip, so a download cut short is fetched again
sub('project/java/DataDownloader.java', """		HttpURLConnection request = null;
		long totalLen = 0;
""", """		if( DataDownloadUrl.contains("taeon-data.zip") && new File(getOutFilePath("baseoa/zz_zombie.pk3")).exists() )
			return true;

		HttpURLConnection request = null;
		long totalLen = 0;
""")
sub('project/java/Video.java', 'String commandline = Globals.CommandLine;',
    'String commandline = Globals.CommandLine;\n\t\tcommandline += TaeonContent.modArgs();')
# our icon (tools/make_taeon_icon.py); pelya's icon.png is a link into the engine, so it is replaced, not written through
for name in ('icon.png', 'banner.png'):
    to = 'project/jni/application/openarena/' + name
    if os.path.lexists(to):
        os.remove(to)
    shutil.copy(os.path.join(TOOLS, 'android', name), to)
# the loading screen: our logo, pulsing and shining while the game unpacks or downloads
shutil.copy(os.path.join(TOOLS, 'android', 'TaeonLogoView.java'), 'project/java/')
shutil.copy(os.path.join(TOOLS, 'android', 'logo.png'), 'project/jni/application/openarena/AndroidData/logo.png')
sub('project/java/MainActivity.java', 'ImageView img = new ImageView(this);', 'ImageView img = new TaeonLogoView(this);')
# the start screen: very dark green, terminal buttons, and a way into Taeon Content
shutil.copy(os.path.join(TOOLS, 'android', 'TaeonStyle.java'), 'project/java/')
J = 'project/java/MainActivity.java'
sub(J, '_layout2.addView(_btn);', 'TaeonStyle.terminal(_btn);\n\t\t\t_layout2.setGravity(android.view.Gravity.CENTER);\n\t\t\t_layout2.addView(_btn);\n\t\t\t_content = TaeonStyle.contentButton(this);\n\t\t\t_layout2.addView(_content);')
sub(J, 'Parent._layout2.removeView(Parent._btn);', 'Parent._layout2.removeView(Parent._btn);\n\t\t\tParent._layout2.removeView(Parent._content);')
sub(J, 'private Button _btn = null;', 'private Button _btn = null;\n\tprivate Button _content = null;\n\tstatic volatile boolean holdForContent = false;')
sub(J, 'set.applyTo(_layout);', 'set.applyTo(_layout);\n\t\t_layout.setBackgroundColor(TaeonStyle.BACK);')
sub(J, 'Log.i("SDL", "libSDL: Timeout reached in startup screen, process with downloader");', 'while( holdForContent ) try { Thread.sleep(200); } catch( InterruptedException e ) {}\n\t\t\t\t\tLog.i("SDL", "libSDL: Timeout reached in startup screen, process with downloader");')
sub(J, 'Parent._tv.setText(R.string.init);', 'Parent._tv.setText(R.string.init);\n\t\t\tTaeonStyle.text(Parent._tv);')
s = open(J).read()
if 'holdForContent = false;\n\t\tsuper.onResume' not in s:
    assert s.count('super.onResume();') == 1
    open(J, 'w').write(s.replace('super.onResume();', 'holdForContent = false;\n\t\tsuper.onResume();'))
# the vorbis decoder needs its reader on an 8 byte boundary; the game's zone memory only gives 4, so use the system's
ogg = 'project/jni/application/openarena/engine/code/client/snd_codec_ogg.c'
sub(ogg, 'vf = Z_Malloc(sizeof(OggVorbis_File));', 'vf = calloc(1, sizeof(OggVorbis_File));')
s = open(ogg).read()
open(ogg, 'w').write(s.replace('Z_Free(vf);', 'free(vf);').replace('Z_Free(stream->ptr);', 'free(stream->ptr);'))
print('patched')
