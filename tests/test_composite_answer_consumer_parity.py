# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Switch completion and grounding consumers atomically to composite GateEngine":
# https://github.com/dmitry-ai/harness/issues/869
from __future__ import annotations
from pathlib import Path
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_CID = '66666666-6666-4666-8666-666666666666'
_TABLE = '| ColA | ColB |\n| --- | --- |\n| 1 | 2 |\n'
# @used-by :func:`_setup_policy_turn()`
# @used-by :meth:`CompositeAnswerConsumerParityTests.test_03_blocked_report_doc4_parity_and_lazy_answer_checks_gate()`
def _make_turn(root: Path, art_body: str | None=None) -> tuple[dict, dict, str]:
	from Df.Harness.Artifact.TurnArtifactDescriptor import TurnArtifactDescriptor
	from Df.Harness.lib.completion_core import dfh_turn_key
	arts = [TurnArtifactDescriptor('implementation_plan.md', art_body, user_facing=True).to_dict()] if None is not art_body else []
	turn = {'aborted': False, 'compaction': {}, 'completed': False, 'delegation': {}, 'exec5_violations': [], 'http_fetch_violations': [], 'issue_actions': [], 'issue_first_events': [], 'owned': True, 'requests': [{'id': f'{_CID}-0', 'text': 'Summarize the status.'}], 'start_step': 0, 'tdd_events': [], 'touched_files': [], 'turn_artifacts': arts, 'turn_id': f'ag-{_CID}-0'}
	native = {'active_turn_id': turn['turn_id'], 'conversation_id': _CID, 'native_backend': str(root / 'ag'), 'platform': 'antigravity', 'primary': True, 'source_file': str(root / 'tx.jsonl'), 'turns': [turn]}
	return (native, turn, dfh_turn_key(native, turn))
# @used-by :meth:`CompositeAnswerConsumerParityTests.test_01_answer_check_prepare_and_grounding_parity_on_doc4_surface_grants()`
# @used-by :meth:`CompositeAnswerConsumerParityTests.test_02_link6_waiver_honored_uniformly_across_links_and_source_grounding()`
def _setup_policy_turn(root: Path, art_body: str | None, grants: dict[str, list[str]]) -> tuple[dict, dict, str, Path]:
	from Df.Harness.Policy.TurnPolicyRepository import TurnPolicyRepository
	from Df.Harness.lib.completion_commands import dfh_begin
	turns = root / '\ua616/data/turns'
	turns.mkdir(parents=True, exist_ok=True)
	(root / '\ua66e').mkdir(parents=True, exist_ok=True)
	native, turn, tk = _make_turn(root, art_body)
	dfh_begin(root, _CID, platform='antigravity', ops={'native': lambda *a, **kw: native})
	TurnPolicyRepository.write_policy(turns, tk, {'effective': {'grants': grants}, 'policy_sha256': 's-3b2', 'schema_version': 1}, conversation_id=_CID)
	return (native, turn, tk, turns)
