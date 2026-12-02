# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Tighten TriggerClassifier significance for non-architectural read-only responses": https://github.com/dmitry-ai/harness/issues/522
from __future__ import annotations
from pathlib import Path
import hashlib
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from Df.Harness.Arch.Evaluator import Evaluator
from Df.Harness.Arch.ResponseUnitDigestSpecification import ResponseUnitDigestSpecification
from Df.Harness.Arch.ReviewStore import ReviewStore
from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
_CONV_ID = 'aaaaaaaa-1111-4111-8111-111111111111'
_REVIEWER_ID = 'bbbbbbbb-2222-4222-8222-222222222222'
# @used-by :meth:`ReadOnlyArchTriggersTests.test_genuine_arch_proposals_stay_significant_and_cached_across_prose_edits()`
# @used-by :meth:`ReadOnlyArchTriggersTests.test_non_architectural_readonly_m_responses_do_not_trigger_significant()`
# @used-by :meth:`ReadOnlyArchTriggersTests.test_r1_f1_f2_f3_f4_f5_spec_bypasses_subheadings_and_doc5_solution_caching()`
# @used-by :meth:`ReadOnlyArchTriggersTests.test_r2_f1_f2_f3_f4_op_nouns_bridges_bold_m_uri_and_list_m11()`
def _seed_governed_workspace(base: Path) -> Path:
	ws = base / 'ws'
	(ws / 'rules').mkdir(parents=True, exist_ok=True)
	(ws / 'rules/12-architecture.md').write_text('# Architecture\n', encoding='utf-8')
	return ws
