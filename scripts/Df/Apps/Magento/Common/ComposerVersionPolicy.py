# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
from Df.Core.lib.git import df_git_read_text
import json
# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
# https://github.com/dmitry-ai/harness/issues/1316
class ComposerVersionPolicy:
	ASPECT_ID = 'magento.composer_version_digits'
	MAX_MINOR = 9
	MAX_PATCH = 9
	RULE_REF = 'MAGENTO-2'
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :meth:`ComposerVersionPolicy.audit_repo_version_bump()`
	@staticmethod
	def __parse_json(raw: str | None) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if isinstance(raw, str) and raw.strip():
			try:
				doc = json.loads(raw.lstrip('\ufeff'))
				r = doc if isinstance(doc, dict) else None
			except ValueError:
				r = None
		return r
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :meth:`ComposerVersionPolicy.audit_repo_version_bump()`
	@staticmethod
	def __read_repo_manifests(resolved: Path, commit_sha: str | None) -> tuple[str | None, str | None]:
		if None is not commit_sha:
			r: tuple[str | None, str | None] = (df_git_read_text(resolved, 'show', f'{commit_sha}:composer.json'), df_git_read_text(resolved, 'show', f'{commit_sha}^:composer.json'))
		else:
			cj = resolved / 'composer.json'
			cur = cj.read_text(encoding='utf-8-sig', errors='replace') if cj.is_file() else None
			prev = df_git_read_text(resolved, 'show', 'HEAD~1:composer.json') if (resolved / '.git').exists() else None
			r = (cur, prev)
		return r
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :meth:`Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification.ModuleReleaseSpecification.audit_composer_version_digits()`
	# @used-by tests/161–180/166.py::T166::t9
	@classmethod
	def audit_repo_version_bump(cls, repo: Path, *, rel_paths: Sequence[str] | None=None, commit_sha: str | None=None) -> str | None:
		r: str | None = None
		touched = None is rel_paths or any(('composer.json' == str(p or '').replace('\\', '/').lstrip('./').lower() for p in rel_paths))
		if touched:
			resolved = Path(repo).resolve()
			cur_raw, prev_raw = cls.__read_repo_manifests(resolved, commit_sha)
			cur_doc, prev_doc = (cls.__parse_json(cur_raw), cls.__parse_json(prev_raw))
			if cls.is_governed_manifest(cur_doc):
				new_ver = str((cur_doc or {}).get('version') or '').strip()
				old_ver = str((prev_doc or {}).get('version') or '').strip()
				if new_ver and new_ver != old_ver:
					label = str((cur_doc or {}).get('name') or resolved.name).strip()
					r = cls.violation_message(new_ver, prev_version=old_ver or None, repo_label=label, allow_v=True)
		return r
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :meth:`ComposerVersionPolicy.audit_repo_version_bump()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.ComposerVersionDigitsCheck.ComposerVersionDigitsCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification.ModuleReleaseSpecification.__check_create_tag_digits()`
	@staticmethod
	def is_governed_manifest(manifest: Mapping[str, Any] | None, *, require_version: bool=True) -> bool:
		if not isinstance(manifest, Mapping):
			r = False
		else:
			pkg_name = str(manifest.get('name') or '').strip()
			pkg_ver = str(manifest.get('version') or '').strip()
			pkg_type = str(manifest.get('type') or '').strip().lower()
			r = bool(pkg_name) and 'project' != pkg_type and ((not require_version) or bool(pkg_ver))
		return r
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by tests/161–180/166.py::T166::t1
	@classmethod
	def is_single_digit_yz(cls, raw: str, *, allow_v: bool=False) -> bool:
		parsed = ComposerModuleLocator.parse_semver(raw, allow_v=allow_v)
		return None is not parsed and cls.MAX_MINOR >= parsed[1] and cls.MAX_PATCH >= parsed[2]
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :meth:`ComposerVersionPolicy.violation_message()`
	# @used-by tests/161–180/166.py::T166::t1
	@classmethod
	def next_version(cls, raw: str, *, allow_v: bool=True) -> str | None:
		parsed = ComposerModuleLocator.parse_semver(raw, allow_v=allow_v)
		if None is parsed:
			r: str | None = None
		else:
			maj, minor, patch = (parsed[0], parsed[1], parsed[2])
			if cls.MAX_MINOR < minor or (cls.MAX_MINOR <= minor and cls.MAX_PATCH <= patch):
				r = f'{maj + 1}.0.0'
			elif cls.MAX_PATCH <= patch:
				r = f'{maj}.{minor + 1}.0'
			else:
				r = f'{maj}.{minor}.{patch + 1}'
		return r
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :meth:`ComposerVersionPolicy.audit_repo_version_bump()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.ComposerVersionDigitsCheck.ComposerVersionDigitsCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification.ModuleReleaseSpecification.__check_create_tag_digits()`
	# @used-by :meth:`Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification.ModuleReleaseSpecification.__record_digits_policy()`
	# @used-by tests/161–180/166.py::T166::t1
	@classmethod
	def violation_message(cls, version: str, *, prev_version: str | None=None, repo_label: str='', allow_v: bool=True) -> str | None:
		parsed = ComposerModuleLocator.parse_semver(version, allow_v=allow_v)
		if None is parsed or (cls.MAX_MINOR >= parsed[1] and cls.MAX_PATCH >= parsed[2]):
			r: str | None = None
		else:
			has_prev = bool(prev_version and None is not ComposerModuleLocator.parse_semver(prev_version, allow_v=True))
			nxt = cls.next_version(str(prev_version) if has_prev else version, allow_v=True) or '0.0.1'
			loc = f' in {repo_label}' if repo_label else ''
			hint = f'next valid version above {prev_version} is {nxt}' if has_prev else f'use single-digit Y and Z in 0..9 (e.g. {nxt})'
			r = f'{cls.RULE_REF} ({cls.ASPECT_ID}): Composer package version {version!r}{loc} exceeds single-digit 0..9 limit for Y/Z (Y={parsed[1]}, Z={parsed[2]}); {hint}.'
		return r
