# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Verify.PhpUnitWorktreeBootstrap import PhpUnitWorktreeBootstrap
import math
import os
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
# 2026-12-27
# "Implement PhpUnitDurationGate CLI verifier":
# https://github.com/dmitry-ai/harness/issues/1090
class PhpUnitDurationGate:
	DEFAULT_TIMEOUT = 120.0
	HARD_MAX_TEST_SECONDS = 0.100
	__PHPUNIT_CANDIDATES = ('vendor/phpunit/phpunit/phpunit', 'vendor/bin/phpunit', 'vendor/bin/phpunit.phar')
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :meth:`PhpUnitDurationGate.exec_cli()`
	# @used-by tests/81–100/92.py::T92::t10
	# @used-by tests/81–100/92.py::T92::t12
	# @used-by tests/81–100/92.py::T92::t4
	# @used-by tests/81–100/92.py::T92::t5
	# @used-by tests/81–100/92.py::T92::t6
	# @used-by tests/81–100/92.py::T92::t7
	# @used-by tests/81–100/92.py::T92::t8
	# @used-by tests/81–100/92.py::T92::t9
	def __init__(self, *, opts: dict[str, Any] | None=None, runner_fn: Callable[..., Any] | None=None) -> None:
		self.__opts = dict(opts or {})
		self.__runner = subprocess.run if None is runner_fn else runner_fn
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :meth:`PhpUnitDurationGate.run_target()`
	def __exec_runner(self, cmd: list[str], junit_p: Path, run_cfg: tuple[float, float, dict[str, str]]) -> dict[str, Any]:
		limit, timeout, env_extra = run_cfg
		try:
			# 2026-12-30
			# "Add Composer worktree bootstrap and import pre-warming to PhpUnitDurationGate":
			# https://github.com/dmitry-ai/harness/issues/1421
			kw: dict[str, Any] = {'capture_output': True, 'check': False, 'encoding': 'utf-8', 'errors': 'replace', 'stdin': subprocess.DEVNULL, 'text': True, 'timeout': timeout}
			if env_extra:
				base_env = {k: v for k, v in os.environ.items() if not k.startswith('DF_PHPUNIT_')}
				kw['env'] = {**base_env, **env_extra}
			proc = self.__runner(cmd, **kw)
			r = self.__merge_proc_result(proc, junit_p, cmd, limit)
		except (subprocess.TimeoutExpired, TimeoutError) as exc:
			r = self.__empty_result(limit, [f'PHPUnit timed out after {timeout:.1f}s: {exc}'], exit_code=124, cmd=cmd)
		except OSError as exc:
			r = self.__empty_result(limit, [f'Failed to launch PHPUnit: {exc}'], cmd=cmd)
		return r
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :meth:`PhpUnitDurationGate.exec_cli()`
	# @used-by tests/81–100/92.py::T92::t10
	# @used-by tests/81–100/92.py::T92::t12
	# @used-by tests/81–100/92.py::T92::t4
	# @used-by tests/81–100/92.py::T92::t5
	# @used-by tests/81–100/92.py::T92::t6
	# @used-by tests/81–100/92.py::T92::t7
	# @used-by tests/81–100/92.py::T92::t8
	# @used-by tests/81–100/92.py::T92::t9
	def run_target(self, target: Path | str, *, config_xml: Path | str | None=None, php_exe: str | None=None, timeout: float=DEFAULT_TIMEOUT) -> dict[str, Any]:
		lim = self.__validate_limit(self.__opts.get('max_seconds'))
		tpath = Path(target).resolve()
		if not tpath.exists():
			r = self.__empty_result(lim, [f'PHPUnit target not found: {tpath.as_posix()}'])
		else:
			with tempfile.TemporaryDirectory() as td:
				junit_p = Path(td) / 'phpunit-junit.xml'
				# 2026-12-30
				# "Add Composer worktree bootstrap and import pre-warming to PhpUnitDurationGate":
				# https://github.com/dmitry-ai/harness/issues/1421
				cmd, env_extra, errs = self.__build_command(tpath, junit_p, {**self.__opts, 'config_xml': config_xml, 'php_exe': php_exe})
				r = self.__empty_result(lim, errs) if errs else self.__exec_runner(cmd, junit_p, (lim, timeout, env_extra))
		return r
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :meth:`PhpUnitDurationGate.run_target()`
	@classmethod
	def __build_command(cls, target: Path, junit_out: Path, opts: dict[str, Any]) -> tuple[list[str], dict[str, str], list[str]]:
		# 2026-12-30
		# "Add Composer worktree bootstrap and import pre-warming to PhpUnitDurationGate":
		# https://github.com/dmitry-ai/harness/issues/1421
		root = PhpUnitWorktreeBootstrap.resolve_magento_root(target, opts.get('magento_root'), cls.__PHPUNIT_CANDIDATES, m_latest_root=opts.get('m_latest_root'))
		phpunit = cls.__resolve_phpunit_bin(root, opts.get('phpunit_bin'))
		php_bin = str(opts.get('php_exe') or '').strip() or shutil.which('php') or 'php'
		if None is phpunit:
			r: tuple[list[str], dict[str, str], list[str]] = ([], {}, [f'PHPUnit binary not found for target {target.as_posix()}'])
		else:
			boot_p, env_extra = PhpUnitWorktreeBootstrap.resolve_bootstrap(target, root, opts)
			# 2027-01-01
			# "Refactor phpunit_worktree_bootstrap.php into PhpUnitWorktreeBootstrap class":
			# https://github.com/dmitry-ai/harness/issues/1654
			cmd = [php_bin, str(boot_p), str(phpunit)] if None is not boot_p and 'PhpUnitWorktreeBootstrap.php' == boot_p.name else [php_bin, str(phpunit)]
			cmd.extend(['--do-not-cache-result', '--log-junit', str(junit_out)])
			cfg = opts.get('config_xml')
			cmd.extend(['-c', str(Path(cfg).resolve())] if None is not cfg else ['--no-configuration'])
			if None is not boot_p:
				cmd.extend(['--bootstrap', str(boot_p)])
			cmd.append(str(target))
			r = (cmd, env_extra, [])
		return r
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :meth:`PhpUnitDurationGate.evaluate_junit_xml()`
	@staticmethod
	def __check_suite_counters(elem: ET.Element, st: dict[str, Any]) -> None:
		for attr in ('errors', 'failures', 'skipped', 'warnings'):
			raw = str(elem.attrib.get(attr) or '').strip()
			if raw.isdigit() and 0 < int(raw):
				st['suite_alerts'].append(f'{attr}={raw}')
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :meth:`PhpUnitDurationGate.__exec_runner()`
	# @used-by :meth:`PhpUnitDurationGate.__merge_proc_result()`
	# @used-by :meth:`PhpUnitDurationGate.evaluate_junit_file()`
	# @used-by :meth:`PhpUnitDurationGate.evaluate_junit_xml()`
	# @used-by :meth:`PhpUnitDurationGate.exec_cli()`
	# @used-by :meth:`PhpUnitDurationGate.run_target()`
	@staticmethod
	def __empty_result(limit: float, errors: list[str], *, exit_code: int=2, cmd: list[str] | None=None) -> dict[str, Any]:
		return {'command': list(cmd or ()), 'error_tests': [], 'errors': list(errors), 'exit_code': exit_code, 'failed_tests': [], 'hard_max_seconds': limit, 'max_duration_seconds': 0.0, 'phpunit_exit_code': None, 'skipped_tests': [], 'slow_tests': [], 'test_count': 0, 'tests': [], 'valid': False, 'warning_tests': []}
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :meth:`PhpUnitDurationGate.evaluate_junit_xml()`
	@staticmethod
	def __finalize_junit_state(st: dict[str, Any], lim: float) -> dict[str, Any]:
		if not st['tests']:
			st['errors'].append('No <testcase> entries found in JUnit XML (0 tests executed)')
		elif st['suite_alerts'] and (not st['errors']):
			st['errors'].append(f"JUnit testsuite reported non-zero counters: {', '.join(st['suite_alerts'])}")
		valid = not st['errors']
		return {'command': [], 'error_tests': st['errored'], 'errors': st['errors'], 'exit_code': 0 if valid else 2, 'failed_tests': st['failed'], 'hard_max_seconds': lim, 'max_duration_seconds': round(st['max_dur'], 6), 'phpunit_exit_code': None, 'skipped_tests': st['skipped'], 'slow_tests': st['slow'], 'test_count': len(st['tests']), 'tests': st['tests'], 'valid': valid, 'warning_tests': st['warned']}
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :meth:`PhpUnitDurationGate.__record_testcase_status()`
	# @used-by :meth:`PhpUnitDurationGate.evaluate_junit_xml()`
	@staticmethod
	def __local_tag(tag: str) -> str:
		return tag.rsplit('}', 1)[-1] if '}' in tag else tag
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :meth:`PhpUnitDurationGate.__exec_runner()`
	@classmethod
	def __merge_proc_result(cls, proc: Any, junit_p: Path, cmd: list[str], limit: float) -> dict[str, Any]:
		rc = int(getattr(proc, 'returncode', 2))
		res = cls.evaluate_junit_file(junit_p, max_seconds=limit) if junit_p.is_file() else cls.__empty_result(limit, ['PHPUnit did not produce JUnit XML output'])
		res['command'] = cmd
		res['phpunit_exit_code'] = rc
		if 0 != rc:
			tail = (str(getattr(proc, 'stderr', '') or '') or str(getattr(proc, 'stdout', '') or '')).strip()[:240]
			res['errors'].append(f'PHPUnit exited with code {rc}: {tail}' if tail else f'PHPUnit exited with code {rc}')
			res['valid'] = False
		res['exit_code'] = rc if 0 != rc else (0 if res['valid'] else 2)
		return res
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :meth:`PhpUnitDurationGate.evaluate_junit_xml()`
	@classmethod
	def __parse_testcase(cls, elem: ET.Element, limit: float, st: dict[str, Any]) -> None:
		cname = str(elem.attrib.get('classname') or elem.attrib.get('class') or '').strip()
		tname = str(elem.attrib.get('name') or '').strip()
		full = f'{cname}::{tname}' if cname else (tname or '<unnamed>')
		dur = cls.__parse_time(elem.attrib.get('time'))
		if None is dur:
			st['errors'].append(f'Test {full} has missing or invalid JUnit duration attribute')
		else:
			st['max_dur'] = max(st['max_dur'], dur)
			if limit < dur:
				st['slow'].append({'duration': round(dur, 6), 'limit': limit, 'name': full})
				st['errors'].append(f'Test {full} took {dur:.3f}s > {limit:.3f}s hard ceiling')
		cls.__record_testcase_status(elem, full, st)
		st['tests'].append({'duration': dur, 'name': full})
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :meth:`PhpUnitDurationGate.__parse_testcase()`
	@staticmethod
	def __parse_time(raw: str | None) -> float | None:
		r: float | None = None
		if None is not raw and '' != str(raw).strip():
			try:
				val = float(str(raw).strip())
				if math.isfinite(val) and 0.0 <= val:
					r = val
			except ValueError:
				r = None
		return r
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :meth:`PhpUnitDurationGate.__parse_testcase()`
	@classmethod
	def __record_testcase_status(cls, elem: ET.Element, full: str, st: dict[str, Any]) -> None:
		kinds = {cls.__local_tag(ch.tag).lower() for ch in elem}
		for tag, key, verb in (('failure', 'failed', 'failed'), ('error', 'errored', 'errored'), ('skipped', 'skipped', 'skipped'), ('warning', 'warned', 'warned')):
			if tag in kinds:
				st[key].append(full)
				st['errors'].append(f'Test {verb}: {full}')
		if 'warningtestcase' in full.lower() and full not in st['warned']:
			st['warned'].append(full)
			st['errors'].append(f'PHPUnit synthetic warning testcase: {full}')
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :meth:`PhpUnitDurationGate.__build_command()`
	@classmethod
	def __resolve_phpunit_bin(cls, root: Path | None, explicit: Path | str | None) -> Path | None:
		r: Path | None = None
		if None is not explicit:
			cand = Path(explicit).resolve()
			r = cand if cand.is_file() else None
		elif None is not root:
			for rel in cls.__PHPUNIT_CANDIDATES:
				cand = root / rel
				if cand.is_file():
					r = cand
					break
		return r
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :meth:`PhpUnitDurationGate.evaluate_junit_file()`
	# @used-by :meth:`PhpUnitDurationGate.evaluate_junit_xml()`
	# @used-by :meth:`PhpUnitDurationGate.exec_cli()`
	# @used-by :meth:`PhpUnitDurationGate.run_target()`
	@classmethod
	def __validate_limit(cls, max_seconds: float | None) -> float:
		lim = cls.HARD_MAX_TEST_SECONDS if None is max_seconds else float(max_seconds)
		if not math.isfinite(lim) or 0.0 >= lim or cls.HARD_MAX_TEST_SECONDS < lim:
			raise ValueError(f'max_seconds must be in (0, {cls.HARD_MAX_TEST_SECONDS:.3f}] with zero waivers; got {lim}')
		return lim
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :meth:`PhpUnitDurationGate.__merge_proc_result()`
	# @used-by :meth:`PhpUnitDurationGate.exec_cli()`
	@classmethod
	def evaluate_junit_file(cls, xml_path: Path | str, *, max_seconds: float | None=None) -> dict[str, Any]:
		lim = cls.__validate_limit(max_seconds)
		p = Path(xml_path).resolve()
		if not p.is_file():
			r = cls.__empty_result(lim, [f'JUnit XML file not found: {p.as_posix()}'])
		else:
			try:
				r = cls.evaluate_junit_xml(p.read_text(encoding='utf-8', errors='replace'), max_seconds=lim)
			except OSError as exc:
				r = cls.__empty_result(lim, [f'Failed to read JUnit XML {p.as_posix()}: {exc}'])
		return r
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :meth:`PhpUnitDurationGate.evaluate_junit_file()`
	# @used-by tests/81–100/92.py::T92::t2
	# @used-by tests/81–100/92.py::T92::t3
	# @used-by tests/81–100/92.py::T92::t7
	@classmethod
	def evaluate_junit_xml(cls, xml_text: str, *, max_seconds: float | None=None) -> dict[str, Any]:
		lim = cls.__validate_limit(max_seconds)
		try:
			root = ET.fromstring(xml_text or '')
		except ET.ParseError as exc:
			r = cls.__empty_result(lim, [f'Invalid JUnit XML: {exc}'])
		else:
			st: dict[str, Any] = {'errored': [], 'errors': [], 'failed': [], 'max_dur': 0.0, 'skipped': [], 'slow': [], 'suite_alerts': [], 'tests': [], 'warned': []}
			for elem in root.iter():
				tag = cls.__local_tag(elem.tag).lower()
				if 'testcase' == tag:
					cls.__parse_testcase(elem, lim, st)
				elif 'testsuite' == tag:
					cls.__check_suite_counters(elem, st)
			r = cls.__finalize_junit_state(st, lim)
		return r
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_magento_phpunit_check()`
	# @used-by tests/81–100/92.py::T92::t9
	@classmethod
	def exec_cli(cls, args: Any) -> dict[str, Any]:
		lim, jx, tgt = (getattr(args, 'max_seconds', None), getattr(args, 'junit_xml', None), getattr(args, 'target', None))
		try:
			cls.__validate_limit(lim)
		except ValueError as exc:
			r = cls.__empty_result(cls.HARD_MAX_TEST_SECONDS, [str(exc)])
		else:
			if None is not jx and None is not tgt:
				r = cls.__empty_result(cls.__validate_limit(lim), ['Cannot combine target path with --junit-xml'])
			elif None is not jx:
				r = cls.evaluate_junit_file(jx, max_seconds=lim)
			elif None is tgt:
				r = cls.__empty_result(cls.__validate_limit(lim), ['Either target path or --junit-xml is required'])
			else:
				opts = {'bootstrap': getattr(args, 'bootstrap', None), 'magento_root': getattr(args, 'magento_root', None), 'max_seconds': lim, 'phpunit_bin': getattr(args, 'phpunit', None)}
				r = cls(opts=opts).run_target(tgt, config_xml=getattr(args, 'config', None), php_exe=getattr(args, 'php', None), timeout=float(getattr(args, 'timeout', cls.DEFAULT_TIMEOUT)))
		return r
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_format_magento_phpunit_check()`
	# @used-by tests/81–100/92.py::T92::t6
	@staticmethod
	def format_text(res: dict[str, Any], _args: Any=None) -> str:
		status = 'PASS' if res.get('valid') else 'FAIL'
		lines = [f"magento-phpunit-check: {status} ({res.get('test_count', 0)} tests, max={float(res.get('max_duration_seconds', 0.0)):.3f}s, limit={float(res.get('hard_max_seconds', PhpUnitDurationGate.HARD_MAX_TEST_SECONDS)):.3f}s)"]
		for slow in res.get('slow_tests') or ():
			lines.append(f"  SLOW: {slow['name']} ({float(slow['duration']):.3f}s > {float(slow['limit']):.3f}s)")
		for err in res.get('errors') or ():
			lines.append(f'  ERROR: {err}')
		return '\n'.join(lines) + '\n'