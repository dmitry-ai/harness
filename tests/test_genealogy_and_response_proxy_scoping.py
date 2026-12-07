# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Scope regression genealogy triggers and test paths in response proxy": https://github.com/dmitry-ai/harness/issues/582
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
if str(WT_ROOT / 'scripts') not in sys.path:
	sys.path.insert(0, str(WT_ROOT / 'scripts'))
from Df.Harness.Arch.DesignProxyEvaluator import DesignProxyEvaluator
from Df.Harness.Arch.MarkdownArchProposalSpecification import MarkdownArchProposalSpecification
from Df.Harness.Arch.RegressionGenealogySpecification import RegressionGenealogySpecification
from Df.Harness.Arch.ResponseUnitDigestSpecification import ResponseUnitDigestSpecification
from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
# @used-by :meth:`GenealogyAndResponseProxyScopingTests.test_01_completion_reports_russian_past_and_readonly_m_do_not_self_lock()`
# @used-by :meth:`GenealogyAndResponseProxyScopingTests.test_02_per_section_genealogy_maintains_producer_consumer_parity_with_digest()`
# @used-by :meth:`GenealogyAndResponseProxyScopingTests.test_03_lazy_open_issue_loading_empty_subsystems_and_o1_untruncated_siblings()`
# @used-by :meth:`GenealogyAndResponseProxyScopingTests.test_05_interrogative_readonly_checks_and_single_issue_cache_load()`
def _write_issue_ev(ws: Path, num: int, title: str, *, state: str='open', body: str='', labels: tuple[str, ...]=('bug',)) -> None:
	ev_dir = ws / '\ua616/KB/Evidence/GitHub/dmitry-ai__harness'
	ev_dir.mkdir(parents=True, exist_ok=True)
	payload = {'number': num, 'state': state, 'title': title, 'body': body, 'html_url': f'https://github.com/dmitry-ai/harness/issues/{num}', 'labels': [{'name': lb} for lb in labels]}
	(ev_dir / f'issue-{num}.json').write_text(json.dumps(payload), encoding='utf-8')
# @used-by :meth:`GenealogyAndResponseProxyScopingTests.test_01_completion_reports_russian_past_and_readonly_m_do_not_self_lock()`
# @used-by :meth:`GenealogyAndResponseProxyScopingTests.test_02_per_section_genealogy_maintains_producer_consumer_parity_with_digest()`
# @used-by :meth:`GenealogyAndResponseProxyScopingTests.test_03_lazy_open_issue_loading_empty_subsystems_and_o1_untruncated_siblings()`
# @used-by :meth:`GenealogyAndResponseProxyScopingTests.test_05_interrogative_readonly_checks_and_single_issue_cache_load()`
def _write_py(root: Path, rel: str, text: str) -> Path:
	p = root / rel
	p.parent.mkdir(parents=True, exist_ok=True)
	p.write_text(text, encoding='utf-8')
	return p
class GenealogyAndResponseProxyScopingTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_01_completion_reports_russian_past_and_readonly_m_do_not_self_lock(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			ws = Path(td)
			_write_issue_ev(ws, 901, 'Fix parser crash', state='closed')
			_write_issue_ev(ws, 902, 'Fix regex bypass', state='closed')
			_write_py(ws, 'scripts/Df/Harness/Arch/RepeatTarget.py', '# 2026-12-07 "Fix parser crash": https://github.com/dmitry-ai/harness/issues/901\n# 2026-12-07 "Fix regex bypass": https://github.com/dmitry-ai/harness/issues/902\nclass RepeatTarget:\n\tpass\n')
			non_triggers = (
				'# I. Что сделано\nИсправлен баг в `scripts/Df/Harness/Arch/RepeatTarget.py`.\n',
				'1. **M-1:** Исправлен парсер в `scripts/Df/Harness/Arch/RepeatTarget.py`.\n',
				'### M-1: Проверить, что исправление парсера в `scripts/Df/Harness/Arch/RepeatTarget.py` работает.\n',
				'### M-1: Inspect the regex patch in `scripts/Df/Harness/Arch/RepeatTarget.py`.\n',
				'### M-1: Review the parser fix in `scripts/Df/Harness/Arch/RepeatTarget.py`.\n',
				'### M-1: Check prior fix in `scripts/Df/Harness/Arch/RepeatTarget.py`.\n',
				'### M-1: Do not patch regex in `scripts/Df/Harness/Arch/RepeatTarget.py`.\n',
			)
			for md in non_triggers:
				res = TriggerClassifier.classify_markdown(md, workspace_root=ws)
				self.assertFalse(res['triggered'], md)
				self.assertFalse(res['regression_escalated'], md)
			for md in ('### M-1: Patch regex in `scripts/Df/Harness/Arch/RepeatTarget.py`.\n', '### M-1: Исправить парсер в `scripts/Df/Harness/Arch/RepeatTarget.py`.\n'):
				res = TriggerClassifier.classify_markdown(md, workspace_root=ws)
				self.assertTrue(res['triggered'], md)
				self.assertTrue(res['significant'], md)
				self.assertTrue(res['regression_escalated'], md)
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_02_per_section_genealogy_maintains_producer_consumer_parity_with_digest(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			ws = Path(td)
			_write_issue_ev(ws, 901, 'Fix parser crash', state='closed')
			_write_issue_ev(ws, 902, 'Fix regex bypass', state='closed')
			_write_issue_ev(ws, 903, 'Fix powershell worktree leak', state='open', body='powershell worktree defect')
			_write_issue_ev(ws, 904, 'Fix powershell worktree timeout', state='open', body='powershell worktree hang')
			_write_py(ws, 'scripts/Df/Harness/Arch/RepeatTarget.py', '# 2026-12-07 "Fix parser crash": https://github.com/dmitry-ai/harness/issues/901\n# 2026-12-07 "Fix regex bypass": https://github.com/dmitry-ai/harness/issues/902\nclass RepeatTarget:\n\tpass\n')
			_write_py(ws, 'scripts/Df/Harness/Parser/CleanTarget.py', 'class CleanTarget:\n\tpass\n')
			mixed = '# I. Completed Work\n## Architecture Summary\nUpdated `scripts/Df/Harness/Arch/RepeatTarget.py`.\n# II. New Problems\n### M-1: Patch regex in `scripts/Df/Harness/Parser/CleanTarget.py`.\n'
			res_mixed = TriggerClassifier.classify_markdown(mixed, workspace_root=ws)
			self.assertNotIn('method_proposal_with_software_components', res_mixed['reasons'])
			ext_mixed = ResponseUnitDigestSpecification.extract_units(mixed, workspace_root=ws)
			self.assertEqual(['## Architecture Summary'], [u['heading'] for u in ext_mixed['unit_details']])
			split_toks = '### M-1: Patch powershell wrapper in `scripts/Df/Harness/Cli/CleanA.py`.\n### M-2: Patch worktree helper in `scripts/Df/Harness/Cli/CleanB.py`.\n'
			res_split = TriggerClassifier.classify_markdown(split_toks, workspace_root=ws)
			self.assertFalse(res_split['triggered'])
			self.assertEqual([], ResponseUnitDigestSpecification.extract_units(split_toks, workspace_root=ws)['unit_details'])
			both_toks = '### M-1: Patch powershell worktree helper in `scripts/Df/Harness/Cli/CleanA.py`.\n'
			res_both = TriggerClassifier.classify_markdown(both_toks, workspace_root=ws)
			self.assertTrue(res_both['triggered'] and res_both['significant'] and res_both['regression_escalated'])
			self.assertEqual(1, len(ResponseUnitDigestSpecification.extract_units(both_toks, workspace_root=ws)['unit_details']))
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_03_lazy_open_issue_loading_empty_subsystems_and_o1_untruncated_siblings(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			ws = Path(td)
			repo = ws / 'repo'
			_write_issue_ev(ws, 910, 'Fix arch regex bug', state='open', body='scripts/Df/Harness/Arch/Foo.py regex parser')
			_write_issue_ev(ws, 911, 'Fix arch parser crash', state='open', body='scripts/Df/Harness/Arch/Bar.py regex parser')
			_write_issue_ev(ws, 912, 'Fix regex error', state='closed')
			_write_issue_ev(ws, 913, 'Fix worktree leak', state='closed')
			_write_py(repo, 'scripts/harness.py', 'def main() -> None:\n\tpass\n')
			with patch.object(RegressionGenealogySpecification, '_RegressionGenealogySpecification__load_open_defect_issues', side_effect=AssertionError('must not scan open issues')):
				with patch.object(Path, 'glob', side_effect=AssertionError('must not glob clean dir')):
					res_root = RegressionGenealogySpecification.find_sibling_clusters(ws, target_paths=('scripts/harness.py',), text='scripts/harness.py', repo_root=repo)
			self.assertFalse(res_root['escalated'])
			for idx in range(46):
				hdr = '# 2026-12-07 "Fix regex error": https://github.com/dmitry-ai/harness/issues/912\n' if idx in (1, 2, 45) else ('# 2026-12-07 "Fix worktree leak": https://github.com/dmitry-ai/harness/issues/913\n' if 44 == idx else '')
				_write_py(repo, f'scripts/Df/Harness/BigPkg/Mod{idx:02d}.py', f'{hdr}class Mod{idx:02d}:\n\tpass\n')
			with patch.object(RegressionGenealogySpecification, '_RegressionGenealogySpecification__load_open_defect_issues', return_value=[]):
				with patch.object(Path, 'glob', side_effect=AssertionError('clean module must exit before glob')):
					res_clean = RegressionGenealogySpecification.find_sibling_clusters(ws, target_paths=('scripts/Df/Harness/BigPkg/Mod00.py',), text='', repo_root=repo)
			self.assertFalse(res_clean['escalated'])
			res_disjoint = RegressionGenealogySpecification.find_sibling_clusters(ws, target_paths=('scripts/Df/Harness/BigPkg/Mod44.py', '../outside.py'), text='', repo_root=repo)
			self.assertFalse(res_disjoint['escalated'])
			res_45 = RegressionGenealogySpecification.find_sibling_clusters(ws, target_paths=('scripts/Df/Harness/BigPkg/Mod45.py',), text='', repo_root=repo)
			self.assertTrue(res_45['escalated'])
			self.assertIn('sibling_defect_cluster:sibling_modules:BigPkg:regex', res_45['reasons'])
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_04_design_proxy_filters_test_paths_via_canonical_code_classifier(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			ws = Path(td)
			pkg_rel = '\ua616/data/arch-reviews/packages/design-582.json'
			pkg_p = ws / pkg_rel
			pkg_p.parent.mkdir(parents=True, exist_ok=True)
			pkg_p.write_text(json.dumps({'declared_participants': ['scripts/Df/Harness/Arch/TriggerClassifier.py', 'TriggerClassifier'], 'spec_validation': {'patterns': ['Specification']}}), encoding='utf-8')
			index = {'approved_subjects': {'d1': {'kind': 'design', 'issue_url': 'https://github.com/dmitry-ai/harness/issues/582', 'package': pkg_rel, 'patterns': ['Specification']}}, 'open_findings': []}
			ok_unit = {'section_origin': 'completed_work', 'has_proposal_markers': False, 'issue_urls': ['https://github.com/dmitry-ai/harness/issues/582'], 'text': 'Updated `scripts/Df/Harness/Arch/TriggerClassifier.py` with `tests/test_genealogy_and_response_proxy_scoping.py`, `code/tests/test_extra.py`, `test_hook_lazy_imports.py`, and `conftest.py`.'}
			self.assertTrue(DesignProxyEvaluator.response_unit_satisfied_by_design(ok_unit, index, 'parent-1', (ws,), workspace_root=ws))
			bad_unit = {**ok_unit, 'text': 'Updated `scripts/Df/Harness/Arch/TriggerClassifier.py` and `scripts/Df/Harness/Arch/OtherProd.py`.'}
			self.assertFalse(DesignProxyEvaluator.response_unit_satisfied_by_design(bad_unit, index, 'parent-1', (ws,), workspace_root=ws))
			self.assertFalse(MarkdownArchProposalSpecification().is_affirmative_code_fix('1. **M-1:** Исправлен парсер в `scripts/Df/Harness/Arch/TriggerClassifier.py`.'))
			self.assertTrue(MarkdownArchProposalSpecification().is_affirmative_code_fix('### M-1: Patch regex in `scripts/Df/Harness/Arch/TriggerClassifier.py`.'))
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_05_interrogative_readonly_checks_and_single_issue_cache_load(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			ws = Path(td)
			_write_issue_ev(ws, 920, 'Fix parser crash', state='closed')
			_write_issue_ev(ws, 921, 'Fix regex error', state='closed')
			_write_issue_ev(ws, 922, 'Fix cli bug', state='open', body='scripts/Df/Harness/Cli/One.py')
			_write_py(ws, 'scripts/Df/Harness/Arch/RepeatTarget.py', '# 2026-12-07 "Fix parser crash": https://github.com/dmitry-ai/harness/issues/920\n# 2026-12-07 "Fix regex error": https://github.com/dmitry-ai/harness/issues/921\nclass RepeatTarget:\n\tpass\n')
			for md in (
				'### M-1: Check whether it fixes parser in `scripts/Df/Harness/Arch/RepeatTarget.py`.\n',
				'### M-1: Проверить, исправляет ли парсер в `scripts/Df/Harness/Arch/RepeatTarget.py` ошибку.\n',
			):
				res = TriggerClassifier.classify_markdown(md, workspace_root=ws)
				self.assertFalse(res['triggered'], md)
				self.assertFalse(res['regression_escalated'], md)
			multi_m = '### M-1: Patch regex in `scripts/Df/Harness/Cli/A.py`.\n### M-2: Patch parser in `scripts/Df/Harness/Cli/B.py`.\n### M-3: Patch filter in `scripts/Df/Harness/Cli/C.py`.\n'
			orig_load = RegressionGenealogySpecification._RegressionGenealogySpecification__load_open_defect_issues
			with patch.object(RegressionGenealogySpecification, '_RegressionGenealogySpecification__load_open_defect_issues', side_effect=orig_load) as spy:
				TriggerClassifier.classify_markdown(multi_m, workspace_root=ws)
			self.assertEqual(1, spy.call_count)
			res_iss = TriggerClassifier.classify_markdown('Patch `scripts/Df/Harness/Arch/RepeatTarget.py`.\n', is_issue=True, workspace_root=ws)
			self.assertTrue(res_iss['triggered'] and res_iss['regression_escalated'])
if '__main__' == __name__:
	unittest.main()
