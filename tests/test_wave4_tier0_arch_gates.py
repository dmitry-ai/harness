# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Filter comment-only diffs and harden Tier-0 architecture preflight":
# https://github.com/dmitry-ai/harness/issues/798
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import ast
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_PARENT = '44444444-4444-4444-8444-444444444444'
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
# @used-by :meth:`Wave4Tier0ArchGatesTests.test_01_review_cli_excludes_comment_only_and_whitespace_diffs_while_keeping_semantic_and_new_files()`
# @used-by :meth:`Wave4Tier0ArchGatesTests.test_02_issue_spec_hydrator_auto_hydrates_child_and_parent_and_blocks_missing_worktree_spec()`
def _git(repo: Path, *args: str) -> None:
	subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=True, creationflags=_NO_WINDOW)
# @used-by :meth:`Wave4Tier0ArchGatesTests.test_02_issue_spec_hydrator_auto_hydrates_child_and_parent_and_blocks_missing_worktree_spec()`
def _spec_body(paths: tuple[str, ...]) -> str:
	parts = ', '.join((f'`{p}`' for p in paths))
	return (
		'```json\n{\n\t"Time": "2026-12-20 00:00:00 UTC+3",\n\t"Issue": "https://github.com/dmitry-ai/harness/issues/801"\n}\n```\n\n'
		'## Architecture (Software Design Patterns)\n\n'
		'- **Pattern:** `Specification`  \n'
		'- **Category:** `Behavioral`  \n'
		'- **Intent:** Validate sample modules deterministically.  \n'
		f'- **Participants:** {parts}  \n'
		'- **Collaboration:** `ModA` and `ModB` evaluate sample predicates without subprocesses.  \n'
		'- **Consequences:** Bounded Tier-0 verification.  \n'
	)
