# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest import mock
from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
from Df.Harness.Arch.ConvergenceMetricsEvaluator import ConvergenceMetricsEvaluator
from Df.Harness.Arch.DeltaPinnedAudit import DeltaPinnedAudit
from Df.Harness.Arch.Enforcement import Enforcement as ArchEnforcement
from Df.Harness.Arch.EvidenceMementoHydrator import EvidenceMementoHydrator
from Df.Harness.Arch.ImpactManifestBuilder import ImpactManifestBuilder
from Df.Harness.Arch.ModuleBlobStore import ModuleBlobStore
from Df.Harness.Arch.ParadigmInvariantSpecification import ParadigmInvariantSpecification
from Df.Harness.Arch.PrePrepareStaticGate import PrePrepareStaticGate
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
from Df.Harness.Arch.ReviewLedgerWriter import ReviewLedgerWriter
from Df.Harness.Arch.ReviewStore import ReviewStore
from Df.Harness.Arch.SpecScopeShrinkageSpecification import SpecScopeShrinkageSpecification
from Df.Harness.Git.LandSuiteRunner import LandSuiteRunner
from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
from agent_tools.tdd import diff_executability
import atexit
import json
import shutil
import tempfile
import unittest
# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
class T70(unittest.TestCase):
	_TMP_ROOT = Path(tempfile.mkdtemp(prefix='df_t70_')).resolve()
	_WARM = (DeltaPinnedAudit, EvidenceMementoHydrator, EvidenceWorkspace, ImpactManifestBuilder, LandSuiteRunner, ModuleBlobStore, ParadigmInvariantSpecification, ReviewLedgerWriter, diff_executability)
	atexit.register(shutil.rmtree, _TMP_ROOT, True)
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`T70._seed_store_round1()`
	# @used-by :meth:`T70.t11()`
	# @used-by :meth:`T70.t12()`
	# @used-by :meth:`T70.t3()`
	# @used-by :meth:`T70.t5()`
	# @used-by :meth:`T70.t6()`
	# @used-by :meth:`T70.t8()`
	# @used-by :meth:`T70.t9()`
	@classmethod
	def _case_dir(cls, name: str) -> Path:
		d = cls._TMP_ROOT / name
		d.mkdir(parents=True, exist_ok=True)
		return d
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`T70.t10()`
	# @used-by :meth:`T70.t7()`
	@classmethod
	def _seed_store_round1(cls, name: str) -> tuple[Path, Path, str, str]:
		root = cls._case_dir(name)
		repo = root / 'repo'
		f_rel = 'scripts/Df/Harness/Arch/Foo.py'
		(repo / f_rel).parent.mkdir(parents=True, exist_ok=True)
		(repo / f_rel).write_text('class Foo:\n\tdef run(self) -> int:\n\t\treturn 1\n', encoding='utf-8')
		r1_spec = cls._spec(('Keep first requirement intact', 'Keep second requirement intact'), ('Enforce criterion one', 'Enforce criterion two'), f_rel)
		iss_url = 'https://github.com/dmitry-ai/harness/issues/1037'
		key = ConvergenceLedger.artifact_key(iss_url, 'design', target_repo=repo.as_posix())
		probs, acs = SpecScopeShrinkageSpecification.extract_section_items(r1_spec)
		ReviewIndexRepository.locked_update(root, lambda idx: (idx.setdefault('convergence_ledgers', {}).update({key: {'artifact_key': key, 'issue_url': iss_url, 'round1_acceptance_items': acs, 'round1_problem_items': probs, 'state': 'CONVERGING', 'subject_kind': 'design', 'target_repo': repo.as_posix(), 'total_rounds': 1}}), True))
		return (root, repo, iss_url, cls._spec(('Keep first requirement intact',), ('Enforce criterion one',), f_rel))
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`T70._seed_store_round1()`
	# @used-by :meth:`T70.t11()`
	# @used-by :meth:`T70.t4()`
	# @used-by :meth:`T70.t5()`
	# @used-by :meth:`T70.t9()`
	@staticmethod
	def _spec(problems: tuple[str, ...], acs: tuple[str, ...], mod_rel: str='scripts/Df/Harness/Arch/Foo.py') -> str:
		p_lines = '\n'.join((f'{i}. {t}' for i, t in enumerate(problems, 1)))
		a_lines = '\n'.join((f'{i}. {t}' for i, t in enumerate(acs, 1)))
		return f'Parent: [Issue #999](https://github.com/dmitry-ai/harness/issues/999)\n\n# Problem\n\n{p_lines}\n\n# Acceptance Criteria\n\n{a_lines}\n\n## Architecture (Software Design Patterns)\n\n### Pattern 1: Specification\n- **Pattern:** Specification\n- **Category:** Behavioral\n- **Intent:** Validate Round 2 scope retention.\n- **Participants:** `{mod_rel}`\n- **Collaboration:** `{mod_rel}` validates Round 2 inputs.\n- **Consequences:** Deterministic Tier-0 rejection.\n'
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`T70.t10()`
	# @used-by :meth:`T70.t11()`
	# @used-by :meth:`T70.t5()`
	# @used-by :meth:`T70.t6()`
	@staticmethod
	def _write_issue_ev(root: Path, num: int, *, state: str='open', parent_number: int | None=999) -> Path:
		slug = 'dmitry-ai/harness'
		ev_dir = root / '\ua616/KB/Evidence/GitHub' / slug.replace('/', '__')
		ev_dir.mkdir(parents=True, exist_ok=True)
		body = f'Parent: [Issue #{parent_number}](https://github.com/{slug}/issues/{parent_number})\n\n# Problem\n\nSplit item.\n' if None is not parent_number else '# Problem\n\nRoot item.\n'
		p = ev_dir / f'issue-{num}.json'
		p.write_text(json.dumps({'body': body, 'html_url': f'https://github.com/{slug}/issues/{num}', 'issue_number': num, 'number': num, 'parent_number': parent_number, 'repo': slug, 'state': state, 'title': f'Issue {num}'}), encoding='utf-8')
		return p
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		md = '```markdown\n# Problem\n1. Ignored fenced problem\n```\n# Problem\n1. First real problem item\n   continued on next line\n2. Second real problem item\n\n# Acceptance Criteria\n- Alpha criterion\n- Beta criterion\n\n## Notes\nIgnored note\n'
		probs, acs = SpecScopeShrinkageSpecification.extract_section_items(md)
		self.assertEqual(['first real problem item continued on next line', 'second real problem item'], probs)
		self.assertEqual(['alpha criterion', 'beta criterion'], acs)
		self.assertEqual(([], []), SpecScopeShrinkageSpecification.extract_section_items(None))
		self.assertEqual(([], []), SpecScopeShrinkageSpecification.extract_section_items('~~~\n# Acceptance Criteria\n- fenced\n~~~\n'))
		p_only, _ = SpecScopeShrinkageSpecification.extract_section_items('# Problem\n<!-- note -->\nParagraph alpha\ncontinued line\n\nParagraph beta\n')
		self.assertEqual(['paragraph alpha continued line', 'paragraph beta'], p_only)
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		s_base = 'class Foo:\n\tdef run(self, x: int) -> int:\n\t\treturn x + 1\n'
		s_comm = '# header comment\n"""Module docstring."""\nclass Foo:\n\t"""Class docstring."""\n\t# @used-by tests/1.py\n\tdef run(self, x: int) -> int:\n\t\t"""Method docstring."""\n\t\treturn x + 1\n'
		s_exec = 'class Foo:\n\tdef run(self, x: int) -> int:\n\t\treturn x + 2\n'
		d_base = SpecScopeShrinkageSpecification.stripped_ast_digest(s_base)
		self.assertIsNotNone(d_base)
		self.assertEqual(d_base, SpecScopeShrinkageSpecification.stripped_ast_digest(s_comm))
		self.assertNotEqual(d_base, SpecScopeShrinkageSpecification.stripped_ast_digest(s_exec))
		self.assertIsNone(SpecScopeShrinkageSpecification.stripped_ast_digest('def broken(:\n'))
		self.assertIsNone(SpecScopeShrinkageSpecification.stripped_ast_digest(None))
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		repo = self._case_dir('r1_memento')
		mod = repo / 'scripts/Df/Harness/Arch/Foo.py'
		mod.parent.mkdir(parents=True, exist_ok=True)
		src = 'class Foo:\n\tdef run(self) -> int:\n\t\treturn 1\n'
		mod.write_text(src, encoding='utf-8')
		spec = '# Problem\n1. Gap alpha\n# Acceptance Criteria\n1. Fix alpha\n'
		pkg = {'issue_url': 'https://github.com/dmitry-ai/harness/issues/1037', 'module_hashes': {'scripts/Df/Harness/Arch/Foo.py': 'aaa'}, 'modules': {'scripts/Df/Harness/Arch/Foo.py': {'sha256': 'aaa'}}, 'spec_text': spec, 'subject_kind': 'code_diff', 'target_repo': repo.as_posix()}
		entry: dict = {}
		ConvergenceMetricsEvaluator.update_cycle_baseline(entry, 1, pkg, 'sha1', [{'id': 'F1', 'severity': 'significant', 'status': 'open', 'target': 'scripts/Df/Harness/Arch/Foo.py'}])
		self.assertEqual(['gap alpha'], entry['round1_problem_items'])
		self.assertEqual(['fix alpha'], entry['round1_acceptance_items'])
		self.assertEqual(SpecScopeShrinkageSpecification.stripped_ast_digest(src), entry['round1_flagged_ast_digests']['scripts/Df/Harness/Arch/Foo.py'])
		self.assertEqual(SpecScopeShrinkageSpecification.stripped_ast_digest(src), entry['round1_module_ast_digests']['scripts/Df/Harness/Arch/Foo.py'])
		idx = {'convergence_ledgers': {ConvergenceLedger.artifact_key(pkg['issue_url'], 'code_diff', target_repo=pkg['target_repo']): entry}}
		approved = ConvergenceLedger.record_verdict(idx, pkg, {'findings': [], 'result': 'approved'}, review_id='r:1', package_sha256='sha2', parent_id='p1')
		self.assertEqual(([], [], {}), (approved['round1_problem_items'], approved['round1_acceptance_items'], approved['round1_flagged_ast_digests']))
		self.assertEqual({}, approved['round1_module_ast_digests'])
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		r1_spec = self._spec(('Capture Round 1 problem baseline items', 'Reject zero AST remediation diffs'), ('Extract CommonMark problem and acceptance criteria items', 'Verify stripped AST digests against base'))
		probs, acs = SpecScopeShrinkageSpecification.extract_section_items(r1_spec)
		entry = {'issue_url': 'https://github.com/dmitry-ai/harness/issues/1037', 'round1_acceptance_items': acs, 'round1_problem_items': probs, 'total_rounds': 1}
		self.assertEqual([], SpecScopeShrinkageSpecification.evaluate_round2('design', r1_spec, {**entry, 'total_rounds': 0}, {}))
		refined = self._spec(('Capture Round 1 problem baseline items deterministically', 'Reject zero AST remediation diffs on code_diff'), ('Extract CommonMark problem and acceptance criteria items without regex', 'Verify stripped AST digests against base commit', 'Keep tests under 100ms'))
		self.assertEqual([], SpecScopeShrinkageSpecification.evaluate_round2('design', refined, entry, {}))
		shrunk_p = self._spec(('Capture Round 1 problem baseline items',), ('Extract CommonMark problem and acceptance criteria items', 'Verify stripped AST digests against base'))
		self.assertTrue(any(('SPEC_SCOPE_SHRINKAGE' in e for e in SpecScopeShrinkageSpecification.evaluate_round2('design', shrunk_p, entry, {}))))
		hollow_ac = self._spec(('Capture Round 1 problem baseline items', 'Reject zero AST remediation diffs'), ('Extract CommonMark problem and acceptance criteria items', 'Update unrelated readme prose only'))
		self.assertTrue(any(('SPEC_SCOPE_SHRINKAGE' in e for e in SpecScopeShrinkageSpecification.evaluate_round2('design', hollow_ac, entry, {}))))
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		root = self._case_dir('waivers')
		self._write_issue_ev(root, 1037, state='open', parent_number=999)
		self._write_issue_ev(root, 1038, state='open', parent_number=999)
		self._write_issue_ev(root, 1039, state='closed', parent_number=999)
		self._write_issue_ev(root, 1040, state='open', parent_number=None)
		shrunk = self._spec(('Item one kept',), ('Crit one kept',))
		base_entry = {'issue_url': 'https://github.com/dmitry-ai/harness/issues/1037', 'round1_acceptance_items': ['crit one kept', 'crit two dropped'], 'round1_problem_items': ['item one kept', 'item two dropped'], 'total_rounds': 1}
		self.assertEqual([], SpecScopeShrinkageSpecification.evaluate_round2('design', shrunk, {**base_entry, 'scoped_boundary_ruling': {'ruling_id': 'R-1'}}, {'root': root}))
		self.assertEqual([], SpecScopeShrinkageSpecification.evaluate_round2('design', shrunk, {**base_entry, 'remediation_log': [{'id': 'F1', 'summary': 'Split to https://github.com/dmitry-ai/harness/issues/1038'}]}, {'root': root}))
		self.assertEqual([], SpecScopeShrinkageSpecification.evaluate_round2('design', shrunk, {**base_entry, 'remediation_log': [{'change': 'Split to https://github.com/dmitry-ai/harness/issues/1038', 'id': 'F1'}]}, {'root': root}))
		self.assertTrue(SpecScopeShrinkageSpecification.evaluate_round2('design', shrunk, {**base_entry, 'remediation_log': ['Self ref https://github.com/dmitry-ai/harness/issues/1037']}, {'root': root}))
		self.assertTrue(SpecScopeShrinkageSpecification.evaluate_round2('design', shrunk, {**base_entry, 'remediation_log': ['Closed https://github.com/dmitry-ai/harness/issues/1039']}, {'root': root}))
		self.assertTrue(SpecScopeShrinkageSpecification.evaluate_round2('design', shrunk, {**base_entry, 'remediation_log': ['Unparented https://github.com/dmitry-ai/harness/issues/1040']}, {'root': root}))
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		root = self._case_dir('zero_ast')
		repo = root / 'repo'
		f_rel, h_rel = ('scripts/Df/Harness/Arch/Foo.py', 'scripts/Df/Harness/Arch/Bar.py')
		(repo / f_rel).parent.mkdir(parents=True, exist_ok=True)
		base_src = 'class Foo:\n\tdef run(self) -> int:\n\t\treturn 1\n'
		(repo / f_rel).write_text('# comment only edit\n' + base_src, encoding='utf-8')
		entry = {'issue_url': 'https://github.com/dmitry-ai/harness/issues/1037', 'round1_flagged_modules': [f_rel], 'total_rounds': 1}
		errs = SpecScopeShrinkageSpecification.evaluate_round2('code_diff', None, entry, {'base_texts': {f_rel: base_src}, 'modules': {f_rel: {'sha256': 'x'}}, 'repo': repo, 'root': root})
		self.assertTrue(any(('ZERO_AST_REMEDIATION_DIFF' in e for e in errs)))
		(repo / h_rel).write_text('class Bar:\n\tdef go(self) -> int:\n\t\treturn 2\n', encoding='utf-8')
		self.assertEqual([], SpecScopeShrinkageSpecification.evaluate_round2('code_diff', None, entry, {'base_texts': {f_rel: base_src, h_rel: None}, 'modules': {f_rel: {'sha256': 'x'}, h_rel: {'sha256': 'y'}}, 'repo': repo, 'root': root}))
		self._write_issue_ev(root, 1037, state='open', parent_number=999)
		self._write_issue_ev(root, 1041, state='open', parent_number=999)
		self.assertEqual([], SpecScopeShrinkageSpecification.evaluate_round2('code_diff', None, {**entry, 'remediation_log': ['Deferred to https://github.com/dmitry-ai/harness/issues/1041']}, {'base_texts': {f_rel: base_src}, 'modules': {f_rel: {'sha256': 'x'}}, 'repo': repo, 'root': root}))
		self.assertEqual([], SpecScopeShrinkageSpecification.evaluate_round2('code_diff', None, {**entry, 'remediation_log': [{'action': 'Deferred to https://github.com/dmitry-ai/harness/issues/1041', 'id': 'F1'}]}, {'base_texts': {f_rel: base_src}, 'modules': {f_rel: {'sha256': 'x'}}, 'repo': repo, 'root': root}))
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		root, repo, iss_url, shrunk = self._seed_store_round1('store_wire_reject')
		with mock.patch.object(ArchEnforcement, 'arch_index_paths', return_value=[ReviewIndexRepository.index_path(root)]), self.assertRaisesRegex(ValueError, 'SPEC_SCOPE_SHRINKAGE'):
			ReviewStore.prepare_package(root, 'parent-1', kind='design', spec_text=shrunk, repo=repo, issue_url=iss_url)
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		root = self._case_dir('wt_reg_guard')
		(root / 'tests').mkdir(exist_ok=True)
		(root / '.git').mkdir(exist_ok=True)
		(root / '.git/config').write_text('[remote "origin"]\n\turl = https://github.com/dmitry-ai/harness.git\n', encoding='utf-8')
		ver = WorktreeRebaseVerifier(root, root, 'task/x', 'main', run_tests=True, workers=1)
		p_no_test = {'blocked_error': None, 'diff_info': {'executable_files': ['scripts/Df/Harness/Arch/Foo.py'], 'file_categories': {'scripts/Df/Harness/Arch/Foo.py': 'executable', 'tests/1–20/1.py': 'comment_only'}}, 'should_run_tests': True}
		with mock.patch('agent_tools.tdd.diff_executability.resolve_land_test_plan', return_value=p_no_test):
			err, runs, _, _ = ver._WorktreeRebaseVerifier__run_land_checks()
		self.assertEqual(('missing_regression_test', 0), (err['stage'], runs))
		p_with_test = {'blocked_error': None, 'diff_info': {'executable_files': ['scripts/Df/Harness/Arch/Foo.py', 'tests/61–80/70.py']}, 'should_run_tests': True}
		self.assertIsNone(ver._WorktreeRebaseVerifier__missing_regression_test_error(p_with_test))
		self.assertIsNone(ver._WorktreeRebaseVerifier__missing_regression_test_error({**p_no_test, 'should_run_tests': False}))
		(root / '.git/config').write_text('[remote "origin"]\n\turl = https://github.com/acme/other.git\n', encoding='utf-8')
		self.assertIsNone(ver._WorktreeRebaseVerifier__missing_regression_test_error(p_no_test))
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		root = self._case_dir('pre_gate_wire')
		repo = root / 'repo'
		f_rel = 'scripts/Df/Harness/Arch/Foo.py'
		(repo / f_rel).parent.mkdir(parents=True, exist_ok=True)
		src = 'class Foo:\n\tdef run(self) -> int:\n\t\treturn 1\n'
		(repo / f_rel).write_text('# comment only\n' + src, encoding='utf-8')
		spec = self._spec(('Item A',), ('Crit A',), f_rel)
		entry = {'issue_url': 'https://github.com/dmitry-ai/harness/issues/1037', 'round1_acceptance_items': ['crit a', 'crit b'], 'round1_problem_items': ['item a'], 'total_rounds': 1}
		with self.assertRaisesRegex(ValueError, 'SPEC_SCOPE_SHRINKAGE'):
			PrePrepareStaticGate.prepare_artifacts('design', spec_text=spec, response_text=None, repo=repo, modules={f_rel: {'sha256': 'a'}}, root=root, ledger_entry=entry)
		with mock.patch.object(PrePrepareStaticGate, '_PrePrepareStaticGate__raise_pre_errors', return_value={f_rel: src}), self.assertRaisesRegex(ValueError, 'ZERO_AST_REMEDIATION_DIFF'):
			PrePrepareStaticGate.prepare_artifacts('code_diff', spec_text=None, response_text=None, repo=repo, modules={f_rel: {'sha256': 'a'}}, root=root, ledger_entry={'issue_url': 'https://github.com/dmitry-ai/harness/issues/1037', 'round1_flagged_modules': [f_rel], 'total_rounds': 1})
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		root, repo, iss_url, shrunk = self._seed_store_round1('store_wire_waive')
		self._write_issue_ev(root, 1037, state='open', parent_number=999)
		self._write_issue_ev(root, 1042, state='open', parent_number=999)
		with mock.patch.object(ArchEnforcement, 'arch_index_paths', return_value=[ReviewIndexRepository.index_path(root)]):
			res = ReviewStore.prepare_package(root, 'parent-1', kind='design', spec_text=shrunk, repo=repo, issue_url=iss_url, remediation_log=[{'id': 'F1', 'summary': 'Split to https://github.com/dmitry-ai/harness/issues/1042'}])
		self.assertTrue(res['valid'])
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		root = self._case_dir('waiver_strict')
		self._write_issue_ev(root, 99010, state='open', parent_number=None)
		self._write_issue_ev(root, 99011, state='open', parent_number=888)
		ov_dir = root / '_/\ua616/KB/Evidence/GitHub/dmitry-ai__harness'
		ov_dir.mkdir(parents=True, exist_ok=True)
		(ov_dir / 'issue-99012.json').write_text(json.dumps({'issue': {'number': 99012, 'parent_number': 99010, 'state': 'open'}}), encoding='utf-8')
		other_dir = root / '\ua616/KB/Evidence/GitHub/other__repo'
		other_dir.mkdir(parents=True, exist_ok=True)
		(other_dir / 'issue-99013.json').write_text(json.dumps({'number': 99013, 'parent_number': 99010, 'state': 'open'}), encoding='utf-8')
		shrunk = self._spec(('Kept',), ('Crit kept',))
		base = {'issue_url': 'https://github.com/dmitry-ai/harness/issues/99010', 'round1_acceptance_items': ['crit kept', 'crit gone'], 'round1_problem_items': ['kept', 'gone'], 'total_rounds': 1}
		self.assertTrue(SpecScopeShrinkageSpecification.evaluate_round2('design', shrunk, {**base, 'remediation_log': ['https://github.com/dmitry-ai/harness/issues/99011']}, {'root': root}))
		self.assertTrue(SpecScopeShrinkageSpecification.evaluate_round2('design', shrunk, {**base, 'remediation_log': ['https://github.com/other/repo/issues/99013']}, {'root': root}))
		self.assertEqual([], SpecScopeShrinkageSpecification.evaluate_round2('design', shrunk, {**base, 'remediation_log': ['https://github.com/dmitry-ai/harness/issues/99012']}, {'root': root}))
		self.assertIsNone(TestLayoutSpecification.missing_harness_regression_test_error(root, root, {'should_run_tests': False}))
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		root = self._case_dir('revert_and_comment')
		repo = root / 'repo'
		f_rel, h_rel, n_rel = ('scripts/Df/Harness/Arch/Foo.py', 'scripts/Df/Harness/Arch/Bar.py', 'scripts/Df/Harness/Arch/New.py')
		(repo / f_rel).parent.mkdir(parents=True, exist_ok=True)
		base_f, r1_f = ('class Foo:\n\tdef run(self) -> int:\n\t\treturn 0\n', 'class Foo:\n\tdef run(self) -> int:\n\t\treturn 1\n')
		base_h, r1_h = ('class Bar:\n\tdef go(self) -> int:\n\t\treturn 0\n', 'class Bar:\n\tdef go(self) -> int:\n\t\treturn 2\n')
		(repo / f_rel).write_text(base_f, encoding='utf-8')
		(repo / h_rel).write_text('# comment only r2\n' + r1_h, encoding='utf-8')
		d_r1_f, d_r1_h = (SpecScopeShrinkageSpecification.stripped_ast_digest(r1_f), SpecScopeShrinkageSpecification.stripped_ast_digest(r1_h))
		entry = {'issue_url': 'https://github.com/dmitry-ai/harness/issues/99001', 'round1_flagged_ast_digests': {f_rel: d_r1_f}, 'round1_flagged_modules': [f_rel], 'round1_module_ast_digests': {f_rel: d_r1_f, h_rel: d_r1_h}, 'round1_module_hashes': {f_rel: 'a', h_rel: 'b'}, 'total_rounds': 1}
		errs_rev = SpecScopeShrinkageSpecification.evaluate_round2('code_diff', None, entry, {'base_texts': {f_rel: base_f, h_rel: base_h}, 'modules': {h_rel: {'sha256': 'b2'}}, 'repo': repo, 'root': root})
		self.assertTrue(any(('ZERO_AST_REMEDIATION_DIFF' in e for e in errs_rev)))
		errs_del = SpecScopeShrinkageSpecification.evaluate_round2('code_diff', None, {'issue_url': 'https://github.com/dmitry-ai/harness/issues/99001', 'round1_flagged_ast_digests': {n_rel: d_r1_f}, 'round1_flagged_modules': [n_rel], 'total_rounds': 1}, {'base_texts': {n_rel: None}, 'modules': {}, 'repo': repo, 'root': root})
		self.assertTrue(any(('ZERO_AST_REMEDIATION_DIFF' in e for e in errs_del)))
		(repo / h_rel).write_text('class Bar:\n\tdef go(self) -> int:\n\t\treturn 3\n', encoding='utf-8')
		self.assertEqual([], SpecScopeShrinkageSpecification.evaluate_round2('code_diff', None, entry, {'base_texts': {f_rel: base_f, h_rel: base_h}, 'modules': {h_rel: {'sha256': 'b3'}}, 'repo': repo, 'root': root}))