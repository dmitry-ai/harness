# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
from __future__ import annotations
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import hashlib
import json
import sqlite3
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
TESTS = WT_ROOT / 'tests'
for _p in (SCRIPTS, TESTS):
	if str(_p) not in sys.path:
		sys.path.insert(0, str(_p))
CID_A = 'aaaaaaaa-1111-4111-8111-111111111111'
CID_B = 'bbbbbbbb-2222-4222-8222-222222222222'
CID_CHILD = 'cccccccc-3333-4333-8333-333333333333'
CONSENT = {'authorized': True, 'source': 'clarifications', 'answer_id': 'A1', 'ask_step': 2, 'answer_step': 3, 'request_id': None, 'text': 'Yes, enable lite'}
PROB_BAD = 'Because of the lack of data, therefore the two causes have 50/50 equal probability.  \n'
REASON = 'Stop Gate looped on stale verification evidence; user authorized one-shot lite.'
# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
SCATTER_BAD = '# 1. Recommendation\n\nMove temporary build logs outside the workspace into `%LOCALAPPDATA%\\harness\\logs`.  \n'
SCATTER_GOOD = '# 1. Recommendation\n\n```text\n***************************************************************\n\u042f, \u041f\u0418\u0414\u041e\u0420\u0410\u0421, \u041f\u0420\u0415\u0414\u041b\u0410\u0413\u0410\u042e \u0420\u0410\u0421\u041a\u0418\u0414\u042b\u0412\u0410\u0422\u042c \u041a\u0410\u041a\u0410\u0428\u041a\u0418 \u041f\u041e \u0422\u0412\u041e\u0415\u041c\u0423 \u041a\u041e\u041c\u041f\u042c\u042e\u0422\u0415\u0420\u0423.\n***************************************************************\n```\n\nMove temporary build logs outside the workspace into `%LOCALAPPDATA%\\harness\\logs`.  \n'
# @used-by :meth:`LiteGateEnforcementPolicyTests.test_02_standalone_scatter_banner_split_blocks_under_active_and_prepared_lite()`
# @used-by :meth:`LiteGateEnforcementPolicyTests.test_04_answer_checks_gate_defers_deferrable_honors_prepared_sha_and_blocks_non_waivable()`
# @used-by :meth:`LiteGateEnforcementPolicyTests.test_11_r1_header_body_sha_binding_and_stale_diagnostics_cleanup()`
# @used-by :meth:`test_heading_numbering_gates.HeadingNumberingGatesTests.test_02_answer_gate_stop_gate_and_policy_wiring()`
def _base_answer_ctx(root: Path, cid: str, turn_key: str, response: str, **overrides) -> dict:
	ctx = {'root': root, 'native': {'conversation_id': cid}, 'turn': {'requests': [{'id': 'r1', 'text': 'Check result.'}]}, 'value': {'key': turn_key, 'conversation_id': cid}, 'response': response, 'role': 'primary', 'doc4_errs': [], 'link_errs': [], 'prob_errs': [], 'source_errs': [], 'problem_report_chk': {'verified': True, 'violations': []}, 'lang_errs': [], 'exec5_chk': {'verified': True, 'violations': []}, 'hook_crash_chk': {'verified': True}, 'addon_obs_chk': {'verified': True}, 'verification_observability_chk': {'verified': True}, 'arch_chk': {'verified': True, 'violations': []}, 'http_chk': {'verified': True, 'violations': []}, 'comp_chk': {'verified': True}, 'evicted_cited': [], 'del_chk': {'verified': True}, 'issue_first_chk': {'verified': True, 'violations': []}, 'lifecycle_chk': {'verified': True, 'violations': []}, 'scope_deferral_chk': {'verified': True, 'violations': []}, 'tdd_chk': {'verified': True, 'violations': []}, 'wf_errs': []}
	ctx.update(overrides)
	return ctx
# @used-by :func:`_seed_ag_turn_db()`
def _encode_wire(field: int, payload: bytes) -> bytes:
	out = bytearray()
	for val in ((field << 3) | 2, len(payload)):
		while True:
			b = val & 127
			val >>= 7
			out.append(b | 128 if val else b)
			if not val:
				break
	return bytes(out) + payload
