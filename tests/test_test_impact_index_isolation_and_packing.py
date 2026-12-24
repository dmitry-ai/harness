# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.__dict__['path']:
	sys.__dict__['path'].insert(0, str(SCRIPTS))
# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
# @used-by :meth:`TestImpactIndexIsolationAndPackingTests.test_05_module_subgraph_cache_skips_unchanged_in_full_anchor_and_invalidates_precisely()`
def _assert_f8_f9_cache_guards(tc: unittest.TestCase, meta: Path, code: Path, cp: Path) -> None:
	from Df.Harness.Git.LandSuiteRunner import LandSuiteRunner
	from Df.Harness.Tdd.ModuleSubgraphCache import ModuleSubgraphCache
	from Df.Harness.TestRunner.ParallelRunner import ParallelRunner
	from Df.Harness.TestRunner.SuiteRunner import SuiteRunner
	two_mods = [code / 'tests/test_a.py', code / 'tests/test_b.py']
	(code / 'rules').mkdir(exist_ok=True)
	(code / 'rules/new_unindexed.md').write_text('# rule\n', encoding='utf-8')
	tc.assertEqual(0, ModuleSubgraphCache.partition_modules(code, code / 'tests', two_mods, cache_path=cp)[2])
	(code / 'rules/new_unindexed.md').unlink()
	(code / 'scripts/unindexed_const.py').write_text('X = 1\n', encoding='utf-8')
	tc.assertEqual(0, ModuleSubgraphCache.partition_modules(code, code / 'tests', two_mods, cache_path=cp)[2])
	cp.unlink(missing_ok=True)
	tp = meta / '\ua616/data/test-timings.json'
	ParallelRunner.save_timings_map(tp, {'test_a': 0.1, 'test_b': 0.1}, allow_increase=True)
	lsr = LandSuiteRunner(code, code, 'main', workers=1, force_full_anchor=True)
	slow_anchor = lambda _e, _m=None: (True, 1, {'module_durations': {'test_a': 4.0, 'test_b': 0.05}, 'ok': True, 'total_tests': 3}, {'checked_functions': 0, 'uncovered': [], 'valid': True})
	with patch.object(ParallelRunner, 'run', return_value={'module_durations': {'test_a': 3.9}, 'ok': True}):
		ok_b, _, res_b, _ = lsr.run_suite(code / 'tests', selection=lsr.select_plan(), added={}, timings_path=tp, anchor_fn=slow_anchor)
	tc.assertEqual((False, 'duration_ratchet', False), (ok_b, res_b['failure_stage'], cp.exists()))
	wt = meta / '\ua616/data/worktrees/wt-cache-guard'
	_git_proc(code, 'worktree', 'add', '-b', 'task/wt-cache-guard', str(wt), 'main')
	(wt / 'tests/test_new_wt.py').write_text('import unittest\nclass TN(unittest.TestCase):\n\tdef test_n(self) -> None:\n\t\tself.assertTrue(True)\n', encoding='utf-8')
	fake_u = lambda base, ms, **_kw: [{'elapsed': 3.5, 'module': m.relative_to(base).as_posix(), 'output': '', 'returncode': 0, 'skipped': 0, 'status': 'passed', 'tests': 1} for m in ms]
	with patch('Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.record'), patch.object(SuiteRunner, '_SuiteRunner__run_unittest_suite', side_effect=fake_u):
		sr_wt = SuiteRunner(wt / 'tests', workers=1, runner='unittest').run()
	tc.assertEqual((True, False, False), (sr_wt['ok'], cp.exists(), 'test_new_wt' in ParallelRunner.load_timings(tp)))
	ok_sc, _, _, _ = lsr.run_suite(code / 'tests', selection=lsr.select_plan(), added={'scripts/a.py': [{'end_line': 2, 'name': 'fa', 'start_line': 1}]}, timings_path=tp, anchor_fn=lambda _e, _m=None: (True, 0, None, {'checked_functions': 1, 'uncovered': ['scripts/a.py:fa (L1)'], 'valid': False}))
	tc.assertEqual((True, False), (ok_sc, cp.exists()))
