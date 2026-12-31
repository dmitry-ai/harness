# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Completion.AnswerPreparer import AnswerPreparer
from Df.Harness.Gate.AnswerChecksGate import AnswerChecksGate
from Df.Harness.Gate.RulesManifest import RulesManifest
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
	# 2026-12-31
	# "Retire http_fetch blocking check in AnswerPreparer and completion_checks":
	# https://github.com/dmitry-ai/harness/issues/1561
	_WARM = (AnswerPreparer(_TMP, '# 1. W\nW.  \n', {'turn_key': 'w'}, {'conversation_id': 'c'}, {'requests': []}, _ops={'folder': lambda r: r, 'now': lambda: '2026-12-31T00:00:00Z', 'persist': lambda _p, _v: None, 'state': lambda r, _n, _t: (r / 'w.json', {'compaction_check': {'verified': True}, 'status': 'open'})}).active_policy(), completion_checks.dfh_gate_resolved(_TMP, {}, {'compaction_check': {'verified': True}, 'readiness_check': {'gate_id': 'compaction'}}))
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
		# 2026-12-31
		# "Retire http_fetch blocking check in AnswerPreparer and completion_checks":
		# https://github.com/dmitry-ai/harness/issues/1561
		val = {'compaction_check': {'verified': False}, 'conversation_id': 'c1', 'delegation_check': {'verified': True}, 'exec5_check': {'verified': False, 'violations': [{'commands': ['git status']}]}, 'http_fetch_check': {'verified': False, 'violations': [{'commands': ['curl x']}]}, 'key': 'tk3', 'prepared': None, 'readiness_check': {'gate_id': 'compaction'}, 'status': 'open'}
		ops = {'folder': lambda r: r / 'ꘖ/data/turns', 'now': lambda: '2026-12-31T00:00:00Z', 'persist': lambda _p, _v: None, 'state': lambda r, _n, _t: (r / 'ꘖ/data/turns/tk3.json', val)}
		prep = AnswerPreparer(root, '# 1. Ok\nOk.  \n', {'turn_key': 'tk3'}, {'conversation_id': 'c1'}, {'requests': []}, _ops=ops)
		with self.assertRaisesRegex(ValueError, 'COMPACT-1 / KB-3 violation'):
			prep.run()
		ok_val = {**val, 'compaction_check': {'verified': True}}
		for rc in ({'gate_id': 'compaction'}, {'gate_id': 'exec5'}, {'detail': 'EXEC-5 violation in active turn (git read ...)', 'gate_id': ''}, {'gate_id': 'http_fetch'}, {'detail': 'KB-3 / EXEC-1 violation in active turn (...)', 'gate_id': ''}):
			self.assertTrue(completion_checks.dfh_gate_resolved(root, {}, {**ok_val, 'readiness_check': rc}), rc)
	# 2026-12-31
	# "Retire post-hoc exec5 git read gate in AnswerChecksGate":
	# https://github.com/dmitry-ai/harness/issues/1507
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		ok = {'verified': True}
		ctx = {'addon_obs_chk': ok, 'arch_chk': ok, 'aspect_policy': TurnAspectPolicy.empty(), 'comp_chk': ok, 'del_chk': ok, 'doc4_errs': [], 'ephemeral_artifact_link_chk': ok, 'evicted_cited': [], 'exec5_chk': {'verified': False, 'violations': [{'commands': ['git status']}]}, 'hook_crash_chk': ok, 'http_chk': ok, 'issue_first_chk': ok, 'lang_errs': [], 'lifecycle_chk': ok, 'link_errs': [], 'plan_deliverable_chk': ok, 'prob_errs': [], 'problem_report_chk': ok, 'response': '# 1. Ok\nOk.  \n', 'role': 'primary', 'root': self._TMP, 'scatter_banner_chk': {'issues': [], 'valid': True}, 'scope_deferral_chk': ok, 'source_errs': [], 'tdd_chk': ok, 'unfinished_work_banner_chk': ok, 'verification_observability_chk': ok, 'wf_errs': []}
		issues, checks = AnswerChecksGate().run(ctx)
		self.assertEqual([], issues)
		self.assertFalse(checks['exec5'])
	# 2026-12-31
	# "Remove obsolete --no-optional-locks boilerplate from RulesManifest loaders":
	# https://github.com/dmitry-ai/harness/issues/1509
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		prim = self._TMP / 't5_prim'
		(prim / 'rules').mkdir(parents=True, exist_ok=True)
		(prim / 'rules/00-scope.md').write_text('---\ntrigger: always_on\ndescription: "Scope"\n---\n# Scope\n', encoding='utf-8')
		cx = RulesManifest.render_codex_loader(prim)
		oc = RulesManifest.render_opencode_loader(prim)
		self.assertNotIn('--no-optional-locks', cx)
		self.assertNotIn('--no-optional-locks', oc)
		self.assertTrue('turn-begin' in cx and 'answer-prepare' in cx and 'Read rules in batches' in cx)
		self.assertTrue('turn-begin' in oc and 'answer-prepare' in oc and '--platform codex' not in oc)
	# 2026-12-31
	# "Retire post-hoc http_fetch gate in AnswerChecksGate":
	# https://github.com/dmitry-ai/harness/issues/1567
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		ok = {'verified': True}
		ctx = {'addon_obs_chk': ok, 'arch_chk': ok, 'aspect_policy': TurnAspectPolicy.empty(), 'comp_chk': ok, 'del_chk': ok, 'doc4_errs': [], 'ephemeral_artifact_link_chk': ok, 'evicted_cited': [], 'exec5_chk': ok, 'hook_crash_chk': ok, 'http_chk': {'verified': False, 'violations': [{'commands': ['curl https://example.com']}]}, 'issue_first_chk': ok, 'lang_errs': [], 'lifecycle_chk': ok, 'link_errs': [], 'plan_deliverable_chk': ok, 'prob_errs': [], 'problem_report_chk': ok, 'response': '# 1. Ok\nOk.  \n', 'role': 'primary', 'root': self._TMP, 'scatter_banner_chk': {'issues': [], 'valid': True}, 'scope_deferral_chk': ok, 'source_errs': [], 'tdd_chk': ok, 'unfinished_work_banner_chk': ok, 'verification_observability_chk': ok, 'wf_errs': []}
		issues, checks = AnswerChecksGate().run(ctx)
		self.assertEqual([], issues)
		self.assertFalse(checks['http_fetch'])
		src_issues, _ = AnswerChecksGate().run({**ctx, 'source_errs': ['VERIFY-1 missing evidence']})
		self.assertEqual(['source_grounding'], [it['gate_id'] for it in src_issues])