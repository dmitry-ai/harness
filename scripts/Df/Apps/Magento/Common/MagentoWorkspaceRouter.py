# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
from Df.Harness.Idea.IdeaModels import IdeaModels
from Df.Harness.Idea.ProjectDetector import ProjectDetector
from Df.Harness.Idea.PropertiesResolver import PropertiesResolver
import os
# 2026-12-29
# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
# https://github.com/dmitry-ai/harness/issues/1256
class MagentoWorkspaceRouter:
	DEFAULT_M_LATEST = Path('C:/work/m')
	__PHP_EXTS = frozenset({'.php', '.phtml'})
	__SKIP_DIRS = frozenset({'.git', 'generated', 'node_modules', 'var', 'vendor', 'ꘖ', 'ꙮ'})
	# 2026-12-31
	# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
	# https://github.com/dmitry-ai/harness/issues/1442
	# @used-by :meth:`MagentoWorkspaceRouter.__map_to_m_latest()`
	@staticmethod
	def __apply_pkg_filters(pkg_dir: Path, mirror_pkg: Path, filters: Sequence[Path], is_ext: bool) -> tuple[list[Path], list[str]]:
		bad = [f'Filter path escapes package {pkg_dir.as_posix()}: {sf.as_posix()}' for sf in filters if not sf.is_relative_to(pkg_dir)]
		remapped = [sf.resolve() if is_ext else (mirror_pkg / sf.relative_to(pkg_dir)).resolve() for sf in filters] if not bad else []
		return (remapped, bad)
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	# @used-by :meth:`MagentoWorkspaceRouter.__route_multi_mirrors()`
	@classmethod
	def __collect_mirror_results(cls, res: Sequence[tuple[Path | None, str | None, dict[str, Any] | None, bool]], pctx: Any, m_dir: Path | None) -> tuple[dict[str, Any] | None, list[str], bool]:
		errs = [err for _, err, _, _ in res if None is not err]
		mapped = [mp for mp, _, _, _ in res if None is not mp]
		dedup: dict[str, dict[str, Any]] = {}
		for _, _, ov, _ in res:
			if None is not ov:
				dedup.setdefault(str(ov['worktree_root']).lower(), ov)
		return (None, errs, True) if errs else (cls.__make_ctx(pctx, None, mapped, (m_dir, tuple(dedup.values()))), [], True)
	# 2026-12-31
	# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
	# https://github.com/dmitry-ai/harness/issues/1442
	# @used-by :meth:`MagentoWorkspaceRouter.__is_same_tree()`
	@classmethod
	def __collect_php_files(cls, root: Path) -> dict[str, Path]:
		out: dict[str, Path] = {}
		for cur, dirs, files in os.walk(root):
			dirs[:] = sorted((d for d in dirs if d not in cls.__SKIP_DIRS))
			cur_p = Path(cur)
			for fn in files:
				fp = cur_p / fn
				if fp.suffix.lower() in cls.__PHP_EXTS:
					out[fp.relative_to(root).as_posix().lower()] = fp
		return out
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	# @used-by :meth:`MagentoWorkspaceRouter.__route_non_mirror()`
	@staticmethod
	def __containment_errors(paths: Sequence[Path], bound: Path) -> list[str]:
		root = bound.resolve()
		return [f'Target escapes workspace root {root.as_posix()}: {p.as_posix()}' for p in paths if not p.resolve().is_relative_to(root)]
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	# @used-by :meth:`MagentoWorkspaceRouter.__make_ctx()`
	# @used-by :meth:`MagentoWorkspaceRouter.__resolve_explicit_project()`
	# @used-by :meth:`MagentoWorkspaceRouter.__resolve_magento_dir()`
	# @used-by :meth:`MagentoWorkspaceRouter.__route_non_mirror()`
	@staticmethod
	def __find_enclosing_magento_root(tpath: Path) -> Path | None:
		base = tpath if tpath.is_dir() else tpath.parent
		return next((c.resolve() for c in (base, *base.parents) if (c / 'vendor/autoload.php').is_file() and ((c / 'app/etc').is_dir() or (c / 'composer.json').is_file())), None)
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	# @used-by :meth:`MagentoWorkspaceRouter.__route_non_mirror()`
	# @used-by :meth:`MagentoWorkspaceRouter.__route_single()`
	@staticmethod
	def __find_enclosing_workspace(tpath: Path) -> Any:
		base = tpath if tpath.is_dir() else tpath.parent
		return next((pctx for c in (base, *base.parents) if (c / '.idea').is_dir() and (pctx := ProjectDetector.detect_context(c)).existing_instances), None)
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	# @used-by :meth:`MagentoWorkspaceRouter.__map_one_mirror_target()`
	# @used-by :meth:`MagentoWorkspaceRouter.__route_single()`
	@staticmethod
	def __find_mage2pro_pkg(tpath: Path) -> tuple[Path, str] | None:
		base = tpath if tpath.is_dir() else tpath.parent
		return next(((c, n.split('/', 1)[1]) for c in (base, *base.parents) if (n := str((ComposerModuleLocator.read_manifest(c) or {}).get('name') or '').strip()).lower().startswith('mage2pro/')), None)
	# 2026-12-31
	# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
	# https://github.com/dmitry-ai/harness/issues/1442
	# @used-by :meth:`MagentoWorkspaceRouter.__map_single_to_m_latest()`
	@classmethod
	def __is_same_tree(cls, src: Path, dst: Path) -> bool:
		if not dst.exists():
			r = False
		elif src.is_file():
			r = dst.is_file() and src.read_bytes() == dst.read_bytes()
		else:
			sm, dm = (cls.__collect_php_files(src), cls.__collect_php_files(dst))
			r = set(sm) == set(dm) and all((sm[k].read_bytes() == dm[k].read_bytes() for k in sm))
		return r
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	# @used-by :meth:`MagentoWorkspaceRouter.__collect_mirror_results()`
	# @used-by :meth:`MagentoWorkspaceRouter.__map_to_m_latest()`
	# @used-by :meth:`MagentoWorkspaceRouter.__resolve_explicit_project()`
	# @used-by :meth:`MagentoWorkspaceRouter.__route_non_mirror()`
	# @used-by :meth:`MagentoWorkspaceRouter.__route_single()`
	# @used-by :meth:`MagentoWorkspaceRouter.resolve_context()`
	@classmethod
	def __make_ctx(cls, pctx: Any, mapped: Path | None, file_filters: Sequence[Path], extra: tuple[Path | None, tuple[dict[str, Any], ...]]=(None, ())) -> dict[str, Any]:
		m_root, overlays = extra
		tfiles, scope = cls.__scope_and_targets(pctx, mapped, file_filters, m_root)
		inst = pctx.existing_instances[0].resolve() if None is not pctx and pctx.existing_instances else None
		raw_m = m_root if None is not m_root else ((cls.__resolve_magento_dir(pctx, allow_headless=True) if None is not pctx else None) or cls.__find_enclosing_magento_root(scope))
		eff_m = raw_m.resolve() if None is not raw_m else None
		ws_root = pctx.root.resolve() if None is not pctx else (eff_m or scope)
		# 2026-12-31
		# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
		# https://github.com/dmitry-ai/harness/issues/1442
		return {'idea_macros': dict(pctx.idea_macros) if None is not pctx else {}, 'instance_dir': inst, 'magento_root': eff_m, 'scope_dir': scope, 'target_files': tfiles, 'workspace_root': ws_root, 'worktree_overlay': overlays[0] if overlays else None, 'worktree_overlays': overlays}
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	# @used-by :meth:`MagentoWorkspaceRouter.__route_multi_mirrors()`
	@classmethod
	def __map_one_mirror_target(cls, tp: Path, pctx: Any, m_dir: Path | None) -> tuple[Path | None, str | None, dict[str, Any] | None, bool]:
		found = cls.__find_mage2pro_pkg(tp)
		if None is not found:
			_, mapped, ov, err, has_m = cls.__map_single_to_m_latest(found, tp, (pctx, m_dir))
			r: tuple[Path | None, str | None, dict[str, Any] | None, bool] = (mapped, err, ov, has_m)
		elif None is not m_dir and tp.resolve().is_relative_to(m_dir.resolve()):
			r = (tp.resolve(), None, None, True)
		else:
			r = (None, None, None, False)
		return r
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	# @used-by :meth:`MagentoWorkspaceRouter.__map_one_mirror_target()`
	# @used-by :meth:`MagentoWorkspaceRouter.__map_to_m_latest()`
	@classmethod
	def __map_single_to_m_latest(cls, found: tuple[Path, str], tpath: Path, mirror_ctx: tuple[Any, Path | None]) -> tuple[Path | None, Path | None, dict[str, Any] | None, str | None, bool]:
		pkg_dir, subpkg = found
		pctx, m_dir = mirror_ctx
		mirror_pkg = (m_dir / 'vendor/mage2pro' / subpkg).resolve() if None is not m_dir else None
		if None is mirror_pkg or (not mirror_pkg.is_dir()):
			r: tuple[Path | None, Path | None, dict[str, Any] | None, str | None, bool] = (None, None, None, f'Mirror for mage2pro/{subpkg} not found under {(m_dir or pctx.root).as_posix()}', False)
		else:
			# 2026-12-31
			# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
			# https://github.com/dmitry-ai/harness/issues/1442
			mirror_t = (mirror_pkg / tpath.relative_to(pkg_dir)).resolve()
			is_ext = pkg_dir.resolve() != mirror_pkg and (not cls.__is_same_tree(pkg_dir, mirror_pkg))
			ov = {'mirror_root': mirror_pkg, 'package_name': f'mage2pro/{subpkg}', 'worktree_root': pkg_dir.resolve()} if is_ext else None
			mapped = tpath.resolve() if is_ext else mirror_t
			r = (mirror_pkg, mapped, ov, None, True)
		return r
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	# @used-by :meth:`MagentoWorkspaceRouter.__route_single()`
	@classmethod
	def __map_to_m_latest(cls, found: tuple[Path, str], tpath: Path, m_latest_root: Path | str | None, filters: Sequence[Path]) -> tuple[dict[str, Any] | None, list[str], bool]:
		pctx = ProjectDetector.detect_context(cls.DEFAULT_M_LATEST if None is m_latest_root else m_latest_root)
		m_dir = cls.__resolve_magento_dir(pctx) if pctx.existing_instances else None
		mirror_pkg, mapped, ov, perr, has_m = cls.__map_single_to_m_latest(found, tpath, (pctx, m_dir))
		ovs = (ov,) if None is not ov else ()
		if (not has_m) or None is mirror_pkg or None is mapped:
			r: tuple[dict[str, Any] | None, list[str], bool] = (None, [perr] if perr else [], False)
		elif filters:
			remapped, bad = cls.__apply_pkg_filters(found[0], mirror_pkg, filters, bool(ovs))
			r = (None, bad, True) if bad else (cls.__make_ctx(pctx, mapped, remapped, (m_dir, ovs)), [], True)
		else:
			r = (cls.__make_ctx(pctx, mapped, (), (m_dir, ovs)), [], True)
		return r
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	# @used-by :meth:`MagentoWorkspaceRouter.resolve_targets()`
	@classmethod
	def __resolve_explicit_project(cls, project_root: Path | str, paths: Sequence[Path], *, require_idea: bool) -> tuple[dict[str, Any] | None, list[str]]:
		pr = Path(project_root).resolve()
		if not pr.exists():
			r: tuple[dict[str, Any] | None, list[str]] = (None, [f'Project root not found: {pr.as_posix()}'])
		else:
			pctx = ProjectDetector.detect_context(pr)
			m_root = cls.__resolve_magento_dir(pctx, allow_headless=not require_idea) or cls.__find_enclosing_magento_root(pr)
			ok = bool(pctx.existing_instances) if require_idea else (bool(pctx.existing_instances) or None is not m_root)
			r = (cls.__make_ctx(pctx, None, paths, (m_root, ())), []) if ok else (None, [f'No Magento/IDEA workspace found under {pctx.root.as_posix()}'])
		return r
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	# @used-by :meth:`MagentoWorkspaceRouter.resolve_context()`
	@staticmethod
	def __resolve_filters(tpath: Path, file_filters: Sequence[Path | str]) -> tuple[list[Path], list[str]]:
		base = tpath if tpath.is_dir() else tpath.parent
		paths = [Path(f).resolve() if Path(f).is_absolute() else (base / f).resolve() for f in file_filters]
		return (paths, [f'Filter path not found: {p.as_posix()}' for p in paths if not p.exists()])
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	# @used-by :meth:`MagentoWorkspaceRouter.__make_ctx()`
	# @used-by :meth:`MagentoWorkspaceRouter.__map_to_m_latest()`
	# @used-by :meth:`MagentoWorkspaceRouter.__resolve_explicit_project()`
	# @used-by :meth:`MagentoWorkspaceRouter.__route_multi_mirrors()`
	@classmethod
	def __resolve_magento_dir(cls, pctx: Any, *, allow_headless: bool=False) -> Path | None:
		inst = pctx.existing_instances[0] if pctx.existing_instances else None
		r: Path | None = None
		if 'df.m' in pctx.idea_macros and (None is not inst or allow_headless):
			try:
				r = PropertiesResolver.expand_url('file://$df.m$', IdeaModels.MacroDirs(base_dir=pctx.root, project_dir=inst, props_dir=pctx.root / '.idea'), pctx.idea_macros)
			except (OSError, ValueError):
				r = None
		if None is r:
			r = pctx.website_roots[0] if pctx.website_roots else (cls.__find_enclosing_magento_root(pctx.root) if allow_headless else None)
		return r
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	# @used-by :meth:`MagentoWorkspaceRouter.resolve_targets()`
	@classmethod
	def __route_multi_mirrors(cls, paths: Sequence[Path], m_latest_root: Path | str | None, *, require_idea: bool) -> tuple[dict[str, Any] | None, list[str], bool]:
		pctx = ProjectDetector.detect_context(cls.DEFAULT_M_LATEST if None is m_latest_root else m_latest_root)
		m_dir = cls.__resolve_magento_dir(pctx, allow_headless=not require_idea) if (pctx.existing_instances or (not require_idea)) else None
		res = [cls.__map_one_mirror_target(tp, pctx, m_dir) for tp in paths]
		hits = sum((int(has_m) for _, _, _, has_m in res))
		if 0 == hits:
			r: tuple[dict[str, Any] | None, list[str], bool] = (None, [err for _, err, _, _ in res if err], False)
		elif len(res) != hits:
			r = (None, ['Cannot mix m/latest mirror targets with non-mirror targets'], True)
		else:
			r = cls.__collect_mirror_results(res, pctx, m_dir)
		return r
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	# @used-by :meth:`MagentoWorkspaceRouter.resolve_targets()`
	@classmethod
	def __route_non_mirror(cls, paths: Sequence[Path], fallback_errs: list[str], *, require_idea: bool) -> tuple[dict[str, Any] | None, list[str]]:
		enc = cls.__find_enclosing_workspace(paths[0])
		if None is not enc:
			cerrs = cls.__containment_errors(paths, enc.root)
			r: tuple[dict[str, Any] | None, list[str]] = (None, cerrs) if cerrs else (cls.__make_ctx(enc, None, paths), [])
		elif (not require_idea) and None is not (m_root := cls.__find_enclosing_magento_root(paths[0])):
			cerrs = cls.__containment_errors(paths, m_root)
			r = (None, cerrs) if cerrs else (cls.__make_ctx(None, None, paths, (m_root, ())), [])
		else:
			r = (None, fallback_errs or [f'No IntelliJ IDEA workspace found for {paths[0].as_posix()}' if require_idea else f'No Magento root found for {paths[0].as_posix()}'])
		return r
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	# @used-by :meth:`MagentoWorkspaceRouter.resolve_context()`
	@classmethod
	def __route_single(cls, tpath: Path, m_latest_root: Path | str | None, filters: Sequence[Path]) -> tuple[dict[str, Any] | None, list[str]]:
		found = cls.__find_mage2pro_pkg(tpath)
		m_ctx, m_errs, has_mirror = cls.__map_to_m_latest(found, tpath, m_latest_root, filters) if None is not found else (None, [], False)
		if has_mirror:
			r: tuple[dict[str, Any] | None, list[str]] = (m_ctx, m_errs)
		else:
			enc = cls.__find_enclosing_workspace(tpath)
			r = (cls.__make_ctx(enc, tpath, filters), []) if None is not enc else (None, m_errs or [f'No IntelliJ IDEA workspace found for {tpath.as_posix()}'])
		return r
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	# @used-by :meth:`MagentoWorkspaceRouter.__make_ctx()`
	@staticmethod
	def __scope_and_targets(pctx: Any, mapped: Path | None, file_filters: Sequence[Path], m_root: Path | None=None) -> tuple[tuple[Path, ...], Path]:
		if file_filters:
			tfiles = tuple((p.resolve() for p in file_filters))
			try:
				scope = Path(os.path.commonpath([str(p.parent if p.is_file() else p) for p in tfiles])).resolve()
			except ValueError:
				scope = m_root.resolve() if None is not m_root else (pctx.root.resolve() if None is not pctx else tfiles[0].parent.resolve())
		else:
			mp = mapped.resolve() if None is not mapped else pctx.root.resolve()
			tfiles, scope = ((mp,), mp.parent.resolve()) if mp.is_file() else ((), mp)
		return (tfiles, scope)
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	# @used-by :meth:`Df.Apps.Magento.Verify.IdeaPhpInspectionRunner.IdeaPhpInspectionRunner.resolve_context()`
	# @used-by tests/121–140/133.py::T133::t1
	# @used-by tests/181–200/200.py::T200::t3
	# @used-by tests/181–200/200.py::T200::t5
	# @used-by tests/181–200/200.py::T200::t7
	@classmethod
	def resolve_context(cls, target: Path | str, *, project_root: Path | str | None=None, m_latest_root: Path | str | None=None, file_filters: Sequence[Path | str]=()) -> tuple[dict[str, Any] | None, list[str]]:
		tpath = Path(target).resolve()
		filters, ferrs = cls.__resolve_filters(tpath, file_filters) if tpath.exists() else ([], [f'Inspection target not found: {tpath.as_posix()}'])
		if ferrs:
			r: tuple[dict[str, Any] | None, list[str]] = (None, ferrs)
		elif None is project_root:
			r = cls.__route_single(tpath, m_latest_root, filters)
		else:
			pctx = ProjectDetector.detect_context(project_root)
			r = (cls.__make_ctx(pctx, tpath, filters), []) if pctx.existing_instances else (None, [f'No IntelliJ IDEA instance found under {pctx.root.as_posix()}'])
		return r
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	# @used-by :meth:`Df.Apps.Magento.Common.AuthorExemplarCatalog.AuthorExemplarCatalog.__routed_data_dirs()`
	# @used-by :meth:`Df.Apps.Magento.Verify.MagentoReleaseVerificationPolicy.MagentoReleaseVerificationPolicy.__candidate_workspaces()`
	# @used-by :meth:`Df.Apps.Magento.Verify.MagentoReleaseVerificationPolicy.MagentoReleaseVerificationPolicy.__run_phpstan_autorun()`
	# @used-by :meth:`Df.Apps.Magento.Verify.PhpStanRunner.PhpStanRunner.run_targets()`
	# @used-by tests/121–140/133.py::T133::t2
	# @used-by tests/121–140/133.py::T133::t3
	# @used-by tests/121–140/133.py::T133::t4
	# @used-by tests/121–140/133.py::T133::t5
	# @used-by tests/121–140/133.py::T133::t6
	# @used-by tests/121–140/133.py::T133::t7
	# @used-by tests/181–200/200.py::T200::t3
	@classmethod
	def resolve_targets(cls, targets: Sequence[Path | str], *, project_root: Path | str | None=None, m_latest_root: Path | str | None=None, require_idea: bool=True) -> tuple[dict[str, Any] | None, list[str]]:
		paths = [Path(t).resolve() for t in (targets or ())]
		missing = [f'Target path not found: {p.as_posix()}' for p in paths if not p.exists()]
		if not paths:
			r: tuple[dict[str, Any] | None, list[str]] = (None, ['At least one target path is required'])
		elif missing:
			r = (None, missing)
		elif None is not project_root:
			r = cls.__resolve_explicit_project(project_root, paths, require_idea=require_idea)
		else:
			m_ctx, m_errs, has_m = cls.__route_multi_mirrors(paths, m_latest_root, require_idea=require_idea)
			r = (m_ctx, m_errs) if has_m else cls.__route_non_mirror(paths, m_errs, require_idea=require_idea)
		return r