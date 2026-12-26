# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.VendorPathClassifier import VendorPathClassifier
from Df.Apps.Magento.Common.WinAdaptationCatalog import WinAdaptationCatalog
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Tdd.Enforcement import Enforcement
# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
class VendorPatchHygieneCheck:
	ASPECT_ID = 'magento.vendor_patch_hygiene'
	RULE_REF = 'MAGENTO-2'
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`VendorPatchHygieneCheck.evaluate()`
	@classmethod
	def __find_project_root(cls, repo_root: Path) -> Path | None:
		r = next((anc for anc in (repo_root, *repo_root.parents) if cls.__has_magento_config(anc)), None)
		if None is r:
			from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
			owner = RepoOwnerResolver.resolve_repo_owner(repo_root, allow_registry_scan=False, standalone_fallback=False)
			if None is not owner and cls.__has_magento_config(owner):
				r = owner
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`VendorPatchHygieneCheck.__find_project_root()`
	@staticmethod
	def __has_magento_config(root: Path) -> bool:
		return (root / '\ua616/apps/magento/config.json').is_file() or (root / '_/\ua616/apps/magento/config.json').is_file()
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`VendorPatchHygieneCheck.evaluate()`
	@staticmethod
	def __is_store_repo(repo_root: Path) -> bool:
		return (not ComposerModuleLocator.is_magento_composer_module(repo_root)) and ((repo_root / 'app/etc').is_dir() or (repo_root / 'composer.lock').is_file() or (repo_root / 'vendor').is_dir())
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`VendorPatchHygieneCheck.evaluate()`
	@staticmethod
	def __read_whitelist(repo_root: Path) -> set[str]:
		raw = Enforcement.git_index_text(repo_root, '.gitignore') if (repo_root / '.git').exists() else None
		if None is raw:
			gi = repo_root / '.gitignore'
			raw = gi.read_text(encoding='utf-8', errors='replace') if gi.is_file() else ''
		out: set[str] = set()
		for line in raw.splitlines():
			s = line.strip()
			if s.startswith('!/'):
				body = s[2:]
				if body and (not body.endswith('/')) and (not body.startswith((' ', '\t', '/'))):
					out.add(body.replace('\\', '/').lower())
		return out
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by tests/1–20/14.py::T14::t10
	# @used-by tests/1–20/14.py::T14::t14
	# @used-by tests/1–20/14.py::T14::t7
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		r: tuple[Violation, ...] = ()
		if Stage.GIT_STAGED == ctx.stage and ctx.target.repo_root and ctx.target.path:
			repo = Path(ctx.target.repo_root).resolve()
			proj = self.__find_project_root(repo) if self.__is_store_repo(repo) else None
			if None is not proj:
				try:
					rel = WinAdaptationCatalog.normalize_path(ctx.target.path)
				except ValueError as exc:
					r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f'MAGENTO-2: Unsafe staged path rejected ({exc})'),)
				else:
					cfg = MagentoProjectConfig.load(proj)
					res = VendorPathClassifier(cfg).classify(rel, candidate_text=ctx.raw_text() if 'composer.json' == rel.lower() else None)
					cls_name, low = (res['classification'], rel.lower())
					if low.startswith('patches/') or low.endswith(('.diff', '.patch')) or ('composer.json' == low and VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION == cls_name):
						r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f"MAGENTO-2: Diff patch artifact '{rel}' is prohibited; track whole modified files via root .gitignore !/<path>"),)
					elif cls_name in (VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION, VendorPathClassifier.WIN_ADAPTATION) and low not in self.__read_whitelist(repo):
						r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f"MAGENTO-2: Staged core/vendor file '{rel}' lacks an explicit '!/{rel}' whitelist rule in root .gitignore"),)
		return r