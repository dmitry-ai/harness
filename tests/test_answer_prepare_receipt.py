# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Bind signed AnswerPrepareReceipt to StopChecksGate verification": https://github.com/dmitry-ai/harness/issues/872
from __future__ import annotations
from pathlib import Path
import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_CID = '22222222-3333-4444-8555-666666666666'
# @used-by :meth:`AnswerPrepareReceiptTests.test_01_answer_preparer_stamps_signed_receipt_bound_to_policy_and_disk_bytes()`
# @used-by :meth:`AnswerPrepareReceiptTests.test_02_stop_checks_gate_trusts_verified_receipt_without_importing_markdown_parsers()`
# @used-by :meth:`AnswerPrepareReceiptTests.test_03_stop_checks_gate_fails_closed_on_tampered_disk_file_forged_digest_or_policy_drift()`
# @used-by :meth:`AnswerPrepareReceiptTests.test_05_fail_closed_omitted_keys_bool_version_empty_fields_blocked_report_and_single_verify()`
def _prepare_turn(root: Path, *, policy_sha: str='') -> tuple[dict, Path]:
	from Df.Harness.Completion.AnswerPreparer import AnswerPreparer
	from Df.Harness.lib.completion_core import dfh_turn_key
	turn = {'aborted': False, 'compaction': {}, 'completed': False, 'completion_step': None, 'conversation_id': _CID, 'delegation': {'aa_partial_read_violations': [], 'aa_subagent_step_count': 0, 'af_subagent_step_count': 0, 'kb_persistence_step_count': 0, 'max_unpersisted_source_reads': 0, 'max_unpersisted_step_streak': 0, 'primary_inspection_step_count': 1, 'subagent_step_count': 0, 'tool_step_count': 1, 'unpersisted_step_streak': 0}, 'exec5_violations': [], 'final_step': None, 'http_fetch_violations': [], 'issue_actions': [], 'issue_first_events': [], 'owned': True, 'requests': [{'id': f'{_CID}-0', 'native_step': 0, 'project_binding': None, 'text': 'Summarize status'}], 'response': None, 'start_step': 0, 'step_timestamps': {}, 'tdd_events': [], 'touched_files': [], 'turn_artifacts': [], 'turn_id': f'ag-{_CID}-0', 'turn_index': 1}
	native = {'active_turn_id': turn['turn_id'], 'conversation_id': _CID, 'native_backend': 'C:/tmp/ag', 'platform': 'antigravity', 'primary': True, 'source_file': 'C:/tmp/ag/transcript_full.jsonl', 'turns': [turn]}
	tkey = dfh_turn_key(native, turn)
	tdir = root / '\ua616/data/turns'
	tdir.mkdir(parents=True, exist_ok=True)
	state_path = tdir / f'{tkey}.json'
	if policy_sha:
		from Df.Harness.Policy.TurnPolicyRepository import TurnPolicyRepository
		from Df.Harness.lib.completion_core import dfh_persist
		from Df.Harness.lib.completion_state import dfh_load_turn_state
		st_p, st_v = dfh_load_turn_state(root, native, turn, ops={'native': lambda *a, **kw: native})
		dfh_persist(st_p, st_v)
		TurnPolicyRepository.write_policy(tdir, tkey, {'effective': {'grants': {}, 'restrictions': {}}, 'policy_sha256': policy_sha, 'presets': []}, conversation_id=_CID)
	chat = '# 1. Summary\n\nEverything is verified cleanly.  \n'
	AnswerPreparer(root, chat, {'ok': True, 'turn_key': tkey}, native, turn, _ops={'native': lambda *a, **kw: native}).run()
	return (json.loads(state_path.read_text(encoding='utf-8')), state_path)