# @used-by :func:`_assert_f8_f9_cache_guards()`
# @used-by :func:`_init_meta_and_code()`
# @used-by :func:`_seed_cache_workspace()`
# @used-by :meth:`TestImpactIndexIsolationAndPackingTests.test_01_dedicated_test_impact_dir_survives_phase1_cache_pruning_and_self_excludes()`
# @used-by :meth:`TestImpactIndexIsolationAndPackingTests.test_03_global_ignore_syncer_ignores_ephemeral_caches_without_masking_durable_data()`
# @used-by :meth:`TestImpactIndexIsolationAndPackingTests.test_04_cold_start_default_path_staging_and_automatic_drift_anchor_refresh()`
# @used-by :meth:`TestImpactIndexIsolationAndPackingTests.test_05_module_subgraph_cache_skips_unchanged_in_full_anchor_and_invalidates_precisely()`
def _git_proc(repo: Path, *args: str, check: bool=True) -> subprocess.CompletedProcess:
	return subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=check)
# @used-by :meth:`TestImpactIndexIsolationAndPackingTests.test_01_dedicated_test_impact_dir_survives_phase1_cache_pruning_and_self_excludes()`
# @used-by :meth:`TestImpactIndexIsolationAndPackingTests.test_04_cold_start_default_path_staging_and_automatic_drift_anchor_refresh()`
# @used-by :meth:`TestImpactIndexIsolationAndPackingTests.test_05_module_subgraph_cache_skips_unchanged_in_full_anchor_and_invalidates_precisely()`
def _init_meta_and_code(base: Path) -> tuple[Path, Path]:
	meta = base / 'proj'
	code = meta / '\u2c0f' / '\u227b' / '\u2655' / '\u26ef'
	(meta / '\ua616' / 'data').mkdir(parents=True, exist_ok=True)
	code.mkdir(parents=True, exist_ok=True)
	(meta / '\ua616' / 'paths.json').write_text(json.dumps({'fs_version': 2, 'profile': 'v2_software', 'version': 1}), encoding='utf-8')
	(meta / '.gitignore').write_text('/\u2c0f/\u227b/\u2655/\u26ef/\n', encoding='utf-8')
	_git_proc(meta, 'init', '-b', 'main')
	_git_proc(meta, 'config', 'core.excludesFile', (base / 'empty.ignore').as_posix())
	_git_proc(code, 'init', '-b', 'main')
	_git_proc(code, 'config', 'user.email', 't@example.com')
	_git_proc(code, 'config', 'user.name', 'Test')
	return (meta, code)
# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
# @used-by :meth:`TestImpactIndexIsolationAndPackingTests.test_05_module_subgraph_cache_skips_unchanged_in_full_anchor_and_invalidates_precisely()`
def _seed_cache_workspace(code: Path) -> list[Path]:
	for sub in ('scripts/pkg', 'tests/fixtures'):
		(code / sub).mkdir(parents=True)
	files = {'scripts/a.py': 'def fa() -> int:\n\treturn 1\n', 'scripts/b.py': 'def fb() -> int:\n\treturn 2\n', 'scripts/pkg/__init__.py': 'PKG_V = 1\ndef pkg_tag() -> int:\n\treturn PKG_V\n', 'scripts/pkg/c.py': 'CONST_C = 10\ndef fc() -> int:\n\treturn CONST_C\n', 'tests/fixtures/sample.json': '{"v": 1}\n', 'tests/test_a.py': 'import unittest\nclass TA(unittest.TestCase):\n\tdef test_a1(self) -> None:\n\t\tself.assertEqual(1, 1)\n\tdef test_a2(self) -> None:\n\t\tself.assertEqual(2, 2)\n', 'tests/test_b.py': 'from scripts.pkg.c import CONST_C\nimport unittest\nclass TB(unittest.TestCase):\n\tdef test_b(self) -> None:\n\t\tself.assertEqual(10, CONST_C)\n', 'tests/test_unindexed.py': 'import unittest\nclass TU(unittest.TestCase):\n\tdef test_u(self) -> None:\n\t\tself.assertTrue(True)\n'}
	for rel, body in files.items():
		(code / rel).write_text(body, encoding='utf-8')
	_git_proc(code, 'add', '.')
	_git_proc(code, 'commit', '--no-verify', '-m', 'init')
	return [code / 'tests/test_a.py', code / 'tests/test_b.py', code / 'tests/test_unindexed.py']
