"""The announcer's lines for the demo's fighters, from your own Quake III (id's: for your private copy only).
Quake III has only "<name> wins" for the cut fighters, so each name call is that line stopped short of "wins".
The game plays announce/<model>.wav as a bot spawns in single player and <bot name>_wins.wav when one wins.
   python -I tools/make_announcer.py      writes ep_dist/demo/announcer/; make_demo.py packs it"""
import array, io, os, wave, zipfile

PAK = 'C:/Program Files (x86)/Steam/steamapps/common/Quake 3 Arena/baseq3/pak0.pk3'
OUT = 'ep_dist/demo/announcer'
# file the game asks for on spawn -> the line it is cut from, and the second at which "wins" begins
CUT = {'flisk': ('flisk', 0.64), 'sergei': ('slammer', 0.76), 'xray': ('xray', 0.68), 'krusade': ('krusade', 0.72)}
WHOLE = ['Major', 'Sarge'] + ['%s_wins' % n for n in ('flisk', 'slammer', 'xray', 'krusade', 'major')]


def stopped(data, at):
    w = wave.open(io.BytesIO(data))
    rate = w.getframerate()
    assert w.getnchannels() == 1 and w.getsampwidth() == 2
    a = array.array('h', w.readframes(w.getnframes()))
    end, fade = int((at + 0.03) * rate), int(0.08 * rate)
    out = [a[i] * min(1.0, (end - i) / fade) for i in range(end)] + [0.0] * int(0.3 * rate)
    for delay, gain in ((0.047, 0.28), (0.083, 0.2), (0.131, 0.12)):        # the hall he speaks in
        d = int(delay * rate)
        for i in range(len(out) - 1, d - 1, -1):
            if i - d < end:
                out[i] += gain * out[i - d]
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as o:
        o.setnchannels(1); o.setsampwidth(2); o.setframerate(rate)
        o.writeframes(array.array('h', (max(-32768, min(32767, int(v))) for v in out)).tobytes())
    return buf.getvalue()


def lines():
    """-> {file name: wav}"""
    with zipfile.ZipFile(PAK) as q:
        read = lambda n: q.read('sound/player/announce/%s.wav' % n)
        got = {name: read(name) for name in WHOLE}
        got.update({name: stopped(read(line + '_wins'), at) for name, (line, at) in CUT.items()})
    return got


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    for name, data in lines().items():
        open('%s/%s.wav' % (OUT, name), 'wb').write(data)
    print(sorted(os.listdir(OUT)))
