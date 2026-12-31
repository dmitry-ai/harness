# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Completion.AnswerPreparer import AnswerPreparer
from Df.Harness.lib import completion_checks
from Df.Harness.lib.templates import runner_common
import atexit
import json
import os
import shutil
import sys
import tempfile
import unittest
# 2026-12-31
# "Set GIT_OPTIONAL_LOCKS default in runner_common template":
# https://github.com/dmitry-ai/harness/issues/1501
class T212(unittest.TestCase):
	_TMP = Path(tempfile.mkdtemp(prefix='df_t212_')).resolve()
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-31
	# "Set GIT_OPTIONAL_LOCKS default in runner_common template":
	# https://github.com/dmitry-ai/harness/issues/1501
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		sp = self._TMP / 't1/s.py'
		sp.parent.mkdir(parents=True, exist_ok=True)
		sp.write_text('', encoding='utf-8')
		seen: list[str | None] = []
		# @used-by :meth:`T212.t1()`
		def _cap(_path: str, **_kw):
			seen.append(os.environ.get('GIT_OPTIONAL_LOCKS'))
		with patch.dict(sys.modules, {}, clear=False), patch.dict(os.environ, {}, clear=False), patch.object(runner_common.runpy, 'run_path', side_effect=_cap):
			os.environ.pop('GIT_OPTIONAL_LOCKS', None)
			self.assertEqual(('', 0), runner_common._run_release_path(sp, [], '', True))
			os.environ['GIT_OPTIONAL_LOCKS'] = '1'
			self.assertEqual(('', 0), runner_common._run_release_path(sp, [], '', True))
		self.assertEqual(['0', '1'], seen)
	# 2026-12-31
	# "Set GIT_OPTIONAL_LOCKS default in runner_common template":
	# https://github.com/dmitry-ai/harness/issues/1501
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		store = self._TMP / 't2'
		sp = store / 'releases/abc/scripts/hook.py'
		sp.parent.mkdir(parents=True, exist_ok=True)
		sp.write_text('', encoding='utf-8')
		(store / 'current.json').write_text(json.dumps({'current': 'abc', 'previous': ''}), encoding='utf-8')
		seen: list[str | None] = []
		# @used-by :meth:`T212.t2()`
		def _cap(_path: str, **_kw):
			seen.append(os.environ.get('GIT_OPTIONAL_LOCKS'))
		with patch.dict(sys.modules, {}, clear=False), patch.dict(os.environ, {}, clear=False), patch.object(runner_common.runpy, 'run_path', side_effect=_cap):
			os.environ.pop('GIT_OPTIONAL_LOCKS', None)
			self.assertEqual((True, 0), runner_common._run_from_snapshot(store, 'hook.py', [], {'capture_stdout': True, 'raw_stdin': ''}))
		self.assertEqual(['0'], seen)
	# 2026-12-31
	# "Retire exec5 blocking check in AnswerPreparer and completion_checks":
	# https://github.com/dmitry-ai/harness/issues/1505
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root = self._TMP / 't3_prep'
		(root / 'ꘖ/data/turns').mkdir(parents=True, exist_ok=True)
		val = {'compaction_check': {'verified': True}, 'conversation_id': 'c1', 'delegation_check': {'verified': True}, 'exec5_check': {'verified': False, 'violations': [{'commands': ['git status']}]}, 'http_fetch_check': {'verified': False, 'violations': [{'commands': ['curl x']}]}, 'key': 'tk3', 'prepared': None, 'readiness_check': {'gate_id': 'compaction'}, 'status': 'open'}
		ops = {'folder': lambda r: r / 'ꘖ/data/turns', 'now': lambda: '2026-12-31T00:00:00Z', 'persist': lambda _p, _v: None, 'state': lambda r, _n, _t: (r / 'ꘖ/data/turns/tk3.json', val)}
		prep = AnswerPreparer(root, '# 1. Ok\nOk.  \n', {'turn_key': 'tk3'}, {'conversation_id': 'c1'}, {'requests': []}, _ops=ops)
		with self.assertRaisesRegex(ValueError, 'KB-3 / EXEC-1 violation'):
			prep.run()
		ok_val = {**val, 'http_fetch_check': {'verified': True}}
		self.assertTrue(completion_checks.dfh_gate_resolved(root, {}, ok_val))
		self.assertTrue(completion_checks.dfh_gate_resolved(root, {}, {**ok_val, 'readiness_check': {'gate_id': 'exec5'}}))
		self.assertTrue(completion_checks.dfh_gate_resolved(root, {}, {**ok_val, 'readiness_check': {'detail': 'EXEC-5 violation in active turn (git read ...)', 'gate_id': ''}}))