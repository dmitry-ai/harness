# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import sys
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_DIR = WT_ROOT / 'scripts'
if str(SCRIPT_DIR) not in sys.path:
	sys.path.insert(0, str(SCRIPT_DIR))
from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
from Df.Harness.Grounding.ProblemReportEvaluator import ProblemReportEvaluator
from Df.Harness.Grounding.ScatterBannerAuditor import ScatterBannerAuditor
_DOM_T1 = (
	'### 4.1. Paradigm Matrix\n'
	'- **Alt 1 (Rejected) (`Boundary Class: runtime_syntax_parser`):** Violated Invariant: `source_of_truth_boundary`.  \n'
	'- **Alt 2 (Rejected) (`Boundary Class: process_phase_isolation`):** Violated Invariant: `runtime_budget`.  \n'
	'- **Alt 3 (Selected) (`Boundary Class: declarative_policy_spec`):** Passes all invariants.  \n\n'
	'### 4.2. M-1 (Selected): Typed spec\n'
	'- **Status:** selected  \n- **Mode:** dominant_paradigm  \n- **Target Cause:** H-1  \n'
	'- **Essence:** Enforce typed predicates.  \n- **Arguments for:** Fast.  \n- **Arguments against:** Migration.  \n- **Score:** 95%  \n'
	'- **Pattern:** `Specification`  \n- **Category:** `Behavioral`  \n- **Intent:** Check rules.  \n'
	'- **Participants:** `Spec`  \n- **Collaboration:** Called by validator.  \n- **Consequences:** Clean.  \n\n'
	'### 4.3. System Invariants\n'
	'- `source_of_truth_boundary`: Single source of truth for rules.  \n'
	'- `external_spec_conformance`: Rules match code contracts.  \n'
	'- `producer_consumer_roundtrip`: Fixtures match parser output.  \n'
	'- `liveness_no_self_lock`: Single verified cause passes cleanly.  \n'
	'- `runtime_budget`: Executes in memory under 5 ms.  \n'
)
_VALID_H1 = (
	'### 2.1. H-1: Stale index hash\n'
	'- **Status:** verified  \n'
	'- **Essence:** Cache key ignores worktree path ([trace.py](https://example.com/trace.py#L10)).  \n'
	'- **Arguments for:** Exact mismatch `"hash_a != hash_b"` observed in `trace.py:10`.  \n'
	'- **Arguments against:** Local cache still helps on single-worktree runs; residual edge case on symlinks.  \n'
	'- **Proof:** Reproduced deterministically via unit test output `AssertionError: hash_a != hash_b` at `trace.py:10`.  \n'
	'- **Plausibility:** 95% (direct reproduction).  \n'
)
_VALID_M1_SINGLE = (
	'### 4.1. M-1: Include worktree path in cache key\n'
	'- **Status:** selected  \n'
	'- **Mode:** single_canonical_fix  \n'
	'- **Target Cause:** H-1  \n'
	'- **Why No Fork:** Canonicalizing the cache key with worktree root fixes the exact bug with zero architectural trade-off or behavioral risk.  \n'
	'- **Essence:** Key the cache entry by `(worktree_root, rel_path)`.  \n'
	'- **Arguments for:** Eliminates cross-worktree collisions deterministically.  \n'
	'- **Arguments against:** Adds one tuple element to the cache key.  \n'
	'- **Score:** 95% (reliability).  \n'
)
# @used-by :func:`_problem_doc()`
def _clean_companion(roman: str, title: str, desc: str) -> str:
	return (
		f'# {roman}. {title}\n\n'
		'## 0. Metadata\n\n'
		'```json\n{\n\t"Time": "2026-12-14 01:00:00 UTC+3",\n\t"Issue": null,\n\t"Project": {"Name": "Demo", "Path": "demo"}\n}\n```\n\n'
		f'## 1. Description\n\n{desc}  \n\n'
		'## 2. Root Cause Analysis\n\n- **Status:** verified_clean  \nZero defects found in this audit track.  \n\n'
		'## 3. Source Project Attribution\n\nOwning repository: `dmitry-ai/harness` core audit module.  \n\n'
		'## 4. Systemic Solutions\n\n- **Mode:** no_remediation_required  \nNo code changes required.  \n'
	)
