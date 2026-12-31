# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Aspect.GitignoreHygieneSpecification import GitignoreHygieneSpecification
from Df.Apps.Magento.Common.CleanCoreReferenceProvider import CleanCoreReferenceProvider
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.VendorPathClassifier import VendorPathClassifier
from Df.Apps.Magento.Common.WinAdaptationCatalog import WinAdaptationCatalog
from Df.Apps.Magento.Sync.GitignoreRegistrySynchronizer import GitignoreRegistrySynchronizer
# 2026-12-31
# "Route Magento sync store writes through atomic fsync streams":
# https://github.com/dmitry-ai/harness/issues/1460
from Df.Harness.lib.storage import dfh_replace_bytes
import os
import subprocess
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
# 2026-12-28
# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
# https://github.com/dmitry-ai/harness/issues/1140
class CoreBaselineStager:
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :meth:`CoreBaselineStager.for_project()`
	# @used-by tests/101–120/104.py::T104::t10
	# @used-by tests/101–120/104.py::T104::t11
	# @used-by tests/101–120/104.py::T104::t13
	# @used-by tests/101–120/104.py::T104::t7
	# @used-by tests/101–120/104.py::T104::t8
	# @used-by tests/101–120/104.py::T104::t9
	# @used-by tests/201–220/202.py::T202::t2
	def __init__(self, store_root: Path | str, config: MagentoProjectConfig, *, reference_provider: CleanCoreReferenceProvider | None=None, index_stage_fn: Callable[[Path, Mapping[str, bytes]], dict[str, str]] | None=None) -> None:
		self.__store = Path(store_root).resolve()
		self.__config = config
		self.__ref = reference_provider if None is not reference_provider else CleanCoreReferenceProvider(self.__store, config=config)
		self.__stage_fn = index_stage_fn if None is not index_stage_fn else self.__git_stage_batch
		self.__uses_git = None is index_stage_fn
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :meth:`CoreBaselineStager.stage_baseline()`
	def __prepare_gitignore(self, targets: tuple[str, ...], *, sort_gitignore: bool) -> tuple[str, str, list[str]]:
		gi = self.__store / '.gitignore'
		if not gi.is_file():
			r = ('', '', ['MISSING_GITIGNORE: root .gitignore does not exist'])
		else:
			old_gi = gi.read_text(encoding='utf-8', errors='replace')
			eff_gi = GitignoreHygieneSpecification.sort_text(old_gi) if sort_gitignore else old_gi
			errs = list(GitignoreHygieneSpecification.validate(eff_gi, VendorPathClassifier(self.__config)))
			wl = GitignoreHygieneSpecification.whitelist_paths(eff_gi)
			for rel in targets:
				canon = wl.get(rel.lower())
				if None is canon:
					errs.append(f"MISSING_WHITELIST: '{rel}' lacks an explicit '!/{rel}' entry in root .gitignore")
				elif canon != rel:
					errs.append(f"CASE_MISMATCH_TARGET: '{rel}' does not match canonical .gitignore entry '{canon}'")
			r = (old_gi, eff_gi, errs)
		return r
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :meth:`CoreBaselineStager.stage_baseline()`
	def __resolve_clean_blobs(self, targets: tuple[str, ...]) -> tuple[dict[str, bytes], dict[str, str], list[str]]:
		blobs, sources, errs = ({}, {}, [])
		if not self.__ref.has_reference_source():
			errs.append(f"CLEAN_REFERENCE_MISSING:{self.__ref.core_version or 'unknown'}")
		else:
			if hasattr(self.__ref, 'prewarm'):
				self.__ref.prewarm(targets)
			for rel in targets:
				res = self.__ref.resolve(rel)
				if res.get('found') and isinstance(res.get('bytes'), bytes):
					blobs[rel] = res['bytes']
					sources[rel] = str(res.get('source') or '')
				else:
					errs.append(f"CLEAN_BASELINE_MISSING: '{rel}' has no clean Magento reference blob")
		return (blobs, sources, errs)
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :meth:`CoreBaselineStager.stage_baseline()`
	def __stage_all(self, old_gi: str, eff_gi: str, blobs: dict[str, bytes], sources: dict[str, str]) -> dict[str, Any]:
		targets, gi_path, gi_changed, wrote_gi = (tuple(sorted(blobs)), self.__store / '.gitignore', eff_gi != old_gi, False)
		entries = {'.gitignore': eff_gi.encode('utf-8'), **{rel: blobs[rel] for rel in targets}}
		try:
			if gi_changed:
				# 2026-12-31
				# "Route Magento sync store writes through atomic fsync streams":
				# https://github.com/dmitry-ai/harness/issues/1460
				dfh_replace_bytes(gi_path, entries['.gitignore'])
				wrote_gi = True
			oids = self.__stage_fn(self.__store, entries)
		except (OSError, subprocess.SubprocessError, ValueError) as exc:
			errs = [str(exc)]
			if wrote_gi:
				self.__rollback_gitignore(gi_path, old_gi.encode('utf-8'), errs)
			r: dict[str, Any] = {'errors': tuple(errs), 'gitignore_sorted': False, 'sources': {}, 'staged_blobs': {}, 'staged_files': (), 'store_root': self.__store.as_posix(), 'valid': False}
		else:
			r = {'errors': (), 'gitignore_sorted': gi_changed, 'sources': sources, 'staged_blobs': dict(oids), 'staged_files': targets, 'store_root': self.__store.as_posix(), 'valid': True}
		return r
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__exec_stage_baseline()`
	# @used-by tests/101–120/104.py::T104::t10
	# @used-by tests/101–120/104.py::T104::t12
	# @used-by tests/101–120/104.py::T104::t13
	# @used-by tests/101–120/104.py::T104::t7
	# @used-by tests/101–120/104.py::T104::t8
	# @used-by tests/101–120/104.py::T104::t9
	# @used-by tests/201–220/202.py::T202::t2
	def stage_baseline(self, rel_paths: Sequence[str], *, sort_gitignore: bool=False) -> dict[str, Any]:
		targets, errs = self.__normalize_targets(rel_paths)
		old_gi, eff_gi, gi_errs = self.__prepare_gitignore(targets, sort_gitignore=sort_gitignore)
		errs.extend(gi_errs)
		blobs, sources, ref_errs = self.__resolve_clean_blobs(targets) if targets else ({}, {}, [])
		errs.extend(ref_errs)
		if self.__uses_git and (not (self.__store / '.git').exists()):
			errs.append(f"NOT_A_GIT_REPO: '{self.__store.as_posix()}' has no .git directory or worktree file")
		if errs:
			r: dict[str, Any] = {'errors': tuple(errs), 'gitignore_sorted': False, 'sources': {}, 'staged_blobs': {}, 'staged_files': (), 'store_root': self.__store.as_posix(), 'valid': False}
		else:
			r = self.__stage_all(old_gi, eff_gi if sort_gitignore else old_gi, blobs, sources)
		return r
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :meth:`CoreBaselineStager.__git_stage_batch()`
	@staticmethod
	def __git_hash_blob(repo: Path, rel: str, raw: bytes, env: dict[str, str]) -> str:
		p1 = subprocess.run(['git', '-C', str(repo), 'hash-object', '-w', '--stdin'], input=raw, capture_output=True, check=False, timeout=30, env=env, creationflags=_NO_WINDOW)
		oid = p1.stdout.decode('ascii', errors='replace').strip()
		if 0 != p1.returncode or len(oid) not in (40, 64) or (not all((c in '0123456789abcdef' for c in oid.lower()))):
			err = p1.stderr.decode('utf-8', errors='replace').strip() or f'exit={p1.returncode}'
			raise OSError(f'GIT_HASH_OBJECT_FAILED ({rel}): {err}')
		return oid
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :meth:`CoreBaselineStager.__init__()`
	@classmethod
	def __git_stage_batch(cls, repo: Path, entries: Mapping[str, bytes]) -> dict[str, str]:
		env = {**os.environ, 'GIT_TERMINAL_PROMPT': '0'}
		oids = {rel: cls.__git_hash_blob(repo, rel, raw, env) for rel, raw in entries.items()}
		payload = b''.join((f'100644 {oid}\t{rel}\0'.encode('utf-8') for rel, oid in oids.items()))
		p2 = subprocess.run(['git', '-C', str(repo), 'update-index', '-z', '--index-info'], input=payload, capture_output=True, check=False, timeout=30, env=env, creationflags=_NO_WINDOW)
		if 0 != p2.returncode:
			err = p2.stderr.decode('utf-8', errors='replace').strip() or f'exit={p2.returncode}'
			raise OSError(f'GIT_UPDATE_INDEX_FAILED: {err}')
		return oids
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :meth:`CoreBaselineStager.stage_baseline()`
	@classmethod
	def __normalize_targets(cls, rel_paths: Sequence[str]) -> tuple[tuple[str, ...], list[str]]:
		by_low: dict[str, str] = {}
		errs = [] if rel_paths else ['MISSING_FILES: specify at least one --file to stage clean baseline']
		for raw in rel_paths:
			if None is not (err := cls.__validate_one_target(raw, by_low)):
				errs.append(err)
		return (tuple(sorted(by_low.values())), errs)
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :meth:`CoreBaselineStager.__stage_all()`
	@staticmethod
	def __rollback_gitignore(gi_path: Path, old_bytes: bytes, errs: list[str]) -> None:
		try:
			# 2026-12-31
			# "Route Magento sync store writes through atomic fsync streams":
			# https://github.com/dmitry-ai/harness/issues/1460
			dfh_replace_bytes(gi_path, old_bytes)
		except OSError as rb_exc:
			errs.append(f'GITIGNORE_ROLLBACK_FAILED: {rb_exc}')
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :meth:`CoreBaselineStager.__normalize_targets()`
	@staticmethod
	def __validate_one_target(raw: str, by_low: dict[str, str]) -> str | None:
		r: str | None = None
		try:
			rel = WinAdaptationCatalog.normalize_path(raw)
		except ValueError as exc:
			r = f'INVALID_BASELINE_TARGET: {exc}'
		else:
			low = rel.lower()
			if not rel:
				r = f'INVALID_BASELINE_TARGET: Empty baseline target {raw!r}'
			elif '.gitignore' == low:
				r = "INVALID_BASELINE_TARGET: '.gitignore' is staged automatically, not as a core baseline"
			elif low in by_low and by_low[low] != rel:
				r = f"CASE_COLLISION_TARGET: '{by_low[low]}' and '{rel}' collide case-insensitively"
			else:
				by_low[low] = rel
		return r
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__exec_stage_baseline()`
	# @used-by tests/101–120/104.py::T104::t12
	@classmethod
	def for_project(cls, project_root: Path | str, *, store_root: Path | str | None=None, local_versions_root: Path | str | None=None) -> CoreBaselineStager:
		proj = Path(project_root).resolve()
		cfg = MagentoProjectConfig.load(proj)
		store, m2v = GitignoreRegistrySynchronizer.resolve_project_store(proj, store_root, cfg, local_versions_root)
		prov = CleanCoreReferenceProvider.for_project(proj, store, config=cfg, local_versions_root=m2v)
		return cls(store, cfg, reference_provider=prov)