# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement PEP 669 dynamic test impact recording and atomic index persistence": https://github.com/dmitry-ai/harness/issues/864
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import importlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
class W2ImpactRecorderAndIndexTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_ast_symbol_hasher_ignores_comments_and_xref_tags_while_detecting_body_and_module_changes(self) -> None:
		from Df.Harness.Tdd.AstSymbolHasher import AstSymbolHasher
		src_a = '# header\nCONST = 1\nclass Box:\n\t# @used-by :mod:`a`\n\tdef alpha(self) -> int:\n\t\treturn CONST + 1\n\tdef beta(self) -> int:\n\t\treturn 2\n'
		src_comments = '# changed comment\nCONST = 1\nclass Box:\n\t# @used-by :mod:`b`\n\t# 2026-12-23 issue comment\n\tdef alpha(self) -> int:\n\t\treturn CONST + 1\n\tdef beta(self) -> int:\n\t\treturn 2\n'
		src_body = '# header\nCONST = 1\nclass Box:\n\tdef alpha(self) -> int:\n\t\treturn CONST + 99\n\tdef beta(self) -> int:\n\t\treturn 2\n'
		src_const = '# header\nCONST = 2\nclass Box:\n\tdef alpha(self) -> int:\n\t\treturn CONST + 1\n\tdef beta(self) -> int:\n\t\treturn 2\n'
		rel = 'scripts/Df/Demo/Box.py'
		h_a, h_c = (AstSymbolHasher.hash_source(src_a, rel), AstSymbolHasher.hash_source(src_comments, rel))
		h_b, h_k = (AstSymbolHasher.hash_source(src_body, rel), AstSymbolHasher.hash_source(src_const, rel))
		self.assertEqual(h_a, h_c)
		self.assertEqual(set(), AstSymbolHasher.diff_symbol_maps(h_a, h_c))
		self.assertEqual({f'{rel}::Box.alpha'}, AstSymbolHasher.diff_symbol_maps(h_a, h_b))
		self.assertEqual({f'{rel}::<module>'}, AstSymbolHasher.diff_symbol_maps(h_a, h_k))
		self.assertEqual({}, AstSymbolHasher.hash_source('def broken(:\n', rel))
		self.assertEqual(64, len(AstSymbolHasher.hash_config_bytes(b'{"a":1}')))
		with tempfile.TemporaryDirectory() as td:
			fp = Path(td).resolve() / 'Box.py'
			fp.write_text(src_a, encoding='utf-8')
			self.assertEqual(h_a, AstSymbolHasher.hash_file(fp, rel))
		prop_a = 'class P:\n\t@property\n\tdef val(self) -> int:\n\t\treturn 1\n\t@val.setter\n\tdef val(self, v: int) -> None:\n\t\tself._v = v\n'
		prop_b = 'class P:\n\t@property\n\tdef val(self) -> int:\n\t\treturn 2\n\t@val.setter\n\tdef val(self, v: int) -> None:\n\t\tself._v = v\n'
		self.assertEqual({f'{rel}::P.val'}, AstSymbolHasher.diff_symbol_maps(AstSymbolHasher.hash_source(prop_a, rel), AstSymbolHasher.hash_source(prop_b, rel)))
	# @used-by :mod:`unittest`
	def test_02_test_impact_index_atomic_save_load_merge_shards_and_selective_counter(self) -> None:
		from Df.Harness.Tdd.TestImpactIndex import TestImpactIndex
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			repo = root / 'repo'
			(repo / 'scripts/Df/Demo').mkdir(parents=True)
			(repo / 'scripts/Df/Demo/Mod.py').write_text('def f() -> int:\n\treturn 1\n', encoding='utf-8')
			(repo / 'runtime.json').write_text('{"ok": true}\n', encoding='utf-8')
			shards = root / 'shards'
			shards.mkdir()
			(shards / 'w1.json').write_text(json.dumps({'sym:scripts/Df/Demo/Mod.py::f': ['tests/test_a.py::test_1']}), encoding='utf-8')
			(shards / 'w2.json').write_text(json.dumps({'cfg:runtime.json': ['tests/test_b.py::test_2'], 'sym:scripts/Df/Demo/Mod.py::f': ['tests/test_c.py::test_3']}), encoding='utf-8')
			# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
			merged = TestImpactIndex.merge_shards(shards, repo_root=repo, anchor_commit_sha='a' * 40)
			self.assertEqual((2, 'a' * 40, 0), (merged['schema_version'], merged['anchor_commit_sha'], merged['selective_commits_since_anchor']))
			self.assertIn('scripts/Df/Demo/Mod.py::f', merged['symbol_hashes'])
			self.assertIn('runtime.json', merged['config_hashes'])
			idx_path = TestImpactIndex.default_path(root)
			TestImpactIndex.save(idx_path, merged)
			loaded = TestImpactIndex.load(idx_path)
			self.assertIsNotNone(loaded)
			self.assertEqual({'tests/test_a.py', 'tests/test_c.py'}, TestImpactIndex.tests_for_aspects(loaded, {'sym:scripts/Df/Demo/Mod.py::f'}))
			self.assertEqual(1, TestImpactIndex.increment_selective_commits(idx_path))
			self.assertEqual(2, TestImpactIndex.increment_selective_commits(idx_path))
			idx_path.write_text('{bad json', encoding='utf-8')
			self.assertIsNone(TestImpactIndex.load(idx_path))
	# @used-by :meth:`W2ImpactRecorderAndIndexTests.test_03_test_impact_recorder_records_in_process_symbols_config_reads_and_free_tool_id()`
	@staticmethod
	def _setup_calc_repo(repo: Path) -> Path:
		for d in ('scripts/demo_pkg', 'rules', 'shards'):
			(repo / d).mkdir(parents=True)
		(repo / 'scripts/demo_pkg/calc.py').write_text('class Gate:\n\tFN = staticmethod(lambda x: x + 1)\ndef add(a: int, b: int) -> int:\n\tdef _inner() -> int:\n\t\treturn a + b\n\treturn _inner()\ndef mul(a: int, b: int) -> int:\n\treturn a * b\n', encoding='utf-8')
		rule_file = repo / 'rules/00-scope.md'
		rule_file.write_text('# Scope\n', encoding='utf-8')
		(repo / 'runtime.json').write_text('{}\n', encoding='utf-8')
		return rule_file
	# @used-by :meth:`W2ImpactRecorderAndIndexTests.test_03_test_impact_recorder_records_in_process_symbols_config_reads_and_free_tool_id()`
	@staticmethod
	def _touch_rel_configs_across_chdir(repo: Path, rule_file: Path) -> None:
		old_cwd = os.getcwd()
		try:
			_ = rule_file.read_text(encoding='utf-8')
			os.chdir(repo / 'shards')
			(repo / 'shards/runtime.json').write_text('{}\n', encoding='utf-8')
			_ = Path('runtime.json').read_text(encoding='utf-8')
			os.chdir(repo)
			_ = Path('runtime.json').read_text(encoding='utf-8')
		finally:
			os.chdir(old_cwd)
	# @used-by :mod:`unittest`
	def test_03_test_impact_recorder_records_in_process_symbols_config_reads_and_free_tool_id(self) -> None:
		from Df.Harness.Tdd.TestImpactRecorder import TestImpactRecorder
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			rule_file = self._setup_calc_repo(repo)
			mon = getattr(sys, 'monitoring', None)
			busy_tid = 2 if None is not mon and None is mon.get_tool(2) else None
			if None is not busy_tid:
				mon.use_tool_id(busy_tid, 'test_busy_cov')
			sys.path.insert(0, str(repo / 'scripts'))
			try:
				calc = importlib.import_module('demo_pkg.calc')
				rec = TestImpactRecorder(repo_root=repo, shards_dir=repo / 'shards')
				rec.start()
				try:
					self.assertNotEqual(2, rec.tool_id)
					rec.begin_test('tests/test_calc.py::test_add')
					self.assertEqual(5, calc.add(2, 3))
					self._touch_rel_configs_across_chdir(repo, rule_file)
					rec.end_test()
					rec.begin_test('tests/test_calc_b.py::test_both')
					self.assertEqual((5, 6, 10), (calc.add(2, 3), calc.mul(2, 3), calc.Gate.FN(9)))
					rec.end_test()
				finally:
					shard = rec.stop_and_flush()
			finally:
				sys.path.remove(str(repo / 'scripts'))
				sys.modules.pop('demo_pkg.calc', None)
				sys.modules.pop('demo_pkg', None)
				if None is not busy_tid:
					mon.free_tool_id(busy_tid)
			data = json.loads(shard.read_text(encoding='utf-8'))
			# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
			self.assertEqual(['tests/test_calc.py', 'tests/test_calc_b.py'], data.get('sym:scripts/demo_pkg/calc.py::add'))
			self.assertFalse(any(('.<locals>.' in k for k in data)), data)
			self.assertEqual(['tests/test_calc_b.py'], data.get('sym:scripts/demo_pkg/calc.py::mul'))
			self.assertEqual(['tests/test_calc_b.py'], data.get('sym:scripts/demo_pkg/calc.py::<module>'))
			self.assertFalse(any(('<lambda>' in k for k in data)), data)
			self.assertEqual(['tests/test_calc.py'], data.get('cfg:rules/00-scope.md'))
			self.assertEqual(['tests/test_calc.py'], data.get('cfg:runtime.json'))
	# @used-by :mod:`unittest`
	def test_04_test_impact_recorder_subprocess_sitecustomize_and_conftest_xdist_worker(self) -> None:
		from Df.Harness.Tdd.TestImpactRecorder import TestImpactRecorder
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo, prev_site, sentinel = (base / 'repo', base / 'prev_site', base / 'prev_ran.txt')
			(repo / 'scripts/sub_pkg').mkdir(parents=True)
			prev_site.mkdir()
			(repo / 'scripts/sub_pkg/worker.py').write_text('def ping() -> str:\n\treturn "pong"\n', encoding='utf-8')
			(prev_site / 'sitecustomize.py').write_text(f"from pathlib import Path\nPath({str(sentinel)!r}).write_text('ok', encoding='utf-8')\n", encoding='utf-8')
			overlay, shards_dir = TestImpactRecorder.prepare_env_overlay(repo, base / 'work', base_pythonpath=f"{prev_site}{os.pathsep}{repo / 'scripts'}{os.pathsep}{SCRIPTS}")
			env = {**os.environ, **overlay, 'HARNESS_IMPACT_NODEID': 'tests/test_cli.py::test_subproc'}
			proc = subprocess.run([sys.executable, '-c', 'import sub_pkg.worker; print(sub_pkg.worker.ping())'], cwd=str(repo), stdin=subprocess.DEVNULL, capture_output=True, text=True, env=env, timeout=20)
			self.assertEqual((0, 'pong'), (proc.returncode, proc.stdout.strip()), proc.stderr)
			self.assertTrue(sentinel.is_file())
			shard_files = list(shards_dir.glob('*.json'))
			self.assertEqual(1, len(shard_files))
			# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
			self.assertIn('tests/test_cli.py', json.loads(shard_files[0].read_text(encoding='utf-8')).get('sym:scripts/sub_pkg/worker.py::ping', []))
			registered: list[tuple[object, str]] = []
			pm = SimpleNamespace(hasplugin=lambda n: False, register=lambda obj, name: registered.append((obj, name)))
			cfg = SimpleNamespace(pluginmanager=pm, workerinput={'workerid': 'gw0'})
			import conftest
			with patch.dict(os.environ, {'HARNESS_IMPACT_DIR': str(shards_dir), 'HARNESS_IMPACT_NODEID': '', 'HARNESS_IMPACT_REPO': str(repo), 'HARNESS_RECORD_IMPACT': '1'}, clear=False):
				conftest.pytest_configure(cfg)
			self.assertTrue(any(('df_harness_impact_plugin' == name for _, name in registered)), registered)
			self.assertFalse(any(('df_harness_receipt_plugin' == name for _, name in registered)), registered)
			plug = next((obj for obj, name in registered if 'df_harness_impact_plugin' == name))
			plug.pytest_runtest_setup(SimpleNamespace(nodeid='tests/test_plug.py::test_1'))
			plug.pytest_runtest_teardown(SimpleNamespace(nodeid='tests/test_plug.py::test_1'), None)
			plug.pytest_sessionfinish(SimpleNamespace(), 0)
			child_reg: list[tuple[object, str]] = []
			cfg_child = SimpleNamespace(pluginmanager=SimpleNamespace(hasplugin=lambda n: False, register=lambda obj, name: child_reg.append((obj, name))), workerinput={'workerid': 'gw0'})
			with patch.dict(os.environ, {'HARNESS_RECORD_IMPACT': '1', 'HARNESS_IMPACT_DIR': str(shards_dir), 'HARNESS_IMPACT_NODEID': 'tests/parent.py::test_p'}, clear=False):
				conftest.pytest_configure(cfg_child)
			self.assertEqual([], child_reg)
	# @used-by :mod:`unittest`
	def test_05_parallel_and_suite_runners_guard_save_timings_map_for_partial_node_targets(self) -> None:
		from Df.Harness.TestRunner.ParallelRunner import ParallelRunner
		from Df.Harness.TestRunner.SuiteRunner import SuiteRunner
		self.assertTrue(ParallelRunner.has_partial_node_targets(['tests/test_a.py::TestA::test_1']))
		self.assertFalse(ParallelRunner.has_partial_node_targets(['test_a']))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir = root / 'tests'
			tdir.mkdir()
			(tdir / 'test_fast.py').write_text('import unittest\nclass F(unittest.TestCase):\n\tdef test_1(self):\n\t\tself.assertTrue(True)\n', encoding='utf-8')
			tfile = root / 'timings.json'
			tfile.write_text(json.dumps({'test_fast': 99.5, 'test_keep': 12.0}), encoding='utf-8')
			ParallelRunner.save_timings_map(tfile, {'test_fast': 0.1, 'test_fast::test_1': 0.05, 'test_new': 3.5}, partial_modules={'test_fast'})
			after = ParallelRunner.load_timings(tfile)
			self.assertEqual((99.5, 3.5), (after['test_fast'], after['test_new']))
			self.assertNotIn('test_fast::test_1', after)
			with patch('Df.Harness.TestRunner.ParallelRunner.ParallelRunner.discover_modules', return_value=[tdir / 'test_fast.py']), patch('Df.Harness.TestRunner.PytestWorkstealRunner.PytestWorkstealRunner.run_for_parallel', return_value={'duration_seconds': 0.2, 'exit_code': 0, 'failed_module': None, 'failure_output': '', 'module_durations': {'test_fast': 0.2}, 'ok': True, 'passed_modules': 1, 'runner': 'pytest', 'slowest_modules': [], 'summary': 'OK', 'timed_out': False, 'total_modules': 1, 'total_tests': 1, 'valid': True, 'workers': 1}):
				ParallelRunner(tdir, modules=['test_fast.py::F::test_1'], timings_file=tfile, runner='pytest', emit_receipt=False).run()
			self.assertEqual(99.5, ParallelRunner.load_timings(tfile)['test_fast'])
			with patch('Df.Harness.TestRunner.SuiteRunner.SuiteRunner.discover_modules', return_value=(tdir, [tdir / 'test_fast.py'])), patch('Df.Harness.TestRunner.PytestWorkstealRunner.PytestWorkstealRunner.run_for_suite', return_value={'cancelled_modules': 0, 'elapsed': 0.2, 'exit_code': 0, 'failed_modules': 0, 'failfast': True, 'module_durations': {'test_fast': 0.2}, 'module_timeout': 300.0, 'ok': True, 'passed_modules': 1, 'results': [], 'runner': 'pytest', 'scheduled_order': ['test_fast.py'], 'skipped_tests': 0, 'tests_dir': str(tdir), 'timed_out_modules': 0, 'total_modules': 1, 'total_tests': 1, 'workers': 1}):
				SuiteRunner(tdir, modules=['test_fast.py::F::test_1'], timings_file=tfile, runner='pytest').run()
			self.assertEqual(99.5, ParallelRunner.load_timings(tfile)['test_fast'])
	# @used-by :mod:`unittest`
	def test_06_direct_callback_and_config_predicate_contracts(self) -> None:
		from Df.Harness.Tdd.AstSymbolHasher import AstSymbolHasher
		from Df.Harness.Tdd.TestImpactRecorder import TestImpactRecorder
		self.assertTrue(AstSymbolHasher.is_tracked_config_rel('runtime.json'))
		self.assertTrue(AstSymbolHasher.is_tracked_config_rel('rules/00-scope.md'))
		self.assertFalse(AstSymbolHasher.is_tracked_config_rel('scripts/a.py'))
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / 'scripts').mkdir()
			(repo / 'scripts/a.py').write_text('def f(): pass\n', encoding='utf-8')
			(repo / 'runtime.json').write_text('{}\n', encoding='utf-8')
			rec = TestImpactRecorder(repo_root=repo, shards_dir=repo / 'shards')
			rec.begin_test('tests/test_direct.py::test_cb')
			TestImpactRecorder._ACTIVE_RECORDERS.append(rec)
			try:
				TestImpactRecorder._TestImpactRecorder__audit_dispatch('open', (str(repo / 'runtime.json'),))
				fake_code = SimpleNamespace(co_filename=str(repo / 'scripts/a.py'), co_name='f', co_qualname='Cls.<lambda>')
				rec._TestImpactRecorder__on_py_start(fake_code, 0)
			finally:
				rec.end_test()
				shard = rec.stop_and_flush()
			self.assertIsNotNone(shard)
			data = json.loads(shard.read_text(encoding='utf-8'))
			# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
			self.assertEqual(['tests/test_direct.py'], data.get('cfg:runtime.json'))
			self.assertEqual(['tests/test_direct.py'], data.get('sym:scripts/a.py::<module>'))
	# 2026-12-23 "Prevent recursive sitecustomize chaining in TestImpactRecorder": https://github.com/dmitry-ai/harness/issues/867
	# @used-by :mod:`unittest`
	def test_07_stacked_sitecustomize_overlays_do_not_recurse_infinitely(self) -> None:
		from Df.Harness.Tdd.TestImpactRecorder import TestImpactRecorder
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			repo = root / 'repo'
			(repo / 'scripts').mkdir(parents=True)
			(repo / 'scripts/calc.py').write_text('def add(a: int, b: int) -> int:\n\treturn a + b\n', encoding='utf-8')
			ov1, _sd1 = TestImpactRecorder.prepare_env_overlay(repo, root / 'ov1', base_pythonpath=str(repo / 'scripts'))
			self.assertNotIn(str(SCRIPTS), ov1['PYTHONPATH'])
			ov2, sd2 = TestImpactRecorder.prepare_env_overlay(repo, root / 'ov2', base_pythonpath=ov1['PYTHONPATH'])
			env = {**os.environ, **ov2, 'HARNESS_IMPACT_NODEID': 'tests/test_stack.py::T::test_nested'}
			proc = subprocess.run([sys.executable, '-c', 'import calc; assert 5 == calc.add(2, 3)'], cwd=str(repo), env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=False)
			self.assertEqual(0, proc.returncode, proc.stderr)
			self.assertNotIn('RecursionError', proc.stderr)
			self.assertGreaterEqual(len(list(sd2.glob('*.json'))), 1)
	# 2026-12-23 "Prevent recursive sitecustomize chaining in TestImpactRecorder": https://github.com/dmitry-ai/harness/issues/867
	# @used-by :mod:`unittest`
	def test_08_stacked_overlays_execute_downstream_sitecustomize_once(self) -> None:
		from Df.Harness.Tdd.TestImpactRecorder import TestImpactRecorder
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			repo, cov_site, counter = (root / 'repo', root / 'cov_site', root / 'counter.txt')
			(repo / 'scripts').mkdir(parents=True)
			cov_site.mkdir()
			(repo / 'scripts/calc.py').write_text('def add(a: int, b: int) -> int:\n\treturn a + b\n', encoding='utf-8')
			(cov_site / 'sitecustomize.py').write_text(f"from pathlib import Path\np = Path({str(counter)!r})\nc = int(p.read_text(encoding='utf-8')) if p.is_file() else 0\np.write_text(str(c + 1), encoding='utf-8')\n", encoding='utf-8')
			ov1, _sd1 = TestImpactRecorder.prepare_env_overlay(repo, root / 'ov1', base_pythonpath=f"{cov_site}{os.pathsep}{repo / 'scripts'}")
			ov2, sd2 = TestImpactRecorder.prepare_env_overlay(repo, root / 'ov2', base_pythonpath=ov1['PYTHONPATH'])
			env = {**os.environ, **ov2, 'HARNESS_IMPACT_NODEID': 'tests/test_stack.py::T::test_once'}
			proc = subprocess.run([sys.executable, '-c', 'import calc; assert 5 == calc.add(2, 3)'], cwd=str(repo), env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=False)
			self.assertEqual(0, proc.returncode, proc.stderr)
			self.assertEqual('1', counter.read_text(encoding='utf-8').strip())
			self.assertGreaterEqual(len(list(sd2.glob('*.json'))), 1)
	# 2026-12-23 "Prevent recursive sitecustomize chaining in TestImpactRecorder": https://github.com/dmitry-ai/harness/issues/867
	# @used-by :mod:`unittest`
	def test_09_subprocess_sitecustomize_keeps_sys_modules_free_of_df_agent_tools_ast_and_pathlib(self) -> None:
		from Df.Harness.Tdd.TestImpactRecorder import TestImpactRecorder
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			repo = root / 'repo'
			(repo / 'scripts').mkdir(parents=True)
			(repo / 'scripts/calc.py').write_text('def add(a: int, b: int) -> int:\n\treturn a + b\n', encoding='utf-8')
			(repo / 'runtime.json').write_text('{}\n', encoding='utf-8')
			overlay, shards_dir = TestImpactRecorder.prepare_env_overlay(repo, root / 'ov', base_pythonpath=str(repo / 'scripts'))
			probe = "import calc, sys; assert 5 == calc.add(2, 3); bad = sorted(m for m in sys.modules if m in ('ast', 'pathlib', 'Df', 'agent_tools') or m.startswith(('Df.', 'agent_tools.'))); assert not bad, bad; open('runtime.json', encoding='utf-8').read()"
			env = {**os.environ, **overlay, 'HARNESS_IMPACT_NODEID': 'tests/test_iso.py::T::test_clean'}
			proc = subprocess.run([sys.executable, '-c', probe], cwd=str(repo), env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=False)
			self.assertEqual(0, proc.returncode, proc.stderr)
			shards = list(shards_dir.glob('*.json'))
			self.assertEqual(1, len(shards))
			data = json.loads(shards[0].read_text(encoding='utf-8'))
			# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
			self.assertEqual(['tests/test_iso.py'], data.get('sym:scripts/calc.py::add'))
			self.assertEqual(['tests/test_iso.py'], data.get('cfg:runtime.json'))
	# 2026-12-23 "Prevent recursive sitecustomize chaining in TestImpactRecorder": https://github.com/dmitry-ai/harness/issues/867
	# @used-by :mod:`unittest`
	def test_10_prepare_env_overlay_clears_inherited_harness_impact_nodeid(self) -> None:
		from Df.Harness.Tdd.TestImpactRecorder import TestImpactRecorder
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			overlay, _shards = TestImpactRecorder.prepare_env_overlay(root, root / 'ov')
			self.assertEqual('', overlay.get('HARNESS_IMPACT_NODEID'))
if '__main__' == __name__:
	unittest.main()
