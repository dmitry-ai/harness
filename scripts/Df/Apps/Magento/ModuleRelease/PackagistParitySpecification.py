# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
import json
import re
# 2026-12-31
# "Add transactional verify-before-tag release publishing and Packagist parity":
# https://github.com/dmitry-ai/harness/issues/1547
class PackagistParitySpecification:
	P2_URL_TEMPLATE = 'https://repo.packagist.org/p2/{pkg}.json'
	# 2026-12-31
	# "Scope Packagist parity to public packages with non-blocking CDN warnings":
	# https://github.com/dmitry-ai/harness/issues/1564
	PUBLIC_VENDORS = frozenset({'mage2pro'})
	__PKG_RE = re.compile(r'^[a-z0-9](?:[a-z0-9_.-]*[a-z0-9])?/[a-z0-9](?:[a-z0-9_.-]*[a-z0-9])?$')
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`PackagistParitySpecification.expand_p2_versions()`
	@staticmethod
	def __entry_reference(entry: Mapping[str, Any]) -> str:
		src = entry.get('source')
		dst = entry.get('dist')
		raw_s = str(src.get('reference') or '').strip() if isinstance(src, Mapping) else ''
		raw_d = str(dst.get('reference') or '').strip() if isinstance(dst, Mapping) else ''
		return (raw_s or raw_d).lower()
	# 2026-12-31
	# "Scope Packagist parity to public packages with non-blocking CDN warnings":
	# https://github.com/dmitry-ai/harness/issues/1564
	# @used-by :meth:`PackagistParitySpecification.expand_p2_versions()`
	@staticmethod
	def __entry_source_url(entry: Mapping[str, Any]) -> str:
		src = entry.get('source')
		return str(src.get('url') or '').strip() if isinstance(src, Mapping) else ''
	# 2026-12-31
	# "Scope Packagist parity to public packages with non-blocking CDN warnings":
	# https://github.com/dmitry-ai/harness/issues/1564
	# @used-by :meth:`PackagistParitySpecification.expand_p2_versions()`
	@staticmethod
	def __normalize_repo_url(raw: str | None) -> str:
		s = str(raw or '').strip().lower()
		if s.startswith('git@') and ':' in s:
			host, path = s[4:].split(':', 1)
			s = f'{host}/{path}'
		elif '://' in s:
			s = s.split('://', 1)[1]
			if '@' in s.split('/', 1)[0]:
				s = s.split('@', 1)[1]
		s = s.rstrip('/')
		return s[:-4] if s.endswith('.git') else s
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`PackagistParitySpecification.check_parity()`
	@staticmethod
	def __source_sha(mapping: Mapping[str, str] | None, version: str) -> str:
		if not isinstance(mapping, Mapping) or (not version):
			r = ''
		else:
			clean = version.lstrip('vV')
			raw = mapping.get(version) or mapping.get(clean) or mapping.get(f'v{clean}') or ''
			r = str(raw).strip().lower()
		return r
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`PackagistParitySpecification.evaluate_bump_and_parity()`
	# @used-by tests/221–240/227.py::T227::t2
	@classmethod
	def check_parity(cls, pkg_name: str, version: str, head_sha: str, sources: Mapping[str, Mapping[str, str] | None]) -> list[str]:
		head, label = (head_sha.strip().lower(), pkg_name or 'package')
		loc = cls.__source_sha(sources.get('local'), version)
		rem = cls.__source_sha(sources.get('remote'), version)
		pkg = cls.__source_sha(sources.get('packagist'), version)
		errs: list[str] = []
		if loc and head and loc != head:
			errs.append(f'Local tag {version} in {label} already points to {loc[:12]} (expected HEAD {head[:12]}); bump composer.json instead of re-tagging')
		if rem and head and rem != head:
			errs.append(f'origin tag {version} in {label} already points to {rem[:12]} (expected HEAD {head[:12]}); bump composer.json instead of re-tagging')
		if pkg and head and pkg != head:
			errs.append(f'Packagist version {version} for {label} already points to {pkg[:12]} (expected HEAD {head[:12]}); bump composer.json instead of re-tagging')
		if (not errs) and 1 < len({s for s in (loc, rem, pkg) if s}):
			errs.append(f'Cross-source SHA drift for {label} {version} (local={loc[:12] or "-"}, origin={rem[:12] or "-"}, packagist={pkg[:12] or "-"})')
		return errs
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification.ModuleReleaseSpecification.evaluate_repo()`
	@classmethod
	def evaluate_bump_and_parity(cls, desc: tuple[Any, str, str, tuple[int, int, int, int, str] | None], git_st: Mapping[str, Any], pkg_ctx: tuple[dict[str, str] | None, bool | None], errors: list[str]) -> tuple[str | None, bool, bool | None]:
		resolved, pkg_name, version, parsed = desc
		pkg_vers, pkg_ok = pkg_ctx
		head_sha = str(git_st['head_sha'])
		rem_tags = git_st['rem_tags'] if git_st['rem_ok'] else {}
		prev = cls.max_cross_source_semver(head_sha, (git_st['local_tags'], rem_tags, pkg_vers or {}))
		bumped = None is parsed or None is prev or parsed > prev[0]
		if not bumped and None is not prev:
			errors.append(f'composer.json version {version} in {resolved} is not bumped above prior release tag {prev[1]}')
		par_errs = cls.check_parity(pkg_name or str(resolved), version, head_sha, {'local': git_st['local_tags'], 'packagist': pkg_vers, 'remote': rem_tags if git_st['rem_ok'] else None}) if version else []
		errors.extend(par_errs)
		pkg_ver = False if any(('Packagist' in e for e in par_errs)) else pkg_ok
		return (prev[1] if None is not prev else None, bumped, pkg_ver)
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`PackagistParitySpecification.fetch_package_versions()`
	# @used-by tests/221–240/227.py::T227::t1
	# @used-by tests/221–240/227.py::T227::t9
	@classmethod
	def expand_p2_versions(cls, raw_entries: Sequence[Any], *, origin_url: str | None=None) -> dict[str, str]:
		# 2026-12-31
		# "Scope Packagist parity to public packages with non-blocking CDN warnings":
		# https://github.com/dmitry-ai/harness/issues/1564
		cur, out, want_url, last_url = ({}, {}, cls.__normalize_repo_url(origin_url) if origin_url else '', '')
		for item in raw_entries:
			if not isinstance(item, Mapping):
				continue
			for k, v in item.items():
				cur.pop(k, None) if '__unset' == v else cur.__setitem__(k, v)
			if raw_u := cls.__entry_source_url(cur):
				last_url = cls.__normalize_repo_url(raw_u)
			ver, ref = (str(cur.get('version') or '').strip(), cls.__entry_reference(cur))
			if ver and ref and ((not want_url) or (not last_url) or last_url == want_url):
				out[ver] = ref
		return out
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification.ModuleReleaseSpecification.evaluate_repo()`
	@classmethod
	def fetch_if_applicable(cls, pkg_name: str, rem_cfg: Mapping[str, str], cfg: tuple[bool, bool, Any], buckets: list[str] | tuple[list[str], list[str]]) -> tuple[dict[str, str] | None, bool | None]:
		offline, check_pkg, lookup_fn = cfg
		# 2026-12-31
		# "Scope Packagist parity to public packages with non-blocking CDN warnings":
		# https://github.com/dmitry-ai/harness/issues/1564
		errors, warnings = buckets if isinstance(buckets, tuple) else (buckets, None)
		r: tuple[dict[str, str] | None, bool | None] = (None, None)
		can_net = (None is not lookup_fn) or ((not rem_cfg['local_bare']) and bool(rem_cfg['target']))
		if check_pkg and (not offline) and cls.is_public_package(pkg_name) and can_net:
			try:
				vers = lookup_fn(pkg_name) if None is not lookup_fn else cls.fetch_package_versions(pkg_name, origin_url=rem_cfg.get('url') or rem_cfg.get('target'))
				r = (vers, True if None is not vers else None)
			except RuntimeError as exc:
				if None is not warnings:
					warnings.append(str(exc))
			except ValueError as exc:
				errors.append(str(exc))
				r = (None, False)
		return r
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`PackagistParitySpecification.fetch_if_applicable()`
	# @used-by tests/221–240/227.py::T227::t1
	@classmethod
	def fetch_package_versions(cls, pkg_name: str, *, timeout: float=15.0, opener: Any=None, origin_url: str | None=None) -> dict[str, str] | None:
		low = str(pkg_name or '').strip().lower()
		if (not cls.__PKG_RE.fullmatch(low)) or '..' in low:
			raise ValueError(f'Invalid Composer package name {pkg_name!r}')
		req = Request(cls.P2_URL_TEMPLATE.format(pkg=low), headers={'Accept': 'application/json', 'User-Agent': 'df-harness/1.0'})
		open_fn = urlopen if None is opener else opener
		r: dict[str, str] | None = None
		try:
			with open_fn(req, timeout=timeout) as resp:
				data = json.loads(resp.read().decode('utf-8', errors='replace'))
			entries = (data.get('packages') or {}).get(low) if isinstance(data, Mapping) else None
			# 2026-12-31
			# "Scope Packagist parity to public packages with non-blocking CDN warnings":
			# https://github.com/dmitry-ai/harness/issues/1564
			r = cls.expand_p2_versions(entries, origin_url=origin_url) if isinstance(entries, list) else None
		except HTTPError as exc:
			if 404 != exc.code:
				raise RuntimeError(f'Packagist p2 lookup failed for {low}: HTTP {exc.code}') from exc
		except (URLError, OSError, TimeoutError, ValueError) as exc:
			raise RuntimeError(f'Packagist p2 lookup failed for {low}: {exc}') from exc
		return r
	# 2026-12-31
	# "Scope Packagist parity to public packages with non-blocking CDN warnings":
	# https://github.com/dmitry-ai/harness/issues/1564
	# @used-by :meth:`PackagistParitySpecification.fetch_if_applicable()`
	@classmethod
	def is_public_package(cls, pkg_name: str) -> bool:
		vendor, sep, _ = str(pkg_name or '').strip().lower().partition('/')
		return bool(sep and vendor in cls.PUBLIC_VENDORS)
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`PackagistParitySpecification.evaluate_bump_and_parity()`
	# @used-by tests/221–240/227.py::T227::t2
	@staticmethod
	def max_cross_source_semver(head_sha: str, sources: tuple[Mapping[str, str], ...]) -> tuple[tuple[int, int, int, int, str], str] | None:
		head = head_sha.strip().lower()
		best: tuple[tuple[int, int, int, int, str], str] | None = None
		for mapping in sources:
			for tag, sha in (mapping or {}).items():
				if str(sha or '').strip().lower() != head and None is not (parsed := ComposerModuleLocator.parse_semver(str(tag), allow_v=True)):
					if None is best or parsed > best[0]:
						best = (parsed, str(tag))
		return best
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification.ModuleReleaseSpecification.__read_remote_tag_shas()`
	@staticmethod
	def parse_ls_remote_tag_shas(raw: str) -> dict[str, str]:
		direct, peeled = ({}, {})
		for line in (raw or '').splitlines():
			parts = line.strip().split('\t', 1)
			if 2 == len(parts) and parts[1].startswith('refs/tags/'):
				ref = parts[1][len('refs/tags/'):]
				if ref.endswith('^{}'):
					peeled[ref[:-3]] = parts[0].strip()
				else:
					direct[ref] = parts[0].strip()
		return {name: peeled.get(name, sha) for name, sha in direct.items()}