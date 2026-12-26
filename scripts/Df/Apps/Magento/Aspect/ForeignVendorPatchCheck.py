# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Apps.Magento.Common.CleanCoreReferenceProvider import CleanCoreReferenceProvider
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.VendorPathClassifier import VendorPathClassifier
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
import json
import os
# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
class ForeignVendorPatchCheck:
	ASPECT_ID = 'magento.foreign_vendor_patch'
	RULE_REF = 'MAGENTO-1'
	__WRITE_TOOLS = frozenset({'edit', 'edit_file', 'multi_replace_file_content', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ForeignVendorPatchCheck.evaluate()`
	def __check_store_target(self, proj: Path, target: Path, raw_text: str) -> tuple[Violation, ...]:
		cfg = MagentoProjectConfig.load(proj)
		store, m2v = self.__find_store_and_m2v(proj, target, cfg)
		r: tuple[Violation, ...] = ()
		if None is not store and target.is_relative_to(store):
			rel = target.relative_to(store).as_posix()
			prov = CleanCoreReferenceProvider(store, config=cfg, local_versions_root=m2v)
			clf = VendorPathClassifier(cfg, reference_provider=prov)
			try:
				res = clf.classify(rel, candidate_text=raw_text)
			except ValueError as exc:
				r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f'MAGENTO-1: Unsafe store path rejected ({exc})'),)
			else:
				if VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION == res['classification']:
					r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f"MAGENTO-1: Direct modification of Magento core/third-party vendor or patch file '{rel}' is blocked by default; place changes in an owned module or obtain explicit user GRANT."),)
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ForeignVendorPatchCheck.__find_store_and_m2v()`
	@staticmethod
	def __find_enclosing_store(target: Path) -> Path | None:
		r: Path | None = None
		for anc in (target.parent, *target.parents):
			if ((anc / 'app/etc').is_dir() or (anc / 'composer.lock').is_file()) and (not ComposerModuleLocator.is_magento_composer_module(anc)):
				r = anc
				break
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ForeignVendorPatchCheck.evaluate()`
	@classmethod
	def __find_project_root(cls, target: Path, repo_root: Path | None) -> Path | None:
		cands = [p for p in (repo_root, target.parent) if None is not p]
		r: Path | None = None
		for base in cands:
			r = cls.__walk_magento_project(base) or cls.__resolve_owner_project(base)
			if None is not r:
				break
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ForeignVendorPatchCheck.__check_store_target()`
	@classmethod
	def __find_store_and_m2v(cls, project_root: Path, target: Path, cfg: MagentoProjectConfig) -> tuple[Path | None, Path | None]:
		v_key = str(cfg.reference_policy.get('local_versions_root_var') or 'M2_VERSIONS_ROOT').strip()
		store, m2v_raw = cls.__read_paths_overlay(project_root, v_key)
		if not m2v_raw:
			m2v_raw = str(os.environ.get(v_key) or '').strip()
		if None is store or (not target.is_relative_to(store)):
			store = cls.__find_enclosing_store(target)
		return (store, Path(m2v_raw).resolve() if m2v_raw and '${' not in m2v_raw else None)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ForeignVendorPatchCheck.__resolve_owner_project()`
	# @used-by :meth:`ForeignVendorPatchCheck.__walk_magento_project()`
	@staticmethod
	def __has_magento_config(root: Path) -> bool:
		return (root / '\ua616/apps/magento/config.json').is_file() or (root / '_/\ua616/apps/magento/config.json').is_file()
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ForeignVendorPatchCheck.__find_store_and_m2v()`
	@classmethod
	def __read_paths_overlay(cls, project_root: Path, v_key: str) -> tuple[Path | None, str]:
		store, m2v_raw = cls.__read_registry_paths(project_root, v_key)
		if None is store or (not m2v_raw):
			f_store, f_m2v = cls.__read_raw_paths_json(project_root, v_key)
			store = store or f_store
			m2v_raw = m2v_raw or f_m2v
		return (store, m2v_raw)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ForeignVendorPatchCheck.__read_paths_overlay()`
	@staticmethod
	def __read_raw_paths_json(project_root: Path, v_key: str) -> tuple[Path | None, str]:
		store, m2v_raw = (None, '')
		for pjson in (project_root / '\ua616/paths.json', project_root / '_/\ua616/paths.json'):
			if pjson.is_file():
				try:
					doc = json.loads(pjson.read_text(encoding='utf-8-sig'))
					p_map = doc.get('paths', {})
					v_map = doc.get('variables', {})
					m2v_raw = str(v_map.get(v_key, '')).strip()
					raw = str(p_map.get('client_code_dir') or v_map.get('MAGENTO_CODE_DIR', '')).strip()
					if raw and '${' not in raw:
						store = Path(raw).resolve()
				except (AttributeError, OSError, ValueError):
					pass
				break
		return (store, m2v_raw)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ForeignVendorPatchCheck.__read_paths_overlay()`
	@staticmethod
	def __read_registry_paths(project_root: Path, v_key: str) -> tuple[Path | None, str]:
		from agent_tools.path_registry import project_paths
		store, m2v_raw = (None, '')
		try:
			pp = project_paths(project_root)
			m2v_raw = str(pp.var(v_key) or '').strip()
			raw = pp.paths_str.get('client_code_dir') or pp.var('MAGENTO_CODE_DIR') or ''
			if raw and '${' not in raw:
				store = Path(raw).resolve()
		except (OSError, ValueError):
			pass
		return (store, m2v_raw)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ForeignVendorPatchCheck.__find_project_root()`
	@classmethod
	def __resolve_owner_project(cls, base: Path) -> Path | None:
		from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
		owner = RepoOwnerResolver.resolve_repo_owner(base, allow_registry_scan=False, standalone_fallback=False)
		return owner if None is not owner and cls.__has_magento_config(owner) else None
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ForeignVendorPatchCheck.__find_project_root()`
	@classmethod
	def __walk_magento_project(cls, base: Path) -> Path | None:
		return next((anc for anc in (base, *base.parents) if cls.__has_magento_config(anc)), None)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by tests/1–20/14.py::T14::t14
	# @used-by tests/1–20/14.py::T14::t6
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		tool = str(ctx.target.tool_name or '')
		r: tuple[Violation, ...] = ()
		if Stage.PRE_TOOL == ctx.stage and tool in self.__WRITE_TOOLS and ctx.target.path:
			target = Path(ctx.target.path).resolve()
			rr = Path(ctx.target.repo_root).resolve() if ctx.target.repo_root else None
			proj = self.__find_project_root(target, rr)
			if None is not proj:
				r = self.__check_store_target(proj, target, ctx.raw_text())
		return r