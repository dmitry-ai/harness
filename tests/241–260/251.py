# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Cli.GitShim import GitShim
from Df.Harness.Gate.EmergencyBypassRecorder import EmergencyBypassRecorder
from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
from Df.Harness.Gate.FreestyleOverrideStore import FreestyleOverrideStore
from Df.Harness.Git.HookRunner import HookRunner
from Df.Harness.Git.LandAttemptLedger import LandAttemptLedger
from Df.Harness.Git.LandTimeoutEscalationSpecification import LandTimeoutEscalationSpecification
from Df.Harness.Git.MainCheckoutMutationSpecification import MainCheckoutMutationSpecification
from Df.Harness.Git.PushValidator import PushValidator
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Tdd.PerTestDurationGate import PerTestDurationGate
import atexit
import contextlib
import json
import os
import tempfile
import unittest
# 2027-01-01
# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
# https://github.com/dmitry-ai/harness/issues/1646
class T251(unittest.TestCase):
	_seq = 0
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2027-01-01
	# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
	# https://github.com/dmitry-ai/harness/issues/1646
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		root, tdir, cid_em, cid_fs = self._seed_em('dur')
		sdir = root / 'sh'
		sdir.mkdir()
		FreestyleOverrideStore.enable(tdir, cid_fs, reason='fs', options={'trigger_source': 'slash_command'})
		(sdir / 'w0.json').write_text(json.dumps({'tests/1–20/1.py::T1::t1': {'call': 0.02, 'setup': 0.0, 'teardown': 0.0, 'total': 0.02}}), encoding='utf-8')
		with patch.object(PerTestDurationGate, 'BARRIER_FN', staticmethod(contextlib.nullcontext)), patch.dict(os.environ, self._env(cid_em), clear=False), patch('os.fsync'):
			ok_clean, _, _ = PerTestDurationGate.evaluate(root, root / 'tests', sdir, total_tests=1, diff_files=())
			self.assertTrue(ok_clean)
			self.assertEqual([], EmergencyOverrideStore.load(tdir, cid_em)['bypassed_gates'])
			(sdir / 'w0.json').write_text(json.dumps({'tests/1–20/1.py::T1::t1': {'call': 0.15, 'setup': 0.0, 'teardown': 0.0, 'total': 0.15}}), encoding='utf-8')
			ok_slow, viol_slow, _ = PerTestDurationGate.evaluate(root, root / 'tests', sdir, total_tests=1, diff_files=(), confirm_fn=lambda _t, nids: {n: {'call': 0.15, 'passed': True, 'setup': 0.0, 'teardown': 0.0, 'total': 0.15} for n in nids})
			self.assertTrue(ok_slow and (not viol_slow))
			self.assertEqual([EmergencyBypassRecorder.GATE_DURATION], EmergencyOverrideStore.load(tdir, cid_em)['bypassed_gates'])
		with patch.object(PerTestDurationGate, 'BARRIER_FN', staticmethod(contextlib.nullcontext)), patch.dict(os.environ, self._env(cid_fs), clear=False):
			ok_fs, _, _ = PerTestDurationGate.evaluate(root, root / 'tests', sdir, total_tests=1, diff_files=(), confirm_fn=lambda _t, nids: {n: {'call': 0.15, 'passed': True, 'setup': 0.0, 'teardown': 0.0, 'total': 0.15} for n in nids})
			self.assertFalse(ok_fs)
	# 2027-01-01
	# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
	# https://github.com/dmitry-ai/harness/issues/1646
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		root, tdir, cid_em, _ = self._seed_em('land')
		wt, lp = (root / 'wt', root / 'la.jsonl')
		wt.mkdir()
		(tdir / 'tk-em.json').write_text(json.dumps({'conversation_id': cid_em, 'key': 'tk-em', 'status': 'open'}), encoding='utf-8')
		with patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=b'')), patch.dict(os.environ, self._env(cid_em), clear=False), patch('os.fsync'):
			self.assertIsNone(LandTimeoutEscalationSpecification.check_preflight(root, wt, 'task/a', target_branch='main', workers=2, ledger_path=lp, turn_key='tk-em'))
			self.assertEqual([], EmergencyOverrideStore.load(tdir, cid_em)['bypassed_gates'])
			for _ in range(2):
				LandAttemptLedger.record(root, worktree=wt, candidate_tree_sha='c', main_head_sha='m', workers=2, res={'error': 'slow', 'landed': False, 'stage': 'duration_ratchet', 'test_result': {'failed_module': '46', 'ok': False}, 'valid': False}, ledger_path=lp, turn_key='tk-em')
			self.assertIsNone(LandTimeoutEscalationSpecification.check_preflight(root, wt, 'task/a', target_branch='main', workers=2, ledger_path=lp, turn_key='tk-em'))
			self.assertEqual([EmergencyBypassRecorder.GATE_LAND_ESCALATION], EmergencyOverrideStore.load(tdir, cid_em)['bypassed_gates'])
	# 2027-01-01
	# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
	# https://github.com/dmitry-ai/harness/issues/1646
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root, tdir, cid_em, _ = self._seed_em('hooks')
		msg_f = root / 'COMMIT_EDITMSG'
		msg_f.write_text('no issue\n', encoding='utf-8')
		clean_hr = HookRunner(self._stub_gate(root, fail=frozenset()))
		bad_hr = HookRunner(self._stub_gate(root, fail=frozenset({'blob', 'push'})))
		with patch.dict(os.environ, self._env(cid_em), clear=False), patch('os.fsync'):
			self.assertEqual((0, 0, 0), (clean_hr.run('pre-commit', agent_context=True), clean_hr.run('commit-msg', [str(msg_f)], agent_context=True), clean_hr.run('pre-push', stdin_text='a b c d\n', agent_context=True)))
			self.assertEqual([], EmergencyOverrideStore.load(tdir, cid_em)['bypassed_gates'])
			self.assertEqual((0, 0), (bad_hr.run('pre-commit', agent_context=True), bad_hr.run('pre-push', stdin_text='a b c d\n', agent_context=True)))
			self.assertEqual([EmergencyBypassRecorder.GATE_HOOK_BYPASS, EmergencyBypassRecorder.GATE_PUSH_BYPASS], EmergencyOverrideStore.load(tdir, cid_em)['bypassed_gates'])
	# 2027-01-01
	# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
	# https://github.com/dmitry-ai/harness/issues/1646
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		root, tdir, cid_em, _ = self._seed_em('pushval')
		clean_g, bad_g = (self._stub_gate(root, fail=frozenset()), self._stub_gate(root, fail=frozenset({'blob', 'push'})))
		with patch.dict(os.environ, self._env(cid_em), clear=False), patch('os.fsync'):
			with patch.object(MainCheckoutMutationSpecification, 'verify_or_raise'):
				PushValidator(clean_g).validate(['git', 'push', 'origin', 'main'], cwd=root, agent_context=True)
				self.assertEqual((0, []), (clean_g.hook_calls[0], EmergencyOverrideStore.load(tdir, cid_em)['bypassed_gates']))
			with patch.object(MainCheckoutMutationSpecification, 'verify_or_raise', side_effect=ValueError('MAIN')):
				PushValidator(clean_g).validate(['git', 'push', 'origin', 'main'], cwd=root, agent_context=True)
				self.assertEqual((0, [EmergencyBypassRecorder.GATE_MAIN_MUTATION]), (clean_g.hook_calls[0], EmergencyOverrideStore.load(tdir, cid_em)['bypassed_gates']))
			with patch.object(MainCheckoutMutationSpecification, 'verify_or_raise'):
				PushValidator(bad_g).validate(['git', 'push', 'origin', 'main'], cwd=root, agent_context=True)
				PushValidator(bad_g).validate(['git', 'commit', '-m', 'x'], cwd=root, agent_context=True)
				self.assertEqual([EmergencyBypassRecorder.GATE_MAIN_MUTATION, EmergencyBypassRecorder.GATE_PUSH_BYPASS, EmergencyBypassRecorder.GATE_HOOK_BYPASS], EmergencyOverrideStore.load(tdir, cid_em)['bypassed_gates'])
	# 2027-01-01
	# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
	# https://github.com/dmitry-ai/harness/issues/1646
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		root, tdir, cid_em, cid_fs = self._seed_em('shim')
		iso = self._base_dir() / 'iso_repo'
		(iso / '.git').mkdir(parents=True, exist_ok=True)
		FreestyleOverrideStore.enable(tdir, cid_fs, reason='fs', options={'trigger_source': 'slash_command'})
		with patch.dict(os.environ, {**self._env(cid_em), StageAdapter.POLICY_ROOT_ENV: str(root)}, clear=False):
			EmergencyBypassRecorder.record_for_repo(iso, EmergencyBypassRecorder.GATE_MAIN_MUTATION)
			self.assertEqual([], EmergencyOverrideStore.load(tdir, cid_em)['bypassed_gates'])
		with patch('os.fsync'), patch('Df.Harness.Cli.GitShim.is_agent_git_context', return_value=True), patch.object(MainCheckoutMutationSpecification, 'verify_or_raise', side_effect=ValueError('MAIN')) as m_main, patch.object(RepoGate, 'verify_push_blob_sizes', side_effect=ValueError('PUSH')):
			with patch.dict(os.environ, self._env(cid_em), clear=False):
				GitShim(['push', 'origin', 'main'], cwd=root).run()
				self.assertEqual((1, [EmergencyBypassRecorder.GATE_MAIN_MUTATION, EmergencyBypassRecorder.GATE_PUSH_BYPASS]), (m_main.call_count, EmergencyOverrideStore.load(tdir, cid_em)['bypassed_gates']))
			with patch.dict(os.environ, self._env(cid_fs), clear=False):
				GitShim(['push', 'origin', 'main'], cwd=root).run()
				self.assertIsNone(EmergencyBypassRecorder.record_if_emergency(TurnAspectPolicy.empty().with_freestyle(True), root, EmergencyBypassRecorder.GATE_HOOK_BYPASS))
	# 2027-01-01
	# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
	# https://github.com/dmitry-ai/harness/issues/1646
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		root, tdir, cid_em, _ = self._seed_em('short')
		iso, calls = (self._base_dir() / 'no_em', [0])
		(iso / '.git').mkdir(parents=True, exist_ok=True)
		# @used-by :meth:`T251.t6()`
		def _probe() -> None:
			calls[0] += 1
			raise ValueError('VIOLATION')
		with patch.dict(os.environ, self._env(cid_em), clear=False), patch('os.fsync'):
			EmergencyBypassRecorder.probe_bypass(iso, _probe, EmergencyBypassRecorder.GATE_HOOK_BYPASS)
			self.assertEqual(0, calls[0])
			EmergencyBypassRecorder.probe_bypass(root, _probe, EmergencyBypassRecorder.GATE_HOOK_BYPASS)
			EmergencyBypassRecorder.probe_bypass(root, _probe, EmergencyBypassRecorder.GATE_HOOK_BYPASS)
			self.assertEqual((1, [EmergencyBypassRecorder.GATE_HOOK_BYPASS]), (calls[0], EmergencyOverrideStore.load(tdir, cid_em)['bypassed_gates']))
			with patch('Df.Harness.Cli.GitShim.is_agent_git_context', return_value=True), patch.object(MainCheckoutMutationSpecification, 'verify_or_raise', side_effect=ValueError('MAIN')):
				GitShim(['merge', 'other'], cwd=root).run()
				self.assertEqual([EmergencyBypassRecorder.GATE_HOOK_BYPASS, EmergencyBypassRecorder.GATE_MAIN_MUTATION], EmergencyOverrideStore.load(tdir, cid_em)['bypassed_gates'])
	# 2027-01-02
	# "Route Gate and TurnStatePerimeterCheck runtime lookups to V3 contours (Slice B2)":
	# https://github.com/dmitry-ai/harness/issues/1711
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		root = self._base_dir() / 'v3_ebr_t7'
		tdir = root / 'ꘖ/Ⰿ/♕/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
		cid = '77777777-1711-4777-8777-000000000007'
		with patch.dict(os.environ, self._env(cid), clear=False), patch('os.fsync'):
			EmergencyOverrideStore.enable(tdir, cid, reason='outage', options={'trigger_source': 'slash_command'})
			with patch('Df.Harness.Aspect.StageAdapter.StageAdapter.turns_dir_for_root', side_effect=AssertionError('direct V3 lookup expected')):
				EmergencyBypassRecorder.probe_bypass(root, lambda: (_ for _ in ()).throw(ValueError('VIOLATION')), EmergencyBypassRecorder.GATE_HOOK_BYPASS)
			self.assertEqual([EmergencyBypassRecorder.GATE_HOOK_BYPASS], EmergencyOverrideStore.load(tdir, cid)['bypassed_gates'])
	# 2027-01-01
	# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
	# https://github.com/dmitry-ai/harness/issues/1646
	# @used-by :meth:`T251._seed_em()`
	# @used-by :meth:`T251.t5()`
	# @used-by :meth:`T251.t6()`
	# @used-by :meth:`T251.t7()`
	@classmethod
	def _base_dir(cls) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		return Path(cls._td.name).resolve()
	# 2027-01-01
	# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
	# https://github.com/dmitry-ai/harness/issues/1646
	# @used-by :meth:`T251.t1()`
	# @used-by :meth:`T251.t2()`
	# @used-by :meth:`T251.t3()`
	# @used-by :meth:`T251.t4()`
	# @used-by :meth:`T251.t5()`
	# @used-by :meth:`T251.t6()`
	# @used-by :meth:`T251.t7()`
	@staticmethod
	def _env(cid: str) -> dict[str, str]:
		return {'ANTIGRAVITY_CONVERSATION_ID': cid, 'ANTIGRAVITY_TRAJECTORY_ID': '', 'CODEX_THREAD_ID': '', 'DF_HARNESS_POLICY_ROOT': '', 'HARNESS_TEST_NO_FSYNC': '1', 'OPENCODE_SESSION_ID': ''}
	# 2027-01-01
	# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
	# https://github.com/dmitry-ai/harness/issues/1646
	# @used-by :meth:`T251.t1()`
	# @used-by :meth:`T251.t2()`
	# @used-by :meth:`T251.t3()`
	# @used-by :meth:`T251.t4()`
	# @used-by :meth:`T251.t5()`
	# @used-by :meth:`T251.t6()`
	@classmethod
	def _seed_em(cls, name: str) -> tuple[Path, Path, str, str]:
		cls._seq += 1
		root = cls._base_dir() / f'{name}_{cls._seq}'
		tdir = root / 'ꘖ/data/turns'
		(root / '.git').mkdir(parents=True, exist_ok=True)
		tdir.mkdir(parents=True, exist_ok=True)
		cid_em, cid_fs = (f'11111111-1646-4111-8111-{name:0<12}'[:36], f'22222222-1646-4222-8222-{name:0<12}'[:36])
		with patch('os.fsync'):
			EmergencyOverrideStore.enable(tdir, cid_em, reason='outage', options={'trigger_source': 'slash_command'})
		return (root, tdir, cid_em, cid_fs)
	# 2027-01-01
	# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
	# https://github.com/dmitry-ai/harness/issues/1646
	# @used-by :meth:`T251.t3()`
	# @used-by :meth:`T251.t4()`
	@staticmethod
	def _stub_gate(root: Path, *, fail: frozenset[str]) -> SimpleNamespace:
		hook_calls = [0]
		# @used-by :meth:`T251._stub_gate()`
		def _maybe(key: str) -> None:
			if key in fail:
				raise ValueError(key.upper())
		return SimpleNamespace(ensure_hooks=lambda: hook_calls.__setitem__(0, hook_calls[0] + 1), filter_unwaived_paths=RepoGate.filter_unwaived_paths, hook_calls=hook_calls, hook_policy_allows=RepoGate.hook_policy_allows, is_issue_tracked=lambda: False, root=root, staged_paths=lambda: ['a.py'], verify_agent_staged=lambda *_a, **_k: _maybe('staged'), verify_issue_workflow=lambda *_a, **_k: _maybe('issue'), verify_push_blob_sizes=lambda *_a, **_k: _maybe('push'), verify_staged_blob_sizes=lambda *_a, **_k: _maybe('blob'))
