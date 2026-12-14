# 2026-12-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
from __future__ import annotations
from pathlib import Path
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = WT_ROOT / 'scripts'
if str(SCRIPTS_DIR) not in sys.path:
	sys.path.insert(0, str(SCRIPTS_DIR))
from Df.Harness.Arch.Evaluator import Evaluator
from Df.Harness.Arch.ReadOnlyTurnSpecification import ReadOnlyTurnSpecification
from Df.Harness.Arch.ResponseUnitDigestSpecification import ResponseUnitDigestSpecification
from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
_MIXED_TRIAGE_BASE = (
	'# \U0001d678. \u0427\u0442\u043e \u0441\u0434\u0435\u043b\u0430\u043d\u043e\n\n'
	'\u0414\u0438\u0430\u0433\u043d\u043e\u0441\u0442\u0438\u043a\u0430 \u0437\u0430\u0432\u0435\u0440\u0448\u0435\u043d\u0430.  \n\n'
	'# \U0001d678\U0001d678. \u041d\u043e\u0432\u044b\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b\n\n'
	'## 1. \u0421\u0431\u043e\u0439 \u0433\u0435\u043d\u0435\u0440\u0430\u0442\u043e\u0440\u0430\n\n'
	'### 1.1. \u041c\u0435\u0442\u0430\u0434\u0430\u043d\u043d\u044b\u0435\n\n'
	'```json\n'
	'{\n\t"Time": "2026-12-10 03:00:00 UTC+3",\n\t"Issue": null,\n\t"Mode": "triage_only",\n\t"Project": {\n\t\t"Name": "Demo",\n\t\t"Path": "C:/tmp/demo"\n\t}\n}\n'
	'```\n\n'
	'### 1.2. \u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b\n\n'
	'\u0414\u043e\u0441\u043b\u043e\u0432\u043d\u0430\u044f \u0434\u0438\u0430\u0433\u043d\u043e\u0441\u0442\u0438\u043a\u0430: `DOC-4 violation on line 4: multiple sentences on a single line`.  \n\n'
	'### 1.3. \u041f\u0440\u0438\u0447\u0438\u043d\u044b \u0438 \u0432\u043b\u0430\u0434\u0435\u043b\u0435\u0446\n\n'
	'#### 1.3.1. H-1: \u041e\u0448\u0438\u0431\u043a\u0430 \u0433\u0435\u043d\u0435\u0440\u0430\u0442\u043e\u0440\u0430\n'
	# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
	'- \u0421\u0442\u0430\u0442\u0443\u0441: hypothesis  \n'
	'- \u0421\u0443\u0442\u044c: \u0413\u0435\u043d\u0435\u0440\u0430\u0442\u043e\u0440 \u043f\u0438\u0448\u0435\u0442 \u0434\u0432\u0430 \u043f\u0440\u0435\u0434\u043b\u043e\u0436\u0435\u043d\u0438\u044f ([log](https://example.com/log#s1)).  \n'
	'- \u0414\u043e\u0432\u043e\u0434\u044b \u0437\u0430: \u041f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\u0435\u043d\u043e \u0432 \u043a\u043e\u0434\u0435.  \n'
	'- \u0414\u043e\u0432\u043e\u0434\u044b \u043f\u0440\u043e\u0442\u0438\u0432: \u041d\u0435 \u043d\u0430\u0439\u0434\u0435\u043d\u043e.  \n'
	'- \u041f\u0440\u043e\u0432\u0435\u0440\u043a\u0430 \u0434\u043b\u044f \u0432\u0435\u0440\u0438\u0444\u0438\u043a\u0430\u0446\u0438\u0438: \u041f\u0440\u043e\u0432\u0435\u0440\u0438\u0442\u044c \u0432\u044b\u0432\u043e\u0434 \u0433\u0435\u043d\u0435\u0440\u0430\u0442\u043e\u0440\u0430 \u043d\u0430 \u0447\u0438\u0441\u0442\u043e\u043c \u043f\u0440\u043e\u0433\u043e\u043d\u0435.  \n'
	'- \u042d\u043a\u0441\u043f\u0435\u0440\u0442\u043d\u0430\u044f \u043f\u0440\u0430\u0432\u0434\u043e\u043f\u043e\u0434\u043e\u0431\u043d\u043e\u0441\u0442\u044c: 75%.  \n\n'
	'#### 1.3.2. H-2: \u0412\u043d\u0435\u0448\u043d\u044f\u044f \u043f\u0440\u0430\u0432\u043a\u0430\n'
	'- \u0421\u0442\u0430\u0442\u0443\u0441: unverified_check  \n'
	'- \u0421\u0443\u0442\u044c: \u0424\u0430\u0439\u043b \u043f\u0440\u0430\u0432\u0438\u043b\u0438 \u0432\u0440\u0443\u0447\u043d\u0443\u044e ([log](https://example.com/log#s2)).  \n'
	'- \u0414\u043e\u0432\u043e\u0434\u044b \u0437\u0430: \u0412\u043e\u0437\u043c\u043e\u0436\u043d\u043e.  \n'
	'- \u0414\u043e\u0432\u043e\u0434\u044b \u043f\u0440\u043e\u0442\u0438\u0432: \u041d\u0435 \u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\u0435\u043d\u043e.  \n'
	'- \u041f\u0440\u043e\u0432\u0435\u0440\u043a\u0430 \u0434\u043b\u044f \u0432\u0435\u0440\u0438\u0444\u0438\u043a\u0430\u0446\u0438\u0438: \u0421\u0432\u0435\u0440\u0438\u0442\u044c \u0438\u0441\u0442\u043e\u0440\u0438\u044e \u043f\u0440\u0430\u0432\u043e\u043a \u0444\u0430\u0439\u043b\u0430.  \n'
	'- \u042d\u043a\u0441\u043f\u0435\u0440\u0442\u043d\u0430\u044f \u043f\u0440\u0430\u0432\u0434\u043e\u043f\u043e\u0434\u043e\u0431\u043d\u043e\u0441\u0442\u044c: 20%.  \n\n'
	'\u0412\u043b\u0430\u0434\u0435\u043b\u0435\u0446: Demo.  \n\n'
	'### 1.4. \u0412\u0438\u043d\u043e\u0432\u043d\u0438\u043a \u0438 \u043f\u0440\u043e\u043f\u0443\u0441\u043a \u0442\u0435\u0441\u0442\u043e\u0432\n\n'
	'\u041f\u0440\u043e\u0438\u0441\u0445\u043e\u0436\u0434\u0435\u043d\u0438\u0435 \u0438 \u043f\u0440\u043e\u043f\u0443\u0441\u043a \u0432 \u0442\u0435\u0441\u0442\u0430\u0445 \u0437\u0430\u0444\u0438\u043a\u0441\u0438\u0440\u043e\u0432\u0430\u043d\u044b, \u0436\u0443\u0440\u043d\u0430\u043b \u0446\u0435\u043b.  \n'
)
_MIXED_TRIAGE_SOL = (
	'\n### 1.5. \u0421\u043f\u043e\u0441\u043e\u0431\u044b \u0443\u0441\u0442\u0440\u0430\u043d\u0435\u043d\u0438\u044f\n\n'
	'#### 1.5.1. \u0421\u043f\u043e\u0441\u043e\u0431 M-BLOCK-1: \u0418\u0441\u043f\u0440\u0430\u0432\u0438\u0442\u044c \u0433\u0435\u043d\u0435\u0440\u0430\u0442\u043e\u0440\n'
	'- \u0421\u0443\u0442\u044c: \u0418\u0437\u043c\u0435\u043d\u0438\u0442\u044c `scripts/Df/Harness/Project/Intake/IntakeIndexer.py` \u0438 `class IntakeIndexer` \u0432 `PreToolUse`.  \n'
	'- \u0414\u043e\u0432\u043e\u0434\u044b \u0437\u0430: \u0423\u0441\u0442\u0440\u0430\u043d\u044f\u0435\u0442 \u0434\u0435\u0444\u0435\u043a\u0442.  \n'
	'- \u0414\u043e\u0432\u043e\u0434\u044b \u043f\u0440\u043e\u0442\u0438\u0432: \u0422\u0440\u0435\u0431\u0443\u0435\u0442 \u0442\u0435\u0441\u0442\u043e\u0432.  \n'
	'- \u041e\u0446\u0435\u043d\u043a\u0430: 90%.  \n\n'
	'#### 1.5.2. \u0421\u043f\u043e\u0441\u043e\u0431 M-BLOCK-2: \u0420\u0443\u0447\u043d\u0430\u044f \u043f\u0440\u0430\u0432\u043a\u0430\n'
	'- \u0421\u0443\u0442\u044c: \u041f\u0440\u0430\u0432\u0438\u0442\u044c \u0432\u0440\u0443\u0447\u043d\u0443\u044e.  \n'
	'- \u0414\u043e\u0432\u043e\u0434\u044b \u0437\u0430: \u0411\u044b\u0441\u0442\u0440\u043e.  \n'
	'- \u0414\u043e\u0432\u043e\u0434\u044b \u043f\u0440\u043e\u0442\u0438\u0432: \u041d\u0435 \u0441\u0438\u0441\u0442\u0435\u043c\u043d\u043e.  \n'
	'- \u041e\u0446\u0435\u043d\u043a\u0430: 20%.  \n\n'
	'### 1.6. \u041f\u043b\u0430\u043d\n\n'
	'\u0412\u044b\u043f\u043e\u043b\u043d\u0438\u0442\u044c M-BLOCK-1 \u0432 \u0438\u0437\u043e\u043b\u0438\u0440\u043e\u0432\u0430\u043d\u043d\u043e\u043c worktree \u043f\u043e\u0441\u043b\u0435 \u0442\u0435\u0441\u0442\u043e\u0432.  \n'
)
class ReadOnlyTriageAndBlockedTier0ArchTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_readonly_workspace_with_nonempty_cid_and_multiple_open_turns(self) -> None:
		cid_ro = '11111111-2222-4333-8444-555555555551'
		cid_rw = '11111111-2222-4333-8444-555555555552'
		with tempfile.TemporaryDirectory() as td:
			ws = Path(td).resolve()
			tdir = ws / '\ua616/data/turns'
			tdir.mkdir(parents=True)
			(tdir / 'turn-ro.json').write_text(json.dumps({'key': 'turn-ro', 'status': 'open', 'platform': 'antigravity', 'conversation_id': cid_ro, 'native_turn_id': f'ag-{cid_ro}-0'}), encoding='utf-8')
			(tdir / 'turn-rw.json').write_text(json.dumps({'key': 'turn-rw', 'status': 'open', 'platform': 'antigravity', 'conversation_id': cid_rw, 'native_turn_id': f'ag-{cid_rw}-0', 'issue_first_check': {'repos': {'repo': {'production_write_count': 1, 'code_write_count': 1}}}}), encoding='utf-8')
			self.assertTrue(ReadOnlyTurnSpecification.is_zero_code_writes_for_workspace(ws, conversation_id=cid_ro, env={}))
			self.assertTrue(ReadOnlyTurnSpecification.is_zero_code_writes_for_workspace(ws, env={'ANTIGRAVITY_CONVERSATION_ID': cid_ro}))
			self.assertFalse(ReadOnlyTurnSpecification.is_zero_code_writes_for_workspace(ws, conversation_id=cid_rw, env={}))
	# @used-by :mod:`unittest`
	def test_02_mixed_turn_triage_only_with_slots_5_or_6_emits_conflict_and_still_triggers(self) -> None:
		bad_md = _MIXED_TRIAGE_BASE + _MIXED_TRIAGE_SOL
		errs = DfAnalysisValidator(bad_md, mode='auto', turn_context={'allow_triage_only': True}).validate(include_scatter_banner=False)
		self.assertTrue(any(('TRIAGE_ONLY_CONFLICT' in e for e in errs)), errs)
		trig = TriggerClassifier.classify_markdown(bad_md, is_issue=False, is_parent_issue=False)
		self.assertTrue(trig['triggered'], trig)
		self.assertEqual([], DfAnalysisValidator(_MIXED_TRIAGE_BASE, mode='auto', turn_context={'allow_triage_only': True}).validate(include_scatter_banner=False))
	# @used-by :mod:`unittest`
	def test_03_trigger_classifier_detects_localized_m_heading_prefixes(self) -> None:
		for heading in ('### 1.5.1. \u0421\u043f\u043e\u0441\u043e\u0431 M-BLOCK-1: \u041f\u0430\u0442\u0447', '### 4.1. \u041c\u0435\u0442\u043e\u0434 M-1-1: \u041f\u0430\u0442\u0447', '### 4.1. Method M-2: Patch', '- **\u0421\u043f\u043e\u0441\u043e\u0431 M-3:** Patch'):
			with self.subTest(heading=heading):
				md = f'{heading}\n\nImplement `scripts/Df/Harness/Demo.py` with `class DemoEngine` in `PreToolUse` registry.  \n'
				trig = TriggerClassifier.classify_markdown(md, is_issue=False, is_parent_issue=False)
				self.assertTrue(trig['triggered'], trig)
				self.assertIn('method_proposal_with_software_components', trig['reasons'])
	# @used-by :mod:`unittest`
	def test_04_evaluator_runs_tier0_on_blocked_report_without_llm_receipt_or_finding_lock(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / '\ua616/data/arch-reviews').mkdir(parents=True)
			(repo / '\ua616/data/arch-reviews/index.json').write_text(json.dumps({'schema_version': 1, 'approved_subjects': {}, 'approved_modules': {}, 'open_findings': [{'id': 'F-1', 'severity': 'significant', 'status': 'open', 'description': 'Unrelated open code_diff finding', 'subject_kind': 'code_diff', 'parent_id': 'p1'}], 'reviews': []}), encoding='utf-8')
			bad_md = '### 1.5.1. \u0421\u043f\u043e\u0441\u043e\u0431 M-BLOCK-1: \u041f\u0430\u0442\u0447\n\nImplement `scripts/Df/Harness/Demo.py` with `class DemoEngine` in `PreToolUse` registry.  \n'
			bad_res = Evaluator().evaluate_response(repo, {}, bad_md, blocked_report=True, conversation_id='p1')
			self.assertFalse(bad_res['verified'], bad_res)
			self.assertTrue(bad_res['triggered'], bad_res)
			self.assertTrue(any(('MISSING_ARCH_PATTERN_SPEC' in v for v in bad_res['violations'])), bad_res)
			good_md = bad_md + '- **Pattern:** Strategy  \n- **Category:** Behavioral  \n'
			good_res = Evaluator().evaluate_response(repo, {}, good_md, blocked_report=True, conversation_id='p1')
			self.assertTrue(good_res['verified'], good_res)
			self.assertTrue(good_res['triggered'], good_res)
			self.assertFalse(good_res['significant'], good_res)
	# @used-by :mod:`unittest`
	def test_05_localized_m_and_h4_solution_headings_preserve_triage_boundary(self) -> None:
		completed = (
			'# \U0001d678. \u0427\u0442\u043e \u0441\u0434\u0435\u043b\u0430\u043d\u043e\n\n'
			'## 1.1. \u0421\u043f\u043e\u0441\u043e\u0431 M-1-1: \u041f\u0430\u0442\u0447\n\n'
			'Implemented `scripts/Df/Harness/Demo.py` with `class DemoEngine` in `PreToolUse` registry for https://github.com/dmitry-ai/harness/issues/659.  \n'
		)
		ext = ResponseUnitDigestSpecification.extract_units(completed)
		self.assertTrue(any((d.get('has_proposal_markers') for d in ext['unit_details'])), ext['unit_details'])
		cases = (
			('Method M-BLOCK-1', '\n#### 1.4.1. Method M-BLOCK-1: Patch\n\nImplement `scripts/Df/Harness/Demo.py` with `class DemoEngine` in `PreToolUse` registry.  \n', True, True),
			('\u0421\u043f\u043e\u0441\u043e\u0431\u044b \u0443\u0441\u0442\u0440\u0430\u043d\u0435\u043d\u0438\u044f', '\n#### 1.4.1. \u0421\u043f\u043e\u0441\u043e\u0431\u044b \u0443\u0441\u0442\u0440\u0430\u043d\u0435\u043d\u0438\u044f\n\n- **\u0421\u043f\u043e\u0441\u043e\u0431 M-BLOCK-1:** Implement `scripts/Df/Harness/Demo.py` with `class DemoEngine` in `PreToolUse` registry.  \n', True, True),
			('Solutions', '\n#### 1.4.1. Solutions\n\n- **Method M-BLOCK-1:** Implement `scripts/Df/Harness/Demo.py` with `class DemoEngine` in `PreToolUse` registry.  \n', True, True),
			('Recommended Plan', '\n#### 1.4.1. Recommended Plan\n\nApply `scripts/Df/Harness/Demo.py` with `class DemoEngine` in `PreToolUse` registry.  \n', False, False),
			('Target Architecture', '\n#### 1.4.1. Target Architecture\n\nDefine `scripts/Df/Harness/Demo.py` with `class DemoEngine` in `PreToolUse` registry.  \n', True, True),
		)
		for marker, tail, check_trigger, check_units in cases:
			with self.subTest(marker=marker):
				md = _MIXED_TRIAGE_BASE + tail
				self.assertIn(marker, TriageIssuePolicy.strip_triage_only_problem_blocks(md))
				c_errs = DfAnalysisValidator(md, mode='auto', turn_context={'allow_triage_only': True}).validate(include_scatter_banner=False)
				self.assertTrue(any(('TRIAGE_ONLY_CONFLICT' in e for e in c_errs)), c_errs)
				if check_trigger:
					self.assertTrue(TriggerClassifier.classify_markdown(md, is_issue=False, is_parent_issue=False)['triggered'])
				if check_units:
					m_ext = ResponseUnitDigestSpecification.extract_units(md)
					self.assertTrue(any((marker in d.get('heading', '') for d in m_ext['unit_details'])), m_ext['unit_details'])
	# @used-by :mod:`unittest`
	def test_06_triage_h3_domain_titles_and_h4_hypotheses_avoid_false_positive_conflicts(self) -> None:
		valid_cases = (
			_MIXED_TRIAGE_BASE.replace('### 1.2. \u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b', '### 1.2. \u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435 \u0441\u0431\u043e\u044f \u043c\u0435\u0442\u043e\u0434\u0430 \u0430\u0432\u0442\u043e\u0440\u0438\u0437\u0430\u0446\u0438\u0438').replace('### 1.3. \u041f\u0440\u0438\u0447\u0438\u043d\u044b \u0438 \u0432\u043b\u0430\u0434\u0435\u043b\u0435\u0446', '### 1.3. \u041f\u0440\u0438\u0447\u0438\u043d\u044b \u0441\u0431\u043e\u044f \u043f\u043b\u0430\u043d\u0438\u0440\u043e\u0432\u0449\u0438\u043a\u0430'),
			_MIXED_TRIAGE_BASE.replace('### 1.2. \u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b', '### 1.2. \u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435 \u043f\u043b\u0430\u043d\u0430 \u043c\u0438\u0433\u0440\u0430\u0446\u0438\u0438'),
			_MIXED_TRIAGE_BASE.replace('H-1: \u041e\u0448\u0438\u0431\u043a\u0430 \u0433\u0435\u043d\u0435\u0440\u0430\u0442\u043e\u0440\u0430', 'H-1: Payment method misconfiguration').replace('H-2: \u0412\u043d\u0435\u0448\u043d\u044f\u044f \u043f\u0440\u0430\u0432\u043a\u0430', 'H-2: \u0421\u0431\u043e\u0439 \u043f\u043b\u0430\u043d\u0438\u0440\u043e\u0432\u0449\u0438\u043a\u0430 \u0437\u0430\u0434\u0430\u0447'),
			_MIXED_TRIAGE_BASE + ''.join((f'\n#### 1.4.{n}. \u0414\u0435\u0442\u0430\u043b\u0438 \u0441\u0442\u0435\u043a\u0430 {n}\n\n\u0422\u0440\u0430\u0441\u0441\u0438\u0440\u043e\u0432\u043a\u0430 \u0431\u0435\u0437 \u0440\u0435\u0448\u0435\u043d\u0438\u0439.  \n' for n in range(1, 6))),
		)
		for idx, md in enumerate(valid_cases, 1):
			with self.subTest(case=idx):
				self.assertEqual([], DfAnalysisValidator(md, mode='auto', turn_context={'allow_triage_only': True}).validate(include_scatter_banner=False))
				self.assertNotIn('DOC-4 violation', TriageIssuePolicy.strip_triage_only_problem_blocks(md))
		disguised = _MIXED_TRIAGE_BASE.replace('### 1.2. \u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b', '### 1.2. \u0421\u043f\u043e\u0441\u043e\u0431\u044b \u0443\u0441\u0442\u0440\u0430\u043d\u0435\u043d\u0438\u044f')
		d_errs = DfAnalysisValidator(disguised, mode='auto', turn_context={'allow_triage_only': True}).validate(include_scatter_banner=False)
		self.assertTrue(any(('TRIAGE_ONLY_CONFLICT' in e for e in d_errs)), d_errs)
		self.assertIn('\u0421\u043f\u043e\u0441\u043e\u0431\u044b \u0443\u0441\u0442\u0440\u0430\u043d\u0435\u043d\u0438\u044f', TriageIssuePolicy.strip_triage_only_problem_blocks(disguised))
	# @used-by :mod:`unittest`
	def test_07_compound_h3_list_m_proposals_and_tilde_fence_roundtrip_parity(self) -> None:
		compound_titles = (
			('### 1.4. \u0412\u0438\u043d\u043e\u0432\u043d\u0438\u043a \u0438 \u043f\u0440\u043e\u043f\u0443\u0441\u043a \u0442\u0435\u0441\u0442\u043e\u0432', '### 1.4. Culprit and Target Architecture'),
			('### 1.2. \u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b', '### 1.2. \u0421\u043f\u043e\u0441\u043e\u0431\u044b \u0443\u0441\u0442\u0440\u0430\u043d\u0435\u043d\u0438\u044f \u043f\u0440\u0438\u0447\u0438\u043d\u044b \u0441\u0431\u043e\u044f'),
			('### 1.4. \u0412\u0438\u043d\u043e\u0432\u043d\u0438\u043a \u0438 \u043f\u0440\u043e\u043f\u0443\u0441\u043a \u0442\u0435\u0441\u0442\u043e\u0432', '### 1.4. \u0412\u0438\u043d\u043e\u0432\u043d\u0438\u043a \u0438 \u0441\u043f\u043e\u0441\u043e\u0431\u044b \u0443\u0441\u0442\u0440\u0430\u043d\u0435\u043d\u0438\u044f'),
			('### 1.3. \u041f\u0440\u0438\u0447\u0438\u043d\u044b \u0438 \u0432\u043b\u0430\u0434\u0435\u043b\u0435\u0446', '### 1.3. \u041f\u0440\u0438\u0447\u0438\u043d\u044b \u0438 \u043f\u043b\u0430\u043d \u0443\u0441\u0442\u0440\u0430\u043d\u0435\u043d\u0438\u044f'),
			('### 1.2. \u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b', '### 1.2. Solution Description'),
			('### 1.4. \u0412\u0438\u043d\u043e\u0432\u043d\u0438\u043a \u0438 \u043f\u0440\u043e\u043f\u0443\u0441\u043a \u0442\u0435\u0441\u0442\u043e\u0432', '### 1.4. Root Cause Remediation Plan'),
			('### 1.4. \u0412\u0438\u043d\u043e\u0432\u043d\u0438\u043a \u0438 \u043f\u0440\u043e\u043f\u0443\u0441\u043a \u0442\u0435\u0441\u0442\u043e\u0432', '### 1.4. Architecture Description'),
			('### 1.4. \u0412\u0438\u043d\u043e\u0432\u043d\u0438\u043a \u0438 \u043f\u0440\u043e\u043f\u0443\u0441\u043a \u0442\u0435\u0441\u0442\u043e\u0432', '### 1.4. \u041f\u043b\u0430\u043d \u0443\u0441\u0442\u0440\u0430\u043d\u0435\u043d\u0438\u044f \u043f\u0440\u0438\u0447\u0438\u043d\u044b'),
		)
		for old_h, new_h in compound_titles:
			with self.subTest(heading=new_h):
				md = _MIXED_TRIAGE_BASE.replace(old_h, new_h)
				self.assertIn(new_h, TriageIssuePolicy.strip_triage_only_problem_blocks(md))
				errs = DfAnalysisValidator(md, mode='auto', turn_context={'allow_triage_only': True}).validate(include_scatter_banner=False)
				self.assertTrue(any(('TRIAGE_ONLY_CONFLICT' in e for e in errs)), errs)
		list_prop = _MIXED_TRIAGE_BASE + '\n- **\u0421\u043f\u043e\u0441\u043e\u0431 M-BLOCK-1:** Implement `scripts/Df/Harness/Demo.py` with `class DemoEngine` in `PreToolUse` registry.  \n'
		self.assertIn('M-BLOCK-1', TriageIssuePolicy.strip_triage_only_problem_blocks(list_prop))
		self.assertTrue(TriggerClassifier.classify_markdown(list_prop, is_issue=False, is_parent_issue=False)['triggered'])
		self.assertTrue(any(('TRIAGE_ONLY_CONFLICT' in e for e in DfAnalysisValidator(list_prop, mode='auto', turn_context={'allow_triage_only': True}).validate(include_scatter_banner=False))))
		completed_list = '# \U0001d678. \u0427\u0442\u043e \u0441\u0434\u0435\u043b\u0430\u043d\u043e\n\n## 1.1. \u041e\u0431\u043d\u043e\u0432\u043b\u0435\u043d\u0438\u0435\n\n- **\u0421\u043f\u043e\u0441\u043e\u0431 M-1-1:** Implement `scripts/Df/Harness/Demo.py` with `class DemoEngine` in `PreToolUse` registry for https://github.com/dmitry-ai/harness/issues/659.  \n'
		c_ext = ResponseUnitDigestSpecification.extract_units(completed_list)
		self.assertTrue(any((d.get('has_proposal_markers') for d in c_ext['unit_details'])), c_ext['unit_details'])
		tilde_quoted = _MIXED_TRIAGE_BASE + '\n~~~markdown\n### 1.5. \u0421\u043f\u043e\u0441\u043e\u0431\u044b \u0443\u0441\u0442\u0440\u0430\u043d\u0435\u043d\u0438\u044f\n~~~\n'
		self.assertEqual([], DfAnalysisValidator(tilde_quoted, mode='auto', turn_context={'allow_triage_only': True}).validate(include_scatter_banner=False))
		self.assertNotIn('DOC-4 violation', TriageIssuePolicy.strip_triage_only_problem_blocks(tilde_quoted))
	# @used-by :mod:`unittest`
	def test_08_trailing_blank_lines_and_commonmark_tilde_four_backtick_fences(self) -> None:
		for raw in ('Status: triage_only\n\n', '# \U0001d678\U0001d678. \u041d\u043e\u0432\u044b\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b\n\ntriage_only\n\n', _MIXED_TRIAGE_BASE + '\n\n'):
			TriageIssuePolicy.strip_triage_only_problem_blocks(raw)
			TriggerClassifier.classify_markdown(raw, is_issue=False, is_parent_issue=False)
			Evaluator().evaluate_response(None, {}, raw, blocked_report=True)
		for fence_open, fence_close in (('~~~markdown', '~~~'), ('````markdown\n```', '```\n````')):
			with self.subTest(fence=fence_open):
				triage_arch_quote = _MIXED_TRIAGE_BASE + f'\n{fence_open}\n## Architecture (Software Design Patterns)\nImplement `scripts/Df/Harness/Demo.py` with `class DemoEngine` in `PreToolUse` registry.\n{fence_close}\n'
				self.assertFalse(TriageIssuePolicy.has_architecture_section(triage_arch_quote))
				self.assertEqual([], DfAnalysisValidator(triage_arch_quote, mode='auto', turn_context={'allow_triage_only': True}).validate(include_scatter_banner=False))
				self.assertNotIn('DOC-4 violation', TriageIssuePolicy.strip_triage_only_problem_blocks(triage_arch_quote))
				self.assertFalse(TriggerClassifier.classify_markdown(triage_arch_quote, is_issue=False, is_parent_issue=False)['triggered'])
				self.assertEqual([], ResponseUnitDigestSpecification.extract_units(triage_arch_quote)['unit_details'])
				non_triage_quote = f'# \U0001d678\U0001d678. \u041d\u043e\u0432\u044b\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b\n\n## 1. \u0421\u0431\u043e\u0439\n\n### 1.2. \u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435\n\n{fence_open}\nStatus: triage_only\n```json\n{{"Mode": "triage_only"}}\n```\n{fence_close}\n'
				self.assertFalse(TriageIssuePolicy.is_triage_only_text(non_triage_quote))
				self.assertIn('## 1. \u0421\u0431\u043e\u0439', TriageIssuePolicy.strip_triage_only_problem_blocks(non_triage_quote))
				completed_quote = f'# \U0001d678. \u0427\u0442\u043e \u0441\u0434\u0435\u043b\u0430\u043d\u043e\n\n## 1.1. \u041e\u0431\u043d\u043e\u0432\u043b\u0435\u043d\u0438\u0435\n\n{fence_open}\n- **\u0421\u043f\u043e\u0441\u043e\u0431 M-1-1:** Implement `scripts/Df/Harness/Demo.py` with `class DemoEngine` in `PreToolUse` registry.\n{fence_close}\n'
				self.assertFalse(TriggerClassifier.classify_markdown(completed_quote, is_issue=False, is_parent_issue=False)['triggered'])
				self.assertEqual([], ResponseUnitDigestSpecification.extract_units(completed_quote)['unit_details'])
if '__main__' == __name__:
	unittest.main()