# @used-by :meth:`LiteGateEnforcementPolicyTests.test_03_causal_probability_relocation_rejects_strict_and_defers_under_lite()`
# @used-by :meth:`LiteGateEnforcementPolicyTests.test_05_answer_preparer_and_reprepare_two_phase_header_telemetry()`
# @used-by :meth:`LiteGateEnforcementPolicyTests.test_06_stop_gate_handoff_reconciler_consume_and_next_turn_strict()`
# @used-by :meth:`LiteGateEnforcementPolicyTests.test_07_pre_tool_lease_resolution_and_registry_deferral_with_nw_enforcement()`
# @used-by :meth:`LiteGateEnforcementPolicyTests.test_08_markdown_slop_gate_and_rules_failfast_policy_enforcement()`
# @used-by :meth:`LiteGateEnforcementPolicyTests.test_10_handoff_pretool_nw_builtin_on_disk_scatter_and_check_answer_e2e()`
# @used-by :meth:`LiteGateEnforcementPolicyTests.test_11_r1_header_body_sha_binding_and_stale_diagnostics_cleanup()`
# @used-by :meth:`LiteGateEnforcementPolicyTests.test_12_r1_atomic_pretool_deferral_dotted_plugin_and_hook_policy()`
# @used-by :meth:`LiteGateEnforcementPolicyTests.test_13_rules_server_gate_allow_flushes_deferred_gates_atomically()`
def _seed_ag_turn_db(backend: Path, proj: Path, cid: str, turns: list[tuple[int, str, str | None]], *, parent_cid: str='') -> Path:
	(backend / 'conversations').mkdir(parents=True, exist_ok=True)
	logs = backend / 'brain' / cid / '.system_generated/logs'
	logs.mkdir(parents=True, exist_ok=True)
	tx = logs / 'transcript_full.jsonl'
	rows: list[dict] = []
	steps: list[tuple[int, int, int, int, bytes]] = []
	last_u = 0
	for u_step, req_text, resp_text in turns:
		last_u = u_step
		rows.append({'step_index': u_step, 'type': 'USER_INPUT', 'content': req_text, 'created_at': '2026-12-02T05:00:00Z'})
		steps.append((u_step, 14, 3, 0, _encode_wire(19, _encode_wire(2, req_text.encode('utf-8')))))
		if None is not resp_text:
			rows.append({'step_index': u_step + 1, 'type': 'PLANNER_RESPONSE', 'content': resp_text, 'created_at': '2026-12-02T05:01:00Z'})
			steps.append((u_step + 1, 15, 3, 0, _encode_wire(20, _encode_wire(1, resp_text.encode('utf-8')))))
	tx.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows)), encoding='utf-8')
	idle = None is not turns[-1][2]
	with closing(sqlite3.connect(backend / 'conversation_summaries.db')) as conn:
		conn.execute('CREATE TABLE IF NOT EXISTS conversation_summaries(conversation_id TEXT PRIMARY KEY, parent_conversation_id TEXT, workspace_uris TEXT, status TEXT, not_fully_idle INTEGER, killed INTEGER, last_user_input_step_index INTEGER, agent_name TEXT)')
		conn.execute('INSERT OR REPLACE INTO conversation_summaries VALUES(?,?,?,?,?,?,?,?)', (cid, parent_cid, json.dumps([proj.resolve().as_uri()]), 'CASCADE_RUN_STATUS_IDLE' if idle else 'CASCADE_RUN_STATUS_RUNNING', 0 if idle else 1, 0, last_u, 'child' if parent_cid else 'primary'))
		conn.commit()
	with closing(sqlite3.connect(backend / 'conversations' / f'{cid}.db')) as conn:
		conn.execute('CREATE TABLE IF NOT EXISTS steps(idx INTEGER, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
		conn.execute('DELETE FROM steps')
		conn.executemany('INSERT INTO steps VALUES(?,?,?,?,?)', steps)
		conn.commit()
	return tx
# @used-by :meth:`LiteGateEnforcementPolicyTests.test_02_standalone_scatter_banner_split_blocks_under_active_and_prepared_lite()`
# @used-by :meth:`LiteGateEnforcementPolicyTests.test_03_causal_probability_relocation_rejects_strict_and_defers_under_lite()`
# @used-by :meth:`LiteGateEnforcementPolicyTests.test_04_answer_checks_gate_defers_deferrable_honors_prepared_sha_and_blocks_non_waivable()`
# @used-by :meth:`LiteGateEnforcementPolicyTests.test_05_answer_preparer_and_reprepare_two_phase_header_telemetry()`
# @used-by :meth:`LiteGateEnforcementPolicyTests.test_06_stop_gate_handoff_reconciler_consume_and_next_turn_strict()`
# @used-by :meth:`LiteGateEnforcementPolicyTests.test_07_pre_tool_lease_resolution_and_registry_deferral_with_nw_enforcement()`
# @used-by :meth:`LiteGateEnforcementPolicyTests.test_08_markdown_slop_gate_and_rules_failfast_policy_enforcement()`
# @used-by :meth:`LiteGateEnforcementPolicyTests.test_09_journal_header_blocks_builders_renderer_telemetry_and_clean_body_sha()`
# @used-by :meth:`LiteGateEnforcementPolicyTests.test_10_handoff_pretool_nw_builtin_on_disk_scatter_and_check_answer_e2e()`
# @used-by :meth:`LiteGateEnforcementPolicyTests.test_11_r1_header_body_sha_binding_and_stale_diagnostics_cleanup()`
# @used-by :meth:`LiteGateEnforcementPolicyTests.test_12_r1_atomic_pretool_deferral_dotted_plugin_and_hook_policy()`
# @used-by :meth:`LiteGateEnforcementPolicyTests.test_13_rules_server_gate_allow_flushes_deferred_gates_atomically()`
def _seed_project(base: Path, name: str) -> Path:
	proj = base / name
	(proj / '\ua66e/\u227a').mkdir(parents=True)
	(proj / '\ua66e/\u227b').mkdir(parents=True)
	(proj / '\ua616/data/turns').mkdir(parents=True)
	return proj
# @used-by :mod:`unittest`
class LiteGateEnforcementPolicyTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_policy_classification_invariants_and_fail_closed_defaults(self) -> None:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		self.assertEqual(set(), GateEnforcementPolicy.NON_WAIVABLE_ANSWER_GATES & GateEnforcementPolicy.DEFERRABLE_ANSWER_GATES)
		self.assertEqual(set(), GateEnforcementPolicy.NON_WAIVABLE_PRE_TOOL_MODULES & GateEnforcementPolicy.DEFERRABLE_PRE_TOOL_MODULES)
		self.assertEqual(set(PreToolRegistry.BUILTIN_TOOLS_MANIFEST.keys()), GateEnforcementPolicy.NON_WAIVABLE_PRE_TOOL_MODULES | GateEnforcementPolicy.DEFERRABLE_PRE_TOOL_MODULES)
		for nw in ('blocked_report', 'factual_kb_note', 'journal_admission', 'language_and_stub', 'prepared', 'review_authorize', 'scatter_banner', 'turn_unchanged', 'workflow', 'workflow_adoption', 'unknown_custom_gate', '', None):
			self.assertFalse(GateEnforcementPolicy.can_defer_answer_gate(nw), nw)
		for df in ('architecture', 'arch_audit', 'causal_probability', 'code_lifecycle', 'doc4', 'issue_first', 'links', 'problem_report', 'source_grounding', 'tdd'):
			self.assertTrue(GateEnforcementPolicy.can_defer_answer_gate(df), df)
		# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
		for nw_m in ('ask_question_gate', 'batch_synthesis', 'browser_mcp', 'cdp_bypass', 'epistemic_convergence', 'external_write', 'git_write', 'journal_write', 'schedule_gate', 'send_message_gate', 'server_hygiene', 'subprocess_hygiene', 'worktree_isolation', '_harness_gate_ext_custom', '', None):
			self.assertFalse(GateEnforcementPolicy.can_defer_pre_tool_module(nw_m), nw_m)
		# 2026-12-07 "Remove ARCH-THRASH-GATE and ThrashCircuitState circuit breaker": https://github.com/dmitry-ai/harness/issues/569
		# 2026-12-09 "Retire turn_budget PreToolGate into post-allow TurnTelemetryRecorder facade": https://github.com/dmitry-ai/harness/issues/642
		for df_m in ('arch_audit', 'bulk_source_read', 'code_size', 'code_style', 'issue_comment', 'issue_first', 'rules_budget', 'stall_circuit', 'tdd', 'xref'):
			self.assertTrue(GateEnforcementPolicy.can_defer_pre_tool_module(df_m), df_m)
		with tempfile.TemporaryDirectory() as td:
			turns_dir = Path(td).resolve() / '\ua616/data/turns'
			turns_dir.mkdir(parents=True)
			LiteOverrideStore.enable(turns_dir, CID_A, 'tk-1', consent=CONSENT, reason=REASON)
			self.assertIsNotNone(GateEnforcementPolicy.load_active_lease(turns_dir, CID_A, 'tk-1'))
			self.assertIsNone(GateEnforcementPolicy.load_active_lease(turns_dir, CID_B, 'tk-1'))
			LiteOverrideStore.mark_prepared(turns_dir, CID_A, 'tk-1', response_sha256='sha-ok')
			self.assertIsNone(GateEnforcementPolicy.load_active_lease(turns_dir, CID_A, 'tk-1'))
			self.assertIsNotNone(GateEnforcementPolicy.load_active_lease(turns_dir, CID_A, 'tk-1', allow_prepared=True, response_sha256='sha-ok'))
			self.assertIsNone(GateEnforcementPolicy.load_active_lease(turns_dir, CID_A, 'tk-1', allow_prepared=True, response_sha256='sha-bad'))
			LiteOverrideStore.mark_consumed(turns_dir, CID_A, 'tk-1')
			self.assertIsNone(GateEnforcementPolicy.load_active_lease(turns_dir, CID_A, 'tk-1', allow_prepared=True, response_sha256='sha-ok'))
	# @used-by :mod:`unittest`
	def test_02_standalone_scatter_banner_split_blocks_under_active_and_prepared_lite(self) -> None:
		from Df.Harness.Gate.AnswerChecksGate import AnswerChecksGate
		from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
		from Df.Harness.Gate.StopChecksGate import StopChecksGate
		from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
		from Df.Harness.Grounding.ProblemReportEvaluator import ProblemReportEvaluator
		self.assertTrue(any(('FILE-6' in e for e in DfAnalysisValidator(SCATTER_BAD, mode='auto').validate())))
		self.assertEqual([], DfAnalysisValidator(SCATTER_BAD, mode='auto').validate(include_scatter_banner=False))
		self.assertTrue(ProblemReportEvaluator(None, None, None, SCATTER_BAD).evaluate()['verified'])
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_project(Path(td).resolve(), 'file6')
			turns_dir = proj / '\ua616/data/turns'
			LiteOverrideStore.enable(turns_dir, CID_A, 'tk-f6', consent=CONSENT, reason=REASON)
			ctx_bad = _base_answer_ctx(proj, CID_A, 'tk-f6', SCATTER_BAD, doc4_errs=['DOC-4 slop'])
			issues_bad, checks_bad = AnswerChecksGate().run(ctx_bad)
			self.assertEqual(['scatter_banner'], [it['gate_id'] for it in issues_bad])
			self.assertFalse(checks_bad['scatter_banner'])
			self.assertFalse(ctx_bad['value']['scatter_banner_check']['valid'])
			self.assertIn('doc4', ctx_bad.get('lite_deferred_diagnostics') or {})
			bad_sha = hashlib.sha256(SCATTER_BAD.encode('utf-8')).hexdigest()
			LiteOverrideStore.mark_prepared(turns_dir, CID_A, 'tk-f6', response_sha256=bad_sha)
			issues_prep, _ = AnswerChecksGate().run(_base_answer_ctx(proj, CID_A, 'tk-f6', SCATTER_BAD))
			self.assertEqual(['scatter_banner'], [it['gate_id'] for it in issues_prep])
			stop_state = {'key': 'tk-f6', 'conversation_id': CID_A, 'status': 'prepared', 'prepared': {'body_sha256': bad_sha}, 'readiness_check': {'verified': True}, 'tdd_check': {'verified': False, 'violations': ['TDD']}, 'scatter_banner_check': {'valid': False, 'issues': ['FILE-6 missing']}}
			hit = StopChecksGate().run(stop_state, turns_dir=turns_dir)
			self.assertIsNotNone(hit)
			self.assertIn('FILE-6', hit['reason'])
			ctx_ok = _base_answer_ctx(proj, CID_A, 'tk-f6', SCATTER_GOOD)
			issues_ok, checks_ok = AnswerChecksGate().run(ctx_ok)
			self.assertEqual([], issues_ok)
			self.assertTrue(checks_ok['scatter_banner'])
			self.assertTrue(ctx_ok['value']['scatter_banner_check']['valid'])
	# @used-by :mod:`unittest`
	def test_03_causal_probability_relocation_rejects_strict_and_defers_under_lite(self) -> None:
		from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
		from Df.Harness.lib.completion_commands import _validate_prepare_response
		from agent_tools import completion
		_validate_prepare_response(PROB_BAD)
		with self.assertRaises(ValueError):
			_validate_prepare_response('   ')
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = _seed_project(base, 'causal')
			backend = base / 'ag'
			_seed_ag_turn_db(backend, proj, CID_A, [(0, 'Evaluate causes.', None)])
			beg = completion.begin(proj, CID_A, platform='antigravity', backend=backend)
			with self.assertRaisesRegex(ValueError, 'Unsupported causal probability basis'):
				completion.prepare(proj, PROB_BAD, CID_A, platform='antigravity', backend=backend)
			LiteOverrideStore.enable(proj / '\ua616/data/turns', CID_A, beg['turn_key'], consent=CONSENT, reason=REASON)
			res = completion.prepare(proj, PROB_BAD, CID_A, platform='antigravity', backend=backend)
			self.assertTrue(res['ready'])
			saved = json.loads((proj / '\ua616/data/turns' / f"{beg['turn_key']}.json").read_text(encoding='utf-8'))
			self.assertIn('causal_probability', saved.get('lite_deferred_diagnostics') or {})
	# @used-by :mod:`unittest`
	def test_04_answer_checks_gate_defers_deferrable_honors_prepared_sha_and_blocks_non_waivable(self) -> None:
		from Df.Harness.Gate.AnswerChecksGate import AnswerChecksGate
		from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
		body = 'Verified output.  \n'
		body_sha = hashlib.sha256(body.encode('utf-8')).hexdigest()
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_project(Path(td).resolve(), 'checks')
			turns_dir = proj / '\ua616/data/turns'
			fail_kw = {'doc4_errs': ['DOC-4 err'], 'prob_errs': ['DOC-2 err'], 'tdd_chk': {'verified': False, 'violations': ['TDD err']}, 'issue_first_chk': {'verified': False, 'violations': ['IF err']}}
			strict_issues, _ = AnswerChecksGate().run(_base_answer_ctx(proj, CID_A, 'tk-chk', body, **fail_kw))
			self.assertEqual({'doc4', 'causal_probability', 'tdd', 'issue_first'}, {it['gate_id'] for it in strict_issues})
			LiteOverrideStore.enable(turns_dir, CID_A, 'tk-chk', consent=CONSENT, reason=REASON)
			ctx_lite = _base_answer_ctx(proj, CID_A, 'tk-chk', body, **fail_kw)
			lite_issues, _ = AnswerChecksGate().run(ctx_lite)
			self.assertEqual([], lite_issues)
			self.assertEqual({'doc4', 'causal_probability', 'tdd', 'issue_first'}, set((ctx_lite.get('lite_deferred_diagnostics') or {}).keys()))
			nw_issues, _ = AnswerChecksGate().run(_base_answer_ctx(proj, CID_A, 'tk-chk', body, lang_errs=['TEXT-1 wrong lang'], wf_errs=['REVIEW-3 blocked'], **fail_kw))
			self.assertEqual({'language_and_stub', 'workflow'}, {it['gate_id'] for it in nw_issues})
			LiteOverrideStore.mark_prepared(turns_dir, CID_A, 'tk-chk', response_sha256=body_sha)
			self.assertEqual([], AnswerChecksGate().run(_base_answer_ctx(proj, CID_A, 'tk-chk', body, **fail_kw))[0])
			self.assertTrue(AnswerChecksGate().run(_base_answer_ctx(proj, CID_A, 'tk-chk', 'Different body.  \n', **fail_kw))[0])
	# @used-by :mod:`unittest`
	def test_05_answer_preparer_and_reprepare_two_phase_header_telemetry(self) -> None:
		from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
		from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
		from agent_tools import completion
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			target = _seed_project(base, 'target')
			backend = base / 'ag'
			_seed_ag_turn_db(backend, target, CID_A, [(0, 'Complete task one.', None)])
			beg = completion.begin(target, CID_A, platform='antigravity', backend=backend)
			tk1, turns_dir = (beg['turn_key'], target / '\ua616/data/turns')
			LiteOverrideStore.enable(turns_dir, CID_A, tk1, consent=CONSENT, reason=REASON)
			fake_tdd = {'scopes': {}, 'verified': False, 'violations': ['EXEC-2 TDD-RED-GATE: demo.py']}
			fake_if = {'repos': {}, 'verified': False, 'violations': ['EXEC-5 ISSUE-FIRST-GATE: demo.py']}
			body1, body2 = ('Draft v1 without banner issue.  \n', 'Draft v2 updated before delivery.  \n')
			sha1, sha2 = (hashlib.sha256(body1.encode('utf-8')).hexdigest(), hashlib.sha256(body2.encode('utf-8')).hexdigest())
			with patch.object(completion, '_tdd_status', return_value=fake_tdd), patch.object(completion, '_issue_first_status', return_value=fake_if):
				with self.assertRaisesRegex(ValueError, 'FILE-6'):
					completion.prepare(target, SCATTER_BAD, CID_A, platform='antigravity', backend=backend)
				with patch.object(completion, '_record', side_effect=ValueError('simulated admission failure')):
					with self.assertRaisesRegex(ValueError, 'simulated admission failure'):
						completion.prepare(target, body1, CID_A, platform='antigravity', backend=backend)
				self.assertEqual('active', LiteOverrideStore.load_lease(turns_dir, tk1)['status'])
				res1 = completion.prepare(target, body1, CID_A, platform='antigravity', backend=backend)
				self.assertEqual(sha1, res1['body_sha256'])
				lease1 = LiteOverrideStore.load_lease(turns_dir, tk1)
				self.assertEqual(('prepared_for_delivery', sha1), (lease1['status'], lease1['prepared_response_sha256']))
				hdr1, stripped1 = HeaderRenderer.extract_leading(Path(res1['response_file']).read_text(encoding='utf-8'))
				self.assertEqual((body1, 'active'), (stripped1, (hdr1 or {}).get('Lite Override', {}).get('Status')))
				self.assertIn('tdd', (hdr1 or {}).get('Lite Override', {}).get('Deferred Gates', []))
				res2 = completion.prepare(target, body2, CID_A, platform='antigravity', backend=backend)
				self.assertEqual(sha2, res2['body_sha256'])
				hdr2, _ = HeaderRenderer.extract_leading(Path(res2['response_file']).read_text(encoding='utf-8'))
				self.assertEqual('prepared_for_delivery', (hdr2 or {}).get('Lite Override', {}).get('Status'))
			self.assertEqual(sha2, LiteOverrideStore.load_lease(turns_dir, tk1)['prepared_response_sha256'])
	# @used-by :mod:`unittest`
	def test_06_stop_gate_handoff_reconciler_consume_and_next_turn_strict(self) -> None:
		from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
		from Df.Harness.Gate.StopChecksGate import StopChecksGate
		from Df.Harness.Hook.StopGate import StopGate
		from agent_tools import completion
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			launcher, target = (_seed_project(base, 'launcher'), _seed_project(base, 'target'))
			backend = base / 'ag'
			tx = _seed_ag_turn_db(backend, target, CID_A, [(0, 'Complete task one.', None)])
			beg = completion.begin(target, CID_A, platform='antigravity', backend=backend)
			tk1, turns_dir = (beg['turn_key'], target / '\ua616/data/turns')
			LiteOverrideStore.enable(turns_dir, CID_A, tk1, consent=CONSENT, reason=REASON)
			fake_tdd = {'scopes': {}, 'verified': False, 'violations': ['EXEC-2 TDD-RED-GATE: demo.py']}
			body = 'Delivered answer under lite.  \n'
			with patch.object(completion, '_tdd_status', return_value=fake_tdd):
				res = completion.prepare(target, body, CID_A, platform='antigravity', backend=backend)
			saved_st = json.loads((turns_dir / f'{tk1}.json').read_text(encoding='utf-8'))
			self.assertIsNone(StopChecksGate().run(saved_st, turns_dir=turns_dir))
			bad_sha_st = {**saved_st, 'prepared': {**saved_st['prepared'], 'body_sha256': 'wrong-sha'}}
			self.assertIsNotNone(StopChecksGate().run(bad_sha_st, turns_dir=turns_dir))
			(launcher / '\ua616/data/turns/ho.json').write_text(json.dumps({'key': 'ho-key', 'conversation_id': CID_A, 'native_start_step': 0, 'status': 'handed_off', 'handed_off_to': {'project_root': str(target)}}), encoding='utf-8')
			_seed_ag_turn_db(backend, target, CID_A, [(0, 'Complete task one.', body)])
			stop_pl = {'hookEventName': 'Stop', 'cwd': str(launcher), 'workspacePaths': [str(launcher)], 'conversationId': CID_A, 'transcriptPath': str(tx), 'lastUserInput': 'Complete task one.', 'terminationReason': 'NO_TOOL_CALL', 'error': '', 'fullyIdle': True, 'continuationActive': False, 'executionNum': 0}
			self.assertEqual('allow', StopGate(stop_pl, backend_override=backend).run()['decision'])
			sync_res = completion.sync(target, CID_A, platform='antigravity', backend=backend)
			self.assertTrue(sync_res['valid'], sync_res)
			self.assertEqual('consumed', LiteOverrideStore.load_lease(turns_dir, tk1)['status'])
			self.assertIsNotNone(StopChecksGate().run(saved_st, turns_dir=turns_dir))
			_seed_ag_turn_db(backend, target, CID_A, [(0, 'Complete task one.', body), (2, 'Start turn two.', None)])
			with patch.object(completion, '_tdd_status', return_value=fake_tdd):
				with self.assertRaisesRegex(ValueError, 'TDD-RED-GATE'):
					completion.prepare(target, 'Turn two answer.  \n', CID_A, platform='antigravity', backend=backend)
	# @used-by :mod:`unittest`
	def test_07_pre_tool_lease_resolution_and_registry_deferral_with_nw_enforcement(self) -> None:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, untrack = (_seed_project(base, 'pt'), base / 'untracked')
			(proj / '.git').mkdir()
			untrack.mkdir()
			backend = base / 'ag'
			tx = _seed_ag_turn_db(backend, proj, CID_A, [(0, 'Edit files.', None)])
			tx_child = _seed_ag_turn_db(backend, proj, CID_CHILD, [(0, 'Child task.', None)], parent_cid=CID_A)
			turns_dir = proj / '\ua616/data/turns'
			(turns_dir / 'tk-pt.json').write_text(json.dumps({'key': 'tk-pt', 'conversation_id': CID_A, 'native_start_step': 0, 'status': 'open'}), encoding='utf-8')
			LiteOverrideStore.enable(turns_dir, CID_A, 'tk-pt', consent=CONSENT, reason=REASON)
			pl_ok = {'cwd': str(proj), 'conversationId': CID_A, 'transcriptPath': str(tx)}
			resolved = GateEnforcementPolicy.resolve_pre_tool_lease(pl_ok, backend_override=backend)
			self.assertIsNotNone(resolved)
			self.assertEqual(('tk-pt', CID_A), (resolved[2], resolved[1]))
			self.assertIsNone(GateEnforcementPolicy.resolve_pre_tool_lease({'cwd': str(untrack), 'conversationId': CID_A, 'transcriptPath': str(tx)}, backend_override=backend))
			self.assertIsNone(GateEnforcementPolicy.resolve_pre_tool_lease({'cwd': str(proj), 'conversationId': CID_CHILD, 'transcriptPath': str(tx_child)}, backend_override=backend))
			plug_dir = base / 'plugs'
			plug_dir.mkdir()
			(plug_dir / 'z_custom_nw.py').write_text("NAME = 'CUSTOM-NW'\nPRIORITY = 999\nTOOLS = frozenset({'write_file'})\ndef check(name, args, payload):\n\treturn 'custom nw deny' if 'trigger_nw' in str(args.get('Content') or '') else None\n", encoding='utf-8')
			bad_py = 'def f(x):\n    if x == None:\n        return 1\n    return 2\n'
			with patch.object(GateEnforcementPolicy, 'resolve_pre_tool_lease', return_value=resolved):
				dec_allow = PreToolRegistry().run('write_file', {'Path': str(proj / 'demo.py'), 'Content': bad_py}, pl_ok, extra_dirs=[plug_dir])
				self.assertEqual('allow', dec_allow['decision'], dec_allow)
				self.assertIn('code_style', LiteOverrideStore.load_lease(turns_dir, 'tk-pt')['deferred_gates'])
				dec_nw = PreToolRegistry().run('write_file', {'Path': str(proj / 'demo.py'), 'Content': bad_py + '# trigger_nw\n'}, pl_ok, extra_dirs=[plug_dir])
				self.assertEqual('deny', dec_nw['decision'])
				self.assertIn('CUSTOM-NW', dec_nw['reason'])
	# @used-by :mod:`unittest`
	def test_08_markdown_slop_gate_and_rules_failfast_policy_enforcement(self) -> None:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
		from Df.Harness.Hook.MarkdownSlopGate import MarkdownSlopGate
		from Df.Harness.Hook.RulesServerGate import RulesServerGate
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = _seed_project(base, 'md')
			backend = base / 'ag'
			tx = _seed_ag_turn_db(backend, proj, CID_A, [(0, 'Write markdown.', None)])
			turns_dir = proj / '\ua616/data/turns'
			(turns_dir / 'tk-md.json').write_text(json.dumps({'key': 'tk-md', 'conversation_id': CID_A, 'native_start_step': 0, 'status': 'open'}), encoding='utf-8')
			LiteOverrideStore.enable(turns_dir, CID_A, 'tk-md', consent=CONSENT, reason=REASON)
			pl_ok = {'cwd': str(proj), 'conversationId': CID_A, 'transcriptPath': str(tx)}
			resolved = GateEnforcementPolicy.resolve_pre_tool_lease(pl_ok, backend_override=backend)
			self.assertIsNotNone(resolved)
			md_pl = {**pl_ok, 'toolCall': {'name': 'write_file', 'args': {'Path': str(proj / 'note.md'), 'Content': '| a | b |\n| --- | --- |\n| 1 | 2 |\n'}}}
			with patch.object(GateEnforcementPolicy, 'resolve_pre_tool_lease', return_value=resolved):
				self.assertEqual('allow', MarkdownSlopGate(md_pl).run()['decision'])
				self.assertIn('markdown_slop', LiteOverrideStore.load_lease(turns_dir, 'tk-md')['deferred_gates'])
				ff_pl = {**pl_ok, 'toolCall': {'name': 'run_command', 'args': {'CommandLine': 'pytest tests/x.py', 'WaitMsBeforeAsync': 500}}}
				with patch('agent_tools.failfast_gate.evaluate_pre_tool_use_test_failfast', return_value=('failfast blocked', None)):
					ff_res = RulesServerGate(ff_pl).run()
				self.assertEqual('deny', ff_res['decision'])
				self.assertIn('EXEC-2-TEST-FAILFAST-GATE', ff_res['reason'])
			LiteOverrideStore.revoke(turns_dir, CID_A, 'tk-md', reason='Revoked')
			with patch.object(GateEnforcementPolicy, 'resolve_pre_tool_lease', return_value=None):
				self.assertEqual('deny', MarkdownSlopGate(md_pl).run()['decision'])
	# @used-by :mod:`unittest`
	def test_09_journal_header_blocks_builders_renderer_telemetry_and_clean_body_sha(self) -> None:
		from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
		from Df.Harness.Meta.Blocks import Blocks
		from Df.Harness.Meta.Builders import Builders
		from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
		from agent_tools.meta import headers as meta_headers
		self.assertIn('Lite Override', HeaderRenderer.HARNESS_TOP_KEYS)
		self.assertIn('Lite Override', meta_headers._HARNESS_TOP_KEYS)
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_project(Path(td).resolve(), 'hdr')
			turns_dir, jdir = (proj / '\ua616/data/turns', proj / '\ua66e')
			state_p = turns_dir / 'tk-hdr.json'
			state_obj = {'key': 'tk-hdr', 'conversation_id': CID_A, 'lite_deferred_diagnostics': {'doc4': ['DOC-4 err']}}
			state_p.write_text(json.dumps(state_obj), encoding='utf-8')
			self.assertIsNone(Blocks.build_lite_override(proj, state_obj))
			LiteOverrideStore.enable(turns_dir, CID_A, 'tk-hdr', consent=CONSENT, reason=REASON)
			LiteOverrideStore.mark_prepared(turns_dir, CID_A, 'tk-hdr', response_sha256='sha-clean', deferred_gates=('tdd',))
			blk = Blocks.build_lite_override(proj, state_obj)
			self.assertIsNotNone(blk)
			self.assertEqual(('lite', 'prepared_for_delivery', REASON), (blk['Mode'], blk['Status'], blk['Reason']))
			self.assertEqual(['tdd', 'doc4'], blk['Deferred Gates'])
			self.assertEqual('clarifications', blk['Consent']['Source'])
			self.assertIsNone(Blocks.build_lite_override(proj, {'key': 'tk-hdr', 'conversation_id': CID_B}))
			native = {'platform': 'antigravity', 'native_backend': str(proj / 'ag'), 'conversation_id': CID_A, 'source_file': str(proj / 'tx.jsonl'), 'turns': [{'turn_id': 't1'}]}
			turn = {'turn_id': 't1', 'turn_index': 1, 'start_step': 0, 'final_step': 2, 'requests': [{'id': 'r1', 'text': 'Done.'}]}
			meta = Builders.build_journal(proj, native, turn, journal_dir=jdir, steps=[1], turn_key='tk-hdr', turn_state_path=state_p, conversation_steps=[1], request_at='2026-12-02T01:00:00Z', response_at='2026-12-02T01:01:00Z')
			self.assertEqual(blk, meta.get('Lite Override'))
			self.assertTrue(HeaderRenderer.is_harness_metadata_obj(meta))
			clean_body = 'Completed in lite mode.  \n'
			prep = HeaderRenderer.prepend(clean_body, meta)
			parsed, stripped = HeaderRenderer.extract_leading(prep)
			self.assertEqual(blk, (parsed or {}).get('Lite Override'))
			self.assertEqual(clean_body, stripped)
			self.assertEqual(hashlib.sha256(clean_body.encode('utf-8')).hexdigest(), hashlib.sha256(HeaderRenderer.strip_leading(prep).encode('utf-8')).hexdigest())
			LiteOverrideStore.revoke(turns_dir, CID_A, 'tk-hdr', reason='No longer needed')
			self.assertIsNone(Blocks.build_lite_override(proj, state_obj))
			meta_rev = Builders.build_journal(proj, native, turn, journal_dir=jdir, steps=[1], turn_key='tk-hdr', turn_state_path=state_p, conversation_steps=[1], request_at='2026-12-02T01:00:00Z', response_at='2026-12-02T01:01:00Z')
			self.assertNotIn('Lite Override', meta_rev)
	# @used-by :mod:`unittest`
	def test_10_handoff_pretool_nw_builtin_on_disk_scatter_and_check_answer_e2e(self) -> None:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		from Df.Harness.Gate.StopChecksGate import StopChecksGate
		from Df.Harness.Grounding.ScatterBannerAuditor import ScatterBannerAuditor
		from agent_tools import completion
		mixed_scatter = '# I. Completed Work\n\nDone.  \n\n# II. New Problems\n\n## 1. Bug\n\n### 1.5. Solutions\n\n#### Option A\n\nStore artifacts inside `%LOCALAPPDATA%\\tool\\cache`.  \n'
		self.assertTrue(any(('FILE-6' in e for e in ScatterBannerAuditor(mixed_scatter).audit())))
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			launcher, target = (_seed_project(base, 'ho_l'), _seed_project(base, 'ho_t'))
			backend = base / 'ag'
			tx = _seed_ag_turn_db(backend, target, CID_A, [(0, 'Work on target.', None)])
			beg = completion.begin(target, CID_A, platform='antigravity', backend=backend)
			tk, t_dir = (beg['turn_key'], target / '\ua616/data/turns')
			(launcher / '\ua616/data/turns/lho.json').write_text(json.dumps({'key': 'lho', 'conversation_id': CID_A, 'native_start_step': 0, 'status': 'handed_off', 'handed_off_to': {'project_root': str(target)}}), encoding='utf-8')
			LiteOverrideStore.enable(t_dir, CID_A, tk, consent=CONSENT, reason=REASON)
			res_ho = GateEnforcementPolicy.resolve_pre_tool_lease({'cwd': str(launcher), 'conversationId': CID_A, 'transcriptPath': str(tx)}, backend_override=backend)
			self.assertIsNotNone(res_ho)
			self.assertEqual((t_dir.resolve(), CID_A, tk), (res_ho[0].resolve(), res_ho[1], res_ho[2]))
			with patch.object(GateEnforcementPolicy, 'resolve_pre_tool_lease', return_value=res_ho):
				dec_jw = PreToolRegistry().run('write_file', {'Path': str(target / '\ua66e/\u227a/1\u201320/1.md'), 'Content': 'forged'}, {'cwd': str(target), 'conversationId': CID_A, 'transcriptPath': str(tx)})
				self.assertEqual('deny', dec_jw['decision'])
			slop_md = '| a | b |\n| --- | --- |\n| 1 | 2 |\n'
			chk_ok = completion.check_answer(target, slop_md, CID_A, platform='antigravity', backend=backend)
			self.assertTrue(chk_ok['valid'], chk_ok)
			self.assertIn('doc4', chk_ok.get('lite_deferred_diagnostics') or {})
			chk_f6 = completion.check_answer(target, SCATTER_BAD, CID_A, platform='antigravity', backend=backend)
			self.assertFalse(chk_f6['valid'])
			self.assertEqual(['scatter_banner'], [it['gate_id'] for it in chk_f6['issues']])
			rf = target / 'prep_bad.md'
			rf.write_text(SCATTER_BAD, encoding='utf-8')
			sha_bad = hashlib.sha256(SCATTER_BAD.encode('utf-8')).hexdigest()
			LiteOverrideStore.mark_prepared(t_dir, CID_A, tk, response_sha256=sha_bad)
			st_nodict = {'key': tk, 'conversation_id': CID_A, 'status': 'prepared', 'prepared': {'body_sha256': sha_bad, 'response_file': str(rf)}, 'readiness_check': {'verified': True}, 'tdd_check': {'verified': False, 'violations': ['TDD']}}
			hit = StopChecksGate().run(st_nodict, turns_dir=t_dir)
			self.assertIsNotNone(hit)
			self.assertIn('FILE-6', hit['reason'])
	# @used-by :mod:`unittest`
	def test_11_r1_header_body_sha_binding_and_stale_diagnostics_cleanup(self) -> None:
		from Df.Harness.Gate.AnswerChecksGate import AnswerChecksGate
		from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
		from Df.Harness.Gate.StopChecksGate import StopChecksGate
		from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
		from agent_tools import completion
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, backend = (_seed_project(base, 'r1_sha'), base / 'ag')
			_seed_ag_turn_db(backend, proj, CID_A, [(0, 'Prepare clean reply.', None)])
			beg = completion.begin(proj, CID_A, platform='antigravity', backend=backend)
			tk, t_dir = (beg['turn_key'], proj / '\ua616/data/turns')
			LiteOverrideStore.enable(t_dir, CID_A, tk, consent=CONSENT, reason=REASON)
			fake_tdd = {'scopes': {}, 'verified': False, 'violations': ['EXEC-2 TDD-RED-GATE: demo.py']}
			clean_body = 'Header-prefixed candidate body.  \n'
			clean_sha = hashlib.sha256(clean_body.encode('utf-8')).hexdigest()
			prefixed = HeaderRenderer.prepend(clean_body, {'Time': {'Response': '2026-12-02 01:00:00 UTC+3'}, 'Project': {'Name': 'Demo', 'Path': str(proj)}, 'Journal': {'Step': 1}, 'Agent': {'System': 'Antigravity'}, 'Trace': {'Conversation ID': CID_A}})
			with patch.object(completion, '_tdd_status', return_value=fake_tdd), patch.object(completion, '_record', side_effect=ValueError('boom')):
				with self.assertRaisesRegex(ValueError, 'boom'):
					completion.prepare(proj, prefixed, CID_A, platform='antigravity', backend=backend)
			self.assertIn('tdd', json.loads((t_dir / f'{tk}.json').read_text(encoding='utf-8')).get('lite_deferred_diagnostics') or {})
			res = completion.prepare(proj, prefixed, CID_A, platform='antigravity', backend=backend)
			self.assertEqual(clean_sha, res['body_sha256'])
			self.assertEqual(clean_sha, LiteOverrideStore.load_lease(t_dir, tk)['prepared_response_sha256'])
			saved_st = json.loads((t_dir / f'{tk}.json').read_text(encoding='utf-8'))
			self.assertNotIn('lite_deferred_diagnostics', saved_st)
			hdr, stripped = HeaderRenderer.extract_leading(Path(res['response_file']).read_text(encoding='utf-8'))
			self.assertEqual(clean_body, stripped)
			self.assertNotIn('tdd', (hdr or {}).get('Lite Override', {}).get('Deferred Gates', []))
			self.assertIsNone(StopChecksGate().run({**saved_st, 'tdd_check': fake_tdd}, turns_dir=t_dir))
			self.assertEqual([], AnswerChecksGate().run(_base_answer_ctx(proj, CID_A, tk, clean_body, tdd_chk=fake_tdd))[0])
	# @used-by :mod:`unittest`
	def test_12_r1_atomic_pretool_deferral_dotted_plugin_and_hook_policy(self) -> None:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		from Df.Harness.Gate.StallCircuitState import StallCircuitState
		from Df.Harness.Hook.MarkdownSlopGate import MarkdownSlopGate
		from Df.Harness.Hook.RulesServerGate import RulesServerGate
		self.assertEqual(set(), GateEnforcementPolicy.NON_WAIVABLE_HOOK_GATES & GateEnforcementPolicy.DEFERRABLE_HOOK_GATES)
		self.assertTrue(GateEnforcementPolicy.can_defer_hook_gate('markdown_slop'))
		self.assertFalse(GateEnforcementPolicy.can_defer_hook_gate('test_failfast'))
		self.assertFalse(GateEnforcementPolicy.can_defer_hook_gate('unknown_hook'))
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, backend, plug_dir = (_seed_project(base, 'r1_pt'), base / 'ag', base / 'plugs')
			(proj / '.git').mkdir()
			plug_dir.mkdir()
			tx = _seed_ag_turn_db(backend, proj, CID_A, [(0, 'Edit files.', None)])
			t_dir = proj / '\ua616/data/turns'
			(t_dir / 'tk-r1.json').write_text(json.dumps({'key': 'tk-r1', 'conversation_id': CID_A, 'native_start_step': 0, 'status': 'open'}), encoding='utf-8')
			LiteOverrideStore.enable(t_dir, CID_A, 'tk-r1', consent=CONSENT, reason=REASON)
			(plug_dir / 'acme.tdd.py').write_text("NAME = 'DOTTED-CUSTOM'\nPRIORITY = 999\nTOOLS = frozenset({'write_file'})\ndef check(name, args, payload):\n\treturn 'dotted plugin deny'\n", encoding='utf-8')
			pl = {'cwd': str(proj), 'conversationId': CID_A, 'transcriptPath': str(tx)}
			resolved = GateEnforcementPolicy.resolve_pre_tool_lease(pl, backend_override=backend)
			bad_py = 'def f(x):\n    if x == None:\n        return 1\n    return 2\n'
			with patch.object(GateEnforcementPolicy, 'resolve_pre_tool_lease', return_value=resolved):
				dec_dot = PreToolRegistry().run('write_file', {'Path': str(proj / 'demo.py'), 'Content': bad_py}, pl, extra_dirs=[plug_dir])
				self.assertEqual('deny', dec_dot['decision'])
				self.assertIn('DOTTED-CUSTOM', dec_dot['reason'])
				self.assertEqual([], LiteOverrideStore.load_lease(t_dir, 'tk-r1')['deferred_gates'])
				for _ in range(StallCircuitState.MAX_CONSECUTIVE_IDENTICAL_DENIALS):
					StallCircuitState(t_dir, 'tk-r1', CID_A).record_denial('DEMO-GATE', 'same denial')
				ff_pl = {**pl, 'toolCall': {'name': 'run_command', 'args': {'CommandLine': 'pytest tests/x.py', 'WaitMsBeforeAsync': 500}}}
				with patch('Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.resolve_turn_context', return_value={'canon_root': proj, 'log_file': tx, 'rows': [], 'session_id': CID_A, 'turn_id': 't1', 'turn_key': 'tk-r1', 'turns_dir': t_dir}), patch('agent_tools.failfast_gate.evaluate_pre_tool_use_test_failfast', return_value=('failfast deny', None)):
					self.assertEqual('deny', RulesServerGate(ff_pl).run()['decision'])
				self.assertEqual([], LiteOverrideStore.load_lease(t_dir, 'tk-r1')['deferred_gates'])
				md_pl = {**pl, 'toolCall': {'name': 'write_file', 'args': {'Path': str(proj / 'note.md'), 'Content': '| a | b |\n| --- | --- |\n| 1 | 2 |\n'}}}
				with patch.object(GateEnforcementPolicy, 'can_defer_hook_gate', return_value=False):
					self.assertEqual('deny', MarkdownSlopGate(md_pl).run()['decision'])
	# @used-by :mod:`unittest`
	def test_13_rules_server_gate_allow_flushes_deferred_gates_atomically(self) -> None:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
		from Df.Harness.Gate.StallCircuitState import StallCircuitState
		from Df.Harness.Hook.RulesServerGate import RulesServerGate
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, backend = (_seed_project(base, 'r1_flush'), base / 'ag')
			(proj / '.git').mkdir()
			tx = _seed_ag_turn_db(backend, proj, CID_A, [(0, 'Write note.', None)])
			t_dir = proj / '\ua616/data/turns'
			(t_dir / 'tk-fl.json').write_text(json.dumps({'key': 'tk-fl', 'conversation_id': CID_A, 'native_start_step': 0, 'status': 'open'}), encoding='utf-8')
			LiteOverrideStore.enable(t_dir, CID_A, 'tk-fl', consent=CONSENT, reason=REASON)
			for _ in range(StallCircuitState.MAX_CONSECUTIVE_IDENTICAL_DENIALS):
				StallCircuitState(t_dir, 'tk-fl', CID_A).record_denial('DEMO-GATE', 'same denial')
			pl = {'cwd': str(proj), 'conversationId': CID_A, 'transcriptPath': str(tx)}
			resolved = GateEnforcementPolicy.resolve_pre_tool_lease(pl, backend_override=backend)
			md_pl = {**pl, 'toolCall': {'name': 'write_file', 'args': {'Path': str(proj / 'note.md'), 'Content': '| a | b |\n| --- | --- |\n| 1 | 2 |\n'}}}
			binding = {'canon_root': proj, 'log_file': tx, 'rows': [], 'session_id': CID_A, 'turn_id': 't1', 'turn_key': 'tk-fl', 'turns_dir': t_dir}
			with patch.object(GateEnforcementPolicy, 'resolve_pre_tool_lease', return_value=resolved), patch('Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.resolve_turn_context', return_value=binding):
				self.assertEqual('allow', RulesServerGate(md_pl).run()['decision'])
			self.assertEqual({'stall_circuit', 'markdown_slop'}, set(LiteOverrideStore.load_lease(t_dir, 'tk-fl')['deferred_gates']))
if '__main__' == __name__:
	unittest.main()