# @used-by :meth:`EpistemicAdmissibilityTests.test_07_excluded_options_ignored_by_parser_and_scatter_banner_and_telemetry()`
def _mixed_doc(cause_body: str, sol_body: str, *, issue: str='null') -> str:
	h_body = cause_body.replace('### 2.', '#### 1.3.')
	m_body = sol_body.replace('### 4.', '#### 1.5.')
	return (
		'# I. Completed Work\n\n## 1. Core task\n\nCompleted primary task and verified tests.  \n\n'
		'# II. New Problems\n\n## 1. Stale cache key\n\n'
		'### 1.1. Metadata\n\n'
		f'```json\n{{\n\t"Time": "2026-12-14 01:00:00 UTC+3",\n\t"Issue": {issue},\n\t"Project": {{"Name": "Demo", "Path": "demo"}}\n}}\n```\n\n'
		'### 1.2. Description\n\nObserved verbatim error: `AssertionError: hash_a != hash_b`.  \n\n'
		f'### 1.3. Causes\n\n{h_body}\nOwning repository: `dmitry-ai/harness` core cache module.  \n\n'
		'### 1.4. Culprit\n\nIntroduced in cache module; existing tests missed cross-worktree keys; Journal `ꙮ` intact.  \n\n'
		f'### 1.5. Solutions\n\n{m_body}\n'
		'### 1.6. Recommended Plan\n\nApply `M-1` in a dedicated worktree and verify tests.  \n'
	)
# @used-by :meth:`EpistemicAdmissibilityTests.test_01_verified_clean_null_issue_track_and_nonzero_issue_rejection()`
# @used-by :meth:`EpistemicAdmissibilityTests.test_02_verified_cause_with_inspection_proof_and_armchair_block()`
# @used-by :meth:`EpistemicAdmissibilityTests.test_03_open_uncertainty_unverified_cap_and_excluded_checks()`
# @used-by :meth:`EpistemicAdmissibilityTests.test_04_method_admissibility_decoys_and_user_prohibition_preservation()`
# @used-by :meth:`EpistemicAdmissibilityTests.test_05_single_canonical_fix_convergent_and_small_gof_without_matrix()`
# @used-by :meth:`EpistemicAdmissibilityTests.test_06_dominant_paradigm_orthogonal_set_and_pareto_tradeoff()`
# @used-by :meth:`EpistemicAdmissibilityTests.test_08_russian_labels_orthogonal_remediation_and_458_rejected_duplication()`
# @used-by :meth:`EpistemicAdmissibilityTests.test_09_r2_track_isolation_empty_paradigm_and_non_temp_scale_leakage()`
# @used-by :meth:`EpistemicAdmissibilityTests.test_10_r2_inline_aux_boundaries_multiline_fields_and_expert_score_keys()`
# @used-by :meth:`EpistemicAdmissibilityTests.test_11_r2_null_issue_no_remediation_guard_general_aux_and_non_code_context()`
# @used-by :meth:`EpistemicAdmissibilityTests.test_12_r3_bold_inline_aux_dominant_ask_opts_proposal_slice_and_h4_invariants()`
def _problem_doc(cause_body: str, sol_body: str, *, issue: str='null') -> str:
	t1 = (
		'# I. Primary Problem Analysis\n\n'
		'## 0. Metadata\n\n'
		f'```json\n{{\n\t"Time": "2026-12-14 01:00:00 UTC+3",\n\t"Issue": {issue},\n\t"Project": {{"Name": "Demo", "Path": "demo"}}\n}}\n```\n\n'
		'## 1. Description\n\n'
		'Observed verbatim error: `AssertionError: hash_a != hash_b`.  \n\n'
		f'## 2. Root Cause Analysis\n\n{cause_body}\n'
		'## 3. Source Project Attribution\n\n'
		'Owning repository: `dmitry-ai/harness` core cache module.  \n\n'
		f'## 4. Systemic Solutions\n\n{sol_body}\n'
	)
	t2 = _clean_companion('II', 'Culprit and Provenance Attribution', 'Audit of culprit provenance: `"0 unauthorized edits"` verified.')
	t3 = _clean_companion('III', 'Test and Verification Escape', 'Audit of test escape: `"Ran 100 tests ... OK"` verified.')
	t4 = _clean_companion('IV', 'Journal and Reporting Integrity', 'Audit of Journal `ꙮ` (`FILE-3`): `"delivery_verified: true"` verified.')
	return '\n---\n\n'.join((t1, t2, t3, t4))
# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
class EpistemicAdmissibilityTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_verified_clean_null_issue_track_and_nonzero_issue_rejection(self) -> None:
		clean_zero = _problem_doc('- **Status:** verified_clean  \nZero bypasses found across Journal receipts.  \n', '- **Mode:** no_remediation_required  \nNo code changes required.  \n')
		self.assertEqual([], DfAnalysisValidator(clean_zero, mode='problem').validate(include_heading_numbering=False))
		preventive = (
			'- **Mode:** no_remediation_required  \n\n'
			'### 4.1. M-1: Optional audit assertion\n'
			'- **Status:** preventive  \n'
			'- **Essence:** Add passive consistency counter in journal audit.  \n'
			'- **Arguments for:** Detects drift earlier.  \n'
			'- **Arguments against:** Minor log verbosity.  \n'
			'- **Score:** 80% (observability).  \n'
		)
		clean_prev = _problem_doc('- **Status:** verified_clean  \nNo defect found.  \n', preventive)
		self.assertEqual([], DfAnalysisValidator(clean_prev, mode='problem').validate(include_heading_numbering=False))
		bad_nonnull = _problem_doc('- **Status:** verified_clean  \nNo defect.  \n', '- **Mode:** no_remediation_required  \nNone.  \n', issue='"https://github.com/a/b/issues/1"')
		errs = DfAnalysisValidator(bad_nonnull, mode='problem').validate(include_heading_numbering=False)
		self.assertTrue(any(('VERIFIED_CLEAN' in e or 'NO_REMEDIATION' in e for e in errs)), errs)
	# @used-by :mod:`unittest`
	def test_02_verified_cause_with_inspection_proof_and_armchair_block(self) -> None:
		doc = _problem_doc(_VALID_H1, _VALID_M1_SINGLE)
		ok_ctx = {'turn': {'delegation': {'primary_inspection_step_count': 1}}}
		self.assertEqual([], DfAnalysisValidator(doc, mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False))
		armchair_ctx = {'turn': {'delegation': {'primary_inspection_step_count': 0}}}
		arm_errs = DfAnalysisValidator(doc, mode='problem', turn_context=armchair_ctx).validate(include_heading_numbering=False)
		self.assertTrue(any(('PRIMARY_INSPECTION' in e for e in arm_errs)), arm_errs)
		no_proof_h = _VALID_H1.replace('- **Proof:** Reproduced deterministically via unit test output `AssertionError: hash_a != hash_b` at `trace.py:10`.  \n', '')
		np_errs = DfAnalysisValidator(_problem_doc(no_proof_h, _VALID_M1_SINGLE), mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False)
		self.assertTrue(any(('PROOF' in e for e in np_errs)), np_errs)
	# @used-by :mod:`unittest`
	def test_03_open_uncertainty_unverified_cap_and_excluded_checks(self) -> None:
		open_h = (
			'### 2.1. H-1: Missing read-only token scope\n'
			'- **Status:** hypothesis  \n'
			'- **Essence:** API rejected token ([log](https://example.com/log#L1)).  \n'
			'- **Arguments for:** HTTP 403 observed.  \n'
			'- **Arguments against:** Token scopes not inspected.  \n'
			'- **Discriminating Check:** Inspect token ACL in the portal or via read-only introspect call.  \n'
			'- **Plausibility:** 70% (direct error pattern).  \n\n'
			'### 2.2. H-2: Egress IP allowlist block\n'
			'- **Status:** unverified_check  \n'
			'- **Essence:** Firewall blocks caller IP ([log](https://example.com/log#L2)).  \n'
			'- **Arguments for:** 403 can originate at WAF.  \n'
			'- **Arguments against:** No WAF headers seen (not_found).  \n'
			'- **Discriminating Check:** Retry read-only probe from an allowlisted client IP.  \n'
			'- **Plausibility:** 30% (unverified alternative).  \n\n'
			'### 2.3. Excluded Checks\n'
			'- DNS outage: ruled out because TCP and TLS handshakes completed.  \n'
		)
		conv_m = _VALID_M1_SINGLE.replace('Target Cause:** H-1', 'Target Cause:** H-1, H-2')
		self.assertEqual([], DfAnalysisValidator(_problem_doc(open_h, conv_m), mode='problem').validate(include_heading_numbering=False))
		cap_bad = open_h.replace('Plausibility:** 30%', 'Plausibility:** 80%')
		self.assertTrue(any(('75' in e or 'CAP' in e for e in DfAnalysisValidator(_problem_doc(cap_bad, conv_m), mode='problem').validate(include_heading_numbering=False))))
		low_bad = open_h.replace('Plausibility:** 30%', 'Plausibility:** 10%')
		self.assertTrue(any(('15' in e or 'SPARRING' in e for e in DfAnalysisValidator(_problem_doc(low_bad, conv_m), mode='problem').validate(include_heading_numbering=False))))
		ref_bad = open_h.replace('Status:** unverified_check', 'Status:** refuted')
		self.assertTrue(any(('REFUTED' in e for e in DfAnalysisValidator(_problem_doc(ref_bad, conv_m), mode='problem').validate(include_heading_numbering=False))))
		pct_excl = open_h + '- TLS mismatch: 5% ruled out.  \n'
		self.assertTrue(any(('EXCLUDED_SECTION_SCORE_FORBIDDEN' in e for e in DfAnalysisValidator(_problem_doc(pct_excl, conv_m), mode='problem').validate(include_heading_numbering=False))))
	# @used-by :mod:`unittest`
	def test_04_method_admissibility_decoys_and_user_prohibition_preservation(self) -> None:
		ok_ctx = {'turn': {'delegation': {'primary_inspection_step_count': 1}}}
		for bad_m in (
			_VALID_M1_SINGLE.replace('Status:** selected', 'Status:** rejected'),
			_VALID_M1_SINGLE.replace('Key the cache entry by `(worktree_root, rel_path)`.', 'Check manually via manual workaround before commit.'),
			_VALID_M1_SINGLE.replace('Key the cache entry by `(worktree_root, rel_path)`.', 'Raise lock timeout to 600s without changing key.'),
			_VALID_M1_SINGLE.replace('Key the cache entry by `(worktree_root, rel_path)`.', 'Disable gate check in PreToolUse hook.'),
			_VALID_M1_SINGLE.replace('Adds one tuple element to the cache key.', 'Противоречит требованию пользователя не трогать интерфейс.'),
		):
			errs = DfAnalysisValidator(_problem_doc(_VALID_H1, bad_m), mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False)
			self.assertTrue(bool(errs), bad_m)
		reqs = [{'text': 'Исправь валидатор без поломки blocked_report и не меняй triage_only'}]
		preserve_m = _VALID_M1_SINGLE.replace('Key the cache entry by `(worktree_root, rel_path)`.', 'Обновить валидатор, сохраняя поведение blocked_report и без изменения triage_only.')
		self.assertEqual([], DfAnalysisValidator(_problem_doc(_VALID_H1, preserve_m), requests=reqs, mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False))
		mutate_m = _VALID_M1_SINGLE.replace('Key the cache entry by `(worktree_root, rel_path)`.', 'Переписать и изменить blocked_report и удалить ветку triage_only.')
		mut_errs = DfAnalysisValidator(_problem_doc(_VALID_H1, mutate_m), requests=reqs, mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False)
		self.assertTrue(any(('FORBIDDEN_TARGET' in e for e in mut_errs)), mut_errs)
	# @used-by :mod:`unittest`
	def test_05_single_canonical_fix_convergent_and_small_gof_without_matrix(self) -> None:
		ok_ctx = {'turn': {'delegation': {'primary_inspection_step_count': 1}}}
		struct_m = _VALID_M1_SINGLE.replace('Key the cache entry by `(worktree_root, rel_path)`.', 'Introduce class `CacheKeySpec` in `scripts/Df/Harness/Grounding/CacheKeySpec.py` inside the cache subsystem pipeline.')
		missing_gof = DfAnalysisValidator(_problem_doc(_VALID_H1, struct_m), mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False)
		self.assertTrue(any(('SINGLE_CANONICAL_FIX_MISSING_GOF' in e for e in missing_gof)), missing_gof)
		small_gof = (
			struct_m
			+ '- **Pattern:** `Specification`  \n- **Category:** `Behavioral`  \n'
			+ '- **Intent:** Encapsulate cache key validation.  \n- **Participants:** `CacheKeySpec`  \n'
			+ '- **Collaboration:** Caller delegates key building to `CacheKeySpec`.  \n- **Consequences:** Single source of truth for keys.  \n'
		)
		self.assertEqual([], DfAnalysisValidator(_problem_doc(_VALID_H1, small_gof), mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False))
		opt_errs = DfAnalysisValidator(_problem_doc(_VALID_H1, _VALID_M1_SINGLE), requests=[{'text': 'Сравни варианты исправления'}], mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False)
		self.assertTrue(any(('OPTIONS_COMPARISON_REQUIRED' in e for e in opt_errs)), opt_errs)
	# @used-by :mod:`unittest`
	def test_06_dominant_paradigm_orthogonal_set_and_pareto_tradeoff(self) -> None:
		ok_ctx = {'turn': {'delegation': {'primary_inspection_step_count': 1}}}
		dom_sol = (
			'### 4.1. Paradigm Matrix\n'
			'- **Alt 1 (Rejected) — Regex parser (`Boundary Class: runtime_syntax_parser`):** Violated Invariant: `source_of_truth_boundary` via ad-hoc prose regex.  \n'
			'- **Alt 2 (Rejected) — Subprocess LLM (`Boundary Class: process_phase_isolation`):** Violated Invariant: `runtime_budget` by spawning LLM calls per check.  \n'
			'- **Alt 3 (Selected) — Typed spec (`Boundary Class: declarative_policy_spec`):** Satisfies all five canonical invariants in memory.  \n\n'
			'### 4.2. M-1 (Selected): Typed epistemic specification\n'
			'- **Status:** selected  \n- **Mode:** dominant_paradigm  \n- **Target Cause:** H-1  \n'
			'- **Essence:** Enforce typed candidate predicates in `CandidateAdmissibilitySpecification`.  \n'
			'- **Arguments for:** Deterministic and fast.  \n- **Arguments against:** Requires fixture migration.  \n- **Score:** 95% (integrity).  \n'
			'- **Pattern:** `Specification`  \n- **Category:** `Behavioral`  \n- **Intent:** Validate typed candidate rules.  \n'
			'- **Participants:** `CandidateAdmissibilitySpecification`  \n- **Collaboration:** Called by `DfAnalysisValidator`.  \n- **Consequences:** Zero decoy cards.  \n\n'
			'### 4.3. System Invariants\n'
			'- `source_of_truth_boundary`: Single validator owns candidate admissibility checks.  \n'
			'- `external_spec_conformance`: Rules and code mirror identical status fields.  \n'
			'- `producer_consumer_roundtrip`: Fixtures and gates migrate together atomically.  \n'
			'- `liveness_no_self_lock`: Single verified cause passes without fake sparring cards.  \n'
			'- `runtime_budget`: Executes in memory in under 5 ms with zero subprocesses.  \n'
		)
		self.assertEqual([], DfAnalysisValidator(_problem_doc(_VALID_H1, dom_sol), mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False))
		pareto_sol = (
			'### 4.1. M-1: Atomic fail-closed rollout\n'
			'- **Status:** selected  \n- **Target Cause:** H-1  \n- **Essence:** Migrate code and fixtures together.  \n'
			'- **Arguments for:** Zero bypass window.  \n- **Arguments against:** Larger test diff.  \n'
			'- **Winning Axis:** Maximum contract integrity with zero transitional gap.  \n'
			'- **Switch Condition:** Choose M-1 when all affected test modules are known upfront.  \n- **Score:** 92% (integrity).  \n\n'
			'### 4.2. M-2: Two-stage fixture pre-migration\n'
			'- **Status:** viable  \n- **Target Cause:** H-1  \n- **Essence:** Migrate fixtures first, then turn on strict gate.  \n'
			'- **Arguments for:** Smaller per-PR diff.  \n- **Arguments against:** Extra landing cycle.  \n'
			'- **Winning Axis:** Minimal diff review blast radius per worktree.  \n'
			'- **Switch Condition:** Choose M-2 if hidden indirect fixtures exceed 30 test modules.  \n- **Score:** 76% (diff isolation).  \n'
		)
		self.assertEqual([], DfAnalysisValidator(_problem_doc(_VALID_H1, pareto_sol), mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False))
		low_pareto = pareto_sol.replace('Score:** 76%', 'Score:** 45%')
		self.assertTrue(any(('50' in e or 'PARETO' in e for e in DfAnalysisValidator(_problem_doc(_VALID_H1, low_pareto), mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False))))
		dup_switch = pareto_sol.replace('Choose M-2 if hidden indirect fixtures exceed 30 test modules.', 'Choose M-1 when all affected test modules are known upfront.')
		self.assertTrue(any(('DUPLICATE_SWITCH_CONDITION' in e for e in DfAnalysisValidator(_problem_doc(_VALID_H1, dup_switch), mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False))))
	# @used-by :mod:`unittest`
	def test_07_excluded_options_ignored_by_parser_and_scatter_banner_and_telemetry(self) -> None:
		ok_ctx = {'turn': {'delegation': {'primary_inspection_step_count': 2}}}
		sol = _VALID_M1_SINGLE + '\n### 4.2. Excluded Options\n- Store cache in `/tmp/shared-cache`: rejected because it violates FILE-6 workspace locality.  \n'
		doc = _mixed_doc(_VALID_H1, sol)
		self.assertEqual([], ScatterBannerAuditor(doc).audit())
		chk = ProblemReportEvaluator(None, ok_ctx['turn'], None, doc).evaluate()
		self.assertTrue(chk['verified'], chk)
		qual = chk.get('analysis_quality') or {}
		self.assertEqual(['verified_cause'], qual.get('hypothesis_regimes'))
		self.assertEqual(['single_canonical_fix'], qual.get('method_regimes'))
		self.assertEqual(2, qual.get('primary_inspection_step_count'))
		self.assertEqual(95.0, qual.get('min_method_score_pct'))
	# @used-by :mod:`unittest`
	def test_08_russian_labels_orthogonal_remediation_and_458_rejected_duplication(self) -> None:
		ok_ctx = {'turn': {'delegation': {'primary_inspection_step_count': 1}}}
		two_h = (
			'### 2.1. H-1: Отсутствие проверки пути worktree\n'
			'- **Статус:** `верифицирована`  \n- **Суть:** Ключ кеша не включает путь ([trace.py](https://example.com/trace.py#L10)).  \n'
			'- **Доводы за:** Дословно `hash_a != hash_b`.  \n- **Доводы против:** На одном worktree не проявляется.  \n'
			'- **Подтверждение:** Детерминированный прогон `test_cache.py` выдал `hash_a != hash_b`.  \n- **Правдоподобность:** 95% (воспроизведено).  \n\n'
			'### 2.2. H-2: Потеря сериализации при сбросе индекса\n'
			'- **Статус:** `подтверждена`  \n- **Суть:** Атомарная запись не вызывает `fsync` ([io.py](https://example.com/io.py#L22)).  \n'
			'- **Доводы за:** Дословно `truncated json at offset 0`.  \n- **Доводы против:** Проявляется при жёстком завершении процесса.  \n'
			'- **Доказательство:** Стресс-тест обрыва записи воспроизвёл `truncated json at offset 0`.  \n- **Оценка правдоподобности:** 90% (воспроизведено).  \n'
		)
		orth_m = (
			'### 4.1. M-1: Включить путь worktree в ключ кеша\n'
			'- **Статус:** `выбран`  \n- **Режим:** `single_canonical_fix`  \n- **Целевая причина:** H-1  \n'
			'- **Почему без развилки:** Канонизация ключа по пути worktree полностью устраняет коллизию без компромиссов.  \n'
			'- **Суть:** Использовать `(worktree_root, rel_path)`.  \n- **Доводы за:** Ноль коллизий.  \n- **Доводы против:** Один дополнительный элемент кортежа.  \n- **Оценка:** 95% (надёжность).  \n\n'
			'### 4.2. M-2: Писать индекс через временный файл и os.replace\n'
			'- **Статус:** `выбран`  \n- **Режим:** `single_canonical_fix`  \n- **Целевая причина:** H-2  \n'
			'- **Обоснование единственного решения:** Атомарная замена файла стандартно предотвращает частичную запись без архитектурной развилки.  \n'
			'- **Суть:** Записывать во временный файл внутри каталога проекта и вызывать `os.replace`.  \n- **Доводы за:** Исключает обрыв JSON.  \n- **Доводы против:** Лишний системный вызов.  \n- **Оценка:** 94% (целостность).  \n'
		)
		errs, qual = DfAnalysisValidator(_problem_doc(two_h, orth_m), mode='problem', turn_context=ok_ctx).validate_with_telemetry(include_heading_numbering=False)
		self.assertEqual([], errs)
		self.assertIn('orthogonal_remediation_set', qual['method_regimes'])
		uncov = DfAnalysisValidator(_problem_doc(two_h, _VALID_M1_SINGLE), mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False)
		self.assertTrue(any(('UNCOVERED_HYPOTHESIS_BY_METHODS' in e for e in uncov)), uncov)
		dup_458 = (
			'### 4.1. M-1 (Отклонён): Порогово-лексический фильтр процентов\n'
			'- **Суть:** Запрещать карточки с процентами ниже порога.  \n- **Доводы за:** Просто.  \n- **Доводы против:** Ломается на 38%.  \n- **Оценка:** 38% (устойчивость).  \n'
		)
		e458 = DfAnalysisValidator(_problem_doc(_VALID_H1, dup_458), mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False)
		self.assertTrue(any(('REJECTED_METHOD_IN_ACTIVE_CARDS' in e for e in e458)), e458)
	# @used-by :mod:`unittest`
	def test_09_r2_track_isolation_empty_paradigm_and_non_temp_scale_leakage(self) -> None:
		ok_ctx = {'root': 'C:/__non_git_synthetic_ws__', 'turn': {'delegation': {'primary_inspection_step_count': 1}}}
		clean_t2 = (
			'## 2. Root Cause Analysis\n\n- **Status:** verified_clean  \nZero defects found in this audit track.  \n\n'
			'## 3. Source Project Attribution\n\nOwning repository: `dmitry-ai/harness` core audit module.  \n\n'
			'## 4. Systemic Solutions\n\n- **Mode:** no_remediation_required  \nNo code changes required.  \n'
		)
		doc_iso = _problem_doc(_VALID_H1, _DOM_T1).replace(clean_t2, f'## 2. Root Cause Analysis\n\n{_VALID_H1}\n## 3. Source Project Attribution\n\nOwning repository: `dmitry-ai/harness` core module.  \n\n## 4. Systemic Solutions\n\n{_VALID_M1_SINGLE}\n', 1)
		self.assertEqual([], DfAnalysisValidator(doc_iso, mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False))
		doc_borrow = doc_iso.replace(_VALID_M1_SINGLE, _VALID_M1_SINGLE.replace('Mode:** single_canonical_fix', 'Mode:** dominant_paradigm'))
		b_errs = DfAnalysisValidator(doc_borrow, mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False)
		self.assertTrue(any(('DOMINANT_PARADIGM_MISSING_MATRIX' in e for e in b_errs)), b_errs)
		self.assertTrue(any(('DOMINANT_PARADIGM_MISSING_INVARIANTS' in e for e in b_errs)), b_errs)
		excl_paths = _VALID_M1_SINGLE + '\n### 4.2. Excluded Options\n#### 4.2.1. Option 1: Move cache to /tmp/outside\n- Rejected: touches `scripts/Df/Harness/Arch/A.py`, `scripts/Df/Harness/Arch/B.py`, `scripts/Df/Harness/Arch/C.py` in `/tmp/outside`.  \n'
		doc_excl = _problem_doc(_VALID_H1, excl_paths)
		self.assertEqual([], DfAnalysisValidator(doc_excl, mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False))
		self.assertEqual([], ScatterBannerAuditor(doc_excl).audit())
		gen_leak = (
			'# 1. Root Cause and Fix\n\n## 1.1. H-1: Multi-file trace\n- **Status:** verified  \n'
			'- **Essence:** Trace touched `scripts/Df/Harness/Arch/A.py`, `scripts/Df/Harness/Arch/B.py`, `scripts/Df/Harness/Arch/C.py` ([t](https://example.com/t#L1)).  \n'
			'- **Arguments for:** Verbatim `"hash_a != hash_b"`.  \n- **Arguments against:** Single key bug.  \n'
			'- **Proof:** Deterministic test failure `"hash_a != hash_b"` in `trace.py:10`.  \n- **Plausibility:** 95%  \n\n'
			+ _VALID_M1_SINGLE.replace('### 4.1.', '## 1.2.')
		)
		self.assertEqual([], DfAnalysisValidator(gen_leak, mode='general', turn_context=ok_ctx).validate(include_heading_numbering=False))
	# @used-by :mod:`unittest`
	def test_10_r2_inline_aux_boundaries_multiline_fields_and_expert_score_keys(self) -> None:
		ok_ctx = {'turn': {'delegation': {'primary_inspection_step_count': 1}}}
		inline_scatter = _VALID_M1_SINGLE.replace('- **Essence:**', '- **Excluded Options:** none  \n- **Essence:** Move cache to /tmp/outside and')
		doc_in = _problem_doc(_VALID_H1, inline_scatter)
		in_errs = DfAnalysisValidator(doc_in, mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False)
		self.assertTrue(any(('FILE-6' in e for e in in_errs)), in_errs)
		self.assertFalse(any(('EXCLUDED_SECTION_SCORE_FORBIDDEN' in e for e in in_errs)), in_errs)
		trailing_ok = _VALID_H1 + '\n**Excluded Checks:**\n- DNS outage: ruled out by handshake.\n\nSummary paragraph noting 100% pass rate on local tests.  \n'
		self.assertEqual([], DfAnalysisValidator(_problem_doc(trailing_ok, _VALID_M1_SINGLE), mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False))
		multi_decoy = _VALID_M1_SINGLE.replace('Key the cache entry by `(worktree_root, rel_path)`.', 'Update cache module cleanly.  \nRaise lock timeout to 600s on contention.')
		md_errs = DfAnalysisValidator(_problem_doc(_VALID_H1, multi_decoy), mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False)
		self.assertTrue(any(('symptom_timeout_or_sleep' in e for e in md_errs)), md_errs)
		multi_proof_h = _VALID_H1.replace('- **Proof:** Reproduced deterministically via unit test output `AssertionError: hash_a != hash_b` at `trace.py:10`.  \n', '- **Proof:** Short line one.  \n  Full unit test output `AssertionError: hash_a != hash_b` at `trace.py:10`.  \n')
		multi_why_m = _VALID_M1_SINGLE.replace('- **Why No Fork:** Canonicalizing the cache key with worktree root fixes the exact bug with zero architectural trade-off or behavioral risk.  \n', '- **Why No Fork:** Short line one.  \n  Second sentence proves zero architectural trade-off or behavioral risk.  \n')
		self.assertEqual([], DfAnalysisValidator(_problem_doc(multi_proof_h, multi_why_m), mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False))
		exp_h = (
			'### 2.1. H-1: Token scope\n- **Status:** hypothesis  \n- **Essence:** 10% requests fail ([a](https://example.com/a#1)).  \n'
			'- **Arguments for:** 403 error.  \n- **Arguments against:** Uninspected.  \n- **Discriminating Check:** Check ACL.  \n- **Expert plausibility:** 65%  \n\n'
			'### 2.2. H-2: WAF rule\n- **Status:** unverified_check  \n- **Essence:** 10% requests hit WAF ([b](https://example.com/b#2)).  \n'
			'- **Arguments for:** Edge block.  \n- **Arguments against:** Not verified.  \n- **Discriminating Check:** Check WAF logs.  \n- **Expert plausibility:** 80%  \n'
		)
		exp_errs = DfAnalysisValidator(_problem_doc(exp_h, _VALID_M1_SINGLE.replace('H-1', 'H-1, H-2')), mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False)
		self.assertTrue(any(('UNVERIFIED_HYPOTHESIS_SCORE_CAP' in e for e in exp_errs)), exp_errs)
	# @used-by :mod:`unittest`
	def test_11_r2_null_issue_no_remediation_guard_general_aux_and_non_code_context(self) -> None:
		ok_ctx = {'turn': {'delegation': {'primary_inspection_step_count': 1}}}
		bypass = _problem_doc(_VALID_H1, '- **Mode:** no_remediation_required  \nSkipping fixes.  \n')
		b_errs = DfAnalysisValidator(bypass, mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False)
		self.assertTrue(any(('NO_REMEDIATION_REQUIRES_VERIFIED_CLEAN' in e for e in b_errs)), b_errs)
		bad_prev = _problem_doc('- **Status:** verified_clean  \nZero defects.  \n', '- **Mode:** no_remediation_required  \n\n' + _VALID_M1_SINGLE)
		p_errs = DfAnalysisValidator(bad_prev, mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False)
		self.assertTrue(any(('NO_REMEDIATION_REQUIRES_PREVENTIVE_STATUS' in e for e in p_errs)), p_errs)
		bad_clean_h = _problem_doc('- **Status:** verified_clean  \n\n' + _VALID_H1, _VALID_M1_SINGLE)
		ch_errs = DfAnalysisValidator(bad_clean_h, mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False)
		self.assertTrue(any(('VERIFIED_CLEAN_FORBIDS_ACTIVE_HYPOTHESES' in e for e in ch_errs)), ch_errs)
		non_code_gen = (
			'# 1. Proposal Copy Analysis\n\n## 1.1. H-1: Unclear pricing scope\n- **Status:** verified  \n'
			'- **Essence:** Client cited ambiguous pricing ([brief](https://example.com/brief#s1)).  \n'
			'- **Arguments for:** Quote `"pricing unclear"` in brief.  \n- **Arguments against:** Timeline also tight.  \n'
			'- **Proof:** Verbatim client feedback `"pricing unclear"` recorded in brief section 1.  \n- **Plausibility:** 92%  \n\n'
			'## 1.2. M-1: Clarify scope in documentation only\n- **Status:** selected  \n- **Mode:** single_canonical_fix  \n- **Target Cause:** H-1  \n'
			'- **Why No Fork:** Updating documentation only directly resolves copy ambiguity with no alternatives needed.  \n'
			'- **Essence:** Rewrite proposal documentation only with itemized milestones.  \n- **Arguments for:** Clear pricing.  \n- **Arguments against:** Adds 5 lines.  \n- **Score:** 95%  \n'
		)
		self.assertEqual([], DfAnalysisValidator(non_code_gen, mode='general', turn_context=ok_ctx).validate(include_heading_numbering=False))
		gen_aux = non_code_gen.replace('- **Plausibility:** 92%  \n', '') + '\n## 1.3. Excluded Checks\n- Budget mismatch: 5% ruled out.  \n'
		g_errs, g_tel = DfAnalysisValidator(gen_aux, mode='general', turn_context=ok_ctx).validate_with_telemetry(include_heading_numbering=False)
		self.assertEqual(1, sum((1 for e in g_errs if 'EXCLUDED_SECTION_SCORE_FORBIDDEN' in e)), g_errs)
		self.assertEqual(1, g_tel['hypothesis_count'])
	# @used-by :mod:`unittest`
	def test_12_r3_bold_inline_aux_dominant_ask_opts_proposal_slice_and_h4_invariants(self) -> None:
		ok_ctx = {'turn': {'delegation': {'primary_inspection_step_count': 1}}}
		bold_pct = _VALID_H1 + '\n**Excluded Checks:**\n- DNS outage: 5% ruled out.\n\nSummary noting 100% pass.  \n'
		bp_errs = DfAnalysisValidator(_problem_doc(bold_pct, _VALID_M1_SINGLE), mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False)
		self.assertTrue(any(('EXCLUDED_SECTION_SCORE_FORBIDDEN' in e for e in bp_errs)), bp_errs)
		bold_opt = _VALID_M1_SINGLE + '\n**Excluded Options:**\n- Вариант 1: Move cache to `/tmp/outside`.\n'
		bo_doc = _problem_doc(_VALID_H1, bold_opt)
		self.assertEqual([], DfAnalysisValidator(bo_doc, mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False))
		self.assertEqual([], ScatterBannerAuditor(bo_doc).audit())
		self.assertEqual([], DfAnalysisValidator(_problem_doc(_VALID_H1, _DOM_T1), requests=[{'text': 'Evaluate alternatives for cache architecture'}], mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False))
		no_opts_req = [{'text': 'Реализуй PARETO_TRADEOFF без альтернативных вариантов и with no trade-offs'}]
		self.assertEqual([], DfAnalysisValidator(_problem_doc(_VALID_H1, _VALID_M1_SINGLE), requests=no_opts_req, mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False))
		honest_why = _VALID_M1_SINGLE.replace('Canonicalizing the cache key with worktree root fixes the exact bug with zero architectural trade-off or behavioral risk.', 'A manual workaround or raising lock timeout fails to eliminate the cache collision root cause.')
		self.assertEqual([], DfAnalysisValidator(_problem_doc(_VALID_H1, honest_why), mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False))
		h4_inv = _DOM_T1.replace('### 4.3. System Invariants', '#### 4.2.1. System Invariants')
		self.assertEqual([], DfAnalysisValidator(_problem_doc(_VALID_H1, h4_inv), mode='problem', turn_context=ok_ctx).validate(include_heading_numbering=False))
if '__main__' == __name__:
	unittest.main()