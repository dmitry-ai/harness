# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Arch.StrategistTracePolicy import StrategistTracePolicy
from Df.Harness.lib import trace_review
import atexit
import json
import tempfile
import unittest
_TD = tempfile.TemporaryDirectory()
atexit.register(_TD.cleanup)
_ROOT = Path(_TD.name).resolve() / 'daily/proj_a'
_SIB = Path(_TD.name).resolve() / 'daily/proj_b'
_ROOT.mkdir(parents=True, exist_ok=True)
_SIB.mkdir(parents=True, exist_ok=True)
# 2026-12-30
# "Delegate STRATEGIST read-only trace shell checks to FreestyleReadOnlyGuard":
# https://github.com/dmitry-ai/harness/issues/1310
class T157(unittest.TestCase):
	# 2026-12-30
	# "Delegate STRATEGIST read-only trace shell checks to FreestyleReadOnlyGuard":
	# https://github.com/dmitry-ai/harness/issues/1310
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		ws_f = str(_ROOT / 'mut.txt')
		py_ro = 'python -c "import ast; print(len(ast.parse(\'x=1\').body))"'
		py_tmp = 'python -c "import os, tempfile; d = tempfile.mkdtemp(); open(os.path.join(d, \'x.txt\'), \'w\').write(\'ok\')"'
		py_ws = f'python -c "open({ws_f!r}, \'w\').write(\'bad\')"'
		py_en = 'python harness.py freestyle-enable .'
		self.assertFalse(StrategistTracePolicy.is_unsafe_shell_command(py_ro, 'STRATEGIST', project_root=_ROOT))
		self.assertFalse(StrategistTracePolicy.is_unsafe_shell_command(py_tmp, 'STRATEGIST', project_root=_ROOT))
		self.assertTrue(StrategistTracePolicy.is_unsafe_shell_command(py_ws, 'STRATEGIST', project_root=_ROOT))
		self.assertTrue(StrategistTracePolicy.is_unsafe_shell_command(py_en, 'STRATEGIST', project_root=_ROOT))
		self.assertTrue(StrategistTracePolicy.is_unsafe_shell_command('echo bad > out.txt', 'STRATEGIST', project_root=_ROOT))
		self.assertTrue(StrategistTracePolicy.is_unsafe_shell_command('git commit -m nope', 'STRATEGIST', project_root=_ROOT))
		self.assertFalse(StrategistTracePolicy.is_unsafe_shell_command('git --no-optional-locks status', 'STRATEGIST', project_root=_ROOT))
	# 2026-12-30
	# "Delegate STRATEGIST read-only trace shell checks to FreestyleReadOnlyGuard":
	# https://github.com/dmitry-ai/harness/issues/1310
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		py_tmp = 'python -c "import tempfile; tempfile.mkdtemp()"'
		sh_ws = 'echo x > local.txt'
		self.assertFalse(StrategistTracePolicy.is_unsafe_shell_command(py_tmp, 'STRATEGIST', project_root=_ROOT))
		self.assertTrue(StrategistTracePolicy.is_unsafe_shell_command(py_tmp, 'ARCH', project_root=_ROOT))
		self.assertTrue(StrategistTracePolicy.is_unsafe_shell_command(py_tmp, 'AA', project_root=_ROOT))
		self.assertTrue(StrategistTracePolicy.is_unsafe_shell_command(sh_ws, 'STRATEGIST', project_root=_ROOT))
		self.assertTrue(StrategistTracePolicy.is_unsafe_shell_command(sh_ws, 'ARCH', project_root=_ROOT))
	# 2026-12-30
	# "Delegate STRATEGIST read-only trace shell checks to FreestyleReadOnlyGuard":
	# https://github.com/dmitry-ai/harness/issues/1310
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		row_tmp = {'tool_calls': [{'args': {'CommandLine': 'python -c "import tempfile; tempfile.mkdtemp()"'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}
		row_mut = {'tool_calls': [{'args': {'Path': str(_ROOT / 'x.py')}, 'name': 'write_file'}], 'type': 'PLANNER_RESPONSE'}
		row_sib = {'tool_calls': [{'args': {'Path': str(_SIB / 'secret.md')}, 'name': 'read_file'}], 'type': 'PLANNER_RESPONSE'}
		row_bash = {'tool_calls': [{'args': {'command': 'git commit -m nope'}, 'name': 'bash'}], 'type': 'PLANNER_RESPONSE'}
		row_cdx = {'payload': {'arguments': json.dumps({'cmd': 'git commit -m nope'}), 'name': 'exec_command', 'type': 'function_call'}, 'type': 'response_item'}
		row_cdx_ok = {'payload': {'arguments': json.dumps({'cmd': 'python -c "import tempfile; tempfile.mkdtemp()"'}), 'name': 'exec_command', 'type': 'function_call'}, 'type': 'response_item'}
		row_sh_list = {'payload': {'arguments': json.dumps({'command': ['bash', '-lc', 'git commit -m nope']}), 'name': 'shell', 'type': 'function_call'}, 'type': 'response_item'}
		row_sh_cmd = {'payload': {'arguments': json.dumps({'command': 'git commit -m nope'}), 'name': 'shell_command', 'type': 'function_call'}, 'type': 'response_item'}
		self.assertEqual([], trace_review.dfh_reviewer_isolation_issues(_ROOT, [row_tmp, row_cdx_ok], role='STRATEGIST'))
		self.assertTrue(bool(trace_review.dfh_reviewer_isolation_issues(_ROOT, [row_tmp], role='ARCH')))
		self.assertTrue(bool(trace_review.dfh_reviewer_isolation_issues(_ROOT, [row_mut], role='STRATEGIST')))
		self.assertTrue(bool(trace_review.dfh_reviewer_isolation_issues(_ROOT, [row_sib], role='STRATEGIST')))
		self.assertTrue(bool(trace_review.dfh_reviewer_isolation_issues(_ROOT, [row_bash], role='STRATEGIST')))
		self.assertTrue(bool(trace_review.dfh_reviewer_isolation_issues(_ROOT, [row_cdx], role='STRATEGIST')))
		self.assertTrue(bool(trace_review.dfh_reviewer_isolation_issues(_ROOT, [row_sh_list], role='STRATEGIST')))
		self.assertTrue(bool(trace_review.dfh_reviewer_isolation_issues(_ROOT, [row_sh_cmd], role='STRATEGIST')))
		prompt = f'Run arch-pivot-input on {_ROOT.as_posix()} --package ꘖ/data/arch-reviews/packages/pivot-0123456789ab.json and return bare JSON StrategicPivotReport.'
		self.assertEqual(([], []), trace_review.dfh_review_trace_defects(_ROOT, [prompt], [row_tmp, row_cdx_ok], role='STRATEGIST'))
if '__main__' == __name__:
	unittest.main()