# @used-by :mod:`unittest`
class CompositeAnswerConsumerParityTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_answer_check_prepare_and_grounding_parity_on_doc4_surface_grants(self) -> None:
		from Df.Harness.Completion.AnswerPreparer import AnswerPreparer
		from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
		from Df.Harness.lib.completion_commands import dfh_check_answer
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			native, turn, tk, _ = _setup_policy_turn(root, '# 1. Plan\n\n' + _TABLE, {'doc4.markdown_table': ['chat_reply']})
			chat_tbl = '# 1. Summary\n\n' + _TABLE
			chk = dfh_check_answer(root, chat_tbl, _CID, platform='antigravity', ops={'native': lambda *a, **kw: native})
			self.assertFalse(chk['checks']['doc4'], chk)
			self.assertFalse(chk['checks']['source_grounding'], chk)
			self.assertTrue(any(('implementation_plan.md' in i['message'] for i in chk['issues'])), chk['issues'])
			with self.assertRaisesRegex(ValueError, 'implementation_plan.md'):
				AnswerPreparer(root, chat_tbl, {'ok': True, 'turn_key': tk}, native, turn, _ops={'native': lambda *a, **kw: native}).run()
		with tempfile.TemporaryDirectory() as td2:
			root2 = Path(td2).resolve()
			native2, turn2, tk2, _ = _setup_policy_turn(root2, '# 1. Plan\n\n' + _TABLE, {'doc4.markdown_table': ['plan_artifact']})
			clean_chat = '# 1. Summary\n\nStatus summary.  \n'
			chk2 = dfh_check_answer(root2, clean_chat, _CID, platform='antigravity', ops={'native': lambda *a, **kw: native2})
			self.assertTrue(chk2['checks']['doc4'], chk2)
			self.assertTrue(chk2['checks']['source_grounding'], chk2)
			prep2 = AnswerPreparer(root2, clean_chat, {'ok': True, 'turn_key': tk2}, native2, turn2, _ops={'native': lambda *a, **kw: native2}).run()
			self.assertTrue(prep2['ready'])
			from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
			comp2, _ = PlanDeliverableSpecification.assemble_for_turn(clean_chat, turn2)
			self.assertEqual([], DfAnalysisValidator.analysis_gate_issues(comp2, requests=turn2['requests'], turn_context={'native': native2, 'root': root2, 'turn': turn2, 'turn_state': {'conversation_id': _CID, 'key': tk2}}))
	# @used-by :mod:`unittest`
	def test_02_link6_waiver_honored_uniformly_across_links_and_source_grounding(self) -> None:
		from Df.Harness.Completion.AnswerPreparer import AnswerPreparer
		from Df.Harness.lib.completion_commands import dfh_check_answer
		bad_link = f'# 1. Summary\n\nSee [readme](file:///{WT_ROOT.as_posix()}/README.md).  \n'
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			native, turn, tk, _ = _setup_policy_turn(root, '# 1. Plan\n\nClean plan.  \n', {'link6.repo_blob': ['chat_reply']})
			chk = dfh_check_answer(root, bad_link, _CID, platform='antigravity', ops={'native': lambda *a, **kw: native})
			self.assertTrue(chk['checks']['links'], chk)
			self.assertTrue(chk['checks']['source_grounding'], chk)
			prep = AnswerPreparer(root, bad_link, {'ok': True, 'turn_key': tk}, native, turn, _ops={'native': lambda *a, **kw: native}).run()
			self.assertTrue(prep['ready'])
		with tempfile.TemporaryDirectory() as td2:
			root2 = Path(td2).resolve()
			native2, turn2, _, _ = _setup_policy_turn(root2, f'# 1. Plan\n\nSee [readme](file:///{WT_ROOT.as_posix()}/README.md).  \n', {'link6.repo_blob': ['chat_reply']})
			chk2 = dfh_check_answer(root2, bad_link, _CID, platform='antigravity', ops={'native': lambda *a, **kw: native2})
			self.assertFalse(chk2['checks']['links'], chk2)
			self.assertFalse(chk2['checks']['source_grounding'], chk2)
			self.assertTrue(any(('implementation_plan.md' in i['message'] for i in chk2['issues'])), chk2['issues'])
	# @used-by :mod:`unittest`
	def test_03_blocked_report_doc4_parity_and_lazy_answer_checks_gate(self) -> None:
		from Df.Harness.Completion.AnswerPreparer import AnswerPreparer
		from Df.Harness.Gate.AnswerChecksGate import AnswerChecksGate
		from Df.Harness.lib.completion_commands import dfh_begin, dfh_check_answer
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			turns = root / '\ua616/data/turns'
			turns.mkdir(parents=True)
			(root / '\ua66e').mkdir(parents=True)
			native, turn, tk = _make_turn(root)
			dfh_begin(root, _CID, platform='antigravity', ops={'native': lambda *a, **kw: native})
			bad_sent = '# 1. Blocker\n\nFirst sentence here. Second sentence here.  \n'
			chk = dfh_check_answer(root, bad_sent, _CID, platform='antigravity', blocked_report=True, ops={'native': lambda *a, **kw: native})
			self.assertFalse(chk['checks']['doc4'], chk)
			ctx = {'blocked_report': True, 'comp_chk': {'verified': True}, 'del_chk': {'verified': True}, 'evicted_cited': [], 'exec5_chk': {'verified': True}, 'http_chk': {'verified': True}, 'issue_first_chk': {'verified': True}, 'lang_errs': [], 'lifecycle_chk': {'verified': True}, 'link_errs': [], 'native': native, 'prob_errs': [], 'response': bad_sent, 'role': 'primary', 'root': root, 'source_errs': [], 'tdd_chk': {'verified': True}, 'turn': turn, 'turns_dir': turns, 'value': {'conversation_id': _CID, 'key': tk}, 'wf_errs': []}
			ac_issues, ac_checks = AnswerChecksGate().run(ctx)
			self.assertFalse(ac_checks['doc4'], ac_issues)
			with self.assertRaisesRegex(ValueError, 'multiple sentences'):
				AnswerPreparer(root, bad_sent, {'ok': True, 'turn_key': tk}, native, turn, blocked_report=True, _ops={'native': lambda *a, **kw: native}).run()
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
		self.assertEqual([], PlanDeliverableSpecification.evaluate_answer_aspects('# 1. Blocker\r\n\r\nFirst line.  \r\nSecond line.  \r\n', AspectCatalog.ANSWER_DOC4_ASPECT_IDS))
	# @used-by :mod:`unittest`
	def test_04_hot_hook_transitive_budgets_clean_for_stage3b2(self) -> None:
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		targets = (
			'scripts/Df/Harness/Gate/AnswerChecksGate.py',
			'scripts/Df/Harness/Gate/PlanDeliverableSpecification.py',
			'scripts/Df/Harness/Grounding/CliCommandAuditor.py',
			'scripts/Df/Harness/Grounding/DfAnalysisValidator.py',
			'scripts/Df/Harness/Grounding/ResponseAuditor.py',
			'scripts/Df/Harness/lib/completion_commands.py',
			'scripts/Df/Harness/lib/completion_links.py',
		)
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, targets))
if '__main__' == __name__:
	unittest.main()