# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
# 2026-12-30
# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
# https://github.com/dmitry-ai/harness/issues/1437
from Df.Apps.Magento.Common.CoreHelperCatalog import CoreHelperCatalog
from Df.Apps.Magento.Common.CoreHelperIdiomMatcher import CoreHelperIdiomMatcher
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
import tempfile
# 2026-12-30
# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
# https://github.com/dmitry-ai/harness/issues/1336
class MagentoCoreReuseCheck:
	ASPECT_ID = 'magento.core_reuse_first'
	RULE_REF = 'MAGENTO-5'
	__WRITE_TOOLS = frozenset({'apply_patch', 'edit', 'edit_file', 'multi_replace_file_content', 'patch', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# @used-by tests/161–180/170.py::T170::_eval
	# @used-by tests/161–180/170.py::T170::t4
	# @used-by tests/181–200/199.py::T199::t4
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		out: list[Violation] = []
		if self.__is_candidate(ctx):
			target, bound = self.__resolve_target(ctx)
			if None is not target:
				pkg_root, pkg_name = self.__locate_module(target, bound)
				# 2026-12-30
				# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
				# https://github.com/dmitry-ai/harness/issues/1437
				if None is not pkg_root and None is not (core_root := CoreHelperCatalog.resolve_core_root(pkg_root)):
					rel = target.relative_to(pkg_root).as_posix() if target.is_relative_to(pkg_root) else target.name
					cat = CoreHelperCatalog.load(core_root, cache_dir=CoreHelperCatalog.cache_dir_for(pkg_root) or CoreHelperCatalog.cache_dir_for(core_root))
					ex = self.__exempt_domains(pkg_name, rel)
					for key, msg in CoreHelperIdiomMatcher.match_source(rel, ctx.raw_text() or '', cat, exempt_domains=ex):
						out.append(Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=msg, fingerprint=key))
		return tuple(out)
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`MagentoCoreReuseCheck.evaluate()`
	@staticmethod
	def __exempt_domains(pkg_name: str, rel: str) -> frozenset[str]:
		low = [p.lower() for p in rel.replace('\\', '/').split('/') if p]
		return frozenset({CoreHelperCatalog.domain_for_rel(rel)}) if 'mage2pro/core' == pkg_name and 'lib' in low else frozenset()
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# @used-by :meth:`MagentoCoreReuseCheck.evaluate()`
	@classmethod
	def __is_candidate(cls, ctx: StageContext) -> bool:
		# 2026-12-30
		# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
		# https://github.com/dmitry-ai/harness/issues/1437
		is_write = Stage.GIT_STAGED == ctx.stage or str(ctx.target.tool_name or '') in cls.__WRITE_TOOLS
		low_p = str(ctx.target.path or '').strip().replace('\\', '/').lower()
		return is_write and low_p.endswith('.php') and bool((ctx.raw_text() or '').strip())
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# @used-by :meth:`MagentoCoreReuseCheck.evaluate()`
	@staticmethod
	def __locate_module(target: Path, bound: Path | None) -> tuple[Path | None, str]:
		tmp_root = Path(tempfile.gettempdir()).resolve()
		in_tmp = target.is_relative_to(tmp_root)
		pkg_root, pkg_name = (None, '')
		for anc in target.parents:
			if in_tmp and (anc == tmp_root or (not anc.is_relative_to(tmp_root))):
				break
			if ComposerModuleLocator.is_magento_composer_module(anc):
				mf = ComposerModuleLocator.read_manifest(anc) or {}
				name = str(mf.get('name') or '').strip().lower()
				reqs = {str(k).strip().lower() for k in (mf.get('require') or {})} if isinstance(mf.get('require'), dict) else set()
				if name.startswith('mage2pro/') or 'mage2pro/core' in reqs:
					pkg_root, pkg_name = (anc, name)
				break
			if None is not bound and anc == bound:
				break
		return (pkg_root, pkg_name)
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# @used-by :meth:`MagentoCoreReuseCheck.evaluate()`
	@staticmethod
	def __resolve_target(ctx: StageContext) -> tuple[Path | None, Path | None]:
		rr = Path(ctx.target.repo_root).resolve() if ctx.target.repo_root else None
		raw_p = str(ctx.target.path or '').strip()
		if raw_p:
			p = Path(raw_p)
			full: Path | None = p.resolve() if p.is_absolute() else ((rr / p).resolve() if None is not rr else p.resolve())
		else:
			full = None
		return (full, rr)