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
for _mod in ('Df.Harness.Aspect.AnswerPrepareReceipt', 'Df.Harness.Aspect.AspectCatalog', 'Df.Harness.Gate.PlanDeliverableSpecification', 'Df.Harness.Gate.RefusalBannerSpecification', 'Df.Harness.Grounding.HeadingNumberingEvaluator', 'Df.Harness.Grounding.ProblemReportEvaluator', 'Df.Harness.Grounding.ScatterBannerAuditor', 'Df.Harness.Perf.TelemetryDigestWriter', 'Df.Harness.lib.blocked_report_ops', 'Df.Harness.lib.hook_addon_ops', 'Df.Harness.lib.hook_crash_ops', 'Df.Harness.lib.hook_verif_ops', 'Df.Harness.lib.path_resolve', 'agent_tools.arch.evaluator', 'agent_tools.causal_checks', 'agent_tools.gates', 'agent_tools.response_grounding', 'agent_tools.scope_deferral', 'agent_tools.source_grounding'):
	importlib.import_module(_mod)
importlib.import_module('Df.Harness.lib.path_resolve').dfh_load_registry()
importlib.import_module('Df.Harness.Gate.PlanDeliverableSpecification').PlanDeliverableSpecification.evaluate_answer_aspects('# 1. W\n\nOk.', importlib.import_module('Df.Harness.Aspect.AspectCatalog').AspectCatalog.ANSWER_DOC4_ASPECT_IDS)
importlib.import_module('Df.Harness.Grounding.HeadingNumberingEvaluator').HeadingNumberingEvaluator('# 1. W\n\nOk.').evaluate()
_TD = tempfile.TemporaryDirectory()
atexit.register(_TD.cleanup)
_TD_ROOT = Path(_TD.name).resolve()
# 2026-12-31
# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
# https://github.com/dmitry-ai/harness/issues/1590
# @used-by pytest
class T239(unittest.TestCase):
	# 2027-01-01
	# "Pre-warm lazy imports and fsync proxy in T234 and T239 tests":
	# https://github.com/dmitry-ai/harness/issues/1609
	# @used-by :meth:`T239.t1()`
	# @used-by :meth:`T239.t2()`
	# @used-by :meth:`T239.t4()`
	def _patch_fsync(self) -> None:
		p = patch('os.fsync')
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
		root, ctx, resp = T239._seed('t5')
		calls = {'if': 0, 'lc': 0, 'tdd': 0}
		req_sha = dfh_hash(dfh_json([{'id': 'r1', 'text': 'hi'}]))
		mk_spy = lambda k: (lambda *_a, **_k: T239._count(calls, k))
		begin_res = {'code_lifecycle_check': {'repos': {}, 'verified': True, 'violations': []}, 'issue_first_check': mk_spy('if')(), 'journal_required': True, 'native_requests_sha256': req_sha, 'ok': True, 'role': 'primary', 'status': 'open', 'tdd_check': mk_spy('tdd')(), 'turn_key': 'k5'}
		ops = T239._prep_ops(root, 'k5', ctx, {'begin': lambda *_a, **_k: dict(begin_res), 'code_lifecycle_status': mk_spy('lc'), 'issue_first_status': mk_spy('if'), 'tdd_status': mk_spy('tdd')})
		with patch('Df.Harness.lib.completion_commands.CorruptTranscriptFallbackState.resolve_prepare_native', return_value=ctx['native']), patch('Df.Harness.lib.completion_commands.dfh_active_turn', return_value={'aborted': False, 'completed': False, 'owned': True, 'requests': [{'id': 'r1', 'text': 'hi'}], 'turn_id': 't0'}), patch('agent_tools.response_grounding.response_source_and_kb_issues', return_value=[]), patch('Df.Harness.Perf.TelemetryDigestWriter.TelemetryDigestWriter.record_prepared'), patch('Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.evaluate_unfinished_work', return_value={'verified': True, 'violations': []}):
			out = dfh_prepare_once(root, resp, ops=ops)
		self.assertTrue(out['ready'] and 1 == calls['if'] and 1 == calls['tdd'] and 1 == calls['lc'])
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
	# @used-by :meth:`T239.t5()`
	@staticmethod
	def _prep_ops(root: Path, tk: str, ctx: dict, extra: dict) -> dict:
		rf = root / 'ꙮ/≺/1–20/1.md'
		rf.parent.mkdir(parents=True, exist_ok=True)
		# @used-by :meth:`T239._prep_ops()`
		def _rec(*args, **_kw):
			resp = args[3]
			rf.write_text(resp, encoding='utf-8')
			sha = hashlib.sha256(resp.encode('utf-8')).hexdigest()
			return ({'body_sha256': sha, 'response_file': str(rf), 'response_sha256': sha}, {'verified': True})
		return {'folder': lambda _r: root / 'ꘖ/data/turns', 'key': lambda *_a: tk, 'lang_issues': lambda *_a: [], 'locked': lambda _p: nullcontext(), 'native': lambda *_a, **_k: {**ctx['native'], 'turns': [{'aborted': False, 'completed': False, 'owned': True, 'requests': [{'id': 'r1', 'text': 'hi'}], 'turn_id': 't0'}]}, 'persist': lambda *_a: None, 'record': _rec, 'state': lambda *_a, **_k: (root / f'ꘖ/data/turns/{tk}.json', dict(ctx['value'])), 'sync_title': lambda *_a, **_k: None, **extra}
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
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