# 2026-12-05 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from contextlib import closing
from pathlib import Path
from typing import override
from unittest.mock import patch
import hashlib
import json
import sqlite3
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WT_ROOT / 'scripts'))
from Df.Harness.Arch.ReviewCli import ReviewCli
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
from Df.Harness.Arch.ReviewStore import ReviewStore
from Df.Harness.Arch.ThrashCircuitState import ThrashCircuitState
from Df.Harness.Platform.Antigravity.RetryableProofError import RetryableProofError
_ISSUE = 'https://github.com/dmitry-ai/harness/issues/540'
_PARENT = '11111111-1111-4111-8111-111111111111'
_REV_A = '22222222-2222-4222-8222-222222222221'
_REV_B = '22222222-2222-4222-8222-222222222222'
_REV_C = '22222222-2222-4222-8222-222222222223'
_REV_D = '22222222-2222-4222-8222-222222222224'
_SPEC = '- **Pattern:** Strategy\n- **Category:** Behavioral\n- **Intent:** Swap.\n- **Participants:** `Engine`\n- **Collaboration:** Calls.\n- **Consequences:** Clean.\n'
# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
class ArchVerdictAndAbortTests(unittest.TestCase):
	# @used-by :meth:`ArchVerdictAndAbortTests.test_abort_dispatch_blocks_cross_package_and_unknown_surface_replay()`
	# @used-by :meth:`ArchVerdictAndAbortTests.test_abort_dispatch_blocks_same_package_consumed_reviewer_replay()`
	# @used-by :meth:`ArchVerdictAndAbortTests.test_abort_dispatch_refuses_to_discard_valid_needs_changes_verdict()`
	# @used-by :meth:`ArchVerdictAndAbortTests.test_abort_dispatch_trips_circuit_after_max_consecutive_aborts_and_cli_registers_command()`
	# @used-by :meth:`ArchVerdictAndAbortTests.test_abort_dispatch_unblocks_thrash_gate_and_reenters_lifecycle()`
	def __ag_log(self, name: str, assigned_pkg: str, reply: str='') -> Path:
		log = self.root / f'{name}.jsonl'
		rows = [{'step_index': 0, 'type': 'USER_INPUT', 'content': f'Audit package {assigned_pkg}'}]
		if reply:
			rows.append({'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': reply})
		log.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
		return log
	# @used-by :meth:`ArchVerdictAndAbortTests.test_abort_dispatch_blocks_codex_spoofed_agent_type_on_completed_paths()`
	# @used-by :meth:`ArchVerdictAndAbortTests.test_abort_dispatch_blocks_cross_package_and_unknown_surface_replay()`
	# @used-by :meth:`ArchVerdictAndAbortTests.test_abort_dispatch_blocks_same_package_consumed_reviewer_replay()`
	# @used-by :meth:`ArchVerdictAndAbortTests.test_abort_dispatch_crashed_antigravity_and_codex_fallback_guards()`
	# @used-by :meth:`ArchVerdictAndAbortTests.test_abort_dispatch_refuses_to_discard_valid_needs_changes_verdict()`
	# @used-by :meth:`ArchVerdictAndAbortTests.test_abort_dispatch_trips_circuit_after_max_consecutive_aborts_and_cli_registers_command()`
	# @used-by :meth:`ArchVerdictAndAbortTests.test_abort_dispatch_unblocks_thrash_gate_and_reenters_lifecycle()`
	# @used-by :meth:`ArchVerdictAndAbortTests.test_authenticate_report_diagnoses_fenced_native_response()`
	# @used-by :meth:`ArchVerdictAndAbortTests.test_record_review_rejects_fenced_json_input_with_clear_error()`
	def __prepare_design(self, suffix: str='') -> dict:
		return ReviewStore.prepare_package(self.root, _PARENT, kind='design', spec_text=_SPEC + suffix, issue_url=_ISSUE)
	# @used-by :meth:`ArchVerdictAndAbortTests.test_abort_dispatch_crashed_antigravity_and_codex_fallback_guards()`
	def __seed_ag_paths(self, reviewer_id: str, assigned_pkg: str, *, status: str='CASCADE_RUN_STATUS_IDLE', nfi: int=0, reply: str='') -> dict:
		ag_dir = self.root / f'ag-{reviewer_id[-4:]}'
		brain_dir = ag_dir / 'brain'
		log_dir = brain_dir / reviewer_id / '.system_generated/logs'
		log_dir.mkdir(parents=True, exist_ok=True)
		rows = [{'step_index': 0, 'type': 'USER_INPUT', 'content': f'Audit {assigned_pkg}'}]
		if reply:
			rows.append({'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': reply})
		(log_dir / 'transcript_full.jsonl').write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
		db = ag_dir / 'conversations.db'
		with closing(sqlite3.connect(db)) as conn:
			conn.execute('CREATE TABLE conversation_summaries (conversation_id TEXT, parent_conversation_id TEXT, agent_name TEXT, status TEXT, not_fully_idle INTEGER)')
			conn.execute('INSERT INTO conversation_summaries VALUES (?,?,?,?,?)', (reviewer_id, _PARENT, 'arch-auditor', status, nfi))
			conn.commit()
		return {'backend_dir': str(ag_dir), 'brain_dir': str(brain_dir), 'conversations_db': str(db), 'instance': 'A6'}
	# @used-by :meth:`ArchVerdictAndAbortTests.__write_codex_logs()`
	# @used-by :meth:`ArchVerdictAndAbortTests.test_abort_dispatch_crashed_antigravity_and_codex_fallback_guards()`
	def __seed_codex_traces(self, reviewer_id: str, assigned_pkg: str, *, last_event: str='turn_aborted', last_msg: str='', task_name: str='arch-auditor', agent_type: str='', extra_events: tuple[dict, ...]=()) -> tuple[dict, tuple, tuple]:
		spawn_args = {'task_name': task_name, 'message': f'Audit {assigned_pkg}', **({'agent_type': agent_type} if agent_type else {})}
		parent_rows = [(0, {'type': 'session_meta', 'payload': {'id': _PARENT}}), (1, {'type': 'response_item', 'timestamp': '2026-12-05T00:00:00Z', 'payload': {'type': 'function_call', 'name': 'spawn_agent', 'call_id': 'c1', 'arguments': json.dumps(spawn_args)}})]
		child_meta = {'id': reviewer_id, 'timestamp': '2026-12-05T00:00:01Z', 'source': {'subagent': {'thread_spawn': {'parent_thread_id': _PARENT, 'agent_path': f'/root/{task_name}'}}}}
		ev_pay = {'type': last_event, **({'last_agent_message': last_msg} if 'task_complete' == last_event else {})}
		child_rows = [(0, {'type': 'session_meta', 'payload': child_meta}), (1, {'type': 'event_msg', 'payload': ev_pay}), *((2 + i, {'type': 'event_msg', 'payload': ev}) for i, ev in enumerate(extra_events))]
		return ({'home': self.root, 'sessions_dir': self.root, 'instance': 'C1'}, ({}, self.root / 'p.jsonl', b'', parent_rows), ({'agent_path': f'/root/{task_name}'}, self.root / 'c.jsonl', b'', child_rows))
	# @used-by :meth:`ArchVerdictAndAbortTests.test_abort_dispatch_blocks_same_package_consumed_reviewer_replay()`
	# @used-by :meth:`ArchVerdictAndAbortTests.test_abort_dispatch_crashed_antigravity_and_codex_fallback_guards()`
	# @used-by :meth:`ArchVerdictAndAbortTests.test_abort_dispatch_refuses_to_discard_valid_needs_changes_verdict()`
	# @used-by :meth:`ArchVerdictAndAbortTests.test_abort_dispatch_unblocks_thrash_gate_and_reenters_lifecycle()`
	# @used-by :meth:`ArchVerdictAndAbortTests.test_authenticate_report_diagnoses_fenced_native_response()`
	# @used-by :meth:`ArchVerdictAndAbortTests.test_record_review_rejects_fenced_json_input_with_clear_error()`
	@staticmethod
	def __valid_verdict(pkg_rel: str, pkg_sha: str, result: str='approved') -> dict:
		findings = [] if 'approved' == result else [{'id': 'F-1', 'violation_class': 'pattern_washing', 'severity': 'significant', 'status': 'open', 'target': 'Engine', 'description': 'Mismatch.'}]
		outcome = 'grounded' if 'approved' == result else 'pattern_washing'
		return {'schema_version': 1, 'review_mode': 'falsifier', 'package': pkg_rel, 'package_sha256': pkg_sha, 'result': result, 'summary': 'Audit summary.', 'pattern_checks': [{'pattern': 'Strategy', 'category': 'Behavioral', 'outcome': outcome, 'participants_verified': 'approved' == result, 'overengineering_risk': 'low', 'evidence': 'Checked.'}], 'findings': findings}
	# @used-by :meth:`ArchVerdictAndAbortTests.test_abort_dispatch_blocks_codex_spoofed_agent_type_on_completed_paths()`
	def __write_codex_logs(self, tag: str, reviewer_id: str, assigned_pkg: str, *, agent_type: str) -> tuple[Path, Path]:
		_, par, chi = self.__seed_codex_traces(reviewer_id, assigned_pkg, last_event='task_complete', last_msg='not json', task_name='arch-auditor', agent_type=agent_type)
		p_log, c_log = (self.root / f'{tag}-parent.jsonl', self.root / f'{tag}-child.jsonl')
		p_log.write_text('\n'.join((json.dumps(item) for _, item in par[3])) + '\n', encoding='utf-8')
		c_log.write_text('\n'.join((json.dumps(item) for _, item in chi[3])) + '\n', encoding='utf-8')
		return (p_log, c_log)
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self) -> None:
		self.temp = tempfile.TemporaryDirectory()
		self.addCleanup(self.temp.cleanup)
		self.root = Path(self.temp.name).resolve()
	# @used-by :mod:`unittest`
	def test_abort_dispatch_blocks_codex_spoofed_agent_type_on_completed_paths(self) -> None:
		from Df.Harness.Arch.DispatchAborter import DispatchAborter
		prep = self.__prepare_design('CodexSpoof')
		ReviewStore.mark_package_dispatched(self.root, prep['package'], parent_id=_PARENT)
		base = {'surface': 'codex-ui', 'agent_name': '/root/arch-auditor', 'executor_metadata': {'role': 'ARCH'}, 'review_inputs': [{'package': prep['package'], 'package_sha256': prep['package_sha256']}], 'parent_id': _PARENT, 'reviewer_id': _REV_A, 'final_response': 'not json'}
		with self.assertRaisesRegex(ValueError, 'ARCH role'):
			DispatchAborter(self.root, proof_fn=lambda *_a, **_kw: {**base, 'agent_type': 'upwork-af'}).abort(prep['package'], parent_id=_PARENT, reviewer_id=_REV_A, reason='Explicit spoofed agent_type')
		p_bad, c_bad = self.__write_codex_logs('bad', _REV_B, prep['package'], agent_type='upwork-af')
		bad_proof = {**base, 'reviewer_id': _REV_B, 'parent_log': str(p_bad), 'native_log': str(c_bad)}
		with self.assertRaisesRegex(ValueError, 'ARCH role'):
			DispatchAborter(self.root, proof_fn=lambda *_a, **_kw: bad_proof).abort(prep['package'], parent_id=_PARENT, reviewer_id=_REV_B, reason='Parent rollout spoofed agent_type on native_proof')
		ev_bad = self.root / 'codex-bad-ev.json'
		ev_bad.write_text(json.dumps({'surface': 'codex-ui'}), encoding='utf-8')
		with patch('agent_tools.metrics.verify_native_proof', return_value=bad_proof):
			with self.assertRaisesRegex(ValueError, 'ARCH role'):
				DispatchAborter(self.root).abort(prep['package'], parent_id=_PARENT, reviewer_id=_REV_B, reason='Parent rollout spoofed agent_type on native_evidence', native_evidence=ev_bad)
		call_only_proof = {**base, 'reviewer_id': _REV_D, 'parent_log': str(p_bad), 'model_selection': {'invocation_call_id': 'c1'}}
		with self.assertRaisesRegex(ValueError, 'ARCH role'):
			DispatchAborter(self.root, proof_fn=lambda *_a, **_kw: call_only_proof).abort(prep['package'], parent_id=_PARENT, reviewer_id=_REV_D, reason='Parent rollout spoofed agent_type via invocation_call_id without native_log')
		p_ok, c_ok = self.__write_codex_logs('ok', _REV_C, prep['package'], agent_type='arch-auditor')
		ok_proof = {**base, 'reviewer_id': _REV_C, 'parent_log': str(p_ok), 'native_log': str(c_ok)}
		res = DispatchAborter(self.root, proof_fn=lambda *_a, **_kw: ok_proof).abort(prep['package'], parent_id=_PARENT, reviewer_id=_REV_C, reason='Genuine ARCH Codex non-verdict')
		self.assertEqual(ReviewPackageState.ABORTED, res['state'])
	# @used-by :mod:`unittest`
	def test_abort_dispatch_blocks_cross_package_and_unknown_surface_replay(self) -> None:
		from Df.Harness.Arch.DispatchAborter import DispatchAborter
		prep_old = self.__prepare_design('Old')
		prep_new = self.__prepare_design('New')
		ReviewStore.mark_package_dispatched(self.root, prep_new['package'], parent_id=_PARENT)
		ag_old_log = self.__ag_log('old', prep_old['package'], 'non-verdict')
		ag_proof = {'surface': 'antigravity-ui', 'agent_name': 'arch-auditor', 'native_log': str(ag_old_log), 'parent_id': _PARENT, 'reviewer_id': _REV_A, 'final_step': 1, 'final_response': 'non-verdict'}
		with self.assertRaisesRegex(ValueError, 'not assigned'):
			DispatchAborter(self.root, proof_fn=lambda *_a, **_kw: ag_proof).abort(prep_new['package'], parent_id=_PARENT, reviewer_id=_REV_A, reason='Cross-package replay on Antigravity')
		codex_proof = {'surface': 'codex-ui', 'agent_name': '/root/arch-auditor', 'review_inputs': [{'package': prep_old['package'], 'package_sha256': prep_old['package_sha256']}], 'parent_id': _PARENT, 'reviewer_id': _REV_B, 'final_response': 'non-verdict'}
		with self.assertRaisesRegex(ValueError, 'not assigned'):
			DispatchAborter(self.root, proof_fn=lambda *_a, **_kw: codex_proof).abort(prep_new['package'], parent_id=_PARENT, reviewer_id=_REV_B, reason='Cross-package replay on Codex')
		with self.assertRaisesRegex(ValueError, 'surface'):
			DispatchAborter(self.root, proof_fn=lambda *_a, **_kw: {'final_response': 'non-verdict'}).abort(prep_new['package'], parent_id=_PARENT, reviewer_id=_REV_C, reason='Missing surface proof')
		self.assertEqual(1, len(ReviewStore.inspect_status(self.root, parent_id=_PARENT, issue_url=_ISSUE)['dispatched_packages']))
	# @used-by :mod:`unittest`
	def test_abort_dispatch_blocks_same_package_consumed_reviewer_replay(self) -> None:
		from Df.Harness.Arch.DispatchAborter import DispatchAborter
		prep = self.__prepare_design('SamePkg')
		ReviewStore.mark_package_dispatched(self.root, prep['package'], parent_id=_PARENT)
		log1 = self.__ag_log('r1', prep['package'], 'no shell tool')
		p1 = {'surface': 'antigravity-ui', 'agent_name': 'arch-auditor', 'native_log': str(log1), 'parent_id': _PARENT, 'reviewer_id': _REV_A, 'final_step': 1, 'final_response': 'no shell tool'}
		res1 = DispatchAborter(self.root, proof_fn=lambda *_a, **_kw: p1).abort(prep['package'], parent_id=_PARENT, reviewer_id=_REV_A, reason='Auditor lacked shell tool')
		self.assertTrue(res1['aborted'])
		self.assertTrue(ReviewStore.mark_package_dispatched(self.root, prep['package'], parent_id=_PARENT)['allowed'])
		with self.assertRaisesRegex(ValueError, 'already consumed'):
			DispatchAborter(self.root, proof_fn=lambda *_a, **_kw: p1).abort(prep['package'], parent_id=_PARENT, reviewer_id=_REV_A, reason='Replay aborted reviewer UUID')
		v_raw = json.dumps(self.__valid_verdict(prep['package'], prep['package_sha256'], result='needs_changes')).encode('utf-8')
		ReviewStore(self.root, auth_fn=lambda *_a, **_kw: {'final_response_sha256': hashlib.sha256(v_raw).hexdigest(), 'proof': 'ok'}).record_review(v_raw, parent_id=_PARENT, reviewer_id=_REV_B)
		prep2 = self.__prepare_design('SamePkg2')
		ReviewStore.mark_package_dispatched(self.root, prep2['package'], parent_id=_PARENT)
		log2 = self.__ag_log('r2', prep2['package'], 'bad')
		p2 = {'surface': 'antigravity-ui', 'agent_name': 'arch-auditor', 'native_log': str(log2), 'parent_id': _PARENT, 'reviewer_id': _REV_B, 'final_step': 1, 'final_response': 'bad'}
		with self.assertRaisesRegex(ValueError, 'already consumed'):
			DispatchAborter(self.root, proof_fn=lambda *_a, **_kw: p2).abort(prep2['package'], parent_id=_PARENT, reviewer_id=_REV_B, reason='Replay recorded reviewer UUID')
	# @used-by :mod:`unittest`
	def test_abort_dispatch_crashed_antigravity_and_codex_fallback_guards(self) -> None:
		from Df.Harness.Arch.DispatchAborter import DispatchAborter
		prep = self.__prepare_design('Crash')
		ReviewStore.mark_package_dispatched(self.root, prep['package'], parent_id=_PARENT)
		with self.assertRaises(RetryableProofError):
			DispatchAborter(self.root, proof_fn=lambda *_a, **_kw: (_ for _ in ()).throw(RetryableProofError('streaming'))).abort(prep['package'], parent_id=_PARENT, reviewer_id=_REV_A, reason='In-flight')
		ag_run = self.__seed_ag_paths(_REV_A, prep['package'], status='RUNNING', nfi=1)
		with patch('Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.resolve_target', return_value=('antigravity', None, 'A6')), patch('Df.Harness.lib.ag_inputs.dfh_antigravity_paths', return_value=ag_run):
			with self.assertRaises(RetryableProofError):
				DispatchAborter(self.root, proof_fn=lambda *_a, **_kw: (_ for _ in ()).throw(ValueError('no final'))).abort(prep['package'], parent_id=_PARENT, reviewer_id=_REV_A, reason='Still running')
		ag_fenced_ok = self.__seed_ag_paths(_REV_B, prep['package'], reply='```json\n' + json.dumps(self.__valid_verdict(prep['package'], prep['package_sha256'], result='needs_changes')) + '\n```')
		with patch('Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.resolve_target', return_value=('antigravity', None, 'A6')), patch('Df.Harness.lib.ag_inputs.dfh_antigravity_paths', return_value=ag_fenced_ok):
			with self.assertRaisesRegex(ValueError, 'arch-record-review'):
				DispatchAborter(self.root, proof_fn=lambda *_a, **_kw: (_ for _ in ()).throw(ValueError('no final'))).abort(prep['package'], parent_id=_PARENT, reviewer_id=_REV_B, reason='Valid fenced verdict exists')
		cx_bad_paths, cx_bad_par, cx_bad_chi = self.__seed_codex_traces(_REV_D, prep['package'], last_event='turn_aborted', task_name='arch-auditor', agent_type='upwork-af')
		with patch('Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.resolve_target', return_value=('codex', None, 'C1')), patch('Df.Harness.lib.codex_trace.dfh_codex_paths', return_value=cx_bad_paths), patch('Df.Harness.lib.codex_trace.dfh_codex_trace', side_effect=lambda _h, cid, **_kw: cx_bad_par if cid == _PARENT else cx_bad_chi):
			with self.assertRaisesRegex(ValueError, 'ARCH role'):
				DispatchAborter(self.root, proof_fn=lambda *_a, **_kw: (_ for _ in ()).throw(ValueError('aborted'))).abort(prep['package'], parent_id=_PARENT, reviewer_id=_REV_D, reason='Non-ARCH Codex agent_type')
		cx_cmp_paths, cx_cmp_par, cx_cmp_chi = self.__seed_codex_traces(_REV_D, prep['package'], last_event='task_started', extra_events=({'type': 'context_compacted'},))
		with patch('Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.resolve_target', return_value=('codex', None, 'C1')), patch('Df.Harness.lib.codex_trace.dfh_codex_paths', return_value=cx_cmp_paths), patch('Df.Harness.lib.codex_trace.dfh_codex_trace', side_effect=lambda _h, cid, **_kw: cx_cmp_par if cid == _PARENT else cx_cmp_chi):
			with self.assertRaises(RetryableProofError):
				DispatchAborter(self.root, proof_fn=lambda *_a, **_kw: (_ for _ in ()).throw(ValueError('still running'))).abort(prep['package'], parent_id=_PARENT, reviewer_id=_REV_D, reason='Compacted mid-turn')
		ev_aa = self.root / 'aa-ev.json'
		ev_aa.write_text(json.dumps({'surface': 'codex-ui'}), encoding='utf-8')
		with patch('agent_tools.metrics.verify_native_proof', return_value={'surface': 'codex-ui', 'parent_id': _PARENT, 'reviewer_id': _REV_D, 'agent_name': '/root/upwork-aa', 'executor_metadata': {'role': 'ARCH'}, 'final_response': 'not json'}):
			with self.assertRaisesRegex(ValueError, 'ARCH role'):
				DispatchAborter(self.root).abort(prep['package'], parent_id=_PARENT, reviewer_id=_REV_D, reason='Non-ARCH Codex native evidence', native_evidence=ev_aa)
		cx_paths, cx_par, cx_chi = self.__seed_codex_traces(_REV_C, prep['package'], last_event='turn_aborted')
		with patch('Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.resolve_target', return_value=(None, None, None)), patch('agent_tools.runtime.platform_name', return_value='codex'), patch('agent_tools.runtime.platform_adapter_name', return_value='codex'), patch('Df.Harness.lib.codex_trace.dfh_codex_paths', return_value=cx_paths), patch('Df.Harness.lib.codex_trace.dfh_codex_trace', side_effect=lambda _h, cid, **_kw: cx_par if cid == _PARENT else cx_chi):
			res = DispatchAborter(self.root, proof_fn=lambda *_a, **_kw: (_ for _ in ()).throw(ValueError('aborted'))).abort(prep['package'], parent_id=_PARENT, reviewer_id=_REV_C, reason='Codex turn aborted')
		self.assertEqual(ReviewPackageState.ABORTED, res['state'])
	# @used-by :mod:`unittest`
	def test_abort_dispatch_refuses_to_discard_valid_needs_changes_verdict(self) -> None:
		from Df.Harness.Arch.DispatchAborter import DispatchAborter
		prep = self.__prepare_design('R1')
		ReviewStore.mark_package_dispatched(self.root, prep['package'], parent_id=_PARENT)
		valid_rej = json.dumps(self.__valid_verdict(prep['package'], prep['package_sha256'], result='needs_changes'))
		log = self.__ag_log('valid', prep['package'], valid_rej)
		proof = {'surface': 'antigravity-ui', 'agent_name': 'arch-auditor', 'native_log': str(log), 'parent_id': _PARENT, 'reviewer_id': _REV_A, 'final_step': 1, 'final_response': valid_rej}
		with self.assertRaisesRegex(ValueError, 'arch-record-review'):
			DispatchAborter(self.root, proof_fn=lambda *_a, **_kw: proof).abort(prep['package'], parent_id=_PARENT, reviewer_id=_REV_A, reason='Trying to discard a real rejection')
		trail_log = self.root / 'trail.jsonl'
		trail_log.write_text('\n'.join((json.dumps(r) for r in ({'step_index': 0, 'type': 'USER_INPUT', 'content': f"Audit {prep['package']}"}, {'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': valid_rej}, {'step_index': 2, 'type': 'PLANNER_RESPONSE', 'content': 'Thanks, noted.'}))) + '\n', encoding='utf-8')
		trail_proof = {'surface': 'antigravity-ui', 'agent_name': 'arch-auditor', 'native_log': str(trail_log), 'parent_id': _PARENT, 'reviewer_id': _REV_B, 'final_step': 2, 'final_response': 'Thanks, noted.'}
		with self.assertRaisesRegex(ValueError, 'arch-record-review'):
			DispatchAborter(self.root, proof_fn=lambda *_a, **_kw: trail_proof).abort(prep['package'], parent_id=_PARENT, reviewer_id=_REV_B, reason='Trailing non-verdict message after real rejection')
		non_arch_proof = {'surface': 'codex-ui', 'agent_name': '/root/upwork-af', 'executor_metadata': {'role': 'ARCH'}, 'review_inputs': [{'package': prep['package'], 'package_sha256': prep['package_sha256']}], 'parent_id': _PARENT, 'reviewer_id': _REV_C, 'final_response': 'not json'}
		with self.assertRaisesRegex(ValueError, 'ARCH role'):
			DispatchAborter(self.root, proof_fn=lambda *_a, **_kw: non_arch_proof).abort(prep['package'], parent_id=_PARENT, reviewer_id=_REV_C, reason='Non-ARCH Codex native proof')
		self.assertEqual(1, len(ReviewStore.inspect_status(self.root, parent_id=_PARENT, issue_url=_ISSUE)['dispatched_packages']))
	# @used-by :mod:`unittest`
	def test_abort_dispatch_trips_circuit_after_max_consecutive_aborts_and_cli_registers_command(self) -> None:
		from Df.Harness.Arch.DispatchAborter import DispatchAborter
		cmds: dict[str, tuple] = {}
		ReviewCli().register(lambda n, _h, _a, fn, **kw: cmds.setdefault(n, (fn, kw)))
		self.assertIn('arch-abort-dispatch', cmds)
		with patch.object(ReviewStore, 'abort_dispatch', return_value={'aborted': True}) as mock_ab:
			import types
			ns = types.SimpleNamespace(project=self.root, package='pkg.json', parent=_PARENT, reviewer=_REV_A, reason='blocked', native_evidence=None, wait_timeout=0.0, platform='antigravity', instance=None)
			self.assertTrue(cmds['arch-abort-dispatch'][0](ns)['aborted'])
			mock_ab.assert_called_once()
		self.assertIsNone(ThrashCircuitState.evaluate_write_thrash({}, _PARENT, 'scripts/a.py', 'a = "\\n"\n', 'a = "\\\\n"\n')[0])
		self.assertIsNotNone(ThrashCircuitState.evaluate_write_thrash({'escape_churn': {ThrashCircuitState.escape_key(_PARENT, 'scripts/a.py'): {'consecutive_escape_edits': ThrashCircuitState.MAX_CONSECUTIVE_ESCAPE_EDITS}}}, _PARENT, 'scripts/a.py', 'a = "\\n"\n', 'a = "\\\\n"\n')[0])
		blocked_reply = json.dumps({'schema_version': 1, 'package': 'x', 'package_sha256': None, 'result': 'needs_changes', 'pattern_checks': []})
		reviewers = (_REV_A, _REV_B, _REV_C, _REV_D)
		for idx in range(ThrashCircuitState.MAX_CONSECUTIVE_ABORTS + 1):
			prep = self.__prepare_design(f'Round {idx}')
			ReviewStore.mark_package_dispatched(self.root, prep['package'], parent_id=_PARENT)
			log = self.__ag_log(f'ab-{idx}', prep['package'], blocked_reply)
			proof = {'surface': 'antigravity-ui', 'agent_name': 'arch-auditor', 'native_log': str(log), 'parent_id': _PARENT, 'reviewer_id': reviewers[idx], 'final_step': 1, 'final_response': blocked_reply}
			res = DispatchAborter(self.root, proof_fn=lambda *_a, **_kw: proof).abort(prep['package'], parent_id=_PARENT, reviewer_id=reviewers[idx], reason='Auditor lacked shell tool to load package')
			self.assertEqual(ReviewPackageState.ABORTED, res['state'])
		self.assertEqual(ThrashCircuitState.TRIPPED_LOCKED, res['circuit_state'])
		with self.assertRaisesRegex(ValueError, 'aborted dispatches'):
			self.__prepare_design('After trip')
	# @used-by :mod:`unittest`
	def test_abort_dispatch_unblocks_thrash_gate_and_reenters_lifecycle(self) -> None:
		from Df.Harness.Arch.DispatchAborter import DispatchAborter
		prep_a = self.__prepare_design('A')
		ReviewStore.mark_package_dispatched(self.root, prep_a['package'], parent_id=_PARENT)
		with self.assertRaisesRegex(ValueError, 'ARCH-THRASH-GATE'):
			self.__prepare_design('B')
		blocked_reply = json.dumps({'schema_version': 1, 'package': prep_a['package'], 'package_sha256': None, 'result': 'needs_changes', 'pattern_checks': []})
		log = self.__ag_log('unblock', prep_a['package'], blocked_reply)
		proof = {'surface': 'antigravity-ui', 'agent_name': 'arch-auditor', 'native_log': str(log), 'parent_id': _PARENT, 'reviewer_id': _REV_A, 'final_step': 1, 'final_response': blocked_reply}
		res = ReviewStore.abort_dispatch(self.root, prep_a['package'], parent_id=_PARENT, reviewer_id=_REV_A, reason='Auditor could not execute arch-review-input', proof_fn=lambda *_a, **_kw: proof)
		self.assertTrue(res['aborted'])
		self.assertEqual(ReviewPackageState.ABORTED, res['state'])
		self.assertEqual([], ReviewStore.inspect_status(self.root, parent_id=_PARENT, issue_url=_ISSUE)['dispatched_packages'])
		reprep = self.__prepare_design('A')
		self.assertEqual(ReviewPackageState.FROZEN, reprep['package_state'])
		self.assertTrue(ReviewStore.mark_package_dispatched(self.root, reprep['package'], parent_id=_PARENT)['allowed'])
		v_raw = json.dumps(self.__valid_verdict(reprep['package'], reprep['package_sha256'])).encode('utf-8')
		rec = ReviewStore(self.root, auth_fn=lambda *_a, **_kw: {'final_response_sha256': hashlib.sha256(v_raw).hexdigest(), 'proof': 'ok'}).record_review(v_raw, parent_id=_PARENT, reviewer_id=_REV_B)
		self.assertEqual('approved', rec['result'])
		self.assertEqual([], ReviewStore.inspect_status(self.root, parent_id=_PARENT, issue_url=_ISSUE)['dispatched_packages'])
	# @used-by :mod:`unittest`
	def test_authenticate_report_diagnoses_fenced_native_response(self) -> None:
		prep = self.__prepare_design('FenceAuth')
		bare = json.dumps(self.__valid_verdict(prep['package'], prep['package_sha256'])).encode('utf-8')
		fenced_native = b'```json\n' + bare + b'\n```'
		ev_path = self.root / 'proof.json'
		ev_path.write_text(json.dumps({'final_response_sha256': hashlib.sha256(fenced_native).hexdigest()}), encoding='utf-8')
		with patch('agent_tools.metrics.verify_native_proof', return_value={'final_response_sha256': hashlib.sha256(fenced_native).hexdigest()}):
			with self.assertRaisesRegex(ValueError, 'Markdown code fence'):
				ReviewStore.authenticate_report(self.root, _PARENT, _REV_A, bare, Path(prep['package']).name, native_evidence=ev_path, wait_timeout=0.0, platform='antigravity', instance=None)
	# @used-by :mod:`unittest`
	def test_record_review_rejects_fenced_json_input_with_clear_error(self) -> None:
		prep = self.__prepare_design('FenceInput')
		bare = json.dumps(self.__valid_verdict(prep['package'], prep['package_sha256']))
		fenced = ('```json\n' + bare + '\n```').encode('utf-8')
		self.assertFalse(ThrashCircuitState.is_escape_extraction_edit('a = 1\n', 'a = 2\n'))
		with self.assertRaisesRegex(ValueError, 'Markdown code fence'):
			ReviewStore(self.root, auth_fn=lambda *_a, **_kw: {}).record_review(fenced, parent_id=_PARENT, reviewer_id=_REV_A)
if '__main__' == __name__:
	unittest.main()