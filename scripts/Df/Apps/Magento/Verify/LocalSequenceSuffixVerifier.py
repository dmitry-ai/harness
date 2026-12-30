# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
import json
import subprocess
# 2026-12-30
# "Verify local Magento sales_sequence_profile suffix against port":
# https://github.com/dmitry-ai/harness/issues/1321
class LocalSequenceSuffixVerifier:
	__PROBE_PHP = r"""$p=$argv[1]??"";$err="";$rows=[];$pdo=null;try{$env=is_file($p)?@include $p:null;$db=is_array($env)?($env["db"]["connection"]["default"]??null):null;if(!is_array($db)){$err="Missing db.connection.default in app/etc/env.php";}else{$pfx=(string)($env["db"]["table_prefix"]??"");if(!preg_match('/^[A-Za-z0-9_]*$/',$pfx)){$err="Invalid db.table_prefix in app/etc/env.php";}else{$h=trim((string)($db["host"]??"127.0.0.1"));$dn=(string)($db["dbname"]??"");if(!empty($db["unix_socket"])){$dsn="mysql:unix_socket=".$db["unix_socket"].";dbname=".$dn;}elseif(0===strpos($h,"/")){$dsn="mysql:unix_socket=".$h.";dbname=".$dn;}elseif(false!==strrpos($h,":")&&ctype_digit(substr($h,strrpos($h,":")+1))){$dsn="mysql:host=".trim(substr($h,0,strrpos($h,":")),"[]").";port=".substr($h,strrpos($h,":")+1).";dbname=".$dn;}else{$dsn="mysql:host=".$h.";dbname=".$dn;}$pdo=new PDO($dsn,(string)($db["username"]??""),(string)($db["password"]??""),[PDO::ATTR_ERRMODE=>PDO::ERRMODE_EXCEPTION,PDO::ATTR_TIMEOUT=>5]);$rows=$pdo->query("SELECT profile_id, meta_id, suffix, is_active FROM `{$pfx}sales_sequence_profile` WHERE is_active = 1 ORDER BY profile_id")->fetchAll(PDO::FETCH_ASSOC)?:[];}}}catch(\Throwable $e){$err=$e->getMessage();}finally{$pdo=null;}echo json_encode(["db_error"=>$err,"rows"=>$rows]);"""
	# 2026-12-30
	# "Verify local Magento sales_sequence_profile suffix against port":
	# https://github.com/dmitry-ai/harness/issues/1321
	# @used-by :meth:`LocalSequenceSuffixVerifier.__evaluate_rows()`
	@staticmethod
	def __check_rows(rows: Sequence[Mapping[str, Any]], expected: str, port: int) -> dict[str, Any]:
		active = [r for r in rows if 1 == int(r.get('is_active', 1))]
		if not active:
			r: dict[str, Any] = {'checked_profiles': 0, 'checks': [], 'errors': ['SEQUENCE_SUFFIX_EMPTY: no active rows in sales_sequence_profile'], 'expected_suffix': expected, 'mismatches': [], 'skipped': False, 'valid': False}
		else:
			checks, mismatches = ([], [])
			for row in active:
				pid, mid, actual = (int(row.get('profile_id', 0)), int(row.get('meta_id', 0)), str(row.get('suffix') or ''))
				ok = expected == actual
				checks.append({'expected_suffix': expected, 'meta_id': mid, 'ok': ok, 'profile_id': pid, 'suffix': actual})
				if not ok:
					mismatches.append({'actual_suffix': actual, 'expected_suffix': expected, 'meta_id': mid, 'profile_id': pid})
			summary = ', '.join((f"profile_id={m['profile_id']}:{m['actual_suffix']!r}" for m in mismatches))
			errs = [f'SEQUENCE_SUFFIX_MISMATCH: expected {expected!r} for port {port}, found {summary}'] if mismatches else []
			r = {'checked_profiles': len(active), 'checks': checks, 'errors': errs, 'expected_suffix': expected, 'mismatches': mismatches, 'skipped': False, 'valid': not mismatches}
		return r
	# 2026-12-30
	# "Verify local Magento sales_sequence_profile suffix against port":
	# https://github.com/dmitry-ai/harness/issues/1321
	# @used-by :meth:`LocalSequenceSuffixVerifier.evaluate()`
	@classmethod
	def __evaluate_rows(cls, env_php: Path | None, expected: str, port: int, row_reader: Callable[[Path], Sequence[Mapping[str, Any]]] | None) -> dict[str, Any]:
		rows, err = cls.__load_rows(env_php, row_reader)
		if None is not err:
			r: dict[str, Any] = {'checked_profiles': 0, 'checks': [], 'errors': [err], 'expected_suffix': expected, 'mismatches': [], 'skipped': False, 'valid': False}
		else:
			r = cls.__check_rows(rows, expected, port)
		return r
	# 2026-12-30
	# "Verify local Magento sales_sequence_profile suffix against port":
	# https://github.com/dmitry-ai/harness/issues/1321
	# @used-by :meth:`LocalSequenceSuffixVerifier.evaluate()`
	@staticmethod
	def __extract_ports(env_cfg: Mapping[str, Any], urls: Sequence[str]) -> set[int]:
		if urls:
			raw_urls = [str(u) for u in urls if u]
		else:
			raw_urls = ([str(env_cfg['url'])] if env_cfg.get('url') else []) + [str(u) for u in (env_cfg.get('verify_urls') or ()) if u]
		ports: set[int] = set()
		for u in raw_urls:
			try:
				parsed = urlparse(u)
			except ValueError:
				continue
			if None is not parsed.port:
				ports.add(int(parsed.port))
		return ports
	# 2026-12-30
	# "Verify local Magento sales_sequence_profile suffix against port":
	# https://github.com/dmitry-ai/harness/issues/1321
	# @used-by :meth:`LocalSequenceSuffixVerifier.__evaluate_rows()`
	@classmethod
	def __load_rows(cls, env_php: Path | None, row_reader: Callable[[Path], Sequence[Mapping[str, Any]]] | None) -> tuple[tuple[Mapping[str, Any], ...], str | None]:
		if None is row_reader:
			r = cls.query_active_profiles(env_php if None is not env_php else Path('app/etc/env.php'))
		else:
			try:
				r = (tuple(row_reader(env_php if None is not env_php else Path('app/etc/env.php'))), None)
			except (OSError, TimeoutError, ValueError) as exc:
				r = ((), f'SEQUENCE_SUFFIX_DB_ERROR: {exc}')
		return r
	# 2026-12-30
	# "Verify local Magento sales_sequence_profile suffix against port":
	# https://github.com/dmitry-ai/harness/issues/1321
	# @used-by :meth:`LocalSequenceSuffixVerifier.query_active_profiles()`
	@staticmethod
	def __parse_probe_stdout(raw_stdout: str) -> tuple[tuple[Mapping[str, Any], ...], str | None]:
		try:
			doc = json.loads(raw_stdout)
		except ValueError as exc:
			r: tuple[tuple[Mapping[str, Any], ...], str | None] = ((), f'SEQUENCE_SUFFIX_PROBE_INVALID: {exc}')
		else:
			if not isinstance(doc, Mapping):
				r = ((), 'SEQUENCE_SUFFIX_PROBE_INVALID: expected JSON object')
			elif str(doc.get('db_error') or '').strip():
				r = ((), f"SEQUENCE_SUFFIX_DB_ERROR: {str(doc.get('db_error') or '').strip()}")
			elif not isinstance(doc.get('rows'), Sequence) or isinstance(doc.get('rows'), (str, bytes)):
				r = ((), 'SEQUENCE_SUFFIX_PROBE_INVALID: expected rows array')
			else:
				r = (tuple((row for row in doc['rows'] if isinstance(row, Mapping))), None)
		return r
	# 2026-12-30
	# "Verify local Magento sales_sequence_profile suffix against port":
	# https://github.com/dmitry-ai/harness/issues/1321
	# @used-by :meth:`LocalSequenceSuffixVerifier.evaluate()`
	@staticmethod
	def __resolve_env_php(env_cfg: Mapping[str, Any], store_root: Path | str | None) -> Path | None:
		raw = str(store_root).strip() if None is not store_root else str(env_cfg.get('root_dir') or '').strip()
		return (Path(raw).resolve() / 'app/etc/env.php') if raw and '${' not in raw else None
	# 2026-12-30
	# "Verify local Magento sales_sequence_profile suffix against port":
	# https://github.com/dmitry-ai/harness/issues/1321
	# @used-by :meth:`LocalSequenceSuffixVerifier.query_active_profiles()`
	@staticmethod
	def __run_php_probe(cmd: Sequence[str], timeout: float) -> Any:
		return subprocess.run(list(cmd), capture_output=True, check=False, encoding='utf-8', errors='replace', timeout=timeout)
	# 2026-12-30
	# "Verify local Magento sales_sequence_profile suffix against port":
	# https://github.com/dmitry-ai/harness/issues/1321
	# @used-by :meth:`LocalSequenceSuffixVerifier.evaluate()`
	@staticmethod
	def __skipped(expected: str='') -> dict[str, Any]:
		return {'checked_profiles': 0, 'checks': [], 'errors': [], 'expected_suffix': expected, 'mismatches': [], 'skipped': True, 'valid': True}
	# 2026-12-30
	# "Verify local Magento sales_sequence_profile suffix against port":
	# https://github.com/dmitry-ai/harness/issues/1321
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__evaluate_local_preflight()`
	# @used-by tests/161–180/163.py::T163::t1
	# @used-by tests/161–180/163.py::T163::t2
	# @used-by tests/161–180/163.py::T163::t3
	# @used-by tests/161–180/163.py::T163::t7
	@classmethod
	def evaluate(cls, env_cfg: Mapping[str, Any] | None=None, *, store_root: Path | str | None=None, urls: Sequence[str]=(), row_reader: Callable[[Path], Sequence[Mapping[str, Any]]] | None=None) -> dict[str, Any]:
		ec = env_cfg if isinstance(env_cfg, Mapping) else {}
		if 'local' != str(ec.get('kind') or 'local').strip().lower():
			r = cls.__skipped()
		else:
			ports = cls.__extract_ports(ec, urls)
			if not ports:
				r = cls.__skipped()
			elif 1 < len(ports):
				p_list = ', '.join((str(p) for p in sorted(ports)))
				r = {'checked_profiles': 0, 'checks': [], 'errors': [f'SEQUENCE_SUFFIX_PORT_AMBIGUOUS: multiple local ports found: {p_list}'], 'expected_suffix': '', 'mismatches': [], 'skipped': False, 'valid': False}
			else:
				port = next(iter(ports))
				expected, env_php = (f'-DF{port}', cls.__resolve_env_php(ec, store_root))
				if None is row_reader and (None is env_php or (not env_php.is_file())):
					r = cls.__skipped(expected)
				else:
					r = cls.__evaluate_rows(env_php, expected, port, row_reader)
		return r
	# 2026-12-30
	# "Verify local Magento sales_sequence_profile suffix against port":
	# https://github.com/dmitry-ai/harness/issues/1321
	# @used-by :meth:`LocalSequenceSuffixVerifier.__load_rows()`
	# @used-by tests/161–180/163.py::T163::t4
	# @used-by tests/161–180/163.py::T163::t7
	@classmethod
	def query_active_profiles(cls, env_php: Path, *, php_bin: str='php', probe_runner: Callable[[Sequence[str], float], Any] | None=None, timeout: float=10.0) -> tuple[tuple[Mapping[str, Any], ...], str | None]:
		runner = probe_runner if None is not probe_runner else cls.__run_php_probe
		cmd = (php_bin, '-r', cls.__PROBE_PHP, env_php.resolve().as_posix())
		try:
			proc = runner(cmd, timeout)
		except (OSError, TimeoutError, subprocess.SubprocessError) as exc:
			r: tuple[tuple[Mapping[str, Any], ...], str | None] = ((), f'SEQUENCE_SUFFIX_DB_ERROR: {exc}')
		else:
			rc = int(getattr(proc, 'returncode', 1))
			if 0 != rc:
				err = str(getattr(proc, 'stderr', '') or getattr(proc, 'stdout', '') or f'exit code {rc}').strip()
				r = ((), f'SEQUENCE_SUFFIX_PROBE_FAILED: {err}')
			else:
				r = cls.__parse_probe_stdout(str(getattr(proc, 'stdout', '') or ''))
		return r