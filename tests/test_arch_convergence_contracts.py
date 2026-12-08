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
# @used-by :meth:`ArchConvergenceContractsTests.test_02_turn_compaction_adapter_cli_native_antigravity_and_codex_lookup()`
def _write_codex_state_db(db_path: Path, cid: str, rollout_uri: str) -> None:
	conn = sqlite3.connect(str(db_path))
	try:
		conn.execute('CREATE TABLE threads (id TEXT PRIMARY KEY, rollout_path TEXT)')
		conn.execute('INSERT INTO threads (id, rollout_path) VALUES (?, ?)', (cid, rollout_uri))
		conn.commit()
	finally:
		conn.close()
class ArchConvergenceContractsTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_turn_compaction_adapter_live_authoritative_handoff_closed_and_trace_index(self) -> None:
		from Df.Harness.Arch.TurnCompactionAdapter import TurnCompactionAdapter
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			launcher, daily = (base / 'launcher', base / 'daily')
			(launcher / '\ua616/data/turns').mkdir(parents=True)
			(daily / '\ua616/data/turns').mkdir(parents=True)
			(launcher / '\ua616/data/turns/tk-old.json').write_text(json.dumps({'key': 'tk-old', 'conversation_id': _CONV_A, 'status': 'handed_off', 'native_start_step': 1, 'handed_off_to': {'project_root': str(daily)}}), encoding='utf-8')
			(daily / '\ua616/data/turns/tk-open.json').write_text(json.dumps({'key': 'tk-open', 'conversation_id': _CONV_A, 'status': 'open', 'platform': 'antigravity', 'native_start_step': 10, 'compaction_check': {'occurred': True}}), encoding='utf-8')
			(daily / '\ua616/data/turns/tk-open-checkpoint-recovery.json').write_text(json.dumps({'covered_checkpoint_step': 142}), encoding='utf-8')
			self.assertEqual(1, TurnCompactionAdapter.resolve_compaction_count(launcher, conversation_id=_CONV_A))
			(daily / '\ua616/data/turns' / f'{_CONV_A}-trace-index.json').write_text(json.dumps({'rows': [{'step_index': 10, 'type': 'USER_INPUT'}, {'step_index': 12, 'type': 'CHECKPOINT'}, {'step_index': 15, 'type': 'CHECKPOINT'}]}), encoding='utf-8')
			self.assertEqual(2, TurnCompactionAdapter.resolve_compaction_count(launcher, conversation_id=_CONV_A))
			tx_dir = base / 'brain' / _CONV_A / '.system_generated/logs'
			tx_dir.mkdir(parents=True)
			tx_compact, tx_full = (tx_dir / 'transcript.jsonl', tx_dir / 'transcript_full.jsonl')
			tx_compact.write_text(json.dumps({'step_index': 10, 'type': 'USER_INPUT'}) + '\n', encoding='utf-8')
			tx_full.write_text('\n'.join((json.dumps({'step_index': 10, 'type': 'USER_INPUT'}), json.dumps({'step_index': 11, 'type': 'CHECKPOINT'}))) + '\n', encoding='utf-8')
			self.assertEqual(1, TurnCompactionAdapter.resolve_compaction_count(launcher, conversation_id=_CONV_A, transcript_path=tx_compact))
			(daily / '\ua616/data/turns/tk-open.json').write_text(json.dumps({'key': 'tk-open', 'conversation_id': _CONV_A, 'status': 'delivered', 'platform': 'antigravity', 'native_start_step': 10}), encoding='utf-8')
			self.assertEqual(0, TurnCompactionAdapter.resolve_compaction_count(launcher, conversation_id=_CONV_A, transcript_path=tx_full))
			tx_full.write_text('\n'.join((json.dumps({'step_index': 10, 'type': 'USER_INPUT'}), json.dumps({'step_index': 20, 'type': 'USER_INPUT'}), json.dumps({'step_index': 21, 'type': 'CHECKPOINT'}), json.dumps({'step_index': 22, 'type': 'CHECKPOINT'}))) + '\n', encoding='utf-8')
			self.assertEqual(2, TurnCompactionAdapter.resolve_compaction_count(launcher, conversation_id=_CONV_A, transcript_path=tx_full))
	# @used-by :mod:`unittest`
	def test_02_turn_compaction_adapter_cli_native_antigravity_and_codex_lookup(self) -> None:
		from Df.Harness.Arch.TurnCompactionAdapter import TurnCompactionAdapter
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			ag_proj, ag_backend = (base / 'ag_proj', base / 'ag_backend')
			(ag_proj / '\ua616/data/turns').mkdir(parents=True)
			ag_logs = ag_backend / 'brain' / _CONV_A / '.system_generated/logs'
			ag_logs.mkdir(parents=True)
			(ag_logs / 'transcript.jsonl').write_text('\n'.join((json.dumps({'step_index': 5, 'type': 'USER_INPUT'}), json.dumps({'step_index': 6, 'type': 'CHECKPOINT'}), json.dumps({'step_index': 7, 'type': 'CHECKPOINT'}))) + '\n', encoding='utf-8')
			(ag_proj / '\ua616/data/turns/tk-ag.json').write_text(json.dumps({'key': 'tk-ag', 'conversation_id': _CONV_A, 'status': 'open', 'platform': 'antigravity', 'native_backend': str(ag_backend), 'native_start_step': 5}), encoding='utf-8')
			self.assertEqual(0, TurnCompactionAdapter.resolve_compaction_count(ag_proj, conversation_id=_CONV_A, allow_native_lookup=False))
			self.assertEqual(2, TurnCompactionAdapter.resolve_compaction_count(ag_proj, conversation_id=_CONV_A, allow_native_lookup=True))
			cx_proj, cx_home = (base / 'cx_proj', base / 'cx_home')
			(cx_proj / '\ua616/data/turns').mkdir(parents=True)
			cx_home.mkdir(parents=True)
			rollout = cx_home / 'rollout.jsonl'
			rollout.write_text('\n'.join((json.dumps({'type': 'event_msg', 'payload': {'type': 'task_started', 'turn_id': 't1'}}), json.dumps({'type': 'compacted'}), json.dumps({'type': 'event_msg', 'payload': {'type': 'context_compacted'}}))) + '\n', encoding='utf-8')
			(cx_home / 'state_0_bad.sqlite').write_bytes(b'not-a-db')
			_write_codex_state_db(cx_home / 'state_1.sqlite', _CONV_B, rollout.resolve().as_uri())
			(cx_proj / '\ua616/data/turns/tk-cx.json').write_text(json.dumps({'key': 'tk-cx', 'conversation_id': _CONV_B, 'status': 'open', 'platform': 'codex', 'native_backend': str(cx_home), 'native_start_step': 0}), encoding='utf-8')
			(cx_proj / '\ua616/data/turns' / f'{_CONV_B}-trace-index.json').write_text(json.dumps({'rows': [{'step_index': 0, 'type': 'USER_INPUT'}, {'step_index': 1, 'type': 'CHECKPOINT'}, {'step_index': 2, 'type': 'CHECKPOINT'}, {'step_index': 3, 'type': 'CHECKPOINT'}]}), encoding='utf-8')
			self.assertEqual(0, TurnCompactionAdapter.resolve_compaction_count(cx_proj, conversation_id=_CONV_B, allow_native_lookup=False))
			self.assertEqual(2, TurnCompactionAdapter.resolve_compaction_count(cx_proj, conversation_id=_CONV_B, allow_native_lookup=True))
	# @used-by :mod:`unittest`
	def test_03_epistemic_gate_first_prepare_live_cid_and_transcript_path_parity(self) -> None:
		from Df.Harness.Gate.EpistemicConvergenceGate import EpistemicConvergenceGate
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'proj'
			(proj / '\ua616/data/turns').mkdir(parents=True)
			tx = base / 'brain' / _CONV_A / '.system_generated/logs/transcript_full.jsonl'
			tx.parent.mkdir(parents=True)
			tx.write_text('\n'.join((json.dumps({'step_index': 1, 'type': 'USER_INPUT'}), json.dumps({'step_index': 2, 'type': 'CHECKPOINT'}), json.dumps({'step_index': 3, 'type': 'CHECKPOINT'}))) + '\n', encoding='utf-8')
			(proj / '\ua616/data/turns/tk-a.json').write_text(json.dumps({'key': 'tk-a', 'conversation_id': _CONV_A, 'status': 'open', 'native_start_step': 1}), encoding='utf-8')
			cmd = f'python scripts/harness.py arch-prepare "{proj.as_posix()}" --parent {_CONV_B} --kind design --issue {_ISSUE_604}'
			err_first = EpistemicConvergenceGate.check('run_command', {'CommandLine': cmd}, {'cwd': str(proj), 'conversationId': _CONV_A, 'transcript_path': str(tx)})
			self.assertIn('CONTEXT_ROTATION_REQUIRED', err_first or '')
			err_no_cid = EpistemicConvergenceGate.check('run_command', {'CommandLine': cmd}, {'cwd': str(proj), 'transcript_path': str(tx)})
			self.assertIn('CONTEXT_ROTATION_REQUIRED', err_no_cid or '')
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
			for rid, rows in ((_REV_A, iso_rows), (_REV_B, [{'step_index': 0, 'type': 'USER_INPUT', 'content': f"Audit {prep['package']}"}, {'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': verdict_txt}])):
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
