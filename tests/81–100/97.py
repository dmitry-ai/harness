# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Aspect.AspectRegistry import AspectRegistry
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Completion.AnswerPreparer import AnswerPreparer
from Df.Harness.Completion.BlockedReportInputSpecification import BlockedReportInputSpecification
from Df.Harness.Completion.BlockedReportPolicySpecification import BlockedReportPolicySpecification
from Df.Harness.Completion.BlockedReportScopeSpecification import BlockedReportScopeSpecification
from Df.Harness.Completion.CompletionRefusalClassifier import CompletionRefusalClassifier
from Df.Harness.Completion.CorruptTranscriptFallbackState import CorruptTranscriptFallbackState
from Df.Harness.Completion.NarrowReconciler import NarrowReconciler
from Df.Harness.Completion.TurnReceiptRepository import TurnReceiptRepository
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.AnswerChecksGate import AnswerChecksGate
from Df.Harness.Gate.EphemeralArtifactLinkSpecification import EphemeralArtifactLinkSpecification
from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
from Df.Harness.Gate.RefusalBannerSpecification import RefusalBannerSpecification
from Df.Harness.Gate.RepoOwnershipSpecification import RepoOwnershipSpecification
from Df.Harness.Gate.StopChecksGate import StopChecksGate
from Df.Harness.Gate.UnresolvedActionLedger import UnresolvedActionLedger
from Df.Harness.Grounding.HeadingNumberingEvaluator import HeadingNumberingEvaluator
from Df.Harness.Grounding.ProblemReportEvaluator import ProblemReportEvaluator
from Df.Harness.Grounding.ScatterBannerAuditor import ScatterBannerAuditor
from Df.Harness.Hook.ContinuationGuard import ContinuationGuard
from Df.Harness.Hook.StopGate import StopGate
from Df.Harness.Hook.SubagentChecker import SubagentChecker
from Df.Harness.Hook.WorkspaceContextFacade import WorkspaceContextFacade
from Df.Harness.Journal.OpenTurnSyncer import OpenTurnSyncer
from Df.Harness.Perf.CommandIncidentClassifier import CommandIncidentClassifier
from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
from Df.Harness.Perf.TelemetryDigestWriter import TelemetryDigestWriter
from Df.Harness.Platform.Antigravity.TurnArtifactAdapter import TurnArtifactAdapter as _warm_taa
from Df.Harness.Platform.Antigravity.TurnScanner import TurnScanner as AgScanner
from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
from Df.Harness.lib import ag_inputs as _warm_agi, ag_metadata as _warm_agm, path_resolve, trace_effects as _warm_te, trace_review as _warm_tr
from Df.Harness.lib.blocked_report_ops import dfh_blocked_report_issues
from Df.Harness.lib.completion_commands import _resolve_cli_turn_context, dfh_begin, dfh_check_answer, dfh_prepare_once
from Df.Harness.lib.completion_core import dfh_turn_key
from Df.Harness.lib.completion_state import dfh_unchanged
from Df.Harness.lib.hook_runtime_ops import dfh_find_open_turn_state_for_session, dfh_read_jsonl_dicts, dfh_read_last_user_segment
from agent_tools import completion as comp_mod, gates as _warm_gates, issue_lifecycle as _warm_lc, source_grounding as _warm_sg
from agent_tools.gates import answer_checks as _warm_ac, stop_checks as _warm_sc
from agent_tools.platforms import antigravity as _warm_agp
from contextlib import ExitStack, contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
import atexit
import hashlib
import json
import os
import sqlite3
import tempfile
import unittest
# 2026-12-27
# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
# https://github.com/dmitry-ai/harness/issues/1109
class T97(unittest.TestCase):
	_AG_DB_CACHE: dict[bool, tuple[bytes, bytes]] = {}
	_CID = '11111111-2222-3333-4444-555555555597'
	_REG = path_resolve.dfh_load_registry()
	_SC: dict[str, tuple[Path, Path, Path, dict]] = {}
	_SETTINGS = {'platforms': {'antigravity': {'adapter': 'antigravity'}}}
	_WARM = (dfh_check_answer(Path('.'), '# 1. W\nOk.  \n'), ActiveTurnPointer, AgScanner, AnswerChecksGate, AnswerPreparer, BlockedReportInputSpecification, BlockedReportPolicySpecification, BlockedReportScopeSpecification, CommandIncidentClassifier, CompletionRefusalClassifier, ContinuationGuard, EphemeralArtifactLinkSpecification, GateEngine, HeadingNumberingEvaluator, HookTimingLogRepository, NarrowReconciler, OpenTurnSyncer, PlanDeliverableSpecification, PolicyCompilerService, ProblemReportEvaluator, RepoOwnershipSpecification, ScatterBannerAuditor, StopChecksGate, SubagentChecker, TelemetryDigestWriter, TurnReceiptRepository, UnresolvedActionLedger, WorkspaceContextFacade, _REG, _warm_ac, _warm_agi, _warm_agm, _warm_agp, _warm_gates, _warm_lc, _warm_sc, _warm_sg, _warm_taa, _warm_te, _warm_tr)
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		root = Path(self._case_dir('t1'))
		bad, bad_utf8, non_dict, ok = (root / 'bad.jsonl', root / 'badu.jsonl', root / 'nondict.jsonl', root / 'ok.jsonl')
		bad.write_bytes(b'{"type":"USER_INPUT","step_index":1}\n{broken\n')
		bad_utf8.write_bytes(b'{"type":"USER_INPUT","text":"\xff"}\n')
		non_dict.write_bytes(b'[1, 2]\n')
		ok.write_bytes(b'\xef\xbb\xbf' + ('{"content":"a\x85b\u2028c","step_index":1,"type":"USER_INPUT"}\n').encode('utf-8'))
		self.assertEqual(([], 1, []), (dfh_read_jsonl_dicts(bad), len(dfh_read_jsonl_dicts(bad_utf8)), dfh_read_jsonl_dicts(non_dict)))
		for p in (bad, bad_utf8, non_dict):
			with self.assertRaises(ValueError):
				dfh_read_jsonl_dicts(p, strict=True)
		with self.assertRaises(ValueError):
			dfh_read_last_user_segment(bad, by_step_index=True, strict=True)
		self.assertEqual(1, len(dfh_read_jsonl_dicts(ok, strict=True)))
		turns = root / 'turns'
		turns.mkdir()
		(turns / 'aaa-stall.json').write_text(json.dumps({'conversation_id': self._CID, 'role': 'primary', 'status': 'open'}), encoding='utf-8')
		(turns / 'deliv.json').write_text(json.dumps({'conversation_id': self._CID, 'role': 'primary', 'status': 'delivered'}), encoding='utf-8')
		(turns / 'open1.json').write_text(json.dumps({'conversation_id': self._CID, 'key': 'open1', 'native_start_step': 5, 'role': 'primary', 'status': 'open'}), encoding='utf-8')
		self.assertEqual('open1', dfh_find_open_turn_state_for_session(turns, self._CID)[1]['key'])
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		td1, td2, td3 = (self._case_dir('t2a'), self._case_dir('t2b'), self._case_dir('t2c'))
		with self._hermetic(td1):
			root, be, tx, st = self._seed_workspace(td1)
			res = self._run_stop(root, be, tx)
			self.assertEqual(('continue', True), (res['decision'], '--blocked-report' in res['reason']))
			(root / f"ꘖ/data/turns/{st['key']}.json").unlink()
			res_no = self._run_stop(root, be, tx)
			self.assertEqual(('continue', True), (res_no['decision'], '--blocked-report' in res_no['reason']))
			root3, be3, tx3, _ = self._seed_workspace(td3, prepared={'journal_steps': [1]}, status='preparation_unverified')
			res_unver = self._run_stop(root3, be3, tx3)
			self.assertEqual(('continue', True), (res_unver['decision'], '--blocked-report' in res_unver['reason']))
			root2, be2, tx2, _ = self._seed_workspace(td2, opt_out=True)
			self.assertEqual({'decision': 'allow'}, self._run_stop(root2, be2, tx2))
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		td = self._case_dir('t3')
		with self._hermetic(td, light_check=True):
			root, be, tx, st = self._seed_workspace(td)
			tk, fail_ops = (st['key'], self._fast_ops(root, self._corrupt_native_fn()))
			with self.assertRaises(ValueError):
				dfh_begin(root, self._CID, backend=be, platform='antigravity', ops=fail_ops)
			beg, chk = (dfh_begin(root, self._CID, backend=be, blocked_report=True, dry_run=True, platform='antigravity', ops=fail_ops), dfh_check_answer(root, self._banner_body('# 1. Blocker\n\nCorrupted.  \n'), self._CID, backend=be, blocked_report=True, platform='antigravity', ops=fail_ops))
			self.assertEqual((True, tk), (beg['ok'], beg['turn_key']))
			self.assertEqual(('primary', tk), (chk['role'], chk['turn_key']))
			with self.assertRaises(ValueError):
				dfh_begin(root, self._CID, backend=be, blocked_report=True, dry_run=True, platform='codex', ops=fail_ops)
			tx.write_bytes(b'{"type":"USER_INPUT","step_index":1}\n')
			with self.assertRaises(ValueError):
				dfh_begin(root, self._CID, backend=be, blocked_report=True, dry_run=True, platform='antigravity', ops=self._fast_ops(root, self._corrupt_native_fn(exc=ValueError('ambiguous instance'))))
			(root / f'ꘖ/data/turns/{tk}.json').unlink()
			with self.assertRaises(ValueError):
				dfh_begin(root, self._CID, backend=be, blocked_report=True, dry_run=True, platform='antigravity', ops=fail_ops)
			with mock.patch('Df.Harness.Completion.CorruptTranscriptFallbackState.dfh_scan_child_trace_turn', return_value={'compaction': {}, 'delegation': {}, 'exec5_violations': [], 'http_fetch_violations': [], 'issue_actions': [], 'requests': [], 'start_step': 1, 'touched_files': [], 'turn_id': 'c1'}):
				self.assertEqual('child', dfh_check_answer(root, '# 1. Ok\n\nDone.  \n', self._CID, backend=be, platform='antigravity', ops=self._child_ops(root, be))['role'])
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		td = self._case_dir('t4')
		# 2027-01-01
		# "Isolate host path discovery in T97 and T102 duration-sensitive tests":
		# https://github.com/dmitry-ai/harness/issues/1625
		root, be, tx, st = self._SC['t4']
		with self._hermetic(td, light_check=True):
			tk, calls = (st['key'], {'n': 0})
			fail_fn = self._corrupt_native_fn(calls)
			dfh_unchanged(root, {'conversation_id': self._CID, 'corrupt_transcript_fallback': True, 'native_backend': str(be), 'platform': 'antigravity'}, {'corrupt_transcript_fallback': True, 'requests': st['requests'], 'turn_id': 'turn-1'}, ops={'native': fail_fn})
			self.assertEqual(0, calls['n'])
			(root / f'ꘖ/data/turns/{tk}-unresolved-actions.json').write_text(json.dumps({'actions': [{'denied_at': '2026-12-27T18:00:05Z', 'gate_name': 'TEST-GATE', 'resolved': False, 'target_display': 'x.py', 'target_key': 'file:x.py'}]}), encoding='utf-8')
			scratch = root / f'ꘖ/data/scratch/answer-{tk}.md'
			body = self._banner_body('# 1. External Transcript Blocker\n\nNative transcript JSONL is unreadable.  \n')
			scratch.write_text(body, encoding='utf-8')
			ops = {**self._fast_ops(root, fail_fn), 'begin': comp_mod.begin}
			with mock.patch.object(comp_mod, '_completion_ops', return_value=ops), mock.patch('Df.Harness.Completion.AnswerPreparer.dfh_sync_antigravity_conversation_title', return_value=None), mock.patch('Df.Harness.lib.completion_commands.dfh_sync_antigravity_conversation_title', return_value=None), mock.patch.object(TelemetryDigestWriter, 'record_prepared'), mock.patch('Df.Harness.lib.blocked_report_ops._run_runner_audits'):
				prep = dfh_prepare_once(root, body, self._CID, backend=be, blocked_report=True, platform='antigravity', response_path=scratch, ops=ops)
			saved = json.loads((root / f'ꘖ/data/turns/{tk}.json').read_text(encoding='utf-8'))
			self.assertEqual((True, 'prepared', 'blocked_report', True), (prep['ready'], prep['status'], prep['completion_kind'], saved.get('corrupt_transcript_fallback')))
			self.assertEqual({'decision': 'allow'}, self._run_stop(root, be, tx))
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		root = Path(self._case_dir('t5')) / 'proj'
		cont, turns = (root / 'ꘖ/data/continuation.md', root / 'ꘖ/data/turns')
		turns.mkdir(parents=True)
		cont.write_text('# 1. Blocker\n\nActive blocker: external transcript failed JSON parsing.  \nNext step: reopen session.  \n', encoding='utf-8')
		pp = SimpleNamespace(continuation_md=cont, root=root, workflow_json=root / 'ꘖ/data/workflow.json')
		fb_turn = {'conversation_id': self._CID, 'corrupt_transcript_fallback': True}
		valid_body = self._banner_body('# 1. Blocker\n\nStopGate caught ValueError in TurnScanner on corrupt JSONL.  \n')
		self.assertEqual([], dfh_blocked_report_issues(pp, valid_body, is_finalized=False, turn=fb_turn, workflow_exists=False))
		no_banner = '# 1. Blocker\n\nStopGate caught ValueError on corrupt JSONL.  \n'
		self.assertTrue(any(('refusal banner' in e.lower() for e in dfh_blocked_report_issues(pp, no_banner, is_finalized=False, turn=fb_turn, workflow_exists=False))))
		g_ts = {'aspect_policy': {'effective': {'grants': {'file6.refusal_banner': ['chat_reply']}, 'restrictions': {}}, 'policy_sha256': 'g1'}, 'corrupt_transcript_fallback': True}
		self.assertEqual([], dfh_blocked_report_issues(pp, no_banner, is_finalized=False, turn=fb_turn, turn_state=g_ts, workflow_exists=False))
		(turns / 'tk5-unresolved-actions.json').write_text(json.dumps({'actions': [{'denied_at': '2026-12-27T18:00:05Z', 'gate_name': 'TEST-GATE', 'resolved': False, 'target_display': 'x.py', 'target_key': 'file:x.py'}]}), encoding='utf-8')
		uwb = RefusalBannerSpecification.evaluate_unfinished_work({'blocked_report': True, 'response': valid_body, 'root': root, 'turn_key': 'tk5', 'turn_state': {'corrupt_transcript_fallback': True, 'key': 'tk5'}, 'turns_dir': turns})
		self.assertEqual((True, True), (uwb.get('superseded_by_blocked_report'), uwb.get('verified')))
		comp_body = self._banner_body('# 1. Blocker\n\nBlocked due to context compaction.  \n')
		self.assertTrue(any(('compaction' in e.lower() for e in dfh_blocked_report_issues(pp, comp_body, is_finalized=False, turn=fb_turn, workflow_exists=False))))
		cont.unlink()
		self.assertTrue(any(('continuation.md' in e.lower() for e in dfh_blocked_report_issues(pp, valid_body, is_finalized=False, turn=fb_turn, workflow_exists=False))))
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		root, _, _, st = self._seed_workspace(self._case_dir('t6'))
		tk = st['key']
		args = SimpleNamespace(command='answer-prepare', conversation=None, platform='antigravity', project=str(root), response_file=str(root / f'ꘖ/data/scratch/answer-{tk}.md'), turn_key=None)
		self.assertEqual((self._CID, tk), _resolve_cli_turn_context(args, {'settings': lambda: self._SETTINGS}))
		bad_args = SimpleNamespace(command='answer-prepare', conversation=None, platform='antigravity', project=str(root), response_file=str(root / f'ꘖ/data/scratch/answer-{tk}.md'), turn_key='0' * 40)
		with self.assertRaises(ValueError):
			_resolve_cli_turn_context(bad_args, {'settings': lambda: self._SETTINGS})
		with mock.patch.object(comp_mod, 'dfh_begin', return_value={'ok': True}) as m_beg:
			self.assertEqual({'ok': True}, comp_mod.begin(root, self._CID, blocked_report=True, watch=False, watch_dir=None))
			self.assertTrue(m_beg.call_args.kwargs['blocked_report'])
		self.assertTrue(CorruptTranscriptFallbackState.is_fallback_turn({'corrupt_transcript_fallback': True}, None))
		self.assertFalse(CorruptTranscriptFallbackState.is_fallback_turn({}, {}))
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		td1 = self._case_dir('t7a')
		root, be, tx, st = self._SC['t7a']
		root2, be2, _, _ = self._SC['t7b']
		with self._hermetic(td1, light_check=True):
			self.assertEqual('continue', self._run_stop(root, be, tx)['decision'])
			scratch, body = (root / f"ꘖ/data/scratch/answer-{st['key']}.md", self._banner_body('# 1. Blocker\n\nNon-dict JSONL transcript line.  \n'))
			ops = {**{k: v for k, v in self._fast_ops(root, None).items() if 'native' != k}, 'begin': comp_mod.begin}
			with mock.patch.object(comp_mod, '_completion_ops', return_value=ops), mock.patch('Df.Harness.Completion.AnswerPreparer.dfh_sync_antigravity_conversation_title', return_value=None), mock.patch('Df.Harness.lib.completion_commands.dfh_sync_antigravity_conversation_title', return_value=None), mock.patch.object(TelemetryDigestWriter, 'record_prepared'), mock.patch('Df.Harness.lib.blocked_report_ops._run_runner_audits'):
				prep = dfh_prepare_once(root, body, self._CID, backend=be, blocked_report=True, platform='antigravity', response_path=scratch, ops=ops)
			self.assertEqual((True, 'prepared', {'decision': 'allow'}), (prep['ready'], prep['status'], self._run_stop(root, be, tx)))
			self.assertTrue(json.loads((root / f"ꘖ/data/turns/{st['key']}.json").read_text(encoding='utf-8')).get('corrupt_transcript_fallback'))
			fb = CorruptTranscriptFallbackState.scan_or_fallback(root2, {'backend': str(be2), 'blocked_report': True, 'conversation': self._CID, 'platform': 'antigravity'}, {'folder': lambda _r: root2 / 'ꘖ/data/turns', 'settings': lambda: self._SETTINGS})
			self.assertEqual((True, 1), (fb.get('corrupt_transcript_fallback'), len(fb.get('turns') or ())))
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :meth:`T97._seed_ag_db()`
	@classmethod
	def _build_ag_db_bytes(cls, root: Path, *, with_user: bool) -> tuple[bytes, bytes]:
		c1, c2 = (sqlite3.connect(':memory:'), sqlite3.connect(':memory:'))
		c1.execute('CREATE TABLE conversation_summaries (conversation_id TEXT, parent_conversation_id TEXT, status TEXT, not_fully_idle INTEGER, killed INTEGER, workspace_uris TEXT)')
		c1.execute('INSERT INTO conversation_summaries VALUES (?, ?, ?, 0, 0, ?)', (cls._CID, '', 'CASCADE_RUN_STATUS_RUNNING', json.dumps([root.resolve().as_uri()])))
		c2.execute('CREATE TABLE steps (idx INTEGER, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
		if with_user:
			c2.execute('INSERT INTO steps VALUES (1, 14, 3, 0, ?)', (b'',))
		r = (c1.serialize(), c2.serialize())
		c1.close()
		c2.close()
		return r
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :meth:`T97.t3()`
	# @used-by :meth:`T97.t4()`
	# @used-by :meth:`T97.t5()`
	# @used-by :meth:`T97.t7()`
	# @used-by tests/81–100/97.py
	@classmethod
	def _banner_body(cls, body: str) -> str:
		b = '  \n'.join((RefusalBannerSpecification.BANNER_BORDER, RefusalBannerSpecification.BANNER_LINE_2, RefusalBannerSpecification.BANNER_LINE_3, RefusalBannerSpecification.BANNER_LINE_4, RefusalBannerSpecification.BANNER_BORDER))
		p = '  \n'.join(('Blocked Issue/Step: https://github.com/dmitry-ai/harness/issues/1109', 'Gate/Metric: StopGate ValueError on corrupt transcript', 'Why Worktree Self-Repair Failed: External IDE transcript JSONL is corrupted'))
		return f'{b}  \n{p}  \n\n{body}'
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :meth:`T97.t1()`
	# @used-by :meth:`T97.t2()`
	# @used-by :meth:`T97.t3()`
	# @used-by :meth:`T97.t4()`
	# @used-by :meth:`T97.t5()`
	# @used-by :meth:`T97.t6()`
	# @used-by :meth:`T97.t7()`
	# @used-by tests/81–100/97.py
	@classmethod
	def _case_dir(cls, name: str) -> str:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		d = Path(cls._td.name) / name
		d.mkdir(parents=True, exist_ok=True)
		return str(d)
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :meth:`T97.t3()`
	@classmethod
	def _child_ops(cls, root: Path, be: Path) -> dict:
		nat = {'conversation_id': cls._CID, 'native_backend': str(be), 'platform': 'antigravity', 'primary': False}
		return {**cls._fast_ops(root, lambda *_a, **_k: nat), 'compaction_status': lambda *_a, **_k: {'occurred': False, 'verified': True}}
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :meth:`T97.t3()`
	# @used-by :meth:`T97.t4()`
	@staticmethod
	def _corrupt_native_fn(calls: dict[str, int] | None=None, exc: BaseException | None=None):
		# @used-by :meth:`T97._corrupt_native_fn()`
		def _raise(*_a, **_kw):
			if None is not calls:
				calls['n'] = calls.get('n', 0) + 1
			raise (exc if None is not exc else json.JSONDecodeError('corrupt transcript jsonl', '{corrupt_json', 1))
		return _raise
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :meth:`T97._child_ops()`
	# @used-by :meth:`T97.t3()`
	# @used-by :meth:`T97.t4()`
	# @used-by :meth:`T97.t7()`
	@classmethod
	def _fast_ops(cls, root: Path, native_fn) -> dict:
		tdir, jdir = (root / 'ꘖ/data/turns', root / 'ꙮ')
		# @used-by :meth:`T97._fast_ops()`
		def _rec(*args, **_kw):
			rf = jdir / '1.md'
			rf.write_text(args[3], encoding='utf-8')
			sha = hashlib.sha256(rf.read_bytes()).hexdigest()
			return ({'body_sha256': sha, 'group_file': str(root / 'g.json'), 'journal_steps': [1], 'response_file': str(rf), 'response_sha256': sha}, {'status': 'verified'})
		ok_lc = {'issues': [], 'similar_projects': {'peers': [], 'verified': True}, 'touched_repos': {}, 'verified': True, 'violations': []}
		return {'code_lifecycle_status': lambda *_a, **_k: ok_lc, 'directory': lambda _r, _sel=None: jdir, 'folder': lambda _r: tdir, 'issue_first_status': lambda *_a, **_k: {'repos': {}, 'verified': True, 'violations': []}, 'lang_issues': lambda *_a, **_k: [], 'native': native_fn, 'persist': lambda p, v: Path(p).write_text(json.dumps(v), encoding='utf-8'), 'policy': lambda: {}, 'policy_registry': AspectRegistry(), 'record': _rec, 'settings': lambda: cls._SETTINGS, 'tdd_status': lambda *_a, **_k: {'scopes': {}, 'verified': True, 'violations': []}}
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :meth:`T97.t2()`
	# @used-by :meth:`T97.t3()`
	# @used-by :meth:`T97.t4()`
	# @used-by :meth:`T97.t7()`
	@classmethod
	@contextmanager
	def _hermetic(cls, td: str, *, light_check: bool=False):
		# 2027-01-01
		# "Isolate host path discovery in T97 and T102 duration-sensitive tests":
		# https://github.com/dmitry-ai/harness/issues/1625
		# 2027-01-02
		# "Remove dfh_ensure_project_journal_upgraded call sites across completion and workflow modules (Slice A2)":
		# https://github.com/dmitry-ai/harness/issues/1704
		patches = (('Df.Harness.lib.path_resolve.dfh_load_registry', cls._REG), ('Df.Harness.Runtime.SettingsLoader.SettingsLoader.run', cls._SETTINGS), ('Df.Harness.Perf.HookTimingLogRepository.HookTimingLogRepository._HookTimingLogRepository__resolve_store', Path(td) / 'timing.jsonl'), ('Df.Harness.Perf.CommandIncidentClassifier.CommandIncidentClassifier.collect_turn_timeout_incidents', []), ('Df.Harness.Journal.LivenessProbe.LivenessProbe.resolve_ag_summary_db', None), ('Df.Harness.lib.completion_commands.dfh_reconcile_current_before_begin', None), ('Df.Harness.lib.completion_commands.dfh_reconcile_foreign_open_reservations', []), ('Df.Harness.lib.completion_commands.dfh_sync_begin_turn_state', None), ('Df.Harness.lib.ag_daemon.dfh_discover_live_daemon', None), ('Df.Harness.lib.completion_state.dfh_similar_projects_metadata', ([], [])), ('Df.Harness.Platform.Antigravity.TurnScanner.dfh_completed_request_group_index', {}), ('Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.write', None), ('Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.resolve_answer_policy', TurnAspectPolicy.empty()), ('agent_tools.addon_observability.evaluate_addon_observability', {'verified': True}), ('agent_tools.arch.evaluator.evaluate_response_architecture', {'verified': True, 'violations': []}), ('agent_tools.response_grounding.response_source_and_kb_issues', []))
		with ExitStack() as st:
			st.enter_context(mock.patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '1'}))
			for tgt, val in patches:
				st.enter_context(mock.patch(tgt, return_value=val))
			st.enter_context(mock.patch('Df.Harness.lib.hook_stop_ops.dfh_is_tracked_workspace', side_effect=lambda r, **_k: (True, Path(r))))
			st.enter_context(mock.patch('Df.Harness.lib.journal.dfh_turns_dir', side_effect=lambda r, **_k: Path(r) / 'ꘖ/data/turns'))
			if light_check:
				st.enter_context(mock.patch('agent_tools.gates.run_answer_gates', return_value=([], {})))
				st.enter_context(mock.patch('Df.Harness.lib.completion_commands._collect_check_payload', return_value={}))
				st.enter_context(mock.patch('Df.Harness.Hook.CrashAuditor.CrashAuditor.run', return_value=[]))
				for mod_p in ('Df.Harness.lib.ag_inputs.dfh_open_readonly_sqlite', 'Df.Harness.Platform.Antigravity.TurnScanner.dfh_open_readonly_sqlite'):
					st.enter_context(mock.patch(mod_p, side_effect=cls._mem_sqlite))
			yield
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :meth:`T97._hermetic()`
	@staticmethod
	@contextmanager
	def _mem_sqlite(db_path, *, row_factory=None, **_kw):
		conn = sqlite3.connect(':memory:')
		conn.deserialize(Path(db_path).read_bytes())
		if None is not row_factory:
			conn.row_factory = row_factory
		try:
			yield conn
		finally:
			conn.close()
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :meth:`T97.t2()`
	# @used-by :meth:`T97.t4()`
	# @used-by :meth:`T97.t7()`
	@classmethod
	def _run_stop(cls, root: Path, be: Path, tx: Path) -> dict:
		pay = {'conversationId': cls._CID, 'cwd': str(root), 'terminationReason': 'NO_TOOL_CALL', 'transcriptPath': str(tx)}
		return StopGate(pay, backend_override=be, settings_fn=lambda: {}).run()
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by tests/81–100/97.py
	@classmethod
	def _seed_ag_db(cls, be: Path, root: Path, *, with_user: bool=True) -> None:
		if with_user not in cls._AG_DB_CACHE:
			cls._AG_DB_CACHE[with_user] = cls._build_ag_db_bytes(root, with_user=with_user)
		(be / 'conversation_summaries.db').write_bytes(cls._AG_DB_CACHE[with_user][0])
		conv_dir = be / 'conversations'
		conv_dir.mkdir(exist_ok=True)
		(conv_dir / f'{cls._CID}.db').write_bytes(cls._AG_DB_CACHE[with_user][1])
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# @used-by :meth:`T97.t2()`
	# @used-by :meth:`T97.t3()`
	# @used-by :meth:`T97.t6()`
	# @used-by tests/81–100/97.py
	@classmethod
	def _seed_workspace(cls, td: str, *, status: str='open', prepared: dict | None=None, opt_out: bool=False) -> tuple[Path, Path, Path, dict]:
		root = Path(td) / 'proj'
		turns, be = (root / 'ꘖ/data/turns', Path(td) / 'ag')
		turns.mkdir(parents=True)
		(root / 'ꙮ').mkdir()
		(root / 'ꘖ/data/continuation.md').write_text('# 1. Blocker\n\nActive blocker: external transcript failed JSON parsing mid-turn.  \nNext step: restart IDE session.  \n', encoding='utf-8')
		tx = be / f'brain/{cls._CID}/.system_generated/logs/transcript_full.jsonl'
		tx.parent.mkdir(parents=True)
		tx.write_bytes(b'{"type":"USER_INPUT","step_index":1}\n{corrupt_json\n')
		req = {'id': f'ag:{cls._CID}:1', 'native_step': 1, 'project_binding': {'kind': 'explicit-project-root', 'root': str(root)}, 'text': 'Fix issue'}
		tk = dfh_turn_key({'conversation_id': cls._CID, 'native_backend': str(be), 'platform': 'antigravity'}, {'turn_id': 'turn-1'})
		st = {'applicable_rules': {}, 'budget_check': {'verified': True}, 'code_lifecycle_check': {'issues': [], 'similar_projects': {'peers': [], 'verified': True}, 'touched_repos': {}, 'verified': True, 'violations': []}, 'compaction_check': {'occurred': False, 'verified': True}, 'conversation_id': cls._CID, 'created_at': '2026-12-27T18:00:00+00:00', 'delegation_check': {'verified': True}, 'exec5_check': {'verified': True, 'violations': []}, 'git_optional_locks_env': '0', 'http_fetch_check': {'verified': True, 'violations': []}, 'instruction_snapshot': {}, 'issue_first_check': {'repos': {}, 'verified': True, 'violations': []}, 'journal': str(root / 'ꙮ'), 'journal_required': not opt_out, 'key': tk, 'native_backend': str(be), 'native_start_step': 1, 'native_turn_id': 'turn-1', 'platform': 'antigravity', 'prepared': prepared, 'project_root': str(root), 'quota_start': None, 'requests': [req], 'required_completion': ['answer-prepare', 'native-delivery-check'], 'role': 'primary', 'status': status, 'tdd_check': {'scopes': {}, 'verified': True, 'violations': []}}
		if None is not prepared:
			st.update({'completion_kind': 'blocked_report', 'readiness_check': {'checked_at': '2026-12-27T18:01:00+00:00', 'detail': 'ok', 'verified': 'prepared' == status}})
		(turns / f'{tk}.json').write_text(json.dumps(st), encoding='utf-8')
		return (root, be, tx, st)
T97._SC['t4'] = T97._seed_workspace(T97._case_dir('t4'))
(T97._SC['t4'][0] / 'ꘖ/data/scratch').mkdir(parents=True, exist_ok=True)
T97._SC['t7a'] = T97._seed_workspace(T97._case_dir('t7a'))
T97._seed_ag_db(T97._SC['t7a'][1], T97._SC['t7a'][0])
T97._SC['t7a'][2].write_bytes(b'{"type":"USER_INPUT","step_index":1,"content":"Fix issue"}\n[1, 2]\n')
(T97._SC['t7a'][0] / 'ꘖ/data/scratch').mkdir(parents=True, exist_ok=True)
(T97._SC['t7a'][0] / f"ꘖ/data/scratch/answer-{T97._SC['t7a'][3]['key']}.md").write_text(T97._banner_body('# 1. Blocker\n\nNon-dict JSONL transcript line.  \n'), encoding='utf-8')
T97._SC['t7b'] = T97._seed_workspace(T97._case_dir('t7b'))
T97._seed_ag_db(T97._SC['t7b'][1], T97._SC['t7b'][0], with_user=False)
T97._SC['t7b'][2].write_bytes(b'[1, 2]\n')