# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Completion.AnswerCheckReceipt import AnswerCheckReceipt
from Df.Harness.Completion.AnswerPreparer import AnswerPreparer
from Df.Harness.lib.completion_commands import dfh_check_answer, dfh_prepare_once
from Df.Harness.lib.completion_core import dfh_hash, dfh_json
import atexit
import hashlib
import importlib
import json
import tempfile
import unittest
# 2027-01-01
# "Pre-warm lazy imports and fsync proxy in T234 and T239 tests":
# https://github.com/dmitry-ai/harness/issues/1609
# 2027-01-01
# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
# https://github.com/dmitry-ai/harness/issues/1612
# 2027-01-02
# "Delete journal_upgrade module, CLI subcommand, and legacy-v1-compatibility doc (Slice A3)":
# https://github.com/dmitry-ai/harness/issues/1705
for _mod in ('Df.Harness.App.AppRegistry', 'Df.Harness.Arch.DesignProxyEvaluator', 'Df.Harness.Arch.ReviewStore', 'Df.Harness.Aspect.AnswerPrepareReceipt', 'Df.Harness.Aspect.AspectCatalog', 'Df.Harness.Aspect.TurnAspectPolicy', 'Df.Harness.Codec.JsonlLineCodec', 'Df.Harness.Command.CommandParser', 'Df.Harness.Completion.CorruptTranscriptFallbackState', 'Df.Harness.Completion.PrimaryDeliverableCheckpoint', 'Df.Harness.Config.LkgConfigHealer', 'Df.Harness.Gate.PlanDeliverableSpecification', 'Df.Harness.Gate.RefusalBannerSpecification', 'Df.Harness.Grounding.HeadingNumberingEvaluator', 'Df.Harness.Grounding.HeadingTreeParser', 'Df.Harness.Grounding.MixedTurnProblemSchema', 'Df.Harness.Grounding.ProblemReportEvaluator', 'Df.Harness.Grounding.ScatterBannerAuditor', 'Df.Harness.Grounding.StandaloneProblemSchema', 'Df.Harness.Perf.TelemetryDigestWriter', 'Df.Harness.Policy.PolicyCompilerService', 'Df.Harness.Tdd.OutcomeParser', 'Df.Harness.lib.blocked_report_ops', 'Df.Harness.lib.completion_checks', 'Df.Harness.lib.completion_record', 'Df.Harness.lib.completion_state', 'Df.Harness.lib.hook_addon_ops', 'Df.Harness.lib.hook_crash_ops', 'Df.Harness.lib.hook_verif_ops', 'Df.Harness.lib.journal_integrity_ops', 'Df.Harness.lib.path_resolve', 'Df.Harness.lib.runtime_context', 'Df.Harness.lib.runtime_instances', 'agent_tools.arch.evaluator', 'agent_tools.causal_checks', 'agent_tools.gates', 'agent_tools.issue_lifecycle', 'agent_tools.response_grounding', 'agent_tools.scope_deferral', 'agent_tools.source_grounding'):
	importlib.import_module(_mod)
