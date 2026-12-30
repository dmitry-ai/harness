# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
import tempfile
import xml.etree.ElementTree as ET
# 2026-12-30
# "Enforce shared module scope for Magento core di.xml bindings":
# https://github.com/dmitry-ai/harness/issues/1328
class CoreFixModuleScopeCheck:
	ASPECT_ID = 'magento.core_fix_module_scope'
	RULE_REF = 'MAGENTO-1'
	__WRITE_TOOLS = frozenset({'apply_patch', 'edit', 'edit_file', 'multi_replace_file_content', 'patch', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	# 2026-12-30
	# "Enforce shared module scope for Magento core di.xml bindings":
	# https://github.com/dmitry-ai/harness/issues/1328
	# @used-by tests/161–180/165.py::T165::_eval
	# @used-by tests/161–180/165.py::T165::t5
	# @used-by tests/161–180/165.py::T165::t8
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		target, bound = self.__resolve_di_xml(ctx)
		out: list[Violation] = []
		if None is not target:
			pkg_name, cfg = self.__resolve_pkg_and_config(target, bound)
			if None is not cfg and 'dedicated' == cfg.module_scope(pkg_name) and cfg.shared_modules():
				cand_map = self.__extract_core_bindings(ctx.raw_text() or '')
				base_map = self.__extract_core_bindings(ctx.baseline_text() or '')
				added = sorted({cand_map[k] for k in cand_map if k not in base_map})
				if added:
					shared = ', '.join(cfg.shared_modules())
					sample = ', '.join(added[:3])
					out.append(Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f"MAGENTO-1: Dedicated module '{pkg_name}' adds Magento core di.xml binding(s) ({sample}); place generic Magento core fixes in shared module ({shared}) with cross-version DI safety and document core bugs on https://mage2.pro/c/issues, or obtain explicit user GRANT."))
		return tuple(out)
	# 2026-12-30
	# "Enforce shared module scope for Magento core di.xml bindings":
	# https://github.com/dmitry-ai/harness/issues/1328
	# @used-by :meth:`CoreFixModuleScopeCheck.__extract_core_bindings()`
	@staticmethod
	def __collect_pref_binding(elem: ET.Element, out: dict[tuple[str, ...], str]) -> None:
		t_for = str(elem.attrib.get('for') or '').strip().lstrip('\\')
		t_type = str(elem.attrib.get('type') or '').strip().lstrip('\\')
		if t_for.lower().startswith('magento\\'):
			out[('preference', t_for.lower(), t_type.lower())] = f'{t_for} -> {t_type}' if t_type else t_for
	# 2026-12-30
	# "Enforce shared module scope for Magento core di.xml bindings":
	# https://github.com/dmitry-ai/harness/issues/1328
	# @used-by :meth:`CoreFixModuleScopeCheck.__extract_core_bindings()`
	@staticmethod
	def __collect_type_bindings(elem: ET.Element, out: dict[tuple[str, ...], str]) -> None:
		target_raw = str(elem.attrib.get('name') or '').strip().lstrip('\\')
		if target_raw.lower().startswith('magento\\'):
			tkey, found_plugin = (target_raw.lower(), False)
			for child in elem:
				if 'plugin' == child.tag.rsplit('}', 1)[-1] and 'true' != str(child.attrib.get('disabled') or '').strip().lower():
					found_plugin = True
					pname = str(child.attrib.get('name') or '').strip()
					ptype = str(child.attrib.get('type') or '').strip().lstrip('\\')
					out[('plugin', tkey, pname.lower(), ptype.lower())] = f'{target_raw} ({ptype or pname})'
			if not found_plugin:
				out[('type', tkey)] = target_raw
	# 2026-12-30
	# "Enforce shared module scope for Magento core di.xml bindings":
	# https://github.com/dmitry-ai/harness/issues/1328
	# @used-by :meth:`CoreFixModuleScopeCheck.evaluate()`
	@classmethod
	def __extract_core_bindings(cls, raw_xml: str) -> dict[tuple[str, ...], str]:
		out: dict[tuple[str, ...], str] = {}
		try:
			root = ET.fromstring(raw_xml) if raw_xml.strip() else None
		except ET.ParseError:
			root = None
		for elem in () if None is root else root:
			tag = elem.tag.rsplit('}', 1)[-1]
			if 'preference' == tag:
				cls.__collect_pref_binding(elem, out)
			elif 'type' == tag:
				cls.__collect_type_bindings(elem, out)
		return out
	# 2026-12-30
	# "Enforce shared module scope for Magento core di.xml bindings":
	# https://github.com/dmitry-ai/harness/issues/1328
	# @used-by :meth:`CoreFixModuleScopeCheck.__resolve_pkg_and_config()`
	@classmethod
	def __find_magento_project(cls, start: Path, bound: Path | None) -> Path | None:
		tmp_root = Path(tempfile.gettempdir()).resolve()
		return next((p for b in (bound, start) if None is not b and None is not (p := cls.__walk_magento_project(b, tmp_root) or cls.__resolve_owner_project(b))), None)
	# 2026-12-30
	# "Enforce shared module scope for Magento core di.xml bindings":
	# https://github.com/dmitry-ai/harness/issues/1328
	# @used-by :meth:`CoreFixModuleScopeCheck.__resolve_owner_project()`
	# @used-by :meth:`CoreFixModuleScopeCheck.__walk_magento_project()`
	@staticmethod
	def __has_magento_config(root: Path) -> bool:
		return (root / 'ꘖ/apps/magento/config.json').is_file() or (root / '_/ꘖ/apps/magento/config.json').is_file()
	# 2026-12-30
	# "Enforce shared module scope for Magento core di.xml bindings":
	# https://github.com/dmitry-ai/harness/issues/1328
	# @used-by :meth:`CoreFixModuleScopeCheck.__resolve_di_xml()`
	@staticmethod
	def __is_di_xml(path: Path) -> bool:
		parts = [p.lower() for p in path.parts]
		return 'di.xml' == path.name.lower() and (2 <= len(parts) and ('etc' == parts[-2] or (3 <= len(parts) and 'etc' == parts[-3])))
	# 2026-12-30
	# "Enforce shared module scope for Magento core di.xml bindings":
	# https://github.com/dmitry-ai/harness/issues/1328
	# @used-by :meth:`CoreFixModuleScopeCheck.evaluate()`
	@classmethod
	def __resolve_di_xml(cls, ctx: StageContext) -> tuple[Path | None, Path | None]:
		tool = str(ctx.target.tool_name or '')
		rr = Path(ctx.target.repo_root).resolve() if ctx.target.repo_root else None
		if Stage.GIT_STAGED == ctx.stage and None is not rr and ctx.target.path:
			cand: Path | None = (rr / ctx.target.path).resolve()
		elif Stage.PRE_TOOL == ctx.stage and tool in cls.__WRITE_TOOLS and ctx.target.path:
			p = Path(ctx.target.path)
			cand = (rr / p).resolve() if None is not rr and (not p.is_absolute()) else p.resolve()
		else:
			cand = None
		return (cand, rr) if None is not cand and cls.__is_di_xml(cand) else (None, rr)
	# 2026-12-30
	# "Enforce shared module scope for Magento core di.xml bindings":
	# https://github.com/dmitry-ai/harness/issues/1328
	# @used-by :meth:`CoreFixModuleScopeCheck.__find_magento_project()`
	@classmethod
	def __resolve_owner_project(cls, base: Path) -> Path | None:
		from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
		owner = RepoOwnerResolver.resolve_repo_owner(base, allow_registry_scan=False, standalone_fallback=False)
		return owner if None is not owner and cls.__has_magento_config(owner) else None
	# 2026-12-30
	# "Enforce shared module scope for Magento core di.xml bindings":
	# https://github.com/dmitry-ai/harness/issues/1328
	# @used-by :meth:`CoreFixModuleScopeCheck.evaluate()`
	@classmethod
	def __resolve_pkg_and_config(cls, target: Path, bound: Path | None) -> tuple[str, MagentoProjectConfig | None]:
		tmp_root = Path(tempfile.gettempdir()).resolve()
		in_tmp = target.is_relative_to(tmp_root)
		pkg_name = ''
		for anc in target.parents:
			if in_tmp and (anc == tmp_root or (not anc.is_relative_to(tmp_root))):
				break
			if ComposerModuleLocator.is_magento_composer_module(anc):
				mf = ComposerModuleLocator.read_manifest(anc) or {}
				pkg_name = str(mf.get('name') or '').strip().lower()
				break
		proj = cls.__find_magento_project(target.parent, bound) if pkg_name else None
		try:
			cfg = MagentoProjectConfig.load(proj) if None is not proj else None
		except (FileNotFoundError, OSError, ValueError):
			cfg = None
		return (pkg_name, cfg)
	# 2026-12-30
	# "Enforce shared module scope for Magento core di.xml bindings":
	# https://github.com/dmitry-ai/harness/issues/1328
	# @used-by :meth:`CoreFixModuleScopeCheck.__find_magento_project()`
	@classmethod
	def __walk_magento_project(cls, base: Path, tmp_root: Path) -> Path | None:
		in_tmp = base.is_relative_to(tmp_root)
		r: Path | None = None
		for anc in (base, *base.parents):
			if in_tmp and (anc == tmp_root or (not anc.is_relative_to(tmp_root))):
				break
			if cls.__has_magento_config(anc):
				r = anc
				break
		return r