# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement PEP 669 dynamic test impact recording and atomic index persistence": https://github.com/dmitry-ai/harness/issues/864
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Tdd.AstSymbolHasher import AstSymbolHasher
import atexit
import json
import os
import sys
import uuid
# 2026-12-23 "Prevent recursive sitecustomize chaining in TestImpactRecorder": https://github.com/dmitry-ai/harness/issues/867
class TestImpactRecorder:
	SITE_HOOK_CODE = """import atexit, os, sys
_seen = getattr(sys, '_df_sitecustomize_seen', None)
if None is _seen:
	_seen = set()
	sys._df_sitecustomize_seen = _seen
_here = os.path.normcase(os.path.realpath(os.path.dirname(__file__)))
if _here not in _seen:
	_seen.add(_here)
	for _entry in list(sys.path):
		if not _entry:
			continue
		_norm_e = os.path.normcase(os.path.realpath(_entry))
		_cand = os.path.join(_entry, 'sitecustomize.py')
		if os.path.isfile(_cand) and _norm_e not in _seen:
			_seen.add(_norm_e)
			with open(_cand, 'r', encoding='utf-8') as _fh:
				_src = _fh.read()
			exec(compile(_src, _cand, 'exec'), {'__file__': _cand, '__name__': '_chained_sitecustomize'})
	if (not getattr(sys, '_df_impact_site_started', False)) and '1' == os.environ.get('HARNESS_RECORD_IMPACT') and os.environ.get('HARNESS_IMPACT_DIR') and os.environ.get('HARNESS_IMPACT_REPO') and os.environ.get('HARNESS_IMPACT_NODEID'):
		sys._df_impact_site_started = True
		_repo = os.path.realpath(os.environ['HARNESS_IMPACT_REPO'])
		_prefix = os.path.normcase(_repo).rstrip('/\\\\') + os.sep
		_shards = os.path.realpath(os.environ['HARNESS_IMPACT_DIR'])
		# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
		_nodeid = os.environ['HARNESS_IMPACT_NODEID'].strip().split('::', 1)[0].replace('\\\\', '/').lstrip('./')
		_skip_ext = ('.dll', '.pyc', '.pyd', '.so')
		_cfg_files = __CFG_FILES__
		_cfg_prefixes = __CFG_PREFIXES__
		# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
		_sdata_exts = __SCRIPT_DATA_EXTS__
		_srt_pfxs = __SCRIPT_RT_PFXS__
		_pcache, _aspects, _tid = ({}, {}, [None])
		def _rel(raw):
			if not raw or raw.startswith('<'):
				return ''
			key = raw if os.path.isabs(raw) else (os.getcwd() + '\\x00' + raw)
			hit = _pcache.get(key)
			if None is hit:
				hit = ''
				try:
					real = os.path.realpath(raw)
					if os.path.normcase(real).startswith(_prefix):
						hit = os.path.relpath(real, _repo).replace('\\\\', '/')
				except (OSError, ValueError):
					hit = ''
				_pcache[key] = hit
			return hit
		def _on_open(event, args):
			if 'open' == event and _nodeid and args and isinstance(args[0], (str, os.PathLike)):
				raw = os.fspath(args[0])
				if isinstance(raw, str) and (not raw.lower().endswith(_skip_ext)):
					rel = _rel(raw)
					# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
					_scfg = rel.startswith('scripts/') and ('/__pycache__/' not in ('/' + rel + '/')) and (not rel.startswith(_srt_pfxs)) and (os.path.splitext(rel)[1].lower() in _sdata_exts)
					if rel and (rel in _cfg_files or rel.startswith(_cfg_prefixes) or _scfg):
						_aspects.setdefault('cfg:' + rel, set()).add(_nodeid)
		def _on_py_start(code, _offset):
			rel = _rel(code.co_filename)
			if rel and _nodeid and rel.startswith('scripts/'):
				raw_q = '<module>' if '<module>' == code.co_name else str(getattr(code, 'co_qualname', code.co_name))
				head = raw_q.split('.<locals>.', 1)[0]
				qname = '<module>' if '<' in head else head
				_aspects.setdefault('sym:' + rel + '::' + qname, set()).add(_nodeid)
			return sys.monitoring.DISABLE
		sys.addaudithook(_on_open)
		_mon = getattr(sys, 'monitoring', None)
		if None is not _mon:
			for _cand_tid in (2, 3, 4, 5):
				if None is _mon.get_tool(_cand_tid):
					try:
						_mon.use_tool_id(_cand_tid, 'harness_test_impact')
						_tid[0] = _cand_tid
						_mon.register_callback(_cand_tid, _mon.events.PY_START, _on_py_start)
						_mon.set_events(_cand_tid, _mon.events.PY_START)
						break
					except ValueError:
						continue
		def _flush():
			if None is not _mon and None is not _tid[0]:
				_t, _tid[0] = (_tid[0], None)
				try:
					_mon.set_events(_t, 0)
					_mon.register_callback(_t, _mon.events.PY_START, None)
					_mon.free_tool_id(_t)
				except Exception:
					pass
			if _aspects:
				import json, uuid
				os.makedirs(_shards, exist_ok=True)
				dest = os.path.join(_shards, f'impact-{os.getpid()}-{uuid.uuid4().hex[:8]}.json')
				tmp = dest + '.tmp'
				data = json.dumps({k: sorted(v) for k, v in sorted(_aspects.items())}, ensure_ascii=False, sort_keys=True) + '\\n'
				_aspects.clear()
				with open(tmp, 'wb') as fh:
					fh.write(data.encode('utf-8'))
				os.replace(tmp, dest)
		atexit.register(_flush)
"""
	__SELF_REL = 'scripts/Df/Harness/Tdd/TestImpactRecorder.py'
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	__SKIP_OPEN_EXTS = ('.dll', '.pyc', '.pyd', '.so')
	__SKIP_SELF_QUALS = frozenset({'TestImpactRecorder.__audit_dispatch', 'TestImpactRecorder.__normalize_module_id', 'TestImpactRecorder.__normalize_qualname', 'TestImpactRecorder.__on_open', 'TestImpactRecorder.__on_py_start', 'TestImpactRecorder.__rel_repo_path', 'TestImpactRecorder.__release_monitoring', 'TestImpactRecorder.begin_test', 'TestImpactRecorder.end_test', 'TestImpactRecorder.pytest_plugin', 'TestImpactRecorder.stop_and_flush'})
	_ACTIVE_RECORDERS: list[TestImpactRecorder] = []
	_AUDIT_INSTALLED = False
	# @used-by :meth:`TestImpactRecorder.pytest_plugin()`
	# @used-by :meth:`test_suite_timeout_and_impact_guard.SuiteTimeoutAndImpactGuardTests.test_02_test_impact_recorder_avoids_global_restart_events_across_tests()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_03_test_impact_recorder_records_in_process_symbols_config_reads_and_free_tool_id()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_06_direct_callback_and_config_predicate_contracts()`
	def __init__(self, *, repo_root: Path, shards_dir: Path) -> None:
		self.__repo_root = Path(repo_root).resolve()
		self.__repo_prefix = os.path.normcase(os.path.realpath(str(self.__repo_root))).rstrip('/\\') + os.sep
		self.__shards_dir = Path(shards_dir).resolve()
		self.__tool_id: int | None = None
		self.__nodeid = ''
		self.__prev_env_nodeid: str | None = None
		self.__had_env_nodeid = False
		self.__path_cache: dict[str, str] = {}
		self.__aspects: dict[str, set[str]] = {}
		# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
		# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
		self.__last_module_id = ''
		self.__test_codes: dict[int, Any] = {}
	# @used-by :meth:`TestImpactRecorder.start()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_06_direct_callback_and_config_predicate_contracts()`
	@classmethod
	def __audit_dispatch(cls, event: str, args: tuple[Any, ...]) -> None:
		if 'open' == event and cls._ACTIVE_RECORDERS and args and isinstance(args[0], (str, os.PathLike)):
			raw = os.fspath(args[0])
			if isinstance(raw, str):
				for rec in tuple(cls._ACTIVE_RECORDERS):
					rec.__on_open(raw)
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# @used-by :meth:`TestImpactRecorder.__on_open()`
	# @used-by :meth:`TestImpactRecorder.__on_py_start()`
	# @used-by :meth:`TestImpactRecorder.begin_test()`
	@staticmethod
	def __normalize_module_id(raw_nodeid: str | None) -> str:
		return str(raw_nodeid or '').strip().split('::', 1)[0].replace('\\', '/').lstrip('./')
	# @used-by :meth:`TestImpactRecorder.__on_py_start()`
	@staticmethod
	def __normalize_qualname(code: Any) -> str:
		raw = '<module>' if '<module>' == code.co_name else str(getattr(code, 'co_qualname', code.co_name))
		head = raw.split('.<locals>.', 1)[0]
		return '<module>' if '<' in head else head
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# @used-by :meth:`TestImpactRecorder.__audit_dispatch()`
	def __on_open(self, raw_path: str) -> None:
		if not raw_path.lower().endswith(TestImpactRecorder.__SKIP_OPEN_EXTS):
			mod_id = self.__nodeid or TestImpactRecorder.__normalize_module_id(os.environ.get('HARNESS_IMPACT_NODEID'))
			if mod_id:
				rel = self.__rel_repo_path(raw_path)
				if rel and AstSymbolHasher.is_tracked_config_rel(rel):
					self.__aspects.setdefault(f'cfg:{rel}', set()).add(mod_id)
	# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# @used-by :meth:`TestImpactRecorder.start()`
	# @used-by :meth:`test_suite_timeout_and_impact_guard.SuiteTimeoutAndImpactGuardTests.test_02_test_impact_recorder_avoids_global_restart_events_across_tests()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_06_direct_callback_and_config_predicate_contracts()`
	def __on_py_start(self, code: Any, _offset: int) -> object:
		code_id = id(code)
		r: object = None
		if code_id not in self.__test_codes:
			rel = self.__rel_repo_path(code.co_filename)
			if not (rel and rel.startswith('scripts/')):
				r = sys.monitoring.DISABLE
			else:
				mod_id = self.__nodeid or TestImpactRecorder.__normalize_module_id(os.environ.get('HARNESS_IMPACT_NODEID'))
				if mod_id:
					self.__test_codes[code_id] = code
					qname = TestImpactRecorder.__normalize_qualname(code)
					if not (TestImpactRecorder.__SELF_REL == rel and qname in TestImpactRecorder.__SKIP_SELF_QUALS):
						self.__aspects.setdefault(f'sym:{rel}::{qname}', set()).add(mod_id)
		return r
	# @used-by :meth:`TestImpactRecorder.__on_open()`
	# @used-by :meth:`TestImpactRecorder.__on_py_start()`
	def __rel_repo_path(self, raw_path: str) -> str:
		cache_key = raw_path if os.path.isabs(raw_path) else f'{os.getcwd()}\x00{raw_path}'
		cached = self.__path_cache.get(cache_key)
		if None is cached:
			cached = ''
			if raw_path and (not raw_path.startswith('<')):
				try:
					real = os.path.realpath(raw_path)
					if os.path.normcase(real).startswith(self.__repo_prefix):
						cached = Path(real).relative_to(self.__repo_root).as_posix()
				except (OSError, ValueError):
					cached = ''
			self.__path_cache[cache_key] = cached
		return cached
	# @used-by :meth:`TestImpactRecorder.stop_and_flush()`
	def __release_monitoring(self) -> None:
		mon = getattr(sys, 'monitoring', None)
		if None is not mon and None is not self.__tool_id:
			tid, self.__tool_id = (self.__tool_id, None)
			try:
				mon.set_events(tid, 0)
				mon.register_callback(tid, mon.events.PY_START, None)
				mon.free_tool_id(tid)
			except Exception:
				pass
	# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# @used-by :meth:`TestImpactRecorder.pytest_plugin()`
	# @used-by :meth:`test_suite_timeout_and_impact_guard.SuiteTimeoutAndImpactGuardTests.test_02_test_impact_recorder_avoids_global_restart_events_across_tests()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_03_test_impact_recorder_records_in_process_symbols_config_reads_and_free_tool_id()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_06_direct_callback_and_config_predicate_contracts()`
	def begin_test(self, nodeid: str) -> None:
		mod_id = TestImpactRecorder.__normalize_module_id(nodeid)
		if mod_id != self.__last_module_id:
			self.__test_codes.clear()
			self.__last_module_id = mod_id
		self.__had_env_nodeid = 'HARNESS_IMPACT_NODEID' in os.environ
		self.__prev_env_nodeid = os.environ.get('HARNESS_IMPACT_NODEID')
		self.__nodeid = mod_id
		if self.__nodeid:
			os.environ['HARNESS_IMPACT_NODEID'] = self.__nodeid
	# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# @used-by :meth:`TestImpactRecorder.pytest_plugin()`
	# @used-by :meth:`test_suite_timeout_and_impact_guard.SuiteTimeoutAndImpactGuardTests.test_02_test_impact_recorder_avoids_global_restart_events_across_tests()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_03_test_impact_recorder_records_in_process_symbols_config_reads_and_free_tool_id()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_06_direct_callback_and_config_predicate_contracts()`
	def end_test(self) -> None:
		self.__nodeid = ''
		if self.__had_env_nodeid and None is not self.__prev_env_nodeid:
			os.environ['HARNESS_IMPACT_NODEID'] = self.__prev_env_nodeid
		else:
			os.environ.pop('HARNESS_IMPACT_NODEID', None)
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__run_recorded_exec()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_04_test_impact_recorder_subprocess_sitecustomize_and_conftest_xdist_worker()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_07_stacked_sitecustomize_overlays_do_not_recurse_infinitely()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_08_stacked_overlays_execute_downstream_sitecustomize_once()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_09_subprocess_sitecustomize_keeps_sys_modules_free_of_df_agent_tools_ast_and_pathlib()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_10_prepare_env_overlay_clears_inherited_harness_impact_nodeid()`
	@staticmethod
	def prepare_env_overlay(repo_root: Path, work_dir: Path, *, base_pythonpath: str | None=None) -> tuple[dict[str, str], Path]:
		site_dir, shards_dir = (work_dir / 'impact_site', work_dir / 'impact_shards')
		site_dir.mkdir(parents=True, exist_ok=True)
		shards_dir.mkdir(parents=True, exist_ok=True)
		cfg_files = tuple(sorted(getattr(AstSymbolHasher, '_AstSymbolHasher__CONFIG_FILES')))
		cfg_prefixes = tuple(sorted(getattr(AstSymbolHasher, '_AstSymbolHasher__CONFIG_PREFIXES')))
		# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
		s_exts = tuple(sorted(getattr(AstSymbolHasher, '_AstSymbolHasher__SCRIPT_DATA_EXTS')))
		s_rt = tuple(getattr(AstSymbolHasher, '_AstSymbolHasher__SCRIPT_RT_PREFIXES'))
		hook_src = TestImpactRecorder.SITE_HOOK_CODE.replace('__CFG_FILES__', repr(cfg_files)).replace('__CFG_PREFIXES__', repr(cfg_prefixes)).replace('__SCRIPT_DATA_EXTS__', repr(s_exts)).replace('__SCRIPT_RT_PFXS__', repr(s_rt))
		(site_dir / 'sitecustomize.py').write_text(hook_src, encoding='utf-8')
		parts = [str(site_dir)]
		if base_pythonpath:
			parts.extend((p for p in base_pythonpath.split(os.pathsep) if p and p not in parts))
		overlay = {'HARNESS_IMPACT_DIR': str(shards_dir), 'HARNESS_IMPACT_NODEID': '', 'HARNESS_IMPACT_REPO': str(Path(repo_root).resolve()), 'HARNESS_RECORD_IMPACT': '1', 'PYTHONPATH': os.pathsep.join(parts)}
		return (overlay, shards_dir)
	# @used-by :func:`conftest.pytest_configure()`
	@classmethod
	def pytest_plugin(cls, *, repo_root: Path, shards_dir: Path) -> Any:
		rec = cls(repo_root=repo_root, shards_dir=shards_dir)
		rec.start()
		atexit.register(rec.stop_and_flush)
		class _ImpactPlugin:
			# @used-by :meth:`TestImpactRecorder.pytest_plugin()`
			# @used-by pytest
			def pytest_runtest_setup(self, item: Any) -> None:
				rec.begin_test(str(getattr(item, 'nodeid', '') or ''))
			# @used-by :meth:`TestImpactRecorder.pytest_plugin()`
			# @used-by pytest
			def pytest_runtest_teardown(self, item: Any, nextitem: Any) -> None:
				rec.end_test()
			# @used-by :meth:`TestImpactRecorder.pytest_plugin()`
			# @used-by pytest
			def pytest_sessionfinish(self, session: Any, exitstatus: int) -> None:
				rec.stop_and_flush()
		return _ImpactPlugin()
	# @used-by :meth:`TestImpactRecorder.pytest_plugin()`
	# @used-by :meth:`test_suite_timeout_and_impact_guard.SuiteTimeoutAndImpactGuardTests.test_02_test_impact_recorder_avoids_global_restart_events_across_tests()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_03_test_impact_recorder_records_in_process_symbols_config_reads_and_free_tool_id()`
	def start(self) -> None:
		if not TestImpactRecorder._AUDIT_INSTALLED:
			sys.addaudithook(TestImpactRecorder.__audit_dispatch)
			TestImpactRecorder._AUDIT_INSTALLED = True
		if self not in TestImpactRecorder._ACTIVE_RECORDERS:
			TestImpactRecorder._ACTIVE_RECORDERS.append(self)
		mon = getattr(sys, 'monitoring', None)
		if None is not mon and None is self.__tool_id:
			for tid in (2, 3, 4, 5):
				if None is mon.get_tool(tid):
					try:
						mon.use_tool_id(tid, 'harness_test_impact')
						self.__tool_id = tid
						mon.register_callback(tid, mon.events.PY_START, self.__on_py_start)
						mon.set_events(tid, mon.events.PY_START)
						break
					except ValueError:
						continue
	# @used-by :meth:`TestImpactRecorder.pytest_plugin()`
	# @used-by :meth:`test_suite_timeout_and_impact_guard.SuiteTimeoutAndImpactGuardTests.test_02_test_impact_recorder_avoids_global_restart_events_across_tests()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_03_test_impact_recorder_records_in_process_symbols_config_reads_and_free_tool_id()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_06_direct_callback_and_config_predicate_contracts()`
	def stop_and_flush(self) -> Path | None:
		if self in TestImpactRecorder._ACTIVE_RECORDERS:
			TestImpactRecorder._ACTIVE_RECORDERS.remove(self)
		self.__release_monitoring()
		# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
		self.__test_codes.clear()
		self.__last_module_id = ''
		r: Path | None = None
		if self.__aspects:
			self.__shards_dir.mkdir(parents=True, exist_ok=True)
			dest = self.__shards_dir / f'impact-{os.getpid()}-{uuid.uuid4().hex[:8]}.json'
			payload = {k: sorted(v) for k, v in sorted(self.__aspects.items())}
			self.__aspects.clear()
			tmp = dest.with_suffix('.tmp')
			tmp.write_bytes((json.dumps(payload, ensure_ascii=False, sort_keys=True) + '\n').encode('utf-8'))
			os.replace(tmp, dest)
			r = dest
		return r
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_03_test_impact_recorder_records_in_process_symbols_config_reads_and_free_tool_id()`
	@property
	def tool_id(self) -> int | None:
		return self.__tool_id