importlib.import_module('Df.Harness.Aspect.AspectCatalog').AspectCatalog.default_registry()
importlib.import_module('Df.Harness.Command.CommandParser').CommandParser.parse_all('python scripts/harness.py answer-prepare .')
importlib.import_module('Df.Harness.lib.path_resolve').dfh_load_registry()
importlib.import_module('Df.Harness.lib.runtime_context').dfh_platform_name('antigravity')
importlib.import_module('Df.Harness.Gate.PlanDeliverableSpecification').PlanDeliverableSpecification.evaluate_answer_aspects('# 1. W\n\nOk.', importlib.import_module('Df.Harness.Aspect.AspectCatalog').AspectCatalog.ANSWER_DOC4_ASPECT_IDS)
importlib.import_module('Df.Harness.Grounding.HeadingNumberingEvaluator').HeadingNumberingEvaluator('# 1. W\n\nOk.').evaluate()
_TD = tempfile.TemporaryDirectory()
atexit.register(_TD.cleanup)
_TD_ROOT = Path(_TD.name).resolve()
importlib.import_module('Df.Harness.App.AppRegistry').AppRegistry.merged_registry_for_root(_TD_ROOT)
importlib.import_module('Df.Harness.Gate.PlanDeliverableSpecification').PlanDeliverableSpecification.resolve_answer_policy(root=_TD_ROOT, turns_dir=_TD_ROOT / 'ꘖ/data/turns', turn={'requests': [{'id': 'r1', 'text': 'hi'}]}, native={'platform': 'antigravity'}, turn_state={'aspect_policy': {'policy_sha256': 'pol1'}})
# 2026-12-31
# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
# https://github.com/dmitry-ai/harness/issues/1590
# @used-by pytest
class T239(unittest.TestCase):
	# 2027-01-01
	# "Pre-warm lazy imports and fsync proxy in T234 and T239 tests":
	# https://github.com/dmitry-ai/harness/issues/1609
	# @used-by :meth:`T239.t1()`
	# @used-by :meth:`T239.t10()`
	# @used-by :meth:`T239.t2()`
	# @used-by :meth:`T239.t3()`
	# @used-by :meth:`T239.t4()`
	# @used-by :meth:`T239.t5()`
	# @used-by :meth:`T239.t6()`
	# @used-by :meth:`T239.t7()`
	# @used-by :meth:`T239.t8()`
	# @used-by :meth:`T239.t9()`
	def _patch_fsync(self) -> None:
		for p in (patch('os.fsync'), patch('Df.Harness.Completion.AnswerPreparer.dfh_sync_antigravity_conversation_title', return_value=None)):
			p.start()
			self.addCleanup(p.stop)
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t1(self) -> None:
		# 2027-01-01
		# "Pre-warm lazy imports and fsync proxy in T234 and T239 tests":
		# https://github.com/dmitry-ai/harness/issues/1609
		self._patch_fsync()
		root, ctx, resp = T239._seed('t1')
		rec = AnswerCheckReceipt.build(root, 'k1', resp, ctx)
		self.assertEqual(AnswerCheckReceipt.SCHEMA_VERSION, rec['schema_version'])
		self.assertEqual(64, len(rec['receipt_sha256']))
		for key in ('body_sha256', 'evidence_dir_sig', 'policy_sha256', 'repos_head_map_sha256', 'response_sha256', 'transcript_size_mtime', 'turn_key', 'turn_state_sha256'):
			self.assertIn(key, rec)
		path = AnswerCheckReceipt.persist(root, 'k1', rec)
		self.assertTrue(path.is_file())
		self.assertTrue(AnswerCheckReceipt.verify(root, 'k1', resp, ctx)['valid'])
		path.write_text(json.dumps({**rec, 'receipt_sha256': '0' * 64}), encoding='utf-8')
		self.assertFalse(AnswerCheckReceipt.verify(root, 'k1', resp, ctx)['valid'])
		path.write_text(json.dumps({**rec, 'schema_version': 99}), encoding='utf-8')
		self.assertFalse(AnswerCheckReceipt.verify(root, 'k1', resp, ctx)['valid'])
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t2(self) -> None:
		# 2027-01-01
		# "Pre-warm lazy imports and fsync proxy in T234 and T239 tests":
		# https://github.com/dmitry-ai/harness/issues/1609
		self._patch_fsync()
		root, ctx, resp = T239._seed('t2')
		AnswerCheckReceipt.persist(root, 'k2', AnswerCheckReceipt.build(root, 'k2', resp, ctx))
		self.assertTrue(AnswerCheckReceipt.verify(root, 'k2', resp, ctx)['valid'])
		self.assertFalse(AnswerCheckReceipt.verify(root, 'k2', resp + ' drift', ctx)['valid'])
		self.assertFalse(AnswerCheckReceipt.verify(root, 'k2', resp, {**ctx, 'blocked_report': True})['valid'])
		self.assertFalse(AnswerCheckReceipt.verify(root, 'k2', resp, {**ctx, 'policy_sha256': 'drift'})['valid'])
		(root / 'transcript.jsonl').write_text('{"step":1}\n{"step":2}\n', encoding='utf-8')
		self.assertFalse(AnswerCheckReceipt.verify(root, 'k2', resp, ctx)['valid'])
		AnswerCheckReceipt.persist(root, 'k2', AnswerCheckReceipt.build(root, 'k2', resp, ctx))
		(root / 'ꘖ/data/turns/k2.json').write_text('{"status":"mutated"}', encoding='utf-8')
		self.assertFalse(AnswerCheckReceipt.verify(root, 'k2', resp, ctx)['valid'])
		AnswerCheckReceipt.persist(root, 'k2', AnswerCheckReceipt.build(root, 'k2', resp, ctx))
		(root / '.git/refs/heads/main').write_text('b' * 40 + '\n', encoding='utf-8')
		self.assertFalse(AnswerCheckReceipt.verify(root, 'k2', resp, ctx)['valid'])
		AnswerCheckReceipt.persist(root, 'k2', AnswerCheckReceipt.build(root, 'k2', resp, ctx))
		(root / 'ꘖ/KB/Evidence/new.json').write_text('{"url":"https://example.com"}', encoding='utf-8')
		self.assertFalse(AnswerCheckReceipt.verify(root, 'k2', resp, ctx)['valid'])
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t3(self) -> None:
		# 2027-01-01
		# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
		# https://github.com/dmitry-ai/harness/issues/1612
		self._patch_fsync()
		root, ctx, resp = T239._seed('t3')
		payload = {'aspect_policy': type('P', (), {'policy_sha256': 'pol1'})(), 'blocked_report': False, 'lifecycle_chk': {'repos': {}, 'verified': True, 'violations': []}, 'native': ctx['native'], 'ops': {}, 'response': resp, 'root': root, 'turn': {'requests': []}, 'turn_key': 'k3', 'value': ctx['value']}
		with patch('Df.Harness.lib.completion_commands.CorruptTranscriptFallbackState.load_check_context', return_value=('primary', 'k3', ctx['native'], {'requests': []}, ctx['value'])), patch('Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.collect_check_payload', return_value=payload), patch('agent_tools.gates.run_answer_gates', return_value=(['DOC-4: bad'], {'doc4': False})):
			bad = dfh_check_answer(root, resp)
		self.assertFalse(bad['valid'])
		self.assertFalse(AnswerCheckReceipt.receipt_path(root, 'k3').exists())
		with patch('Df.Harness.lib.completion_commands.CorruptTranscriptFallbackState.load_check_context', return_value=('primary', 'k3', ctx['native'], {'requests': []}, ctx['value'])), patch('Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.collect_check_payload', return_value=payload), patch('agent_tools.gates.run_answer_gates', return_value=([], {'doc4': True})):
			ok = dfh_check_answer(root, resp)
		self.assertTrue(ok['valid'])
		self.assertTrue(AnswerCheckReceipt.receipt_path(root, 'k3').is_file())
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t4(self) -> None:
		# 2027-01-01
		# "Pre-warm lazy imports and fsync proxy in T234 and T239 tests":
		# https://github.com/dmitry-ai/harness/issues/1609
		self._patch_fsync()
		root, ctx, resp = T239._seed('t4')
		AnswerCheckReceipt.persist(root, 'k4', AnswerCheckReceipt.build(root, 'k4', resp, ctx))
		calls = {'if': 0, 'lc': 0, 'src': 0, 'tdd': 0}
		ap = T239._mk_preparer((root, 'k4', ctx, resp), calls)
		with patch('agent_tools.response_grounding.response_source_and_kb_issues', side_effect=lambda *_a, **_k: (calls.__setitem__('src', calls['src'] + 1) or [])), patch('Df.Harness.Perf.TelemetryDigestWriter.TelemetryDigestWriter.record_prepared'), patch('Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.evaluate_unfinished_work', return_value={'verified': True, 'violations': []}):
			out = ap.run()
		self.assertTrue(out['ready'] and 0 == sum(calls.values()))
		ap2 = T239._mk_preparer((root, 'k4', ctx, resp + ' changed'), calls)
		with patch('agent_tools.response_grounding.response_source_and_kb_issues', side_effect=lambda *_a, **_k: (calls.__setitem__('src', calls['src'] + 1) or [])), patch('Df.Harness.Perf.TelemetryDigestWriter.TelemetryDigestWriter.record_prepared'), patch('Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.evaluate_unfinished_work', return_value={'verified': True, 'violations': []}):
			out2 = ap2.run()
		self.assertTrue(out2['ready'] and 1 == calls['src'] and 1 == calls['if'] and 1 == calls['lc'] and 1 == calls['tdd'])
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t5(self) -> None:
		# 2027-01-01
		# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
		# https://github.com/dmitry-ai/harness/issues/1612
		self._patch_fsync()
		root, ctx, resp = T239._seed('t5')
		calls = {'if': 0, 'lc': 0, 'tdd': 0}
		req_sha = dfh_hash(dfh_json([{'id': 'r1', 'text': 'hi'}]))
		mk_spy = lambda k: (lambda *_a, **_k: T239._count(calls, k))
		begin_res = {'code_lifecycle_check': {'repos': {}, 'verified': True, 'violations': []}, 'issue_first_check': mk_spy('if')(), 'journal_required': True, 'native_requests_sha256': req_sha, 'ok': True, 'role': 'primary', 'status': 'open', 'tdd_check': mk_spy('tdd')(), 'turn_key': 'k5'}
		ops = T239._prep_ops(root, 'k5', ctx, {'begin': lambda *_a, **_k: dict(begin_res), 'code_lifecycle_status': mk_spy('lc'), 'issue_first_status': mk_spy('if'), 'tdd_status': mk_spy('tdd')})
		with patch('Df.Harness.lib.completion_commands.CorruptTranscriptFallbackState.resolve_prepare_native', return_value=ctx['native']), patch('Df.Harness.lib.completion_commands.dfh_active_turn', return_value={'aborted': False, 'completed': False, 'owned': True, 'requests': [{'id': 'r1', 'text': 'hi'}], 'turn_id': 't0'}), patch('agent_tools.response_grounding.response_source_and_kb_issues', return_value=[]), patch('Df.Harness.Perf.TelemetryDigestWriter.TelemetryDigestWriter.record_prepared'), patch('Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.evaluate_unfinished_work', return_value={'verified': True, 'violations': []}):
			out = dfh_prepare_once(root, resp, ops=ops)
		self.assertTrue(out['ready'] and 1 == calls['if'] and 1 == calls['tdd'] and 1 == calls['lc'])
	# 2027-01-01
	# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
	# https://github.com/dmitry-ai/harness/issues/1612
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t6(self) -> None:
		self._patch_fsync()
		root, ctx, resp, tx = T239._seed_ag('t6')
		rec = AnswerCheckReceipt.build(root, 'k6', resp, ctx)
		self.assertEqual((tx.stat().st_size, str(tx.resolve())), (rec['checked_byte_offset'], rec['transcript_path']))
		self.assertIn('turn_artifacts', rec['turn_snapshot']['turn'])
		self.assertIn('compaction', rec['turn_snapshot']['turn'])
		AnswerCheckReceipt.persist(root, 'k6', rec)
		ok_js = json.dumps({'read_only': True, 'response_sha256': rec['response_sha256'], 'turn_key': 'k6', 'valid': True})
		tail = [{'content': f'Command exited with code 0.\n{ok_js}', 'step_index': 2, 'type': 'GENERIC'}, {'content': f'[Message] sender=cid1/task-9 content=Task id "cid1/task-9" finished with result:\nCommand exited with code 0.\n{ok_js}', 'step_index': 3, 'type': 'SYSTEM_MESSAGE'}, {'content': 'Context Meter: steps=3', 'step_index': 4, 'type': 'EPHEMERAL_MESSAGE'}, {'step_index': 5, 'tool_calls': [{'args': {'focus': 'prep'}, 'name': 'update_focus'}, {'args': '{"Action":"status","TaskId":"t1"}', 'name': 'manage_task'}, {'args': '{"CommandLine":"python scripts/harness.py answer-prepare ."}', 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}]
		tx.write_bytes(tx.read_bytes() + ('\n'.join((json.dumps(r) for r in tail)) + '\n').encode('utf-8'))
		self.assertTrue(AnswerCheckReceipt.verify(root, 'k6', resp, ctx)['valid'])
	# 2027-01-01
	# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
	# https://github.com/dmitry-ai/harness/issues/1612
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t7(self) -> None:
		self._patch_fsync()
		root, ctx, resp, tx = T239._seed_ag('t7')
		base = tx.read_bytes()
		rec = AnswerCheckReceipt.build(root, 'k7', resp, ctx)
		AnswerCheckReceipt.persist(root, 'k7', rec)
		bad_js = json.dumps({'read_only': True, 'response_sha256': '0' * 64, 'turn_key': 'k7', 'valid': True})
		ok_js = json.dumps({'read_only': True, 'response_sha256': rec['response_sha256'], 'turn_key': 'k7', 'valid': True})
		bad_rows = [{'step_index': 2, 'tool_calls': [{'args': {'Path': 'a.py'}, 'name': 'edit_file'}], 'type': 'PLANNER_RESPONSE'}, {'step_index': 2, 'tool_calls': [{'args': {'CommandLine': 'git status'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'step_index': 2, 'tool_calls': [{'args': {'CommandLine': 'python scripts/harness.py answer-prepare . > out.txt'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'new req', 'step_index': 2, 'type': 'USER_INPUT'}, {'step_index': 2, 'type': 'CHECKPOINT'}, {'content': f'Command exited with code 0.\n{bad_js}', 'step_index': 2, 'type': 'GENERIC'}, {'content': f'[Message] sender=system content=Subagent x has gone idle Task id "bg1" finished with result:\nCommand exited with code 0.\n{ok_js}', 'step_index': 2, 'type': 'SYSTEM_MESSAGE'}]
		for row in bad_rows:
			tx.write_bytes(base + (json.dumps(row) + '\n').encode('utf-8'))
			self.assertFalse(AnswerCheckReceipt.verify(root, 'k7', resp, ctx)['valid'], row)
		tx.write_bytes(base.replace(b'hi', b'NO'))
		self.assertFalse(AnswerCheckReceipt.verify(root, 'k7', resp, ctx)['valid'])
		cx_ctx = {**ctx, 'native': {**ctx['native'], 'platform': 'codex'}}
		tx.write_bytes(base)
		AnswerCheckReceipt.persist(root, 'k7', AnswerCheckReceipt.build(root, 'k7', resp, cx_ctx))
		tx.write_bytes(base + (json.dumps({'content': 'ok', 'step_index': 2, 'type': 'GENERIC'}) + '\n').encode('utf-8'))
		self.assertFalse(AnswerCheckReceipt.verify(root, 'k7', resp, cx_ctx)['valid'])
	# 2027-01-01
	# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
	# https://github.com/dmitry-ai/harness/issues/1612
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t8(self) -> None:
		self._patch_fsync()
		root, ctx, resp, tx = T239._seed_ag('t8')
		rec = AnswerCheckReceipt.build(root, 'k8', resp, ctx)
		AnswerCheckReceipt.persist(root, 'k8', rec)
		ok_js = json.dumps({'read_only': True, 'response_sha256': rec['response_sha256'], 'turn_key': 'k8', 'valid': True})
		tail = [{'content': f'Command exited with code 0.\n{ok_js}', 'step_index': 2, 'type': 'GENERIC'}, {'step_index': 3, 'tool_calls': [{'args': {'CommandLine': 'python scripts/harness.py answer-prepare .'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}]
		tx.write_bytes(tx.read_bytes() + ('\n'.join((json.dumps(r) for r in tail)) + '\n').encode('utf-8'))
		ops = {k: v for k, v in T239._prep_ops(root, 'k8', ctx, {}).items() if k not in ('native', 'state')}
		with patch('Df.Harness.lib.completion_commands.dfh_begin', side_effect=AssertionError('must not begin')), patch('Df.Harness.lib.completion_state.dfh_native_scan', side_effect=AssertionError('must not rescan')), patch('Df.Harness.Perf.TelemetryDigestWriter.TelemetryDigestWriter.record_prepared'), patch('Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.evaluate_unfinished_work', return_value={'verified': True, 'violations': []}):
			out = dfh_prepare_once(root, resp, 'cid1', expected_turn_key='k8', platform='antigravity', ops=ops)
		self.assertTrue(out['ready'] and 'prepared' == out['status'])
	# 2027-01-01
	# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
	# https://github.com/dmitry-ai/harness/issues/1612
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t9(self) -> None:
		self._patch_fsync()
		root, ctx, resp, tx = T239._seed_ag('t9')
		AnswerCheckReceipt.persist(root, 'k9', AnswerCheckReceipt.build(root, 'k9', resp, ctx))
		ops = {k: v for k, v in T239._prep_ops(root, 'k9', ctx, {}).items() if k not in ('native', 'state')}
		orig_rec = ops['record']
		# @used-by :meth:`T239.t9()`
		def _inject_user(*a, **kw):
			tx.write_bytes(tx.read_bytes() + (json.dumps({'content': 'interrupt', 'step_index': 9, 'type': 'USER_INPUT'}) + '\n').encode('utf-8'))
			return orig_rec(*a, **kw)
		ops['record'] = _inject_user
		with patch('Df.Harness.lib.completion_commands.dfh_begin', side_effect=AssertionError('must not begin')), patch('Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.evaluate_unfinished_work', return_value={'verified': True, 'violations': []}):
			with self.assertRaisesRegex(ValueError, 'changed during preparation'):
				dfh_prepare_once(root, resp, 'cid1', expected_turn_key='k9', platform='antigravity', ops=ops)
	# 2027-01-01
	# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
	# https://github.com/dmitry-ai/harness/issues/1612
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t10(self) -> None:
		self._patch_fsync()
		root, ctx, resp, _tx = T239._seed_ag('t10')
		base_val = dict(ctx['value'])
		cfg = {'backend': None, 'blocked_report': False, 'build_result': lambda *_a, **_k: {}, 'conversation': 'cid1', 'expected_turn_key': 'k10', 'journal_directory': None, 'platform': 'antigravity', 'response_path': None, 'watch': False, 'watch_dir': None}
		ops = {k: v for k, v in T239._prep_ops(root, 'k10', ctx, {}).items() if k not in ('native', 'state')}
		stale_cases = ({**base_val, 'tdd_check': {'scopes': {}, 'verified': False, 'violations': ['red']}}, {**base_val, 'requests': []}, {**base_val, 'status': 'preparation_unverified'}, {**base_val, 'aspect_policy': {'pending_retry': True, 'policy_sha256': 'pol1'}}, {k: v for k, v in base_val.items() if 'journal_baseline' != k})
		for mut in stale_cases:
			(root / 'ꘖ/data/turns/k10.json').write_text(json.dumps(mut), encoding='utf-8')
			AnswerCheckReceipt.persist(root, 'k10', AnswerCheckReceipt.build(root, 'k10', resp, {**ctx, 'value': mut}))
			self.assertIsNone(AnswerCheckReceipt.try_fast_prepare(root, resp, cfg, ops))
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`T239._mk_preparer()`
	# @used-by :meth:`T239.t5()`
	@staticmethod
	def _count(calls: dict[str, int], key: str) -> dict:
		calls[key] += 1
		return {'repos': {}, 'scopes': {}, 'verified': True, 'violations': []}
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`T239.t4()`
	@staticmethod
	def _mk_preparer(spec: tuple[Path, str, dict, str], calls: dict[str, int]) -> AnswerPreparer:
		root, tk, ctx, resp = spec
		res = {'journal_required': True, 'ok': True, 'role': 'primary', 'status': 'open', 'turn_key': tk}
		ops = T239._prep_ops(root, tk, ctx, {'code_lifecycle_status': lambda *_a, **_k: T239._count(calls, 'lc'), 'issue_first_status': lambda *_a, **_k: T239._count(calls, 'if'), 'tdd_status': lambda *_a, **_k: T239._count(calls, 'tdd')})
		return AnswerPreparer(root, resp, res, ctx['native'], {'aborted': False, 'completed': False, 'owned': True, 'requests': [{'id': 'r1', 'text': 'hi'}], 'turn_id': 't0'}, _ops=ops)
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`T239._mk_preparer()`
	# @used-by :meth:`T239.t10()`
	# @used-by :meth:`T239.t5()`
	# @used-by :meth:`T239.t8()`
	# @used-by :meth:`T239.t9()`
	@staticmethod
	def _prep_ops(root: Path, tk: str, ctx: dict, extra: dict) -> dict:
		rf = root / 'ꙮ/≺/1–20/1.md'
		rf.parent.mkdir(parents=True, exist_ok=True)
		# @used-by :meth:`T239._prep_ops()`
		def _rec(*args, **_kw):
			resp = args[3]
			rf.parent.mkdir(parents=True, exist_ok=True)
			rf.write_text(resp, encoding='utf-8')
			sha = hashlib.sha256(resp.encode('utf-8')).hexdigest()
			return ({'body_sha256': sha, 'response_file': str(rf), 'response_sha256': sha}, {'verified': True})
		return {'folder': lambda _r: root / 'ꘖ/data/turns', 'key': lambda *_a: tk, 'lang_issues': lambda *_a: [], 'locked': lambda _p: nullcontext(), 'native': lambda *_a, **_k: {**ctx['native'], 'turns': [{'aborted': False, 'completed': False, 'owned': True, 'requests': [{'id': 'r1', 'text': 'hi'}], 'turn_id': 't0'}]}, 'persist': lambda *_a: None, 'platform_name': lambda p: str(p or 'antigravity'), 'record': _rec, 'state': lambda *_a, **_k: (root / f'ꘖ/data/turns/{tk}.json', dict(ctx['value'])), 'sync_title': lambda *_a, **_k: None, **extra}
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	# @used-by :meth:`T239._seed_ag()`
	# @used-by :meth:`T239.t1()`
	# @used-by :meth:`T239.t2()`
	# @used-by :meth:`T239.t3()`
	# @used-by :meth:`T239.t4()`
	# @used-by :meth:`T239.t5()`
	@staticmethod
	def _seed(name: str) -> tuple[Path, dict, str]:
		root = _TD_ROOT / name
		for d in (root / '.git/refs/heads', root / 'ꘖ/data/turns', root / 'ꘖ/KB/Evidence'):
			d.mkdir(parents=True, exist_ok=True)
		(root / '.git/HEAD').write_text('ref: refs/heads/main\n', encoding='utf-8')
		(root / '.git/refs/heads/main').write_text('a' * 40 + '\n', encoding='utf-8')
		(root / 'transcript.jsonl').write_text('{"step":1}\n', encoding='utf-8')
		(root / 'ꘖ/KB/Evidence/e1.json').write_text('{"url":"https://example.org"}', encoding='utf-8')
		tk = f'k{name[1:]}'
		val = {'aspect_policy': {'policy_sha256': 'pol1'}, 'compaction_check': {'occurred': False, 'verified': True}, 'conversation_id': 'cid1', 'delegation_check': {'verified': True}, 'exec5_check': {'verified': True}, 'http_fetch_check': {'verified': True}, 'journal': str(root / 'ꙮ'), 'key': tk, 'prepared': None, 'status': 'open'}
		(root / f'ꘖ/data/turns/{tk}.json').write_text(json.dumps(val), encoding='utf-8')
		return (root, {'blocked_report': False, 'native': {'active_turn_id': 't0', 'conversation_id': 'cid1', 'native_backend': 'transcript', 'platform': 'antigravity', 'primary': True, 'transcript_path': str(root / 'transcript.jsonl')}, 'policy_sha256': 'pol1', 'value': val}, '# 1. Done\n\nAll checks passed.')
	# 2027-01-01
	# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
	# https://github.com/dmitry-ai/harness/issues/1612
	# @used-by :meth:`T239.t10()`
	# @used-by :meth:`T239.t6()`
	# @used-by :meth:`T239.t7()`
	# @used-by :meth:`T239.t8()`
	# @used-by :meth:`T239.t9()`
	@staticmethod
	def _seed_ag(name: str) -> tuple[Path, dict, str, Path]:
		root, ctx, resp = T239._seed(name)
		tx = root / 'transcript_full.jsonl'
		tx.write_bytes((json.dumps({'content': 'hi', 'created_at': '2027-01-01T00:00:00Z', 'step_index': 0, 'type': 'USER_INPUT'}) + '\n' + json.dumps({'step_index': 1, 'tool_calls': [{'args': {'CommandLine': 'python scripts/harness.py answer-check .'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}) + '\n').encode('utf-8'))
		reqs = [{'id': 'r1', 'text': 'hi'}]
		val = {**ctx['value'], 'applicable_rules': {}, 'budget_check': {'verified': True}, 'code_lifecycle_check': {'repos': {}, 'verified': True, 'violations': []}, 'git_optional_locks_env': '0', 'issue_first_check': {'repos': {}, 'verified': True, 'violations': []}, 'journal_baseline': {'count': 0}, 'journal_required': True, 'native_backend': str(root), 'native_turn_id': 't0', 'platform': 'antigravity', 'project_root': str(root), 'requests': reqs, 'required_completion': ['answer-prepare'], 'role': 'primary', 'tdd_check': {'scopes': {}, 'verified': True, 'violations': []}}
		(root / f'ꘖ/data/turns/{val["key"]}.json').write_text(json.dumps(val), encoding='utf-8')
		nat = {'active_turn_id': 't0', 'conversation_id': 'cid1', 'native_backend': str(root), 'platform': 'antigravity', 'primary': True, 'source_file': str(tx)}
		turn = {'aborted': False, 'compaction': {'occurred': False, 'pre_checkpoint_records': []}, 'completed': False, 'completion_step': None, 'conversation_id': 'cid1', 'effort': 'high', 'final_step': None, 'issue_actions': [], 'model': 'gemini-4-carbon', 'owned': True, 'request_timestamp': '2027-01-01T00:00:00Z', 'requests': reqs, 'response_timestamp': None, 'start_step': 0, 'touched_files': [], 'turn_artifacts': [], 'turn_id': 't0', 'turn_index': 1}
		return (root, {**ctx, 'native': nat, 'turn': turn, 'value': val}, resp, tx)