# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-20 "Integrate composite deliverable assembly and plan artifact specifications into completion gates": https://github.com/dmitry-ai/harness/issues/791
from __future__ import annotations
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_CID = '76d18c47-51d1-4f0b-8ccf-7b72f760814c'
_PLAN_URI = f'file:///C:/Users/dfedi/.gemini/antigravity/brain/{_CID}/implementation_plan.md'
_LOG_URI = 'file:///C:/Users/dfedi/AppData/Roaming/Antigravity-A6/home/.gemini/antigravity-cli/log/cli-20261220_022734.log'
# @used-by :meth:`PlanDeliverablePipelineTests.test_02_plan_deliverable_spec_blocks_missing_artifact_and_empty_plan_turn()`
# @used-by :meth:`PlanDeliverablePipelineTests.test_03_answer_check_assembles_composite_and_catches_arch1_doc4_file6_with_artifact_diagnostics()`
# @used-by :meth:`PlanDeliverablePipelineTests.test_04_answer_preparer_builds_composite_preserves_raw_body_sha_and_writes_artifacts_header()`
# @used-by :meth:`PlanDeliverablePipelineTests.test_06_emergency_capture_packages_turn_artifacts_with_raw_body_sha()`
# @used-by :meth:`PlanDeliverablePipelineTests.test_07_arch1_inside_embedded_plan_and_preparer_doc4_block()`
# @used-by :meth:`PlanDeliverablePipelineTests.test_09_lite_mode_cross_gate_non_waivable_parity_prevents_stop_gate_self_lock()`
# @used-by :meth:`PlanDeliverablePipelineTests.test_11_diagnostic_attribution_chat_body_non_misattribution_multi_detail_and_ephemeral_bypasses()`
def _make_turn(plan_content: str, *, req_text: str='/plan design ping') -> tuple[dict, dict]:
	from Df.Harness.Artifact.TurnArtifactDescriptor import TurnArtifactDescriptor
	desc = TurnArtifactDescriptor('implementation_plan.md', plan_content, end_step=12, platform='antigravity', request_feedback=True, source_path=f'C:/Users/dfedi/.gemini/antigravity/brain/{_CID}/implementation_plan.md', source_uri=_PLAN_URI, start_step=10, user_facing=True).to_dict()
	turn = {'aborted': False, 'compaction': {}, 'completed': False, 'completion_step': None, 'conversation_id': _CID, 'delegation': {'aa_partial_read_violations': [], 'aa_subagent_step_count': 0, 'af_subagent_step_count': 0, 'kb_persistence_step_count': 0, 'max_unpersisted_source_reads': 0, 'max_unpersisted_step_streak': 0, 'primary_inspection_step_count': 2, 'subagent_step_count': 0, 'tool_step_count': 2, 'unpersisted_step_streak': 0}, 'exec5_violations': [], 'final_step': None, 'http_fetch_violations': [], 'issue_actions': [], 'issue_first_events': [], 'owned': True, 'requests': [{'id': f'{_CID}-0', 'native_step': 0, 'project_binding': None, 'text': req_text}], 'response': None, 'start_step': 0, 'step_timestamps': {}, 'tdd_events': [], 'touched_files': [], 'turn_artifacts': [desc], 'turn_id': f'ag-{_CID}-0', 'turn_index': 1}
	native = {'active_turn_id': turn['turn_id'], 'conversation_id': _CID, 'native_backend': 'C:/tmp/ag', 'platform': 'antigravity', 'primary': True, 'source_file': 'C:/tmp/ag/transcript_full.jsonl', 'turns': [turn]}
	return (native, turn)
class PlanDeliverablePipelineTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_ephemeral_artifact_link_spec_blocks_brain_user_docs_and_allows_diagnostic_logs(self) -> None:
		from Df.Harness.Gate.EphemeralArtifactLinkSpecification import EphemeralArtifactLinkSpecification
		from Df.Harness.Research.LinkAuditor import LinkAuditor
		bad = f'# 1. Summary\n\nSee [plan]({_PLAN_URI}) and [oc](file:///C:/proj/.opencode/plans/feat.md).  \n'
		viols = EphemeralArtifactLinkSpecification.violations(bad)
		self.assertEqual(2, len(viols))
		self.assertTrue(any((_PLAN_URI in v for v in viols)))
		self.assertTrue(any(('LINK-EPHEMERAL' in v for v in LinkAuditor.chat_reply_link_issues(bad))))
		good = f'# 1. Summary\n\nLog [cli]({_LOG_URI}), step [out](file:///C:/Users/dfedi/.gemini/antigravity/brain/{_CID}/.system_generated/steps/5/output.txt), scratch [s](file:///C:/Users/dfedi/.gemini/antigravity/brain/{_CID}/scratch/a.md), inline `{_PLAN_URI}`.  \n\n```md\n[ex]({_PLAN_URI})\n```\n'
		self.assertEqual([], EphemeralArtifactLinkSpecification.violations(good))
	# @used-by :mod:`unittest`
	def test_02_plan_deliverable_spec_blocks_missing_artifact_and_empty_plan_turn(self) -> None:
		from Df.Harness.Artifact.DeliverableEnvelopeCodec import DeliverableEnvelopeCodec
		from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
		_, turn = _make_turn('# 1. Overview\n\nClean plan body.  \n')
		miss = PlanDeliverableSpecification.evaluate(turn, '# 1. Summary\n\nShort summary.  \n')
		self.assertFalse(miss['verified'])
		self.assertTrue(any(('implementation_plan.md' in v for v in miss['violations'])))
		built = DeliverableEnvelopeCodec.build('# 1. Summary\n\nShort summary.  \n', turn['turn_artifacts'])
		ok = PlanDeliverableSpecification.evaluate(turn, built['composite_text'], embedded_artifacts=built['artifacts_meta'])
		self.assertTrue(ok['verified'])
		empty_turn = {**turn, 'turn_artifacts': []}
		empty_chk = PlanDeliverableSpecification.evaluate(empty_turn, '# 1. Done\n\nReady.  \n')
		self.assertFalse(empty_chk['verified'])
	# @used-by :mod:`unittest`
	def test_03_answer_check_assembles_composite_and_catches_arch1_doc4_file6_with_artifact_diagnostics(self) -> None:
		from Df.Harness.lib.completion_commands import dfh_check_answer
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp) / 'proj'
			root.mkdir(parents=True, exist_ok=True)
			bad_plan = '# 1. Recommendation\n\nStore temporary caches in `%TEMP%/my-cache` outside the project root. Second sentence on same line.  \n'
			native, _ = _make_turn(bad_plan)
			chat = f'# 1. Plan Ready\n\nSee [implementation_plan.md]({_PLAN_URI}) and [log]({_LOG_URI}).  \n'
			res = dfh_check_answer(root, chat, _CID, platform='antigravity', ops={'native': lambda *a, **kw: native})
			self.assertFalse(res['valid'])
			self.assertFalse(res['checks']['doc4'])
			self.assertFalse(res['checks']['scatter_banner'])
			msgs = [item['message'] for item in res['issues']]
			self.assertTrue(any(('implementation_plan.md' in m and 'line' in m.lower() for m in msgs)))
			clean_plan = '# 1. Scope\n\nFirst step is clear.  \n'
			native_ok, _ = _make_turn(clean_plan)
			res_ok = dfh_check_answer(root, chat, _CID, platform='antigravity', ops={'native': lambda *a, **kw: native_ok})
			self.assertTrue(res_ok['valid'], res_ok['issues'])
	# @used-by :mod:`unittest`
	def test_04_answer_preparer_builds_composite_preserves_raw_body_sha_and_writes_artifacts_header(self) -> None:
		from Df.Harness.Completion.AnswerPreparer import AnswerPreparer
		from Df.Harness.lib.completion_core import dfh_turn_key
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp) / 'proj'
			root.mkdir(parents=True, exist_ok=True)
			plan = '# 1. Scope\n\nFirst item is verified.  \n'
			native, turn = _make_turn(plan)
			chat = f'# 1. Plan Ready\n\nFull plan in [implementation_plan.md]({_PLAN_URI}).  \n'
			tkey = dfh_turn_key(native, turn)
			res = AnswerPreparer(root, chat, {'ok': True, 'turn_key': tkey}, native, turn, _ops={'native': lambda *a, **kw: native}).run()
			self.assertTrue(res['ready'])
			self.assertEqual(hashlib.sha256(chat.encode('utf-8')).hexdigest(), res['body_sha256'])
			disk_bytes = Path(res['response_file']).read_bytes()
			self.assertEqual(hashlib.sha256(disk_bytes).hexdigest(), res['response_sha256'])
			disk_text = disk_bytes.decode('utf-8')
			self.assertIn('"Artifacts":', disk_text)
			self.assertIn('# 2. Implementation Plan', disk_text)
			self.assertIn('[implementation_plan.md](#2-implementation-plan)', disk_text)
			self.assertIn('<!-- df-artifact:begin ', disk_text)
	# @used-by :mod:`unittest`
	def test_05_stop_checks_gate_rejects_unrewritten_brain_link_and_preserves_startup_budget(self) -> None:
		from Df.Harness.Gate.HookStartupBudgetSpecification import HookStartupBudgetSpecification
		from Df.Harness.Gate.StopChecksGate import StopChecksGate
		with tempfile.TemporaryDirectory() as tmp:
			bad_f = Path(tmp) / 'bad.md'
			bad_f.write_bytes(f'# 1. Summary\n\nSee [plan]({_PLAN_URI}).  \n'.encode('utf-8'))
			state = {'key': 'a' * 40, 'prepared': {'body_sha256': 'b' * 64, 'response_file': str(bad_f)}, 'readiness_check': {'verified': True}, 'status': 'prepared'}
			hit = StopChecksGate().run(state)
			self.assertIsNotNone(hit)
			self.assertEqual('continue', hit['decision'])
			self.assertIn('LINK-EPHEMERAL', hit['reason'])
			ok_f = Path(tmp) / 'ok.md'
			ok_f.write_bytes(f'# 1. Summary\n\nSee [plan](#2-implementation-plan) and [log]({_LOG_URI}).  \n\n# 2. Implementation Plan\n\nBody.  \n'.encode('utf-8'))
			state_ok = {**state, 'prepared': {'body_sha256': 'b' * 64, 'response_file': str(ok_f)}}
			self.assertIsNone(StopChecksGate().run(state_ok))
			proc = subprocess.run([sys.executable, '-X', 'importtime', '-c', f"import sys; sys.path.insert(0, {str(SCRIPTS)!r}); import check_stop_gate"], capture_output=True, check=True, stdin=subprocess.DEVNULL, text=True, timeout=30)
			mods = HookStartupBudgetSpecification.parse_importtime(proc.stderr)
			self.assertEqual([], HookStartupBudgetSpecification.evaluate_importtime('check_stop_gate.py', mods))
	# @used-by :mod:`unittest`
	def test_06_emergency_capture_packages_turn_artifacts_with_raw_body_sha(self) -> None:
		from Df.Harness.lib.hook_stop_ops import dfh_record_emergency_locked
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp) / 'proj'
			root.mkdir(parents=True, exist_ok=True)
			plan = '# 1. Emergency Scope\n\nCaptured plan.  \n'
			native, turn = _make_turn(plan)
			chat = f'# 1. Summary\n\nSee [implementation_plan.md]({_PLAN_URI}).  \n'
			cap = dfh_record_emergency_locked(root, native, turn, chat, 'Stop Gate cap')
			self.assertTrue(cap['captured'])
			step_f = root / '\ua66e' / '\u227a' / '1\u201320' / '1.md'
			disk_text = step_f.read_text(encoding='utf-8')
			self.assertIn('"Artifacts":', disk_text)
			self.assertIn('# 2. Implementation Plan', disk_text)
			self.assertIn('#2-implementation-plan', disk_text)
	# @used-by :mod:`unittest`
	def test_07_arch1_inside_embedded_plan_and_preparer_doc4_block(self) -> None:
		from Df.Harness.Completion.AnswerPreparer import AnswerPreparer
		from Df.Harness.lib.completion_commands import dfh_check_answer
		from Df.Harness.lib.completion_core import dfh_turn_key
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp) / 'proj'
			root.mkdir(parents=True, exist_ok=True)
			arch_plan = '# 1. Target Architecture\n\n## 1.1. Proposed Architecture and Subsystem Design\n\nIntroduce a new ServiceOrchestrator module and CacheAdapter subsystem for routing requests across plugins.  \n'
			native, turn = _make_turn(arch_plan, req_text='/plan architecture redesign')
			chat = f'# 1. Plan Ready\n\nSee [implementation_plan.md]({_PLAN_URI}).  \n'
			res = dfh_check_answer(root, chat, _CID, platform='antigravity', ops={'native': lambda *a, **kw: native})
			self.assertFalse(res['valid'])
			self.assertFalse(res['checks']['architecture'])
			doc4_plan = '# 1. Scope\n\nThe first architectural step configures routing properly. The second sentence should start on a new line.  \n'
			native_b, turn_b = _make_turn(doc4_plan)
			tkey = dfh_turn_key(native_b, turn_b)
			with self.assertRaises(ValueError) as ctx:
				AnswerPreparer(root, chat, {'ok': True, 'turn_key': tkey}, native_b, turn_b, _ops={'native': lambda *a, **kw: native_b}).run()
			self.assertIn('implementation_plan.md', str(ctx.exception))
	# @used-by :mod:`unittest`
	def test_08_angle_bracket_space_uri_spoofed_marker_prefix_and_stop_gate_plan_check(self) -> None:
		from Df.Harness.Gate.EphemeralArtifactLinkSpecification import EphemeralArtifactLinkSpecification
		from Df.Harness.Gate.StopChecksGate import StopChecksGate
		spaced = f'See [plan](<file:///C:/Users/John Doe/.gemini/antigravity/brain/{_CID}/implementation_plan.md>).  \n'
		self.assertEqual(1, len(EphemeralArtifactLinkSpecification.violations(spaced)))
		spoof = f'<!-- df-artifact:fake --> See [plan]({_PLAN_URI}).  \n'
		self.assertEqual(1, len(EphemeralArtifactLinkSpecification.violations(spoof)))
		state = {'key': 'a' * 40, 'plan_deliverable_check': {'verified': False, 'violations': ['PLAN-DELIVERABLE: missing']}, 'prepared': {'body_sha256': 'b' * 64}, 'readiness_check': {'verified': True}, 'status': 'prepared'}
		hit = StopChecksGate().run(state)
		self.assertIsNotNone(hit)
		self.assertIn('PLAN-DELIVERABLE', hit['reason'])
	# @used-by :mod:`unittest`
	def test_09_lite_mode_cross_gate_non_waivable_parity_prevents_stop_gate_self_lock(self) -> None:
		from Df.Harness.Completion.AnswerPreparer import AnswerPreparer
		from Df.Harness.Gate.AnswerChecksGate import AnswerChecksGate
		from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
		from Df.Harness.lib.completion_core import dfh_turn_key
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp) / 'proj'
			turns_dir = root / '\ua616/data/turns'
			turns_dir.mkdir(parents=True, exist_ok=True)
			native, turn = _make_turn('# 1. Scope\n\nValid plan.  \n')
			turn['turn_artifacts'] = []
			tkey = dfh_turn_key(native, turn)
			LiteOverrideStore.enable(turns_dir, _CID, tkey, consent={'authorized': True, 'source': 'clarifications', 'text': 'Yes'}, reason='Testing cross-gate Lite mode parity on non-waivable artifact gates.')
			bad_chat = f'# 1. Summary\n\nSee [plan]({_PLAN_URI}).  \n'
			ctx = {'blocked_report': False, 'comp_chk': {'verified': True}, 'del_chk': {'verified': True}, 'doc4_errs': [], 'evicted_cited': [], 'exec5_chk': {'verified': True}, 'http_chk': {'verified': True}, 'issue_first_chk': {'verified': True}, 'lang_errs': [], 'lifecycle_chk': {'verified': True}, 'link_errs': [], 'native': native, 'prob_errs': [], 'response': bad_chat, 'role': 'primary', 'root': root, 'source_errs': [], 'tdd_chk': {'verified': True}, 'turn': turn, 'turns_dir': turns_dir, 'value': {'conversation_id': _CID, 'key': tkey}, 'wf_errs': []}
			issues, _ = AnswerChecksGate().run(ctx)
			gate_ids = {item['gate_id'] for item in issues}
			self.assertIn('ephemeral_artifact_link', gate_ids)
			self.assertIn('plan_deliverable', gate_ids)
			with self.assertRaises(ValueError) as err:
				AnswerPreparer(root, bad_chat, {'ok': True, 'turn_key': tkey}, native, turn, _ops={'native': lambda *a, **kw: native}).run()
			self.assertIn('LINK-EPHEMERAL', str(err.exception))
	# @used-by :mod:`unittest`
	def test_10_assemble_filters_private_dedups_active_inline_and_is_idempotent(self) -> None:
		from Df.Harness.Artifact.TurnArtifactDescriptor import TurnArtifactDescriptor
		from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
		pub = TurnArtifactDescriptor('implementation_plan.md', '# 1. Inline Plan\n\nAlready pasted.  \n', user_facing=True).to_dict()
		priv = TurnArtifactDescriptor('private.md', '# 1. Secret\n\nPrivate notes.  \n', user_facing=False).to_dict()
		turn = {'requests': [{'id': 'r1', 'text': '/plan test'}], 'turn_artifacts': [pub, priv]}
		inline_chat = '# 1. Inline Plan\n\nAlready pasted.  \n'
		comp_inline, emb_inline = PlanDeliverableSpecification.assemble_for_turn(inline_chat, turn)
		self.assertEqual([], emb_inline)
		self.assertEqual(inline_chat, comp_inline)
		self.assertTrue(PlanDeliverableSpecification.evaluate(turn, comp_inline, embedded_artifacts=emb_inline)['verified'])
		short_chat = '# 1. Summary\n\nSee plan.  \n'
		comp1, emb1 = PlanDeliverableSpecification.assemble_for_turn(short_chat, turn)
		self.assertEqual(['implementation_plan.md'], [m['artifact_id'] for m in emb1])
		self.assertNotIn('Private notes.', comp1)
		comp2, emb2 = PlanDeliverableSpecification.assemble_for_turn(comp1, turn)
		self.assertEqual(comp1, comp2)
		self.assertEqual(1, len(emb2))
	# @used-by :mod:`unittest`
	def test_11_diagnostic_attribution_chat_body_non_misattribution_multi_detail_and_ephemeral_bypasses(self) -> None:
		from Df.Harness.Gate.EphemeralArtifactLinkSpecification import EphemeralArtifactLinkSpecification
		from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
		bypass_doc = f"# 1. Links\n\nSee file://localhost/C:/Users/dfedi/.gemini/antigravity/brain/{_CID}/implementation_plan.md and <a href='file:///C:/Users/dfedi/.gemini/antigravity/brain/{_CID}/walkthrough.md'>w</a> and \u00abfile:///C:/Users/dfedi/.gemini/antigravity/brain/{_CID}/scratch/../extra.md\u00bb!  \n"
		viols = EphemeralArtifactLinkSpecification.violations(bypass_doc)
		self.assertEqual(3, len(viols))
		_, turn = _make_turn('# 1. Scope\n\nClean body.  \n')
		chat = f'# 1. Summary\n\nThe first sentence links to [plan]({_PLAN_URI}) properly. Second sentence on chat line.  \n'
		comp, emb = PlanDeliverableSpecification.assemble_for_turn(chat, turn)
		chat_err = 'DOC-4 Line 3: multiple sentences detected on a single line'
		art_err = 'DOC-4 Line 10: multiple sentences detected on a single line'
		joined = PlanDeliverableSpecification.annotate_detail(comp, f'{chat_err}; {art_err}', emb)
		self.assertTrue(joined.startswith('DOC-4 Line 3:'))
		self.assertIn('; [artifact implementation_plan.md line 3] DOC-4 Line 10:', joined)
		fake_begin = 'Line one without break\n<!-- df-artifact:begin {not-json} -->\n'
		self.assertTrue(any(('run-on' in e for e in PlanDeliverableSpecification.markdown_slop_issues(fake_begin))))
if '__main__' == __name__:
	unittest.main()