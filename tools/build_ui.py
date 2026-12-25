"""Compile the menu (vm/ui.qvm) from the mod's q3_ui source and pack it on its own.
   python -I tools/build_ui.py <ep_src> <out.pk3> [NAME to #define ...]"""
import subprocess, sys, os, zipfile
root = os.path.abspath(sys.argv[1]); BIN = os.path.join(root, 'bin')
code = os.path.join(root, 'code'); d = os.path.join(code, 'q3_ui', 'vm'); os.makedirs(d, exist_ok=True)
lines = [l.strip().replace('\\', '/') for l in open(os.path.join(code, 'q3_ui', 'q3_ui.q3asm')) if l.strip() and not l.startswith('-o')]
asm = []; errors = 0
for entry in lines:
    name = entry.split('/')[-1]
    if name == 'ui_syscalls':
        asm.append('../../ui/ui_syscalls'); continue
    src = next((p for p in (os.path.join(code, m, name + '.c') for m in ('q3_ui', 'game')) if os.path.exists(p)), None)
    r = subprocess.run([BIN + '\\lcc.exe', '-DQ3_VM', '-S', '-Wf-target=bytecode', '-Wf-g', *['-D' + n for n in sys.argv[3:]], '-I..\\..\\cgame', '-I..\\..\\game', '-I..\\..\\q3_ui',
                        os.path.relpath(src, d).replace('\\', '/')], cwd=d, capture_output=True, text=True)
    if r.returncode: errors += 1; print('FAIL', name); print((r.stdout + r.stderr)[:1500])
    asm.append(name)
print('ui compile errors:', errors)
if errors: sys.exit(1)
r = subprocess.run([BIN + '\\q3asm.exe', '-o', 'ui'] + asm, cwd=d, capture_output=True, text=True)
print((r.stdout + r.stderr)[-600:])
qvm = os.path.join(d, 'ui.qvm')
if r.returncode or not os.path.exists(qvm): sys.exit(1)
with zipfile.ZipFile(sys.argv[2], 'w', zipfile.ZIP_DEFLATED) as z: z.write(qvm, 'vm/ui.qvm')
