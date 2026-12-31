# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable
from pathlib import Path
from typing import Any
from Df.Harness.Idea.IdeaModels import IdeaModels
from Df.Harness.Idea.InstanceXmlBuilder import InstanceXmlBuilder
from Df.Harness.Idea.Profile.BaseProfile import BaseProfile
from Df.Harness.Idea.ProfileRegistry import ProfileRegistry
from Df.Harness.Idea.ProjectContext import ProjectContext
from Df.Harness.Idea.ProjectDetector import ProjectDetector
from Df.Harness.Idea.PropertiesResolver import PropertiesResolver
from Df.Harness.Idea.WorkspaceAuditor import WorkspaceAuditor
from Df.Harness.Idea.WorkspaceXmlBuilder import WorkspaceXmlBuilder
# 2026-12-31
# "Make IDEA WorkspaceGenerator writes atomic with preimage rollback":
# https://github.com/dmitry-ai/harness/issues/1452
from Df.Harness.lib.storage import dfh_replace_bytes
# 2026-12-31
# "Enforce bidirectional V2 IDEA root zone visibility invariant":
# https://github.com/dmitry-ai/harness/issues/1555
import os
import subprocess
# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
class WorkspaceGenerator:
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`Df.Harness.Idea.IdeaCli.IdeaCli.__exec_apply()`
	# @used-by tests/41–60/59.py
	# @used-by tests/41–60/59.py::T59::t10
	# @used-by tests/41–60/59.py::T59::t11
	# @used-by tests/41–60/59.py::T59::t12
	# @used-by tests/41–60/59.py::T59::t15
	# @used-by tests/41–60/59.py::T59::t16
	# @used-by tests/41–60/59.py::T59::t2
	# @used-by tests/41–60/59.py::T59::t3
	# @used-by tests/41–60/59.py::T59::t4
	# @used-by tests/41–60/59.py::T59::t7
	# @used-by tests/41–60/59.py::T59::t9
	def __init__(self, registry: ProfileRegistry | None=None, auditor: WorkspaceAuditor | None=None, idea_running_fn: Callable[[], list[str]] | None=None) -> None:
		self.__registry = WorkspaceAuditor.default_registry() if None is registry else registry
		self.__detector = ProjectDetector(registry=self.__registry)
		self.__auditor = WorkspaceAuditor(registry=self.__registry) if None is auditor else auditor
		self.__idea_running_fn = WorkspaceGenerator.check_idea_running if None is idea_running_fn else idea_running_fn
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`WorkspaceGenerator.apply()`
	def __apply_rename_only(self, ctx: ProjectContext, active: list[BaseProfile], opts: IdeaModels.ApplyOptions, title_prefix: str) -> dict[str, Any]:
		if not ctx.existing_instances:
			r: dict[str, Any] = {'errors': ['No existing <project>--<N> instances found under .idea/ for --rename-only'], 'profiles': [p.profile_id for p in active], 'project_root': ctx.root.as_posix(), 'rename_only': True, 'title_prefix': title_prefix, 'valid': False, 'warnings': []}
		else:
			slot1 = self.__detector.resolve_slot1_suffix(active)
			planned = WorkspaceGenerator.__plan_rename_names(ctx, title_prefix, slot1)
			warnings = self.__idea_running_fn()
			if opts.dry_run:
				r = {'dry_run': True, 'errors': [], 'instances': len(ctx.existing_instances), 'planned_files': sorted((p.relative_to(ctx.root).as_posix() for p in planned)), 'profiles': [p.profile_id for p in active], 'project_root': ctx.root.as_posix(), 'rename_only': True, 'title_prefix': title_prefix, 'valid': True, 'warnings': warnings}
			else:
				WorkspaceGenerator.__write_planned(planned, {})
				if opts.jvm_check:
					r = self.__auditor.audit(ctx.root, requested=opts.requested, jvm_check=True, strict_names=True)
				else:
					mismatches = [f'{p.parent.parent.name}: .name mismatch' for p, body in planned.items() if p.read_text(encoding='utf-8') != body]
					r = {'errors': mismatches, 'instance_count': len(ctx.existing_instances), 'profiles': [p.profile_id for p in active], 'project_root': ctx.root.as_posix(), 'valid': not mismatches, 'warnings': []}
				r.update({'rename_only': True, 'title_prefix': title_prefix, 'warnings': [*warnings, *r['warnings']], 'written_count': len(planned)})
		return r
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`WorkspaceGenerator.__finish_apply()`
	def __collect_plan(self, ctx: ProjectContext, active: list[BaseProfile], opts: IdeaModels.ApplyOptions, title_prefix: str) -> tuple[dict[Path, str], dict[Path, bytes]]:
		macros = self.__detector.collect_macros(ctx, active)
		PropertiesResolver.resolve_macros(macros)
		excludes = self.__detector.collect_root_excludes(ctx, active)
		specs = tuple(self.__detector.collect_module_specs(ctx, active))
		vcs_roots = tuple(self.__detector.collect_vcs_roots(ctx, active))
		flatten = any(('.' in str(s['name']) for s in specs))
		slug = WorkspaceGenerator.__resolve_slug_prefix(ctx, opts)
		icon_bytes = WorkspaceGenerator.__resolve_icon(ctx, opts.icon_path)
		planned: dict[Path, str] = {}
		planned_bin: dict[Path, bytes] = {}
		# 2026-12-31
		# "Enforce bidirectional V2 IDEA root zone visibility invariant":
		# https://github.com/dmitry-ai/harness/issues/1555
		WorkspaceGenerator.__plan_project_files(ctx, macros, (excludes, specs), planned)
		tracker = IdeaModels.AuditCollector()
		for idx in range(1, opts.instances + 1):
			spec = IdeaModels.InstanceRenderSpec(flatten_modules=flatten, index=idx, inst_dir=ctx.root / '.idea' / f'{slug}--{idx}', macros=macros, profiles=tuple(active), specs=specs, title_prefix=title_prefix, vcs_roots=vcs_roots)
			WorkspaceGenerator.__plan_instance(ctx, spec, tracker, planned)
			WorkspaceGenerator.__plan_instance_extras(ctx, spec, icon_bytes, (planned, planned_bin))
		return (planned, planned_bin)
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`WorkspaceGenerator.apply()`
	def __finish_apply(self, ctx: ProjectContext, active: list[BaseProfile], opts: IdeaModels.ApplyOptions, title_prefix: str) -> dict[str, Any]:
		planned, planned_bin = self.__collect_plan(ctx, active, opts, title_prefix)
		warnings = self.__idea_running_fn()
		if opts.dry_run:
			r: dict[str, Any] = {'dry_run': True, 'errors': [], 'instances': opts.instances, 'planned_files': sorted((p.relative_to(ctx.root).as_posix() for p in (*planned, *planned_bin))), 'profiles': [p.profile_id for p in active], 'project_root': ctx.root.as_posix(), 'title_prefix': title_prefix, 'valid': True, 'warnings': warnings}
		else:
			WorkspaceGenerator.__write_planned(planned, planned_bin)
			aud = self.__auditor.audit(ctx.root, requested=opts.requested, jvm_check=opts.jvm_check, strict_names=True)
			aud['title_prefix'] = title_prefix
			aud['warnings'] = [*warnings, *aud['warnings']]
			aud['written_count'] = len(planned) + len(planned_bin)
			r = aud
		return r
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`WorkspaceGenerator.apply()`
	def __resolve_title_prefix(self, ctx: ProjectContext, slot1_suffix: str, opts: IdeaModels.ApplyOptions) -> str:
		if opts.title_prefix and opts.title_prefix.strip():
			r = opts.title_prefix.strip()
		else:
			existing = self.__detector.detect_existing_title_prefix(ctx, slot1_suffix)
			if existing:
				r = existing
			elif opts.auto_title_prefix:
				r = IdeaModels.derive_auto_prefix(ctx.project_name)
			else:
				r = ''
		return r
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`Df.Harness.Idea.IdeaCli.IdeaCli.__exec_apply()`
	# @used-by tests/41–60/59.py
	# @used-by tests/41–60/59.py::T59::t10
	# @used-by tests/41–60/59.py::T59::t11
	# @used-by tests/41–60/59.py::T59::t12
	# @used-by tests/41–60/59.py::T59::t15
	# @used-by tests/41–60/59.py::T59::t16
	# @used-by tests/41–60/59.py::T59::t2
	# @used-by tests/41–60/59.py::T59::t3
	# @used-by tests/41–60/59.py::T59::t4
	# @used-by tests/41–60/59.py::T59::t7
	# @used-by tests/41–60/59.py::T59::t9
	def apply(self, root: str | Path, options: IdeaModels.ApplyOptions | None=None) -> dict[str, Any]:
		opts = IdeaModels.ApplyOptions() if None is options else options
		ctx = self.__detector.detect_context(root)
		active = self.__detector.detect_profiles(ctx, requested=opts.requested)
		slot1 = self.__detector.resolve_slot1_suffix(active)
		title_prefix = self.__resolve_title_prefix(ctx, slot1, opts)
		if not title_prefix:
			r: dict[str, Any] = {'errors': ['Missing --title-prefix (§5-§6); ask user via ask_question or pass --auto-title-prefix in autonomous mode'], 'prefix_required': True, 'profiles': [p.profile_id for p in active], 'project_root': ctx.root.as_posix(), 'valid': False, 'warnings': []}
		elif opts.rename_only:
			r = self.__apply_rename_only(ctx, active, opts, title_prefix)
		else:
			r = self.__finish_apply(ctx, active, opts, title_prefix)
		return r
	# 2026-12-31
	# "Enforce bidirectional V2 IDEA root zone visibility invariant":
	# https://github.com/dmitry-ai/harness/issues/1555
	# @used-by :meth:`WorkspaceGenerator.__plan_project_files()`
	@staticmethod
	def __mounted_forbidden_zones(ctx: ProjectContext, macros: dict[str, str], specs: tuple[dict[str, Any], ...]) -> frozenset[str]:
		dirs = IdeaModels.MacroDirs(base_dir=ctx.root / '.idea', props_dir=ctx.root / '.idea')
		mounted: set[Path] = set()
		for ms in specs:
			macro = str(ms.get('macro') or '').strip()
			if macro in macros:
				mounted.add(Path(os.path.normcase(os.path.abspath(PropertiesResolver.expand_url(f'file://${macro}$', dirs, macros)))))
		return frozenset((z for z in IdeaModels.FORBIDDEN_ROOT_EXCLUDES if any((Path(os.path.normcase(os.path.abspath(ctx.root / z))).is_relative_to(m) for m in mounted))))
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`WorkspaceGenerator.__collect_plan()`
	@staticmethod
	def __plan_instance(ctx: ProjectContext, spec: IdeaModels.InstanceRenderSpec, tracker: IdeaModels.AuditCollector, planned: dict[Path, str]) -> None:
		inst_idea = spec.inst_dir / '.idea'
		mod_names = [str(s['name']) for s in spec.specs]
		for ms in spec.specs:
			m_name = str(ms['name'])
			iml_p = spec.inst_dir / f'{m_name}.iml'
			planned[iml_p] = InstanceXmlBuilder.render_module_iml(ms, existing_iml=iml_p)
		planned[inst_idea / 'modules.xml'] = InstanceXmlBuilder.render_modules_xml(mod_names)
		planned[inst_idea / 'externalDependencies.xml'] = InstanceXmlBuilder.render_external_dependencies()
		planned[inst_idea / 'inspectionProfiles/profiles_settings.xml'] = InstanceXmlBuilder.render_profiles_settings()
		planned[inst_idea / 'misc.xml'] = InstanceXmlBuilder.render_misc_xml(inst_idea / 'misc.xml')
		if spec.vcs_roots or (inst_idea / 'vcs.xml').is_file():
			planned[inst_idea / 'vcs.xml'] = InstanceXmlBuilder.render_vcs_xml(list(spec.vcs_roots), include_root_git=(ctx.root / '.git').exists())
		if spec.title_prefix:
			slot1 = ProjectDetector.resolve_slot1_suffix(spec.profiles)
			planned[inst_idea / '.name'] = InstanceXmlBuilder.render_name_file(spec.title_prefix, spec.index, slot1)
		ws_p = inst_idea / 'workspace.xml'
		planned[ws_p] = WorkspaceXmlBuilder.build(ctx, spec, ws_p, tracker)
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`WorkspaceGenerator.__collect_plan()`
	# @uses :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.instance_files()`
	# @uses :meth:`Df.Harness.Idea.Profile.MagentoProfile.MagentoProfile.instance_files()`
	@staticmethod
	def __plan_instance_extras(ctx: ProjectContext, spec: IdeaModels.InstanceRenderSpec, icon_bytes: bytes | None, buckets: tuple[dict[Path, str], dict[Path, bytes]]) -> None:
		planned, planned_bin = buckets
		inst_idea = spec.inst_dir / '.idea'
		for prof in spec.profiles:
			for rel, body in prof.instance_files(ctx, spec.index, spec.macros).items():
				planned[spec.inst_dir / rel] = body
		if None is not icon_bytes:
			planned_bin[inst_idea / 'icon.svg'] = icon_bytes
		if ctx.existing_instances:
			prof_def = ctx.existing_instances[0] / '.idea/inspectionProfiles/Project_Default.xml'
			dst = inst_idea / 'inspectionProfiles/Project_Default.xml'
			if prof_def.is_file() and (not dst.is_file()):
				planned_bin[dst] = prof_def.read_bytes()
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# 2026-12-31
	# "Enforce bidirectional V2 IDEA root zone visibility invariant":
	# https://github.com/dmitry-ai/harness/issues/1555
	# @used-by :meth:`WorkspaceGenerator.__collect_plan()`
	@staticmethod
	def __plan_project_files(ctx: ProjectContext, macros: dict[str, str], root_cfg: tuple[list[str], tuple[dict[str, Any], ...]], planned: dict[Path, str]) -> None:
		excludes, specs = root_cfg
		idea_root = ctx.root / '.idea'
		if macros:
			planned[idea_root / '.properties'] = PropertiesResolver.render_properties(macros)
		u_iml = idea_root / '_.iml'
		allowed = WorkspaceGenerator.__mounted_forbidden_zones(ctx, macros, specs)
		planned[u_iml] = InstanceXmlBuilder.render_root_iml(excludes, existing_iml=u_iml, allowed_zones=allowed)
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`WorkspaceGenerator.__apply_rename_only()`
	@staticmethod
	def __plan_rename_names(ctx: ProjectContext, title_prefix: str, slot1_suffix: str) -> dict[Path, str]:
		planned: dict[Path, str] = {}
		for idx, inst_dir in enumerate(ctx.existing_instances, 1):
			tail = inst_dir.name.rsplit('--', 1)[-1] if '--' in inst_dir.name else ''
			slot = int(tail) if tail.isdigit() else idx
			planned[inst_dir / '.idea/.name'] = InstanceXmlBuilder.render_name_file(title_prefix, slot, slot1_suffix)
		return planned
	# 2026-12-31
	# "Make IDEA WorkspaceGenerator writes atomic with preimage rollback":
	# https://github.com/dmitry-ai/harness/issues/1452
	# @used-by :meth:`WorkspaceGenerator.__write_planned()`
	@staticmethod
	def __record_missing_dirs(parent: Path, created_dirs: list[Path], seen_dirs: set[Path]) -> None:
		cur = parent
		while (not cur.exists()) and cur not in seen_dirs:
			seen_dirs.add(cur)
			created_dirs.append(cur)
			if cur == cur.parent:
				break
			cur = cur.parent
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`WorkspaceGenerator.__collect_plan()`
	@staticmethod
	def __resolve_icon(ctx: ProjectContext, icon_path: Path | None) -> bytes | None:
		r: bytes | None = None
		if None is not icon_path:
			r = Path(icon_path).read_bytes()
		elif ctx.existing_instances:
			cand = ctx.existing_instances[0] / '.idea/icon.svg'
			if cand.is_file():
				r = cand.read_bytes()
		return r
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`WorkspaceGenerator.__collect_plan()`
	@staticmethod
	def __resolve_slug_prefix(ctx: ProjectContext, opts: IdeaModels.ApplyOptions) -> str:
		if opts.name_prefix and opts.name_prefix.strip():
			r = opts.name_prefix.strip()
		elif ctx.existing_instances and '--' in ctx.existing_instances[0].name:
			r = ctx.existing_instances[0].name.rsplit('--', 1)[0]
		else:
			r = ctx.project_name
		return r
	# 2026-12-31
	# "Make IDEA WorkspaceGenerator writes atomic with preimage rollback":
	# https://github.com/dmitry-ai/harness/issues/1452
	# @used-by :meth:`WorkspaceGenerator.__write_planned()`
	@staticmethod
	def __rollback_written(preimages: list[tuple[Path, bytes | None]], created_dirs: list[Path], exc: BaseException) -> None:
		failed: list[str] = []
		for path, old_raw in reversed(preimages):
			try:
				path.unlink(missing_ok=True) if None is old_raw else dfh_replace_bytes(path, old_raw)
			except OSError as rb_err:
				failed.append(f'{path.as_posix()}: {rb_err}')
		for d in sorted(created_dirs, key=lambda p: len(p.parts), reverse=True):
			try:
				d.rmdir()
			except OSError:
				pass
		if failed:
			exc.add_note(f"Rollback failed for {len(failed)} path(s): {'; '.join(failed)}")
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`WorkspaceGenerator.__apply_rename_only()`
	# @used-by :meth:`WorkspaceGenerator.__finish_apply()`
	@staticmethod
	def __write_planned(planned: dict[Path, str], planned_bin: dict[Path, bytes]) -> None:
		# 2026-12-31
		# "Make IDEA WorkspaceGenerator writes atomic with preimage rollback":
		# https://github.com/dmitry-ai/harness/issues/1452
		items = (*((p, b.replace('\r\n', '\n').encode('utf-8')) for p, b in planned.items()), *planned_bin.items())
		preimages: list[tuple[Path, bytes | None]] = []
		created_dirs, seen_dirs = ([], set())
		try:
			for path, raw in items:
				old_raw = path.read_bytes() if path.is_file() else None
				if old_raw != raw:
					WorkspaceGenerator.__record_missing_dirs(path.parent, created_dirs, seen_dirs)
					preimages.append((path, old_raw))
					dfh_replace_bytes(path, raw)
		except BaseException as exc:
			WorkspaceGenerator.__rollback_written(preimages, created_dirs, exc)
			raise
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`WorkspaceGenerator.__init__()`
	@staticmethod
	def check_idea_running() -> list[str]:
		r: list[str] = []
		try:
			proc = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq idea64.exe'], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=10, check=False)
		except (OSError, subprocess.SubprocessError):
			proc = None
		if None is not proc and 'idea64.exe' in proc.stdout.lower():
			r.append('idea64.exe is currently running; close open project windows before reloading .idea files')
		return r