# @used-by :mod:`unittest`
class AnswerPrepareReceiptTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_answer_preparer_stamps_signed_receipt_bound_to_policy_and_disk_bytes(self) -> None:
		from Df.Harness.Aspect.AnswerPrepareReceipt import AnswerPrepareReceipt
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve() / 'proj'
			state, _ = _prepare_turn(root, policy_sha='pol-872-sha')
			receipt = state['prepared'].get('answer_prepare_receipt')
			self.assertIsInstance(receipt, dict)
			self.assertEqual(1, receipt['schema_version'])
			self.assertEqual(state['key'], receipt['turn_key'])
			self.assertEqual(state['prepared']['response_sha256'], receipt['response_sha256'])
			self.assertEqual(state['prepared']['body_sha256'], receipt['body_sha256'])
			self.assertEqual('pol-872-sha', receipt['policy_sha256'])
			self.assertTrue({'ephemeral_artifact_link', 'heading_numbering', 'plan_deliverable', 'scatter_banner'}.issubset(set(receipt['completed_gates'])))
			ver = AnswerPrepareReceipt.verify(state)
			self.assertTrue(ver['present'])
			self.assertTrue(ver['valid'], ver)
	# @used-by :mod:`unittest`
	def test_02_stop_checks_gate_trusts_verified_receipt_without_importing_markdown_parsers(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve() / 'proj'
			state, state_path = _prepare_turn(root, policy_sha='pol-872-cold')
			self.assertIn('answer_prepare_receipt', state['prepared'])
			code = f"import json, sys; sys.path.insert(0, {str(SCRIPTS)!r}); from pathlib import Path; from Df.Harness.Gate.StopChecksGate import StopChecksGate; st = json.loads(Path({str(state_path)!r}).read_text(encoding='utf-8')); hit = StopChecksGate().run(st); assert hit is None, hit; bad = [m for m in sys.modules if m.startswith(('Df.Harness.Meta', 'Df.Harness.Grounding', 'Df.Harness.Gate.EphemeralArtifactLinkSpecification', 'markdown_it'))]; assert not bad, bad"
			proc = subprocess.run([sys.executable, '-c', code], capture_output=True, check=False, stdin=subprocess.DEVNULL, text=True, timeout=30)
			self.assertEqual(0, proc.returncode, proc.stderr)
	# @used-by :mod:`unittest`
	def test_03_stop_checks_gate_fails_closed_on_tampered_disk_file_forged_digest_or_policy_drift(self) -> None:
		from Df.Harness.Gate.StopChecksGate import StopChecksGate
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve() / 'proj'
			state, _ = _prepare_turn(root, policy_sha='pol-872-a')
			gate = StopChecksGate()
			self.assertIsNone(gate.run(state))
			forged = copy.deepcopy(state)
			forged['prepared']['answer_prepare_receipt']['receipt_sha256'] = '0' * 64
			hit_forged = gate.run(forged)
			self.assertIsNotNone(hit_forged)
			self.assertEqual('continue', hit_forged['decision'])
			drifted = copy.deepcopy(state)
			drifted['aspect_policy'] = {'policy_sha256': 'pol-872-b'}
			hit_drift = gate.run(drifted)
			self.assertIsNotNone(hit_drift)
			self.assertEqual('continue', hit_drift['decision'])
			rf = Path(state['prepared']['response_file'])
			orig = rf.read_bytes()
			rf.write_bytes(orig + b'\nTAMPERED\n')
			hit_tamper = gate.run(state)
			self.assertIsNotNone(hit_tamper)
			self.assertEqual('continue', hit_tamper['decision'])
			rf.unlink()
			hit_missing = gate.run(state)
			self.assertIsNotNone(hit_missing)
			self.assertEqual('continue', hit_missing['decision'])
	# @used-by :mod:`unittest`
	def test_04_legacy_receiptless_state_fallback_and_stop_gate_budgets(self) -> None:
		from Df.Harness.Gate.HookStartupBudgetSpecification import HookStartupBudgetSpecification
		from Df.Harness.Gate.StopChecksGate import StopChecksGate
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		with tempfile.TemporaryDirectory() as td:
			bad_f = Path(td) / 'legacy.md'
			bad_f.write_text('# 1. Recommendation\n\nStore temporary caches in `%TEMP%/x` outside the project root.  \n', encoding='utf-8')
			legacy = {'key': 'c' * 40, 'prepared': {'body_sha256': hashlib.sha256(b'x').hexdigest(), 'response_file': str(bad_f)}, 'readiness_check': {'verified': True}, 'status': 'prepared'}
			hit = StopChecksGate().run(legacy)
			self.assertIsNotNone(hit)
			self.assertIn('FILE-6', hit['reason'])
			self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, ('scripts/Df/Harness/Aspect/AnswerPrepareReceipt.py', 'scripts/Df/Harness/Gate/StopChecksGate.py')))
			proc = subprocess.run([sys.executable, '-X', 'importtime', '-c', f"import sys; sys.path.insert(0, {str(SCRIPTS)!r}); import check_stop_gate"], capture_output=True, check=True, stdin=subprocess.DEVNULL, text=True, timeout=30)
			self.assertEqual([], HookStartupBudgetSpecification.evaluate_importtime('check_stop_gate.py', HookStartupBudgetSpecification.parse_importtime(proc.stderr)))
	# @used-by :mod:`unittest`
	def test_05_fail_closed_omitted_keys_bool_version_empty_fields_blocked_report_and_single_verify(self) -> None:
		from Df.Harness.Aspect.AnswerPrepareReceipt import AnswerPrepareReceipt
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		from Df.Harness.Gate.StopChecksGate import StopChecksGate
		from unittest.mock import patch
		self.assertIn('answer_prepare_receipt', GateEnforcementPolicy.NON_WAIVABLE_ANSWER_GATES)
		self.assertFalse(GateEnforcementPolicy.can_defer_answer_gate('answer_prepare_receipt'))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve() / 'proj'
			state, _ = _prepare_turn(root, policy_sha='')
			gate = StopChecksGate()
			omitted = copy.deepcopy(state)
			omitted['prepared']['answer_prepare_receipt'].pop('policy_sha256', None)
			hit_omitted = gate.run(omitted)
			self.assertIsNotNone(hit_omitted)
			self.assertEqual('continue', hit_omitted['decision'])
			bool_ver = copy.deepcopy(state)
			bool_ver['prepared']['answer_prepare_receipt']['schema_version'] = True
			self.assertFalse(AnswerPrepareReceipt.verify(bool_ver)['valid'])
			empty_st = {'key': '', 'prepared': {'body_sha256': '', 'response_sha256': ''}, 'readiness_check': {'verified': True}, 'status': 'prepared'}
			empty_st['prepared']['answer_prepare_receipt'] = AnswerPrepareReceipt.build(empty_st)
			self.assertFalse(AnswerPrepareReceipt.verify(empty_st)['valid'])
			blocked_st = copy.deepcopy(state)
			blocked_st['completion_kind'] = 'blocked_report'
			blocked_rec = AnswerPrepareReceipt.build(blocked_st)
			self.assertNotIn('plan_deliverable', blocked_rec['completed_gates'])
			orig_verify = AnswerPrepareReceipt.verify
			calls: list[int] = []
			# @used-by :meth:`AnswerPrepareReceiptTests.test_05_fail_closed_omitted_keys_bool_version_empty_fields_blocked_report_and_single_verify()`
			def _counted(st: dict) -> dict:
				calls.append(1)
				return orig_verify(st)
			with patch.object(AnswerPrepareReceipt, 'verify', side_effect=_counted):
				self.assertIsNone(gate.run(state))
			self.assertEqual(1, len(calls))
if '__main__' == __name__:
	unittest.main()