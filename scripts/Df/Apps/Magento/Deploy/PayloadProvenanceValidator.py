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
# 2026-12-27
# "Encapsulate deploy options in Value Objects with per-path env config gating":
# https://github.com/dmitry-ai/harness/issues/1092
from Df.Harness.Deploy.ProvenanceValidationOptions import ProvenanceValidationOptions
import hashlib
# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
class PayloadProvenanceValidator:
	# 2026-12-27
	# "Encapsulate deploy options in Value Objects with per-path env config gating":
	# https://github.com/dmitry-ai/harness/issues/1092
	ENV_SENSITIVE_EXACT = frozenset({'.htaccess', '.user.ini', 'app/etc/config.php', 'php.ini', 'pub/.htaccess', 'pub/.user.ini', 'pub/robots.txt', 'robots.txt'})
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__init__()`
	# @used-by tests/121–140/125.py::T125::t6
	# @used-by tests/1–20/15.py::T15::_warm_deploy
	# @used-by tests/1–20/15.py::T15::t11
	# @used-by tests/1–20/15.py::T15::t13
	# @used-by tests/1–20/15.py::T15::t2
	# @used-by tests/1–20/15.py::T15::t3
	# @used-by tests/21–40/32.py::T32::t5
	# @used-by tests/21–40/40.py::T40::t10
	# @used-by tests/21–40/40.py::T40::t13
	# @used-by tests/21–40/40.py::T40::t14
	# @used-by tests/21–40/40.py::T40::t15
	def __init__(self, store_root: Path | str, config: MagentoProjectConfig, *, project_root: Path | str | None=None, git_blob_fn: Callable[[Path, str], bytes | None] | None=None, release_spec: Any=None) -> None:
		self.__store, self.__config = (Path(store_root).resolve(), config)
		self.__project_root = Path(project_root).resolve() if None is not project_root else Path(str(config.to_dict()['project_root'])).resolve()
		self.__git_blob = git_blob_fn if None is not git_blob_fn else self.__default_git_blob
		self.__rel_spec = release_spec if None is not release_spec else ModuleReleaseSpecification()
		self.__clf = VendorPathClassifier(config)
		# 2026-12-28
		# "Permit verified Magento clean-core restoration across boundary guards":
		# https://github.com/dmitry-ai/harness/issues/1147
		self.__ref_clf: VendorPathClassifier | None = None
	# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
	# @used-by :meth:`PayloadProvenanceValidator.__check_safety_upload()`
	# @used-by :meth:`PayloadProvenanceValidator.__validate_delete()`
	# @used-by :meth:`PayloadProvenanceValidator.validate_safety()`
	def __check_foreign_vendor(self, rel: str, whitelist: set[str], *, is_delete: bool) -> str | None:
		low = rel.lower()
		return f"FOREIGN_VENDOR_{'DELETE' if is_delete else 'UPLOAD'}_FORBIDDEN: Unregistered third-party vendor file '{rel}' cannot be {'deleted' if is_delete else 'copied'} across environments; {'manage' if is_delete else 'install'} via Composer on target" if low.startswith('vendor/') and VendorPathClassifier.OUR_MODULE != self.__clf.classify(rel)['classification'] and low not in whitelist else None
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`PayloadProvenanceValidator.__validate_delete()`
	# @used-by :meth:`PayloadProvenanceValidator.__validate_upload()`
	def __check_git_head_bytes(self, repo: Path, rel: str, expected: bytes | None, label: str, errors: list[str]) -> None:
		head_raw = self.__git_blob(repo, rel)
		if None is expected:
			errors.append(f"GIT_HEAD_MISMATCH: Deleted file '{label}' still exists in committed HEAD of {repo}") if None is not head_raw else None
		elif None is head_raw:
			errors.append(f"GIT_HEAD_MISMATCH: Uploaded file '{label}' is not committed in HEAD of {repo}")
		elif hashlib.sha256(self.__normalize_bytes(rel, head_raw)).hexdigest() != hashlib.sha256(expected).hexdigest():
			errors.append(f"GIT_HEAD_MISMATCH: Uploaded file '{label}' differs from committed HEAD of {repo}")
	# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
	# @used-by :meth:`PayloadProvenanceValidator.validate_safety()`
	def __check_safety_upload(self, rel: str, data: bytes, whitelist: set[str], options: ProvenanceValidationOptions) -> str | None:
		low = rel.lower()
		if None is not (blk := self.__check_blocked_path(rel, low, is_delete=False)):
			r: str | None = blk
		elif low.startswith('patches/') or low.endswith(('.diff', '.patch')) or ('composer.json' == low and VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION == self.__clf.classify(rel, candidate_text=data.decode('utf-8', errors='replace'))['classification']):
			r = f"PATCH_ARTIFACT_FORBIDDEN: '{rel}' cannot be deployed; track whole modified files"
		# 2026-12-27
		# "Encapsulate deploy options in Value Objects with per-path env config gating":
		# https://github.com/dmitry-ai/harness/issues/1092
		elif None is not (env_err := self.__check_env_sensitive(rel, options)):
			r = env_err
		# 2026-12-28
		# "Permit verified Magento clean-core restoration across boundary guards":
		# https://github.com/dmitry-ai/harness/issues/1147
		elif None is not (fv := self.__check_foreign_vendor(rel, whitelist, is_delete=False)) and (not self.__is_clean_core_restore(rel, data, whitelist)):
			r = fv
		else:
			r = None
		return r
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`PayloadProvenanceValidator.__is_clean_core_restore()`
	def __clean_classifier(self) -> VendorPathClassifier:
		if None is self.__ref_clf:
			self.__ref_clf = VendorPathClassifier.for_store(self.__config, self.__store, project_root=self.__project_root)
		return self.__ref_clf
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`PayloadProvenanceValidator.__check_safety_upload()`
	# @used-by :meth:`PayloadProvenanceValidator.__validate_upload()`
	def __is_clean_core_restore(self, rel: str, data: bytes, whitelist: set[str]) -> bool:
		return rel.lower() not in whitelist and self.__clf.classify(rel)['classification'] in (VendorPathClassifier.WIN_ADAPTATION, VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION) and None is self.__git_blob(self.__store, rel) and VendorPathClassifier.CLEAN_CORE_RESTORE == self.__clean_classifier().classify_bytes(rel, data)['classification']
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`PayloadProvenanceValidator.validate_safety()`
	# @used-by :meth:`PayloadProvenanceValidator.validate_workspace()`
	def __read_gitignore_whitelist(self) -> set[str]:
		# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
		head_raw, gi = (self.__git_blob(self.__store, '.gitignore'), self.__store / '.gitignore')
		raw = head_raw.decode('utf-8', errors='replace') if None is not head_raw else ('' if (self.__store / '.git').exists() else (gi.read_text(encoding='utf-8', errors='replace') if gi.is_file() else ''))
		return {b.replace('\\', '/').lower() for ln in raw.splitlines() if (s := ln.strip()).startswith('!/') and (b := s[2:]) and (not b.endswith('/')) and (not b.startswith((' ', '\t', '/')))}
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`PayloadProvenanceValidator.validate_workspace()`
	def __validate_delete(self, rel: str, whitelist: set[str], touched_owned: dict[str, Path], non_git: list[str], errors: list[str]) -> None:
		low = rel.lower()
		# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
		# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
		if None is not (err := self.__check_blocked_path(rel, low, is_delete=True) or self.__check_foreign_vendor(rel, whitelist, is_delete=True)):
			errors.append(err)
		else:
			cls_res = self.__clf.classify(rel)
			kind, pkg = (cls_res['classification'], cls_res['package'])
			if VendorPathClassifier.OUR_MODULE == kind:
				touched_owned[pkg] = (mrepo := self.resolve_owned_repo(pkg))
				self.__check_git_head_bytes(mrepo, '/'.join(rel.split('/')[3:]), None, rel, errors)
			elif VendorPathClassifier.STORE_CUSTOM == kind and self.__is_non_git_allowed(low):
				non_git.append(rel)
			else:
				errors.append(f"GITIGNORE_STALE_DELETE: Deleted core/vendor file '{rel}' must be removed from root .gitignore") if kind in (VendorPathClassifier.WIN_ADAPTATION, VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION) and low in whitelist else None
				self.__check_git_head_bytes(self.__store, rel, None, rel, errors)
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`PayloadProvenanceValidator.validate_workspace()`
	def __validate_upload(self, rel: str, data: bytes, whitelist: set[str], touched_owned: dict[str, Path], non_git: list[str], errors: list[str]) -> None:
		low = rel.lower()
		# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
		if None is not (blk := self.__check_blocked_path(rel, low, is_delete=False)):
			errors.append(blk)
		else:
			cls_res = self.__clf.classify(rel, candidate_text=data.decode('utf-8', errors='replace') if 'composer.json' == low else None)
			kind, pkg = (cls_res['classification'], cls_res['package'])
			if low.startswith('patches/') or low.endswith(('.diff', '.patch')) or ('composer.json' == low and VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION == kind):
				errors.append(f"PATCH_ARTIFACT_FORBIDDEN: '{rel}' cannot be deployed; track whole modified files")
			elif VendorPathClassifier.OUR_MODULE == kind:
				touched_owned[pkg] = (mrepo := self.resolve_owned_repo(pkg))
				self.__check_git_head_bytes(mrepo, '/'.join(rel.split('/')[3:]), data, rel, errors)
			elif VendorPathClassifier.STORE_CUSTOM == kind and self.__is_non_git_allowed(low):
				non_git.append(rel)
			# 2026-12-28
			# "Permit verified Magento clean-core restoration across boundary guards":
			# https://github.com/dmitry-ai/harness/issues/1147
			elif not (kind in (VendorPathClassifier.WIN_ADAPTATION, VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION) and self.__is_clean_core_restore(rel, data, whitelist)):
				errors.append(f"GITIGNORE_UNREGISTERED: Core/vendor file '{rel}' lacks '!/{rel}' entry in root .gitignore") if kind in (VendorPathClassifier.WIN_ADAPTATION, VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION) and low not in whitelist else None
				self.__check_git_head_bytes(self.__store, rel, data, rel, errors)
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
		loc = '' if cand.is_dir() and (cand / '.git').exists() else str((ComposerModuleLocator.locate_owned(self.__project_root, self.__store, self.__config).get(pkg) or {}).get('path') or '').strip()
		return Path(loc).resolve() if loc else cand.resolve()
	# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._validate_payload_safety()`
	# @used-by tests/121–140/125.py::T125::t6
	# @used-by tests/21–40/40.py::T40::t10
	# @used-by tests/21–40/40.py::T40::t13
	# @used-by tests/21–40/40.py::T40::t15
	def validate_safety(self, workspace: PayloadWorkspace, options: ProvenanceValidationOptions | None=None) -> list[str]:
		# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
		# 2026-12-27
		# "Encapsulate deploy options in Value Objects with per-path env config gating":
		# https://github.com/dmitry-ai/harness/issues/1092
		opts, wl = (options if None is not options else ProvenanceValidationOptions(), self.__read_gitignore_whitelist())
		up = [e for rel, data in sorted(workspace.upload_map().items()) if None is not (e := self.__check_safety_upload(rel, data, wl, opts))]
		dl = [e for rel in workspace.delete_paths if None is not (e := self.__check_blocked_path(rel, rel.lower(), is_delete=True) or self.__check_env_sensitive(rel, opts) or self.__check_foreign_vendor(rel, wl, is_delete=True))]
		return [*up, *dl]
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._validate_payload()`
	# @used-by tests/121–140/125.py::T125::t6
	# @used-by tests/1–20/15.py::T15::_warm_deploy
	# @used-by tests/1–20/15.py::T15::t11
	# @used-by tests/1–20/15.py::T15::t2
	# @used-by tests/1–20/15.py::T15::t3
	# @used-by tests/21–40/32.py::T32::t5
	# @used-by tests/21–40/40.py::T40::t10
	# @used-by tests/21–40/40.py::T40::t13
	# @used-by tests/21–40/40.py::T40::t14
	# @used-by tests/21–40/40.py::T40::t15
	def validate_workspace(self, workspace: PayloadWorkspace, options: ProvenanceValidationOptions | None=None) -> dict[str, Any]:
		# 2026-12-27
		# "Encapsulate deploy options in Value Objects with per-path env config gating":
		# https://github.com/dmitry-ai/harness/issues/1092
		opts, errors, non_git, touched_owned, wl = (options if None is not options else ProvenanceValidationOptions(), [], [], {}, self.__read_gitignore_whitelist())
		# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
		for rel, data in sorted(workspace.upload_map().items()):
			errors.append(env_err) if None is not (env_err := self.__check_env_sensitive(rel, opts)) else None
			self.__validate_upload(rel, data, wl, touched_owned, non_git, errors)
		for rel in workspace.delete_paths:
			errors.append(env_err) if None is not (env_err := self.__check_env_sensitive(rel, opts)) else None
			self.__validate_delete(rel, wl, touched_owned, non_git, errors)
		rel_info: dict[str, dict[str, Any]] = {}
		for pkg, mrepo in sorted(touched_owned.items()):
			rel_info[pkg] = (ev := self.__rel_spec.evaluate_repo(mrepo, offline=opts.offline))
			errors.append(f"MODULE_RELEASE_REQUIRED: {pkg} ({'; '.join(ev.get('errors') or ('unreleased',))})") if not ev.get('released') else None
		return {'errors': errors, 'non_git_paths': tuple(sorted(set(non_git))), 'releases': rel_info, 'touched_owned': sorted(touched_owned), 'valid': not errors}
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :meth:`PayloadProvenanceValidator.__check_safety_upload()`
	# @used-by :meth:`PayloadProvenanceValidator.__validate_delete()`
	# @used-by :meth:`PayloadProvenanceValidator.__validate_upload()`
	# @used-by :meth:`PayloadProvenanceValidator.validate_safety()`
	@classmethod
	def __check_blocked_path(cls, rel: str, low: str, *, is_delete: bool) -> str | None:
		return f"DENYLIST_PATH: Runtime path '{rel}' {'cannot be deleted by' if is_delete else 'is forbidden in'} deploy payload" if cls.__is_denied(low) else (f"NON_GIT_EXECUTABLE_FORBIDDEN: Executable or server-config {'path' if is_delete else 'file'} '{rel}' is forbidden under pub/media/" if low.startswith('pub/media/') and cls.__has_blocked_non_git_ext(low) else None)
	# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
	# @used-by :meth:`PayloadProvenanceValidator.__check_safety_upload()`
	# @used-by :meth:`PayloadProvenanceValidator.validate_safety()`
	# @used-by :meth:`PayloadProvenanceValidator.validate_workspace()`
	@classmethod
	def __check_env_sensitive(cls, rel: str, options: ProvenanceValidationOptions) -> str | None:
		# 2026-12-27
		# "Encapsulate deploy options in Value Objects with per-path env config gating":
		# https://github.com/dmitry-ai/harness/issues/1092
		return f"ENV_SENSITIVE_FILE_BLOCKED: Environment-specific config '{rel}' cannot be transferred across environments without explicit --allow-env-path '{rel}'" if 'remote' == options.target_kind and rel.lower() in cls.ENV_SENSITIVE_EXACT and (not options.is_env_path_allowed(rel)) else None
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`PayloadProvenanceValidator.__init__()`
	@staticmethod
	def __default_git_blob(repo: Path, rel: str) -> bytes | None:
		return GitBatchBlobReader.read_batch_bytes(repo, (f'HEAD:{rel}',)).get(f'HEAD:{rel}')
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :meth:`PayloadProvenanceValidator.__check_blocked_path()`
	# @used-by :meth:`PayloadProvenanceValidator.__is_non_git_allowed()`
	@staticmethod
	def __has_blocked_non_git_ext(low: str) -> bool:
		return low.endswith(('.htaccess', '.ini', '.phar', '.php', '.phtml')) or Path(low).name in ('.htaccess', '.user.ini')
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`PayloadProvenanceValidator.__check_blocked_path()`
	@staticmethod
	def __is_denied(low: str) -> bool:
		# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
		parts = low.split('/')
		base = parts[-1]
		# 2026-12-27
		# "Encapsulate deploy options in Value Objects with per-path env config gating":
		# https://github.com/dmitry-ai/harness/issues/1092
		env_bak = low.startswith('app/etc/env.') or base.startswith(('env.php.', 'env.php~')) or ('env.php' != base and base.startswith('env.') and base.endswith('.php'))
		return any((low in ('.env', 'app/etc/env.php', 'auth.json', 'composer.lock', 'vendor/autoload.php'), '.git' in parts, low.startswith(('.git/', 'generated/', 'pub/static/', 'var/', 'vendor/bin/', 'vendor/composer/')), base in ('.env', 'auth.json', 'composer.lock', 'composer.phar'), base.startswith(('.env.', 'id_rsa', 'id_ed25519')), env_bak, low.endswith(('.kdbx', '.key', '.p12', '.pem', '.pfx'))))
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`PayloadProvenanceValidator.__validate_delete()`
	# @used-by :meth:`PayloadProvenanceValidator.__validate_upload()`
	# @used-by :meth:`PayloadProvenanceValidator.compute_non_git_digests()`
	@classmethod
	def __is_non_git_allowed(cls, low: str) -> bool:
		# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
		return (low.startswith('pub/media/') or (low.startswith('pub/') and 1 == low.count('/'))) and (not cls.__has_blocked_non_git_ext(low))
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`PayloadProvenanceValidator.__check_git_head_bytes()`
	@staticmethod
	def __normalize_bytes(rel: str, raw: bytes) -> bytes:
		return raw if Path(rel).suffix.lower() in VendorPathClassifier.BINARY_SUFFIXES or b'\x00' in raw[:8192] else raw.replace(b'\r\n', b'\n').replace(b'\r', b'\n')
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._capture_preflight()`
	# @used-by tests/1–20/15.py::T15::t2
	@staticmethod
	def check_core_version_parity(local_version: str, remote_version: str) -> list[str]:
		lv, rv = (str(local_version or '').strip().lstrip('v'), str(remote_version or '').strip().lstrip('v'))
		return [f'CORE_VERSION_UNKNOWN: local={lv!r} remote={rv!r}; cannot verify Magento core parity'] if (not lv) or (not rv) else ([f'CORE_VERSION_MISMATCH: local={lv} remote={rv}; run harness.py magento-sync pull-snapshot before deploying'] if lv != rv else [])
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.collect_non_git_digests()`
	# @used-by tests/21–40/32.py::T32::t5
	@classmethod
	def compute_non_git_digests(cls, workspace: PayloadWorkspace, config: MagentoProjectConfig) -> dict[str, str]:
		clf = VendorPathClassifier(config)
		ok = lambda rel: VendorPathClassifier.STORE_CUSTOM == clf.classify(rel)['classification'] and cls.__is_non_git_allowed(rel.lower())
		return {**{rel: hashlib.sha256(data).hexdigest() for rel, data in sorted(workspace.upload_map().items()) if ok(rel)}, **{rel: 'DELETED' for rel in workspace.delete_paths if ok(rel)}}