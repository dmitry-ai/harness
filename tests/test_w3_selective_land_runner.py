# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :func:`_commit_file()`
# @used-by :func:`_seed_selective_repo()`
# @used-by :func:`_write_impact_conftest()`
# @used-by :meth:`W3SelectiveLandRunnerTests.test_01_ast_diff_impact_selector_subset_comment_invariance_and_xref_union()`
# @used-by :meth:`W3SelectiveLandRunnerTests.test_02_ast_diff_impact_selector_fail_closed_fallbacks()`
# @used-by :meth:`W3SelectiveLandRunnerTests.test_04_land_suite_runner_selective_anchor_recording_and_live_tier_execution()`
# @used-by :meth:`W3SelectiveLandRunnerTests.test_05_worktree_lander_and_batch_lander_dual_channel_proof_and_selective_counter()`
# @used-by :meth:`W3SelectiveLandRunnerTests.test_07_config_aspects_to_dict_and_overlay_composition_with_subset_diff_cov()`
# @used-by :meth:`W3SelectiveLandRunnerTests.test_08_f1_to_f4_live_cache_rebase_hit_staged_promotion_anchor_live_cov_and_fixture_fail_closed()`
def _git(repo: Path, *args: str) -> str:
	proc = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=True)
	return (proc.stdout or '').strip()
# @used-by :meth:`W3SelectiveLandRunnerTests.test_01_ast_diff_impact_selector_subset_comment_invariance_and_xref_union()`
# @used-by :meth:`W3SelectiveLandRunnerTests.test_02_ast_diff_impact_selector_fail_closed_fallbacks()`
# @used-by :meth:`W3SelectiveLandRunnerTests.test_03_phase1_cache_tier2_live_subgraph_key_survives_non_browser_main_commits()`
# @used-by :meth:`W3SelectiveLandRunnerTests.test_04_land_suite_runner_selective_anchor_recording_and_live_tier_execution()`
# @used-by :meth:`W3SelectiveLandRunnerTests.test_05_worktree_lander_and_batch_lander_dual_channel_proof_and_selective_counter()`
# @used-by :meth:`W3SelectiveLandRunnerTests.test_07_config_aspects_to_dict_and_overlay_composition_with_subset_diff_cov()`
# @used-by :meth:`W3SelectiveLandRunnerTests.test_08_f1_to_f4_live_cache_rebase_hit_staged_promotion_anchor_live_cov_and_fixture_fail_closed()`
def _commit_file(repo: Path, rel: str, content: str, msg: str='edit') -> str:
	target = repo / rel
	target.parent.mkdir(parents=True, exist_ok=True)
	target.write_text(content, encoding='utf-8')
	_git(repo, 'add', rel)
	_git(repo, 'commit', '--no-verify', '-m', msg)
	return _git(repo, 'rev-parse', 'HEAD')
