# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Aspect.Checks.TurnStatePerimeterCheck import TurnStatePerimeterCheck
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Gate.JournalWriteGate import JournalWriteGate
from Df.Harness.Gate.ProtectedPathMutationSpecification import ProtectedPathMutationSpecification
import unittest
# 2026-12-30
# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
# protected paths":
# https://github.com/dmitry-ai/harness/issues/1364
class T177(unittest.TestCase):
	_CWD = 'C:/work/proj'
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		jg = JournalWriteGate()
		py_ro = self._sh('python', '-c', 'from pathlib import Path; print(Path("ꙮ/≺/1.md").read_text())')
		for ok in ('Get-ChildItem ꙮ/≺ | Where-Object { $_.Length -gt 0 } | ForEach-Object { $_.Name }', py_ro, 'jq . ꙮ/≺/1.md', 'cut -d: -f1 ꙮ/≺/1.md', 'sort ꙮ/≺/1.md', "awk '{print $1}' ꙮ/≺/1.md", 'uniq ꙮ/≺/1.md', 'git -c core.quotepath=false status ꙮ/≺/1.md'):
			self.assertIsNone(jg.check('run_command', {'CommandLine': ok}, {'cwd': self._CWD}), ok)
		py_w = self._sh('python', '-c', 'open("ꙮ/≺/1.md", "w").write("x")')
		py_u = self._sh('python', '-c', 'from pathlib import Path; Path("ꙮ/≺/1.md").unlink()')
		for bad in ('Get-ChildItem ꙮ/≺ | ForEach-Object { Remove-Item $_ }', 'Get-ChildItem ꙮ/≺ | ForEach-Object { Set-Content $_ x }', py_w, py_u, 'git -c core.fsmonitor=evil status ꙮ/≺/1.md', 'git -c alias.s=!rm s ꙮ/≺/1.md', 'awk -i inplace "{print}" ꙮ/≺/1.md', 'awk "BEGIN{system(\\"rm\\")}" ꙮ/≺/1.md', 'sort -o ꙮ/≺/1.md a.txt', 'uniq a.txt ꙮ/≺/1.md'):
			self.assertIsNotNone(jg.check('run_command', {'CommandLine': bad}, {'cwd': self._CWD}), bad)
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		chk = TurnStatePerimeterCheck()
		mk = lambda c: StageContext(stage=Stage.PRE_TOOL, target=TargetDescriptor(surface='shell', path='', tool_name='run_command', repo_root=self._CWD), tool_args={'CommandLine': c})
		py_ro = self._sh('python', '-c', 'import json; from pathlib import Path; print(json.loads(Path("ꘖ/data/turns/a.json").read_text()))')
		for ok in ('Get-ChildItem ꘖ/data/turns | Where-Object { $_.Length -gt 0 } | ForEach-Object { $_.Name }', py_ro, 'jq . ꘖ/data/turns/a.json', "awk '{print $1}' ꘖ/data/turns/a.json", 'git -c core.quotepath=false status ꘖ/data/turns/a.json'):
			self.assertEqual((), chk.evaluate(mk(ok)), ok)
		py_w = self._sh('python', '-c', 'from pathlib import Path; Path("ꘖ/data/turns/a.json").write_text("x")')
		py_dyn = self._sh('python', '-c', 'f = open; f("ꘖ/data/turns/a.json", "w")')
		py_syn = self._sh('python', '-c', 'x = "ꘖ/data/turns/a.json"; def broken(:')
		for bad in ('Get-ChildItem ꘖ/data/turns | ForEach-Object { Remove-Item $_ }', 'Get-ChildItem ꘖ/data/turns | ForEach-Object { echo x > ꘖ/data/turns/a.json }', py_w, py_dyn, py_syn, 'git add ꘖ/data/turns/a.json', 'git -c core.pager=sh log ꘖ/data/turns/a.json', 'echo x > ꘖ/data/turns/a.json'):
			self.assertEqual(1, len(chk.evaluate(mk(bad))), bad)
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		spec = ProtectedPathMutationSpecification
		inv_ok = CommandParser.parse_all('git -c color.ui=never -c i18n.logOutputEncoding=utf-8 log')[0]
		self.assertTrue(spec.is_readonly_invocation(inv_ok, allow_git_write=False))
		self.assertFalse(spec.is_readonly_invocation(inv_ok, allow_git_write=False, depth=5))
		for bad_cmd in ('git -c diff.external=sh diff', 'git -c core.hooksPath=/tmp status', 'git diff --output=a.txt', 'git branch -D main', 'Where-Object { Remove-Item $_ }', 'ForEach-Object { $_.Delete() }'):
			invs = CommandParser.parse_all(bad_cmd)
			self.assertFalse(all((spec.is_readonly_invocation(i) for i in invs)), bad_cmd)
		self.assertTrue(spec.is_readonly_python_code(self._py('from pathlib import Path', 'Path("a").open("r").read()')))
		for bad_py in (self._py('import os', 'os.open("a", 1)'), self._py('import subprocess', 'subprocess.run(["ls"])'), self._py('from pathlib import Path', 'Path("a").open("w")'), 'open("a", mode="a")'):
			self.assertFalse(spec.is_readonly_python_code(bad_py), bad_py)
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		jg, chk = (JournalWriteGate(), TurnStatePerimeterCheck())
		mk = lambda c: StageContext(stage=Stage.PRE_TOOL, target=TargetDescriptor(surface='shell', path='', tool_name='run_command', repo_root=self._CWD), tool_args={'CommandLine': c})
		for ok in ('git add ꙮ/≺/1.md', 'git push origin main ꙮ/≺/1.md', 'cat ꙮ/≺/1.md 2>&1', 'Get-Content ꙮ/≺/1.md 2>$null', 'PYTHONUTF8=1 cat ꙮ/≺/1.md', 'git symbolic-ref --short HEAD && cat ꙮ/≺/1.md', 'git branch -a && cat ꙮ/≺/1.md', 'git tag -l 2026-* && cat ꙮ/≺/1.md'):
			self.assertIsNone(jg.check('run_command', {'CommandLine': ok}, {'cwd': self._CWD}), ok)
		for bad in ('git rm ꙮ/≺/1.md', 'git mv ꙮ/≺/1.md x.md', 'git restore ꙮ/≺/1.md', 'cat `rm ꙮ/≺/1.md`', 'GIT_EXTERNAL_DIFF=evil git diff ꙮ/≺/1.md', 'GIT_CONFIG_COUNT=1 git status ꙮ/≺/1.md', 'npx -p evil cat ꙮ/≺/1.md', 'git grep -O sh x ꙮ/≺/1.md', 'git symbolic-ref HEAD refs/heads/x ꙮ/≺/1.md', 'git symbolic-ref -d HEAD ꙮ/≺/1.md', 'git branch --set-upstream-to=origin/main ꙮ/≺/1.md', 'awk -d out "{print}" ꙮ/≺/1.md', 'awk --pretty-print=out "{print}" ꙮ/≺/1.md'):
			self.assertIsNotNone(jg.check('run_command', {'CommandLine': bad}, {'cwd': self._CWD}), bad)
		for bad_cli in ('python scripts/harness.py status $(rm ꙮ/≺/1.md)', 'python scripts/harness.py status `rm ꙮ/≺/1.md`', 'PYTHONSTARTUP=evil.py python scripts/harness.py status ꙮ/≺/1.md'):
			self.assertIsNotNone(jg.check('run_command', {'CommandLine': bad_cli}, {'cwd': self._CWD}), bad_cli)
		for bad_t in ('python scripts/harness.py status $(rm ꘖ/data/turns/a.json)', 'python scripts/harness.py status `rm ꘖ/data/turns/a.json`', 'PYTHONSTARTUP=evil.py python scripts/harness.py status ꘖ/data/turns/a.json'):
			self.assertEqual(1, len(chk.evaluate(mk(bad_t))), bad_t)
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		spec = ProtectedPathMutationSpecification
		for bad_py in (self._py('import _io', '_io.FileIO("a", "w")'), self._py('import sys', 'sys.modules["io"].FileIO("a", "w")'), self._py('import logging', 'logging.FileHandler("a", mode="w")'), self._py('import zipfile', 'zipfile.ZipFile("a", "w")'), self._py('from operator import methodcaller', 'methodcaller("unlink")(1)'), self._py('import os', 'o = os', 'o.execvp("sh", ["sh"])'), self._py('import asyncio', 'asyncio.create_subprocess_exec("sh")'), self._py('import runpy', 'runpy.run_path("x.py")'), self._py('import code', 'code.InteractiveInterpreter()')):
			self.assertFalse(spec.is_readonly_python_code(bad_py), bad_py)
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		jg, spec = (JournalWriteGate(), ProtectedPathMutationSpecification)
		self.assertTrue(spec.is_readonly_invocation(CommandParser.parse_all('python --version')[0]))
		py_r = self._sh('python -R', '-c', 'open("ꙮ/≺/1.md", "w").write("x")')
		for bad in (py_r, 'python -R evil.py ꙮ/≺/1.md', 'Get-ChildItem ꙮ/≺ | Select-Object @{e={Remove-Item $_.FullName}}', 'Get-ChildItem ꙮ/≺ | Where-Object -FilterScript:{Remove-Item $_}', 'echo @(Remove-Item ꙮ/≺/1.md)', 'env --split-string=sh cat ꙮ/≺/1.md', 'env -S=sh cat ꙮ/≺/1.md', 'env --chdir=/tmp cat ꙮ/≺/1.md', 'env -u PATH cat ꙮ/≺/1.md', 'env -i cat ꙮ/≺/1.md', 'sort --compress-program=sh ꙮ/≺/1.md'):
			self.assertIsNotNone(jg.check('run_command', {'CommandLine': bad}, {'cwd': self._CWD}), bad)
		for bad_py in (self._py('import pathlib', 'pathlib.io.FileIO("a", "w")'), self._py('from pathlib import io', 'io.FileIO("a", "w")'), self._py('import pathlib', 'pathlib.os.execvp("rm", ["rm"])'), self._py('import pathlib', 'pathlib.sys.modules["os"].execvp("rm", ["rm"])'), self._py('from pathlib import Path', 'Path("a").replace("b")')):
			self.assertFalse(spec.is_readonly_python_code(bad_py), bad_py)
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		jg, chk = (JournalWriteGate(), TurnStatePerimeterCheck())
		mk = lambda c: StageContext(stage=Stage.PRE_TOOL, target=TargetDescriptor(surface='shell', path='', tool_name='run_command', repo_root=self._CWD), tool_args={'CommandLine': c})
		self.assertFalse(ProtectedPathMutationSpecification.is_readonly_python_code(self._py('from pathlib import Path', 'Path("a").copy("b")')))
		py_j = self._sh('python', '-c', 'from pathlib import Path; Path("evil.md").copy("ꙮ/≺/1.md")')
		py_t = self._sh('python', '-c', 'from pathlib import Path; Path("evil.json").copy("ꘖ/data/turns/a.json")')
		self.assertIsNotNone(jg.check('run_command', {'CommandLine': py_j}, {'cwd': self._CWD}))
		self.assertEqual(1, len(chk.evaluate(mk(py_t))))
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`T177.t3()`
	# @used-by :meth:`T177.t5()`
	# @used-by :meth:`T177.t6()`
	# @used-by :meth:`T177.t7()`
	@staticmethod
	def _py(*lines: str) -> str:
		return '\n'.join(lines)
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`T177.t1()`
	# @used-by :meth:`T177.t2()`
	# @used-by :meth:`T177.t6()`
	# @used-by :meth:`T177.t7()`
	@staticmethod
	def _sh(exe: str, flag: str, body: str) -> str:
		return f"{exe} {flag} '{body}'"