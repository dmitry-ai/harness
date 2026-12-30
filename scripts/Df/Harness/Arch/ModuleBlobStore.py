# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
from __future__ import annotations
from collections.abc import Collection, Mapping
from pathlib import Path
from typing import Any
import hashlib
import json
import re
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
from Df.Harness.Arch.ReviewStorageRouter import ReviewStorageRouter
from agent_tools.path_registry import project_paths
from agent_tools.research import inside
from agent_tools.storage import write_immutable_bytes
class ModuleBlobStore:
	# 2026-12-27
	# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
	# https://github.com/dmitry-ai/harness/issues/1093
	STORAGE_ROOT_KEY = 'storage_root'
	__SHA_RE = re.compile(r'^[0-9a-f]{64}$')
	# @used-by :meth:`ModuleBlobStore.gc_unreferenced()`
	# @used-by :meth:`ModuleBlobStore.read_blob_text()`
	# @used-by :meth:`ModuleBlobStore.store_blob()`
	@staticmethod
	def __blob_dir(root: Path) -> Path:
		return ReviewIndexRepository.arch_dir(root) / 'blobs'
	# @used-by :meth:`ModuleBlobStore.__referenced_hashes()`
	@staticmethod
	def __collect_active_package_hashes(root: Path, out: set[str], pkg: Mapping[str, Any]) -> None:
		if isinstance(pkg.get('module_hashes'), Mapping):
			ModuleBlobStore.__collect_hash_map(out, pkg.get('module_hashes'))
		else:
			rel = str(pkg.get('package') or '').strip()
			if rel:
				try:
					fp = inside(project_paths(root, exact_root=True).root, rel)
					if fp.is_file():
						ModuleBlobStore.__collect_hash_map(out, json.loads(fp.read_text(encoding='utf-8')).get('module_hashes'))
				except (OSError, ValueError):
					pass
	# @used-by :meth:`ModuleBlobStore.__collect_active_package_hashes()`
	# @used-by :meth:`ModuleBlobStore.__referenced_hashes()`
	@staticmethod
	def __collect_hash_map(out: set[str], raw: Any) -> None:
		if isinstance(raw, Mapping):
			for val in raw.values():
				tok = str(val or '').strip().lower()
				if ModuleBlobStore.__SHA_RE.match(tok):
					out.add(tok)
	# @used-by :meth:`ModuleBlobStore.__referenced_hashes()`
	@staticmethod
	def __is_retired_repo(raw: Any, retired: set[str], prune_missing: bool) -> bool:
		norm = ModuleBlobStore.__norm_repo_key(raw)
		if norm and norm in retired:
			r = True
		elif prune_missing and isinstance(raw, str) and raw.strip():
			p = Path(raw.strip())
			r = p.is_absolute() and (not p.exists())
		else:
			r = False
		return r
	# @used-by :meth:`ModuleBlobStore.__is_retired_repo()`
	# @used-by :meth:`ModuleBlobStore.gc_unreferenced()`
	@staticmethod
	def __norm_repo_key(raw: Any) -> str:
		return str(raw or '').strip().replace('\\', '/').rstrip('/').casefold()
	# @used-by :meth:`ModuleBlobStore.__sweep_locked()`
	@staticmethod
	def __referenced_hashes(root: Path, index: Mapping[str, Any], retired: set[str], prune_missing: bool) -> set[str]:
		keep: set[str] = set()
		for entry in (index.get('convergence_ledgers') or {}).values():
			if isinstance(entry, Mapping) and (not ModuleBlobStore.__is_retired_repo(entry.get('target_repo'), retired, prune_missing)):
				for field in ('clean_module_hashes', 'last_approved_module_hashes', 'last_module_hashes', 'round1_module_hashes'):
					ModuleBlobStore.__collect_hash_map(keep, entry.get(field))
		for pkg in (index.get('packages') or {}).values():
			if isinstance(pkg, Mapping) and pkg.get('state') in (ReviewPackageState.DISPATCHED, ReviewPackageState.FROZEN) and (not ModuleBlobStore.__is_retired_repo(pkg.get('target_repo'), retired, prune_missing)):
				ModuleBlobStore.__collect_active_package_hashes(root, keep, pkg)
		return keep
	# @used-by :meth:`ModuleBlobStore.gc_unreferenced()`
	@staticmethod
	def __sweep_locked(root: Path, bdir: Path, index: Mapping[str, Any], retired: set[str], prune_missing: bool) -> tuple[int, bool]:
		keep = ModuleBlobStore.__referenced_hashes(root, index, retired, prune_missing)
		removed = 0
		for fp in sorted(bdir.glob('*.blob')):
			if fp.stem.lower() not in keep:
				try:
					fp.unlink()
					removed += 1
				except OSError:
					continue
		return (removed, False)
	# 2026-12-27
	# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
	# https://github.com/dmitry-ai/harness/issues/1093
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.persist_review_index()`
	@staticmethod
	def attach_storage_root(root: Path, pkg: Mapping[str, Any]) -> Mapping[str, Any]:
		return pkg if pkg.get(ModuleBlobStore.STORAGE_ROOT_KEY) else {**pkg, ModuleBlobStore.STORAGE_ROOT_KEY: Path(root).resolve().as_posix()}
	# @used-by :meth:`Df.Harness.Git.WorktreeMerger.WorktreeMerger.__cleanup_worktree()`
	@staticmethod
	def gc_for_worktree(main_repo: Path, wt_path: Path) -> int:
		removed = 0
		try:
			wt_key = Path(wt_path).resolve().as_posix()
			store_root = ReviewStorageRouter.resolve_storage_root(main_repo, main_repo, kind='code_diff')
			removed = ModuleBlobStore.gc_unreferenced(store_root, retired_repos=(wt_key,))
		except (OSError, ValueError):
			removed = 0
		return removed
	# @used-by :meth:`ModuleBlobStore.gc_for_worktree()`
	@staticmethod
	def gc_unreferenced(root: Path, *, retired_repos: Collection[str]=(), prune_missing_repos: bool=True) -> int:
		bdir = ModuleBlobStore.__blob_dir(root)
		removed = 0
		if bdir.is_dir():
			retired = {ModuleBlobStore.__norm_repo_key(p) for p in retired_repos if str(p or '').strip()}
			removed = int(ReviewIndexRepository.locked_update(root, lambda idx: ModuleBlobStore.__sweep_locked(root, bdir, idx, retired, prune_missing_repos)))
		return removed
	# @used-by :meth:`Df.Harness.Arch.ReviewInputProjector.ReviewInputProjector.__build_code_diffs()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.__build_inter_round_diffs()`
	# @used-by :meth:`ModuleBlobStore.read_package_blob_text()`
	@staticmethod
	def read_blob_text(root: Path, digest: str) -> str | None:
		tok = str(digest or '').strip().lower()
		r: str | None = None
		if ModuleBlobStore.__SHA_RE.match(tok):
			fp = ModuleBlobStore.__blob_dir(root) / f'{tok}.blob'
			if fp.is_file():
				r = fp.read_bytes().decode('utf-8', errors='replace')
		return r
	# 2026-12-27
	# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
	# https://github.com/dmitry-ai/harness/issues/1093
	# @used-by :meth:`Df.Harness.Arch.SpecScopeShrinkageSpecification.SpecScopeShrinkageSpecification.__read_round1_source()`
	# @used-by tests/61–80/70.py::T70::t15
	@staticmethod
	def read_package_blob_text(root: Path, pkg: Mapping[str, Any], rel: str) -> str | None:
		hashes = pkg.get('module_hashes') if isinstance(pkg.get('module_hashes'), Mapping) else {}
		raw_dig = hashes.get(rel)
		if (not raw_dig) and isinstance((mods := pkg.get('modules')), Mapping) and isinstance(mods.get(rel), Mapping):
			raw_dig = mods[rel].get('sha256')
		return ModuleBlobStore.read_blob_text(root, str(raw_dig or '')) if raw_dig else None
	# @used-by :meth:`ModuleBlobStore.store_repo_modules()`
	# @used-by tests/141–160/158.py::T158::t2
	# @used-by tests/61–80/70.py::T70::t15
	@staticmethod
	def store_blob(root: Path, raw: bytes, *, digest: str | None=None) -> Path:
		actual = hashlib.sha256(raw).hexdigest()
		if None is not digest and actual != str(digest).strip().lower():
			raise ValueError(f'Module blob SHA-256 mismatch: expected {digest}, got {actual}')
		return write_immutable_bytes(ModuleBlobStore.__blob_dir(root) / f'{actual}.blob', raw, diff_error='Immutable module blob differs')
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.prepare_package()`
	@staticmethod
	def store_repo_modules(root: Path, repo: Path | None, modules: Mapping[str, Mapping[str, Any]]) -> None:
		if None is not repo and modules:
			repo_p = Path(repo).resolve()
			for rel, meta in sorted(modules.items()):
				target = inside(repo_p, rel)
				if target.is_file():
					ModuleBlobStore.store_blob(root, target.read_bytes(), digest=meta.get('sha256'))
