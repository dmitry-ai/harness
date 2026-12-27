# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
from typing import Any
from Df.Apps.Magento.Aspect.CorePatchAnnotationSpecification import CorePatchAnnotationSpecification
from Df.Apps.Magento.Aspect.GitignoreHygieneSpecification import GitignoreHygieneSpecification
from Df.Apps.Magento.Common.CleanCoreReferenceProvider import CleanCoreReferenceProvider
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.VendorPathClassifier import VendorPathClassifier
from Df.Apps.Magento.Common.WinAdaptationCatalog import WinAdaptationCatalog
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Tdd.Enforcement import Enforcement
# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
class VendorPatchHygieneCheck:
	ASPECT_ID = 'magento.vendor_patch_hygiene'
	RULE_REF = 'MAGENTO-2'
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	__MAX_CACHE = 32
	__REF_CACHE: dict[tuple[str, str, tuple[int, int] | None], CleanCoreReferenceProvider] = {}
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`VendorPatchHygieneCheck.__read_staged_blobs()`
	@classmethod
	def __blob_specs(cls, rel: str, raw_ext: Any, raw_txt: str, head_ctx: tuple[bool, str | None]) -> list[str]:
		has_base, bt = head_ctx
		return [*((f':{rel}',) if (not isinstance(raw_ext, bytes)) and (not cls.__is_clean_utf8(rel, raw_txt)) else ()), *((f'HEAD:{rel}',) if (not has_base) and (not cls.__is_clean_utf8(rel, bt)) else ())]
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`VendorPatchHygieneCheck.audit_repository()`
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
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`VendorPatchHygieneCheck.__validate_code_file()`
	# @used-by :meth:`VendorPatchHygieneCheck.audit_repository()`
	@classmethod
	def __get_ref_provider(cls, proj: Path, repo: Path, cfg: MagentoProjectConfig) -> CleanCoreReferenceProvider:
		lock_f = repo / 'composer.lock'
		try:
			st = lock_f.stat() if lock_f.is_file() else None
			sig = None if None is st else (int(st.st_mtime_ns), int(st.st_size))
		except OSError:
			sig = None
		key = (str(proj).lower(), str(repo).lower(), sig)
		if key in cls.__REF_CACHE:
			r = cls.__REF_CACHE[key]
		else:
			try:
				r = CleanCoreReferenceProvider.for_project(proj, repo, config=cfg)
			except (FileNotFoundError, OSError, ValueError):
				r = CleanCoreReferenceProvider(repo, config=cfg)
			if cls.__MAX_CACHE <= len(cls.__REF_CACHE):
				cls.__REF_CACHE.pop(next(iter(cls.__REF_CACHE)))
			cls.__REF_CACHE[key] = r
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`VendorPatchHygieneCheck.__find_project_root()`
	@staticmethod
	def __has_magento_config(root: Path) -> bool:
		return (root / '\ua616/apps/magento/config.json').is_file() or (root / '_/\ua616/apps/magento/config.json').is_file()
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`VendorPatchHygieneCheck.__blob_specs()`
	@staticmethod
	def __is_clean_utf8(rel: str, text: str | None) -> bool:
		return None is not text and Path(rel).suffix.lower() not in CorePatchAnnotationSpecification.BINARY_SUFFIXES and ('\ufffd' not in text) and ('\x00' not in text)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`VendorPatchHygieneCheck.evaluate()`
	@staticmethod
	def __is_store_repo(repo_root: Path) -> bool:
		return (not ComposerModuleLocator.is_magento_composer_module(repo_root)) and ((repo_root / 'app/etc').is_dir() or (repo_root / 'composer.lock').is_file() or (repo_root / 'vendor').is_dir())
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`VendorPatchHygieneCheck.__validate_code_file()`
	@staticmethod
	def __read_gitignore_text(repo_root: Path) -> str:
		raw = Enforcement.git_index_text(repo_root, '.gitignore') if (repo_root / '.git').exists() else None
		gi = repo_root / '.gitignore'
		return raw if None is not raw else (gi.read_text(encoding='utf-8', errors='replace') if gi.is_file() else '')
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`VendorPatchHygieneCheck.__read_staged_blobs()`
	@staticmethod
	def __read_head_text(repo: Path, rel: str, ctx: StageContext) -> str | None:
		bt = ctx.baseline_text()
		return Enforcement.git_head_text(repo, rel) if None is bt and (repo / '.git').exists() else bt
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`VendorPatchHygieneCheck.__validate_code_file()`
	# @used-by tests/81–100/100.py::T100::t17
	# @used-by tests/81–100/100.py::T100::t19
	@classmethod
	def __read_staged_blobs(cls, repo: Path, rel: str, ctx: StageContext) -> tuple[bytes, bytes | None]:
		has_git, raw_ext, raw_txt, has_base = ((repo / '.git').exists(), ctx.extra.get('raw_bytes'), ctx.raw_text(), 'baseline_bytes' in ctx.extra)
		bt = None if has_base else cls.__read_head_text(repo, rel, ctx)
		specs = cls.__blob_specs(rel, raw_ext, raw_txt, (has_base, bt)) if has_git else []
		batch = GitBatchBlobReader.read_batch_bytes(repo, specs) if specs else {}
		staged_b = cls.__select_bytes(raw_ext, batch.get(f':{rel}') if f':{rel}' in specs else None, raw_txt)
		head_b = ctx.extra.get('baseline_bytes') if has_base else cls.__select_bytes(None, batch.get(f'HEAD:{rel}') if f'HEAD:{rel}' in specs else None, bt)
		return (staged_b if None is not staged_b else b'', head_b)
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`VendorPatchHygieneCheck.__read_staged_blobs()`
	@staticmethod
	def __select_bytes(explicit: Any, blob: bytes | None, text: str | None) -> bytes | None:
		return explicit if isinstance(explicit, bytes) else (blob if isinstance(blob, bytes) else (None if None is text else text.encode('utf-8')))
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`VendorPatchHygieneCheck.__validate_file()`
	@classmethod
	def __validate_code_file(cls, proj: Path, repo: Path, rel: str, ctx: StageContext) -> tuple[Violation, ...]:
		cfg, low = (MagentoProjectConfig.load(proj), rel.lower())
		cls_name = VendorPathClassifier(cfg).classify(rel, candidate_text=ctx.raw_text() if 'composer.json' == low else None)['classification']
		if low.startswith('patches/') or low.endswith(('.diff', '.patch')) or ('composer.json' == low and VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION == cls_name):
			msgs: tuple[str, ...] = (f"MAGENTO-2: Diff patch artifact '{rel}' is prohibited; track whole modified files via root .gitignore !/<path>",)
		elif not GitignoreHygieneSpecification.is_governed_path(rel, cls_name):
			msgs = ()
		elif low not in GitignoreHygieneSpecification.whitelist_paths(cls.__read_gitignore_text(repo)):
			msgs = (f"MAGENTO-2: Staged core/vendor file '{rel}' lacks an explicit '!/{rel}' whitelist rule in root .gitignore",)
		else:
			staged_b, head_b = cls.__read_staged_blobs(repo, rel, ctx)
			st = str(ctx.extra.get('status') or '').strip().upper()
			msgs = CorePatchAnnotationSpecification(cls.__get_ref_provider(proj, repo, cfg)).validate_staged(rel, staged_b, head_bytes=head_b, status=st)
		return tuple((Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=m) for m in msgs))
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`VendorPatchHygieneCheck.evaluate()`
	@classmethod
	def __validate_file(cls, proj: Path, repo: Path, rel: str, ctx: StageContext) -> tuple[Violation, ...]:
		return tuple((Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=m) for m in GitignoreHygieneSpecification.validate(ctx.raw_text(), VendorPathClassifier(MagentoProjectConfig.load(proj))))) if '.gitignore' == rel.lower() else cls.__validate_code_file(proj, repo, rel, ctx)
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`Df.Apps.Magento.Sync.GitignoreRegistrySynchronizer.GitignoreRegistrySynchronizer.__hygiene_violations()`
	# @used-by tests/81–100/100.py::T100::t10
	@classmethod
	def audit_repository(cls, repo_root: Path | str, *, config: MagentoProjectConfig | None=None, project_root: Path | str | None=None, reference_provider: CleanCoreReferenceProvider | None=None) -> dict[str, Any]:
		repo = Path(repo_root).resolve()
		proj = Path(project_root).resolve() if None is not project_root else cls.__find_project_root(repo)
		cfg = config if None is not config else (MagentoProjectConfig.load(proj) if None is not proj else MagentoProjectConfig(repo, repo / '\ua616/apps/magento/config.json', 'main', {}, {}))
		ref = reference_provider if None is not reference_provider else (cls.__get_ref_provider(proj, repo, cfg) if None is not proj else CleanCoreReferenceProvider(repo, config=cfg))
		return CorePatchAnnotationSpecification(ref).audit_repository(repo, cfg)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by tests/1–20/14.py::T14::t10
	# @used-by tests/1–20/14.py::T14::t14
	# @used-by tests/1–20/14.py::T14::t7
	# @used-by tests/81–100/100.py::T100::t15
	# @used-by tests/81–100/100.py::T100::t9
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
					# 2026-12-27
					# "Enforce Magento core patch hygiene":
					# https://github.com/dmitry-ai/harness/issues/1111
					r = self.__validate_file(proj, repo, rel, ctx)
		return r