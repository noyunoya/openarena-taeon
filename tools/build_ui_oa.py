"""Compile OpenArena 0.8.8's menu (oa_src, with our changes) with the mod tools and pack it.
   python -I tools/build_ui_oa.py <out.pk3>
oa_src is https://github.com/OpenArena/gamecode, branch oa-0.8.8; our changes are kept in tools/oa_ui.patch and
applied here if the checkout is still clean."""
import os, subprocess, sys, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN = os.path.join(ROOT, 'ep_src', 'bin')


def build(out):
    src = os.path.join(ROOT, 'oa_src'); code = os.path.join(src, 'code')
    patch = os.path.join(ROOT, 'tools', 'oa_ui.patch')
    git = lambda *a: subprocess.run(['git', '-C', src, *a], capture_output=True, text=True)
    if os.path.exists(patch) and not git('status', '--porcelain', '--untracked-files=no', 'code/q3_ui').stdout.strip():
        r = git('apply', patch); assert r.returncode == 0, r.stderr
    d = os.path.join(code, 'q3_ui', 'vm'); os.makedirs(d, exist_ok=True)
    env = dict(os.environ, PATH=BIN + os.pathsep + os.environ['PATH'])
    asm = []
    listed = open(os.path.join(code, 'q3_ui', 'q3_ui.q3asm')).read().split('\n')
    listed.insert(next(i for i, l in enumerate(listed) if l.strip() == 'ui_votemenu') + 1, 'ui_votemenu_custom')   # the list missed two
    listed.insert(listed.index(next(l for l in listed if l.strip() == 'ui_menu')), 'ui_firstconnect')
    for line in listed:
        entry = line.strip().replace('\\', '/')
        if not entry or entry.startswith('-o'): continue
        name = entry.split('/')[-1]
        if name == 'ui_syscalls':
            asm.append('../../ui/ui_syscalls'); continue
        path = next(p for p in (os.path.join(code, m, name + '.c') for m in ('q3_ui', 'game', 'qcommon')) if os.path.exists(p))
        r = subprocess.run([BIN + '\\lcc.exe', '-DQ3_VM', '-U_WIN32', '-U__WIN32__', '-UWIN32', '-S', '-Wf-target=bytecode', '-Wf-g',
                            '-I..\\..\\cgame', '-I..\\..\\game', '-I..\\..\\q3_ui', '-I..\\..\\qcommon', os.path.relpath(path, d).replace('\\', '/')],
                           cwd=d, env=env, capture_output=True, text=True)
        assert r.returncode == 0, name + '\n' + (r.stdout + r.stderr)[:1500]
        asm.append(name)
    if not os.path.exists(os.path.join(code, 'ui', 'ui_syscalls.asm')): raise SystemExit('ui_syscalls.asm missing')
    qvm = os.path.join(d, 'ui.qvm')
    if os.path.exists(qvm): os.remove(qvm)
    r = subprocess.run([BIN + '\\q3asm.exe', '-o', 'ui'] + asm, cwd=d, env=env, capture_output=True, text=True)
    assert r.returncode == 0 and os.path.exists(qvm), "\n".join(l for l in (r.stdout + r.stderr).split("\n") if "rror" in l.lower())
    art = os.path.join(ROOT, 'work', 'taeon_menu')                 # our title, backdrop and eaten lettering
    subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'tools', 'make_taeon_menu.py'), art], check=True)
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(qvm, 'vm/ui.qvm')
        for folder, _, files in os.walk(art):
            for f in files:
                p = os.path.join(folder, f)
                z.write(p, os.path.relpath(p, art).replace(os.sep, '/'))


if __name__ == '__main__':
    build(sys.argv[1])
    print('built', sys.argv[1])
