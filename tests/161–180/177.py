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
		# 2026-12-31
		# "Retire shell AST perimeter blocking in JournalWriteGate":
		# https://github.com/dmitry-ai/harness/issues/1531
		self.assertIsNotNone(jg.check('write_file', {'Path': f'{self._CWD}/ꙮ/≺/1.md'}, {'cwd': self._CWD}))
		self.assertIsNotNone(jg.check('run_command', {'CommandLine': 'python scripts/record_step.py'}, {'cwd': self._CWD}))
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
		# 2026-12-31
		# "Retire shell AST perimeter blocking in JournalWriteGate":
		# https://github.com/dmitry-ai/harness/issues/1531
		w_ctx = StageContext(stage=Stage.PRE_TOOL, target=TargetDescriptor(surface='code_file', path=f'{self._CWD}/ꘖ/data/turns/a.json', tool_name='write_file', repo_root=self._CWD), tool_args={'Path': f'{self._CWD}/ꘖ/data/turns/a.json'})
		self.assertEqual(1, len(chk.evaluate(w_ctx)))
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
		jg = JournalWriteGate()
		for ok in ('git add ꙮ/≺/1.md', 'git push origin main ꙮ/≺/1.md', 'cat ꙮ/≺/1.md 2>&1', 'Get-Content ꙮ/≺/1.md 2>$null', 'PYTHONUTF8=1 cat ꙮ/≺/1.md', 'git symbolic-ref --short HEAD && cat ꙮ/≺/1.md', 'git branch -a && cat ꙮ/≺/1.md', 'git tag -l 2026-* && cat ꙮ/≺/1.md'):
			self.assertIsNone(jg.check('run_command', {'CommandLine': ok}, {'cwd': self._CWD}), ok)
		# 2026-12-31
		# "Retire shell AST perimeter blocking in JournalWriteGate":
		# https://github.com/dmitry-ai/harness/issues/1531
		self.assertIsNotNone(jg.check('edit_file', {'Path': f'{self._CWD}/ꙮ/≺/1.md'}, {'cwd': self._CWD}))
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
		spec = ProtectedPathMutationSpecification
		self.assertTrue(spec.is_readonly_invocation(CommandParser.parse_all('python --version')[0]))
		for bad_py in (self._py('import pathlib', 'pathlib.io.FileIO("a", "w")'), self._py('from pathlib import io', 'io.FileIO("a", "w")'), self._py('import pathlib', 'pathlib.os.execvp("rm", ["rm"])'), self._py('import pathlib', 'pathlib.sys.modules["os"].execvp("rm", ["rm"])'), self._py('from pathlib import Path', 'Path("a").replace("b")')):
			self.assertFalse(spec.is_readonly_python_code(bad_py), bad_py)
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		self.assertFalse(ProtectedPathMutationSpecification.is_readonly_python_code(self._py('from pathlib import Path', 'Path("a").copy("b")')))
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
	@staticmethod
	def _sh(exe: str, flag: str, body: str) -> str:
		return f"{exe} {flag} '{body}'"