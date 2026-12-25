# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
from __future__ import annotations
from contextlib import nullcontext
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
from Df.Harness.Git.GlobalIgnoreSyncer import GlobalIgnoreSyncer
from Df.Harness.Git.LandSuiteRunner import LandSuiteRunner
from Df.Harness.Git.Phase1VerificationCache import Phase1VerificationCache
from Df.Harness.Git.WorktreeExcludeManager import WorktreeExcludeManager
from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
from Df.Harness.Tdd.AstDiffImpactSelector import AstDiffImpactSelector
from Df.Harness.Tdd.AstSymbolHasher import AstSymbolHasher
from Df.Harness.Tdd.DiffCoverageHook import DiffCoverageHook
from Df.Harness.Tdd.ModuleSubgraphCache import ModuleSubgraphCache
from Df.Harness.Tdd.TestDurationRatchet import TestDurationRatchet as _DurRatchet
from Df.Harness.Tdd.TestImpactIndex import TestImpactIndex as _ImpactIdx
from Df.Harness.TestRunner.ParallelRunner import ParallelRunner
from Df.Harness.TestRunner.SuiteRunner import SuiteRunner
# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
# @used-by :meth:`TestImpactIndexIsolationAndPackingTests.test_04_cold_start_default_path_staging_and_automatic_drift_anchor_refresh()`
def _assert_drift_incremental_refresh(tc: unittest.TestCase, code: Path, wt: Path, dp: Path, batch_fresh, runner, head_sha: str) -> None:
	for _ in range(8):
		_ImpactIdx.increment_selective_commits(dp)
	(wt / 'tests/test_extra.py').write_text('import unittest\nclass TE(unittest.TestCase):\n\tdef test_e(self) -> None:\n\t\tself.assertTrue(True)\n', encoding='utf-8')
	_ImpactIdx.save(dp, {**_ImpactIdx.load(dp), 'aspect_to_tests': {'sym:scripts/e.py::fe': ['tests/test_extra.py'], 'sym:scripts/m.py::f': ['tests/test_m.py']}, 'selective_commits_since_anchor': 8})
	cp_wt = dp.parent / 'module-verify-cache.json'
	ModuleSubgraphCache.record_passed(cp_wt, ('test_extra',), ModuleSubgraphCache.partition_modules(wt, wt / 'tests', [wt / 'tests/test_extra.py', wt / 'tests/test_m.py'], index_path=dp, cache_path=cp_wt)[1])
	(wt / 'scripts/m.py').write_text('def f() -> int:\n\treturn 3\n', encoding='utf-8')
	drift_mods: list[list[str] | None] = []
	# @used-by :func:`_assert_drift_incremental_refresh()`
	def _drift_anchor(env: dict[str, str] | None, mods: list[str] | None=None):
		drift_mods.append(mods)
		(Path(env['HARNESS_IMPACT_DIR']) / 's1.json').write_text(json.dumps({'sym:scripts/m.py::f': ['tests/test_m.py']}), encoding='utf-8')
		return (True, 1, {'ok': True, 'total_tests': 1}, {'checked_functions': 0, 'uncovered': [], 'valid': True})
	ok_d, _, res_d, _ = batch_fresh.run_suite(wt / 'tests', selection=runner.select_plan(), added={}, timings_path=None, anchor_fn=_drift_anchor)
	tc.assertEqual((True, [['test_m.py']], 1, True), (ok_d, drift_mods, res_d['module_cache_hits'], LandSuiteRunner.finalize_landed_impact_index(code, {'head': head_sha, 'landed': True, 'test_result': res_d})))
	merged_idx = _ImpactIdx.load(dp)
	tc.assertEqual((0, {'tests/test_extra.py'}), (merged_idx['selective_commits_since_anchor'], _ImpactIdx.tests_for_aspects(merged_idx, {'sym:scripts/e.py::fe'})))
# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
# @used-by :meth:`TestImpactIndexIsolationAndPackingTests.test_05_module_subgraph_cache_skips_unchanged_in_full_anchor_and_invalidates_precisely()`
def _assert_f8_f9_cache_guards(tc: unittest.TestCase, meta: Path, code: Path, cp: Path) -> None:
	_assert_f8_f9_unmapped_guards(tc, code, cp)
	cp.unlink(missing_ok=True)
	tp, lsr = (meta / '\ua616/data/test-timings.json', LandSuiteRunner(code, code, 'main', workers=1, force_full_anchor=True))
	ParallelRunner.save_timings_map(tp, {'test_a': 0.1, 'test_b': 0.1}, allow_increase=True)
	with patch.object(ParallelRunner, 'run', return_value={'module_durations': {'test_a': 3.9}, 'ok': True}):
		ok_b, _, res_b, _ = lsr.run_suite(code / 'tests', selection=lsr.select_plan(), added={}, timings_path=tp, anchor_fn=lambda _e, _m=None: (True, 1, {'module_durations': {'test_a': 4.0, 'test_b': 0.05}, 'ok': True, 'total_tests': 3}, {'checked_functions': 0, 'uncovered': [], 'valid': True}))
	tc.assertEqual((False, 'duration_ratchet', False), (ok_b, res_b['failure_stage'], cp.exists()))
	wt = meta / '\ua616/data/worktrees/wt-cache-guard'
	_git_proc(code, 'worktree', 'add', '-b', 'task/wt-cache-guard', str(wt), 'main')
	(wt / 'tests/test_new_wt.py').write_text('import unittest\nclass TN(unittest.TestCase):\n\tdef test_n(self) -> None:\n\t\tself.assertTrue(True)\n', encoding='utf-8')
	fake_u = lambda base, ms, **_kw: [{'elapsed': 3.5, 'module': m.relative_to(base).as_posix(), 'output': '', 'returncode': 0, 'skipped': 0, 'status': 'passed', 'tests': 1} for m in ms]
	for p in (code / 'tests/test_pad_0.py', code / 'tests/test_pad_1.py'):
		p.write_text('import unittest\nclass TP(unittest.TestCase):\n\tdef test_p(self) -> None:\n\t\tself.assertTrue(True)\n', encoding='utf-8')
	with patch('Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.record'), patch.object(SuiteRunner, '_SuiteRunner__run_unittest_suite', side_effect=fake_u), patch('Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.slot_budget', side_effect=lambda w: nullcontext({'granted': w})):
		tc.assertEqual((True, False, False), (SuiteRunner(wt / 'tests', workers=1, runner='unittest').run()['ok'], cp.exists(), 'test_new_wt' in ParallelRunner.load_timings(tp)))
		tc.assertEqual((True, 0.1), (SuiteRunner(code / 'tests', workers=1, runner='unittest', no_module_cache=True).run()['ok'], ParallelRunner.load_timings(tp)['test_a']))
		SuiteRunner(code / 'tests', workers=2, modules=['test_a'], runner='unittest').run()
		tc.assertEqual((0.1, True, 3.5), (ParallelRunner.load_timings(tp)['test_a'], SuiteRunner(code / 'tests', workers=2, runner='unittest', no_module_cache=True).run()['ok'], ParallelRunner.load_timings(tp)['test_a']))
	for p in (code / 'tests/test_pad_0.py', code / 'tests/test_pad_1.py', cp):
		p.unlink(missing_ok=True)
	ParallelRunner.save_timings_map(tp, {f'test_m{i}': 5.0 for i in range(4)}, allow_increase=True)
	lsr_w4, lsr_def = (LandSuiteRunner(code, code, 'main', workers=4, force_full_anchor=True), LandSuiteRunner(code, code, 'main', workers=None, force_full_anchor=True))
	lsr_w4.run_suite(code / 'tests', selection=lsr_w4.select_plan(), added={}, timings_path=tp, anchor_fn=lambda _e, _m=None: (True, 1, {'module_durations': {f'test_m{i}': 1.2 for i in range(4)}, 'ok': True, 'total_tests': 4, 'workers': 1}, {'checked_functions': 0, 'uncovered': [], 'valid': True}))
	ok_def, _, _, _ = lsr_def.run_suite(code / 'tests', selection=lsr_def.select_plan(), added={}, timings_path=tp, anchor_fn=lambda _e, _m=None: (True, 1, {'module_durations': {'test_m0': 4.9}, 'ok': True, 'total_tests': 1}, {'checked_functions': 0, 'uncovered': [], 'valid': True}))
	tc.assertEqual((True, 5.0, 1), (ok_def, ParallelRunner.load_timings(tp)['test_m0'], LandSuiteRunner._LandSuiteRunner__merge_live_result({'module_cache_hits': 4, 'module_durations': {}, 'ok': True, 'total_tests': 4}, {'module_durations': {f'test_m{i}': 1.1 for i in range(4)}, 'ok': True, 'total_tests': 4, 'workers': 1})['workers']))
	cp.unlink(missing_ok=True)
	tc.assertEqual((True, False), (lsr.run_suite(code / 'tests', selection=lsr.select_plan(), added={'scripts/a.py': [{'end_line': 2, 'name': 'fa', 'start_line': 1}]}, timings_path=tp, anchor_fn=lambda _e, _m=None: (True, 0, None, {'checked_functions': 1, 'uncovered': ['scripts/a.py:fa (L1)'], 'valid': False}))[0], cp.exists()))
# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
# @used-by :func:`_assert_f8_f9_cache_guards()`
def _assert_f8_f9_unmapped_guards(tc: unittest.TestCase, code: Path, cp: Path) -> None:
	two_mods = [code / 'tests/test_a.py', code / 'tests/test_b.py']
	for d in (code / 'rules', code / 'scripts/shim'):
		d.mkdir(exist_ok=True)
	(code / 'rules/new_unindexed.md').write_text('# rule\n', encoding='utf-8')
	(code / 'scripts/README.md').write_text('# doc\n', encoding='utf-8')
	(code / 'scripts/unindexed_const.py').write_text('X = 1\n', encoding='utf-8')
	tc.assertEqual((True, 2), (AstSymbolHasher.is_tracked_config_rel('scripts/README.md'), ModuleSubgraphCache.partition_modules(code, code / 'tests', two_mods, cache_path=cp)[2]))
	(code / 'scripts/shim/git.exe').write_bytes(b'MZ-shim-v2')
	tc.assertEqual(0, ModuleSubgraphCache.partition_modules(code, code / 'tests', two_mods, cache_path=cp)[2])
	for p in (code / 'rules/new_unindexed.md', code / 'scripts/shim/git.exe', code / 'scripts/README.md', code / 'scripts/unindexed_const.py'):
		p.unlink()
	(code / 'scripts/b.py').write_text('def fb() -> int:\n\treturn 2\ndef fb_extra() -> int:\n\treturn 9\n', encoding='utf-8')
	tc.assertEqual(([code / 'tests/test_b.py'], 1), ModuleSubgraphCache.partition_modules(code, code / 'tests', two_mods, cache_path=cp)[::2])
	(code / 'scripts/b.py').write_text('def fb() -> int:\n\treturn 2\n', encoding='utf-8')
	# 2026-12-25 "Resolve unmapped module symbols via sibling aspects in AstDiffImpactSelector": https://github.com/dmitry-ai/harness/issues/924
	p_idx = {'anchor_commit_sha': 'a' * 40, 'aspect_to_tests': {'sym:scripts/a.py::fa': ['tests/test_a.py'], 'sym:scripts/b.py::<module>': ['tests/test_a.py'], 'sym:scripts/b.py::fb': ['tests/test_b.py']}, 'config_hashes': {}, 'schema_version': 2, 'selective_commits_since_anchor': 0, 'symbol_hashes': {}, 'updated_at': '2026-12-25T00:00:00+00:00'}
	(code / 'scripts/b.py').write_text('MOD_C = 1\ndef fb() -> int:\n\treturn MOD_C\n', encoding='utf-8')
	cp_part = cp.parent / 'partial-mod-cache.json'
	ModuleSubgraphCache.record_passed(cp_part, ('test_a', 'test_b'), ModuleSubgraphCache.partition_modules(code, code / 'tests', two_mods, index_data=p_idx, cache_path=cp_part)[1])
	(code / 'scripts/b.py').write_text('MOD_C = 2\ndef fb() -> int:\n\treturn MOD_C\n', encoding='utf-8')
	tc.assertEqual(({'test_a', 'test_b'}, (two_mods, 0)), (_ImpactIdx.aspect_module_stems(p_idx)['sym:scripts/b.py::<module>'], ModuleSubgraphCache.partition_modules(code, code / 'tests', two_mods, index_data=p_idx, cache_path=cp_part)[::2]))
	cp_part.unlink(missing_ok=True)
	(code / 'scripts/b.py').write_text('def fb() -> int:\n\treturn 2\n', encoding='utf-8')
	plan_um = AstDiffImpactSelector.Plan(browser_subgraph_sha256='', changed_aspects=('sym:scripts/b.py::fb_extra',), fallback_reason='unmapped_aspect', impact_proof_sha256='f' * 64, live_modules=(), mode='full_anchor', run_live_tier=False, tier1_modules=())
	ok_um, _, res_um, _ = LandSuiteRunner(code, code, 'main', workers=1).run_suite(code / 'tests', selection=plan_um, added={}, timings_path=None)
	tc.assertEqual((True, 2), (ok_um, res_um['module_cache_hits']))
	_assert_wrv_cov_scoping(tc, code, WorktreeRebaseVerifier)
# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
# @used-by :func:`_assert_f8_f9_unmapped_guards()`
def _assert_wrv_cov_scoping(tc: unittest.TestCase, code: Path, wrv_cls) -> None:
	seen_mods: list[list[str] | None] = []
	wrv, added = (wrv_cls(code, code, 'main', 'main', run_tests=True, workers=1), {'scripts/a.py': [{'end_line': 2, 'name': 'fa', 'start_line': 1}]})
	with patch('agent_tools.parallel_runner.run_parallel_tests', side_effect=lambda _d, **kw: (seen_mods.append(kw.get('modules')) or {'ok': True, 'total_tests': 1})):
		with patch.object(wrv_cls, '_WorktreeRebaseVerifier__select_preflight_tests', return_value=([], True, True)):
			wrv._WorktreeRebaseVerifier__run_added_cov_suite(code / 'tests', added, None, modules=['test_a.py'])
		with patch.object(wrv_cls, '_WorktreeRebaseVerifier__select_preflight_tests', return_value=([code / 'tests/test_b.py'], True, False)), patch.object(DiffCoverageHook, 'should_run_preflight', return_value=False):
			wrv._WorktreeRebaseVerifier__run_added_cov_suite(code / 'tests', added, None, modules=['test_a.py'])
		with patch.object(wrv_cls, '_WorktreeRebaseVerifier__select_preflight_tests', return_value=([], False, False)):
			wrv._WorktreeRebaseVerifier__run_added_cov_suite(code / 'tests', added, None, modules=['test_a.py'])
	tc.assertEqual([['test_a.py'], ['test_a.py', 'test_b.py'], None], seen_mods)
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
		with tempfile.TemporaryDirectory() as td:
			meta, code = _init_meta_and_code(Path(td).resolve())
			dp = _ImpactIdx.default_path(code)
			self.assertEqual((('\ua616', 'data', 'test-impact', 'test-impact-index.json'), False), (dp.parts[-4:], dp.parent.exists()))
			with patch.object(WorktreeExcludeManager, 'ensure', autospec=True, wraps=WorktreeExcludeManager.ensure) as ens_spy:
				_ImpactIdx.save(dp, {'anchor_commit_sha': 'a' * 40, 'aspect_to_tests': {'sym:scripts/a.py::f': ['tests/test_a.py::TA::test_1']}, 'config_hashes': {}, 'schema_version': _ImpactIdx.SCHEMA_VERSION, 'selective_commits_since_anchor': 0, 'symbol_hashes': {}, 'updated_at': '2026-12-24T00:00:00+00:00'})
				self.assertEqual((1, 1, 2, 1), (ens_spy.call_count, _ImpactIdx.increment_selective_commits(dp), _ImpactIdx.increment_selective_commits(dp), ens_spy.call_count))
			self.assertTrue(Phase1VerificationCache(code).store('b' * 64, 1, {'ok': True, 'total_tests': 3}) and dp.is_file() and (None is not _ImpactIdx.load(dp)))
			exclude_lines = (meta / '.git/info/exclude').read_text(encoding='utf-8').splitlines()
			self.assertTrue(('/\ua616/data/test-impact/' in exclude_lines) and ('/\ua616/data/' not in exclude_lines))
			self.assertEqual((0, 1), (_git_proc(meta, 'check-ignore', '-q', '\ua616/data/test-impact/test-impact-index.json', check=False).returncode, _git_proc(meta, 'check-ignore', '-q', '\ua616/data/telemetry/turn-metrics.jsonl', check=False).returncode))
	# @used-by :mod:`unittest`
	def test_02_module_interned_range_packed_v2_compression_and_v1_backward_compatibility(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			nodes = [f'tests/test_mod_{m:02d}.py::LongSuiteClassName::test_long_case_{fn:02d}' for m in range(10) for fn in range(6)] + ['tests/live/test_live_01.py::LiveCls::test_01', 'tests/live/test_live_01.py::LiveCls::test_02']
			idx_p = base / 'test-impact' / 'test-impact-index.json'
			_ImpactIdx.save(idx_p, {'anchor_commit_sha': 'c' * 40, 'aspect_to_tests': {f'sym:scripts/Df/Harness/Mod{i:02d}.py::method_{i:02d}': list(nodes) for i in range(40)}, 'config_hashes': {}, 'schema_version': 1, 'selective_commits_since_anchor': 0, 'symbol_hashes': {}, 'updated_at': '2026-12-24T00:00:00+00:00'})
			raw_bytes = idx_p.read_bytes()
			raw_disk = json.loads(raw_bytes.decode('utf-8'))
			self.assertEqual((True, 2, 11, '0-10'), (len(raw_bytes) < 6000, raw_disk['schema_version'], len(raw_disk['modules']), raw_disk['aspect_to_tests']['sym:scripts/Df/Harness/Mod00.py::method_00']))
			self.assertEqual({f'tests/test_mod_{m:02d}.py' for m in range(10)} | {'tests/live/test_live_01.py'}, _ImpactIdx.tests_for_aspects(_ImpactIdx.load(idx_p), {'sym:scripts/Df/Harness/Mod00.py::method_00'}))
			data_root = base / 'mig_data'
			(data_root / 'land-cache').mkdir(parents=True)
			legacy_lc = data_root / 'land-cache' / 'test-impact-index.json'
			legacy_lc.write_text(json.dumps({'anchor_commit_sha': 'd' * 40, 'aspect_to_tests': {'sym:scripts/x.py::g': ['tests/test_x.py::TX::test_1']}, 'config_hashes': {}, 'schema_version': 1, 'selective_commits_since_anchor': 2, 'symbol_hashes': {}, 'updated_at': '2026-12-23T00:00:00+00:00'}), encoding='utf-8')
			migrated_p = data_root / 'test-impact' / 'test-impact-index.json'
			mig_loaded = _ImpactIdx.load(migrated_p)
			self.assertEqual((2, True, False, {'tests/test_x.py'}), (mig_loaded['schema_version'], migrated_p.is_file(), legacy_lc.exists(), _ImpactIdx.tests_for_aspects(mig_loaded, {'sym:scripts/x.py::g'})))
	# @used-by :mod:`unittest`
	def test_03_global_ignore_syncer_ignores_ephemeral_caches_without_masking_durable_data(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo, gignore = (base / 'meta', base / 'global.ignore')
			repo.mkdir()
			_git_proc(repo, 'init', '-b', 'main')
			self.assertTrue(GlobalIgnoreSyncer(check=False, ignore_path=gignore).sync()['valid'])
			_git_proc(repo, 'config', 'core.excludesFile', gignore.as_posix())
			for rel in ('\ua616/data/test-impact/test-impact-index.json', '\ua616/data/land-cache/entry.json', '\ua616/data/land-attempts/land-attempts.jsonl', '\ua616/data/runtime-snapshots/active.json', '\ua616/data/test-worker-slots/slot-0.json', '\ua616/data/test-impact-index.json', '\ua616/data/.test-impact-staged-1234.json', '\ua616/data/turns/.atomic-1234', '\ua616/data/turns/tk-recovery/index.json', '\ua616/data/turns/tk-trace-index.json', '\ua616/data/turns/tk-trace-index.journal.jsonl', '\ua616/data/turns/tk.tmp', '\ua616/data/arch-reviews/backups/b.json', '\ua616/data/arch-reviews/blobs/x.txt', '\ua616/data/arch-reviews/packages/pkg.json', '\ua616/data/arch-reviews/worktree-edits/e.json'):
				self.assertEqual(0, _git_proc(repo, 'check-ignore', '-q', rel, check=False).returncode, rel)
			for rel in ('\ua616/data/telemetry/digest.json', '\ua616/data/turns/731f87cc895edae353cc2855175772fe02ff0d46.json', '\ua616/data/arch-reviews/index.json', '\ua616/data/arch-reviews/pivots/piv.json', '\ua616/data/arch-reviews/verdicts/rev-1.json'):
				self.assertEqual(1, _git_proc(repo, 'check-ignore', '-q', rel, check=False).returncode, rel)
	# @used-by :mod:`unittest`
	def test_04_cold_start_default_path_staging_and_automatic_drift_anchor_refresh(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			meta, code = _init_meta_and_code(Path(td).resolve())
			for d in (code / 'scripts', code / 'tests'):
				d.mkdir()
			(code / 'scripts/m.py').write_text('def f() -> int:\n\treturn 1\n', encoding='utf-8')
			(code / 'tests/test_m.py').write_text('import unittest\nclass TM(unittest.TestCase):\n\tdef test_m(self) -> None:\n\t\tself.assertTrue(True)\n', encoding='utf-8')
			_git_proc(code, 'add', '.')
			_git_proc(code, 'commit', '--no-verify', '-m', 'init')
			wt = meta / '\ua616/data/worktrees/wt-1'
			_git_proc(code, 'worktree', 'add', '-b', 'task/wt-1', str(wt), 'main')
			(wt / 'scripts/m.py').write_text('def f() -> int:\n\treturn 2\n', encoding='utf-8')
			_git_proc(wt, 'add', 'scripts/m.py')
			_git_proc(wt, 'commit', '--no-verify', '-m', 'edit')
			dp, runner = (_ImpactIdx.default_path(code), LandSuiteRunner(code, wt, 'main', workers=1, record_impact=False))
			sel_missing = runner.select_plan()
			self.assertEqual((False, 'missing_or_invalid_index'), (dp.parent.exists(), sel_missing.fallback_reason))
			# @used-by :meth:`TestImpactIndexIsolationAndPackingTests.test_04_cold_start_default_path_staging_and_automatic_drift_anchor_refresh()`
			def _fake_anchor(env: dict[str, str] | None):
				(Path(env['HARNESS_IMPACT_DIR']) / 's1.json').write_text(json.dumps({'sym:scripts/m.py::f': ['tests/test_m.py']}), encoding='utf-8')
				return (True, 1, {'ok': True, 'total_tests': 1}, {'checked_functions': 0, 'uncovered': [], 'valid': True})
			ok, _runs, res, _cov = runner.run_suite(wt / 'tests', selection=sel_missing, added={}, timings_path=None, anchor_fn=_fake_anchor)
			head_sha = _git_proc(wt, 'rev-parse', 'HEAD').stdout.strip()
			self.assertEqual((True, True, True, 0), (ok, LandSuiteRunner.finalize_landed_impact_index(code, {'head': head_sha, 'landed': True, 'test_result': res}), dp.is_file(), _git_proc(meta, 'check-ignore', '-q', '\ua616/data/test-impact/test-impact-index.json', check=False).returncode))
			batch_fresh = LandSuiteRunner(code, wt, 'main', workers=1, force_full_anchor=True, record_impact=False)
			ok_f, _, res_f, _ = batch_fresh.run_suite(wt / 'tests', selection=batch_fresh.select_plan(), added={}, timings_path=None, anchor_fn=lambda env: (self.assertIsNone(env) or (True, 1, {'ok': True, 'total_tests': 1}, {'checked_functions': 0, 'uncovered': [], 'valid': True})))
			self.assertTrue(ok_f and ('staged_impact_index' not in res_f))
			# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
			_assert_drift_incremental_refresh(self, code, wt, dp, batch_fresh, runner, head_sha)
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# @used-by :mod:`unittest`
	def test_05_module_subgraph_cache_skips_unchanged_in_full_anchor_and_invalidates_precisely(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			meta, code = _init_meta_and_code(Path(td).resolve())
			mods = _seed_cache_workspace(code)
			_ImpactIdx.save(_ImpactIdx.default_path(code), {'anchor_commit_sha': 'a' * 40, 'aspect_to_tests': {'sym:scripts/a.py::fa': ['tests/test_a.py'], 'sym:scripts/b.py::fb': ['tests/test_b.py'], 'sym:scripts/pkg/__init__.py::pkg_tag': ['tests/test_other.py'], 'sym:scripts/pkg/c.py::fc': ['tests/test_b.py']}, 'config_hashes': {}, 'schema_version': 2, 'selective_commits_since_anchor': 0, 'symbol_hashes': {}, 'updated_at': '2026-12-25T00:00:00+00:00'})
			cp = ModuleSubgraphCache.default_path(code)
			unc1, keys1, hits1 = ModuleSubgraphCache.partition_modules(code, code / 'tests', mods, cache_path=cp)
			self.assertEqual((3, 0, False), (len(unc1), hits1, 'test_unindexed' in keys1))
			ModuleSubgraphCache.record_passed(cp, ('test_a', 'test_b', 'test_unindexed'), keys1)
			self.assertEqual((0, ([code / 'tests/test_unindexed.py'], 2)), (_git_proc(meta, 'check-ignore', '-q', '\ua616/data/test-impact/module-verify-cache.json', check=False).returncode, ModuleSubgraphCache.partition_modules(code, code / 'tests', mods, cache_path=cp)[::2]))
			(code / 'scripts/pkg/__init__.py').write_text('PKG_V = 2\ndef pkg_tag() -> int:\n\treturn PKG_V\n', encoding='utf-8')
			self.assertEqual(([code / 'tests/test_b.py', code / 'tests/test_unindexed.py'], 1), ModuleSubgraphCache.partition_modules(code, code / 'tests', mods, cache_path=cp)[::2])
			(code / 'tests/test_unindexed.py').unlink()
			(code / 'scripts/pkg/__init__.py').write_text('PKG_V = 1\ndef pkg_tag() -> int:\n\treturn PKG_V\n', encoding='utf-8')
			ModuleSubgraphCache.record_passed(cp, ('test_a', 'test_b'), keys1)
			lsr = LandSuiteRunner(code, code, 'main', workers=1, force_full_anchor=True)
			ok_l, runs_l, res_l, _ = lsr.run_suite(code / 'tests', selection=lsr.select_plan(), added={}, timings_path=None)
			ok_u, _, res_u, _ = LandSuiteRunner(code, code, 'main', workers=1, force_full_anchor=True, no_module_cache=True).run_suite(code / 'tests', selection=lsr.select_plan(), added={}, timings_path=meta / '\ua616/data/test-timings.json', anchor_fn=lambda _e, _m=None: (True, 1, {'module_durations': {'test_a': 0.05}, 'ok': True, 'total_tests': 2}, {'checked_functions': 0, 'uncovered': [], 'valid': True}))
			self.assertEqual((True, 1, 2, 3, True, 0), (ok_l, runs_l, res_l['module_cache_hits'], res_l['total_tests'], ok_u, res_u['module_cache_hits']))
			fake_u = lambda base, ms, **_kw: [{'elapsed': 0.01, 'module': m.relative_to(base).as_posix(), 'output': '', 'returncode': 0, 'skipped': 0, 'status': 'passed', 'tests': 1} for m in ms]
			with patch('Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.record'), patch.object(SuiteRunner, '_SuiteRunner__run_unittest_suite', side_effect=fake_u):
				sr_hit, sr_cold = (SuiteRunner(code / 'tests', workers=1, runner='unittest').run(), SuiteRunner(code / 'tests', workers=1, runner='unittest', no_module_cache=True).run())
			self.assertEqual((True, 2, 3, 0), (sr_hit['ok'], sr_hit['module_cache_hits'], sr_hit['total_tests'], sr_cold['module_cache_hits']))
			_assert_f8_f9_cache_guards(self, meta, code, cp)
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# @used-by :mod:`unittest`
	def test_06_test_duration_ratchet_enforces_budgets_confirms_single_worker_and_honors_ratchet_ok(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			meta, code = (base / 'meta', base / 'code')
			tdir = code / 'tests'
			(meta / '\ua616/data/turns').mkdir(parents=True)
			(tdir / 'integration').mkdir(parents=True)
			for rel in ('test_base.py', 'test_new_slow.py', 'integration/test_int_ok.py'):
				(tdir / rel).write_text('import unittest\n', encoding='utf-8')
			tp = meta / '\ua616/data/test-timings.json'
			for val, allow, exp in ((2.5, False, 2.5), (4.2, False, 2.5), (2.0, False, 2.0), (2.2, True, 2.2), (2.0, True, 2.0)):
				ParallelRunner.save_timings_map(tp, {'test_base': val}, allow_increase=allow)
				self.assertEqual(exp, ParallelRunner.load_timings(tp)['test_base'])
			base_map, obs_new, added_rels = ({'test_base': 2.0, 'test_new_slow': 5.0}, {'test_base': 2.6, 'test_int_ok': 6.5, 'test_new_slow': 2.1}, ('tests/integration/test_int_ok.py', 'tests/test_new_slow.py'))
			# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
			ok_jit, viol_jit, _, _ = _DurRatchet.evaluate(code, tdir, obs_new, baseline=base_map, added_test_rels=added_rels, project_root=meta, confirm_fn=lambda _p: 0.9, ratify_timings_path=tp)
			self.assertEqual((True, [], 2.0), (ok_jit, viol_jit, ParallelRunner.load_timings(tp)['test_base']))
			self.assertEqual((True, []), _DurRatchet.evaluate(code, tdir, {'test_base': 1.9, 'test_untouched': 4.5}, baseline={'test_base': 2.0, 'test_untouched': 1.0}, project_root=meta, scoped_stems=frozenset({'test_base'}))[:2])
			self.assertEqual((True, []), _DurRatchet.evaluate(code, tdir, {'test_a': 14.8, 'test_b': 14.8, 'test_new_ok': 1.4}, baseline={'test_a': 10.0, 'test_b': 10.0}, added_test_rels=('tests/test_new_ok.py',), project_root=meta, scoped_stems=frozenset({'test_new_ok'}))[:2])
			ok_sum, viol_sum, _, _ = _DurRatchet.evaluate(code, tdir, {'test_base': 18.0, 'test_untouched': 18.0}, baseline={'test_base': 10.0, 'test_untouched': 10.0}, project_root=meta, scoped_stems=frozenset())
			self.assertTrue((not ok_sum) and any(('worker_seconds_total' in v for v in viol_sum)))
			with patch.object(ParallelRunner, 'run', return_value={'module_durations': {'test_new_slow': 1.95}, 'ok': True}):
				ok_fail, viol_fail, _, _ = _DurRatchet.evaluate(code, tdir, obs_new, baseline=base_map, added_test_rels=added_rels, project_root=meta)
			self.assertTrue((not ok_fail) and any(('DURATION-RATCHET' in v and 'test_new_slow' in v for v in viol_fail)))
			obs_reg, base_pair = ({'test_base': 3.4, 'test_fast': 0.2}, {'test_base': 2.0, 'test_fast': 4.0})
			ParallelRunner.save_timings_map(tp, base_pair, allow_increase=True)
			ok_reg, _, tel_reg, _ = _DurRatchet.evaluate(code, tdir, obs_reg, baseline=base_pair, project_root=meta, confirm_fn=lambda _p: 3.3, ratify_timings_path=tp)
			self.assertEqual((False, -2.4, 2.0), (ok_reg, tel_reg['worker_seconds_delta'], ParallelRunner.load_timings(tp)['test_base']))
			# 2026-12-25 "Reject wildcard RATCHET-OK targets and closed-turn receipts in RatchetGuard": https://github.com/dmitry-ai/harness/issues/926
			(meta / '\ua616/data/turns/tk.json').write_text('{"status": "open"}', encoding='utf-8')
			(meta / '\ua616/data/turns/tk-ratchet-ok.json').write_text(json.dumps({'approvals': [{'file': 'tests/test_base.py', 'reason': 'Approved structural expansion adding end-to-end verification matrix per #910.'}]}), encoding='utf-8')
			ok_app, viol_app, _, _ = _DurRatchet.evaluate(code, tdir, obs_reg, baseline=base_pair, project_root=meta, confirm_fn=lambda _p: 3.3, ratify_timings_path=tp)
			self.assertEqual((True, [], 3.4), (ok_app, viol_app, ParallelRunner.load_timings(tp)['test_base']))
			four_base = {f'test_m{i}': 5.0 for i in range(4)}
			ParallelRunner.save_timings_map(tp, four_base, allow_increase=True)
			_DurRatchet.evaluate(code, tdir, {f'test_m{i}': 1.5 for i in range(4)}, baseline=four_base, project_root=meta, ratify_timings_path=tp, workers=1)
			self.assertEqual(5.0, ParallelRunner.load_timings(tp)['test_m0'])
			_DurRatchet.evaluate(code, tdir, {f'test_m{i}': 1.5 for i in range(4)}, baseline=four_base, project_root=meta, ratify_timings_path=tp, workers=4)
			self.assertEqual(1.5, ParallelRunner.load_timings(tp)['test_m0'])
if '__main__' == __name__:
	unittest.main()
