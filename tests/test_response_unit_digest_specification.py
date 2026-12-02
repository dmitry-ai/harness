# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Implement ResponseUnitDigestSpecification for granular response receipt caching": https://github.com/dmitry-ai/harness/issues/514
from __future__ import annotations
from pathlib import Path
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
for _p in (SCRIPTS, Path(__file__).resolve().parent):
	if str(_p) not in sys.path:
		sys.path.insert(0, str(_p))
from test_arch_finding_supersession import CONV_A, CONV_B, index_data, record
_MIXED_DOC5 = '\n'.join((
	'Preamble note before headings.  ',
	'# \U0001d678. Что сделано',
	'Done summary.  ',
	'# \U0001d678\U0001d678. Новые проблемы',
	'## 1. Gate failure',
	'### 1.1. Метаданные',
	'```json',
	'{"Issue": "https://github.com/dmitry-ai/harness/issues/505"}',
	'```',
	'### 1.2. Описание',
	'Observed `ARCH-2` mismatch.  ',
	'### 1.3. Причины',
	'Monolithic `response_sha256` invalidation.  ',
	'### 1.4. Виновник',
	'Original implementation note.  ',
	'### 1.5. Способы устранения',
	'#### M-1-1. Granular unit specification',
	'Add `scripts/Df/Harness/Arch/UnitSpec.py` with `class UnitSpec` for `PreToolUse` and `ANSWER_GATES`.  ',
	'- **Pattern:** `Specification`  ',
	'- **Category:** `Behavioral`  ',
	'- **Intent:** Cache leaf architectural units.  ',
	'- **Participants:** `UnitSpec`  ',
	'- **Collaboration:** `Evaluator` delegates to `UnitSpec`.  ',
	'- **Consequences:** Non-architectural edits stay cached.  ',
	'#### M-1-2. Keep monolithic hash',
	'Leave `PreToolUse` unchanged and accept manual reruns.  ',
	'### 1.6. План',
	'Implement `M-1-1`.  ',
))
_LEGACY_FLAT = '\n'.join((
	'# Краткий вывод',
	'Audit touched `scripts/foo.py` inside the subsystem layer.  ',
	'# Разбор задачи 1',
	'# 0. Метаданные',
	'```json',
	'{"Issue": "https://github.com/dmitry-ai/harness/issues/410"}',
	'```',
	'# 1. Описание проблемы',
	'Gate failed on step 295.  ',
	'# 2. Анализ первопричин',
	'Cause H-1-1.  ',
	'# 3. Атрибуция',
	'Harness project.  ',
	'# 4. Постоянные системные решения',
	'## M-1-1. Fix gate with Strategy',
	'Implement `scripts/Df/Harness/Gate/Fix.py` with `class FixStrategy` and `arch-auditor` check.  ',
	'- **Pattern:** `Strategy`  ',
	'- **Category:** `Behavioral`  ',
	'- **Intent:** Decouple gate rules.  ',
	'- **Participants:** `FixStrategy`  ',
	'- **Collaboration:** Gate invokes strategy.  ',
	'- **Consequences:** Isolates policy changes.  ',
	'## M-1-2. Disable gate',
	'Turn off `ANSWER_GATES` globally.  ',
	'# Разбор задачи 2',
	'# 0. Метаданные',
	'```json',
	'{"Issue": "https://github.com/dmitry-ai/harness/issues/411"}',
	'```',
	'# 1. Описание проблемы',
	'Canary missed bare repo.  ',
	'# 2. Анализ первопричин',
	'Cause H-2-1.  ',
	'# 3. Атрибуция',
	'Harness project.  ',
	'# 4. Постоянные системные решения',
	'## M-2-1. Canary probe',
	'Update `scripts/Df/Harness/Gate/Canary.py` to check bare repos.  ',
	'- **Pattern:** `Proxy`  ',
	'- **Category:** `Structural`  ',
	'- **Intent:** Guard promotion.  ',
	'- **Participants:** `Canary`  ',
	'- **Collaboration:** Promoter calls proxy.  ',
	'- **Consequences:** Blocks broken snapshots.  ',
	'## M-2-2. Manual checklist',
	'Ask operators to verify manually.  ',
))
_NESTED_DOC5 = '\n'.join((
	'# Track 1: Core Gate',
	'## 0. Metadata',
	'```json',
	'{"Issue": "https://github.com/dmitry-ai/harness/issues/505"}',
	'```',
	'## 1. Description',
	'Observed failure on nested track.  ',
	'## 2. Causes',
	'Root cause text.  ',
	'## 3. Attribution',
	'Harness.  ',
	'## 4. Solutions',
	'### M-1-1. Specification wrapper',
	'Implement `scripts/Df/Harness/Arch/NestedSpec.py` with `class NestedSpec` and `ANSWER_GATES`.  ',
	'- **Pattern:** `Specification`  ',
	'- **Category:** `Behavioral`  ',
	'- **Intent:** Verify nested units.  ',
	'- **Participants:** `NestedSpec`  ',
	'- **Collaboration:** Evaluator calls NestedSpec.  ',
	'- **Consequences:** Safe caching.  ',
))
# @used-by :meth:`ResponseUnitDigestSpecificationTests.test_arch_titled_doc5_containers_and_approved_ancestor_intro_stay_cached()`
# @used-by :meth:`ResponseUnitDigestSpecificationTests.test_atomic_m_arch_units_and_ungrounded_ancestor_slices_fail_closed()`
# @used-by :meth:`ResponseUnitDigestSpecificationTests.test_legacy_flat_doc5_and_non_chimera_lazy_package_extraction()`
# @used-by :meth:`ResponseUnitDigestSpecificationTests.test_mutations_to_leaf_unit_problem_context_or_ancestor_slices_fail_closed()`
# @used-by :meth:`ResponseUnitDigestSpecificationTests.test_non_architectural_prose_edits_and_preamble_reuse_approved_receipt()`
# @used-by :meth:`ResponseUnitDigestSpecificationTests.test_preamble_candidate_metadata_header_and_missing_legacy_package()`
def _seed_project(base: Path) -> Path:
	proj = base / 'proj'
	(proj / 'rules').mkdir(parents=True)
	(proj / 'rules/12-architecture.md').write_text('# Architecture\n', encoding='utf-8')
	return proj
class ResponseUnitDigestSpecificationTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_arch_titled_doc5_containers_and_approved_ancestor_intro_stay_cached(self) -> None:
		from Df.Harness.Arch.Evaluator import Evaluator
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_project(Path(td).resolve())
			arch_mixed = _MIXED_DOC5.replace('## 1. Gate failure', '## 1. Architecture gate failure').replace('Original implementation note.', 'Culprit touched `PreToolUse` hook.').replace('Implement `M-1-1`.', 'Run `ANSWER_GATES` verification.').replace('### 1.5. Способы устранения\n', '### 1.5. Способы устранения\nCompare options for `arch-auditor`:\n')
			record(proj, CONV_A, kind='response', text=arch_mixed)
			ok_edit = arch_mixed.replace('accept manual reruns.', 'accept manual reruns in `PreToolUse`.').replace('Culprit touched `PreToolUse` hook.', 'Updated culprit note with `PreToolUse`.').replace('Run `ANSWER_GATES` verification.', 'Updated plan with `ANSWER_GATES`.')
			self.assertTrue(Evaluator().evaluate_response(proj, {}, ok_edit, conversation_id=CONV_A)['verified'])
			bad_intro = arch_mixed.replace('Compare options for `arch-auditor`:', 'Modify `scripts/rogue.py` via `arch-auditor`:')
			self.assertFalse(Evaluator().evaluate_response(proj, {}, bad_intro, conversation_id=CONV_A)['verified'])
			nested_then_flat = '\n'.join((
				'# Track 1: Core Gate',
				'## 0. Metadata',
				'```json',
				'{"Issue": "https://github.com/dmitry-ai/harness/issues/505"}',
				'```',
				'## 1. Description',
				'Desc A.',
				'## 2. Causes',
				'Cause A.',
				'# 4. Solutions',
				'## M-1-1. Engine',
				'Implement `scripts/a.py` with `class EngineA` and `PreToolUse`.',
				'- **Pattern:** `Strategy`',
				'- **Category:** `Behavioral`',
			))
			record(proj, CONV_A, kind='response', text=nested_then_flat)
			self.assertFalse(Evaluator().evaluate_response(proj, {}, nested_then_flat.replace('Cause A.', 'Cause B.'), conversation_id=CONV_A)['verified'])
	# @used-by :mod:`unittest`
	def test_atomic_m_arch_units_and_ungrounded_ancestor_slices_fail_closed(self) -> None:
		from Df.Harness.Arch.Evaluator import Evaluator
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_project(Path(td).resolve())
			record(proj, CONV_A, kind='response', text=_MIXED_DOC5)
			nested_m = _MIXED_DOC5.replace('- **Pattern:** `Specification`  ', '##### Pattern 1: Specification\n- **Pattern:** `Specification`  ')
			record(proj, CONV_A, kind='response', text=nested_m)
			rogue_sub = nested_m.replace('#### M-1-2.', '##### Concrete Changes\nAdd `scripts/Df/Harness/Arch/Rogue.py` with `class Rogue`, `PreToolUse`, `STOP_GATES`.\n#### M-1-2.')
			self.assertFalse(Evaluator().evaluate_response(proj, {}, rogue_sub, conversation_id=CONV_A)['verified'])
			arch_sec = '# Intro\nPlain note.\n## Architecture (Software Design Patterns)\n### Pattern 1: Specification\nImplement `scripts/a.py` with `class SpecA` in `PreToolUse`.\n- **Pattern:** `Specification`\n- **Category:** `Behavioral`\n'
			record(proj, CONV_A, kind='response', text=arch_sec)
			self.assertTrue(Evaluator().evaluate_response(proj, {}, arch_sec.replace('Plain note.', 'Updated note.'), conversation_id=CONV_A)['verified'])
			self.assertFalse(Evaluator().evaluate_response(proj, {}, arch_sec + '### Rogue Subsystem\nAdd `scripts/r.py` with `class Rogue` and `STOP_GATES`.\n', conversation_id=CONV_A)['verified'])
			ungrounded_sol = _MIXED_DOC5.replace('### 1.5. Способы устранения\n', '### 1.5. Способы устранения\nIntroduce `scripts/Df/Harness/Arch/Rogue.py` with `class Rogue` and `STOP_GATES`.\n')
			ungrounded_prob = _MIXED_DOC5.replace('## 1. Gate failure\n', '## 1. Gate failure\nIntroduce `scripts/Df/Harness/Arch/Rogue.py` with `class Rogue` and `STOP_GATES`.\n')
			rogue_sol_child = _MIXED_DOC5.replace('### 1.6. План', '#### Rogue Subsystem\nAdd `scripts/Df/Harness/Arch/Rogue.py` with `class Rogue` and `PreToolUse`.\n### 1.6. План')
			arch_track = _NESTED_DOC5.replace('# Track 1: Core Gate', '# Track 1: Core Architecture')
			record(proj, CONV_A, kind='response', text=arch_track)
			self.assertTrue(Evaluator().evaluate_response(proj, {}, arch_track.replace('Harness.', 'Harness repo.'), conversation_id=CONV_A)['verified'])
			bad_arch_track = arch_track.replace('# Track 1: Core Architecture\n', '# Track 1: Core Architecture\nModify `scripts/rogue.py` directly.\n')
			for cand in (ungrounded_sol, ungrounded_prob, rogue_sol_child, bad_arch_track):
				self.assertFalse(Evaluator().evaluate_response(proj, {}, cand, conversation_id=CONV_A)['verified'], cand[:90])
	# @used-by :mod:`unittest`
	def test_legacy_flat_doc5_and_non_chimera_lazy_package_extraction(self) -> None:
		from Df.Harness.Arch.Evaluator import Evaluator
		from Df.Harness.Arch.ResponseUnitDigestSpecification import ResponseUnitDigestSpecification
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_project(Path(td).resolve())
			wt = proj / '\ua616/data/worktrees/wt-505'
			(wt / 'rules').mkdir(parents=True)
			(wt / 'rules/12-architecture.md').write_text('# Architecture\n', encoding='utf-8')
			units = ResponseUnitDigestSpecification.extract_units(_LEGACY_FLAT)
			self.assertEqual(2, len(units['leaf_units']))
			record(proj, CONV_A, kind='response', text=_LEGACY_FLAT)
			idx_p = proj / '\ua616/data/arch-reviews/index.json'
			idx = json.loads(idx_p.read_text(encoding='utf-8'))
			for subj in idx['approved_subjects'].values():
				subj.pop('arch_unit_hashes', None)
				subj.pop('parent_id', None)
			idx_p.write_text(json.dumps(idx, ensure_ascii=False, indent=2), encoding='utf-8')
			appended = _LEGACY_FLAT + '\n\nПримечание: создан тикет https://github.com/dmitry-ai/harness/issues/419.  \n'
			self.assertTrue(Evaluator().evaluate_response(proj, {}, appended, conversation_id=CONV_A)['verified'])
			self.assertTrue(Evaluator().evaluate_response(wt, {}, appended, conversation_id=CONV_A)['verified'])
			prep = ReviewStore.prepare_package(wt, CONV_A, kind='response', response_text=appended)
			self.assertTrue(prep['cached_approval'])
			edited_m2 = appended.replace('Promoter calls proxy.', 'Promoter bypasses proxy.')
			self.assertFalse(Evaluator().evaluate_response(proj, {}, edited_m2, conversation_id=CONV_A)['verified'])
	# @used-by :mod:`unittest`
	def test_mutations_to_leaf_unit_problem_context_or_ancestor_slices_fail_closed(self) -> None:
		from Df.Harness.Arch.Evaluator import Evaluator
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_project(Path(td).resolve())
			record(proj, CONV_A, kind='response', text=_MIXED_DOC5)
			bad_collab = _MIXED_DOC5.replace('`Evaluator` delegates to `UnitSpec`.', '`Evaluator` mutates `UnitSpec`.')
			bad_desc = _MIXED_DOC5.replace('Observed `ARCH-2` mismatch.', 'Observed `TDD` mismatch.')
			bad_cause = _MIXED_DOC5.replace('Monolithic `response_sha256` invalidation.', 'Other cause.')
			bad_new_unit = _MIXED_DOC5 + '\n#### M-1-3. New arch unit\nImplement `scripts/x.py` with `class ExtraGate` in `PreToolUse`.\n- **Pattern:** `Proxy`\n- **Category:** `Structural`\n'
			bad_anc_doc5 = _MIXED_DOC5.replace('### 1.5. Способы устранения\n', '### 1.5. Способы устранения\n- **Pattern:** `Facade`\n')
			for cand in (bad_collab, bad_desc, bad_cause, bad_new_unit, bad_anc_doc5):
				res = Evaluator().evaluate_response(proj, {}, cand, conversation_id=CONV_A)
				self.assertFalse(res['verified'], cand[:80])
				self.assertTrue(any(('MISSING_ARCH_AUDIT_RECEIPT' in v for v in res['violations'])))
			record(proj, CONV_A, kind='response', text=_NESTED_DOC5)
			self.assertTrue(Evaluator().evaluate_response(proj, {}, _NESTED_DOC5.replace('Harness.', 'Harness repo.'), conversation_id=CONV_A)['verified'])
			self.assertFalse(Evaluator().evaluate_response(proj, {}, _NESTED_DOC5.replace('Root cause text.', 'Changed root cause.'), conversation_id=CONV_A)['verified'])
			non_doc5 = '## Target Architecture\nPlain overview.\n### M-1-1. Engine\nImplement `scripts/e.py` with `class Engine` in `PreToolUse`.\n- **Pattern:** `Strategy`\n- **Category:** `Behavioral`\n'
			record(proj, CONV_A, kind='response', text=non_doc5)
			self.assertTrue(Evaluator().evaluate_response(proj, {}, non_doc5.replace('Plain overview.', 'Updated overview.'), conversation_id=CONV_A)['verified'])
			self.assertFalse(Evaluator().evaluate_response(proj, {}, non_doc5.replace('Plain overview.', 'Modify `scripts/rogue.py` directly.'), conversation_id=CONV_A)['verified'])
	# @used-by :mod:`unittest`
	def test_non_architectural_prose_edits_and_preamble_reuse_approved_receipt(self) -> None:
		from Df.Harness.Arch.Evaluator import Evaluator
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_project(Path(td).resolve())
			record(proj, CONV_A, kind='response', text=_MIXED_DOC5)
			idx = index_data(proj)
			subj = next(iter(idx['approved_subjects'].values()))
			self.assertEqual(1, len(subj.get('arch_unit_hashes') or ()))
			edited = _MIXED_DOC5.replace('Preamble note before headings.', 'Updated preamble note.').replace('Done summary.', 'Updated summary with https://github.com/dmitry-ai/harness/issues/505 link.').replace('Original implementation note.', 'Updated culprit details.').replace('Implement `M-1-1`.', 'Updated plan step.').replace('accept manual reruns.', 'accept manual reruns with extra prose.')
			self.assertTrue(Evaluator().evaluate_response(proj, {}, edited, conversation_id=CONV_A)['verified'])
			self.assertFalse(Evaluator().evaluate_response(proj, {}, edited, conversation_id=CONV_B)['verified'])
			self.assertTrue(Evaluator().evaluate_response(proj, {}, _MIXED_DOC5, conversation_id=None)['verified'])
			self.assertFalse(Evaluator().evaluate_response(proj, {}, edited, conversation_id=None)['verified'])
			prep = ReviewStore.prepare_package(proj, CONV_A, kind='response', response_text=edited)
			self.assertTrue(prep['cached_approval'])
	# @used-by :mod:`unittest`
	def test_preamble_candidate_metadata_header_and_missing_legacy_package(self) -> None:
		from Df.Harness.Arch.Evaluator import Evaluator
		from Df.Harness.Arch.ResponseUnitDigestSpecification import ResponseUnitDigestSpecification
		from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_project(Path(td).resolve())
			pre_arch = 'Implement `scripts/p.py` with `class PreEngine` in `PreToolUse` and `"architecture_change"`.  \n- **Pattern:** `Strategy`  \n- **Category:** `Behavioral`  \n\n# Notes\nOrdinary notes.  \n'
			record(proj, CONV_A, kind='response', text=pre_arch)
			self.assertTrue(Evaluator().evaluate_response(proj, {}, pre_arch.replace('Ordinary notes.', 'Updated notes.'), conversation_id=CONV_A)['verified'])
			self.assertFalse(Evaluator().evaluate_response(proj, {}, pre_arch.replace('PreEngine', 'OtherEngine'), conversation_id=CONV_A)['verified'])
			wrapped = HeaderRenderer.prepend(pre_arch.replace('Ordinary notes.', 'Wrapped notes.'), {'Time': '2026-12-02 03:00:00 UTC+3', 'Project': {'Name': 'Harness', 'Path': str(proj)}})
			self.assertTrue(Evaluator().evaluate_response(proj, {}, wrapped, conversation_id=CONV_A)['verified'])
			idx_p = proj / '\ua616/data/arch-reviews/index.json'
			idx = json.loads(idx_p.read_text(encoding='utf-8'))
			for subj in idx['approved_subjects'].values():
				subj.pop('arch_unit_hashes', None)
				subj['response_sha256'] = '0' * 64
			self.assertFalse(ResponseUnitDigestSpecification(pre_arch.replace('Ordinary notes.', 'Tampered legacy.'), roots=[proj]).is_satisfied_by(idx, CONV_A))
			for subj in idx['approved_subjects'].values():
				subj['package'] = '\ua616/data/arch-reviews/packages/missing.json'
			self.assertFalse(ResponseUnitDigestSpecification('Plain text without units.', roots=[proj]).is_satisfied_by(idx, CONV_A))
			self.assertFalse(ResponseUnitDigestSpecification(pre_arch.replace('Ordinary notes.', 'Broken legacy.'), roots=[proj]).is_satisfied_by(idx, CONV_A))
if '__main__' == __name__:
	unittest.main()
