# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement PEP 669 dynamic test impact recording and atomic index persistence": https://github.com/dmitry-ai/harness/issues/864
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Tdd.AstSymbolHasher import AstSymbolHasher
from agent_tools.storage import replace_bytes
import atexit
import json
import os
import sys
import uuid
class TestImpactRecorder:
	SITE_HOOK_CODE = """import atexit, importlib.util, os, sys
_here = os.path.normcase(os.path.realpath(os.path.dirname(__file__)))
for _entry in list(sys.path):
	if not _entry:
		continue
	_cand = os.path.join(_entry, 'sitecustomize.py')
	if os.path.isfile(_cand) and os.path.normcase(os.path.realpath(_entry)) != _here:
		_sp = importlib.util.spec_from_file_location('_chained_sitecustomize', _cand)
		if None is not _sp and None is not _sp.loader:
			_mod = importlib.util.module_from_spec(_sp)
			_sp.loader.exec_module(_mod)
		break
if '1' == os.environ.get('HARNESS_RECORD_IMPACT') and os.environ.get('HARNESS_IMPACT_DIR') and os.environ.get('HARNESS_IMPACT_REPO') and os.environ.get('HARNESS_IMPACT_NODEID'):
	try:
		from pathlib import Path
		from Df.Harness.Tdd.TestImpactRecorder import TestImpactRecorder
		_rec = TestImpactRecorder(repo_root=Path(os.environ['HARNESS_IMPACT_REPO']), shards_dir=Path(os.environ['HARNESS_IMPACT_DIR']))
		_rec.start()
		_rec.begin_test(os.environ['HARNESS_IMPACT_NODEID'])
		atexit.register(_rec.stop_and_flush)
	except ImportError:
		pass
"""
	__SELF_REL = 'scripts/Df/Harness/Tdd/TestImpactRecorder.py'
	__SKIP_SELF_QUALS = frozenset({'TestImpactRecorder.__audit_dispatch', 'TestImpactRecorder.__normalize_qualname', 'TestImpactRecorder.__on_open', 'TestImpactRecorder.__on_py_start', 'TestImpactRecorder.__rel_repo_path', 'TestImpactRecorder.__release_monitoring', 'TestImpactRecorder.begin_test', 'TestImpactRecorder.end_test', 'TestImpactRecorder.pytest_plugin', 'TestImpactRecorder.stop_and_flush'})
	_ACTIVE_RECORDERS: list[TestImpactRecorder] = []
	_AUDIT_INSTALLED = False
	# @used-by :meth:`TestImpactRecorder.pytest_plugin()`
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
	# @used-by :meth:`TestImpactRecorder.start()`
	@classmethod
	def __audit_dispatch(cls, event: str, args: tuple[Any, ...]) -> None:
		if 'open' == event and cls._ACTIVE_RECORDERS and args and isinstance(args[0], (str, os.PathLike)):
			raw = os.fspath(args[0])
			if isinstance(raw, str):
				for rec in tuple(cls._ACTIVE_RECORDERS):
					rec.__on_open(raw)
	# @used-by :meth:`TestImpactRecorder.__on_py_start()`
	@staticmethod
	def __normalize_qualname(code: Any) -> str:
		raw = '<module>' if '<module>' == code.co_name else str(getattr(code, 'co_qualname', code.co_name))
		head = raw.split('.<locals>.', 1)[0]
		return '<module>' if '<' in head else head
	# @used-by :meth:`TestImpactRecorder.__audit_dispatch()`
	def __on_open(self, raw_path: str) -> None:
		nodeid = self.__nodeid or os.environ.get('HARNESS_IMPACT_NODEID') or ''
		if nodeid:
			rel = self.__rel_repo_path(raw_path)
			if rel and AstSymbolHasher.is_tracked_config_rel(rel):
				self.__aspects.setdefault(f'cfg:{rel}', set()).add(nodeid)
	# @used-by :meth:`TestImpactRecorder.start()`
	def __on_py_start(self, code: Any, _offset: int) -> object:
		mon = sys.monitoring
		nodeid = self.__nodeid or os.environ.get('HARNESS_IMPACT_NODEID') or ''
		if nodeid:
			rel = self.__rel_repo_path(code.co_filename)
			if rel and rel.startswith('scripts/'):
				qname = TestImpactRecorder.__normalize_qualname(code)
				if not (TestImpactRecorder.__SELF_REL == rel and qname in TestImpactRecorder.__SKIP_SELF_QUALS):
					self.__aspects.setdefault(f'sym:{rel}::{qname}', set()).add(nodeid)
		return mon.DISABLE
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
	# @used-by :meth:`TestImpactRecorder.pytest_plugin()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_03_test_impact_recorder_records_in_process_symbols_config_reads_and_free_tool_id()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_06_direct_callback_and_config_predicate_contracts()`
	def begin_test(self, nodeid: str) -> None:
		self.__had_env_nodeid = 'HARNESS_IMPACT_NODEID' in os.environ
		self.__prev_env_nodeid = os.environ.get('HARNESS_IMPACT_NODEID')
		self.__nodeid = str(nodeid or '').strip()
		if self.__nodeid:
			os.environ['HARNESS_IMPACT_NODEID'] = self.__nodeid
		mon = getattr(sys, 'monitoring', None)
		if None is not mon and None is not self.__tool_id:
			mon.restart_events()
	# @used-by :meth:`TestImpactRecorder.pytest_plugin()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_03_test_impact_recorder_records_in_process_symbols_config_reads_and_free_tool_id()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_06_direct_callback_and_config_predicate_contracts()`
	def end_test(self) -> None:
		self.__nodeid = ''
		if self.__had_env_nodeid and None is not self.__prev_env_nodeid:
			os.environ['HARNESS_IMPACT_NODEID'] = self.__prev_env_nodeid
		else:
			os.environ.pop('HARNESS_IMPACT_NODEID', None)
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__run_tier1_anchor()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_04_test_impact_recorder_subprocess_sitecustomize_and_conftest_xdist_worker()`
	@staticmethod
	def prepare_env_overlay(repo_root: Path, work_dir: Path, *, base_pythonpath: str | None=None) -> tuple[dict[str, str], Path]:
		site_dir, shards_dir = (work_dir / 'impact_site', work_dir / 'impact_shards')
		site_dir.mkdir(parents=True, exist_ok=True)
		shards_dir.mkdir(parents=True, exist_ok=True)
		(site_dir / 'sitecustomize.py').write_text(TestImpactRecorder.SITE_HOOK_CODE, encoding='utf-8')
		scripts_dir = Path(repo_root).resolve() / 'scripts'
		parts = [str(site_dir)]
		if base_pythonpath:
			parts.append(base_pythonpath)
		if scripts_dir.is_dir() and str(scripts_dir) not in (base_pythonpath or ''):
			parts.append(str(scripts_dir))
		overlay = {'HARNESS_IMPACT_DIR': str(shards_dir), 'HARNESS_IMPACT_REPO': str(Path(repo_root).resolve()), 'HARNESS_RECORD_IMPACT': '1', 'PYTHONPATH': os.pathsep.join(parts)}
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
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_03_test_impact_recorder_records_in_process_symbols_config_reads_and_free_tool_id()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_06_direct_callback_and_config_predicate_contracts()`
	def stop_and_flush(self) -> Path | None:
		if self in TestImpactRecorder._ACTIVE_RECORDERS:
			TestImpactRecorder._ACTIVE_RECORDERS.remove(self)
		self.__release_monitoring()
		r: Path | None = None
		if self.__aspects:
			self.__shards_dir.mkdir(parents=True, exist_ok=True)
			dest = self.__shards_dir / f'impact-{os.getpid()}-{uuid.uuid4().hex[:8]}.json'
			payload = {k: sorted(v) for k, v in sorted(self.__aspects.items())}
			self.__aspects.clear()
			replace_bytes(dest, (json.dumps(payload, ensure_ascii=False, sort_keys=True) + '\n').encode('utf-8'))
			r = dest
		return r
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_03_test_impact_recorder_records_in_process_symbols_config_reads_and_free_tool_id()`
	@property
	def tool_id(self) -> int | None:
		return self.__tool_id
