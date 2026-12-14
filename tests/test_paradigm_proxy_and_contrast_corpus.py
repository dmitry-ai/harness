# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724
from __future__ import annotations
from pathlib import Path
import ast
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
CONTRAST_DIR = WT_ROOT / 'tests/fixtures/df_analysis_contrast'
CORPUS_DIR = WT_ROOT / 'tests/fixtures/feature_turns'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_ISSUE = 'https://github.com/dmitry-ai/harness/issues/724'
_PARENT = '11111111-1111-4111-8111-111111111111'
_NON_TEMP_WS = WT_ROOT / '__synthetic_wave2_ws__'
_RO_TURN = {'turn_id': 'ag-wave2-ro', 'touched_files': [], 'issue_first_events': [], 'tdd_events': []}
_RO_STATE = {'key': 'tk-wave2-ro'}
_MULTI_MOD_NO_MATRIX = (
	'# 1. Target Architecture\n\n'
	'## 1.1. Redesign\n\n'
	'Refactor `scripts/Df/Harness/Arch/Alpha.py`, `scripts/Df/Harness/Arch/Beta.py`, and `scripts/Df/Harness/Arch/Gamma.py` (`class ProxyEngine`) inside `PreToolUse` subsystem.  \n\n'
	'- **Pattern:** `Proxy`  \n'
	'- **Category:** `Structural`  \n'
	'- **Intent:** Route validation checks across three modules.  \n'
	'- **Participants:** `scripts/Df/Harness/Arch/Alpha.py`, `scripts/Df/Harness/Arch/Beta.py`, `scripts/Df/Harness/Arch/Gamma.py`  \n'
	'- **Collaboration:** `Alpha` calls `Beta` and `Gamma`.  \n'
	'- **Consequences:** Multi-module redesign.  \n'
)
_MATRIX_AND_INVARIANTS = (
	'## Paradigm Matrix\n\n'
	'- **Alternative 1 (Rejected) — Regex hook (`boundary class: runtime_syntax_parser`):** fragile string matching.  \n'
	'- **Alternative 2 (Rejected) — Static blocker (`boundary class: static_compile_time_verifier`):** blocks valid prose edits.  \n'
	'- **Alternative 3 (Selected) — In-package Proxy (`boundary class: contract_boundary_encapsulation`):** acyclic scope filtering.  \n\n'
	'## System Invariants\n\n'
	'- `source_of_truth_boundary`: `ParadigmInvariantSpecification` owns scoped escalation without reverse imports.  \n'
	'- `external_spec_conformance`: `ArchReportContract`, `ReviewValidator`, and protocol share identical rule IDs.  \n'
	'- `producer_consumer_roundtrip`: `SpecValidator` excludes `Excluded Options` identically to `grounding_md`.  \n'
	'- `liveness_no_self_lock`: `blocked_report` and `completed_work` sections never cause false rejections.  \n'
	'- `runtime_budget`: zero LLM calls on read-only turns and zero extra landing subprocesses.  \n\n'
)
class ParadigmProxyAndContrastCorpusTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_spec_validator_strips_en_and_ru_excluded_sections(self) -> None:
		from Df.Harness.Arch.SpecValidator import SpecValidator
		md = (
			'### M-1: Winner\n'
			'- **Pattern:** `Proxy`\n'
			'- **Category:** `Structural`\n'
			'- **Intent:** Guard read-only scope.\n'
			'- **Participants:** `scripts/Df/Harness/Arch/One.py`\n'
			'- **Collaboration:** One checks scope.\n'
			'- **Consequences:** Clean.\n'
			'### Excluded Options\n'
			'- Rewrite `scripts/Df/Harness/Arch/Two.py` and `scripts/Df/Harness/Arch/Three.py`.\n'
			'- **Pattern:** `Adapter`\n'
			'- **Participants:** `scripts/Df/Harness/Arch/Two.py`\n'
			'### \u0418\u0441\u043a\u043b\u044e\u0447\u0451\u043d\u043d\u044b\u0435 \u0432\u0430\u0440\u0438\u0430\u043d\u0442\u044b\n'
			'- Rewrite `scripts/Df/Harness/Arch/Four.py`.\n'
			'### \u0418\u0441\u043a\u043b\u044e\u0447\u0451\u043d\u043d\u044b\u0435 \u043f\u0440\u043e\u0432\u0435\u0440\u043a\u0438\n'
			'- Inspected `scripts/Df/Harness/Arch/Five.py`.\n'
		)
		sel = SpecValidator.selected_spec_markdown(md)
		self.assertIn('scripts/Df/Harness/Arch/One.py', sel)
		for excluded_p in ('Two.py', 'Three.py', 'Four.py', 'Five.py'):
			self.assertNotIn(excluded_p, sel)
		res = SpecValidator().validate(md, require_full_fields=True)
		self.assertTrue(res['valid'], res)
		self.assertEqual(['Proxy'], res['patterns'])
		self.assertEqual(['scripts/Df/Harness/Arch/One.py'], res['participants'])
	# @used-by :mod:`unittest`
	def test_02_readonly_evaluator_enforces_paradigm_matrix_without_false_locks(self) -> None:
		from Df.Harness.Arch.Evaluator import Evaluator
		ev = Evaluator()
		fail_res = ev.evaluate_response(_NON_TEMP_WS, _RO_TURN, _MULTI_MOD_NO_MATRIX, conversation_id='cid-ro', turn_state=_RO_STATE)
		self.assertFalse(fail_res['verified'], fail_res)
		self.assertTrue(any(('MISSING_PARADIGM_MATRIX' in v for v in fail_res['violations'])), fail_res['violations'])
		self.assertTrue(any(('MISSING_SYSTEM_INVARIANT' in v for v in fail_res['violations'])), fail_res['violations'])
		ok_res = ev.evaluate_response(_NON_TEMP_WS, _RO_TURN, _MULTI_MOD_NO_MATRIX + '\n' + _MATRIX_AND_INVARIANTS, conversation_id='cid-ro', turn_state=_RO_STATE)
		self.assertTrue(ok_res['verified'], ok_res['violations'])
		blk_res = ev.evaluate_response(_NON_TEMP_WS, _RO_TURN, _MULTI_MOD_NO_MATRIX, blocked_report=True, conversation_id='cid-ro', turn_state=_RO_STATE)
		self.assertTrue(blk_res['verified'], blk_res['violations'])
		mixed_safe = (
			'# \U0001d678. \u0427\u0442\u043e \u0441\u0434\u0435\u043b\u0430\u043d\u043e\n\n'
			'## 1.1. Completed Refactor\n\n'
			'Updated `scripts/Df/Harness/Arch/A.py`, `scripts/Df/Harness/Arch/B.py`, `scripts/Df/Harness/Arch/C.py`, and `scripts/agent_tools/cli_registry.py`.  \n\n'
			'- **Pattern:** `Facade`  \n'
			'- **Category:** `Structural`  \n'
			'- **Participants:** `scripts/Df/Harness/Arch/A.py`, `scripts/Df/Harness/Arch/B.py`, `scripts/Df/Harness/Arch/C.py`  \n\n'
			'# \U0001d678\U0001d678. \u041d\u043e\u0432\u044b\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b\n\n'
			'## 1. Small Parser Edge Case\n\n'
			'### 1.2. Description\n\n'
			'Trace crossed `scripts/Df/Harness/Arch/D.py`, `scripts/Df/Harness/Arch/E.py`, and `scripts/Df/Harness/Arch/F.py`.  \n\n'
			'### 1.5. Solutions\n\n'
			'#### 1.5.1. M-1: Narrow fix in `One.py`\n\n'
			'Modify `scripts/Df/Harness/Arch/One.py` (`class One`) in `PreToolUse` subsystem.  \n\n'
			'- **Pattern:** `Strategy`  \n'
			'- **Category:** `Behavioral`  \n'
			'- **Participants:** `scripts/Df/Harness/Arch/One.py`  \n\n'
			'#### 1.5.2. Excluded Options\n\n'
			'Rewrite `scripts/Df/Harness/Arch/X.py`, `scripts/Df/Harness/Arch/Y.py`, and `scripts/Df/Harness/Arch/Z.py` inside `PreToolUse` subsystem.  \n'
		)
		safe_res = ev.evaluate_response(_NON_TEMP_WS, _RO_TURN, mixed_safe, conversation_id='cid-ro', turn_state=_RO_STATE)
		self.assertTrue(safe_res['verified'], safe_res['violations'])
	# @used-by :mod:`unittest`
	def test_03_strawman_contract_adr_precedent_declared_alternatives_and_acyclic_arch(self) -> None:
		from Df.Harness.Arch.AdrPrecedentStore import AdrPrecedentStore
		from Df.Harness.Arch.ArchReportContract import ARCH_FINDING_CLASSES
		from Df.Harness.Arch.ParadigmInvariantSpecification import ParadigmInvariantSpecification
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Arch.ReviewValidator import ReviewValidator
		self.assertIn('strawman_alternative', ARCH_FINDING_CLASSES)
		self.assertIn('arch-1:strawman_alternative', ReviewValidator.CANONICAL_RULE_IDS)
		self.assertIn('strawman_alternative', AdrPrecedentStore.NORMATIVE_CLASSES)
		self.assertEqual('scripts/a.py|a|strawman_alternative', AdrPrecedentStore.build_precedent_key('scripts/a.py', 'A', 'strawman_alternative'))
		finding = {'id': 'F-1', 'target': 'scripts/a.py', 'symbol': 'A', 'violation_class': 'strawman_alternative', 'rule_id': 'arch-1:strawman_alternative', 'severity': 'significant', 'status': 'open', 'description': 'Matrix alternative is a strawman decoy.'}
		self.assertEqual(1, len(AdrPrecedentStore.has_normative_disagreement([finding])))
		pkg_rel, pkg_sha = ('\ua616/data/arch-reviews/packages/p.json', 'a' * 64)
		verdict = {'schema_version': 1, 'review_mode': 'falsifier', 'package': pkg_rel, 'package_sha256': pkg_sha, 'result': 'needs_changes', 'summary': 'Strawman found.', 'pattern_checks': [{'pattern': 'Proxy', 'category': 'Structural', 'participants_verified': True, 'overengineering_risk': 'low', 'outcome': 'grounded', 'evidence': 'Checked.'}], 'findings': [finding]}
		self.assertEqual([], ReviewValidator().validate(verdict, package_rel=pkg_rel, package_sha256=pkg_sha))
		spec = _MATRIX_AND_INVARIANTS + _MULTI_MOD_NO_MATRIX
		alts = ParadigmInvariantSpecification.extract_declared_alternatives(spec)
		self.assertEqual(3, len(alts))
		self.assertEqual({'contract_boundary_encapsulation', 'runtime_syntax_parser', 'static_compile_time_verifier'}, {a['boundary_class'] for a in alts})
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			prep = ReviewStore.prepare_package(proj, _PARENT, kind='design', spec_text=spec, issue_url=_ISSUE)
			pkg = json.loads((proj / prep['package']).read_text(encoding='utf-8'))
			self.assertEqual(3, len(pkg.get('declared_alternatives') or ()))
			inp = ReviewStore.read_review_input(proj, prep['package'])
			self.assertIn('arch-1:strawman_alternative', inp['report_contract']['canonical_rule_ids'])
		proto = (WT_ROOT / 'agents/arch-protocol.md').read_text(encoding='utf-8')
		self.assertIn('strawman_alternative', proto)
		self.assertIn('arch-1:strawman_alternative', proto)
		self.assertIn('declared_alternatives', proto)
		for rel in ('scripts/Df/Harness/Arch/Evaluator.py', 'scripts/Df/Harness/Arch/ParadigmInvariantSpecification.py', 'scripts/Df/Harness/Arch/SpecValidator.py', 'scripts/Df/Harness/Arch/ReviewStore.py'):
			tree = ast.parse((WT_ROOT / rel).read_text(encoding='utf-8'))
			for node in ast.walk(tree):
				if isinstance(node, ast.ImportFrom) and (node.module or '').startswith(('Df.Harness.Grounding.DfAnalysis', 'Df.Harness.Grounding.Epistemic', 'Df.Harness.Grounding.Candidate')):
					self.fail(f'Forbidden Arch->Grounding cycle in {rel}: {node.module}')
	# @used-by :mod:`unittest`
	def test_04_doc5_replay_auditor_contrast_corpus_and_single_subprocess(self) -> None:
		from Df.Harness.Grounding.Doc5ReplayAuditor import Doc5ReplayAuditor
		for gate_rel in ('scripts/Df/Harness/Arch/SpecValidator.py', 'scripts/Df/Harness/Grounding/CandidateAdmissibilitySpecification.py', 'scripts/Df/Harness/Grounding/CandidateItemParser.py', 'scripts/Df/Harness/Grounding/EpistemicRegimeSpecification.py'):
			self.assertIn(gate_rel, Doc5ReplayAuditor.ANSWER_GATE_PATHS)
		res = Doc5ReplayAuditor.audit_contrast_corpus(CONTRAST_DIR)
		self.assertTrue(res['valid'], res)
		self.assertEqual(6, res['checked'])
		self.assertEqual([], res['failures'])
		with tempfile.TemporaryDirectory() as td:
			broken_dir = Path(td) / 'contrast'
			broken_dir.mkdir()
			(broken_dir / '01_broken.json').write_text(json.dumps({'name': 'broken', 'mode': 'problem', 'expected_valid': False, 'expected_error_substrings': ['NONEXISTENT_CODE'], 'response': json.loads((CONTRAST_DIR / '01_valid_verified_clean.json').read_text(encoding='utf-8'))['response'], 'turn_context': {'primary_inspection_step_count': 2}}), encoding='utf-8')
			bad = Doc5ReplayAuditor.audit_contrast_corpus(broken_dir)
			self.assertFalse(bad['valid'], bad)
			self.assertEqual(['01_broken.json'], bad['failures'])
		sub = Doc5ReplayAuditor.run_worktree_corpus_subprocess(WT_ROOT, CORPUS_DIR)
		self.assertTrue(sub['valid'], sub)
		self.assertEqual(3, sub['checked'])
		self.assertTrue((sub.get('contrast_corpus') or {}).get('valid'), sub)
		self.assertEqual(6, (sub.get('contrast_corpus') or {}).get('checked'))
	# @used-by :mod:`unittest`
	def test_05_cli_delta_audit_docs_and_spec_validator_heading_precision(self) -> None:
		from Df.Harness.Arch.AdrPrecedentStore import AdrPrecedentStore
		from Df.Harness.Arch.DeltaPinnedAudit import DeltaPinnedAudit
		from Df.Harness.Arch.ReviewCli import ReviewCli
		from Df.Harness.Arch.SpecValidator import SpecValidator
		cmds: dict[str, tuple] = {}
		ReviewCli().register(lambda n, h, s, fn, **kw: cmds.setdefault(n, (s, fn)))
		adr_specs = dict(cmds['arch-record-adr-precedent'][0])
		self.assertEqual(tuple(sorted(AdrPrecedentStore.NORMATIVE_CLASSES)), adr_specs['--violation-class']['choices'])
		self.assertIn('strawman_alternative', adr_specs['--violation-class']['choices'])
		st_v = {'result': 'needs_changes', 'pattern_checks': [{'outcome': 'grounded', 'participants_verified': True, 'overengineering_risk': 'low'}], 'findings': [{'status': 'open', 'severity': 'significant', 'violation_class': 'strawman_alternative'}]}
		dv = DeltaPinnedAudit.evaluate_delta_verify(st_v, 'sha1')
		self.assertFalse(dv['eligible'])
		self.assertEqual('FULL_AUDIT', dv['mode'])
		safe_md = (
			'## 1. Excluded Heading Filter Gap\n'
			'### \u0418\u0441\u043a\u043b\u044e\u0447\u0435\u043d\u0438\u0435 \u0438\u0434\u0438\u043e\u043c\u044b\n'
			'- **Pattern:** `Proxy`\n- **Category:** `Structural`\n- **Intent:** Keep valid headings.\n'
			'- **Participants:** `scripts/Df/Harness/Arch/Keep.py`\n- **Collaboration:** Calls Keep.\n- **Consequences:** Safe.\n'
			'### Alternative Paradigms\n- **Pattern:** `Adapter`\n- **Participants:** `scripts/Df/Harness/Arch/DropAlt.py`\n'
			'### \u0410\u043b\u044c\u0442\u0435\u0440\u043d\u0430\u0442\u0438\u0432\u043d\u044b\u0435 \u043f\u0430\u0440\u0430\u0434\u0438\u0433\u043c\u044b\n- Rewrite `scripts/Df/Harness/Arch/DropRuAlt.py`.\n'
		)
		sel = SpecValidator.selected_spec_markdown(safe_md)
		self.assertIn('scripts/Df/Harness/Arch/Keep.py', sel)
		self.assertNotIn('DropAlt.py', sel)
		self.assertNotIn('DropRuAlt.py', sel)
		self.assertEqual(['Proxy'], SpecValidator().validate(safe_md, require_full_fields=True)['patterns'])
		self.assertIn('strawman_alternative', (WT_ROOT / 'skills/df-architecture/SKILL.md').read_text(encoding='utf-8'))
		self.assertIn('strawman_alternative', (WT_ROOT / 'scripts/README-agent-tools.md').read_text(encoding='utf-8'))
	# @used-by :mod:`unittest`
	def test_06_per_track_doc5_isolation_inline_aux_fences_and_low_signal(self) -> None:
		from Df.Harness.Arch.Evaluator import Evaluator
		ev = Evaluator()
		blk_mat = _MULTI_MOD_NO_MATRIX + '\n## Paradigm Matrix\n- Only one option.\n'
		self.assertTrue(ev.evaluate_response(_NON_TEMP_WS, _RO_TURN, blk_mat, blocked_report=True, conversation_id='c', turn_state=_RO_STATE)['verified'])
		low_sig = '# 1. Target Architecture\n\nRefactor `scripts/Df/Harness/Arch/A.py`, `scripts/Df/Harness/Arch/B.py`, and `scripts/Df/Harness/Arch/C.py`.  \n\n- **Pattern:** `Facade`  \n- **Category:** `Structural`  \n- **Participants:** `scripts/Df/Harness/Arch/A.py`, `scripts/Df/Harness/Arch/B.py`, `scripts/Df/Harness/Arch/C.py`  \n'
		low_res = ev.evaluate_response(_NON_TEMP_WS, _RO_TURN, low_sig, conversation_id='c', turn_state=_RO_STATE)
		self.assertFalse(low_res['verified'], low_res)
		self.assertTrue(any(('MISSING_PARADIGM_MATRIX' in v for v in low_res['violations'])), low_res['violations'])
		inline_ok = (
			'# 1. Target Architecture\n\nModify `scripts/Df/Harness/Arch/One.py` (`class One`) in `PreToolUse` subsystem.  \n'
			'- **Pattern:** `Strategy`  \n- **Category:** `Behavioral`  \n- **Participants:** `scripts/Df/Harness/Arch/One.py`  \n\n'
			'**Excluded Options:**\n- Rewrite `scripts/Df/Harness/Arch/Two.py`, `scripts/Df/Harness/Arch/Three.py`, and `scripts/agent_tools/cli_registry.py`.  \n\n'
			'~~~markdown\n## Paradigm Matrix\n- Fenced example only.\n~~~\n'
		)
		self.assertTrue(ev.evaluate_response(_NON_TEMP_WS, _RO_TURN, inline_ok, conversation_id='c', turn_state=_RO_STATE)['verified'])
		shadow = (
			'# I. Completed Work\n\nDone.  \n\n# II. New Problems\n\n'
			'## 1. Track One\n\n### 1.1. Metadata\n\n```json\n{"Issue": null}\n```\n\n### 1.5. Solutions\n\n' + _MATRIX_AND_INVARIANTS + 'Modify `scripts/Df/Harness/Arch/One.py`.  \n\n'
			'## 2. Track Two\n\n### 2.1. Metadata\n\n```json\n{"Issue": null}\n```\n\n### 2.5. Solutions\n\n'
			'#### 2.5.1. M-2: Redesign three modules\n\nRefactor `scripts/Df/Harness/Arch/A.py`, `scripts/Df/Harness/Arch/B.py`, and `scripts/Df/Harness/Arch/C.py`.  \n'
			'- **Pattern:** `Facade`  \n- **Category:** `Structural`  \n- **Participants:** `scripts/Df/Harness/Arch/A.py`, `scripts/Df/Harness/Arch/B.py`, `scripts/Df/Harness/Arch/C.py`  \n'
		)
		sh_res = ev.evaluate_response(_NON_TEMP_WS, _RO_TURN, shadow, conversation_id='c', turn_state=_RO_STATE)
		self.assertFalse(sh_res['verified'], sh_res)
		self.assertTrue(any(('MISSING_PARADIGM_MATRIX' in v for v in sh_res['violations'])), sh_res['violations'])
	# @used-by :mod:`unittest`
	def test_07_three_small_doc5_tracks_contrast_error_surface_and_arch_gate_paths(self) -> None:
		from Df.Harness.Arch.Evaluator import Evaluator
		from Df.Harness.Grounding.Doc5ReplayAuditor import Doc5ReplayAuditor
		three_small = (
			'# I. Completed Work\n\nDone.  \n\n# II. New Problems\n\n'
			'## 1. Small A\n\n### 1.1. Metadata\n\n```json\n{"Issue": null}\n```\n\n### 1.5. Solutions\n\n#### 1.5.1. M-1: Fix A\nModify `scripts/Df/Harness/Arch/A.py` (`class A`).  \n- **Pattern:** `Strategy`  \n- **Category:** `Behavioral`  \n- **Participants:** `scripts/Df/Harness/Arch/A.py`  \n\n'
			'## 2. Small B\n\n### 2.1. Metadata\n\n```json\n{"Issue": null}\n```\n\n### 1.5. Solutions\n\n#### 2.5.1. M-2: Fix B\nModify `scripts/Df/Harness/Arch/B.py` (`class B`).  \n- **Pattern:** `Strategy`  \n- **Category:** `Behavioral`  \n- **Participants:** `scripts/Df/Harness/Arch/B.py`  \n\n'
			'## 3. Small C\n\n### 3.1. Metadata\n\n```json\n{"Issue": null}\n```\n\n### 3.5. Solutions\n\n#### 3.5.1. M-3: Fix C\nModify `scripts/Df/Harness/Arch/C.py` (`class C`).  \n- **Pattern:** `Strategy`  \n- **Category:** `Behavioral`  \n- **Participants:** `scripts/Df/Harness/Arch/C.py`  \n'
		)
		self.assertTrue(Evaluator().evaluate_response(_NON_TEMP_WS, _RO_TURN, three_small, conversation_id='c', turn_state=_RO_STATE)['verified'])
		for rel in ('scripts/Df/Harness/Arch/TriageIssuePolicy.py', 'scripts/Df/Harness/Arch/ReadOnlyTurnSpecification.py', 'scripts/Df/Harness/Arch/MarkdownArchProposalSpecification.py', 'scripts/Df/Harness/Arch/RegressionGenealogySpecification.py'):
			self.assertIn(rel, Doc5ReplayAuditor.ANSWER_GATE_PATHS)
		with tempfile.TemporaryDirectory() as td:
			wt_tmp = Path(td)
			c_dir = wt_tmp / 'tests/fixtures/df_analysis_contrast'
			c_dir.mkdir(parents=True)
			(c_dir / '99_fail.json').write_text(json.dumps({'name': 'fail', 'mode': 'problem', 'expected_valid': True, 'response': 'bad'}), encoding='utf-8')
			res = Doc5ReplayAuditor.audit_worktree_corpora(wt_tmp, CORPUS_DIR)
			self.assertFalse(res['valid'])
			self.assertIn('99_fail.json', str(res.get('error') or ''))
if '__main__' == __name__:
	unittest.main()
