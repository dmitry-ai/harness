# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Common.MagentoWorkspaceRouter import MagentoWorkspaceRouter
# 2026-12-31
# "Adapt PhpStanRunner for isolated mage2pro worktree analysis":
# https://github.com/dmitry-ai/harness/issues/1451
from Df.Apps.Magento.Verify.MagentoWorktreeAnalysisSandbox import MagentoWorktreeAnalysisSandbox
from Df.Harness.lib.storage import dfh_locked, dfh_replace_bytes
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
# 2026-12-29
# "Implement fast cached magento-phpstan-check CLI adapter":
# https://github.com/dmitry-ai/harness/issues/1262
class PhpStanRunner:
	# 2026-12-31
	# "Adapt PhpStanRunner for isolated mage2pro worktree analysis":
	# https://github.com/dmitry-ai/harness/issues/1451
	# 2027-01-01
	# "Split PHPStan bootstrap and stub into one-class PascalCase files":
	# https://github.com/dmitry-ai/harness/issues/1638
	BOOTSTRAP_FILE = Path(__file__).resolve().parents[1] / 'Php/PhpStanAutoloader.php'
	DEFAULT_LEVEL = '5'
	DEFAULT_M_LATEST = MagentoWorkspaceRouter.DEFAULT_M_LATEST
	DEFAULT_MEMORY_LIMIT = '2G'
	DEFAULT_RUNNER = staticmethod(subprocess.run)
	DEFAULT_TIMEOUT = 120.0
	# 2026-12-31
	# "Stub PHPUnit 12 Test attribute in PhpStanRunner for PHPUnit 9 stores":
	# https://github.com/dmitry-ai/harness/issues/1480
	# 2027-01-01
	# "Split PHPStan bootstrap and stub into one-class PascalCase files":
	# https://github.com/dmitry-ai/harness/issues/1638
	PHPUNIT_ATTR_STUB = Path(__file__).resolve().parents[1] / 'Php/Stub/PHPUnit/Framework/Attributes/Test.php'
	__BIN_CANDIDATES = ('vendor/phpstan/phpstan/phpstan', 'vendor/bin/phpstan')
	__SLUG_RE = re.compile(r'[^a-zA-Z0-9._-]+')
	# 2026-12-29
	# "Implement fast cached magento-phpstan-check CLI adapter":
	# https://github.com/dmitry-ai/harness/issues/1262
	# @used-by :meth:`Df.Apps.Magento.Verify.MagentoReleaseVerificationPolicy.MagentoReleaseVerificationPolicy.__run_phpstan_autorun()`
	# @used-by :meth:`PhpStanRunner.exec_cli()`
	# @used-by tests/121–140/134.py::T134::t12
	# @used-by tests/121–140/134.py::T134::t13
	# @used-by tests/121–140/134.py::T134::t3
	# @used-by tests/121–140/134.py::T134::t4
	# @used-by tests/121–140/134.py::T134::t5
	# @used-by tests/121–140/134.py::T134::t6
	# @used-by tests/121–140/134.py::T134::t7
	# @used-by tests/121–140/134.py::T134::t8
	# @used-by tests/121–140/134.py::T134::t9
	def __init__(self, *, opts: dict[str, Any] | None=None, runner_fn: Callable[..., Any] | None=None) -> None:
		self.__opts = dict(opts or {})
		self.__runner = self.DEFAULT_RUNNER if None is runner_fn else runner_fn
	# 2026-12-29
	# "Implement fast cached magento-phpstan-check CLI adapter":
	# https://github.com/dmitry-ai/harness/issues/1262
	# @used-by :meth:`PhpStanRunner.__run_locked()`
	def __exec_runner(self, plan: dict[str, Any], ctx: dict[str, Any], cfg: tuple[str, str, float]) -> dict[str, Any]:
		level, mem, timeout = cfg
		# 2026-12-31
		# "Adapt PhpStanRunner for isolated mage2pro worktree analysis":
		# https://github.com/dmitry-ai/harness/issues/1451
		auto = ['--autoload-file', str(self.BOOTSTRAP_FILE)] if self.BOOTSTRAP_FILE.is_file() else []
		cmd = [plan['php_bin'], '-d', f'memory_limit={mem}', str(plan['phpstan_bin']), 'analyse', *auto, '--configuration', str(plan['neon_path']), '--error-format=json', '--no-progress', '--level', level, '--memory-limit', mem, *(str(p) for p in ctx['target_files'])]
		meta = {'cache_dir': plan['cache_dir'].as_posix(), 'config_neon': plan['neon_path'].as_posix(), 'level': level, 'magento_root': plan['m_root'].as_posix(), 'memory_limit': mem, 'workspace_root': ctx['workspace_root'].as_posix()}
		t0 = time.monotonic()
		try:
			proc = self.__runner(cmd, cwd=str(plan['m_root']), stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout, check=False)
		except (subprocess.TimeoutExpired, TimeoutError) as exc:
			r = self.__empty_result([f'PHPStan timed out after {timeout:.1f}s: {exc}'], cmd=cmd, exit_code=124, meta={**meta, 'elapsed_seconds': round(time.monotonic() - t0, 3)})
		except OSError as exc:
			r = self.__empty_result([f'Failed to launch PHPStan: {exc}'], cmd=cmd, meta={**meta, 'elapsed_seconds': round(time.monotonic() - t0, 3)})
		else:
			r = self.__merge_proc_result(proc, cmd, {**meta, 'elapsed_seconds': round(time.monotonic() - t0, 3)}, ctx)
		return r
	# 2026-12-29
	# "Implement fast cached magento-phpstan-check CLI adapter":
	# https://github.com/dmitry-ai/harness/issues/1262
	# @used-by :meth:`PhpStanRunner.run_targets()`
	def __run_locked(self, cache_dir: Path, plan: dict[str, Any], ctx: dict[str, Any], cfg: tuple[str, str, float]) -> dict[str, Any]:
		level, mem, timeout = cfg
		# 2026-12-31
		# "Adapt PhpStanRunner for isolated mage2pro worktree analysis":
		# https://github.com/dmitry-ai/harness/issues/1451
		if not self.__has_target_php_files(ctx['target_files']):
			r = self.__empty_result(['No target PHP files (.php/.phtml) found in PHPStan target scope'], meta={'cache_dir': cache_dir.as_posix(), 'level': level, 'magento_root': plan['m_root'].as_posix(), 'memory_limit': mem, 'workspace_root': ctx['workspace_root'].as_posix()})
		else:
			cache_dir.mkdir(parents=True, exist_ok=True)
			try:
				with dfh_locked(cache_dir / '.phpstan.lock', timeout=timeout):
					neon_p = self.write_neon_config(cache_dir, plan['m_root'], scan_dirs=plan.get('scan_dirs') or ())
					r = self.__exec_runner({**plan, 'cache_dir': cache_dir, 'neon_path': neon_p}, ctx, cfg)
			except TimeoutError as exc:
				r = self.__empty_result([f'Timed out waiting for PHPStan cache lock: {exc}'], exit_code=124, meta={'cache_dir': cache_dir.as_posix(), 'level': level, 'magento_root': plan['m_root'].as_posix(), 'memory_limit': mem, 'workspace_root': ctx['workspace_root'].as_posix()})
		return r
	# 2026-12-29
	# "Implement fast cached magento-phpstan-check CLI adapter":
	# https://github.com/dmitry-ai/harness/issues/1262
	# @used-by :meth:`Df.Apps.Magento.Verify.MagentoReleaseVerificationPolicy.MagentoReleaseVerificationPolicy.__run_phpstan_autorun()`
	# @used-by :meth:`PhpStanRunner.exec_cli()`
	# @used-by tests/121–140/134.py::T134::t12
	# @used-by tests/121–140/134.py::T134::t13
	# @used-by tests/121–140/134.py::T134::t3
	# @used-by tests/121–140/134.py::T134::t4
	# @used-by tests/121–140/134.py::T134::t5
	# @used-by tests/121–140/134.py::T134::t6
	# @used-by tests/121–140/134.py::T134::t7
	# @used-by tests/121–140/134.py::T134::t8
	# @used-by tests/121–140/134.py::T134::t9
	def run_targets(self, targets: Sequence[Path | str], *, level: str=DEFAULT_LEVEL, memory_limit: str=DEFAULT_MEMORY_LIMIT, timeout: float=DEFAULT_TIMEOUT) -> dict[str, Any]:
		lv, mem = (str(level or self.DEFAULT_LEVEL).strip(), str(memory_limit or self.DEFAULT_MEMORY_LIMIT).strip())
		eff_ml = self.DEFAULT_M_LATEST if None is self.__opts.get('m_latest_root') else self.__opts.get('m_latest_root')
		ctx, errs = MagentoWorkspaceRouter.resolve_targets(targets, project_root=self.__opts.get('project_root'), m_latest_root=eff_ml, require_idea=False)
		if errs or None is ctx:
			r = self.__empty_result(errs or ['Failed to resolve PHPStan target workspace'], meta={'level': lv, 'memory_limit': mem})
		else:
			raw_m = self.__opts.get('magento_root')
			m_root = Path(raw_m).resolve() if None is not raw_m else ctx['magento_root']
			pbin = self.__resolve_phpstan_bin(m_root, self.__opts.get('phpstan_bin')) if None is not m_root else None
			if None is m_root or None is pbin:
				msg = 'Magento root not found for PHPStan target' if None is m_root else f'PHPStan binary not found under {m_root.as_posix()}'
				r = self.__empty_result([msg], meta={'level': lv, 'magento_root': m_root.as_posix() if None is not m_root else '', 'memory_limit': mem, 'workspace_root': ctx['workspace_root'].as_posix()})
			else:
				php_bin = str(self.__opts.get('php_exe') or '').strip() or shutil.which('php') or 'php'
				# 2026-12-31
				# "Adapt PhpStanRunner for isolated mage2pro worktree analysis":
				# https://github.com/dmitry-ai/harness/issues/1451
				ov_roots = self.__overlay_roots(ctx)
				cache_dir = ctx['workspace_root'] / 'ꘖ/data/phpstan-cache' / self.__cache_slug(m_root, ov_roots)
				r = self.__run_locked(cache_dir, {'m_root': m_root, 'php_bin': php_bin, 'phpstan_bin': pbin, 'scan_dirs': ov_roots}, ctx, (lv, mem, float(timeout)))
		return r
	# 2026-12-29
	# "Implement fast cached magento-phpstan-check CLI adapter":
	# https://github.com/dmitry-ai/harness/issues/1262
	# @used-by :meth:`PhpStanRunner.write_neon_config()`
	@classmethod
	def __build_neon_text(cls, cache_dir: Path, m_root: Path, scan_dirs: Sequence[Path]=()) -> str:
		s_boot = m_root / 'dev/tests/static/framework/autoload.php'
		use_s = s_boot.is_file() and (m_root / 'app/autoload.php').is_file() and (m_root / 'vendor/squizlabs/php_codesniffer/autoload.php').is_file()
		p_boot = m_root / 'dev/tests/static/framework/Magento/PhpStan/autoload.php'
		do_ext = m_root / 'dev/tests/static/framework/Magento/PhpStan/Reflection/Php/DataObjectClassReflectionExtension.php'
		boots = [b for b in (cls.BOOTSTRAP_FILE, s_boot if use_s else None, p_boot) if None is not b and b.is_file()]
		# 2026-12-31
		# "Adapt PhpStanRunner for isolated mage2pro worktree analysis":
		# https://github.com/dmitry-ai/harness/issues/1451
		scans = list(dict.fromkeys((*(p.resolve() for p in scan_dirs if p.is_dir()), *((m_root / 'generated/code',) if (m_root / 'generated/code').is_dir() else ()))))
		lines = ['parameters:', f"    tmpDir: {cls.__neon_str(cache_dir / 'tmp')}"]
		if boots:
			lines.extend(['    bootstrapFiles:', *(f'        - {cls.__neon_str(b)}' for b in boots)])
		if scans:
			lines.extend(['    scanDirectories:', *(f'        - {cls.__neon_str(s)}' for s in scans)])
		# 2026-12-31
		# "Stub PHPUnit 12 Test attribute in PhpStanRunner for PHPUnit 9 stores":
		# https://github.com/dmitry-ai/harness/issues/1480
		lines.extend(cls.__neon_scan_files(m_root))
		# 2027-01-01
		# "Add Mage2ProCodegenFinalRule PHPStan rule for Magento di.xml interception":
		# https://github.com/dmitry-ai/harness/issues/1649
		lines.extend(cls.__neon_services(use_s, do_ext, m_root, scan_dirs))
		return '\n'.join(lines) + '\n'
	# 2026-12-29
	# "Implement fast cached magento-phpstan-check CLI adapter":
	# https://github.com/dmitry-ai/harness/issues/1262
	# @used-by :meth:`PhpStanRunner.run_targets()`
	@classmethod
	def __cache_slug(cls, m_root: Path, overlay_roots: Sequence[Path]=()) -> str:
		base = cls.__SLUG_RE.sub('-', m_root.name).strip('-').lower() or 'magento'
		# 2026-12-31
		# "Adapt PhpStanRunner for isolated mage2pro worktree analysis":
		# https://github.com/dmitry-ai/harness/issues/1451
		# 2027-01-01
		# "Split PHPStan bootstrap and stub into one-class PascalCase files":
		# https://github.com/dmitry-ai/harness/issues/1638
		# 2027-01-01
		# "Add Mage2ProCodegenFinalRule PHPStan rule for Magento di.xml interception":
		# https://github.com/dmitry-ai/harness/issues/1649
		helpers = (cls.BOOTSTRAP_FILE, *sorted(cls.BOOTSTRAP_FILE.parent.glob('Mage2Pro*.php'))) if cls.BOOTSTRAP_FILE.parent.is_dir() else ()
		parts = [m_root.resolve().as_posix().lower(), *(p.resolve().as_posix().lower() for p in overlay_roots), cls.__di_xml_fingerprint(m_root, overlay_roots), *(f'{f.name}:{hashlib.sha256(f.read_bytes()).hexdigest()[:8]}' for f in helpers if f.is_file())]
		return f"{base}-{hashlib.sha256('|'.join(parts).encode('utf-8')).hexdigest()[:8]}"
	# 2026-12-29
	# "Implement fast cached magento-phpstan-check CLI adapter":
	# https://github.com/dmitry-ai/harness/issues/1262
	# @used-by :meth:`PhpStanRunner.__parse_json_stdout()`
	@staticmethod
	def __collect_file_problems(files: Mapping[str, Any]) -> list[dict[str, Any]]:
		out: list[dict[str, Any]] = []
		for fpath, finfo in files.items():
			msgs = finfo.get('messages') if isinstance(finfo, Mapping) else ()
			for m in (msgs or ()):
				if isinstance(m, Mapping):
					out.append({'file': Path(str(fpath)).as_posix(), 'ignorable': bool(m.get('ignorable', True)), 'line': int(m.get('line') or 0), 'message': str(m.get('message') or '').strip()})
		out.sort(key=lambda p: (p['file'].lower(), int(p['line']), p['message']))
		return out
	# 2027-01-01
	# "Add Mage2ProCodegenFinalRule PHPStan rule for Magento di.xml interception":
	# https://github.com/dmitry-ai/harness/issues/1649
	# @used-by :meth:`PhpStanRunner.__cache_slug()`
	@classmethod
	def __di_xml_fingerprint(cls, m_root: Path, overlay_roots: Sequence[Path]) -> str:
		h, entries = (hashlib.sha256(), [])
		roots = [m_root / 'app/etc', *(ov / 'etc' for ov in overlay_roots)]
		for base in (m_root / 'app/code', m_root / 'vendor'):
			if base.is_dir():
				roots.extend(cls.__module_etc_dirs(base))
		for rdir in roots:
			cls.__scan_di_etc(rdir, entries)
		for row in sorted(entries):
			h.update(f'{row}\n'.encode('utf-8'))
		return f'di:{h.hexdigest()[:12]}'
	# 2026-12-29
	# "Implement fast cached magento-phpstan-check CLI adapter":
	# https://github.com/dmitry-ai/harness/issues/1262
	# @used-by :meth:`PhpStanRunner.__exec_runner()`
	# @used-by :meth:`PhpStanRunner.__run_locked()`
	# @used-by :meth:`PhpStanRunner.run_targets()`
	@staticmethod
	def __empty_result(errors: list[str], *, cmd: list[str] | None=None, exit_code: int=2, meta: dict[str, Any] | None=None) -> dict[str, Any]:
		m = meta or {}
		return {'cache_dir': str(m.get('cache_dir') or ''), 'command': list(cmd or ()), 'config_neon': str(m.get('config_neon') or ''), 'elapsed_seconds': float(m.get('elapsed_seconds') or 0.0), 'errors': list(errors), 'exit_code': exit_code, 'level': str(m.get('level') or PhpStanRunner.DEFAULT_LEVEL), 'magento_root': str(m.get('magento_root') or ''), 'memory_limit': str(m.get('memory_limit') or PhpStanRunner.DEFAULT_MEMORY_LIMIT), 'phpstan_exit_code': None, 'problem_count': 0, 'problems': [], 'valid': False, 'workspace_root': str(m.get('workspace_root') or '')}
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	# @used-by :meth:`PhpStanRunner.__record_receipt()`
	@staticmethod
	def __full_receipt_root(ctx: Mapping[str, Any], tfiles: tuple[Path, ...]) -> Path | None:
		r: Path | None = None
		if 1 == len(tfiles) and tfiles[0].is_dir():
			tdir, ov = (tfiles[0].resolve(), ctx.get('worktree_overlay'))
			wt_raw = ov.get('worktree_root') if isinstance(ov, Mapping) else None
			wt_root = Path(wt_raw).resolve() if wt_raw else None
			if tdir == wt_root if None is not wt_root else (tdir / 'composer.json').is_file():
				r = wt_root or tdir
		return r
	# 2026-12-31
	# "Adapt PhpStanRunner for isolated mage2pro worktree analysis":
	# https://github.com/dmitry-ai/harness/issues/1451
	# @used-by :meth:`PhpStanRunner.__run_locked()`
	@staticmethod
	def __has_target_php_files(targets: Sequence[Path]) -> bool:
		exts, skip = (frozenset({'.php', '.phtml'}), frozenset({'.git', 'generated', 'node_modules', 'var', 'vendor'}))
		# @used-by :meth:`PhpStanRunner.__has_target_php_files()`
		def _dir_has(d: Path) -> bool:
			hit = False
			for _, dirs, files in os.walk(d):
				dirs[:] = [x for x in dirs if x not in skip]
				if any((Path(fn).suffix.lower() in exts for fn in files)):
					hit = True
					break
			return hit
		return any(((t.is_file() and t.suffix.lower() in exts) or (t.is_dir() and _dir_has(t)) for t in targets))
	# 2026-12-29
	# "Implement fast cached magento-phpstan-check CLI adapter":
	# https://github.com/dmitry-ai/harness/issues/1262
	# @used-by :meth:`PhpStanRunner.__exec_runner()`
	@classmethod
	def __merge_proc_result(cls, proc: Any, cmd: list[str], meta: dict[str, Any], ctx: Mapping[str, Any] | None=None) -> dict[str, Any]:
		rc = int(getattr(proc, 'returncode', 2))
		out_s, err_s = (str(getattr(proc, 'stdout', '') or ''), str(getattr(proc, 'stderr', '') or ''))
		problems, errors, parsed = cls.__parse_json_stdout(out_s)
		if rc not in (0, 1):
			tail = (err_s or out_s).strip()[:240]
			errors.append(f'PHPStan exited with fatal code {rc}: {tail}' if tail else f'PHPStan exited with fatal code {rc}')
		elif 0 != rc and (not problems) and (not errors):
			errors.append(f'PHPStan exited with code {rc} without reported errors')
		valid = 0 == rc and parsed and (not errors) and (not problems)
		ex = rc if rc not in (0, 1) else (0 if valid else 2)
		# 2026-12-31
		# "Adapt PhpStanRunner for isolated mage2pro worktree analysis":
		# https://github.com/dmitry-ai/harness/issues/1451
		if valid and None is not ctx:
			cls.__record_receipt(ctx, str(meta.get('level') or cls.DEFAULT_LEVEL), valid)
		return {**meta, 'command': cmd, 'errors': errors, 'exit_code': ex, 'phpstan_exit_code': rc, 'problem_count': len(problems), 'problems': problems, 'valid': valid}
	# 2027-01-01
	# "Add Mage2ProCodegenFinalRule PHPStan rule for Magento di.xml interception":
	# https://github.com/dmitry-ai/harness/issues/1649
	# @used-by :meth:`PhpStanRunner.__di_xml_fingerprint()`
	@staticmethod
	def __module_etc_dirs(base: Path) -> list[Path]:
		out: list[Path] = []
		try:
			with os.scandir(base) as vit:
				vdirs = [v.path for v in vit if v.is_dir()]
		except OSError:
			vdirs = []
		for vp in vdirs:
			try:
				with os.scandir(vp) as pit:
					out.extend((Path(p.path) / 'etc' for p in pit if p.is_dir()))
			except OSError:
				continue
		return out
	# 2026-12-31
	# "Stub PHPUnit 12 Test attribute in PhpStanRunner for PHPUnit 9 stores":
	# https://github.com/dmitry-ai/harness/issues/1480
	# @used-by :meth:`PhpStanRunner.__build_neon_text()`
	@classmethod
	def __neon_scan_files(cls, m_root: Path) -> list[str]:
		need = cls.PHPUNIT_ATTR_STUB.is_file() and (not (m_root / 'vendor/phpunit/phpunit/src/Framework/Attributes/Test.php').is_file())
		return ['    scanFiles:', f'        - {cls.__neon_str(cls.PHPUNIT_ATTR_STUB)}'] if need else []
	# 2026-12-31
	# "Adapt PhpStanRunner for isolated mage2pro worktree analysis":
	# https://github.com/dmitry-ai/harness/issues/1451
	# @used-by :meth:`PhpStanRunner.__build_neon_text()`
	@classmethod
	def __neon_services(cls, use_s: bool, do_ext: Path, m_root: Path, scan_dirs: Sequence[Path]=()) -> list[str]:
		# 2027-01-01
		# "Preserve Interface|Concrete unions in PhpStanRunner via BenevolentUnionType resolver":
		# https://github.com/dmitry-ai/harness/issues/1618
		# 2027-01-01
		# "Add Mage2ProCodegenFinalRule PHPStan rule for Magento di.xml interception":
		# https://github.com/dmitry-ai/harness/issues/1649
		ovs = [cls.__neon_str(p) for p in scan_dirs if p.is_dir()]
		ov_lines = ['            overlayDirs:', *(f'                - {s}' for s in ovs)] if ovs else ['            overlayDirs: []']
		svcs = ['    -', '        class: Df\\Harness\\PhpStan\\Mage2ProPhpDocNodeVisitor', '        tags: [phpstan.parser.richParserNodeVisitor]', '    -', '        class: Df\\Harness\\PhpStan\\Mage2ProUnionTypeNodeResolverExtension', '        tags: [phpstan.phpDoc.typeNodeResolverExtension]', '    -', '        class: Df\\Harness\\PhpStan\\Mage2ProCodegenFinalRule', '        arguments:', f'            magentoRoot: {cls.__neon_str(m_root)}', *ov_lines, '        tags: [phpstan.rules.rule]'] if cls.BOOTSTRAP_FILE.is_file() else []
		if use_s and do_ext.is_file():
			svcs.extend(['    -', '        class: Magento\\PhpStan\\Reflection\\Php\\DataObjectClassReflectionExtension', '        tags: {phpstan.broker.methodsClassReflectionExtension: {priority: 100}}'])
		return ['services:', *svcs] if svcs else []
	# 2026-12-31
	# "Adapt PhpStanRunner for isolated mage2pro worktree analysis":
	# https://github.com/dmitry-ai/harness/issues/1451
	# @used-by :meth:`PhpStanRunner.__merge_proc_result()`
	@staticmethod
	def __record_receipt(ctx: Mapping[str, Any], level: str, valid: bool) -> None:
		tfiles = tuple(ctx.get('target_files') or ())
		# 2026-12-31
		# "Support per-file Magento verification receipts in release and close gates":
		# https://github.com/dmitry-ai/harness/issues/1472
		if valid and tfiles:
			payload = {'level': level, 'problem_count': 0, 'valid': True}
			full_root = PhpStanRunner.__full_receipt_root(ctx, tfiles)
			if None is not full_root:
				MagentoWorktreeAnalysisSandbox.write_receipt(ctx['workspace_root'], 'magento_phpstan', full_root, payload)
			else:
				MagentoWorktreeAnalysisSandbox.write_file_receipts(ctx['workspace_root'], 'magento_phpstan', tfiles, payload)
	# 2026-12-29
	# "Implement fast cached magento-phpstan-check CLI adapter":
	# https://github.com/dmitry-ai/harness/issues/1262
	# @used-by :meth:`PhpStanRunner.__build_neon_text()`
	# @used-by :meth:`PhpStanRunner.__neon_scan_files()`
	# @used-by :meth:`PhpStanRunner.__neon_services()`
	@staticmethod
	def __neon_str(p: Path) -> str:
		return "'" + p.resolve().as_posix().replace("'", "''") + "'"
	# 2026-12-31
	# "Adapt PhpStanRunner for isolated mage2pro worktree analysis":
	# https://github.com/dmitry-ai/harness/issues/1451
	# @used-by :meth:`PhpStanRunner.run_targets()`
	@staticmethod
	def __overlay_roots(ctx: Mapping[str, Any]) -> tuple[Path, ...]:
		ovs = tuple(ctx.get('worktree_overlays') or ()) or ((ctx['worktree_overlay'],) if None is not ctx.get('worktree_overlay') else ())
		return tuple(sorted({Path(o['worktree_root']).resolve() for o in ovs if isinstance(o, Mapping) and o.get('worktree_root')}, key=lambda p: p.as_posix().lower()))
	# 2026-12-29
	# "Implement fast cached magento-phpstan-check CLI adapter":
	# https://github.com/dmitry-ai/harness/issues/1262
	# @used-by :meth:`PhpStanRunner.__merge_proc_result()`
	@classmethod
	def __parse_json_stdout(cls, raw: str) -> tuple[list[dict[str, Any]], list[str], bool]:
		problems, errors, parsed = ([], [], False)
		if not raw.strip():
			errors.append('PHPStan produced empty non-JSON stdout')
		else:
			try:
				data = json.loads(raw)
			except ValueError as exc:
				errors.append(f'Invalid JSON from PHPStan: {exc}: {raw.strip()[:200]}')
			else:
				raw_f = data.get('files') if isinstance(data, Mapping) else None
				ok_f = isinstance(raw_f, Mapping) or (isinstance(raw_f, list) and (not raw_f))
				if isinstance(data, Mapping) and isinstance(data.get('totals'), Mapping) and ok_f:
					parsed = True
					errors.extend((s for e in (data.get('errors') or ()) if (s := str(e or '').strip())))
					problems = cls.__collect_file_problems(raw_f if isinstance(raw_f, Mapping) else {})
				else:
					errors.append('Unexpected PHPStan JSON structure: missing totals/files')
		return (problems, errors, parsed)
	# 2026-12-29
	# "Implement fast cached magento-phpstan-check CLI adapter":
	# https://github.com/dmitry-ai/harness/issues/1262
	# @used-by :meth:`PhpStanRunner.run_targets()`
	@classmethod
	def __resolve_phpstan_bin(cls, m_root: Path, explicit: Path | str | None) -> Path | None:
		if None is not explicit:
			cand = Path(explicit).resolve()
			r: Path | None = cand if cand.is_file() else None
		else:
			r = next(((m_root / rel).resolve() for rel in cls.__BIN_CANDIDATES if (m_root / rel).is_file()), None)
		return r
	# 2027-01-01
	# "Add Mage2ProCodegenFinalRule PHPStan rule for Magento di.xml interception":
	# https://github.com/dmitry-ai/harness/issues/1649
	# @used-by :meth:`PhpStanRunner.__di_xml_fingerprint()`
	@staticmethod
	def __scan_di_etc(rdir: Path, entries: list[str]) -> None:
		cands: list[Path] = []
		try:
			with os.scandir(rdir) as it:
				cands = [rdir / 'di.xml', *(Path(e.path) / 'di.xml' for e in it if e.is_dir())]
		except OSError:
			cands = []
		for xf in cands:
			try:
				if xf.is_file():
					st = xf.stat()
					entries.append(f'{xf.as_posix().lower()}:{st.st_mtime_ns}:{st.st_size}')
			except OSError:
				continue
	# 2026-12-29
	# "Implement fast cached magento-phpstan-check CLI adapter":
	# https://github.com/dmitry-ai/harness/issues/1262
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_magento_phpstan_check()`
	@classmethod
	def exec_cli(cls, args: Any) -> dict[str, Any]:
		opts = {'m_latest_root': getattr(args, 'm_latest', None), 'magento_root': getattr(args, 'magento_root', None), 'php_exe': getattr(args, 'php', None), 'phpstan_bin': getattr(args, 'phpstan', None), 'project_root': getattr(args, 'project_root', None)}
		raw_t = getattr(args, 'target', ())
		targets = list(raw_t) if isinstance(raw_t, (list, tuple)) else ([raw_t] if None is not raw_t else [])
		return cls(opts=opts).run_targets(targets, level=str(getattr(args, 'level', cls.DEFAULT_LEVEL) or cls.DEFAULT_LEVEL), memory_limit=str(getattr(args, 'memory_limit', cls.DEFAULT_MEMORY_LIMIT) or cls.DEFAULT_MEMORY_LIMIT), timeout=float(getattr(args, 'timeout', cls.DEFAULT_TIMEOUT)))
	# 2026-12-29
	# "Implement fast cached magento-phpstan-check CLI adapter":
	# https://github.com/dmitry-ai/harness/issues/1262
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_format_magento_phpstan_check()`
	# @used-by tests/121–140/134.py::T134::t4
	@staticmethod
	def format_text(res: dict[str, Any], _args: Any=None) -> str:
		lines = [f"magento-phpstan-check: {'PASS' if res.get('valid') else 'FAIL'} ({res.get('problem_count', 0)} problems, level={res.get('level', PhpStanRunner.DEFAULT_LEVEL)}, elapsed={float(res.get('elapsed_seconds', 0.0)):.3f}s)"]
		lines.extend((f"  {p['file']}:{p['line']} {p['message']}" for p in res.get('problems') or ()))
		lines.extend((f'  ERROR: {e}' for e in res.get('errors') or ()))
		return '\n'.join(lines) + '\n'
	# 2026-12-29
	# "Implement fast cached magento-phpstan-check CLI adapter":
	# https://github.com/dmitry-ai/harness/issues/1262
	# @used-by :meth:`PhpStanRunner.__run_locked()`
	# @used-by tests/121–140/134.py::T134::t10
	# @used-by tests/121–140/134.py::T134::t11
	# @used-by tests/121–140/134.py::T134::t13
	# @used-by tests/121–140/134.py::T134::t2
	# @used-by tests/121–140/134.py::T134::t8
	@classmethod
	def write_neon_config(cls, cache_dir: Path | str, magento_root: Path | str, *, scan_dirs: Sequence[Path | str]=()) -> Path:
		cdir, m_root = (Path(cache_dir).resolve(), Path(magento_root).resolve())
		(cdir / 'tmp').mkdir(parents=True, exist_ok=True)
		neon_p = cdir / 'phpstan.neon'
		# 2026-12-31
		# "Adapt PhpStanRunner for isolated mage2pro worktree analysis":
		# https://github.com/dmitry-ai/harness/issues/1451
		raw = cls.__build_neon_text(cdir, m_root, tuple((Path(p) for p in scan_dirs))).encode('utf-8')
		if (not neon_p.is_file()) or neon_p.read_bytes() != raw:
			dfh_replace_bytes(neon_p, raw)
		return neon_p