# @used-by :meth:`W3SelectiveLandRunnerTests.test_01_ast_diff_impact_selector_subset_comment_invariance_and_xref_union()`
# @used-by :meth:`W3SelectiveLandRunnerTests.test_02_ast_diff_impact_selector_fail_closed_fallbacks()`
# @used-by :meth:`W3SelectiveLandRunnerTests.test_03_phase1_cache_tier2_live_subgraph_key_survives_non_browser_main_commits()`
# @used-by :meth:`W3SelectiveLandRunnerTests.test_04_land_suite_runner_selective_anchor_recording_and_live_tier_execution()`
# @used-by :meth:`W3SelectiveLandRunnerTests.test_05_worktree_lander_and_batch_lander_dual_channel_proof_and_selective_counter()`
# @used-by :meth:`W3SelectiveLandRunnerTests.test_07_config_aspects_to_dict_and_overlay_composition_with_subset_diff_cov()`
# @used-by :meth:`W3SelectiveLandRunnerTests.test_08_f1_to_f4_live_cache_rebase_hit_staged_promotion_anchor_live_cov_and_fixture_fail_closed()`
def _seed_selective_repo(base: Path, *, n_other: int=9) -> tuple[Path, Path]:
	repo = base / 'repo'
	for sub in ('scripts/Df/Harness/Text/Browser', 'tests/live', 'rules'):
		(repo / sub).mkdir(parents=True, exist_ok=True)
	(repo / 'scripts/mod_a.py').write_text('def fn_a() -> int:\n\treturn 1\ndef fn_b() -> int:\n\treturn 2\n', encoding='utf-8')
	(repo / 'scripts/Df/Harness/Text/Browser/driver.py').write_text('def drv() -> str:\n\treturn "ok"\n', encoding='utf-8')
	(repo / 'rules/00-scope.md').write_text('# Scope\n', encoding='utf-8')
	(repo / 'tests/conftest.py').write_text('# conftest\n', encoding='utf-8')
	(repo / 'tests/test_a.py').write_text('from pathlib import Path\nimport sys, unittest\n_r = Path(__file__).resolve().parents[1]\nsys.path.insert(0, str(_r / "scripts"))\nsys.path.insert(0, str(_r / "scripts/Df/Harness/Text/Browser"))\nimport driver, mod_a\nclass TA(unittest.TestCase):\n\tdef test_a(self) -> None:\n\t\tself.assertEqual(1, mod_a.fn_a())\n\t\tself.assertIsInstance(driver.drv(), str)\n', encoding='utf-8')
	for i in range(n_other):
		(repo / f'tests/test_other_{i}.py').write_text(f'import unittest\nclass TO{i}(unittest.TestCase):\n\tdef test_ok(self) -> None:\n\t\tself.assertEqual({i}, {i})\n', encoding='utf-8')
	(repo / 'tests/live/test_live_browser.py').write_text('import unittest\nclass TL(unittest.TestCase):\n\tdef test_live(self) -> None:\n\t\tself.assertTrue(True)\n', encoding='utf-8')
	_git(repo, 'init', '-b', 'main')
	_git(repo, 'config', 'user.email', 'test@example.com')
	_git(repo, 'config', 'user.name', 'Test')
	_git(repo, 'add', '.')
	_git(repo, 'commit', '--no-verify', '-m', 'init')
	wt = base / 'wt-1'
	_git(repo, 'worktree', 'add', '-b', 'task/feat', str(wt), 'main')
	return (repo, wt)
# @used-by :meth:`W3SelectiveLandRunnerTests.test_04_land_suite_runner_selective_anchor_recording_and_live_tier_execution()`
def _write_impact_conftest(wt: Path) -> None:
	(wt / 'tests/conftest.py').write_text(f"from pathlib import Path\nimport os, sys\nsys.path.insert(0, {str(SCRIPTS)!r})\ndef pytest_configure(config):\n\tif '1' == os.environ.get('HARNESS_RECORD_IMPACT') and os.environ.get('HARNESS_IMPACT_DIR') and (not os.environ.get('HARNESS_IMPACT_NODEID')):\n\t\tfrom Df.Harness.Tdd.TestImpactRecorder import TestImpactRecorder\n\t\tconfig.pluginmanager.register(TestImpactRecorder.pytest_plugin(repo_root=Path(os.environ['HARNESS_IMPACT_REPO']), shards_dir=Path(os.environ['HARNESS_IMPACT_DIR'])), 'df_harness_impact_plugin')\n", encoding='utf-8')
	_git(wt, 'add', 'tests/conftest.py')
	_git(wt, 'commit', '--no-verify', '-m', 'hook conftest')
# @used-by :meth:`W3SelectiveLandRunnerTests.test_01_ast_diff_impact_selector_subset_comment_invariance_and_xref_union()`
# @used-by :meth:`W3SelectiveLandRunnerTests.test_02_ast_diff_impact_selector_fail_closed_fallbacks()`
# @used-by :meth:`W3SelectiveLandRunnerTests.test_05_worktree_lander_and_batch_lander_dual_channel_proof_and_selective_counter()`
# @used-by :meth:`W3SelectiveLandRunnerTests.test_07_config_aspects_to_dict_and_overlay_composition_with_subset_diff_cov()`
# @used-by :meth:`W3SelectiveLandRunnerTests.test_08_f1_to_f4_live_cache_rebase_hit_staged_promotion_anchor_live_cov_and_fixture_fail_closed()`
def _write_index(path: Path, anchor: str, aspects: dict[str, list[str]], *, selective_commits: int=0) -> Path:
	from Df.Harness.Tdd.TestImpactIndex import TestImpactIndex
	payload = {'anchor_commit_sha': anchor, 'aspect_to_tests': aspects, 'config_hashes': {}, 'schema_version': TestImpactIndex.SCHEMA_VERSION, 'selective_commits_since_anchor': selective_commits, 'symbol_hashes': {}, 'updated_at': '2026-12-23T00:00:00+00:00'}
	return TestImpactIndex.save(path, payload)