# @used-by :mod:`unittest`
class Wave4Tier0ArchGatesTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_review_cli_excludes_comment_only_and_whitespace_diffs_while_keeping_semantic_and_new_files(self) -> None:
		from Df.Harness.Arch.ReviewCli import ReviewCli
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve() / 'repo'
			pkg = repo / 'scripts/Df/Harness/Sample'
			pkg.mkdir(parents=True)
			(pkg / 'RealEdit.py').write_text('class RealEdit:\n\tdef run(self) -> int:\n\t\treturn 1\n', encoding='utf-8', newline='\n')
			(pkg / 'XrefOnly.py').write_text('class XrefOnly:\n\tdef run(self) -> int:\n\t\treturn 1\n', encoding='utf-8', newline='\n')
			(pkg / 'WsOnly.py').write_text('class WsOnly:\n\tdef run(self) -> int:\n\t\treturn 1\n', encoding='utf-8', newline='\n')
			_git(repo, 'init', '-b', 'main')
			_git(repo, 'config', 'user.email', 't@example.com')
			_git(repo, 'config', 'user.name', 'Test')
			_git(repo, 'add', '.')
			_git(repo, 'commit', '--no-verify', '-m', 'init')
			_git(repo, 'checkout', '-b', 'task/w4-demo')
			(pkg / 'RealEdit.py').write_text('class RealEdit:\n\tdef run(self) -> int:\n\t\treturn 2\n', encoding='utf-8', newline='\n')
			(pkg / 'XrefOnly.py').write_text('# @used-by :meth:`RealEdit.run()`\nclass XrefOnly:\n\tdef run(self) -> int:\n\t\treturn 1\n', encoding='utf-8', newline='\n')
			(pkg / 'WsOnly.py').write_text('class WsOnly:\n\tdef run(self) -> int:\n\t\treturn 1   \n', encoding='utf-8', newline='\n')
			(pkg / 'BrandNew.py').write_text('class BrandNew:\n\tdef run(self) -> int:\n\t\treturn 3\n', encoding='utf-8', newline='\n')
			picked = ReviewCli._ReviewCli__changed_code_diff_files(repo, 'code_diff')
			self.assertEqual(['scripts/Df/Harness/Sample/BrandNew.py', 'scripts/Df/Harness/Sample/RealEdit.py'], picked)
	# @used-by :mod:`unittest`
	def test_02_issue_spec_hydrator_auto_hydrates_child_and_parent_and_blocks_missing_worktree_spec(self) -> None:
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, main_repo = (base / 'proj', base / 'proj/code')
			(main_repo / 'scripts/Df/Harness/Sample').mkdir(parents=True)
			(main_repo / 'scripts/Df/Harness/Sample/Tiny.py').write_text('class Tiny:\n\tdef run(self) -> int:\n\t\treturn 1\n', encoding='utf-8', newline='\n')
			for args in (('init', '-b', 'main'), ('config', 'user.email', 't@example.com'), ('config', 'user.name', 'Test'), ('add', '.'), ('commit', '--no-verify', '-m', 'init')):
				_git(main_repo, *args)
			wt = (proj / '\ua616/data/worktrees/issue-801').resolve()
			wt.parent.mkdir(parents=True, exist_ok=True)
			_git(main_repo, 'worktree', 'add', '-b', 'task/issue-801', str(wt), 'main')
			try:
				(wt / 'scripts/Df/Harness/Sample/ModA.py').write_text('class ModA:\n\tdef run(self) -> int:\n\t\treturn 1\n', encoding='utf-8', newline='\n')
				(wt / 'scripts/Df/Harness/Sample/ModB.py').write_text('class ModB:\n\tdef run(self) -> int:\n\t\treturn 2\n', encoding='utf-8', newline='\n')
				(wt / 'scripts/Df/Harness/Sample/Tiny.py').write_text('class Tiny:\n\tdef run(self) -> int:\n\t\treturn 2\n', encoding='utf-8', newline='\n')
				ev_dir = proj / '\ua616/KB/Evidence/GitHub/dmitry-ai__harness'
				ev_dir.mkdir(parents=True, exist_ok=True)
				files = ['scripts/Df/Harness/Sample/ModA.py', 'scripts/Df/Harness/Sample/ModB.py']
				(ev_dir / 'issue-801.json').write_text(json.dumps({'number': 801, 'state': 'open', 'body': _spec_body(tuple(files))}), encoding='utf-8')
				(ev_dir / 'issue-802.json').write_text(json.dumps({'number': 802, 'state': 'open', 'parent_number': 801, 'body': '## Architecture\n\nSee parent issue #801 for pattern specification.\n'}), encoding='utf-8')
				(ev_dir / 'issue-803.json').write_text(json.dumps({'number': 803, 'state': 'open', 'body': '## Architecture\n\nPlain prose without GoF pattern fields.\n'}), encoding='utf-8')
				p_child = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=None, repo=wt, files=files, issue_url='https://github.com/dmitry-ai/harness/issues/801')
				pkg_child = json.loads((proj / p_child['package']).read_text(encoding='utf-8'))
				self.assertTrue(pkg_child.get('unified_design'))
				self.assertIn('Specification', pkg_child.get('spec_text') or '')
				self.assertNotIn('"Time":', pkg_child.get('spec_text') or '')
				p_par = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=None, repo=wt, files=files, issue_url='https://github.com/dmitry-ai/harness/issues/802')
				pkg_par = json.loads((proj / p_par['package']).read_text(encoding='utf-8'))
				self.assertTrue(pkg_par.get('unified_design'))
				with self.assertRaisesRegex(ValueError, 'MISSING_UNIFIED_DESIGN_SPEC'):
					ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=None, repo=wt, files=files, issue_url='https://github.com/dmitry-ai/harness/issues/803')
				self.assertFalse(ReviewStore._ReviewStore__has_approved_design(None, {'approved_subjects': {'x': {'kind': 'design', 'issue_url': 'https://github.com/dmitry-ai/harness/issues/999'}}}, (proj,), wt))
				p_tiny = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=None, repo=wt, files=['scripts/Df/Harness/Sample/Tiny.py'], issue_url='https://github.com/dmitry-ai/harness/issues/803')
				self.assertTrue(p_tiny['valid'])
			finally:
				subprocess.run(['git', '--no-optional-locks', '-C', str(main_repo), 'worktree', 'remove', '--force', str(wt)], stdin=subprocess.DEVNULL, capture_output=True, check=False, timeout=20, creationflags=_NO_WINDOW)
	# @used-by :mod:`unittest`
	def test_03_hot_hook_transitive_ast_budget_catches_forbidden_imports_in_under_50ms_without_lib_false_positives(self) -> None:
		from Df.Harness.Arch.PrePrepareStaticGate import PrePrepareStaticGate
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, repo = (base / 'proj', base / 'repo')
			(repo / 'scripts/Df/Harness/Hook').mkdir(parents=True)
			(repo / 'scripts/Df/Harness/lib').mkdir(parents=True)
			(repo / 'scripts/check_stop_gate.py').write_text('from pathlib import Path\nimport sys\n', encoding='utf-8')
			(repo / 'scripts/Df/Harness/Hook/StopGate.py').write_text('from Df.Harness.lib.hook_helper import dfh_helper\nclass StopGate:\n\tdef run(self) -> int:\n\t\treturn dfh_helper()\n', encoding='utf-8')
			(repo / 'scripts/Df/Harness/lib/hook_helper.py').write_text('from Df.Harness.Arch.ReviewStore import ReviewStore\ndef dfh_helper() -> int:\n\treturn 1 if ReviewStore else 0\n', encoding='utf-8')
			(repo / 'scripts/Df/Harness/lib/cold_cli_helper.py').write_text('from Df.Harness.Arch.ReviewStore import ReviewStore\ndef dfh_cold() -> int:\n\treturn 1 if ReviewStore else 0\n', encoding='utf-8')
			# 2026-12-24 "Eliminate flaky real-time wall-clock thresholds in Tier-1 unit tests": https://github.com/dmitry-ai/harness/issues/899
			with patch('subprocess.run', side_effect=AssertionError('Tier-0 must not spawn subprocesses')), patch('subprocess.Popen', side_effect=AssertionError('Tier-0 must not spawn subprocesses')), patch('ast.parse', wraps=ast.parse) as parse_spy:
				bad = PrePrepareStaticGate.check('code_diff', spec_text=None, repo=repo, target_rels=['scripts/Df/Harness/lib/hook_helper.py'], root=proj)
				bad_parses = parse_spy.call_count
				cold_ok = PrePrepareStaticGate.check('code_diff', spec_text=None, repo=repo, target_rels=['scripts/Df/Harness/lib/cold_cli_helper.py'], root=proj)
			self.assertFalse(bad['valid'], bad)
			self.assertTrue(any(('HookStartupBudgetSpecification' in v and 'Df.Harness.Arch' in v for v in bad['violations'])), bad['violations'])
			self.assertGreater(bad_parses, 0)
			self.assertLessEqual(bad_parses, 16)
			self.assertTrue(cold_ok['valid'], cold_ok)
			(repo / 'scripts/Df/Harness/lib/hook_helper.py').write_text("import importlib\n_m = importlib.import_module('Df.Harness.Arch.ReviewStore')\ndef dfh_helper() -> int:\n\treturn 1 if _m else 0\n", encoding='utf-8')
			bad_dyn = PrePrepareStaticGate.check('code_diff', spec_text=None, repo=repo, target_rels=['scripts/Df/Harness/lib/hook_helper.py'], root=proj)
			self.assertFalse(bad_dyn['valid'], bad_dyn)
			(repo / 'scripts/Df/Harness/lib/hook_helper.py').write_text('from ..Arch.ReviewStore import ReviewStore\ndef dfh_helper() -> int:\n\treturn 1 if ReviewStore else 0\n', encoding='utf-8')
			bad_rel = PrePrepareStaticGate.check('code_diff', spec_text=None, repo=repo, target_rels=['scripts/Df/Harness/lib/hook_helper.py'], root=proj)
			self.assertFalse(bad_rel['valid'], bad_rel)
			from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
			with patch('subprocess.run', side_effect=AssertionError('Tier-0 must not spawn subprocesses')), patch('subprocess.Popen', side_effect=AssertionError('Tier-0 must not spawn subprocesses')), patch('ast.parse', wraps=ast.parse) as wt_parse_spy:
				self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, ['scripts/Df/Harness/Hook/StopGate.py']))
				self.assertEqual([], PrePrepareStaticGate._PrePrepareStaticGate__filter_code_budgets('code_diff', WT_ROOT, ['scripts/Df/Harness/Hook/StopGate.py'], False))
			self.assertGreater(wt_parse_spy.call_count, 0)
			self.assertLessEqual(wt_parse_spy.call_count, 520)
	# @used-by :mod:`unittest`
	def test_04_preprepare_invokes_single_codec_ast_visitor_and_blocks_duplicate_fence_helpers(self) -> None:
		from Df.Harness.Arch.PrePrepareStaticGate import PrePrepareStaticGate
		from Df.Harness.Gate.SingleCodecAstVisitor import SingleCodecAstVisitor
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, repo = (base / 'proj', base / 'repo')
			mod_dir = repo / 'scripts/Df/Harness/Sample'
			mod_dir.mkdir(parents=True)
			(mod_dir / 'BadUri.py').write_text("import re\nclass BadUri:\n\tPAT = re.compile(r'^file:///')\n", encoding='utf-8')
			(mod_dir / 'BadFence.py').write_text("class BadFence:\n\t@staticmethod\n\tdef __strip_fences(text: str) -> str:\n\t\treturn text.replace('```', '')\n", encoding='utf-8')
			chk_uri = PrePrepareStaticGate.check('code_diff', spec_text=None, repo=repo, target_rels=['scripts/Df/Harness/Sample/BadUri.py'], root=proj)
			self.assertFalse(chk_uri['valid'])
			self.assertTrue(any(('SingleCodecAstVisitor' in v for v in chk_uri['violations'])), chk_uri['violations'])
			chk_fence = PrePrepareStaticGate.check('code_diff', spec_text=None, repo=repo, target_rels=['scripts/Df/Harness/Sample/BadFence.py'], root=proj)
			self.assertFalse(chk_fence['valid'])
			self.assertTrue(any(('SingleCodecAstVisitor' in v for v in chk_fence['violations'])), chk_fence['violations'])
			self.assertTrue(SingleCodecAstVisitor.evaluate_source("def _strip_fences(s: str) -> str:\n\treturn s\n", rel_path='scripts/Df/Harness/Issue/Linter.py'))
			from Df.Harness.Arch.SingleCodecAstChecker import SingleCodecAstChecker
			self.assertEqual([], SingleCodecAstChecker.scan_tree(WT_ROOT))
			self.assertEqual([], SingleCodecAstVisitor.scan_tree(WT_ROOT))
if '__main__' == __name__:
	unittest.main()