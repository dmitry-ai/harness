# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Common.CleanCoreReferenceProvider import CleanCoreReferenceProvider
# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
from Df.Apps.Magento.Common.MagentoMonorepoPathMapper import MagentoMonorepoPathMapper
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.VendorPathClassifier import VendorPathClassifier
from Df.Apps.Magento.Common.WinAdaptationCatalog import WinAdaptationCatalog
# 2026-12-28
# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
# https://github.com/dmitry-ai/harness/issues/1140
import difflib
import hashlib
import os
# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
class CoreModificationAuditor:
	__BINARY_SUFFIXES = frozenset({'.avif', '.bmp', '.eot', '.gif', '.gz', '.ico', '.jpeg', '.jpg', '.otf', '.pdf', '.png', '.tar', '.ttf', '.webp', '.woff', '.woff2', '.zip'})
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	__CORE_PREFIXES = ('app/', 'bin/', 'lib/', 'phpserver/', 'pub/', 'setup/', 'vendor/magento/')
	__LEFTOVER_SUFFIXES = ('.bak', '.backup', '.orig', '.rej', '.swp', '~')
	__RECURSIVE_ROOTS = ('bin', 'lib', 'phpserver', 'pub/errors', 'setup', 'vendor')
	__SKIP_APP_DIRS = frozenset({'code', 'design', 'i18n'})
	__SKIP_APP_ETC = frozenset({'config.php', 'env.php'})
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	__SKIP_DIR_NAMES = frozenset({'.git', '.github', 'node_modules', 'test', 'tests'})
	# 2026-12-26 "Exclude Composer vendor/bin shims in CoreModificationAuditor": https://github.com/dmitry-ai/harness/issues/966
	__SKIP_VENDOR_TOP = frozenset({'bin', 'composer'})
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`Df.Apps.Magento.Sync.GitignoreRegistrySynchronizer.GitignoreRegistrySynchronizer.__init__()`
	# @used-by tests/101–120/104.py::T104::t14
	# @used-by tests/101–120/104.py::T104::t2
	# @used-by tests/101–120/104.py::T104::t3
	# @used-by tests/1–20/16.py::T16::t1
	# @used-by tests/1–20/16.py::T16::t10
	# @used-by tests/1–20/16.py::T16::t9
	# @used-by tests/21–40/38.py::T38::t3
	# @used-by tests/61–80/69.py::T69::t12
	# @used-by tests/61–80/69.py::T69::t13
	# @used-by tests/61–80/69.py::T69::t15
	# @used-by tests/61–80/69.py::T69::t16
	# @used-by tests/61–80/69.py::T69::t17
	def __init__(self, store_root: Path | str, config: MagentoProjectConfig, *, reference_provider: CleanCoreReferenceProvider | None=None) -> None:
		self.__store = Path(store_root).resolve()
		self.__config = config
		self.__ref = reference_provider if None is not reference_provider else CleanCoreReferenceProvider(self.__store, config=config)
		self.__clf = VendorPathClassifier(config, reference_provider=self.__ref)
		self.__owned_pkgs = set(config.owned_modules)
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`CoreModificationAuditor.audit()`
	def __audit_one(self, rel: str, wl: dict[str, str], state: dict[str, Any]) -> None:
		try:
			raw = (self.__store / rel).read_bytes()
		except OSError:
			raw = None
		if None is not raw:
			ref = self.__ref.resolve(rel)
			# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
			is_core = rel.lower().startswith(self.__CORE_PREFIXES)
			if not ref['found']:
				# 2026-12-28
				# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
				# https://github.com/dmitry-ai/harness/issues/1140
				self.__audit_unmatched(rel, raw, wl, state)
			else:
				state['checked'] += 1
				state['checked_core'] += int(is_core)
				# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
				if self.sha256_lf(rel, raw) != ref['sha256_lf']:
					self.__classify_modified(rel, raw, ref, wl, state)
				elif rel.lower() in wl:
					is_win = self.__is_committed_monorepo_win(rel, raw, ref)
					state['win' if is_win else 'stale'].append(rel if is_win else wl[rel.lower()])
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :meth:`CoreModificationAuditor.__audit_one()`
	def __audit_unmatched(self, rel: str, raw: bytes, wl: dict[str, str], state: dict[str, Any]) -> None:
		parts = rel.split('/')
		pkg = f'magento/{parts[2]}'.lower() if 4 <= len(parts) and 'vendor' == parts[0].lower() and 'magento' == parts[1].lower() else ''
		matched = state['pkg_matched'].get(pkg) if pkg else False
		if pkg and None is matched:
			matched = bool(hasattr(self.__ref, 'is_package_version_matched') and self.__ref.is_package_version_matched(pkg))
			state['pkg_matched'][pkg] = matched
		if not matched:
			state['unverified'] += 1
			state['unverified_core'] += int(rel.lower().startswith(self.__CORE_PREFIXES))
		else:
			state['checked'] += 1
			state['checked_core'] += 1
			state['patch_added'].append(rel)
			state['core'].append(rel)
			state['diffs_summary'][rel] = self.__summarize_patch_added(rel, raw)
			if rel.lower() not in wl:
				state['untracked'].append(rel)
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`CoreModificationAuditor.__audit_one()`
	def __classify_modified(self, rel: str, raw: bytes, ref: dict[str, Any], wl: dict[str, str], state: dict[str, Any]) -> None:
		clean_txt = ref['bytes'].decode('utf-8', errors='replace') if isinstance(ref.get('bytes'), bytes) else None
		# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
		cls_res = self.__clf.classify(rel, candidate_text=raw.decode('utf-8', errors='replace'), clean_text=clean_txt, allow_pre_adapted_clean='monorepo_head' == ref.get('source'))
		bucket = 'win' if VendorPathClassifier.WIN_ADAPTATION == cls_res['classification'] else 'core'
		state[bucket].append(rel)
		# 2026-12-28
		# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
		# https://github.com/dmitry-ai/harness/issues/1140
		state['diffs_summary'][rel] = self.__summarize_diff(rel, raw, ref.get('bytes'))
		if rel.lower() not in wl:
			state['untracked'].append(rel)
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`CoreModificationAuditor.__iter_candidates()`
	def __collect_selective_roots(self, seen: set[str], out: list[str]) -> None:
		for base_rel in ('app', 'app/etc', 'pub'):
			bdir = self.__store / base_rel
			if bdir.is_dir():
				for entry in sorted(os.scandir(bdir), key=lambda e: e.name):
					if entry.is_file(follow_symlinks=False) and (not self.__is_leftover(entry.name)):
						if 'app/etc' == base_rel and entry.name.lower() in self.__SKIP_APP_ETC:
							continue
						self.__push_candidate(f'{base_rel}/{entry.name}', seen, out)
		if (self.__store / 'pub/static/.htaccess').is_file() and (not (self.__store / 'pub/static/.htaccess').is_symlink()):
			self.__push_candidate('pub/static/.htaccess', seen, out)
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`CoreModificationAuditor.__iter_candidates()`
	def __is_skip_whitelist(self, low: str) -> bool:
		parts = low.split('/')
		is_owned = 3 <= len(parts) and 'vendor' == parts[0] and f'{parts[1]}/{parts[2]}' in self.__owned_pkgs
		return is_owned or ('app' == parts[0] and 2 <= len(parts) and parts[1] in self.__SKIP_APP_DIRS) or low in ('.editorconfig', '.gitignore', 'app/etc/config.php', 'composer.json', 'readme.md')
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`CoreModificationAuditor.audit()`
	def __iter_candidates(self, wl: dict[str, str]) -> list[str]:
		seen, out = (set(), [])
		self.__collect_selective_roots(seen, out)
		for rel_root in self.__RECURSIVE_ROOTS:
			self.__walk_tree(self.__store / rel_root, seen, out)
		# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
		if MagentoMonorepoPathMapper.is_monorepo_checkout(self.__store):
			self.__walk_tree(self.__store / 'app/code/Magento', seen, out)
		for low, orig in sorted(wl.items()):
			if low not in seen and (self.__store / orig).is_file() and (not (self.__store / orig).is_symlink()) and (not self.__is_skip_whitelist(low)):
				self.__push_candidate(orig, seen, out)
		return out
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`CoreModificationAuditor.__walk_tree()`
	def __prune_subdirs(self, cur: Path, dnames: list[str]) -> None:
		rel_dir = cur.relative_to(self.__store).as_posix().lower()
		parts = rel_dir.split('/')
		kept: list[str] = []
		for dn in sorted(dnames):
			low_dn = dn.lower()
			if low_dn in self.__SKIP_DIR_NAMES or (cur / dn).is_symlink():
				continue
			if 'vendor' == rel_dir and low_dn in self.__SKIP_VENDOR_TOP:
				continue
			if 2 == len(parts) and 'vendor' == parts[0] and f'{parts[1]}/{low_dn}' in (*self.__owned_pkgs, 'magento/magento2-base'):
				continue
			kept.append(dn)
		dnames[:] = kept
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`CoreModificationAuditor.__iter_candidates()`
	def __walk_tree(self, base: Path, seen: set[str], out: list[str]) -> None:
		if base.is_dir() and (not base.is_symlink()):
			for dirpath, dirnames, filenames in os.walk(base, followlinks=False):
				cur = Path(dirpath)
				self.__prune_subdirs(cur, dirnames)
				rel_dir = cur.relative_to(self.__store).as_posix()
				for fn in sorted(filenames):
					if self.__is_leftover(fn) or ('vendor' == rel_dir.lower() and 'autoload.php' == fn.lower()) or (cur / fn).is_symlink():
						continue
					self.__push_candidate(f'{rel_dir}/{fn}', seen, out)
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`Df.Apps.Magento.Sync.GitignoreRegistrySynchronizer.GitignoreRegistrySynchronizer.sync()`
	# @used-by tests/101–120/104.py::T104::t14
	# @used-by tests/101–120/104.py::T104::t2
	# @used-by tests/101–120/104.py::T104::t3
	# @used-by tests/1–20/16.py::T16::t1
	# @used-by tests/1–20/16.py::T16::t10
	# @used-by tests/1–20/16.py::T16::t9
	# @used-by tests/21–40/38.py::T38::t3
	# @used-by tests/61–80/69.py::T69::t12
	# @used-by tests/61–80/69.py::T69::t13
	# @used-by tests/61–80/69.py::T69::t15
	# @used-by tests/61–80/69.py::T69::t16
	# @used-by tests/61–80/69.py::T69::t17
	def audit(self) -> dict[str, Any]:
		wl = self.read_gitignore_whitelist(self.__store)
		# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
		# 2026-12-28
		# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
		# https://github.com/dmitry-ai/harness/issues/1140
		state: dict[str, Any] = {'checked': 0, 'checked_core': 0, 'core': [], 'diffs_summary': {}, 'patch_added': [], 'pkg_matched': {}, 'stale': [], 'untracked': [], 'unverified': 0, 'unverified_core': 0, 'win': []}
		cands = self.__iter_candidates(wl)
		# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
		if hasattr(self.__ref, 'prewarm'):
			self.__ref.prewarm(cands)
		for rel in cands:
			self.__audit_one(rel, wl, state)
		untracked, stale = (tuple(sorted(set(state['untracked']))), tuple(sorted(set(state['stale']))))
		ver = self.__ref.core_version or 'unknown'
		missing_ref = (not self.__ref.has_reference_source()) or (0 == state['checked_core'] and 0 < state['unverified_core'])
		errors = (f'CLEAN_REFERENCE_MISSING:{ver}',) if missing_ref else ()
		valid = all((not errors, not untracked, not stale))
		return {'checked_count': state['checked'], 'core_modifications': tuple(sorted(set(state['core']))), 'core_version': self.__ref.core_version, 'diffs_summary': {k: state['diffs_summary'][k] for k in sorted(state['diffs_summary'])}, 'errors': errors, 'patch_added_files': tuple(sorted(set(state['patch_added']))), 'reference_available': not missing_ref, 'stale_clean_entries': stale, 'store_root': self.__store.as_posix(), 'untracked_modifications': untracked, 'unverified_count': state['unverified'], 'valid': valid, 'whitelisted_count': len(wl), 'win_adaptations': tuple(sorted(set(state['win'])))}
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :meth:`CoreModificationAuditor.__summarize_diff()`
	# @used-by :meth:`CoreModificationAuditor.__summarize_patch_added()`
	# @used-by :meth:`CoreModificationAuditor.sha256_lf()`
	@classmethod
	def __is_binary(cls, rel_path: str, raw: bytes) -> bool:
		return Path(rel_path).suffix.lower() in cls.__BINARY_SUFFIXES or b'\x00' in raw[:8192]
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`CoreModificationAuditor.__audit_one()`
	@staticmethod
	def __is_committed_monorepo_win(rel: str, raw: bytes, ref: dict[str, Any]) -> bool:
		if 'monorepo_head' != ref.get('source') or (not WinAdaptationCatalog.is_canonical_path(rel)):
			r = False
		else:
			txt = raw.decode('utf-8', errors='replace')
			clean_txt = ref['bytes'].decode('utf-8', errors='replace') if isinstance(ref.get('bytes'), bytes) else ''
			r = WinAdaptationCatalog.matches_canonical_adaptation(rel, txt, clean_text=clean_txt, allow_pre_adapted_clean=True)
		return r
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`CoreModificationAuditor.__collect_selective_roots()`
	# @used-by :meth:`CoreModificationAuditor.__walk_tree()`
	@classmethod
	def __is_leftover(cls, name: str) -> bool:
		low = name.lower()
		return any((low.endswith(suf) for suf in cls.__LEFTOVER_SUFFIXES))
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`CoreModificationAuditor.__collect_selective_roots()`
	# @used-by :meth:`CoreModificationAuditor.__iter_candidates()`
	# @used-by :meth:`CoreModificationAuditor.__walk_tree()`
	@staticmethod
	def __push_candidate(rel: str, seen: set[str], out: list[str]) -> None:
		norm = WinAdaptationCatalog.normalize_path(rel)
		low = norm.lower()
		if low not in seen:
			seen.add(low)
			out.append(norm)
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :meth:`CoreModificationAuditor.__classify_modified()`
	@classmethod
	def __summarize_diff(cls, rel: str, raw: bytes, ref_bytes: Any) -> dict[str, Any]:
		if (not isinstance(ref_bytes, bytes)) or cls.__is_binary(rel, raw) or cls.__is_binary(rel, ref_bytes):
			r: dict[str, Any] = {'added_lines': 0, 'hunks': 1, 'removed_lines': 0, 'status': 'binary_modified'}
		else:
			base_l = ref_bytes.replace(b'\r\n', b'\n').replace(b'\r', b'\n').decode('utf-8', errors='replace').splitlines()
			cur_l = raw.replace(b'\r\n', b'\n').replace(b'\r', b'\n').decode('utf-8', errors='replace').splitlines()
			ops = [op for op in difflib.SequenceMatcher(None, base_l, cur_l, autojunk=False).get_opcodes() if 'equal' != op[0]]
			r = {'added_lines': sum((op[4] - op[3] for op in ops)), 'hunks': len(ops), 'removed_lines': sum((op[2] - op[1] for op in ops)), 'status': 'modified'}
		return r
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :meth:`CoreModificationAuditor.__audit_unmatched()`
	@classmethod
	def __summarize_patch_added(cls, rel: str, raw: bytes) -> dict[str, Any]:
		if cls.__is_binary(rel, raw):
			r: dict[str, Any] = {'added_lines': 0, 'hunks': 1, 'removed_lines': 0, 'status': 'binary_patch_added'}
		else:
			cnt = len(raw.replace(b'\r\n', b'\n').replace(b'\r', b'\n').decode('utf-8', errors='replace').splitlines())
			r = {'added_lines': cnt, 'hunks': 1, 'removed_lines': 0, 'status': 'patch_added'}
		return r
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`CoreModificationAuditor.audit()`
	# @used-by :meth:`Df.Apps.Magento.Sync.GitignoreRegistrySynchronizer.GitignoreRegistrySynchronizer.__build_diagnostic()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__local_confined_hashes()`
	# @used-by tests/1–20/16.py::T16::t8
	@staticmethod
	def read_gitignore_whitelist(store_root: Path | str) -> dict[str, str]:
		gi = Path(store_root).resolve() / '.gitignore'
		out: dict[str, str] = {}
		if gi.is_file():
			for line in gi.read_text(encoding='utf-8', errors='replace').splitlines():
				s = line.strip()
				if s.startswith('!/'):
					body = s[2:]
					if body and (not body.endswith('/')) and (not body.startswith((' ', '\t', '/'))) and (not any((ch in body for ch in ('*', '?', '[')))):
						try:
							norm = WinAdaptationCatalog.normalize_path(body)
						except ValueError:
							continue
						out.setdefault(norm.lower(), norm)
		return out
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`CoreModificationAuditor.__audit_one()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__collect_baseline_b64()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__local_confined_hashes()`
	# @used-by tests/41–60/46.py::T46::t11
	@classmethod
	def sha256_lf(cls, rel_path: str, raw: bytes) -> str:
		# 2026-12-28
		# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
		# https://github.com/dmitry-ai/harness/issues/1140
		norm = raw if cls.__is_binary(rel_path, raw) else raw.replace(b'\r\n', b'\n').replace(b'\r', b'\n')
		return hashlib.sha256(norm).hexdigest()