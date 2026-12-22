# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Implement TurnCompactionAdapter and DispatchAborter trace-defect duality": https://github.com/dmitry-ai/harness/issues/609
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import sqlite3
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_CONV_A = 'aaaaaaaa-1111-4111-8111-111111111111'
_CONV_B = 'bbbbbbbb-2222-4222-8222-222222222222'
_ISSUE_604 = 'https://github.com/dmitry-ai/harness/issues/604'
_REV_A = 'cccccccc-3333-4333-8333-333333333301'
_REV_B = 'cccccccc-3333-4333-8333-333333333302'
# @used-by :meth:`ArchConvergenceContractsTests.test_04_dispatch_aborter_antigravity_trace_defect_duality()`
# @used-by :meth:`ArchConvergenceContractsTests.test_05_dispatch_aborter_codex_missing_review_input_duality()`
def _sample_spec() -> str:
	return '- **Pattern:** Adapter  \n- **Category:** Structural  \n- **Intent:** Wrap turn compaction telemetry.  \n- **Participants:** `scripts/a.py` (`Alpha`)  \n- **Collaboration:** Calls Alpha.  \n- **Consequences:** Compact.  \n'
# @used-by :meth:`ArchConvergenceContractsTests.test_04_dispatch_aborter_antigravity_trace_defect_duality()`
def _seed_ag_summary_db(conv_db: Path, rows: tuple[tuple[str, str, str, str, int], ...]) -> None:
	conn = sqlite3.connect(str(conv_db))
	try:
		conn.execute('CREATE TABLE conversation_summaries (conversation_id TEXT, parent_conversation_id TEXT, agent_name TEXT, status TEXT, not_fully_idle INTEGER)')
		conn.executemany('INSERT INTO conversation_summaries VALUES (?, ?, ?, ?, ?)', rows)
		conn.commit()
	finally:
		conn.close()