# @used-by :mod:`unittest`
class TestImpactIndexIsolationAndPackingTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_dedicated_test_impact_dir_survives_phase1_cache_pruning_and_self_excludes(self) -> None:
		from Df.Harness.Git.Phase1VerificationCache import Phase1VerificationCache
		from Df.Harness.Git.WorktreeExcludeManager import WorktreeExcludeManager
		from Df.Harness.Tdd.TestImpactIndex import TestImpactIndex
		with tempfile.TemporaryDirectory() as td:
			meta, code = _init_meta_and_code(Path(td).resolve())
			dp = TestImpactIndex.default_path(code)
			self.assertEqual(('\ua616', 'data', 'test-impact', 'test-impact-index.json'), dp.parts[-4:])
			self.assertFalse(dp.parent.exists())
			with patch.object(WorktreeExcludeManager, 'ensure', autospec=True, wraps=WorktreeExcludeManager.ensure) as ens_spy:
				TestImpactIndex.save(dp, {'anchor_commit_sha': 'a' * 40, 'aspect_to_tests': {'sym:scripts/a.py::f': ['tests/test_a.py::TA::test_1']}, 'config_hashes': {}, 'schema_version': TestImpactIndex.SCHEMA_VERSION, 'selective_commits_since_anchor': 0, 'symbol_hashes': {}, 'updated_at': '2026-12-24T00:00:00+00:00'})
				self.assertEqual(1, ens_spy.call_count)
				self.assertEqual(1, TestImpactIndex.increment_selective_commits(dp))
				self.assertEqual(2, TestImpactIndex.increment_selective_commits(dp))
				self.assertEqual(1, ens_spy.call_count)
			cache = Phase1VerificationCache(code)
			self.assertTrue(cache.store('b' * 64, 1, {'ok': True, 'total_tests': 3}))
			self.assertTrue(dp.is_file())
			self.assertIsNotNone(TestImpactIndex.load(dp))
			exclude_lines = (meta / '.git/info/exclude').read_text(encoding='utf-8').splitlines()
			self.assertIn('/\ua616/data/test-impact/', exclude_lines)
			self.assertNotIn('/\ua616/data/', exclude_lines)
			self.assertEqual(0, _git_proc(meta, 'check-ignore', '-q', '\ua616/data/test-impact/test-impact-index.json', check=False).returncode)
			self.assertEqual(1, _git_proc(meta, 'check-ignore', '-q', '\ua616/data/telemetry/turn-metrics.jsonl', check=False).returncode)
	# @used-by :mod:`unittest`
	def test_02_module_interned_range_packed_v2_compression_and_v1_backward_compatibility(self) -> None:
		from Df.Harness.Tdd.TestImpactIndex import TestImpactIndex
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			nodes = [f'tests/test_mod_{m:02d}.py::LongSuiteClassName::test_long_case_{fn:02d}' for m in range(10) for fn in range(6)] + ['tests/live/test_live_01.py::LiveCls::test_01', 'tests/live/test_live_01.py::LiveCls::test_02']
			aspects = {f'sym:scripts/Df/Harness/Mod{i:02d}.py::method_{i:02d}': list(nodes) for i in range(40)}
			idx_p = base / 'test-impact' / 'test-impact-index.json'
			TestImpactIndex.save(idx_p, {'anchor_commit_sha': 'c' * 40, 'aspect_to_tests': aspects, 'config_hashes': {}, 'schema_version': 1, 'selective_commits_since_anchor': 0, 'symbol_hashes': {}, 'updated_at': '2026-12-24T00:00:00+00:00'})
			raw_bytes = idx_p.read_bytes()
			self.assertLess(len(raw_bytes), 6000)
			raw_disk = json.loads(raw_bytes.decode('utf-8'))
			self.assertEqual(2, raw_disk['schema_version'])
			self.assertEqual(11, len(raw_disk['modules']))
			self.assertEqual('0-10', raw_disk['aspect_to_tests']['sym:scripts/Df/Harness/Mod00.py::method_00'])
			loaded = TestImpactIndex.load(idx_p)
			self.assertIsNotNone(loaded)
			expected = {f'tests/test_mod_{m:02d}.py' for m in range(10)} | {'tests/live/test_live_01.py'}
			self.assertEqual(expected, TestImpactIndex.tests_for_aspects(loaded, {'sym:scripts/Df/Harness/Mod00.py::method_00'}))
			data_root = base / 'mig_data'
			(data_root / 'land-cache').mkdir(parents=True)
			legacy_lc = data_root / 'land-cache' / 'test-impact-index.json'
			legacy_lc.write_text(json.dumps({'anchor_commit_sha': 'd' * 40, 'aspect_to_tests': {'sym:scripts/x.py::g': ['tests/test_x.py::TX::test_1']}, 'config_hashes': {}, 'schema_version': 1, 'selective_commits_since_anchor': 2, 'symbol_hashes': {}, 'updated_at': '2026-12-23T00:00:00+00:00'}), encoding='utf-8')
			migrated_p = data_root / 'test-impact' / 'test-impact-index.json'
			mig_loaded = TestImpactIndex.load(migrated_p)
			self.assertIsNotNone(mig_loaded)
			self.assertEqual(2, mig_loaded['schema_version'])
			self.assertTrue(migrated_p.is_file())
			self.assertFalse(legacy_lc.exists())
			self.assertEqual({'tests/test_x.py'}, TestImpactIndex.tests_for_aspects(mig_loaded, {'sym:scripts/x.py::g'}))
	# @used-by :mod:`unittest`
	def test_03_global_ignore_syncer_ignores_ephemeral_caches_without_masking_durable_data(self) -> None:
		from Df.Harness.Git.GlobalIgnoreSyncer import GlobalIgnoreSyncer
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo = base / 'meta'
			repo.mkdir()
			_git_proc(repo, 'init', '-b', 'main')
			gignore = base / 'global.ignore'
			self.assertTrue(GlobalIgnoreSyncer(check=False, ignore_path=gignore).sync()['valid'])
			_git_proc(repo, 'config', 'core.excludesFile', gignore.as_posix())
			ignored = ('\ua616/data/test-impact/test-impact-index.json', '\ua616/data/land-cache/entry.json', '\ua616/data/land-attempts/land-attempts.jsonl', '\ua616/data/runtime-snapshots/active.json', '\ua616/data/test-worker-slots/slot-0.json', '\ua616/data/test-impact-index.json', '\ua616/data/.test-impact-staged-1234.json', '\ua616/data/turns/.atomic-1234', '\ua616/data/turns/tk-recovery/index.json', '\ua616/data/turns/tk-trace-index.json', '\ua616/data/turns/tk-trace-index.journal.jsonl', '\ua616/data/turns/tk.tmp', '\ua616/data/arch-reviews/backups/b.json', '\ua616/data/arch-reviews/blobs/x.txt', '\ua616/data/arch-reviews/packages/pkg.json', '\ua616/data/arch-reviews/worktree-edits/e.json')
			for rel in ignored:
				self.assertEqual(0, _git_proc(repo, 'check-ignore', '-q', rel, check=False).returncode, rel)
			kept = ('\ua616/data/telemetry/digest.json', '\ua616/data/turns/731f87cc895edae353cc2855175772fe02ff0d46.json', '\ua616/data/arch-reviews/index.json', '\ua616/data/arch-reviews/pivots/piv.json', '\ua616/data/arch-reviews/verdicts/rev-1.json')
			for rel in kept:
				self.assertEqual(1, _git_proc(repo, 'check-ignore', '-q', rel, check=False).returncode, rel)
	# @used-by :mod:`unittest`
	def test_04_cold_start_default_path_staging_and_automatic_drift_anchor_refresh(self) -> None:
		from Df.Harness.Git.LandSuiteRunner import LandSuiteRunner
		from Df.Harness.Tdd.TestImpactIndex import TestImpactIndex
		with tempfile.TemporaryDirectory() as td:
			meta, code = _init_meta_and_code(Path(td).resolve())
			(code / 'scripts').mkdir()
			(code / 'tests').mkdir()
			(code / 'scripts/m.py').write_text('def f() -> int:\n\treturn 1\n', encoding='utf-8')
			(code / 'tests/test_m.py').write_text('import unittest\nclass TM(unittest.TestCase):\n\tdef test_m(self) -> None:\n\t\tself.assertTrue(True)\n', encoding='utf-8')
			_git_proc(code, 'add', '.')
			_git_proc(code, 'commit', '--no-verify', '-m', 'init')
			wt = meta / '\ua616/data/worktrees/wt-1'
			_git_proc(code, 'worktree', 'add', '-b', 'task/wt-1', str(wt), 'main')
			(wt / 'scripts/m.py').write_text('def f() -> int:\n\treturn 2\n', encoding='utf-8')
			_git_proc(wt, 'add', 'scripts/m.py')
			_git_proc(wt, 'commit', '--no-verify', '-m', 'edit')
			dp = TestImpactIndex.default_path(code)
			self.assertFalse(dp.parent.exists())
			runner = LandSuiteRunner(code, wt, 'main', workers=1, record_impact=False)
			sel_missing = runner.select_plan()
			self.assertEqual('missing_or_invalid_index', sel_missing.fallback_reason)
			# @used-by :meth:`TestImpactIndexIsolationAndPackingTests.test_04_cold_start_default_path_staging_and_automatic_drift_anchor_refresh()`
			def _fake_anchor(env: dict[str, str] | None):
				self.assertIsNotNone(env)
				shards = Path(env['HARNESS_IMPACT_DIR'])
				(shards / 's1.json').write_text(json.dumps({'sym:scripts/m.py::f': ['tests/test_m.py']}), encoding='utf-8')
				return (True, 1, {'ok': True, 'total_tests': 1}, {'checked_functions': 0, 'uncovered': [], 'valid': True})
			ok, _runs, res, _cov = runner.run_suite(wt / 'tests', selection=sel_missing, added={}, timings_path=None, anchor_fn=_fake_anchor)
			self.assertTrue(ok)
			self.assertIn('staged_impact_index', res)
			head_sha = _git_proc(wt, 'rev-parse', 'HEAD').stdout.strip()
			self.assertTrue(LandSuiteRunner.finalize_landed_impact_index(code, {'head': head_sha, 'landed': True, 'test_result': res}))
			self.assertTrue(dp.is_file())
			self.assertEqual(0, _git_proc(meta, 'check-ignore', '-q', '\ua616/data/test-impact/test-impact-index.json', check=False).returncode)
			batch_fresh = LandSuiteRunner(code, wt, 'main', workers=1, force_full_anchor=True, record_impact=False)
			ok_f, _, res_f, _ = batch_fresh.run_suite(wt / 'tests', selection=batch_fresh.select_plan(), added={}, timings_path=None, anchor_fn=lambda env: (self.assertIsNone(env) or (True, 1, {'ok': True, 'total_tests': 1}, {'checked_functions': 0, 'uncovered': [], 'valid': True})))
			self.assertTrue(ok_f)
			self.assertNotIn('staged_impact_index', res_f)
			for _ in range(8):
				TestImpactIndex.increment_selective_commits(dp)
			ok_d, _, res_d, _ = batch_fresh.run_suite(wt / 'tests', selection=batch_fresh.select_plan(), added={}, timings_path=None, anchor_fn=_fake_anchor)
			self.assertTrue(ok_d)
			self.assertIn('staged_impact_index', res_d)
			self.assertTrue(LandSuiteRunner.finalize_landed_impact_index(code, {'head': head_sha, 'landed': True, 'test_result': res_d}))
			self.assertEqual(0, TestImpactIndex.load(dp)['selective_commits_since_anchor'])
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# @used-by :mod:`unittest`
	def test_05_module_subgraph_cache_skips_unchanged_in_full_anchor_and_invalidates_precisely(self) -> None:
		from Df.Harness.Git.LandSuiteRunner import LandSuiteRunner
		from Df.Harness.Tdd.ModuleSubgraphCache import ModuleSubgraphCache
		from Df.Harness.Tdd.TestImpactIndex import TestImpactIndex
		from Df.Harness.TestRunner.SuiteRunner import SuiteRunner
		with tempfile.TemporaryDirectory() as td:
			meta, code = _init_meta_and_code(Path(td).resolve())
			mods = _seed_cache_workspace(code)
			TestImpactIndex.save(TestImpactIndex.default_path(code), {'anchor_commit_sha': 'a' * 40, 'aspect_to_tests': {'sym:scripts/a.py::fa': ['tests/test_a.py'], 'sym:scripts/b.py::fb': ['tests/test_b.py'], 'sym:scripts/pkg/__init__.py::pkg_tag': ['tests/test_other.py'], 'sym:scripts/pkg/c.py::fc': ['tests/test_b.py']}, 'config_hashes': {}, 'schema_version': 2, 'selective_commits_since_anchor': 0, 'symbol_hashes': {}, 'updated_at': '2026-12-25T00:00:00+00:00'})
			cp = ModuleSubgraphCache.default_path(code)
			unc1, keys1, hits1 = ModuleSubgraphCache.partition_modules(code, code / 'tests', mods, cache_path=cp)
			self.assertEqual((3, 0, False), (len(unc1), hits1, 'test_unindexed' in keys1))
			ModuleSubgraphCache.record_passed(cp, ('test_a', 'test_b', 'test_unindexed'), keys1)
			self.assertEqual(0, _git_proc(meta, 'check-ignore', '-q', '\ua616/data/test-impact/module-verify-cache.json', check=False).returncode)
			unc2, _, hits2 = ModuleSubgraphCache.partition_modules(code, code / 'tests', mods, cache_path=cp)
			self.assertEqual(([code / 'tests/test_unindexed.py'], 2), (unc2, hits2))
			(code / 'scripts/pkg/__init__.py').write_text('PKG_V = 2\ndef pkg_tag() -> int:\n\treturn PKG_V\n', encoding='utf-8')
			unc3, _keys3, hits3 = ModuleSubgraphCache.partition_modules(code, code / 'tests', mods, cache_path=cp)
			self.assertEqual(([code / 'tests/test_b.py', code / 'tests/test_unindexed.py'], 1), (unc3, hits3))
			(code / 'tests/test_unindexed.py').unlink()
			(code / 'scripts/pkg/__init__.py').write_text('PKG_V = 1\ndef pkg_tag() -> int:\n\treturn PKG_V\n', encoding='utf-8')
			ModuleSubgraphCache.record_passed(cp, ('test_a', 'test_b'), keys1)
			lsr = LandSuiteRunner(code, code, 'main', workers=1, force_full_anchor=True)
			ok_l, runs_l, res_l, _ = lsr.run_suite(code / 'tests', selection=lsr.select_plan(), added={}, timings_path=None)
			self.assertEqual((True, 1, 2, 3), (ok_l, runs_l, res_l['module_cache_hits'], res_l['total_tests']))
			ok_u, _, res_u, _ = LandSuiteRunner(code, code, 'main', workers=1, force_full_anchor=True, no_module_cache=True).run_suite(code / 'tests', selection=lsr.select_plan(), added={}, timings_path=meta / '\ua616/data/test-timings.json', anchor_fn=lambda _e, _m=None: (True, 1, {'module_durations': {'test_a': 0.05}, 'ok': True, 'total_tests': 2}, {'checked_functions': 0, 'uncovered': [], 'valid': True}))
			self.assertEqual((True, 0), (ok_u, res_u['module_cache_hits']))
			fake_u = lambda base, ms, **_kw: [{'elapsed': 0.01, 'module': m.relative_to(base).as_posix(), 'output': '', 'returncode': 0, 'skipped': 0, 'status': 'passed', 'tests': 1} for m in ms]
			with patch('Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.record'), patch.object(SuiteRunner, '_SuiteRunner__run_unittest_suite', side_effect=fake_u):
				sr_hit = SuiteRunner(code / 'tests', workers=1, runner='unittest').run()
				sr_cold = SuiteRunner(code / 'tests', workers=1, runner='unittest', no_module_cache=True).run()
			self.assertEqual((True, 2, 3, 0), (sr_hit['ok'], sr_hit['module_cache_hits'], sr_hit['total_tests'], sr_cold['module_cache_hits']))
			_assert_f8_f9_cache_guards(self, meta, code, cp)
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# @used-by :mod:`unittest`
	def test_06_test_duration_ratchet_enforces_budgets_confirms_single_worker_and_honors_ratchet_ok(self) -> None:
		from Df.Harness.Tdd.TestDurationRatchet import TestDurationRatchet
		from Df.Harness.TestRunner.ParallelRunner import ParallelRunner
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			meta, code = (base / 'meta', base / 'code')
			tdir = code / 'tests'
			(meta / '\ua616/data/turns').mkdir(parents=True)
			(tdir / 'integration').mkdir(parents=True)
			for rel in ('test_base.py', 'test_new_slow.py', 'integration/test_int_ok.py'):
				(tdir / rel).write_text('import unittest\n', encoding='utf-8')
			tp = meta / '\ua616/data/test-timings.json'
			ParallelRunner.save_timings_map(tp, {'test_base': 2.5})
			ParallelRunner.save_timings_map(tp, {'test_base': 4.2})
			self.assertEqual(2.5, ParallelRunner.load_timings(tp)['test_base'])
			ParallelRunner.save_timings_map(tp, {'test_base': 2.0})
			self.assertEqual(2.0, ParallelRunner.load_timings(tp)['test_base'])
			ParallelRunner.save_timings_map(tp, {'test_base': 2.2}, allow_increase=True)
			self.assertEqual(2.2, ParallelRunner.load_timings(tp)['test_base'])
			base_map = {'test_base': 2.0, 'test_new_slow': 5.0}
			obs_new = {'test_base': 1.9, 'test_int_ok': 6.5, 'test_new_slow': 2.1}
			added_rels = ('tests/integration/test_int_ok.py', 'tests/test_new_slow.py')
			ok_jit, viol_jit, _tel_j, _ = TestDurationRatchet.evaluate(code, tdir, obs_new, baseline=base_map, added_test_rels=added_rels, project_root=meta, confirm_fn=lambda _p: 0.9)
			self.assertEqual((True, []), (ok_jit, viol_jit))
			with patch.object(ParallelRunner, 'run', return_value={'module_durations': {'test_new_slow': 1.95}, 'ok': True}):
				ok_fail, viol_fail, _tel_f, _ = TestDurationRatchet.evaluate(code, tdir, obs_new, baseline=base_map, added_test_rels=added_rels, project_root=meta)
			self.assertFalse(ok_fail)
			self.assertTrue(any(('DURATION-RATCHET' in v and 'test_new_slow' in v for v in viol_fail)))
			obs_reg = {'test_base': 3.4, 'test_fast': 0.2}
			base_pair = {'test_base': 2.0, 'test_fast': 4.0}
			ParallelRunner.save_timings_map(tp, base_pair, allow_increase=True)
			ok_reg, viol_reg, tel_reg, _ = TestDurationRatchet.evaluate(code, tdir, obs_reg, baseline=base_pair, project_root=meta, confirm_fn=lambda _p: 3.3, ratify_timings_path=tp)
			self.assertFalse(ok_reg)
			self.assertEqual(-2.5, tel_reg['worker_seconds_delta'])
			self.assertEqual(2.0, ParallelRunner.load_timings(tp)['test_base'])
			(meta / '\ua616/data/turns/tk-ratchet-ok.json').write_text(json.dumps({'approvals': [{'file': 'tests/test_base.py', 'reason': 'Approved structural expansion adding end-to-end verification matrix per #910.'}]}), encoding='utf-8')
			ok_app, viol_app, _, _ = TestDurationRatchet.evaluate(code, tdir, obs_reg, baseline=base_pair, project_root=meta, confirm_fn=lambda _p: 3.3, ratify_timings_path=tp)
			self.assertEqual((True, []), (ok_app, viol_app))
			self.assertEqual(3.4, ParallelRunner.load_timings(tp)['test_base'])
if '__main__' == __name__:
	unittest.main()
