# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Common.CleanCoreReferenceProvider import CleanCoreReferenceProvider
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.VendorPathClassifier import VendorPathClassifier
from Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification import ModuleReleaseSpecification
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Harness.Deploy.PayloadWorkspace import PayloadWorkspace
import hashlib
# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
class PayloadProvenanceValidator:
	__BINARY_SUFFIXES = frozenset({'.avif', '.bmp', '.eot', '.gif', '.gz', '.ico', '.jpeg', '.jpg', '.otf', '.pdf', '.png', '.tar', '.ttf', '.webp', '.woff', '.woff2', '.zip'})
	__DENY_EXACT = frozenset({'app/etc/env.php'})
	__DENY_PREFIXES = ('.git/', 'generated/', 'pub/static/', 'var/')
	__NON_GIT_BLOCK_EXTS = frozenset({'.htaccess', '.ini', '.phar', '.php', '.phtml'})
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	__NON_GIT_BLOCK_NAMES = frozenset({'.htaccess', '.user.ini'})
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__init__()`
	# @used-by tests/1–20/15.py::T15::t11
	# @used-by tests/1–20/15.py::T15::t13
	# @used-by tests/1–20/15.py::T15::t2
	# @used-by tests/1–20/15.py::T15::t3
	# @used-by tests/21–40/32.py::T32::t5
	def __init__(self, store_root: Path | str, config: MagentoProjectConfig, *, project_root: Path | str | None=None, git_blob_fn: Callable[[Path, str], bytes | None] | None=None, release_spec: Any=None) -> None:
		self.__store = Path(store_root).resolve()
		self.__config = config
		self.__project_root = Path(project_root).resolve() if None is not project_root else Path(str(config.to_dict()['project_root'])).resolve()
		self.__git_blob = git_blob_fn if None is not git_blob_fn else self.__default_git_blob
		self.__rel_spec = release_spec if None is not release_spec else ModuleReleaseSpecification()
		self.__clf = VendorPathClassifier(config)
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :meth:`PayloadProvenanceValidator.__validate_delete()`
	# @used-by :meth:`PayloadProvenanceValidator.__validate_upload()`
	# @used-by :meth:`PayloadProvenanceValidator.validate_safety()`
	@classmethod
	def __check_blocked_path(cls, rel: str, low: str, *, is_delete: bool) -> str | None:
		if cls.__is_denied(low):
			r: str | None = f"DENYLIST_PATH: Runtime path '{rel}' {'cannot be deleted by' if is_delete else 'is forbidden in'} deploy payload"
		elif low.startswith('pub/media/') and cls.__has_blocked_non_git_ext(low):
			r = f"NON_GIT_EXECUTABLE_FORBIDDEN: Executable or server-config {'path' if is_delete else 'file'} '{rel}' is forbidden under pub/media/"
		else:
			r = None
		return r
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`PayloadProvenanceValidator.__validate_delete()`
	# @used-by :meth:`PayloadProvenanceValidator.__validate_upload()`
	def __check_git_head_bytes(self, repo: Path, rel: str, expected: bytes | None, label: str, errors: list[str]) -> None:
		head_raw = self.__git_blob(repo, rel)
		if None is expected:
			if None is not head_raw:
				errors.append(f"GIT_HEAD_MISMATCH: Deleted file '{label}' still exists in committed HEAD of {repo}")
		elif None is head_raw:
			errors.append(f"GIT_HEAD_MISMATCH: Uploaded file '{label}' is not committed in HEAD of {repo}")
		else:
			norm_head = self.__normalize_bytes(rel, head_raw)
			if hashlib.sha256(norm_head).hexdigest() != hashlib.sha256(expected).hexdigest():
				errors.append(f"GIT_HEAD_MISMATCH: Uploaded file '{label}' differs from committed HEAD of {repo}")
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`PayloadProvenanceValidator.__init__()`
	@staticmethod
	def __default_git_blob(repo: Path, rel: str) -> bytes | None:
		spec = f'HEAD:{rel}'
		return GitBatchBlobReader.read_batch_bytes(repo, (spec,)).get(spec)
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :meth:`PayloadProvenanceValidator.__check_blocked_path()`
	# @used-by :meth:`PayloadProvenanceValidator.__is_non_git_allowed()`
	@classmethod
	def __has_blocked_non_git_ext(cls, low: str) -> bool:
		return low.endswith(tuple(cls.__NON_GIT_BLOCK_EXTS)) or Path(low).name in cls.__NON_GIT_BLOCK_NAMES
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`PayloadProvenanceValidator.__check_blocked_path()`
	@classmethod
	def __is_denied(cls, low: str) -> bool:
		return low in cls.__DENY_EXACT or any((low.startswith(p) for p in cls.__DENY_PREFIXES))
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`PayloadProvenanceValidator.__validate_delete()`
	# @used-by :meth:`PayloadProvenanceValidator.__validate_upload()`
	# @used-by :meth:`PayloadProvenanceValidator.compute_non_git_digests()`
	@classmethod
	def __is_non_git_allowed(cls, low: str) -> bool:
		# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
		is_root_pub = low.startswith('pub/') and 1 == low.count('/')
		return (low.startswith('pub/media/') or is_root_pub) and (not cls.__has_blocked_non_git_ext(low))
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`PayloadProvenanceValidator.__check_git_head_bytes()`
	@classmethod
	def __normalize_bytes(cls, rel: str, raw: bytes) -> bytes:
		is_bin = Path(rel).suffix.lower() in cls.__BINARY_SUFFIXES or b'\x00' in raw[:8192]
		return raw if is_bin else raw.replace(b'\r\n', b'\n').replace(b'\r', b'\n')
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`PayloadProvenanceValidator.validate_workspace()`
	def __read_gitignore_whitelist(self) -> set[str]:
		# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
		head_raw = self.__git_blob(self.__store, '.gitignore')
		if None is not head_raw:
			raw = head_raw.decode('utf-8', errors='replace')
		elif (self.__store / '.git').exists():
			raw = ''
		else:
			gi = self.__store / '.gitignore'
			raw = gi.read_text(encoding='utf-8', errors='replace') if gi.is_file() else ''
		out: set[str] = set()
		for line in raw.splitlines():
			s = line.strip()
			if s.startswith('!/'):
				body = s[2:]
				if body and (not body.endswith('/')) and (not body.startswith((' ', '\t', '/'))):
					out.add(body.replace('\\', '/').lower())
		return out
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`PayloadProvenanceValidator.validate_workspace()`
	def __validate_delete(self, rel: str, whitelist: set[str], touched_owned: dict[str, Path], non_git: list[str], errors: list[str]) -> None:
		low = rel.lower()
		# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
		if None is not (blk := self.__check_blocked_path(rel, low, is_delete=True)):
			errors.append(blk)
		else:
			cls_res = self.__clf.classify(rel)
			kind, pkg = (cls_res['classification'], cls_res['package'])
			if VendorPathClassifier.OUR_MODULE == kind:
				mrepo = self.resolve_owned_repo(pkg)
				touched_owned[pkg] = mrepo
				self.__check_git_head_bytes(mrepo, '/'.join(rel.split('/')[3:]), None, rel, errors)
			elif VendorPathClassifier.STORE_CUSTOM == kind and self.__is_non_git_allowed(low):
				non_git.append(rel)
			else:
				if kind in (VendorPathClassifier.WIN_ADAPTATION, VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION) and low in whitelist:
					errors.append(f"GITIGNORE_STALE_DELETE: Deleted core/vendor file '{rel}' must be removed from root .gitignore")
				self.__check_git_head_bytes(self.__store, rel, None, rel, errors)
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`PayloadProvenanceValidator.validate_workspace()`
	def __validate_upload(self, rel: str, data: bytes, whitelist: set[str], touched_owned: dict[str, Path], non_git: list[str], errors: list[str]) -> None:
		low = rel.lower()
		# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
		if None is not (blk := self.__check_blocked_path(rel, low, is_delete=False)):
			errors.append(blk)
		else:
			txt = data.decode('utf-8', errors='replace') if 'composer.json' == low else None
			cls_res = self.__clf.classify(rel, candidate_text=txt)
			kind, pkg = (cls_res['classification'], cls_res['package'])
			if low.startswith('patches/') or low.endswith(('.diff', '.patch')) or ('composer.json' == low and VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION == kind):
				errors.append(f"PATCH_ARTIFACT_FORBIDDEN: '{rel}' cannot be deployed; track whole modified files")
			elif VendorPathClassifier.OUR_MODULE == kind:
				mrepo = self.resolve_owned_repo(pkg)
				touched_owned[pkg] = mrepo
				self.__check_git_head_bytes(mrepo, '/'.join(rel.split('/')[3:]), data, rel, errors)
			elif VendorPathClassifier.STORE_CUSTOM == kind and self.__is_non_git_allowed(low):
				non_git.append(rel)
			else:
				if kind in (VendorPathClassifier.WIN_ADAPTATION, VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION) and low not in whitelist:
					errors.append(f"GITIGNORE_UNREGISTERED: Core/vendor file '{rel}' lacks '!/{rel}' entry in root .gitignore")
				self.__check_git_head_bytes(self.__store, rel, data, rel, errors)
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._capture_preflight()`
	# @used-by tests/1–20/15.py::T15::t2
	@staticmethod
	def check_core_version_parity(local_version: str, remote_version: str) -> list[str]:
		lv = str(local_version or '').strip().lstrip('v')
		rv = str(remote_version or '').strip().lstrip('v')
		if not lv or not rv:
			r = [f'CORE_VERSION_UNKNOWN: local={lv!r} remote={rv!r}; cannot verify Magento core parity']
		elif lv != rv:
			r = [f'CORE_VERSION_MISMATCH: local={lv} remote={rv}; run harness.py magento-sync pull-snapshot before deploying']
		else:
			r = []
		return r
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.collect_non_git_digests()`
	# @used-by tests/21–40/32.py::T32::t5
	@classmethod
	def compute_non_git_digests(cls, workspace: PayloadWorkspace, config: MagentoProjectConfig) -> dict[str, str]:
		clf, out = (VendorPathClassifier(config), {})
		for rel, data in sorted(workspace.upload_map().items()):
			if VendorPathClassifier.STORE_CUSTOM == clf.classify(rel)['classification'] and cls.__is_non_git_allowed(rel.lower()):
				out[rel] = hashlib.sha256(data).hexdigest()
		for rel in workspace.delete_paths:
			if VendorPathClassifier.STORE_CUSTOM == clf.classify(rel)['classification'] and cls.__is_non_git_allowed(rel.lower()):
				out[rel] = 'DELETED'
		return out
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._capture_preflight()`
	def local_core_version(self) -> str:
		return CleanCoreReferenceProvider(self.__store, config=self.__config).core_version
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__build_owned_touches()`
	# @used-by :meth:`PayloadProvenanceValidator.__validate_delete()`
	# @used-by :meth:`PayloadProvenanceValidator.__validate_upload()`
	# @used-by tests/1–20/15.py::T15::t13
	def resolve_owned_repo(self, pkg: str) -> Path:
		cand = self.__store / 'vendor' / pkg
		if cand.is_dir() and (cand / '.git').exists():
			r = cand.resolve()
		else:
			entry = ComposerModuleLocator.locate_owned(self.__project_root, self.__store, self.__config).get(pkg) or {}
			loc_path = str(entry.get('path') or '').strip()
			r = Path(loc_path).resolve() if loc_path else cand.resolve()
		return r
	# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._validate_payload_safety()`
	def validate_safety(self, workspace: PayloadWorkspace) -> list[str]:
		errors: list[str] = []
		for rel, data in sorted(workspace.upload_map().items()):
			low = rel.lower()
			if None is not (blk := self.__check_blocked_path(rel, low, is_delete=False)):
				errors.append(blk)
			elif low.startswith('patches/') or low.endswith(('.diff', '.patch')) or ('composer.json' == low and VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION == self.__clf.classify(rel, candidate_text=data.decode('utf-8', errors='replace'))['classification']):
				errors.append(f"PATCH_ARTIFACT_FORBIDDEN: '{rel}' cannot be deployed; track whole modified files")
		for rel in workspace.delete_paths:
			if None is not (blk := self.__check_blocked_path(rel, rel.lower(), is_delete=True)):
				errors.append(blk)
		return errors
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._validate_payload()`
	# @used-by tests/1–20/15.py::T15::t11
	# @used-by tests/1–20/15.py::T15::t2
	# @used-by tests/1–20/15.py::T15::t3
	# @used-by tests/21–40/32.py::T32::t5
	def validate_workspace(self, workspace: PayloadWorkspace, *, offline: bool=False) -> dict[str, Any]:
		errors, non_git, touched_owned = ([], [], {})
		whitelist = self.__read_gitignore_whitelist()
		for rel, data in sorted(workspace.upload_map().items()):
			self.__validate_upload(rel, data, whitelist, touched_owned, non_git, errors)
		for rel in workspace.delete_paths:
			self.__validate_delete(rel, whitelist, touched_owned, non_git, errors)
		rel_info: dict[str, dict[str, Any]] = {}
		for pkg, mrepo in sorted(touched_owned.items()):
			ev = self.__rel_spec.evaluate_repo(mrepo, offline=offline)
			rel_info[pkg] = ev
			if not ev.get('released'):
				errs = '; '.join(ev.get('errors') or ('unreleased',))
				errors.append(f'MODULE_RELEASE_REQUIRED: {pkg} ({errs})')
		return {'errors': errors, 'non_git_paths': tuple(sorted(set(non_git))), 'releases': rel_info, 'touched_owned': sorted(touched_owned), 'valid': not errors}