# @used-by :meth:`ArchConvergenceContractsTests.test_04_dispatch_aborter_antigravity_trace_defect_duality()`
# @used-by :meth:`ArchConvergenceContractsTests.test_05_dispatch_aborter_codex_missing_review_input_duality()`
def _valid_verdict_text(prep: dict) -> str:
	v = {'schema_version': 1, 'review_mode': 'falsifier', 'package': prep['package'], 'package_sha256': prep['package_sha256'], 'result': 'needs_changes', 'summary': 'F1.', 'pattern_checks': [{'pattern': 'Adapter', 'category': 'Structural', 'participants_verified': True, 'overengineering_risk': 'low', 'outcome': 'grounded', 'evidence': 'OK.'}], 'findings': [{'id': 'F-1', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/a.py', 'symbol': 'Alpha', 'rule_id': 'other', 'description': 'Fix.'}]}
	return json.dumps(v)
class ArchConvergenceContractsTests(unittest.TestCase):
	# 2026-12-08 "Remove TurnCompactionAdapter and CONTEXT_ROTATION_REQUIRED blocks from convergence gates": https://github.com/dmitry-ai/harness/issues/630
	# @used-by :mod:`unittest`
	def test_01_epistemic_gate_never_blocks_on_compactions_and_adapter_removed(self) -> None:
		from Df.Harness.Gate.EpistemicConvergenceGate import EpistemicConvergenceGate
		self.assertFalse((SCRIPTS / 'Df/Harness/Arch/TurnCompactionAdapter.py').exists())
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'proj'
			(proj / '\ua616/data/turns').mkdir(parents=True)
			tx = base / 'brain' / _CONV_A / '.system_generated/logs/transcript_full.jsonl'
			tx.parent.mkdir(parents=True)
			tx.write_text('\n'.join((json.dumps({'step_index': 1, 'type': 'USER_INPUT'}), json.dumps({'step_index': 2, 'type': 'CHECKPOINT'}), json.dumps({'step_index': 3, 'type': 'CHECKPOINT'}), json.dumps({'step_index': 4, 'type': 'CHECKPOINT'}))) + '\n', encoding='utf-8')
			(proj / '\ua616/data/turns/tk-a.json').write_text(json.dumps({'key': 'tk-a', 'conversation_id': _CONV_A, 'status': 'open', 'native_start_step': 1, 'compaction_check': {'occurred': True, 'checkpoint_steps': [2, 3, 4]}}), encoding='utf-8')
			(proj / '\ua616/data/turns/tk-a-checkpoint-recovery.json').write_text(json.dumps({'checkpoint_steps': [2, 3, 4], 'covered_checkpoint_step': 4}), encoding='utf-8')
			cmd = f'python scripts/harness.py arch-prepare "{proj.as_posix()}" --parent {_CONV_B} --kind design --issue {_ISSUE_604}'
			self.assertIsNone(EpistemicConvergenceGate.check('run_command', {'CommandLine': cmd}, {'cwd': str(proj), 'conversationId': _CONV_A, 'transcript_path': str(tx)}))
			self.assertIsNone(EpistemicConvergenceGate.check('run_command', {'CommandLine': cmd}, {'cwd': str(proj), 'transcript_path': str(tx)}))
	# 2026-12-08 "Remove TurnCompactionAdapter and CONTEXT_ROTATION_REQUIRED blocks from convergence gates": https://github.com/dmitry-ai/harness/issues/630
	# @used-by :mod:`unittest`
	def test_02_user_adr_and_hard_blocked_never_rotate_and_child_subagent_delegates(self) -> None:
		from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
		from Df.Harness.Arch.FindingScopeSpecification import FindingScopeSpecification
		from Df.Harness.Arch.RemediationPolicy import RemediationPolicy
		from Df.Harness.Gate.EpistemicConvergenceGate import EpistemicConvergenceGate
		self.assertFalse(hasattr(RemediationPolicy, 'has_new_behavioral_test'))
		self.assertFalse(hasattr(RemediationPolicy, 'test_suite_fingerprint'))
		key = ConvergenceLedger.artifact_key(_ISSUE_604, 'code_diff', target_repo='C:/repo')
		# 2026-12-14 "Remove HARD_BLOCKED and USER_ADR_REQUIRED round-cap locks from convergence gates": https://github.com/dmitry-ai/harness/issues/726
		for legacy in ('USER_ADR_REQUIRED', 'HARD_BLOCKED'):
			idx = {'convergence_ledgers': {key: {'state': legacy, 'last_parent_id': _CONV_A, 'repeat_streak': 2, 'rotation_epoch': 0, 'remediation': {'state': legacy, 'action': 'user_adr_escalation'}}}}
			finding = {'status': 'open', 'severity': 'significant', 'subject_kind': 'code_diff', 'parent_id': _CONV_A, 'issue_url': _ISSUE_604, 'target_repo': 'C:/repo', 'target': 'scripts/a.py'}
			self.assertFalse(FindingScopeSpecification.applies_to_write(finding, _CONV_B, 'scripts/a.py', True, {}, repo_root='C:/repo', convergence_ledgers=idx['convergence_ledgers']))
			ConvergenceLedger.consume_rotation_on_prepare(idx, issue_url=_ISSUE_604, kind='code_diff', parent_id=_CONV_B, target_repo='C:/repo')
			self.assertEqual(ConvergenceLedger.CONVERGING, idx['convergence_ledgers'][key]['state'])
			self.assertEqual(1, idx['convergence_ledgers'][key]['rotation_epoch'])
		conv_idx = {'convergence_ledgers': {key: {'state': ConvergenceLedger.CONVERGING, 'last_parent_id': _CONV_A, 'repeat_streak': 2, 'rotation_epoch': 0, 'remediation': {'state': ConvergenceLedger.CONVERGING, 'action': 'add_red_first_test_or_delegate_self'}}}}
		ConvergenceLedger.consume_rotation_on_prepare(conv_idx, issue_url=_ISSUE_604, kind='code_diff', parent_id=_CONV_B, target_repo='C:/repo', unblock='cached_approval')
		self.assertEqual(0, conv_idx['convergence_ledgers'][key]['rotation_epoch'])
		ConvergenceLedger.consume_rotation_on_prepare(conv_idx, issue_url=_ISSUE_604, kind='code_diff', parent_id=_CONV_B, target_repo='C:/repo')
		self.assertEqual(1, conv_idx['convergence_ledgers'][key]['rotation_epoch'])
		self.assertEqual(0, conv_idx['convergence_ledgers'][key]['repeat_streak'])
		dec = RemediationPolicy.decide({'artifact_key': key, 'rotation_epoch': 0}, kind='code_diff', participant_count=2, audit_clusters=(), thrash_reasons=('repeat_streak',), repeat_set=('s1',), regression_set=())
		self.assertEqual('CONVERGING', dec['state'])
		self.assertIn('invoke_subagent', dec['message'])
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			cmd = f'python scripts/harness.py arch-prepare "{proj.as_posix()}" --parent {_CONV_B} --kind design --issue {_ISSUE_604}'
			self.assertIsNone(EpistemicConvergenceGate.check('run_command', {'CommandLine': cmd}, {'cwd': str(proj), 'conversationId': _CONV_A}))
	# @used-by :mod:`unittest`
	def test_04_dispatch_aborter_antigravity_trace_defect_duality(self) -> None:
		from Df.Harness.Arch.DispatchAborter import DispatchAborter
		from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.lib.trace_review import _ARCH_PKG_RE, dfh_review_trace_defects
		self.assertEqual(['design-abc.json'], _ARCH_PKG_RE.findall(r'C:\proj\ꘖ\data\arch-reviews\packages\design-abc.json'))
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, sibling, backend = (base / 'proj', base / 'sibling', base / 'ag_backend')
			sibling.mkdir(parents=True)
			backend.mkdir(parents=True)
			prep = ReviewStore.prepare_package(proj, _CONV_A, kind='design', spec_text=_sample_spec(), issue_url=_ISSUE_604)
			ReviewStore.mark_package_dispatched(proj, prep['package'], parent_id=_CONV_A)
			verdict_txt = _valid_verdict_text(prep)
			iso_rows = [{'step_index': 0, 'type': 'USER_INPUT', 'content': f"Audit {prep['package']}"}, {'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(proj / 'x.py')}}]}, {'step_index': 2, 'type': 'PLANNER_RESPONSE', 'content': verdict_txt}]
			self.assertTrue(bool(dfh_review_trace_defects(proj, [iso_rows[0]['content']], iso_rows, role='ARCH')[1]))
			self.assertTrue(bool(dfh_review_trace_defects(proj, [f"Audit {prep['package']}"], [{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'read_file', 'args': {'Path': str(sibling / 'a.txt')}}]}], role='AA')[1]))
			conv_db = backend / 'conversation_summaries.db'
			_seed_ag_summary_db(conv_db, ((_REV_A, _CONV_A, 'arch-auditor', 'IDLE', 0), (_REV_B, _CONV_A, 'arch-auditor', 'IDLE', 0)))
			# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
			rev_b_rows = [{'step_index': 0, 'type': 'USER_INPUT', 'content': f"Audit {prep['package']}"}, {'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': f"python harness.py arch-review-input {proj.as_posix()} --package {prep['package']}"}}]}, {'step_index': 2, 'type': 'GENERIC', 'content': 'Command exited with code 0.\n' + json.dumps({'arch_review_input': 1, 'verified': True, 'project_root': proj.as_posix(), 'storage_root': proj.as_posix(), 'package': prep['package'], 'package_sha256': prep['package_sha256'], 'parent_id': _CONV_A, 'reviewer_id': _REV_B})}, {'step_index': 3, 'type': 'PLANNER_RESPONSE', 'content': verdict_txt}]
			for rid, rows in ((_REV_A, iso_rows), (_REV_B, rev_b_rows)):
				lp = backend / 'brain' / rid / '.system_generated/logs/transcript_full.jsonl'
				lp.parent.mkdir(parents=True)
				lp.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
			with patch('Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.resolve_target', return_value=('antigravity', backend, None)), patch('Df.Harness.lib.ag_inputs.dfh_antigravity_paths', return_value={'brain_dir': backend / 'brain', 'conversations_db': conv_db}):
				ab = DispatchAborter(proj, proof_fn=lambda *_a, **_kw: (_ for _ in ()).throw(ValueError('Independent reviewer isolation violated'))).abort(prep['package'], parent_id=_CONV_A, reviewer_id=_REV_A, reason='Isolation violated')
				self.assertEqual(ReviewPackageState.ABORTED, ab['state'])
				ReviewStore.mark_package_dispatched(proj, prep['package'], parent_id=_CONV_A)
				with self.assertRaisesRegex(ValueError, 'arch-record-review'):
					DispatchAborter(proj, proof_fn=lambda *_a, **_kw: (_ for _ in ()).throw(ValueError('Transient proof miss'))).abort(prep['package'], parent_id=_CONV_A, reviewer_id=_REV_B, reason='Must not discard clean verdict')
	# @used-by :mod:`unittest`
	def test_05_dispatch_aborter_codex_missing_review_input_duality(self) -> None:
		from Df.Harness.Arch.DispatchAborter import DispatchAborter
		from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, home = (base / 'proj', base / 'codex_home')
			home.mkdir(parents=True)
			prep = ReviewStore.prepare_package(proj, _CONV_A, kind='design', spec_text=_sample_spec(), issue_url=_ISSUE_604)
			ReviewStore.mark_package_dispatched(proj, prep['package'], parent_id=_CONV_A)
			verdict_txt = _valid_verdict_text(prep)
			p_rows = [(0, {'type': 'response_item', 'payload': {'type': 'function_call', 'name': 'spawn_agent', 'call_id': 'c1', 'arguments': json.dumps({'task_name': 'arch-auditor', 'agent_type': 'arch-auditor', 'message': f"Audit {prep['package']}"})}})]
			c_rows = [(0, {'type': 'session_meta', 'payload': {'source': {'subagent': {'thread_spawn': {'parent_thread_id': _CONV_A, 'agent_path': 'root/arch-auditor'}}}}}), (1, {'type': 'event_msg', 'payload': {'type': 'task_complete', 'last_agent_message': verdict_txt}})]
			c_row = {'agent_path': 'root/arch-auditor'}
			# @used-by :meth:`ArchConvergenceContractsTests.test_05_dispatch_aborter_codex_missing_review_input_duality()`
			def _fake_trace(_h, cid, **_kw):
				return (({}, home / 'p.jsonl', b'', p_rows) if _CONV_A == cid else (c_row, home / 'c.jsonl', b'', c_rows))
			with patch('Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.resolve_target', return_value=('codex', home, None)), patch('Df.Harness.lib.codex_trace.dfh_codex_paths', return_value={'home': home}), patch('Df.Harness.lib.codex_trace.dfh_codex_trace', side_effect=_fake_trace):
				ab = DispatchAborter(proj, proof_fn=lambda *_a, **_kw: (_ for _ in ()).throw(ValueError('no successful review-input execution'))).abort(prep['package'], parent_id=_CONV_A, reviewer_id=_REV_A, reason='Missing arch-review-input')
				self.assertEqual(ReviewPackageState.ABORTED, ab['state'])
if '__main__' == __name__:
	unittest.main()
