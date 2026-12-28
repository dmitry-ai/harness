# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
from Df.Harness.Idea.IdeaModels import IdeaModels
from Df.Harness.Idea.JvmMacroVerifier import JvmMacroVerifier
from Df.Harness.Idea.ProjectDetector import ProjectDetector
from Df.Harness.Idea.PropertiesResolver import PropertiesResolver
from Df.Harness.lib.storage import dfh_locked
import json
import os
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
# 2026-12-27
# "Implement IdeaPhpInspectionRunner CLI verifier":
# https://github.com/dmitry-ai/harness/issues/1094
class IdeaPhpInspectionRunner:
	DEFAULT_DF_IDEA_JAR = JvmMacroVerifier.DEFAULT_DF_IDEA_JAR
	DEFAULT_JB_BASE = Path('C:/Program Files/JetBrains')
	# 2026-12-28
	# "Update IdeaPhpInspectionRunner DEFAULT_M_LATEST to C:/work/m":
	# https://github.com/dmitry-ai/harness/issues/1191
	DEFAULT_M_LATEST = Path('C:/work/m')
	DEFAULT_RUNNER = staticmethod(subprocess.run)
	DEFAULT_TIMEOUT = 600.0
	SEVERITY_RANK = {'ERROR': 5, 'INFO': 2, 'INFORMATION': 1, 'TYPO': 1, 'WARNING': 4, 'WEAK WARNING': 3}
	__DESC_NAMES = frozenset({'.descriptions.json', '.descriptions.xml'})
	__PHP_EXTS = frozenset({'.php', '.phtml'})
	__VER_RE = re.compile(r'\d+')
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.exec_cli()`
	# @used-by tests/81–100/94.py::T94::t11
	# @used-by tests/81–100/94.py::T94::t5
	# @used-by tests/81–100/94.py::T94::t6
	# @used-by tests/81–100/94.py::T94::t7
	# @used-by tests/81–100/94.py::T94::t9
	def __init__(self, *, opts: dict[str, Any] | None=None, runner_fn: Callable[..., Any] | None=None) -> None:
		self.__opts = dict(opts or {})
		self.__runner = self.DEFAULT_RUNNER if None is runner_fn else runner_fn
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.__map_filters()`
	# @used-by :meth:`IdeaPhpInspectionRunner.__map_to_m_latest()`
	@classmethod
	def __check_parity(cls, src: Path, dst: Path) -> str | None:
		bad = False
		if src.resolve() != dst.resolve():
			if src.is_file():
				bad = (not dst.is_file()) or src.read_bytes() != dst.read_bytes()
			else:
				sm, dm = (cls.__php_tree_map(src), cls.__php_tree_map(dst))
				bad = set(sm) != set(dm) or any((sm[k].read_bytes() != dm[k].read_bytes() for k in sm))
		return f'Target differs from m/latest mirror ({src.as_posix()} != {dst.as_posix()}); sync or pass --project-root' if bad else None
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.__merge_proc_result()`
	@classmethod
	def __collect_outputs(cls, out_dir: Path, ctx: dict[str, Any], min_rank: int) -> tuple[list[dict[str, Any]], list[str], bool]:
		problems, errors, has_desc = ([], [], False)
		for entry in sorted(out_dir.iterdir(), key=lambda p: p.name.lower()) if out_dir.is_dir() else ():
			if entry.is_file() and entry.name.lower() in cls.__DESC_NAMES:
				has_desc = True
			elif entry.is_file() and (not entry.name.startswith('.')):
				if '.xml' == entry.suffix.lower():
					cls.__parse_xml_report(entry, ctx, min_rank, (problems, errors))
				elif '.json' == entry.suffix.lower():
					cls.__parse_json_report(entry, ctx, min_rank, (problems, errors))
		problems.sort(key=lambda p: (p['file'].lower(), int(p['line']), p['inspection']))
		return (problems, errors, has_desc)
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.__exec_runner()`
	# @used-by :meth:`IdeaPhpInspectionRunner.__run_locked()`
	# @used-by :meth:`IdeaPhpInspectionRunner.run_target()`
	@staticmethod
	def __empty_result(errors: list[str], *, cmd: list[str] | None=None, exit_code: int=2, min_severity: str='WARNING') -> dict[str, Any]:
		return {'command': list(cmd or ()), 'errors': list(errors), 'exit_code': exit_code, 'idea_exit_code': None, 'instance_dir': '', 'min_severity': min_severity, 'php_tool_count': 0, 'problem_count': 0, 'problems': [], 'profile_xml': '', 'valid': False, 'workspace_root': ''}
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.__run_locked()`
	def __exec_runner(self, plan: dict[str, Any], ctx: dict[str, Any], min_severity: str, timeout: float) -> dict[str, Any]:
		# 2026-12-27
		# "Use native idea.exe launcher with isolated vmoptions in IdeaPhpInspectionRunner":
		# https://github.com/dmitry-ai/harness/issues/1124
		exe = plan['inspect_bat']
		cmd = [*([str(exe), 'inspect'] if 'idea.exe' == exe.name.lower() else [str(exe)]), str(ctx['instance_dir']), str(plan['php_profile']), str(plan['out_dir']), '-d', str(ctx['scope_dir']), '-v2']
		env = {**os.environ, 'IDEA_PROPERTIES': plan['properties_file'].as_posix(), 'IDEA_VM_OPTIONS': (plan['properties_file'].parent / 'idea64.exe.vmoptions').as_posix()}
		try:
			proc = self.__runner(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', env=env, timeout=timeout, check=False)
		except (subprocess.TimeoutExpired, TimeoutError) as exc:
			r = self.__empty_result([f'IntelliJ inspect.bat timed out after {timeout:.1f}s: {exc}'], cmd=cmd, exit_code=124, min_severity=min_severity)
		except OSError as exc:
			r = self.__empty_result([f'Failed to launch inspect.bat: {exc}'], cmd=cmd, min_severity=min_severity)
		else:
			r = self.__merge_proc_result(proc, cmd, (plan, ctx), min_severity)
		return r
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.__record_problem()`
	@staticmethod
	def __expand_problem_file(raw_file: str, ctx: dict[str, Any]) -> Path | None:
		clean = str(raw_file or '').strip()
		if clean.startswith('file:///') and 10 <= len(clean) and ':' == clean[9]:
			clean = 'file://' + clean[8:]
		try:
			r: Path | None = PropertiesResolver.expand_url(clean, IdeaModels.MacroDirs(base_dir=ctx['workspace_root'], project_dir=ctx['instance_dir'], props_dir=ctx['workspace_root'] / '.idea'), ctx['idea_macros']).resolve() if clean else None
		except (OSError, ValueError):
			r = None
		return r
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.build_php_only_profile()`
	@staticmethod
	def __filter_profile_tree(root: ET.Element) -> int:
		root.attrib['is_locked'] = 'true'
		cnt = 0
		for el in root.iter('inspection_tool'):
			keep = 'php' in str(el.attrib.get('class') or '').lower() and 'true' == str(el.attrib.get('enabled') or '').lower()
			el.attrib['enabled'] = 'true' if keep else 'false'
			if (not keep) and 'enabled_by_default' in el.attrib:
				el.attrib['enabled_by_default'] = 'false'
			cnt += int(keep)
		return cnt
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.__route_workspace()`
	@staticmethod
	def __find_enclosing_workspace(tpath: Path) -> Any:
		base = tpath if tpath.is_dir() else tpath.parent
		return next((pctx for c in (base, *base.parents) if (c / '.idea').is_dir() and (pctx := ProjectDetector.detect_context(c)).existing_instances), None)
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.__route_workspace()`
	@staticmethod
	def __find_mage2pro_pkg(tpath: Path) -> tuple[Path, str] | None:
		base = tpath if tpath.is_dir() else tpath.parent
		return next(((c, n.split('/', 1)[1]) for c in (base, *base.parents) if (n := str((ComposerModuleLocator.read_manifest(c) or {}).get('name') or '').strip()).lower().startswith('mage2pro/')), None)
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.__record_problem()`
	@classmethod
	def __is_in_scope(cls, fpath: Path, ctx: dict[str, Any]) -> bool:
		is_php = fpath.suffix.lower() in cls.__PHP_EXTS
		targets: tuple[Path, ...] = ctx['target_files']
		return any((fpath.as_posix().lower() == t.as_posix().lower() or (t.is_dir() and is_php and fpath.is_relative_to(t)) for t in targets)) if targets else (is_php and fpath.is_relative_to(ctx['scope_dir']))
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.__map_to_m_latest()`
	# @used-by :meth:`IdeaPhpInspectionRunner.__route_workspace()`
	# @used-by :meth:`IdeaPhpInspectionRunner.resolve_context()`
	@staticmethod
	def __make_ctx(pctx: Any, mapped: Path, file_filters: Sequence[Path]) -> dict[str, Any]:
		if file_filters:
			tfiles = tuple((p.resolve() for p in file_filters))
			scope = Path(os.path.commonpath([str(p.parent if p.is_file() else p) for p in tfiles])).resolve()
		else:
			tfiles, scope = ((mapped.resolve(),), mapped.parent.resolve()) if mapped.is_file() else ((), mapped.resolve())
		return {'idea_macros': dict(pctx.idea_macros), 'instance_dir': pctx.existing_instances[0].resolve(), 'scope_dir': scope, 'target_files': tfiles, 'workspace_root': pctx.root.resolve()}
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.__map_to_m_latest()`
	@classmethod
	def __map_filters(cls, pkg_dir: Path, mirror_pkg: Path, filters: Sequence[Path]) -> tuple[list[Path], list[str]]:
		mapped_f, errs = ([], [])
		for sf in filters:
			if not sf.is_relative_to(pkg_dir):
				errs.append(f'Filter path escapes package {pkg_dir.as_posix()}: {sf.as_posix()}')
			else:
				df = (mirror_pkg / sf.relative_to(pkg_dir)).resolve()
				if None is not (perr := cls.__check_parity(sf, df)):
					errs.append(perr)
				mapped_f.append(df)
		return (mapped_f, errs)
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.__route_workspace()`
	@classmethod
	def __map_to_m_latest(cls, found: tuple[Path, str], tpath: Path, m_latest_root: Path | str | None, filters: Sequence[Path]) -> tuple[dict[str, Any] | None, list[str], bool]:
		pkg_dir, subpkg = found
		pctx = ProjectDetector.detect_context(cls.DEFAULT_M_LATEST if None is m_latest_root else m_latest_root)
		m_dir = cls.__resolve_magento_dir(pctx)
		mirror_pkg = (m_dir / 'vendor/mage2pro' / subpkg).resolve() if None is not m_dir and pctx.existing_instances else None
		mapped = (mirror_pkg / tpath.relative_to(pkg_dir)).resolve() if None is not mirror_pkg else None
		if None is mirror_pkg or None is mapped or (not mapped.exists()):
			r: tuple[dict[str, Any] | None, list[str], bool] = (None, [f'Mirror for mage2pro/{subpkg} not found under {(m_dir or pctx.root).as_posix()}'], False)
		elif filters:
			remapped, ferrs = cls.__map_filters(pkg_dir, mirror_pkg, filters)
			r = (None, ferrs, True) if ferrs else (cls.__make_ctx(pctx, mapped, remapped), [], True)
		else:
			perr = cls.__check_parity(tpath, mapped)
			r = (None, [perr], True) if None is not perr else (cls.__make_ctx(pctx, mapped, ()), [], True)
		return r
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.__exec_runner()`
	@classmethod
	def __merge_proc_result(cls, proc: Any, cmd: list[str], bundle: tuple[dict[str, Any], dict[str, Any]], min_severity: str) -> dict[str, Any]:
		plan, ctx, rc = (bundle[0], bundle[1], int(getattr(proc, 'returncode', 2)))
		problems, errors, has_desc = cls.__collect_outputs(plan['out_dir'], ctx, cls.SEVERITY_RANK[min_severity])
		if 0 != rc:
			tail = (str(getattr(proc, 'stderr', '') or '') or str(getattr(proc, 'stdout', '') or '')).strip()[:240]
			errors.append(f'IntelliJ inspect.bat exited with code {rc}: {tail}' if tail else f'IntelliJ inspect.bat exited with code {rc}')
		elif not has_desc:
			errors.append('IntelliJ inspect.bat produced no .descriptions artifact in output directory')
		valid = 0 == rc and (not errors) and (not problems)
		return {'command': cmd, 'errors': errors, 'exit_code': rc if 0 != rc else (0 if valid else 2), 'idea_exit_code': rc, 'instance_dir': ctx['instance_dir'].as_posix(), 'min_severity': min_severity, 'php_tool_count': plan['php_tool_count'], 'problem_count': len(problems), 'problems': problems, 'profile_xml': plan['php_profile'].as_posix(), 'valid': valid, 'workspace_root': ctx['workspace_root'].as_posix()}
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.__collect_outputs()`
	@classmethod
	def __parse_json_report(cls, path: Path, ctx: dict[str, Any], min_rank: int, acc: tuple[list[dict[str, Any]], list[str]]) -> None:
		try:
			data = json.loads(path.read_text(encoding='utf-8-sig'))
		except (OSError, ValueError) as exc:
			acc[1].append(f'Invalid JSON inspection report {path.name}: {exc}')
		else:
			for it in (data.get('problems') or () if isinstance(data, dict) else ()):
				if isinstance(it, dict):
					pc = it.get('problem_class') if isinstance(it.get('problem_class'), dict) else {}
					cls.__record_problem({'description': str(it.get('description') or ''), 'file': str(it.get('file') or ''), 'inspection': str(pc.get('id') or path.stem), 'line': it.get('line', 0), 'severity': str(pc.get('severity') or 'WARNING')}, ctx, min_rank, acc)
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.__collect_outputs()`
	@classmethod
	def __parse_xml_report(cls, path: Path, ctx: dict[str, Any], min_rank: int, acc: tuple[list[dict[str, Any]], list[str]]) -> None:
		try:
			root = ET.parse(path).getroot()
		except (ET.ParseError, OSError) as exc:
			acc[1].append(f'Invalid XML inspection report {path.name}: {exc}')
		else:
			for el in root.findall('.//problem'):
				pc = el.find('problem_class')
				cls.__record_problem({'description': str(el.findtext('description') or ''), 'file': str(el.findtext('file') or ''), 'inspection': str((pc.attrib.get('id') if None is not pc else None) or path.stem), 'line': el.findtext('line') or 0, 'severity': str((pc.attrib.get('severity') if None is not pc else None) or 'WARNING')}, ctx, min_rank, acc)
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.__check_parity()`
	@classmethod
	def __php_tree_map(cls, root: Path) -> dict[str, Path]:
		return {p.relative_to(root).as_posix().lower(): p for p in root.rglob('*') if p.is_file() and p.suffix.lower() in cls.__PHP_EXTS} if root.is_dir() else {}
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.__parse_json_report()`
	# @used-by :meth:`IdeaPhpInspectionRunner.__parse_xml_report()`
	@classmethod
	def __record_problem(cls, rec: dict[str, Any], ctx: dict[str, Any], min_rank: int, acc: tuple[list[dict[str, Any]], list[str]]) -> None:
		sev = str(rec.get('severity') or 'WARNING').strip().upper().replace('_', ' ')
		if min_rank <= cls.SEVERITY_RANK.get(sev, 4):
			raw_f = str(rec.get('file') or '').strip()
			fpath = cls.__expand_problem_file(raw_f, ctx)
			if None is fpath:
				acc[1].append(f'Unresolvable inspection problem file URI: {raw_f!r}')
			elif cls.__is_in_scope(fpath, ctx):
				acc[0].append({'description': str(rec.get('description') or '').strip(), 'file': fpath.as_posix(), 'inspection': str(rec.get('inspection') or '').strip(), 'line': int(ln) if (ln := str(rec.get('line') or '0').strip()).isdigit() else 0, 'severity': sev})
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.resolve_context()`
	@staticmethod
	def __resolve_filters(tpath: Path, file_filters: Sequence[Path | str]) -> tuple[list[Path], list[str]]:
		base = tpath if tpath.is_dir() else tpath.parent
		paths = [Path(f).resolve() if Path(f).is_absolute() else (base / f).resolve() for f in file_filters]
		return (paths, [f'Filter path not found: {p.as_posix()}' for p in paths if not p.exists()])
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.__map_to_m_latest()`
	@staticmethod
	def __resolve_magento_dir(pctx: Any) -> Path | None:
		inst = pctx.existing_instances[0] if pctx.existing_instances else None
		return PropertiesResolver.expand_url('file://$df.m$', IdeaModels.MacroDirs(base_dir=pctx.root, project_dir=inst, props_dir=pctx.root / '.idea'), pctx.idea_macros) if None is not inst and 'df.m' in pctx.idea_macros else (pctx.website_roots[0] if pctx.website_roots else None)
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.run_target()`
	def __resolve_tool_paths(self, has_macros: bool) -> tuple[dict[str, Path | None], list[str]]:
		o, appd = (self.__opts, self.find_appdata_idea_dir(self.__opts.get('appdata')))
		def_prof, def_plug = (None, None) if None is appd else (appd / 'inspection/dfediuk.xml', appd / 'plugins')
		getp = lambda k, fb: Path(o[k]).resolve() if None is not o.get(k) else fb
		ibat, prof, plug = (getp('inspect_bat', self.find_inspect_bat(o.get('jb_base'))), getp('profile_xml', def_prof), getp('plugins_dir', def_plug))
		jar = getp('df_idea_jar', self.DEFAULT_DF_IDEA_JAR if self.DEFAULT_DF_IDEA_JAR.is_file() else None)
		checks = [('inspect.bat', ibat, Path.is_file), ('dfediuk.xml profile', prof, Path.is_file), ('IDEA plugins dir', plug, Path.is_dir)]
		if has_macros or None is not o.get('df_idea_jar'):
			checks.append(('df-idea.jar', jar, Path.is_file))
		return ({'df_idea_jar': jar, 'inspect_bat': ibat, 'plugins_dir': plug, 'profile_xml': prof}, [f'Required {lbl} not found: {p}' for lbl, p, chk in checks if None is p or (not chk(p))])
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.resolve_context()`
	@classmethod
	def __route_workspace(cls, tpath: Path, m_latest_root: Path | str | None, filters: Sequence[Path]) -> tuple[dict[str, Any] | None, list[str]]:
		found = cls.__find_mage2pro_pkg(tpath)
		m_ctx, m_errs, has_mirror = cls.__map_to_m_latest(found, tpath, m_latest_root, filters) if None is not found else (None, [], False)
		if has_mirror:
			r: tuple[dict[str, Any] | None, list[str]] = (m_ctx, m_errs)
		else:
			enc = cls.__find_enclosing_workspace(tpath)
			r = (cls.__make_ctx(enc, tpath, filters), []) if None is not enc else (None, m_errs or [f'No IntelliJ IDEA workspace found for {tpath.as_posix()}'])
		return r
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.run_target()`
	def __run_locked(self, iso_dir: Path, paths: dict[str, Path | None], ctx: dict[str, Any], cfg: tuple[str, float]) -> dict[str, Any]:
		sev, timeout = cfg
		try:
			with dfh_locked(iso_dir / '.inspect.lock', timeout=timeout):
				prop_p, php_prof = (self.write_isolated_properties(iso_dir, paths['plugins_dir'], paths['df_idea_jar']), iso_dir / 'dfediuk-php-only.xml')
				cnt, perrs = self.build_php_only_profile(paths['profile_xml'], php_prof)
				with tempfile.TemporaryDirectory(dir=iso_dir / 'output') as out_td:
					r = self.__empty_result(perrs, min_severity=sev) if perrs else self.__exec_runner({'inspect_bat': paths['inspect_bat'], 'out_dir': Path(out_td), 'php_profile': php_prof, 'php_tool_count': cnt, 'properties_file': prop_p}, ctx, sev, timeout)
		except TimeoutError as exc:
			r = self.__empty_result([f'Timed out waiting for IDEA inspection lock: {exc}'], exit_code=124, min_severity=sev)
		return r
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.__run_locked()`
	# @used-by tests/81–100/94.py::T94::t2
	@classmethod
	def build_php_only_profile(cls, src_xml: Path | str, dst_xml: Path | str) -> tuple[int, list[str]]:
		src, dst = (Path(src_xml).resolve(), Path(dst_xml).resolve())
		try:
			tree = ET.parse(src)
		except (ET.ParseError, OSError) as exc:
			r: tuple[int, list[str]] = (0, [f'Failed to parse inspection profile {src.as_posix()}: {exc}'])
		else:
			root = tree.getroot()
			cnt = cls.__filter_profile_tree(root) if 'profile' == root.tag else -1
			if 0 < cnt:
				dst.parent.mkdir(parents=True, exist_ok=True)
				tree.write(dst, encoding='utf-8', xml_declaration=True)
			r = (cnt, []) if 0 < cnt else (0, [f'Expected <profile> root in {src.as_posix()}, got <{root.tag}>' if -1 == cnt else f'No enabled PHP inspection tools found in {src.as_posix()}'])
		return r
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_magento_idea_inspect()`
	@classmethod
	def exec_cli(cls, args: Any) -> dict[str, Any]:
		opts = {'df_idea_jar': getattr(args, 'df_idea_jar', None), 'inspect_bat': getattr(args, 'inspect_bat', None), 'm_latest_root': getattr(args, 'm_latest', None), 'plugins_dir': getattr(args, 'plugins_dir', None), 'profile_xml': getattr(args, 'profile_xml', None), 'project_root': getattr(args, 'project_root', None)}
		return cls(opts=opts).run_target(args.target, file_filters=tuple(getattr(args, 'file', None) or ()), min_severity=str(getattr(args, 'min_severity', 'WARNING') or 'WARNING'), timeout=float(getattr(args, 'timeout', cls.DEFAULT_TIMEOUT)))
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.__resolve_tool_paths()`
	# @used-by tests/81–100/94.py::T94::t9
	@classmethod
	def find_appdata_idea_dir(cls, appdata: Path | str | None=None) -> Path | None:
		raw = str(os.environ.get('APPDATA', '') if None is appdata else appdata).strip()
		base = (Path(raw).resolve() / 'JetBrains') if raw else None
		cands = sorted(base.glob('IntelliJIdea*'), key=lambda d: ((d / 'inspection/dfediuk.xml').is_file(), tuple((int(t) for t in cls.__VER_RE.findall(d.name))), d.name), reverse=True) if None is not base and base.is_dir() else []
		return next((d for d in cands if d.is_dir()), None)
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.__resolve_tool_paths()`
	# @used-by tests/81–100/94.py::T94::t11
	# @used-by tests/81–100/94.py::T94::t4
	@classmethod
	def find_inspect_bat(cls, jb_base: Path | str | None=None) -> Path | None:
		base = Path(cls.DEFAULT_JB_BASE if None is jb_base else jb_base).resolve()
		# 2026-12-27
		# "Use native idea.exe launcher with isolated vmoptions in IdeaPhpInspectionRunner":
		# https://github.com/dmitry-ai/harness/issues/1124
		cands = [d / 'bin/idea.exe' if (d / 'bin/idea.exe').is_file() else d / 'bin/inspect.bat' for d in base.glob('IntelliJ IDEA*') if d.is_dir() and ((d / 'bin/idea.exe').is_file() or (d / 'bin/inspect.bat').is_file())] if base.is_dir() else []
		cands.sort(key=lambda p: (tuple((int(t) for t in cls.__VER_RE.findall(p.parents[1].name))), p.parents[1].name), reverse=True)
		return cands[0] if cands else None
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_format_magento_idea_inspect()`
	# @used-by tests/81–100/94.py::T94::t6
	@staticmethod
	def format_text(res: dict[str, Any], _args: Any=None) -> str:
		lines = [f"magento-idea-inspect: {'PASS' if res.get('valid') else 'FAIL'} ({res.get('problem_count', 0)} problems, min_severity={res.get('min_severity', 'WARNING')})"]
		lines.extend((f"  [{p['severity']}] {p['file']}:{p['line']} ({p['inspection']}) {p['description']}" for p in res.get('problems') or ()))
		lines.extend((f'  ERROR: {e}' for e in res.get('errors') or ()))
		return '\n'.join(lines) + '\n'
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.run_target()`
	# @used-by tests/81–100/94.py::T94::t10
	# @used-by tests/81–100/94.py::T94::t4
	# @used-by tests/81–100/94.py::T94::t8
	@classmethod
	def resolve_context(cls, target: Path | str, *, project_root: Path | str | None=None, m_latest_root: Path | str | None=None, file_filters: Sequence[Path | str]=()) -> tuple[dict[str, Any] | None, list[str]]:
		tpath = Path(target).resolve()
		filters, ferrs = cls.__resolve_filters(tpath, file_filters) if tpath.exists() else ([], [f'Inspection target not found: {tpath.as_posix()}'])
		if ferrs:
			r: tuple[dict[str, Any] | None, list[str]] = (None, ferrs)
		elif None is project_root:
			r = cls.__route_workspace(tpath, m_latest_root, filters)
		else:
			pctx = ProjectDetector.detect_context(project_root)
			r = (cls.__make_ctx(pctx, tpath, filters), []) if pctx.existing_instances else (None, [f'No IntelliJ IDEA instance found under {pctx.root.as_posix()}'])
		return r
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.exec_cli()`
	# @used-by tests/81–100/94.py::T94::t11
	# @used-by tests/81–100/94.py::T94::t5
	# @used-by tests/81–100/94.py::T94::t6
	# @used-by tests/81–100/94.py::T94::t7
	# @used-by tests/81–100/94.py::T94::t9
	def run_target(self, target: Path | str, *, file_filters: Sequence[Path | str]=(), min_severity: str='WARNING', timeout: float=DEFAULT_TIMEOUT) -> dict[str, Any]:
		sev = str(min_severity or 'WARNING').strip().upper().replace('_', ' ')
		ctx, errs = self.resolve_context(target, project_root=self.__opts.get('project_root'), m_latest_root=self.__opts.get('m_latest_root'), file_filters=file_filters) if sev in self.SEVERITY_RANK else (None, [f'Unsupported min_severity: {min_severity}'])
		if errs or None is ctx:
			r = self.__empty_result(errs, min_severity=sev)
		else:
			paths, perrs = self.__resolve_tool_paths(bool(ctx['idea_macros']))
			r = self.__empty_result(perrs, min_severity=sev) if perrs else self.__run_locked(ctx['workspace_root'] / '\ua616/data/idea-inspect' / ctx['workspace_root'].name, paths, ctx, (sev, timeout))
		return r
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.__run_locked()`
	# @used-by tests/81–100/94.py::T94::t3
	@staticmethod
	def write_isolated_properties(iso_dir: Path | str, plugins_dir: Path | str, df_idea_jar: Path | str | None=None) -> Path:
		base = Path(iso_dir).resolve()
		for sub in ('config', 'log', 'output', 'system'):
			(base / sub).mkdir(parents=True, exist_ok=True)
		lines = [f"idea.config.path={(base / 'config').as_posix()}", f"idea.system.path={(base / 'system').as_posix()}", f"idea.log.path={(base / 'log').as_posix()}", f'idea.plugins.path={Path(plugins_dir).resolve().as_posix()}', 'idea.max.intellisense.filesize=999999', *([f'plugin.path={Path(df_idea_jar).resolve().as_posix()}'] if None is not df_idea_jar and Path(df_idea_jar).is_file() else ())]
		# 2026-12-27
		# "Use native idea.exe launcher with isolated vmoptions in IdeaPhpInspectionRunner":
		# https://github.com/dmitry-ai/harness/issues/1124
		(base / 'idea64.exe.vmoptions').write_text('-Xmx4096m\n', encoding='utf-8')
		(prop_p := base / 'idea.properties').write_text('\n'.join(lines) + '\n', encoding='utf-8')
		return prop_p