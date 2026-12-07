# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :mod:`unittest`
class HeadingNumberingTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_commonmark_fence_frontmatter_and_indentation(self) -> None:
		from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
		unclosed_fm = '---\n# Unnumbered Heading\nText.  \n'
		roots_unclosed = HeadingTreeParser(unclosed_fm).parse()
		self.assertEqual(1, len(roots_unclosed))
		self.assertEqual('Unnumbered Heading', roots_unclosed[0].title)
		hr_wrapped = '---\n# Between Rules\n---\n'
		roots_hr = HeadingTreeParser(hr_wrapped).parse()
		self.assertEqual(1, len(roots_hr))
		self.assertEqual('Between Rules', roots_hr[0].title)
		valid_fm = '---\ntrigger: always_on\ndescription: "demo"\n---\n# 1. Valid\n'
		roots_fm = HeadingTreeParser(valid_fm).parse()
		self.assertEqual(['1. Valid'], [n.title for n in roots_fm])
		nested_fence = '````markdown\n```markdown\n# Leaked Heading\n```\n````\n# 1. Real\n'
		roots_nf = HeadingTreeParser(nested_fence).parse()
		self.assertEqual(['1. Real'], [n.title for n in roots_nf])
		info_fence = '```md\n```python\n# Still Inside Fence\n```\n# 1. After Fence\n'
		roots_if = HeadingTreeParser(info_fence).parse()
		self.assertEqual(['1. After Fence'], [n.title for n in roots_if])
		indented = '    # Indented Code Comment\n   # 1. Three Spaces Valid ###\n'
		roots_ind = HeadingTreeParser(indented).parse()
		self.assertEqual(['1. Three Spaces Valid'], [n.title for n in roots_ind])
	# @used-by :mod:`unittest`
	def test_02_roman_part_grammar_and_annex_state_machine(self) -> None:
		from Df.Harness.Grounding.HeadingNumberingSpecification import HeadingNumberingSpecification
		from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
		self.assertEqual([], HeadingNumberingSpecification(HeadingTreeParser('Short prose without headings.  \n').parse()).validate())
		art_2725 = '# I. Analysis\n## 1\n## 2\n### 2.1\n#### 2.1.1\n### 2.2\n# II. Recommendations\n## 1\n### 1.1\n'
		self.assertEqual([], HeadingNumberingSpecification(HeadingTreeParser(art_2725).parse()).validate())
		spine_6567 = '# \U0001d678\n## 1\n# \U0001d678/\U0001d434. The recommended server\n## 1. RAM\n## 2. Storage\n# \U0001d678\U0001d678. My caching architecture\n# \U0001d678\U0001d678\U0001d678. The sales drop\n## 1\n### 1.1. 2025\n'
		self.assertEqual([], HeadingNumberingSpecification(HeadingTreeParser(spine_6567).parse()).validate())
		doc5_rom = '# \U0001d678. \u0420\u0430\u0437\u0431\u043e\u0440\n## 0. \u041c\u0435\u0442\u0430\u0434\u0430\u043d\u043d\u044b\u0435\n## 1. \u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435\n## 2. \u041f\u0440\u0438\u0447\u0438\u043d\u044b\n### 2.1. H-1-1. Cause\n## 3. \u0418\u0441\u0442\u043e\u0447\u043d\u0438\u043a\n## 4. \u0420\u0435\u0448\u0435\u043d\u0438\u044f\n### 4.1. M-1-1. Fix\n'
		self.assertEqual([], HeadingNumberingSpecification(HeadingTreeParser(doc5_rom).parse()).validate())
		bad_cases = (
			('# I fixed the bug\n', 'HEADING_ID_MISSING'),
			('# I. First\n# \U0001d678\U0001d678. Mixed script\n', 'HEADING_FAMILY_MISMATCH'),
			('# I/A. Orphan annex\n', 'HEADING_SEQUENCE_GAP'),
			('# I. Base\n# I/B. Skipped annex\n', 'HEADING_SEQUENCE_GAP'),
			('# I. Base\n# II/A. Annex without base II\n', 'HEADING_SEQUENCE_GAP'),
			('# IIII. Invalid Roman\n', 'HEADING_ID_MISSING'),
			('# I. Base\n### 1.1. Skipped H2\n', 'HEADING_LEVEL_SKIP'),
			('## 1. Missing H1\n', 'HEADING_ROOT_LEVEL'),
		)
		for md, code in bad_cases:
			errs = HeadingNumberingSpecification(HeadingTreeParser(md).parse()).validate()
			self.assertTrue(any((code in e for e in errs)), (md, code, errs))
	# @used-by :mod:`unittest`
	def test_03_arabic_decimal_grammar_and_non_match_boundaries(self) -> None:
		from Df.Harness.Grounding.HeadingNumberingSpecification import HeadingNumberingSpecification
		from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
		ok_arabic = '# 1\n## 1.1\n### 1.1.1 (4)\n## 1.2 (3 items)\n# 2. \u041f\u0440\u043e\u0431\u043b\u0435\u043c\u0430\n# 3\n'
		self.assertEqual([], HeadingNumberingSpecification(HeadingTreeParser(ok_arabic).parse()).validate())
		ok_doc5_ar = '# 1. \u0420\u0430\u0437\u0431\u043e\u0440\n## 1.0. \u041c\u0435\u0442\u0430\u0434\u0430\u043d\u043d\u044b\u0435\n## 1.1. \u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435\n## 1.2. \u041f\u0440\u0438\u0447\u0438\u043d\u044b\n### 1.2.1. H-1-1. Cause\n'
		self.assertEqual([], HeadingNumberingSpecification(HeadingTreeParser(ok_doc5_ar).parse()).validate())
		ok_mixed_ar = '# 1. \u0427\u0442\u043e \u0441\u0434\u0435\u043b\u0430\u043d\u043e\n## 1.1. \u0418\u0442\u043e\u0433\n# 2. \u041d\u043e\u0432\u044b\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b\n## 2.1. \u0421\u0431\u043e\u0439\n### 2.1.1. \u041c\u0435\u0442\u0430\u0434\u0430\u043d\u043d\u044b\u0435\n### 2.1.2. \u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435\n### 2.1.3. \u041f\u0440\u0438\u0447\u0438\u043d\u044b\n#### 2.1.3.1. H-1-1. Cause\n'
		self.assertEqual([], HeadingNumberingSpecification(HeadingTreeParser(ok_mixed_ar).parse()).validate())
		bad_cases = (
			('# 2026-12-07 Report\n', 'HEADING_ID_MISSING'),
			('# 1.5x speedup\n', 'HEADING_ID_MISSING'),
			('# 100% pass\n', 'HEADING_ID_MISSING'),
			('# 01. Leading zero\n', 'HEADING_ID_MISSING'),
			('# \u0420\u0430\u0437\u0431\u043e\u0440 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b \u00a71: \u0421\u0431\u043e\u0439\n## 0. \u041c\u0435\u0442\u0430\u0434\u0430\u043d\u043d\u044b\u0435\n', 'HEADING_ID_MISSING'),
			('# 1. First\n## 1.1. Sub\n### H-1-1: Unnumbered hyp\n', 'HEADING_ID_MISSING'),
			('# 1. First\n# II. Mixed family\n', 'HEADING_FAMILY_MISMATCH'),
			('# 1. First\n## 2.1. Wrong parent\n', 'HEADING_PARENT_PREFIX_MISMATCH'),
			('# 1. First\n# 3. Gap\n', 'HEADING_SEQUENCE_GAP'),
		)
		for md, code in bad_cases:
			errs = HeadingNumberingSpecification(HeadingTreeParser(md).parse()).validate()
			self.assertTrue(any((code in e for e in errs)), (md, code, errs))
	# @used-by :mod:`unittest`
	def test_04_doc5_schemas_and_non_hijack_general_numbered_answers(self) -> None:
		from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
		from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
		from Df.Harness.Grounding.MixedTurnProblemSchema import MixedTurnProblemSchema
		from Df.Harness.Grounding.StandaloneProblemSchema import StandaloneProblemSchema
		ar_track = '# 1. Track one\n## 1.0. Metadata\n```json\n{"Time":"2026-12-07","Issue":null,"Project":{"Name":"H","Path":"C:/w"}}\n```\n## 1.1. Description\nError: `exit 1`.  \n## 1.2. Causes\n### 1.2.1. H-1-1. A\n## 1.3. Source\nHarness.  \n## 1.4. Solutions\n### 1.4.1. M-1-1. B\n'
		ext_ar = StandaloneProblemSchema(HeadingTreeParser(ar_track).parse()).extract()
		self.assertEqual([], ext_ar['errors'])
		self.assertEqual(1, len(ext_ar['blocks']))
		self.assertEqual({0, 1, 2, 3, 4}, set(ext_ar['blocks'][0]['sections']))
		flat_h1 = '# 0. Metadata\n# 1. Description\n# 2. Causes\n# 3. Source\n# 4. Solutions\n'
		ext_flat = StandaloneProblemSchema(HeadingTreeParser(flat_h1).parse()).extract()
		self.assertTrue(any(('Flat level-1' in e for e in ext_flat['errors'])), ext_flat)
		for general_md in ('# I. Overview\n## 1. Problem Statement\nSummary.  \n## 2. Proposed Plan\nSteps.  \n', '# 1. Problem Statement\nSummary.  \n# 2. Summary\nDone.  \n', '# 1. Overview\n## 1.1. Problem Statement\nSummary.  \n## 1.2. Target Plan\nSteps.  \n'):
			self.assertEqual([], DfAnalysisValidator(general_md, mode='auto').validate(), general_md)
		mixed_ar = '# 1. \u0427\u0442\u043e \u0441\u0434\u0435\u043b\u0430\u043d\u043e\n## 1.1. \u0420\u0435\u0437\u0443\u043b\u044c\u0442\u0430\u0442\nDone.  \n# 2. \u041d\u043e\u0432\u044b\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b\n## 2.1. \u0414\u0435\u0444\u0435\u043a\u0442\n### 2.1.1. \u041c\u0435\u0442\u0430\u0434\u0430\u043d\u043d\u044b\u0435\n```json\n{"Time":"t","Issue":null,"Project":{"Name":"H","Path":"C:/w"}}\n```\n### 2.1.2. \u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435\n`err`  \n### 2.1.3. \u041f\u0440\u0438\u0447\u0438\u043d\u044b\n#### 2.1.3.1. H-1-1. A\n### 2.1.4. \u0412\u0438\u043d\u043e\u0432\u043d\u0438\u043a\nDetailed culprit provenance and Journal integrity audit.  \n### 2.1.5. \u0421\u043f\u043e\u0441\u043e\u0431\u044b \u0443\u0441\u0442\u0440\u0430\u043d\u0435\u043d\u0438\u044f\n#### 2.1.5.1. M-1-1. Fix\n### 2.1.6. \u0420\u0435\u043a\u043e\u043c\u0435\u043d\u0434\u0443\u0435\u043c\u044b\u0439 \u043f\u043b\u0430\u043d\nConcrete plan referencing open parent issue.  \n'
		mx_roots = HeadingTreeParser(mixed_ar).parse()
		mx_ext = MixedTurnProblemSchema(mx_roots).extract()
		self.assertEqual([], mx_ext['errors'])
		self.assertEqual({1, 2, 3, 4, 5, 6}, set(mx_ext['blocks'][0]['slots']))
		self.assertTrue(bool(MixedTurnProblemSchema(mx_roots).extract_node_map()['sol_containers']))
	# @used-by :mod:`unittest`
	def test_05_arch_grounding_cli_review_workflow_consumer_roundtrip(self) -> None:
		from Df.Harness.Arch.ParadigmInvariantSpecification import ParadigmInvariantSpecification
		from Df.Harness.Arch.ResponseUnitDigestSpecification import ResponseUnitDigestSpecification
		from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
		from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
		from Df.Harness.Grounding.CliCommandAuditor import CliCommandAuditor
		from Df.Harness.Grounding.HeadingNumberingSpecification import HeadingNumberingSpecification
		from Df.Harness.Grounding.ScatterBannerAuditor import ScatterBannerAuditor
		from Df.Harness.lib.blocked_report_ops import dfh_has_forbidden_stage_heading
		from Df.Harness.lib.grounding_md import dfh_parse_explicit_items
		ar_prop = '# 1. \u0427\u0442\u043e \u0441\u0434\u0435\u043b\u0430\u043d\u043e\n## 1.1. Done\nOK.  \n# 2. \u041d\u043e\u0432\u044b\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b\n## 2.1. Gate\n### 2.1.5. \u0421\u043f\u043e\u0441\u043e\u0431\u044b\n#### 2.1.5.1. M-1-1. Refactor `scripts/Df/Harness/Gate/AnswerChecksGate.py` class `AnswerChecksGate` in `ANSWER_GATES`\nImplement `scripts/Df/Harness/Grounding/HeadingNumberingSpecification.py` in `ANSWER_GATES` and `STOP_GATES`.  \n'
		hyps, mets = dfh_parse_explicit_items('### 2.1. H-1-1. Cause\nBody.  \n#### 1.5.1. M-1-1. Fix\nBody.  \n')
		self.assertEqual(1, len(hyps))
		self.assertEqual(1, len(mets))
		trig = TriggerClassifier.classify_markdown(ar_prop)
		self.assertTrue(trig['triggered'] and trig['significant'], trig)
		units = ResponseUnitDigestSpecification.extract_units(ar_prop)
		self.assertTrue(units['unit_details'], units)
		self.assertTrue(any(('new_problems' == u['section_origin'] and u['has_proposal_markers'] for u in units['unit_details'])), units)
		uni_rom = ar_prop.replace('# 1. ', '# \u2160. ').replace('# 2. ', '# \u2161. ').replace('## 1.1.', '## 1.').replace('## 2.1.', '## 1.').replace('### 2.1.5.', '### 1.5.').replace('#### 2.1.5.1.', '#### 1.5.1.')
		units_ur = ResponseUnitDigestSpecification.extract_units(uni_rom)
		self.assertTrue(any(('new_problems' == u['section_origin'] for u in units_ur['unit_details'])), units_ur)
		triage_bad = '# 2. \u041d\u043e\u0432\u044b\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b\n## 2.1. Bug\n### 2.1.1. \u041c\u0435\u0442\u0430\u0434\u0430\u043d\u043d\u044b\u0435\n```json\n{"Mode":"triage_only"}\n```\n### 2.1.5. Approaches\nPatch `scripts/a.py`.  \n'
		self.assertIn('2.1.5. Approaches', TriageIssuePolicy.strip_triage_only_problem_blocks(triage_bad))
		self.assertTrue(bool(ScatterBannerAuditor('# 1. Overview\n## 1.1. Recommendation\nMove files into `%LOCALAPPDATA%\\x`.  \n').audit()))
		turn_live = {'turn_id': 'ag-live-0'}
		self.assertTrue(bool(CliCommandAuditor('# I. Ops\n## 1. Run\n### 1.2. Step\nRun `python harness.py worktree-land C:/work/repo`.  \n', turn=turn_live).audit()))
		self.assertTrue(bool(CliCommandAuditor('# 1. Run\nRun `python harness.py worktree-land C:/work/repo`.  \n', turn=turn_live).audit()))
		ar_desc = '# 1. \u0427\u0442\u043e \u0441\u0434\u0435\u043b\u0430\u043d\u043e\n## 1.1. Done\nOK.  \n# 2. \u041d\u043e\u0432\u044b\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b\n## 2.1. Fail\n### 2.1.2. \u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435\nCommand `python harness.py worktree-land C:/work/repo` ran.  \n'
		self.assertEqual([], CliCommandAuditor(ar_desc, turn=turn_live).audit())
		p_md = '# 1. Paradigm Matrix\n## 1.1. Opt A\n- Boundary class: `declarative_policy_spec`\n## 1.2. Opt B\n- Boundary class: `static_compile_time_verifier`\n## 1.3. Opt C\n- Boundary class: `event_receipt_ledger`\n# 2. System Invariants\n- `source_of_truth_boundary`: `satisfied` — Single canonical specification handles parsing cleanly.\n- `external_spec_conformance`: `satisfied` — Strictly follows CommonMark fence and heading rules.\n- `producer_consumer_roundtrip`: `satisfied` — All consumers share the exact same token parser.\n- `liveness_no_self_lock`: `satisfied` — Runs in memory with zero locks or subprocesses.\n- `runtime_budget`: `satisfied` — Single pass takes under one millisecond in memory.\n'
		self.assertTrue(ParadigmInvariantSpecification.evaluate('design', p_md, strict=True)['valid'])
		self.assertTrue(dfh_has_forbidden_stage_heading('# I. Client Identification\nText.  \n'))
		self.assertTrue(dfh_has_forbidden_stage_heading('## 1.1. Solution Methods\nText.  \n'))
		self.assertTrue(HeadingNumberingSpecification.has_heading_title('# 1. Red Flags\nNone.  \n', r'Red\s+Flags'))
		self.assertTrue(HeadingNumberingSpecification.has_heading_title('## 1.1. Red Flags\nNone.  \n', r'Red\s+Flags'))
	# @used-by :mod:`unittest`
	def test_06_evaluator_strips_metadata_and_persists_runner_check(self) -> None:
		from Df.Harness.Grounding.HeadingNumberingEvaluator import HeadingNumberingEvaluator
		good = '```json\n{"Time": {"Request": "2026-12-07 00:00:00 UTC+3"}}\n```\n\n# 1. Summary\n## 1.1. Details\nAll clear.  \n'
		self.assertTrue(HeadingNumberingEvaluator(good).evaluate()['verified'])
		bad = '# \u0420\u0430\u0437\u0431\u043e\u0440 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b \u00a71: \u0421\u0431\u043e\u0439\n## 0. \u041c\u0435\u0442\u0430\u0434\u0430\u043d\u043d\u044b\u0435\n'
		res_bad = HeadingNumberingEvaluator(bad).evaluate()
		self.assertFalse(res_bad['verified'])
		self.assertTrue(any(('HEADING_ID_MISSING' in v for v in res_bad['violations'])), res_bad)
		failed: list[tuple[str, str]] = []
		r_bad = SimpleNamespace(response=bad, value={}, _fail_gate=lambda g, d: failed.append((g, d)))
		HeadingNumberingEvaluator.check_runner(r_bad)
		self.assertFalse(r_bad.value['heading_numbering_check']['verified'])
		self.assertEqual('heading_numbering', failed[0][0])
	# @used-by :mod:`unittest`
	def test_07_explicit_items_strip_commonmark_closing_hashes(self) -> None:
		from Df.Harness.lib.grounding_md import dfh_parse_explicit_items
		hyps, mets = dfh_parse_explicit_items('### 2.1. H-1-1. Cause ###\nEvidence.  \n#### 1.5.1. M-1-1. Fix ####\nPlan.  \n')
		self.assertEqual('2.1. H-1-1. Cause', hyps[0][0])
		self.assertEqual('1.5.1. M-1-1. Fix', mets[0][0])
	# @used-by :mod:`unittest`
	def test_08_response_unit_digest_completed_work_proposal_markers(self) -> None:
		from Df.Harness.Arch.ResponseUnitDigestSpecification import ResponseUnitDigestSpecification
		done_prop = '# 1. \u0427\u0442\u043e \u0441\u0434\u0435\u043b\u0430\u043d\u043e\n## 1.1. M-1-1. Refactor `scripts/Df/Harness/Gate/AnswerChecksGate.py` class `AnswerChecksGate` in `ANSWER_GATES`\nImplement `scripts/Df/Harness/Grounding/HeadingNumberingSpecification.py` in `ANSWER_GATES` and `STOP_GATES`.  \n'
		u_prop = ResponseUnitDigestSpecification.extract_units(done_prop)['unit_details']
		self.assertTrue(any(('completed_work' == u['section_origin'] and u['has_proposal_markers'] for u in u_prop)), u_prop)
		done_plain = '# 1. \u0427\u0442\u043e \u0441\u0434\u0435\u043b\u0430\u043d\u043e\n## 1.1. Summary\n- Pattern: `Specification`\n- Category: `Behavioral`\n- Intent: Validate headings.\n- Participants: `HeadingNumberingSpecification`\n- Collaboration: Evaluates parsed heading trees.\n- Consequences: Rejects unnumbered sections.\n'
		u_plain = ResponseUnitDigestSpecification.extract_units(done_plain)['unit_details']
		self.assertTrue(any(('completed_work' == u['section_origin'] and not u['has_proposal_markers'] for u in u_plain)), u_plain)
if '__main__' == __name__:
	unittest.main()
