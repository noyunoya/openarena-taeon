"""Compile OpenArena 0.8.8's game code (oa_src, with our changes) and pack it.   python -I tools/build_oa_game.py <out.pk3>
The file lists are the SDK's own (oa_src/windows_scripts/*.q3asm); the compiler is the one EntityPlus ships.
Our changes live in tools/oa_game.patch, applied here if the game folders are still clean."""
import os, subprocess, sys, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN = os.path.join(ROOT, 'ep_src', 'bin')
SRC = os.path.join(ROOT, 'oa_src')
CODE = os.path.join(SRC, 'code')


def qvm(module, listname, work):
    os.makedirs(work, exist_ok=True)
    env = dict(os.environ, PATH=BIN + os.pathsep + os.environ['PATH'])
    rel = lambda p: os.path.relpath(p, work).replace('\\', '/')          # lcc cannot take paths with spaces
    includes = ['-I' + rel(os.path.join(CODE, d)) for d in (module, 'game', 'qcommon')]
    asm = []
    for entry in open(os.path.join(SRC, 'windows_scripts', listname)).read().split():
        if entry.startswith(('-', '"')): continue
        name = entry.replace('\\', '/').split('/')[-1]
        if name.endswith('_syscalls'):
            asm.append(rel(os.path.join(CODE, module, name))); continue
        source = next(p for p in (os.path.join(CODE, d, name + '.c') for d in (module, 'game', 'qcommon')) if os.path.exists(p))
        r = subprocess.run([BIN + '\\lcc.exe', '-DQ3_VM', '-U_WIN32', '-U__WIN32__', '-UWIN32', '-S', '-Wf-target=bytecode', '-Wf-g',
                            *includes, '-o', name + '.asm', rel(source)], cwd=work, env=env, capture_output=True, text=True)
        assert r.returncode == 0, name + '\n' + (r.stdout + r.stderr)[:2000]
        asm.append(name)
    out = os.path.join(work, module + '.qvm')
    if os.path.exists(out): os.remove(out)
    r = subprocess.run([BIN + '\\q3asm.exe', '-o', module] + asm, cwd=work, env=env, capture_output=True, text=True)
    assert r.returncode == 0 and os.path.exists(out), '\n'.join(l for l in (r.stdout + r.stderr).split('\n') if 'rror' in l.lower())
    return out


def build(out):
    patch = os.path.join(ROOT, 'tools', 'oa_game.patch')
    git = lambda *a: subprocess.run(['git', '-C', SRC, *a], capture_output=True, text=True)
    if os.path.exists(patch) and not git('status', '--porcelain', '--untracked-files=no', 'code/game', 'code/cgame').stdout.strip():
        r = git('apply', patch); assert r.returncode == 0, r.stderr
    game = qvm('game', 'game.q3asm', os.path.join(ROOT, 'work', 'oa_build', 'game'))
    cgame = qvm('cgame', 'cgame.q3asm', os.path.join(ROOT, 'work', 'oa_build', 'cgame'))
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(game, 'vm/qagame.qvm')
        z.write(cgame, 'vm/cgame.qvm')
    print('wrote', out)


if __name__ == '__main__':
    build(sys.argv[1])
