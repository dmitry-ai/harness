# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Aspect.Checks.TurnStatePerimeterCheck import TurnStatePerimeterCheck
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
from Df.Harness.Gate.JournalWriteGate import JournalWriteGate
from Df.Harness.Gate.ProtectedPathMutationSpecification import ProtectedPathMutationSpecification
import unittest
# 2026-12-30
# "Harden read-only journal and turn-state shell and Python AST inspection":
# https://github.com/dmitry-ai/harness/issues/1407
class T183(unittest.TestCase):
	_CWD = 'C:/work/proj'
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		jg = JournalWriteGate()
		py_dq = self._sh('python', '-c', "import os, sys, pathlib; sys.stdout.reconfigure(encoding='utf-8'); p = pathlib.Path('ꙮ/≺/1–20/1.md'); print(f'{p}: ' + p.read_text(encoding='utf-8').replace('a', 'b'))", '"')
		hdoc = self._py("python - << 'EOF'", 'from pathlib import Path', "print(Path('🕮/ꙮM/≺/1–20/1.md').read_text(encoding='utf-8').replace('x', 'y'))", 'EOF')
		ps_utf8 = '[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false); Get-Content "🕮/ꙮM/≺/1–20/1.md"'
		bash_ro = 'C:/tools/cygwin/bin/bash.exe -lc "cat ꙮ/≺/1–20/1.md"'
		pwsh_ro = self._pwsh('[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false); Get-Content ꙮ/≺/1–20/1.md')
		for ok in (py_dq, hdoc, ps_utf8, bash_ro, pwsh_ro):
			self.assertIsNone(jg.check('run_command', {'CommandLine': ok}, {'cwd': self._CWD}), ok)
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		chk = TurnStatePerimeterCheck()
		mk = lambda c: StageContext(stage=Stage.PRE_TOOL, target=TargetDescriptor(surface='shell', path='', tool_name='run_command', repo_root=self._CWD), tool_args={'CommandLine': c})
		ps_utf8 = '[Console]::InputEncoding = [Console]::OutputEncoding = $OutputEncoding = [System.Text.UTF8Encoding]::new($false); Get-Content ꘖ/data/turns/a.json'
		bash_ro = 'C:/tools/cygwin/bin/bash.exe -lc "cat ꘖ/data/turns/a.json"'
		hdoc = self._py("python - << 'EOF'", 'import json, pathlib', "print(json.loads(pathlib.Path('ꘖ/data/turns/a.json').read_text(encoding='utf-8')))", 'EOF')
		for ok in (ps_utf8, bash_ro, hdoc):
			self.assertEqual((), chk.evaluate(mk(ok)), ok)
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		jg = JournalWriteGate()
		pipe_py = 'ls ꙮ/≺/1.md | ' + self._sh('python', '-c', 'import sys, pathlib; [pathlib.Path(l.strip()).unlink() for l in sys.stdin]', '"')
		hdoc_w = self._py("python - << 'EOF'", 'from pathlib import Path', "Path('ꙮ/≺/1.md').write_text('x')", 'EOF')
		for bad in ('Get-ChildItem ꙮ/≺ | Remove-Item', 'find ꙮ/≺ -name "*.md" | xargs rm', pipe_py, hdoc_w, 'C:/tools/cygwin/bin/bash.exe -lc "rm ꙮ/≺/1.md"', self._pwsh('Remove-Item ꙮ/≺/1.md'), 'echo x > 🕮/ꙮM/≺/1.md', 'cat "${EVIL}" ꙮ/≺/1.md'):
			self.assertIsNotNone(jg.check('run_command', {'CommandLine': bad}, {'cwd': self._CWD}), bad)
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		chk = TurnStatePerimeterCheck()
		mk = lambda c: StageContext(stage=Stage.PRE_TOOL, target=TargetDescriptor(surface='shell', path='', tool_name='run_command', repo_root=self._CWD), tool_args={'CommandLine': c})
		hdoc_w = self._py("python - << 'EOF'", 'from pathlib import Path', "Path('ꘖ/data/turns/a.json').write_text('{}')", 'EOF')
		for bad in ('gci ꘖ/data/turns | ri -Force', 'find ꘖ/data/turns | xargs rm', 'C:/tools/cygwin/bin/bash.exe -lc "rm ꘖ/data/turns/a.json"', self._pwsh('Remove-Item ꘖ/data/turns/a.json'), hdoc_w):
			self.assertEqual(1, len(chk.evaluate(mk(bad))), bad)
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		spec = ProtectedPathMutationSpecification
		for ok_py in (self._py('import os, sys, io, codecs, sqlite3', "print(os.path.join('a', 'b'), os.listdir('.'))", "sys.stdout.reconfigure(encoding='utf-8')", "print(io.StringIO('ab').read().replace('a', 'c'))", "print(codecs.open('a.txt', 'r').read())", "sqlite3.connect('file:x.db?mode=ro', uri=True)", "sqlite3.connect(':memory:')"), self._py('def norm(s):', " return {k: v.replace('-', '_') for k, v in {'a': s}.items()}", "print(norm('x-y'))")):
			self.assertTrue(spec.is_readonly_python_code(ok_py), ok_py)
		for bad_py in (self._py('import os', 'm = os', "m.replace('a', 'b')"), self._py('import os', "os.replace('a', 'b')"), self._py('import os', "os.unlink('a')"), self._py('from pathlib import Path', "p = Path('a')", "p.replace('b')"), self._py('from pathlib import Path', "p = Path('a')", "p.copy('b')"), self._py('import sqlite3', "sqlite3.connect('file:x.db?mode=ro')"), self._py('import sqlite3', "sqlite3.connect('x.db', uri=True)"), self._py('import sys', "sys.modules['os']"), self._py('import io', "io.FileIO('a', 'w')"), self._py('import codecs', "codecs.open('a', 'w')")):
			self.assertFalse(spec.is_readonly_python_code(bad_py), bad_py)
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		jg, chk, spec = (JournalWriteGate(), TurnStatePerimeterCheck(), ProtectedPathMutationSpecification)
		mk = lambda c: StageContext(stage=Stage.PRE_TOOL, target=TargetDescriptor(surface='shell', path='', tool_name='run_command', repo_root=self._CWD), tool_args={'CommandLine': c})
		self.assertTrue(spec.is_readonly_python_code(self._py('import sqlite3', "c = sqlite3.connect('file:x.db?mode=ro', uri=True)", "c.execute('SELECT 1')")))
		for bad_py in (self._py('import io', 'f = io.open', "f('x', 'w')"), self._py('import codecs', 'f = codecs.open', "f('x', 'w')"), self._py('import sqlite3', 'c = sqlite3.connect', "c('x.db')"), self._py('from pathlib import Path', "f = Path('x').open", "f('w')"), self._py('from glob import os', "os.replace('a', 'b')"), self._py('import pathlib', "pathlib.shutil.make_archive('a', 'zip', '.')"), self._py('from pathlib import Path', "Path('a').copy_into('b')"), self._py('from pathlib import Path', "Path.replace(Path('a'), 'b')"), self._py('import sqlite3', "sqlite3.connect('file:x.db?mode=ro&mode=rwc', uri=True)"), self._py('import sqlite3', "sqlite3.connect(':memory:').execute(\"ATTACH DATABASE 'x' AS v\")"), self._py('import sqlite3', "sqlite3.connect(':memory:').execute(\"VACUUM INTO 'x'\")")):
			self.assertFalse(spec.is_readonly_python_code(bad_py), bad_py)
		for bad_j in ('find ꙮ/≺ -name "*.md" |\nxargs rm', 'Get-ChildItem ꙮ/≺ |\nRemove-Item', '$f = Get-ChildItem ꙮ/≺; Remove-Item $f', 'f=$(ls ꙮ/≺/1.md); rm "$f"', 'echo hi; > ꙮ/≺/1.md', 'bash -lc "echo hi; > ꙮ/≺/1.md"', self._pwsh('echo hi; > ꙮ/≺/1.md')):
			self.assertIsNotNone(jg.check('run_command', {'CommandLine': bad_j}, {'cwd': self._CWD}), bad_j)
		for bad_t in ('find ꘖ/data/turns |\nxargs rm', 'gci ꘖ/data/turns |\nri -Force', '$f = Get-ChildItem ꘖ/data/turns; Remove-Item $f', 'f=$(ls ꘖ/data/turns/a.json); rm "$f"', 'bash -lc "echo hi; > ꘖ/data/turns/a.json"'):
			self.assertEqual(1, len(chk.evaluate(mk(bad_t))), bad_t)
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		jg, spec = (JournalWriteGate(), ProtectedPathMutationSpecification)
		for bad_py in (self._py('from pathlib import _os', "_os.copyfile2('a', 'b')"), self._py('from collections import _sys', "_sys._getframe().f_builtins['open']('a', 'w')"), self._py('from enum import bltns', "bltns.open('r', 'w')"), self._py('from pathlib import Path', "Path('a')._delete()"), self._py('from pathlib import Path', "Path('a').lchmod(0)"), self._py('from pathlib import Path', "p = Path('a')", 'T = type(p)', "T.replace(p, 'b')")):
			self.assertFalse(spec.is_readonly_python_code(bad_py), bad_py)
		for ok_j in ('echo "note ꙮ" > /tmp/out.txt', "grep '\\ua66e' scripts/Df/Harness/Gate/JournalWriteGate.py > /tmp/out.txt"):
			self.assertIsNone(jg.check('run_command', {'CommandLine': ok_j}, {'cwd': self._CWD}), ok_j)
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		jg, spec = (JournalWriteGate(), ProtectedPathMutationSpecification)
		self.assertTrue(spec.is_readonly_python_code(self._py('from pathlib import Path', 'print(Path.cwd())')))
		for bad_py in (self._py('from pathlib import Path', "P, p = Path, Path('a')", "P.replace(p, 'b')"), self._py('from pathlib import Path', 'class Sub(Path): pass', "Sub.replace(Sub('a'), 'b')"), self._py('from pathlib import Path', "def f(P, p): return P.replace(p, 'b')", "f(Path, Path('a'))"), self._py('import pathlib', 'P = [pathlib.Path][0]', "p = [pathlib.Path('a')][0]", "P.replace(p, 'b')"), self._py('from pathlib import Path', "(P := Path) and (p := Path('a')) and P.replace(p, 'b')")):
			self.assertFalse(spec.is_readonly_python_code(bad_py), bad_py)
		for bad_j in ('p=$(ls ꙮ/≺/1.md); > "$p"', '$p = Get-ChildItem ꙮ/≺; > $p', 'cat ꙮ/≺/1.md; > "$f"', 'echo x > ꙮ/?/1.md', 'echo x > ꙮ/[≺]/1.md', 'echo x > ꙮ/{≺,res}/1.md'):
			self.assertIsNotNone(jg.check('run_command', {'CommandLine': bad_j}, {'cwd': self._CWD}), bad_j)
	# 2026-12-30
	# "Preserve quoted-space legacy paths and nested wrapper blocking in JournalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1429
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		jg = JournalWriteGate()
		for ok in ('git mv "🕮/ꙮ - Manual" "🕮/ꙮL"', 'git -C "C:/work/proj" mv "🕮/ꙮ - Manual" "🕮/ꙮL"', 'bash -lc \'git mv "🕮/ꙮ - Manual" "🕮/ꙮL"\''):
			self.assertIsNone(jg.check('run_command', {'CommandLine': ok}, {'cwd': self._CWD}), ok)
		py_w = self._sh('python', '-c', "open('ꙮ/≻/1.md','w').write('x')", '"')
		py_sys = self._sh('python', '-c', "import os; os.system('rm ꙮ/≻/1.md')", '"')
		py_sub = self._sh('python', '-c', "import subprocess; subprocess.run('rm ꙮ/≻/1.md', shell=True)", '"')
		hdoc = self._py("python - << 'EOF'", 'import os', "os.system('rm ꙮ/≻/1.md')", 'EOF')
		for bad in (py_w, py_sys, py_sub, hdoc, "[IO.File]::WriteAllText('ꙮ/≻/1.md','x')", 'eval "rm ꙮ/≻/1.md"', 'eval "rm -rf ꙮ"', 'iex "Remove-Item ꙮ/≻/1.md"', 'git mv ꙮ/≺/1.md x.md', 'rm 🕮/ꙮM/≺/1.md'):
			self.assertIsNotNone(jg.check('run_command', {'CommandLine': bad}, {'cwd': self._CWD}), bad)
	# 2026-12-30
	# "Preserve quoted-space legacy paths and nested wrapper blocking in JournalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1429
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		jg = JournalWriteGate()
		pw_com = 'pwsh ' + '-Com ' + '"Remove-Item ꙮ/≻/1.md"'
		pw_col = 'pwsh ' + '-Command:' + '"Remove-Item ꙮ/≻/1.md"'
		deep = 'bash -c "bash -c \'bash -c \\"bash -c \\\\\\"rm ꙮ/≻/1.md\\\\\\"\\"\'"'
		for bad in ('bash -c "rm ꙮ/≻/1.md"', 'bash -ec "rm ꙮ/≻/1.md"', 'bash -euc "rm ꙮ/≻/1.md"', 'sh -xc "rm ꙮ/≻/1.md"', 'bash -ec "rm -rf ꙮ"', 'bash -c -- "rm ꙮ/≻/1.md"', self._pwsh('Remove-Item ꙮ/≻/1.md'), pw_com, pw_col, 'cmd /c "del ꙮ\\≻\\1.md"', 'cmd /k "del ꙮ\\≻\\1.md"', 'cmd /c"del ꙮ\\≻\\1.md"', 'bash -c "(bash -c \'(rm ꙮ/≻/1.md)\')"', deep, 'git -c alias.mv="!rm ꙮ/≻/1.md" mv a b', 'BASH_ENV=e.sh bash -lc \'git mv "🕮/ꙮ - Manual" "🕮/ꙮL"\''):
			self.assertIsNotNone(jg.check('run_command', {'CommandLine': bad}, {'cwd': self._CWD}), bad)
	# 2026-12-30
	# "Preserve quoted-space legacy paths and nested wrapper blocking in JournalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1429
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		jg = JournalWriteGate()
		w4_ls = "bash -c 'bash -c ''bash -c ''''bash -c ''''''''ls x > ꙮ/≻/1.md'''''''''''''''"
		w4_git = "bash -c 'bash -c ''bash -c ''''bash -c ''''''''git status > ꙮ/≻/1.md'''''''''''''''"
		for bad in ('git rebase -x "rm ꙮ/≻/1.md" HEAD~1', 'git rebase --exec="rm ꙮ/≻/1.md" HEAD~1', 'git submodule foreach "rm ꙮ/≻/1.md"', 'git filter-branch --tree-filter "rm ꙮ/≻/1.md" HEAD', 'git difftool -x "rm ꙮ/≻/1.md"', 'git fetch --upload-pack="rm ꙮ/≻/1.md" origin', 'git clone -u "rm ꙮ/≻/1.md" repo dst', w4_ls, w4_git):
			self.assertIsNotNone(jg.check('run_command', {'CommandLine': bad}, {'cwd': self._CWD}), bad)
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`T183.t1()`
	# @used-by :meth:`T183.t10()`
	# @used-by :meth:`T183.t3()`
	# @used-by :meth:`T183.t4()`
	# @used-by :meth:`T183.t6()`
	@staticmethod
	def _pwsh(body: str) -> str:
		return 'pwsh ' + '-Command ' + f'"{body}"'
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`T183.t1()`
	# @used-by :meth:`T183.t2()`
	# @used-by :meth:`T183.t3()`
	# @used-by :meth:`T183.t4()`
	# @used-by :meth:`T183.t5()`
	# @used-by :meth:`T183.t6()`
	# @used-by :meth:`T183.t7()`
	# @used-by :meth:`T183.t8()`
	# @used-by :meth:`T183.t9()`
	@staticmethod
	def _py(*lines: str) -> str:
		return '\n'.join(lines)
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`T183.t1()`
	# @used-by :meth:`T183.t3()`
	# @used-by :meth:`T183.t9()`
	@staticmethod
	def _sh(exe: str, flag: str, body: str, q: str="'") -> str:
		return f'{exe} {flag} {q}{body}{q}'
if '__main__' == __name__:
	unittest.main()