# @used-by :mod:`unittest`
class W3SelectiveLandRunnerTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_ast_diff_impact_selector_subset_comment_invariance_and_xref_union(self) -> None:
		from Df.Harness.Tdd.AstDiffImpactSelector import AstDiffImpactSelector
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo, wt = _seed_selective_repo(base)
			idx_p = _write_index(base / 'impact.json', _git(repo, 'rev-parse', 'main'), {'sym:scripts/mod_a.py::fn_a': ['tests/test_a.py::TA::test_a'], 'sym:scripts/Df/Harness/Text/Browser/driver.py::drv': ['tests/test_a.py::TA::test_a']})
			_commit_file(wt, 'scripts/mod_a.py', '# @used-by :meth:`test_a.TA.test_a()`\ndef fn_a() -> int:\n\treturn 1\ndef fn_b() -> int:\n\treturn 2\n', 'comment only')
			p_cmt = AstDiffImpactSelector.select(wt, 'main', index_path=idx_p)
			self.assertEqual((), p_cmt.changed_aspects)
			self.assertEqual('full_anchor', p_cmt.mode)
			self.assertEqual('empty_selection', p_cmt.fallback_reason)
			_commit_file(wt, 'scripts/mod_a.py', 'def fn_a() -> int:\n\treturn 1 + 0\ndef fn_b() -> int:\n\treturn 2\n', 'semantic fn_a')
			p_sub = AstDiffImpactSelector.select(wt, 'main', index_path=idx_p)
			self.assertEqual('impact_subset', p_sub.mode)
			self.assertEqual(('test_a.py',), p_sub.tier1_modules)
			self.assertFalse(p_sub.run_live_tier)
			self.assertIsNone(p_sub.fallback_reason)
			self.assertEqual(64, len(p_sub.impact_proof_sha256))
			p_xref = AstDiffImpactSelector.select(wt, 'main', index_path=idx_p, xref_test_modules=('test_other_0.py',))
			self.assertEqual('impact_subset', p_xref.mode)
			self.assertEqual(('test_a.py', 'test_other_0.py'), p_xref.tier1_modules)
			# 2026-12-25 "Resolve unmapped module symbols via sibling aspects in AstDiffImpactSelector": https://github.com/dmitry-ai/harness/issues/924
			_commit_file(repo, 'scripts/mod_a.py', 'CONST_A = 0\ndef fn_a() -> int:\n\treturn 1\ndef fn_b() -> int:\n\treturn 2\n', 'main const')
			_commit_file(wt, 'scripts/mod_a.py', 'CONST_A = 1\ndef fn_a() -> int:\n\treturn 1\ndef fn_b() -> int:\n\treturn 2\n', 'module const fallback')
			p_mod = AstDiffImpactSelector.select(wt, 'main', index_path=idx_p)
			self.assertEqual(('impact_subset', ('test_a.py',), None), (p_mod.mode, p_mod.tier1_modules, p_mod.fallback_reason))
			idx_part = _write_index(base / 'impact_part.json', _git(repo, 'rev-parse', 'main'), {'sym:scripts/mod_a.py::<module>': ['tests/test_other_0.py::TO0::test_ok'], 'sym:scripts/mod_a.py::fn_a': ['tests/test_a.py::TA::test_a']})
			self.assertEqual(('test_a.py', 'test_other_0.py'), AstDiffImpactSelector.select(wt, 'main', index_path=idx_part).tier1_modules)
			self.assertEqual('unmapped_aspect', AstDiffImpactSelector.select(wt, 'main', index_path=_write_index(base / 'impact_empty.json', _git(repo, 'rev-parse', 'main'), {'sym:scripts/other.py::x': ['tests/test_other_0.py::TO0::test_ok']})).fallback_reason)
			_commit_file(wt, 'scripts/Df/Harness/Text/Browser/driver.py', 'def drv() -> str:\n\treturn "v2"\n', 'browser drv')
			p_live = AstDiffImpactSelector.select(wt, 'main', index_path=idx_p)
			self.assertEqual('impact_subset', p_live.mode)
			self.assertTrue(p_live.run_live_tier)
			self.assertEqual(('test_live_browser.py',), p_live.live_modules)
	# @used-by :mod:`unittest`
	def test_02_ast_diff_impact_selector_fail_closed_fallbacks(self) -> None:
		from Df.Harness.Tdd.AstDiffImpactSelector import AstDiffImpactSelector
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo, wt = _seed_selective_repo(base)
			head = _git(repo, 'rev-parse', 'main')
			_commit_file(wt, 'scripts/mod_a.py', 'def fn_a() -> int:\n\treturn 10\ndef fn_b() -> int:\n\treturn 2\n', 'edit fn_a')
			idx_p = _write_index(base / 'impact.json', head, {'sym:scripts/mod_a.py::fn_a': ['tests/test_a.py::TA::test_a']})
			self.assertEqual('force_full_anchor', AstDiffImpactSelector.select(wt, 'main', index_path=idx_p, force_full_anchor=True).fallback_reason)
			self.assertEqual('missing_or_invalid_index', AstDiffImpactSelector.select(wt, 'main', index_path=base / 'absent.json').fallback_reason)
			_write_index(idx_p, head, {'sym:scripts/mod_a.py::fn_a': ['tests/test_a.py::TA::test_a']}, selective_commits=8)
			self.assertEqual('anchor_drift_limit', AstDiffImpactSelector.select(wt, 'main', index_path=idx_p).fallback_reason)
			_write_index(idx_p, head, {'sym:scripts/mod_a.py::fn_a': [f'tests/test_other_{i}.py::T::test_ok' for i in range(5)]})
			self.assertEqual('fanout_threshold_exceeded', AstDiffImpactSelector.select(wt, 'main', index_path=idx_p).fallback_reason)
			_write_index(idx_p, head, {'sym:scripts/mod_a.py::fn_a': ['tests/test_a.py::TA::test_a']})
			_commit_file(wt, 'scripts/mod_a.py', 'def fn_a() -> int:\n\treturn 10\ndef fn_b() -> int:\n\treturn 20\n', 'unmapped fn_b')
			self.assertEqual('unmapped_aspect', AstDiffImpactSelector.select(wt, 'main', index_path=idx_p).fallback_reason)
			_git(wt, 'reset', '--hard', 'HEAD~1')
			_commit_file(wt, 'scripts/helper.ps1', 'Write-Host 1\n', 'non-py script')
			self.assertEqual('unindexed_non_py_change', AstDiffImpactSelector.select(wt, 'main', index_path=idx_p).fallback_reason)
			_git(wt, 'reset', '--hard', 'HEAD~1')
			_commit_file(wt, 'tests/conftest.py', 'X = 1\n', 'conftest edit')
			self.assertEqual('global_infra_changed', AstDiffImpactSelector.select(wt, 'main', index_path=idx_p).fallback_reason)
	# @used-by :mod:`unittest`
	def test_03_phase1_cache_tier2_live_subgraph_key_survives_non_browser_main_commits(self) -> None:
		from Df.Harness.Git.Phase1VerificationCache import Phase1VerificationCache
		from agent_tools.tdd.diff_executability import resolve_land_test_plan
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo, wt = _seed_selective_repo(base)
			_commit_file(wt, 'scripts/Df/Harness/Text/Browser/driver.py', 'def drv() -> str:\n\treturn "v2"\n', 'browser')
			cache = Phase1VerificationCache(repo, cache_dir=base / 'cache')
			plan = resolve_land_test_plan(wt, 'main', run_tests=True, no_tests_reason=None, project_root=repo)
			sub_h1, sub_h2 = ('a' * 64, 'b' * 64)
			self.assertIsNone(cache.compute_key(wt, 'main', plan, suite_tier='tier2_live', browser_subgraph_sha256=''))
			k_t1_before = cache.compute_key(wt, 'main', plan, suite_tier='tier1_subset', selection_sha256='c' * 64)
			k_live_before = cache.compute_key(wt, 'main', plan, suite_tier='tier2_live', browser_subgraph_sha256=sub_h1)
			self.assertTrue(cache.store(k_live_before, 1, {'ok': True, 'total_tests': 1}))
			_commit_file(repo, 'scripts/mod_a.py', 'def fn_a() -> int:\n\treturn 99\ndef fn_b() -> int:\n\treturn 2\n', 'non-browser main')
			k_t1_after = cache.compute_key(wt, 'main', plan, suite_tier='tier1_subset', selection_sha256='c' * 64)
			k_live_after = cache.compute_key(wt, 'main', plan, suite_tier='tier2_live', browser_subgraph_sha256=sub_h1)
			self.assertNotEqual(k_t1_before, k_t1_after)
			self.assertEqual(k_live_before, k_live_after)
			self.assertIsNotNone(cache.lookup(k_live_after))
			self.assertNotEqual(k_live_before, cache.compute_key(wt, 'main', plan, suite_tier='tier2_live', browser_subgraph_sha256=sub_h2))
	# @used-by :mod:`unittest`
	def test_04_land_suite_runner_selective_anchor_recording_and_live_tier_execution(self) -> None:
		from Df.Harness.Git.LandSuiteRunner import LandSuiteRunner
		from Df.Harness.Tdd.TestImpactIndex import TestImpactIndex
		from Df.Harness.TestRunner.ParallelRunner import ParallelRunner
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo, wt = _seed_selective_repo(base)
			idx_p = base / 'impact-index.json'
			_write_impact_conftest(wt)
			runner = LandSuiteRunner(repo, wt, 'main', workers=1, impact_index_path=idx_p, record_impact=True)
			sel1 = runner.select_plan()
			self.assertEqual('full_anchor', sel1.mode)
			ok1, runs1, res1, cov1 = runner.run_suite(wt / 'tests', selection=sel1, added={}, timings_path=None)
			self.assertTrue(ok1, res1)
			self.assertEqual(1, runs1)
			self.assertTrue(cov1['valid'])
			self.assertEqual('full_anchor', res1['selection_mode'])
			self.assertEqual(64, len(res1['impact_proof_sha256']))
			self.assertIsNone(TestImpactIndex.load(idx_p))
			self.assertTrue(Path(res1['staged_impact_index']).is_file())
			self.assertTrue(LandSuiteRunner.finalize_landed_impact_index(repo, {'landed': True, 'head': _git(wt, 'rev-parse', 'HEAD'), 'test_result': res1}, impact_index_path=idx_p))
			loaded = TestImpactIndex.load(idx_p)
			self.assertIsNotNone(loaded)
			self.assertIn('sym:scripts/mod_a.py::fn_a', loaded['aspect_to_tests'])
			_git(repo, 'merge', '--ff-only', 'task/feat')
			_commit_file(wt, 'scripts/mod_a.py', 'def fn_a() -> int:\n\treturn 1 + 0\ndef fn_b() -> int:\n\treturn 2\n', 'change fn_a')
			_commit_file(wt, 'scripts/Df/Harness/Text/Browser/driver.py', 'def drv() -> str:\n\treturn "v3"\n', 'change browser')
			seen_live: list[dict] = []
			real_init = ParallelRunner.__init__
			# @used-by :meth:`W3SelectiveLandRunnerTests.test_04_land_suite_runner_selective_anchor_recording_and_live_tier_execution()`
			def _spy_init(self_pr, tdir, *a, **kw):
				if 'live' == Path(tdir).name:
					seen_live.append({'workers': kw.get('workers'), 'low_priority': kw.get('low_priority')})
				return real_init(self_pr, tdir, *a, **kw)
			with patch.object(ParallelRunner, '__init__', _spy_init):
				sel2 = runner.select_plan()
				self.assertEqual('impact_subset', sel2.mode)
				self.assertEqual(('test_a.py',), sel2.tier1_modules)
				self.assertTrue(sel2.run_live_tier)
				ok2, runs2, res2, _cov2 = runner.run_suite(wt / 'tests', selection=sel2, added={}, timings_path=None)
			self.assertTrue(ok2, res2)
			self.assertEqual(2, runs2)
			self.assertEqual('impact_subset', res2['selection_mode'])
			self.assertEqual([{'workers': 1, 'low_priority': False}], seen_live)
	# @used-by :mod:`unittest`
	def test_05_worktree_lander_and_batch_lander_dual_channel_proof_and_selective_counter(self) -> None:
		from Df.Harness.Git.BatchWorktreeLander import BatchWorktreeLander
		from Df.Harness.Git.WorktreeLander import WorktreeLander
		from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
		from Df.Harness.Tdd.TestImpactIndex import TestImpactIndex
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo, wt = _seed_selective_repo(base)
			verifier = WorktreeRebaseVerifier(repo, wt, 'task/feat', 'main', run_tests=True, workers=1)
			kind, tgt = verifier._WorktreeRebaseVerifier__resolve_sphinx_target(wt / 'tests', 'meth', ['test_live_browser', 'TL', 'test_live'], wt / 'scripts/mod_a.py')
			self.assertEqual('test', kind)
			self.assertEqual((wt / 'tests/live/test_live_browser.py').resolve(), tgt.resolve())
			idx_p = _write_index(base / 'impact.json', _git(repo, 'rev-parse', 'main'), {'sym:scripts/mod_a.py::fn_a': ['tests/test_a.py::TA::test_a']})
			_commit_file(wt, 'scripts/mod_a.py', 'def fn_a() -> int:\n\treturn 1 + 0\ndef fn_b() -> int:\n\treturn 2\n', 'sel edit')
			cfg = {'target_branch': 'main', 'run_tests': True, 'workers': 1, 'no_tests_reason': None, 'push': False, 'remove': False, 'owner': 'o1', 'leases_dir': base / 'leases', 'wait_timeout': 5.0, 'post_merge_fn': None, 'promote_snapshot': False, 'snapshot_store': None, 'tag': False, 'health_fn': lambda _r: {'ok': True}, 'impact_index_path': idx_p}
			with patch('Df.Harness.Tdd.Enforcement.Enforcement.verify_worktree_land_parity', return_value={'verified': True, 'violations': []}), patch('agent_tools.doc5_replay_audit.verify_worktree_answer_gate_corpus', return_value={'valid': True}), patch('agent_tools.xref_gate.verify_worktree_xref_changes', return_value=[]), patch('Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.record') as rec_mock:
				r_one = WorktreeLander(repo, wt, 'task/feat', cfg).land()
			self.assertTrue(r_one['valid'], r_one)
			self.assertEqual('impact_subset', r_one.get('selection_mode'))
			self.assertEqual(64, len(str(r_one.get('impact_proof_sha256') or '')))
			self.assertEqual('impact_subset', rec_mock.call_args.args[1].get('selection_mode'))
			self.assertEqual(r_one['impact_proof_sha256'], rec_mock.call_args.args[1].get('impact_proof_sha256'))
			self.assertEqual(1, TestImpactIndex.load(idx_p)['selective_commits_since_anchor'])
			wt_b1, wt_b2 = (base / 'wt-b1', base / 'wt-b2')
			_git(repo, 'worktree', 'add', '-b', 'task/b1', str(wt_b1), 'main')
			_git(repo, 'worktree', 'add', '-b', 'task/b2', str(wt_b2), 'main')
			_commit_file(wt_b1, 'scripts/mod_a.py', 'def fn_a() -> int:\n\treturn 1 + 0 + 0\ndef fn_b() -> int:\n\treturn 2\n', 'b1')
			_commit_file(wt_b2, 'scripts/extra_b2.py', 'VAL = 2\n', 'b2')
			b_cfg = {**cfg, 'worktrees_dir': base / 'staging-wts'}
			with patch('Df.Harness.Tdd.Enforcement.Enforcement.verify_worktree_land_parity', return_value={'verified': True, 'violations': []}), patch('agent_tools.doc5_replay_audit.verify_worktree_answer_gate_corpus', return_value={'valid': True}), patch('agent_tools.xref_gate.verify_worktree_xref_changes', return_value=[]), patch('Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.record') as brec_mock:
				r_batch = BatchWorktreeLander((wt_b1, wt_b2), b_cfg).land()
			self.assertTrue(r_batch['valid'], r_batch)
			self.assertEqual('full_anchor', r_batch.get('selection_mode'))
			self.assertEqual('full_anchor', brec_mock.call_args_list[0].args[1].get('selection_mode'))
			self.assertEqual(64, len(str(brec_mock.call_args_list[0].args[1].get('impact_proof_sha256') or '')))
	# @used-by :mod:`unittest`
	def test_06_outcome_parser_and_receipt_adapter_fail_closed_on_impact_proof(self) -> None:
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		from Df.Harness.Tdd.OutcomeParser import OutcomeParser
		good_proof = 'a1b2c3d4' * 8
		# @used-by :meth:`W3SelectiveLandRunnerTests.test_06_outcome_parser_and_receipt_adapter_fail_closed_on_impact_proof()`
		def _mk_out(extra: dict, tr_extra: dict) -> str:
			obj = {'valid': True, 'landed': True, 'main_repo': 'C:/repo', 'test_runs': 1, 'test_result': {'ok': True, 'total_tests': 5, **tr_extra}, **extra}
			return 'Command exited with code 0.\n\nCommand output:\n' + json.dumps(obj) + '\n'
		self.assertTrue(OutcomeParser(_mk_out({}, {})).parse()['worktree_land_full_green'])
		self.assertTrue(OutcomeParser(_mk_out({'selection_mode': 'full_anchor'}, {'selection_mode': 'full_anchor'})).parse()['worktree_land_full_green'])
		self.assertTrue(OutcomeParser(_mk_out({'selection_mode': 'impact_subset', 'impact_proof_sha256': good_proof}, {'selection_mode': 'impact_subset', 'impact_proof_sha256': good_proof})).parse()['worktree_land_full_green'])
		self.assertFalse(OutcomeParser(_mk_out({'selection_mode': 'impact_subset'}, {'selection_mode': 'impact_subset'})).parse()['worktree_land_full_green'])
		self.assertFalse(OutcomeParser(_mk_out({'selection_mode': 'impact_subset', 'impact_proof_sha256': 'short'}, {'selection_mode': 'impact_subset', 'impact_proof_sha256': 'short'})).parse()['worktree_land_full_green'])
		self.assertFalse(OutcomeParser(_mk_out({'selection_mode': 'impact_subset', 'impact_proof_sha256': 'z' * 64}, {'selection_mode': 'impact_subset', 'impact_proof_sha256': 'z' * 64})).parse()['worktree_land_full_green'])
		self.assertFalse(OutcomeParser(_mk_out({'selection_mode': 'impact_subset', 'impact_proof_sha256': good_proof}, {'selection_mode': 'impact_subset', 'impact_proof_sha256': '0' * 64})).parse()['worktree_land_full_green'])
		self.assertFalse(OutcomeParser(_mk_out({'selection_mode': 'bogus_mode'}, {})).parse()['worktree_land_full_green'])
		base_rec = {'kind': 'worktree_land', 'main_repo': 'C:/repo', 'worktree_path': 'C:/wt', 'ok': True, 'exit_code': 0, 'ts': '2026-12-23T12:00:00+00:00'}
		ev_ok = ReceiptEventAdapter.merge_tdd_events([], [{**base_rec, 'selection_mode': 'impact_subset', 'impact_proof_sha256': good_proof}])[0]
		self.assertTrue(ev_ok['outcome']['worktree_land_full_green'])
		self.assertTrue(ev_ok['test_info']['is_full_suite'])
		ev_no_proof = ReceiptEventAdapter.merge_tdd_events([], [{**base_rec, 'selection_mode': 'impact_subset'}])[0]
		self.assertFalse(ev_no_proof['outcome']['worktree_land_full_green'])
		self.assertFalse(ev_no_proof['test_info']['is_full_suite'])
		ev_bad_proof = ReceiptEventAdapter.merge_tdd_events([], [{**base_rec, 'selection_mode': 'impact_subset', 'impact_proof_sha256': 'bad'}])[0]
		self.assertFalse(ev_bad_proof['outcome']['worktree_land_full_green'])
		ev_bogus = ReceiptEventAdapter.merge_tdd_events([], [{**base_rec, 'selection_mode': 'bogus'}])[0]
		self.assertFalse(ev_bogus['outcome']['worktree_land_full_green'])
	# @used-by :mod:`unittest`
	def test_07_config_aspects_to_dict_and_overlay_composition_with_subset_diff_cov(self) -> None:
		from Df.Harness.Git.LandSuiteRunner import LandSuiteRunner
		from Df.Harness.Tdd.AstDiffImpactSelector import AstDiffImpactSelector
		from Df.Harness.Tdd.DiffCoverage import DiffCoverage
		merged = LandSuiteRunner.compose_env_overlays({'PYTHONPATH': 'cov_dir:base', 'A': '1'}, {'PYTHONPATH': 'imp_dir:base', 'B': '2'})
		self.assertTrue(merged['PYTHONPATH'].startswith('imp_dir'))
		self.assertIn('cov_dir', merged['PYTHONPATH'])
		self.assertEqual({'A': '1'}, LandSuiteRunner.compose_env_overlays({'A': '1'}, None))
		self.assertEqual({'B': '2'}, LandSuiteRunner.compose_env_overlays(None, {'B': '2'}))
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo, wt = _seed_selective_repo(base)
			idx_p = _write_index(base / 'impact.json', _git(repo, 'rev-parse', 'main'), {'cfg:rules/00-scope.md': ['tests/test_a.py::TA::test_a'], 'sym:scripts/mod_a.py::fn_a': ['tests/test_a.py::TA::test_a']})
			_commit_file(wt, 'rules/00-scope.md', '# Scope v2\n', 'rule edit')
			p_cfg = AstDiffImpactSelector.select(wt, 'main', index_path=idx_p)
			self.assertEqual('impact_subset', p_cfg.mode)
			self.assertEqual(('test_a.py',), p_cfg.tier1_modules)
			self.assertEqual('impact_subset', p_cfg.to_dict()['mode'])
			_commit_file(wt, 'scripts/mod_a.py', 'def fn_a() -> int:\n\treturn helper_new()\ndef helper_new() -> int:\n\treturn 1\ndef fn_b() -> int:\n\treturn 2\n', 'add helper_new')
			added = DiffCoverage.find_added_production_functions(wt, base_ref='main', include_working_tree=False)
			runner = LandSuiteRunner(repo, wt, 'main', workers=1, impact_index_path=idx_p)
			sel = runner.select_plan()
			ok, runs, res, cov = runner.run_suite(wt / 'tests', selection=sel, added=added, timings_path=None)
			self.assertTrue(ok, res)
			self.assertEqual(1, runs)
			self.assertTrue(cov['valid'], cov)
	# @used-by :mod:`unittest`
	def test_08_f1_to_f4_live_cache_rebase_hit_staged_promotion_anchor_live_cov_and_fixture_fail_closed(self) -> None:
		from Df.Harness.Git.LandSuiteRunner import LandSuiteRunner
		from Df.Harness.Tdd.AstDiffImpactSelector import AstDiffImpactSelector
		from Df.Harness.Tdd.DiffCoverage import DiffCoverage
		from Df.Harness.TestRunner.ParallelRunner import ParallelRunner
		from agent_tools.tdd.diff_executability import resolve_land_test_plan
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo, wt = _seed_selective_repo(base)
			idx_p = _write_index(base / 'impact.json', _git(repo, 'rev-parse', 'main'), {'sym:scripts/mod_a.py::fn_a': ['tests/test_a.py::TA::test_a']})
			_commit_file(wt, 'tests/fixtures/sample.json', '{"v": 1}\n', 'non-py fixture')
			self.assertEqual('global_infra_changed', AstDiffImpactSelector.select(wt, 'main', index_path=idx_p).fallback_reason)
			_git(wt, 'reset', '--hard', 'HEAD~1')
			_commit_file(wt, 'scripts/Df/Harness/Text/Browser/driver.py', 'def drv() -> str:\n\treturn "ok"\ndef live_only_fn() -> str:\n\treturn "live"\n', 'live only fn')
			_commit_file(wt, 'tests/live/test_live_browser.py', 'from pathlib import Path\nimport sys, unittest\nsys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/Df/Harness/Text/Browser"))\nimport driver\nclass TL(unittest.TestCase):\n\tdef test_live(self) -> None:\n\t\tself.assertEqual("live", driver.live_only_fn())\n', 'live test covers fn')
			added = DiffCoverage.find_added_production_functions(wt, base_ref='main', include_working_tree=False)
			runner = LandSuiteRunner(repo, wt, 'main', workers=1, force_full_anchor=True, impact_index_path=idx_p)
			sel_a = runner.select_plan()
			plan_a = resolve_land_test_plan(wt, 'main', run_tests=True, no_tests_reason=None, project_root=repo)
			ok_a, runs_a, res_a, cov_a = runner.run_suite(wt / 'tests', selection=sel_a, added=added, timings_path=None, plan=plan_a, anchor_fn=lambda _e: (True, 1, {'ok': True, 'total_tests': 1}, {'valid': False, 'checked_functions': 1, 'uncovered': ['scripts/Df/Harness/Text/Browser/driver.py:live_only_fn (L3)']}))
			self.assertTrue(ok_a, res_a)
			self.assertEqual(2, runs_a)
			self.assertTrue(cov_a['valid'], cov_a)
			live_runs: list[int] = []
			real_run = ParallelRunner.run
			# @used-by :meth:`W3SelectiveLandRunnerTests.test_08_f1_to_f4_live_cache_rebase_hit_staged_promotion_anchor_live_cov_and_fixture_fail_closed()`
			def _spy_run(self_pr):
				live_runs.append(1)
				return real_run(self_pr)
			with patch.object(ParallelRunner, 'run', _spy_run):
				ok_c1, _, res_c1, _ = runner.run_suite(wt / 'tests', selection=sel_a, added={}, timings_path=None, plan=plan_a, anchor_fn=lambda _e: (True, 1, {'ok': True, 'total_tests': 1}, {'valid': True, 'checked_functions': 0, 'uncovered': []}))
				self.assertTrue(ok_c1, res_c1)
				_commit_file(repo, 'scripts/mod_a.py', 'def fn_a() -> int:\n\treturn 9\ndef fn_b() -> int:\n\treturn 2\n', 'unrelated main')
				_git(wt, 'rebase', 'main')
				sel_b = runner.select_plan()
				self.assertNotEqual(sel_a.impact_proof_sha256, sel_b.impact_proof_sha256)
				ok_c2, _, res_c2, _ = runner.run_suite(wt / 'tests', selection=sel_b, added={}, timings_path=None, plan=plan_a, anchor_fn=lambda _e: (True, 1, {'ok': True, 'total_tests': 1}, {'valid': True, 'checked_functions': 0, 'uncovered': []}))
				self.assertTrue(ok_c2, res_c2)
				self.assertTrue(res_c2.get('live_tier_cached'))
				self.assertEqual(1, len(live_runs))
if '__main__' == __name__:
	unittest.main()