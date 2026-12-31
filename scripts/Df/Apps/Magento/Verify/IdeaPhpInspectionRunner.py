# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Collection, Sequence
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Common.MagentoWorkspaceRouter import MagentoWorkspaceRouter
# 2026-12-29
# "Serialize headless IdeaPhpInspectionRunner via WorkerSemaphore.full_suite_slot":
# https://github.com/dmitry-ai/harness/issues/1269
from Df.Apps.Magento.Verify.IdeaInspectionReportParser import IdeaInspectionReportParser
from Df.Apps.Magento.Verify.IdeaPluginPruner import IdeaPluginPruner
# 2026-12-31
# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
# https://github.com/dmitry-ai/harness/issues/1442
from Df.Apps.Magento.Verify.MagentoWorktreeAnalysisSandbox import MagentoWorktreeAnalysisSandbox
from Df.Harness.Idea.JvmMacroVerifier import JvmMacroVerifier
from Df.Harness.TestRunner.WorkerSemaphore import WorkerSemaphore
from Df.Harness.lib.storage import dfh_locked
import os
import re
import subprocess
import tempfile
import time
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
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	DEFAULT_M_LATEST = MagentoWorkspaceRouter.DEFAULT_M_LATEST
	DEFAULT_RUNNER = staticmethod(subprocess.run)
	DEFAULT_TIMEOUT = 600.0
	# 2026-12-29
	# "Serialize headless IdeaPhpInspectionRunner via WorkerSemaphore.full_suite_slot":
	# https://github.com/dmitry-ai/harness/issues/1269
	SEVERITY_RANK = IdeaInspectionReportParser.SEVERITY_RANK
	__VER_RE = re.compile(r'\d+')
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.exec_cli()`
	# @used-by tests/121–140/135.py::T135::t8
	# @used-by tests/121–140/136.py::T136::t4
	# @used-by tests/181–200/200.py::T200::t4
	# @used-by tests/181–200/200.py::T200::t5
	# @used-by tests/181–200/200.py::T200::t6
	# @used-by tests/181–200/200.py::T200::t8
	# @used-by tests/181–200/200.py::T200::t9
	# @used-by tests/81–100/94.py::T94::t11
	# @used-by tests/81–100/94.py::T94::t12
	# @used-by tests/81–100/94.py::T94::t13
	# @used-by tests/81–100/94.py::T94::t5
	# @used-by tests/81–100/94.py::T94::t6
	# @used-by tests/81–100/94.py::T94::t7
	# @used-by tests/81–100/94.py::T94::t9
	def __init__(self, *, opts: dict[str, Any] | None=None, runner_fn: Callable[..., Any] | None=None, slot_ctx_fn: Callable[[float], Any] | None=None) -> None:
		self.__opts = dict(opts or {})
		self.__runner = self.DEFAULT_RUNNER if None is runner_fn else runner_fn
		# 2026-12-29
		# "Serialize headless IdeaPhpInspectionRunner via WorkerSemaphore.full_suite_slot":
		# https://github.com/dmitry-ai/harness/issues/1269
		self.__slot_ctx = (lambda t: WorkerSemaphore.full_suite_slot(timeout=t)) if None is slot_ctx_fn else slot_ctx_fn
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.__run_in_slot()`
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
	# 2026-12-29
	# "Serialize headless IdeaPhpInspectionRunner via WorkerSemaphore.full_suite_slot":
	# https://github.com/dmitry-ai/harness/issues/1269
	# @used-by :meth:`IdeaPhpInspectionRunner.__run_locked()`
	def __run_in_slot(self, iso_dir: Path, paths: dict[str, Path | None], ctx: dict[str, Any], meta: dict[str, Any]) -> dict[str, Any]:
		(iso_dir / 'output').mkdir(parents=True, exist_ok=True)
		(iso_dir / 'log').mkdir(parents=True, exist_ok=True)
		with tempfile.TemporaryDirectory(dir=iso_dir / 'output') as out_td, tempfile.TemporaryDirectory(dir=iso_dir / 'log') as log_td:
			prop_p = self.write_isolated_properties(iso_dir, paths['plugins_dir'], paths['df_idea_jar'], log_dir=Path(log_td))
			rem_slot = meta['deadline'] - time.monotonic()
			if 0.0 >= rem_slot:
				raise TimeoutError('IDEA inspection timeout budget exhausted before acquiring host worker slot')
			with self.__slot_ctx(rem_slot):
				rem_run = meta['deadline'] - time.monotonic()
				if 0.0 >= rem_run:
					raise TimeoutError('IDEA inspection timeout budget exhausted while waiting for host worker slot')
				r = self.__exec_runner({'inspect_bat': paths['inspect_bat'], 'log_dir': Path(log_td), 'out_dir': Path(out_td), 'php_profile': meta['php_profile'], 'php_tool_count': meta['php_tool_count'], 'properties_file': prop_p}, ctx, meta['sev'], rem_run)
		return r
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.run_target()`
	def __run_locked(self, iso_dir: Path, paths: dict[str, Path | None], ctx: dict[str, Any], cfg: tuple[str, float]) -> dict[str, Any]:
		sev, timeout = cfg
		# 2026-12-29
		# "Serialize headless IdeaPhpInspectionRunner via WorkerSemaphore.full_suite_slot":
		# https://github.com/dmitry-ai/harness/issues/1269
		deadline = time.monotonic() + max(0.0, float(timeout))
		try:
			with dfh_locked(iso_dir / '.inspect.lock', timeout=timeout):
				php_prof = iso_dir / 'dfediuk-php-only.xml'
				# 2026-12-31
				# "Filter IDEA inspection profiles by com.jetbrains.php and SQL descriptors":
				# https://github.com/dmitry-ai/harness/issues/1449
				allowed = IdeaPluginPruner.php_and_sql_inspection_ids(paths['inspect_bat'], paths['plugins_dir'], df_idea_jar=paths['df_idea_jar'])
				cnt, perrs = self.build_php_only_profile(paths['profile_xml'], php_prof, allowed_tools=allowed)
				# 2026-12-29
				# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
				# https://github.com/dmitry-ai/harness/issues/1264
				pruned = {'active': False, 'errors': []} if perrs else IdeaPluginPruner.prepare_disabled_plugins(iso_dir / 'config', paths['inspect_bat'], paths['plugins_dir'], {'df_idea_jar': paths['df_idea_jar'], 'profile_xml': php_prof})
				all_errs = [*perrs, *pruned['errors']]
				if all_errs:
					r = self.__empty_result(all_errs, min_severity=sev)
				else:
					# 2026-12-29
					# "Serialize headless IdeaPhpInspectionRunner via WorkerSemaphore.full_suite_slot":
					# https://github.com/dmitry-ai/harness/issues/1269
					# 2026-12-31
					# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
					# https://github.com/dmitry-ai/harness/issues/1442
					eff_ctx = self.__apply_worktree_sandbox(ctx)
					r = self.__run_in_slot(iso_dir, paths, eff_ctx, {'deadline': deadline, 'php_profile': php_prof, 'php_tool_count': cnt, 'sev': sev})
		except TimeoutError as exc:
			r = self.__empty_result([f'Timed out waiting for IDEA inspection lock or host worker slot: {exc}'], exit_code=124, min_severity=sev)
		return r
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.exec_cli()`
	# @used-by tests/121–140/135.py::T135::t8
	# @used-by tests/121–140/136.py::T136::t4
	# @used-by tests/181–200/200.py::T200::t4
	# @used-by tests/181–200/200.py::T200::t5
	# @used-by tests/181–200/200.py::T200::t6
	# @used-by tests/181–200/200.py::T200::t8
	# @used-by tests/181–200/200.py::T200::t9
	# @used-by tests/81–100/94.py::T94::t11
	# @used-by tests/81–100/94.py::T94::t12
	# @used-by tests/81–100/94.py::T94::t13
	# @used-by tests/81–100/94.py::T94::t5
	# @used-by tests/81–100/94.py::T94::t6
	# @used-by tests/81–100/94.py::T94::t7
	# @used-by tests/81–100/94.py::T94::t9
	def run_target(self, target: Path | str, *, file_filters: Sequence[Path | str]=(), min_severity: str='WARNING', timeout: float=DEFAULT_TIMEOUT) -> dict[str, Any]:
		sev = str(min_severity or 'WARNING').strip().upper().replace('_', ' ')
		ctx, errs = self.resolve_context(target, project_root=self.__opts.get('project_root'), m_latest_root=self.__opts.get('m_latest_root'), file_filters=file_filters) if sev in self.SEVERITY_RANK else (None, [f'Unsupported min_severity: {min_severity}'])
		if errs or None is ctx:
			r = self.__empty_result(errs, min_severity=sev)
		# 2026-12-31
		# "Reject empty PHP file scopes in IdeaPhpInspectionRunner":
		# https://github.com/dmitry-ai/harness/issues/1450
		elif not self.__has_target_php_files(ctx):
			r = self.__empty_result([f"No target PHP files (.php/.phtml) found in inspection scope: {Path(ctx['scope_dir']).as_posix()}"], min_severity=sev)
		else:
			paths, perrs = self.__resolve_tool_paths(bool(ctx['idea_macros']))
			r = self.__empty_result(perrs, min_severity=sev) if perrs else self.__run_locked(ctx['workspace_root'] / '\ua616/data/idea-inspect' / ctx['workspace_root'].name, paths, ctx, (sev, timeout))
		return r
	# 2026-12-31
	# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
	# https://github.com/dmitry-ai/harness/issues/1442
	# @used-by :meth:`IdeaPhpInspectionRunner.__run_locked()`
	@staticmethod
	def __apply_worktree_sandbox(ctx: dict[str, Any]) -> dict[str, Any]:
		ov, m_root, inst = (ctx.get('worktree_overlay'), ctx.get('magento_root'), ctx.get('instance_dir'))
		if None is not ov and None is not m_root and None is not inst:
			sb = MagentoWorktreeAnalysisSandbox.prepare_idea_sandbox(ctx['workspace_root'], inst, m_root, ov)
			r = {**ctx, 'instance_dir': sb['sandbox_instance_dir']}
		else:
			r = ctx
		return r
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
	# @used-by :meth:`IdeaPhpInspectionRunner.build_php_only_profile()`
	@staticmethod
	def __filter_profile_tree(root: ET.Element, allowed_tools: Collection[str] | None=None) -> int:
		root.attrib['is_locked'] = 'true'
		cnt = 0
		for el in root.iter('inspection_tool'):
			# 2026-12-31
			# "Filter IDEA inspection profiles by com.jetbrains.php and SQL descriptors":
			# https://github.com/dmitry-ai/harness/issues/1449
			cname = str(el.attrib.get('class') or '').strip()
			matched = cname in allowed_tools if None is not allowed_tools else ('php' in cname.lower() or cname.lower().startswith(('sql', 'mysql')))
			keep = matched and 'true' == str(el.attrib.get('enabled') or '').lower()
			el.attrib['enabled'] = 'true' if keep else 'false'
			if (not keep) and 'enabled_by_default' in el.attrib:
				el.attrib['enabled_by_default'] = 'false'
			cnt += int(keep)
		return cnt
	# 2026-12-31
	# "Reject empty PHP file scopes in IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1450
	# @used-by :meth:`IdeaPhpInspectionRunner.run_target()`
	@staticmethod
	def __has_target_php_files(ctx: dict[str, Any]) -> bool:
		exts, skip = (frozenset({'.php', '.phtml'}), frozenset({'.git', 'generated', 'node_modules', 'var', 'vendor'}))
		roots = tuple(ctx.get('target_files') or ()) or (Path(ctx['scope_dir']).resolve(),)
		# @used-by :meth:`IdeaPhpInspectionRunner.__has_target_php_files()`
		def _dir_has_php(d: Path) -> bool:
			hit = False
			for _, dirs, files in os.walk(d):
				dirs[:] = [x for x in dirs if x not in skip]
				if any((Path(fn).suffix.lower() in exts for fn in files)):
					hit = True
					break
			return hit
		return any(((rt.is_file() and rt.suffix.lower() in exts) or (rt.is_dir() and _dir_has_php(rt)) for rt in roots))
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.__exec_runner()`
	@classmethod
	def __merge_proc_result(cls, proc: Any, cmd: list[str], bundle: tuple[dict[str, Any], dict[str, Any]], min_severity: str) -> dict[str, Any]:
		plan, ctx, rc = (bundle[0], bundle[1], int(getattr(proc, 'returncode', 2)))
		# 2026-12-29
		# "Serialize headless IdeaPhpInspectionRunner via WorkerSemaphore.full_suite_slot":
		# https://github.com/dmitry-ai/harness/issues/1269
		problems, errors, has_desc = IdeaInspectionReportParser.collect_outputs(plan['out_dir'], ctx, cls.SEVERITY_RANK[min_severity])
		if 0 != rc:
			tail = (str(getattr(proc, 'stderr', '') or '') or str(getattr(proc, 'stdout', '') or '')).strip()[:240]
			errors.append(f'IntelliJ inspect.bat exited with code {rc}: {tail}' if tail else f'IntelliJ inspect.bat exited with code {rc}')
		elif not has_desc:
			errors.append('IntelliJ inspect.bat produced no .descriptions artifact in output directory')
		# 2026-12-29
		# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
		# https://github.com/dmitry-ai/harness/issues/1264
		if 0 == rc and None is not plan.get('log_dir'):
			errors.extend(IdeaPluginPruner.verify_php_plugin_loaded(plan['log_dir']))
		valid = 0 == rc and (not errors) and (not problems)
		# 2026-12-31
		# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
		# https://github.com/dmitry-ai/harness/issues/1442
		cls.__record_receipt(ctx, min_severity, valid)
		return {'command': cmd, 'errors': errors, 'exit_code': rc if 0 != rc else (0 if valid else 2), 'idea_exit_code': rc, 'instance_dir': ctx['instance_dir'].as_posix(), 'min_severity': min_severity, 'php_tool_count': plan['php_tool_count'], 'problem_count': len(problems), 'problems': problems, 'profile_xml': plan['php_profile'].as_posix(), 'valid': valid, 'workspace_root': ctx['workspace_root'].as_posix()}
	# 2026-12-31
	# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
	# https://github.com/dmitry-ai/harness/issues/1442
	# @used-by :meth:`IdeaPhpInspectionRunner.__merge_proc_result()`
	@staticmethod
	def __record_receipt(ctx: dict[str, Any], min_severity: str, valid: bool) -> None:
		# 2026-12-31
		# "Support per-file Magento verification receipts in release and close gates":
		# https://github.com/dmitry-ai/harness/issues/1472
		if valid:
			payload = {'min_severity': min_severity, 'problem_count': 0, 'valid': True}
			tfiles = tuple(ctx.get('target_files') or ())
			if tfiles:
				MagentoWorktreeAnalysisSandbox.write_file_receipts(ctx['workspace_root'], 'magento_idea_inspect', tfiles, payload)
			else:
				ov, scope = (ctx.get('worktree_overlay'), Path(ctx['scope_dir']).resolve())
				wt_raw = ov.get('worktree_root') if isinstance(ov, dict) else None
				wt_root = Path(wt_raw).resolve() if wt_raw else None
				is_full = (scope == wt_root) if None is not wt_root else (scope / 'composer.json').is_file()
				if is_full:
					MagentoWorktreeAnalysisSandbox.write_receipt(ctx['workspace_root'], 'magento_idea_inspect', wt_root or scope, payload)
				else:
					MagentoWorktreeAnalysisSandbox.write_file_receipts(ctx['workspace_root'], 'magento_idea_inspect', (scope,), payload)
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.__run_locked()`
	# @used-by tests/121–140/136.py::T136::t8
	# @used-by tests/121–140/136.py::T136::t9
	# @used-by tests/81–100/94.py::T94::t2
	@classmethod
	def build_php_only_profile(cls, src_xml: Path | str, dst_xml: Path | str, *, allowed_tools: Collection[str] | None=None) -> tuple[int, list[str]]:
		src, dst = (Path(src_xml).resolve(), Path(dst_xml).resolve())
		try:
			tree = ET.parse(src)
		except (ET.ParseError, OSError) as exc:
			r: tuple[int, list[str]] = (0, [f'Failed to parse inspection profile {src.as_posix()}: {exc}'])
		else:
			root = tree.getroot()
			# 2026-12-31
			# "Filter IDEA inspection profiles by com.jetbrains.php and SQL descriptors":
			# https://github.com/dmitry-ai/harness/issues/1449
			cnt = cls.__filter_profile_tree(root, allowed_tools) if 'profile' == root.tag else -1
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
	# @used-by tests/121–140/133.py::T133::t4
	# @used-by tests/81–100/94.py::T94::t10
	# @used-by tests/81–100/94.py::T94::t13
	# @used-by tests/81–100/94.py::T94::t4
	# @used-by tests/81–100/94.py::T94::t8
	@classmethod
	def resolve_context(cls, target: Path | str, *, project_root: Path | str | None=None, m_latest_root: Path | str | None=None, file_filters: Sequence[Path | str]=()) -> tuple[dict[str, Any] | None, list[str]]:
		# 2026-12-29
		# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
		# https://github.com/dmitry-ai/harness/issues/1256
		eff_ml = cls.DEFAULT_M_LATEST if None is m_latest_root else m_latest_root
		return MagentoWorkspaceRouter.resolve_context(target, project_root=project_root, m_latest_root=eff_ml, file_filters=file_filters)
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`IdeaPhpInspectionRunner.__run_in_slot()`
	# @used-by tests/81–100/94.py::T94::t3
	@staticmethod
	def write_isolated_properties(iso_dir: Path | str, plugins_dir: Path | str, df_idea_jar: Path | str | None=None, *, log_dir: Path | str | None=None) -> Path:
		base = Path(iso_dir).resolve()
		for sub in ('config', 'log', 'output', 'system'):
			(base / sub).mkdir(parents=True, exist_ok=True)
		# 2026-12-29
		# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
		# https://github.com/dmitry-ai/harness/issues/1264
		eff_log = Path(log_dir).resolve() if None is not log_dir else (base / 'log')
		lines = [f"idea.config.path={(base / 'config').as_posix()}", f"idea.system.path={(base / 'system').as_posix()}", f'idea.log.path={eff_log.as_posix()}', f'idea.plugins.path={Path(plugins_dir).resolve().as_posix()}', 'idea.max.intellisense.filesize=999999', *([f'plugin.path={Path(df_idea_jar).resolve().as_posix()}'] if None is not df_idea_jar and Path(df_idea_jar).is_file() else ())]
		# 2026-12-27
		# "Use native idea.exe launcher with isolated vmoptions in IdeaPhpInspectionRunner":
		# https://github.com/dmitry-ai/harness/issues/1124
		(base / 'idea64.exe.vmoptions').write_text('-Xmx4096m\n', encoding='utf-8')
		(prop_p := base / 'idea.properties').write_text('\n'.join(lines) + '\n', encoding='utf-8')
		return prop_p