# @used-by :mod:`unittest`
class ReadOnlyArchTriggersTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_genuine_arch_proposals_stay_significant_and_cached_across_prose_edits(self) -> None:
		positives = (
			('m_class_decl', '## M-1. Unit specification\nAdd `scripts/Df/Harness/Arch/UnitSpec.py` with `class UnitSpec` for `PreToolUse` and `ANSWER_GATES`.  \n'),
			('m_create_module', '## M-1. Extract budget gate\nCreate `scripts/Df/Harness/Gate/BudgetGate.py` as a new `PreToolUse` gate in the `pipeline`.  \n'),
			('m_wire_registry', '## M-1. Register policy handler\nWire `PolicyGate` into `PreToolUse` in `scripts/Df/Harness/Gate/PreToolRegistry.py` for the `pipeline`.  \n'),
			('m_ru_redesign', '## M-1. Перепроектировать проверку\nВнедрить новый модуль `scripts/Df/Harness/Gate/Policy.py` в `PreToolUse` как `гейт`.  \n'),
			('arch_section', '## Target Architecture\nUpdate `scripts/Df/Harness/Gate/StopGate.py` and `STOP_GATES` dispatcher.  \n'),
			('explicit_flag', 'Notes with `"architecture_change": true` for `scripts/Df/Harness/Gate/StopGate.py`.  \n'),
		)
		for label, md in positives:
			with self.subTest(case=label):
				trig = TriggerClassifier.classify_markdown(md)
				self.assertTrue(trig['triggered'], (label, trig))
				self.assertTrue(trig['significant'], (label, trig))
		with tempfile.TemporaryDirectory() as td:
			ws = _seed_governed_workspace(Path(td).resolve())
			op_m1 = '### M-1. Inspect existing gate logs\nCheck `scripts/Df/Harness/Gate/StopGate.py`, `STOP_GATES`, and `arch-auditor` output in the `pipeline`.  \n'
			op_m1_v2 = op_m1.replace('Inspect existing', 'Inspect current')
			arch_m2 = '### M-2. Introduce PolicyEngine module\nImplement `scripts/Df/Harness/Gate/PolicyEngine.py` with `class PolicyEngine` wired into `PreToolUse`.  \n- **Pattern:** `Strategy`  \n- **Category:** `Behavioral`  \n- **Intent:** Encapsulate enforcement policies.  \n- **Participants:** `PolicyEngine`  \n- **Collaboration:** Gate delegates checks to policy.  \n- **Consequences:** Isolates policy variation cleanly.  \n'
			resp_v1 = f'# Audit\nSummary v1.  \n## Methods\n{op_m1}{arch_m2}'
			resp_v2 = f'# Audit\nSummary v2 with ticket link.  \n## Methods\n{op_m1_v2}{arch_m2}'
			self.assertTrue(TriggerClassifier.classify_markdown(resp_v1, workspace_root=ws)['significant'])
			self.assertEqual(1, len(ResponseUnitDigestSpecification.extract_units(resp_v1, workspace_root=ws)['leaf_units']))
			prep = ReviewStore.prepare_package(ws, _CONV_ID, kind='response', response_text=resp_v1)
			raw = json.dumps({'schema_version': 1, 'review_mode': 'falsifier', 'package': prep['package'], 'package_sha256': prep['package_sha256'], 'result': 'approved', 'summary': 'Approved.', 'pattern_checks': [{'pattern': 'Strategy', 'category': 'Behavioral', 'participants_verified': True, 'overengineering_risk': 'low', 'outcome': 'grounded', 'evidence': 'Checked.'}], 'findings': []}).encode('utf-8')
			ReviewStore(ws, auth_fn=lambda *a, **kw: {'final_response_sha256': hashlib.sha256(raw).hexdigest(), 'proof': 'ok'}).record_review(raw, parent_id=_CONV_ID, reviewer_id=_REVIEWER_ID)
			self.assertTrue(Evaluator().evaluate_response(ws, {'conversation_id': _CONV_ID}, resp_v2)['verified'])
			self.assertFalse(Evaluator().evaluate_response(ws, {'conversation_id': _CONV_ID}, resp_v2.replace('PolicyEngine', 'OtherEngine'))['verified'])
	# @used-by :mod:`unittest`
	def test_non_architectural_readonly_m_responses_do_not_trigger_significant(self) -> None:
		negatives = (
			('en_diagnostic_m1', '# Audit\n## M-1. Inspect StopGate and arch-auditor logs\nRead `scripts/Df/Harness/Gate/StopGate.py`, review `STOP_GATES` and `PreToolUse` diagnostics from `arch-auditor`, and verify the `pipeline` status.  \n'),
			('en_operational_ticket', '# Audit\n## M-1. Create a GitHub issue for StopGate failure\nCreate a ticket referencing `scripts/Df/Harness/Gate/StopGate.py`, `STOP_GATES`, and `arch-auditor` output in the `pipeline`.  \n'),
			('en_extract_logs', '# Audit\n## M-1. Extract error lines from gate logs\nExtract failing lines mentioning `scripts/Df/Harness/Gate/StopGate.py`, `PreToolUse`, and `arch-auditor` in the `pipeline`.  \n'),
			('en_negated_refactor', '# Audit\n## M-1. Leave StopGate unchanged\nDo not refactor `scripts/Df/Harness/Gate/StopGate.py` and keep `PreToolUse` without creating a new `pipeline` gate for `arch-auditor`.  \n'),
			('en_past_participle_and_multiword_neg', '# Audit\n## M-1. Inspect StopGate behavior\nCheck the `StopGate` implemented in `scripts/Df/Harness/Gate/StopGate.py` and wired into `PreToolUse` for `arch-auditor` in the `pipeline`; no need to refactor or avoid refactoring.  \n'),
			('ru_diagnostic_noun', '# Аудит\n## M-1. Проверить текущую реализацию гейта\nПрочитать `scripts/Df/Harness/Gate/StopGate.py`, сверить `STOP_GATES` и лог `arch-auditor` в `пайплайн` (`текущая реализация`, `гейт`, `хук`).  \n'),
			('ru_multiword_neg', '# Аудит\n## M-1. Оставить гейт без изменений\nНе требуется перепроектировать `scripts/Df/Harness/Gate/StopGate.py` и `STOP_GATES` для `arch-auditor` в `пайплайн`.  \n'),
			('multi_section_no_cross_pollination', '# Audit\n## M-1. Read gate code\nInspect `scripts/Df/Harness/Gate/StopGate.py` and `STOP_GATES`.  \n## M-2. Check auditor status\nVerify `arch-auditor` output in the `pipeline`.  \n## M-3. Create a backup note\nCreate a report summarizing findings.  \n'),
		)
		with tempfile.TemporaryDirectory() as td:
			ws = _seed_governed_workspace(Path(td).resolve())
			for label, md in negatives:
				with self.subTest(case=label):
					trig = TriggerClassifier.classify_markdown(md, workspace_root=ws)
					self.assertFalse(trig['significant'], (label, trig))
					self.assertFalse(trig['triggered'], (label, trig))
					ev = Evaluator().evaluate_response(ws, {'conversation_id': _CONV_ID}, md)
					self.assertTrue(ev['verified'], (label, ev))
	# @used-by :mod:`unittest`
	def test_r1_f1_f2_f3_f4_f5_spec_bypasses_subheadings_and_doc5_solution_caching(self) -> None:
		from Df.Harness.Arch.MarkdownArchProposalSpecification import MarkdownArchProposalSpecification
		bypasses = (
			('f1_split_m', '## M-1. Add PolicyEngine class\nCreate `scripts/Df/Harness/Gate/PolicyEngine.py` with `class PolicyEngine`.  \n## M-2. Wire hook enforcement\nWire `PolicyEngine` into `PreToolUse` and notify `arch-auditor`.  \n'),
			('f2_body_m_sentence', '## M-1. Redesign gate routing\nImplement the redesigned routing cleanly.  \nM-1 updates `scripts/Df/Harness/Gate/Router.py`, `PreToolUse`, and `arch-auditor` in the `pipeline`.  \n'),
			('f2_child_subheading', '## M-1. Add PolicyEngine\nM-1 supersedes M-2.  \n### Component Design\nAdd `scripts/Df/Harness/Gate/PolicyEngine.py` with `class PolicyEngine` wired into `PreToolUse` and `arch-auditor`.  \n'),
			('f3_extract_budget_gate', '## M-1. Extract budget gate\nExtract the budget gate into `scripts/Df/Harness/Gate/BudgetGate.py` for `PreToolUse` and `arch-auditor` in the `pipeline`.  \n'),
			('f3_create_new_file', '## M-1. New policy gate\nCreate a new file `scripts/Df/Harness/Gate/Policy.py` for `PreToolUse` and `arch-auditor` in the `pipeline`.  \n'),
			('f3_add_pretool_gate', '## M-1. Add gate\nAdd a `PreToolUse` gate in `scripts/Df/Harness/Gate/BudgetGate.py` for `arch-auditor` in the `pipeline`.  \n'),
			('f3_add_blob_link', '## M-1. Add gate\nAdd [BudgetGate.py](https://github.com/dmitry-ai/harness/blob/2026-12-02/scripts/Df/Harness/Gate/BudgetGate.py) for `PreToolUse` and `arch-auditor` in the `pipeline`.  \n'),
			('f3_migrate_move_extend', '## M-1. Migrate PreToolUse enforcement\nMove gate checks from `scripts/Df/Harness/Arch/Enforcement.py` into `scripts/Df/Harness/Arch/PolicyRouter.py`, extend `PreToolUse` and `STOP_GATES`, and delegate validation in the `pipeline` to `arch-auditor`.  \n'),
			('f3_ru_refactor_move', '## M-1. Рефакторинг пайплайна PreToolUse\nОтрефакторить `scripts/Df/Harness/Arch/Enforcement.py`, перенести проверку в `scripts/Df/Harness/Arch/PolicyRouter.py` и интегрировать в `PreToolUse` для `arch-auditor`.  \n'),
		)
		for label, md in bypasses:
			with self.subTest(case=label):
				trig = TriggerClassifier.classify_markdown(md)
				self.assertTrue(trig['triggered'] and trig['significant'], (label, trig))
		self.assertFalse(MarkdownArchProposalSpecification().is_satisfied_by('## M-1. Check\nInspect `scripts/a.py` and `PreToolUse`.  \n', ('code_file', 'hook_registry')))
		with tempfile.TemporaryDirectory() as td:
			ws = _seed_governed_workspace(Path(td).resolve())
			op_m = '#### M-1-1. Inspect StopGate logs\nRead `scripts/Df/Harness/Gate/StopGate.py`, `STOP_GATES`, and `arch-auditor` in the `pipeline`.  \n'
			arch_m = '#### M-1-2. Introduce PolicyEngine\nImplement `scripts/Df/Harness/Gate/PolicyEngine.py` with `class PolicyEngine` in `PreToolUse`.  \n- **Pattern:** `Strategy`  \n- **Category:** `Behavioral`  \n- **Intent:** Encapsulate policy.  \n- **Participants:** `PolicyEngine`  \n- **Collaboration:** Gate delegates to policy.  \n- **Consequences:** Isolates policy changes.  \n'
			doc5_v1 = f'# \U0001d678. Что сделано\nDone.  \n# \U0001d678\U0001d678. Новые проблемы\n## 1. Gate loop\n### 1.1. Метаданные\n```json\n{{"Issue": "https://github.com/dmitry-ai/harness/issues/510"}}\n```\n### 1.2. Описание\nObserved loop.  \n### 1.3. Причины\nCause text.  \n### 1.4. Виновник\nHarness.  \n### 1.5. Способы устранения\n{op_m}{arch_m}### 1.6. План\nDo M-1-2.  \n'
			doc5_v2 = doc5_v1.replace('Inspect StopGate logs', 'Inspect current StopGate logs')
			self.assertEqual(1, len(ResponseUnitDigestSpecification.extract_units(doc5_v1, workspace_root=ws)['leaf_units']))
			prep = ReviewStore.prepare_package(ws, _CONV_ID, kind='response', response_text=doc5_v1)
			raw = json.dumps({'schema_version': 1, 'review_mode': 'falsifier', 'package': prep['package'], 'package_sha256': prep['package_sha256'], 'result': 'approved', 'summary': 'Approved.', 'pattern_checks': [{'pattern': 'Strategy', 'category': 'Behavioral', 'participants_verified': True, 'overengineering_risk': 'low', 'outcome': 'grounded', 'evidence': 'Checked.'}], 'findings': []}).encode('utf-8')
			ReviewStore(ws, auth_fn=lambda *a, **kw: {'final_response_sha256': hashlib.sha256(raw).hexdigest(), 'proof': 'ok'}).record_review(raw, parent_id=_CONV_ID, reviewer_id=_REVIEWER_ID)
			self.assertTrue(Evaluator().evaluate_response(ws, {'conversation_id': _CONV_ID}, doc5_v2)['verified'])
			self.assertFalse(Evaluator().evaluate_response(ws, {'conversation_id': _CONV_ID}, doc5_v2.replace('PolicyEngine', 'OtherEngine'))['verified'])
	# @used-by :mod:`unittest`
	def test_r2_f1_f2_f3_f4_op_nouns_bridges_bold_m_uri_and_list_m11(self) -> None:
		positives = (
			('f1_issue_gate', '## M-1. Extract issue validation gate\nExtract the issue validation gate into `scripts/Df/Harness/Issue/IssueGate.py` for `PreToolUse` and `arch-auditor` in the `pipeline`.  \n'),
			('f1_wire_issue_gate', '## M-1. Wire issue gate into PreToolUse\nWire issue gate into `PreToolUse` in `scripts/Df/Harness/Issue/Gate.py` for `arch-auditor` in the `pipeline`.  \n'),
			('f1_report_validator', '## M-1. Add report validator module\nAdd a new report validator module at `scripts/Df/Harness/Review/ReportValidator.py` for `ANSWER_GATES` and `arch-auditor` in the `pipeline`.  \n'),
			('f1_ru_report_gate', '## M-1. \u0414\u043e\u0431\u0430\u0432\u0438\u0442\u044c \u043d\u043e\u0432\u044b\u0439 \u043e\u0442\u0447\u0451\u0442\u043d\u044b\u0439 \u0433\u0435\u0439\u0442\n\u0414\u043e\u0431\u0430\u0432\u0438\u0442\u044c \u043d\u043e\u0432\u044b\u0439 \u043e\u0442\u0447\u0451\u0442\u043d\u044b\u0439 \u0433\u0435\u0439\u0442 \u0432 `scripts/Df/Harness/Review/ReportGate.py` \u0434\u043b\u044f `ANSWER_GATES` \u0438 `arch-auditor` \u0432 `\u0433\u0435\u0439\u0442`.  \n'),
			('f2_func_call', '## M-1. Extract classify_markdown()\nExtract `classify_markdown()` into `scripts/Df/Harness/Arch/Spec.py` for `PreToolUse` and `arch-auditor` in the `pipeline`.  \n'),
			('f2_dotted_file', '## M-1. Move Enforcement.py logic\nMove `Enforcement.py` checks to `scripts/Df/Harness/Gate/PolicyEngine.py` for `PreToolUse` and `arch-auditor` in the `pipeline`.  \n'),
			('f2_rel_md_link', '## M-1. Add PolicyEngine\nAdd [PolicyEngine.py](scripts/Df/Harness/Gate/PolicyEngine.py) for `PreToolUse` and `arch-auditor` in the `pipeline`.  \n'),
			('f2_wire_code_path', '## M-1. Wire PolicyEngine\nWire `PolicyEngine` into `scripts/Df/Harness/Gate/PreToolRegistry.py` for `PreToolUse` and `arch-auditor` in the `pipeline`.  \n'),
			('f2_wire_adj_noun', '## M-1. Register PolicyGate\nRegister `PolicyGate` in the Harness `pipeline` (`scripts/Df/Harness/Gate/PolicyGate.py`, `PreToolUse`, `arch-auditor`).  \n'),
			('f4_list_m11', '### 1.5. \u0421\u043f\u043e\u0441\u043e\u0431\u044b \u0443\u0441\u0442\u0440\u0430\u043d\u0435\u043d\u0438\u044f\n- **M-1-1:** Redesign gate routing cleanly.\nM-1-1 updates `scripts/Df/Harness/Gate/Router.py`, `PreToolUse`, and `arch-auditor` in the `pipeline`.  \n'),
		)
		for label, md in positives:
			with self.subTest(case=label):
				trig = TriggerClassifier.classify_markdown(md)
				self.assertTrue(trig['triggered'] and trig['significant'], (label, trig))
		self.assertFalse(TriggerClassifier.classify_markdown('### 1.6. \u041f\u043b\u0430\u043d\nM-1-1 inspects `scripts/Df/Harness/Gate/Router.py`, `PreToolUse`, and `arch-auditor` in the `pipeline`.  \n')['triggered'])
		with tempfile.TemporaryDirectory() as td:
			ws = _seed_governed_workspace(Path(td).resolve())
			op_child = '#### M-1-1. Inspect logs\nRead logs.  \n##### Verification\nCheck `scripts/Df/Harness/Gate/StopGate.py`, `STOP_GATES`, and `arch-auditor` in the `pipeline`.  \n'
			op_bold = '#### **M-1-2.** Read bold logs\nInspect `scripts/Df/Harness/Gate/StopGate.py`, `STOP_GATES`, and `arch-auditor` in the `pipeline`.  \n'
			arch_m = '#### M-1-3. Introduce PolicyEngine\nImplement `scripts/Df/Harness/Gate/PolicyEngine.py` with `class PolicyEngine` in `PreToolUse`.  \n'
			doc5 = f'# \U0001d678. \u0427\u0442\u043e \u0441\u0434\u0435\u043b\u0430\u043d\u043e\nDone.  \n# \U0001d678\U0001d678. \u041d\u043e\u0432\u044b\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b\n## 1. Gate\n### 1.1. \u041c\u0435\u0442\u0430\u0434\u0430\u043d\u043d\u044b\u0435\n```json\n{{"Issue": "https://github.com/dmitry-ai/harness/issues/510"}}\n```\n### 1.2. \u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435\nLoop.  \n### 1.3. \u041f\u0440\u0438\u0447\u0438\u043d\u044b\nCause.  \n### 1.4. \u0412\u0438\u043d\u043e\u0432\u043d\u0438\u043a\nHarness.  \n### 1.5. \u0421\u043f\u043e\u0441\u043e\u0431\u044b \u0443\u0441\u0442\u0440\u0430\u043d\u0435\u043d\u0438\u044f\n{op_child}{op_bold}{arch_m}### 1.6. \u041f\u043b\u0430\u043d\nRun.  \n'
			self.assertEqual(1, len(ResponseUnitDigestSpecification.extract_units(doc5, workspace_root=ws)['leaf_units']))
			ws_uri = (ws / 'code/scripts/agent_tools/router.py').as_uri()
			split_bold_uri = f'### **M-1.** Modify router module\nModify `{ws_uri}` directly.  \n### **M-2.** Wire hooks\nWire `Router` into `PreToolUse` and `arch-auditor`.  \n'
			self.assertEqual(2, len(ResponseUnitDigestSpecification.extract_units(split_bold_uri, workspace_root=ws)['leaf_units']))
	# @used-by :mod:`unittest`
	def test_r3_f1_f2_f3_f4_newline_overlap_emphasis_and_update_verbs(self) -> None:
		negatives = (
			('f1_en_issue_nl', '## M-1. Create a GitHub issue\nInspect `scripts/Df/Harness/Gate/StopGate.py`, `STOP_GATES`, and `arch-auditor` in the `pipeline`.  \n'),
			('f1_ru_ticket_nl', '#### M-1-1. \u0421\u043e\u0437\u0434\u0430\u0442\u044c \u0442\u0438\u043a\u0435\u0442\n\u041f\u0440\u043e\u0432\u0435\u0440\u0438\u0442\u044c `scripts/Df/Harness/Gate/StopGate.py`, `STOP_GATES` \u0438 `arch-auditor` \u0432 `\u043f\u0430\u0439\u043f\u043b\u0430\u0439\u043d`.  \n'),
			('f1_en_extract_nl', '## M-1. Extract error logs\nRead `scripts/Df/Harness/Gate/StopGate.py`, `PreToolUse`, and `arch-auditor` in the `pipeline`.  \n'),
			('f1_en_register_nl', '## M-1. Register ticket in tracker\nIn `scripts/Df/Harness/Gate/StopGate.py`, inspect `PreToolUse` and `arch-auditor` in the `pipeline`.  \n'),
			('f1_en_register_period', '## M-1. Register a ticket. In `scripts/Df/Harness/Gate/StopGate.py`, inspect `PreToolUse` and `arch-auditor` in the `pipeline`.  \n'),
			('f2_neg_passive_need', '## M-1. Inspect StopGate\n`scripts/Df/Harness/Gate/StopGate.py` does not need to be refactored in `PreToolUse` for `arch-auditor` in the `pipeline`.  \n'),
			('f4_en_update_issue_nl', '## M-1. Update GitHub issue #123\nInspect `scripts/Df/Harness/Gate/StopGate.py`, `STOP_GATES`, and `arch-auditor` in the `pipeline`.  \n'),
			('f4_en_update_issue_ref', '## M-1. Update GitHub issue referencing `scripts/Df/Harness/Gate/StopGate.py`, `STOP_GATES`, and `arch-auditor` in the `pipeline`.  \n'),
			('f4_ru_update_ticket_nl', '## M-1. \u041e\u0431\u043d\u043e\u0432\u0438\u0442\u044c \u0442\u0438\u043a\u0435\u0442\n\u041f\u0440\u043e\u0432\u0435\u0440\u0438\u0442\u044c `scripts/Df/Harness/Gate/StopGate.py`, `STOP_GATES` \u0438 `arch-auditor` \u0432 `\u043f\u0430\u0439\u043f\u043b\u0430\u0439\u043d`.  \n'),
			('f4_ru_update_ticket_ref', '## M-1. \u041e\u0431\u043d\u043e\u0432\u0438\u0442\u044c \u0442\u0438\u043a\u0435\u0442 \u043f\u043e `scripts/Df/Harness/Gate/StopGate.py`, `STOP_GATES` \u0438 `arch-auditor` \u0432 `\u043f\u0430\u0439\u043f\u043b\u0430\u0439\u043d`.  \n'),
		)
		for label, md in negatives:
			with self.subTest(case=label):
				trig = TriggerClassifier.classify_markdown(md)
				self.assertFalse(trig['triggered'] or trig['significant'], (label, trig))
		positives = (
			('f2_en_neg_swallow', '## M-1. Option A\nKeep StopGate without wrapping it and add `scripts/Df/Harness/Gate/Policy.py` for `PreToolUse` and `arch-auditor` in the `pipeline`.  \n'),
			('f2_ru_neg_swallow', '## M-1. \u0412\u0430\u0440\u0438\u0430\u043d\u0442 \u0410\n\u041e\u0441\u0442\u0430\u0432\u0438\u0442\u044c StopGate \u043d\u0435 \u0438\u0437\u043c\u0435\u043d\u044f\u044f \u0435\u0433\u043e \u0438 \u0434\u043e\u0431\u0430\u0432\u0438\u0442\u044c `scripts/Df/Harness/Gate/Policy.py` \u0434\u043b\u044f `PreToolUse` \u0438 `arch-auditor` \u0432 `\u043f\u0430\u0439\u043f\u043b\u0430\u0439\u043d`.  \n'),
			('f2_op_swallow', '## M-1. Option B\nCreate notes for adding `scripts/Df/Harness/Gate/Policy.py` to `PreToolUse` and `arch-auditor` in the `pipeline`.  \n'),
			('f3_wire_bold_obj', '## M-1. Option C\nWire **PolicyEngine** into `PreToolUse` (`scripts/Df/Harness/Gate/PolicyEngine.py`, `arch-auditor`, `pipeline`).  \n'),
			('f3_wire_under_obj', '## M-1. Option D\nWire __PolicyEngine__ into **PreToolUse** (`scripts/Df/Harness/Gate/PolicyEngine.py`, `arch-auditor`, `pipeline`).  \n'),
			('f3_add_bold_path', '## M-1. Option E\nAdd **scripts/Df/Harness/Gate/PolicyEngine.py** as a new **gate** for `PreToolUse` and `arch-auditor` in the `pipeline`.  \n'),
			('f3_add_bold_gate', '## M-1. Option F\nAdd PolicyEngine as a new **gate** (`scripts/Df/Harness/Gate/PolicyEngine.py`, `PreToolUse`, `arch-auditor`, `pipeline`).  \n'),
			('f3_add_under_gate', '## M-1. Option G\nAdd PolicyEngine as a new __gate__ (`scripts/Df/Harness/Gate/PolicyEngine.py`, `PreToolUse`, `arch-auditor`, `pipeline`).  \n'),
			('f3_backtick_blob_url', '## M-1. Option H\nModify `https://github.com/dmitry-ai/harness/blob/2026-12-02/scripts/Df/Harness/Gate/PolicyGate.py` directly (`PreToolUse`, `arch-auditor`, `pipeline`).  \n'),
			('f4_en_update', '## M-1. Option I\nUpdate `scripts/Df/Harness/Arch/Enforcement.py`, `PreToolUse`, and `STOP_GATES` for `arch-auditor` in the `pipeline`.  \n'),
			('f4_ru_obnovit', '## M-1. \u0412\u0430\u0440\u0438\u0430\u043d\u0442 \u0411\n\u041e\u0431\u043d\u043e\u0432\u0438\u0442\u044c `scripts/Df/Harness/Arch/Enforcement.py`, `PreToolUse` \u0438 `STOP_GATES` \u0434\u043b\u044f `arch-auditor` \u0432 `\u043f\u0430\u0439\u043f\u043b\u0430\u0439\u043d`.  \n'),
			('f4_ru_dorabotat', '## M-1. \u0412\u0430\u0440\u0438\u0430\u043d\u0442 \u0412\n\u0414\u043e\u0440\u0430\u0431\u043e\u0442\u0430\u0442\u044c `scripts/Df/Harness/Arch/Enforcement.py`, `PreToolUse` \u0438 `STOP_GATES` \u0434\u043b\u044f `arch-auditor` \u0432 `\u043f\u0430\u0439\u043f\u043b\u0430\u0439\u043d`.  \n'),
			('f4_en_updating_bold', '## M-1. Option J\nUpdating **scripts/Df/Harness/Arch/Enforcement.py** for `PreToolUse`, `STOP_GATES`, and `arch-auditor` in the `pipeline`.  \n'),
		)
		for label, md in positives:
			with self.subTest(case=label):
				trig = TriggerClassifier.classify_markdown(md)
				self.assertTrue(trig['triggered'] and trig['significant'], (label, trig))
if '__main__' == __name__:
	unittest.main()
