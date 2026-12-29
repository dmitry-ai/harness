# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
import json
import os
import subprocess
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
class MagentoMonorepoPathMapper:
	# 2026-12-27
	# "Restore root app core overlays for magento2-base in VendorOverlayRestorer":
	# https://github.com/dmitry-ai/harness/issues/1105
	ROOT_APP_CORE_FILES = frozenset({'app/.htaccess', 'app/autoload.php', 'app/bootstrap.php', 'app/etc/.htaccess', 'app/etc/di.xml', 'app/etc/noncomposercomponentregistration.php', 'app/etc/registration_globlist.php', 'app/etc/vendor_path.php', 'app/functions.php'})
	__BASE_ROOT_PREFIXES = ('app', 'bin', 'dev', 'lib', 'phpserver', 'pub', 'setup')
	__CANONICAL_PKG_PREFIXES = ('app/code/', 'app/design/', 'lib/internal/')
	__FIXTURE_SEGMENTS = frozenset({'_files', 'test', 'tests'})
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# 2026-12-27
	# "Restore root app core overlays for magento2-base in VendorOverlayRestorer":
	# https://github.com/dmitry-ai/harness/issues/1105
	__MONOREPO_CORE_EXACT = ROOT_APP_CORE_FILES | frozenset({'pub/static/.htaccess'})
	__MONOREPO_CORE_PREFIXES = ('app/code/magento/', 'bin/', 'lib/', 'phpserver/', 'pub/errors/', 'setup/')
	__SKIP_DIRS = frozenset({'.git', 'node_modules', 'var', 'vendor'})
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`MagentoMonorepoPathMapper.from_manifests()`
	# @used-by tests/101–120/104.py::T104::t1
	# @used-by tests/61–80/69.py::T69::t16
	# @used-by tests/61–80/69.py::T69::t17
	def __init__(self, pkg_to_dir: Mapping[str, str], component_pairs: Sequence[tuple[str, str]]=(), pkg_versions: Mapping[str, str] | None=None) -> None:
		self.__pkg_to_dir = {str(k).strip().lower(): self.__normalize_rel(v) for k, v in pkg_to_dir.items() if str(k).strip() and self.__normalize_rel(v)}
		self.__pkg_versions = {str(k).strip().lower(): str(v or '').strip().lstrip('v') for k, v in (pkg_versions or {}).items() if str(k).strip() and str(v or '').strip()}
		self.__dir_to_pkg = tuple(sorted(((d, p) for p, d in self.__pkg_to_dir.items()), key=lambda item: (-len(item[0]), item[0])))
		norm_pairs = [(self.__normalize_rel(m), self.__normalize_rel(i)) for m, i in component_pairs if self.__normalize_rel(m) and self.__normalize_rel(i)]
		self.__mono_to_inst = tuple(sorted(dict.fromkeys(norm_pairs), key=lambda pair: (-len(pair[0]), pair[0])))
		self.__inst_to_mono = tuple(sorted(dict.fromkeys(((i, m) for m, i in norm_pairs)), key=lambda pair: (-len(pair[0]), pair[0])))
		self.__root_prefixes = tuple(sorted(self.__BASE_ROOT_PREFIXES, key=lambda s: (-len(s), s)))
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`MagentoMonorepoPathMapper.to_installed_path()`
	# @used-by :meth:`MagentoMonorepoPathMapper.to_monorepo_path()`
	def __is_root_path(self, rel: str) -> bool:
		return any((rel == pref or rel.startswith(pref + '/') for pref in self.__root_prefixes))
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`MagentoMonorepoPathMapper.to_installed_path()`
	def __match_dir_prefix(self, rel: str) -> tuple[str, str] | None:
		r: tuple[str, str] | None = None
		for d_rel, pkg in self.__dir_to_pkg:
			if rel == d_rel or rel.startswith(d_rel + '/'):
				r = (d_rel, pkg)
				break
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Common.CleanCoreReferenceProvider.CleanCoreReferenceProvider.__try_monorepo_git()`
	# @used-by :meth:`Df.Apps.Magento.Common.CleanCoreReferenceProvider.CleanCoreReferenceProvider.is_package_version_matched()`
	# @used-by tests/1–20/12.py::T12::t13
	def package_version(self, package_name: str) -> str:
		return self.__pkg_versions.get(str(package_name or '').strip().lower(), '')
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by tests/1–20/12.py::T12::t13
	# @used-by tests/1–20/12.py::T12::t4
	# @used-by tests/1–20/12.py::T12::t9
	def to_installed_path(self, monorepo_rel: str) -> str | None:
		rel = self.__normalize_rel(monorepo_rel)
		if not rel:
			r: str | None = None
		else:
			hit = self.__match_dir_prefix(rel)
			if None is not hit:
				d_rel, pkg = hit
				sub = rel[len(d_rel) + 1:] if len(rel) > len(d_rel) else ''
				r = f'vendor/{pkg}/{sub}' if sub else f'vendor/{pkg}'
			else:
				mapped = self.__map_prefix_pair(rel, self.__mono_to_inst)
				r = mapped if None is not mapped else (rel if self.__is_root_path(rel) else None)
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Common.CleanCoreReferenceProvider.CleanCoreReferenceProvider.__prewarm_mono_git()`
	# @used-by :meth:`Df.Apps.Magento.Common.CleanCoreReferenceProvider.CleanCoreReferenceProvider.__try_monorepo_git()`
	# @used-by :meth:`Df.Apps.Magento.Common.CleanCoreReferenceProvider.CleanCoreReferenceProvider.is_package_version_matched()`
	# @used-by tests/1–20/12.py::T12::t13
	# @used-by tests/1–20/12.py::T12::t16
	# @used-by tests/1–20/12.py::T12::t4
	# @used-by tests/1–20/12.py::T12::t9
	def to_monorepo_path(self, installed_rel: str) -> str | None:
		rel = self.__normalize_rel(installed_rel)
		if not rel:
			r: str | None = None
		elif rel.lower().startswith('vendor/'):
			parts = rel.split('/')
			pkg = f'{parts[1]}/{parts[2]}'.lower() if 3 <= len(parts) else ''
			base = self.__pkg_to_dir.get(pkg)
			tail = '/'.join(parts[3:])
			r = (f'{base}/{tail}' if tail else base) if None is not base else None
		else:
			mapped = self.__map_prefix_pair(rel, self.__inst_to_mono)
			r = mapped if None is not mapped else (rel if self.__is_root_path(rel) else None)
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`MagentoMonorepoPathMapper.from_git_tag()`
	@classmethod
	def __default_list_manifests(cls, git_dir: Path, tag: str) -> dict[str, dict[str, Any]]:
		paths = cls.__git_manifest_paths(git_dir, tag)
		specs = tuple((f'{tag}:{p}' for p in paths))
		blobs = cls.read_git_blobs(git_dir, specs) if specs else {}
		return cls.__parse_manifest_blobs(paths, tag, blobs)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`MagentoMonorepoPathMapper.from_manifests()`
	@classmethod
	def __extract_component_pairs(cls, manifests: Mapping[str, Mapping[str, Any]]) -> tuple[tuple[str, str], ...]:
		root_doc = manifests.get('') if isinstance(manifests.get(''), Mapping) else {}
		extra = root_doc.get('extra') if isinstance(root_doc.get('extra'), Mapping) else {}
		comp = extra.get('component_paths')
		if isinstance(comp, Mapping):
			raw_pairs = [(str(k), str(v)) for k, v in comp.items()]
		elif isinstance(comp, Sequence) and not isinstance(comp, (str, bytes)):
			raw_pairs = [(str(x), str(x)) for x in comp]
		else:
			raw_pairs = []
		return tuple(((m, i) for rk, rv in raw_pairs if (m := cls.__normalize_rel(rk)) and (i := cls.__normalize_rel(rv))))
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`MagentoMonorepoPathMapper.__default_list_manifests()`
	@classmethod
	def __git_manifest_paths(cls, git_dir: Path, tag: str) -> list[str]:
		env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0', 'GIT_TERMINAL_PROMPT': '0'}
		try:
			proc = subprocess.run(['git', '--no-optional-locks', '-C', str(git_dir), 'ls-tree', '-r', '--name-only', tag], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', env=env, check=False, timeout=20, creationflags=_NO_WINDOW)
		except (OSError, subprocess.SubprocessError):
			r: list[str] = []
		else:
			r = [ln.strip() for ln in proc.stdout.splitlines() if ('composer.json' == ln.strip() or ln.strip().endswith('/composer.json')) and (not cls.__is_fixture_path(ln.strip()))] if 0 == proc.returncode else []
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`MagentoMonorepoPathMapper.__git_manifest_paths()`
	# @used-by :meth:`MagentoMonorepoPathMapper.from_directory()`
	# @used-by :meth:`MagentoMonorepoPathMapper.from_manifests()`
	@classmethod
	def __is_fixture_path(cls, rel: str) -> bool:
		low = str(rel or '').replace('\\', '/').strip('/').lower()
		segs = low.split('/') if low else []
		return 'dev/tests' == low or low.startswith('dev/tests/') or any((s in cls.__FIXTURE_SEGMENTS for s in segs))
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`MagentoMonorepoPathMapper.to_installed_path()`
	# @used-by :meth:`MagentoMonorepoPathMapper.to_monorepo_path()`
	@staticmethod
	def __map_prefix_pair(rel: str, pairs: Sequence[tuple[str, str]]) -> str | None:
		r: str | None = None
		for src, dst in pairs:
			if rel == src or rel.startswith(src + '/'):
				tail = rel[len(src) + 1:] if len(rel) > len(src) else ''
				r = f'{dst}/{tail}' if tail else dst
				break
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`MagentoMonorepoPathMapper.__extract_component_pairs()`
	# @used-by :meth:`MagentoMonorepoPathMapper.__init__()`
	# @used-by :meth:`MagentoMonorepoPathMapper.from_manifests()`
	# @used-by :meth:`MagentoMonorepoPathMapper.is_monorepo_core_path()`
	# @used-by :meth:`MagentoMonorepoPathMapper.read_head_blob()`
	# @used-by :meth:`MagentoMonorepoPathMapper.read_head_blobs()`
	# @used-by :meth:`MagentoMonorepoPathMapper.to_installed_path()`
	# @used-by :meth:`MagentoMonorepoPathMapper.to_monorepo_path()`
	@staticmethod
	def __normalize_rel(raw: str) -> str:
		norm = str(raw or '').strip().replace('\\', '/')
		while norm.startswith('./'):
			norm = norm[2:]
		norm = norm.strip('/')
		parts = norm.split('/') if norm else []
		return '' if '\x00' in norm or '..' in parts or '.' in parts or '' in parts else norm
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`MagentoMonorepoPathMapper.__read_bare_batch()`
	@staticmethod
	def __parse_cat_file_batch(raw: bytes, specs: Sequence[str]) -> dict[str, bytes]:
		out: dict[str, bytes] = {}
		pos, n = (0, len(raw))
		for spec in specs:
			nl = raw.find(b'\n', pos)
			if -1 == nl:
				break
			header, pos = (raw[pos:nl].decode('utf-8', errors='replace'), nl + 1)
			if header.endswith((' ambiguous', ' missing')):
				continue
			parts = header.split(' ')
			size = int(parts[2]) if 3 == len(parts) and parts[2].isdigit() else -1
			if 0 > size or pos + size >= n or 10 != raw[pos + size]:
				break
			if 'blob' == parts[1]:
				out[spec] = raw[pos:pos + size]
			pos += size + 1
		return out
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`MagentoMonorepoPathMapper.__default_list_manifests()`
	@staticmethod
	def __parse_manifest_blobs(paths: Sequence[str], tag: str, blobs: Mapping[str, bytes]) -> dict[str, dict[str, Any]]:
		out: dict[str, dict[str, Any]] = {}
		for rel in paths:
			raw = blobs.get(f'{tag}:{rel}')
			if None is raw:
				continue
			try:
				doc = json.loads(raw.decode('utf-8-sig', errors='replace'))
			except ValueError:
				continue
			if isinstance(doc, dict):
				dir_rel = '' if 'composer.json' == rel else rel[:-len('/composer.json')]
				out[dir_rel] = doc
		return out
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`MagentoMonorepoPathMapper.read_git_blobs()`
	@classmethod
	def __read_bare_batch(cls, git_dir: Path, specs: Sequence[str]) -> dict[str, bytes]:
		safe = tuple((s for s in specs if s and not any((c in s for c in ('\r', '\n', '\x00')))))
		if not safe:
			r: dict[str, bytes] = {}
		else:
			env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0', 'GIT_TERMINAL_PROMPT': '0'}
			payload = ('\n'.join(safe) + '\n').encode('utf-8')
			try:
				proc = subprocess.run(['git', '--no-optional-locks', '-C', str(git_dir), 'cat-file', '--batch'], input=payload, capture_output=True, env=env, check=False, timeout=30, creationflags=_NO_WINDOW)
			except (OSError, subprocess.SubprocessError):
				r = {}
			else:
				r = cls.__parse_cat_file_batch(proc.stdout, safe) if 0 == proc.returncode else {}
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by tests/1–20/12.py::T12::t4
	@classmethod
	def from_directory(cls, monorepo_dir: Path | str) -> MagentoMonorepoPathMapper:
		root = Path(monorepo_dir).resolve()
		manifests: dict[str, dict[str, Any]] = {}
		for dirpath, dirnames, filenames in os.walk(root):
			cur_rel = Path(dirpath).relative_to(root).as_posix()
			dirnames[:] = sorted((d for d in dirnames if d not in cls.__SKIP_DIRS and not cls.__is_fixture_path(d if '.' == cur_rel else f'{cur_rel}/{d}')))
			if 'composer.json' not in filenames or ('.' != cur_rel and cls.__is_fixture_path(cur_rel)):
				continue
			try:
				doc = json.loads((Path(dirpath) / 'composer.json').read_text(encoding='utf-8-sig'))
			except (OSError, ValueError):
				continue
			if isinstance(doc, dict):
				manifests['' if '.' == cur_rel else cur_rel] = doc
		return cls.from_manifests(manifests)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Common.CleanCoreReferenceProvider.CleanCoreReferenceProvider.__prewarm_mono_git()`
	# @used-by :meth:`Df.Apps.Magento.Common.CleanCoreReferenceProvider.CleanCoreReferenceProvider.__try_monorepo_git()`
	# @used-by :meth:`Df.Apps.Magento.Common.CleanCoreReferenceProvider.CleanCoreReferenceProvider.is_package_version_matched()`
	# @used-by tests/1–20/12.py::T12::t9
	@classmethod
	def from_git_tag(cls, git_dir: Path | str, tag: str, *, list_manifests_fn: Callable[[Path, str], Mapping[str, Mapping[str, Any]]] | None=None) -> MagentoMonorepoPathMapper:
		loader = list_manifests_fn if None is not list_manifests_fn else cls.__default_list_manifests
		return cls.from_manifests(loader(Path(git_dir).resolve(), str(tag or '').strip()))
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`MagentoMonorepoPathMapper.from_directory()`
	# @used-by :meth:`MagentoMonorepoPathMapper.from_git_tag()`
	# @used-by tests/1–20/12.py::T12::t13
	# @used-by tests/1–20/12.py::T12::t14
	# @used-by tests/1–20/12.py::T12::t16
	# @used-by tests/1–20/12.py::T12::t4
	# @used-by tests/1–20/12.py::T12::t5
	@classmethod
	def from_manifests(cls, manifests: Mapping[str, Mapping[str, Any]]) -> MagentoMonorepoPathMapper:
		pkg_to_dir: dict[str, str] = {}
		pkg_vers: dict[str, str] = {}
		rank = lambda pair: (0 if any((cls.__normalize_rel(pair[0]).startswith(p) for p in cls.__CANONICAL_PKG_PREFIXES)) else 1, pair[0])
		for raw_dir, doc in sorted(manifests.items(), key=rank):
			dir_rel = cls.__normalize_rel(raw_dir)
			pkg = str(doc.get('name') or '').strip().lower() if isinstance(doc, Mapping) else ''
			if dir_rel and pkg and (not cls.__is_fixture_path(dir_rel)) and pkg not in pkg_to_dir:
				pkg_to_dir[pkg] = dir_rel
				ver = str(doc.get('version') or '').strip().lstrip('v') if isinstance(doc, Mapping) else ''
				if ver:
					pkg_vers[pkg] = ver
		return cls(pkg_to_dir, cls.__extract_component_pairs(manifests), pkg_vers)
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`Df.Apps.Magento.Common.CleanCoreReferenceProvider.CleanCoreReferenceProvider.has_reference_source()`
	# @used-by :meth:`Df.Apps.Magento.Common.CleanCoreReferenceProvider.CleanCoreReferenceProvider.prewarm()`
	# @used-by :meth:`Df.Apps.Magento.Common.WinAdaptationCatalog.WinAdaptationCatalog.apply_to_store()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreModificationAuditor.CoreModificationAuditor.__iter_candidates()`
	# @used-by :meth:`MagentoMonorepoPathMapper.read_head_blobs()`
	# @used-by tests/61–80/69.py::T69::t1
	@staticmethod
	def is_monorepo_checkout(store_root: Path | str) -> bool:
		root = Path(store_root).resolve()
		has_core = (root / 'lib/internal/Magento').is_dir() or (root / 'app/code/Magento').is_dir()
		return (root / '.git').exists() and has_core and (not (root / 'vendor/magento/framework').exists())
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`Df.Apps.Magento.Common.CleanCoreReferenceProvider.CleanCoreReferenceProvider.__resolve_raw()`
	# @used-by :meth:`Df.Apps.Magento.Common.CleanCoreReferenceProvider.CleanCoreReferenceProvider.prewarm()`
	# @used-by :meth:`MagentoMonorepoPathMapper.read_head_blobs()`
	# @used-by tests/61–80/69.py::T69::t2
	@classmethod
	def is_monorepo_core_path(cls, rel_path: str) -> bool:
		low = cls.__normalize_rel(rel_path).lower()
		is_pub_php = all((low.startswith('pub/'), low.endswith('.php'), 1 == low.count('/'), 8 < len(low)))
		return bool(low) and (low in cls.__MONOREPO_CORE_EXACT or is_pub_php or low.startswith(cls.__MONOREPO_CORE_PREFIXES))
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Common.CleanCoreReferenceProvider.CleanCoreReferenceProvider.__prewarm_mono_git()`
	# @used-by :meth:`Df.Apps.Magento.Common.CleanCoreReferenceProvider.CleanCoreReferenceProvider.__try_monorepo_git()`
	# @used-by :meth:`MagentoMonorepoPathMapper.__default_list_manifests()`
	# @used-by :meth:`MagentoMonorepoPathMapper.read_head_blobs()`
	# @used-by tests/1–20/12.py::T12::t13
	# @used-by tests/1–20/12.py::T12::t16
	@classmethod
	def read_git_blobs(cls, git_dir: Path | str, specs: Sequence[str]) -> dict[str, bytes]:
		repo = Path(git_dir).resolve()
		is_bare = (not (repo / '.git').exists()) and (repo / 'HEAD').is_file() and (repo / 'objects').is_dir()
		if not specs:
			r: dict[str, bytes] = {}
		elif is_bare:
			r = cls.__read_bare_batch(repo, tuple(specs))
		else:
			r = {k: v for k, v in GitBatchBlobReader.read_batch_bytes(repo, tuple(specs)).items() if None is not v}
		return r
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`Df.Apps.Magento.Common.CleanCoreReferenceProvider.CleanCoreReferenceProvider.__resolve_raw()`
	# @used-by tests/61–80/69.py::T69::t2
	@classmethod
	def read_head_blob(cls, store_root: Path | str, rel_path: str) -> bytes | None:
		rel = cls.__normalize_rel(rel_path)
		return cls.read_head_blobs(store_root, (rel,)).get(rel) if rel else None
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`Df.Apps.Magento.Common.CleanCoreReferenceProvider.CleanCoreReferenceProvider.prewarm()`
	# @used-by :meth:`MagentoMonorepoPathMapper.read_head_blob()`
	# @used-by tests/61–80/69.py::T69::t15
	@classmethod
	def read_head_blobs(cls, store_root: Path | str, rel_paths: Sequence[str]) -> dict[str, bytes]:
		rels = tuple(dict.fromkeys((n for p in rel_paths if (n := cls.__normalize_rel(p)) and cls.is_monorepo_core_path(n))))
		if not (rels and cls.is_monorepo_checkout(store_root)):
			r: dict[str, bytes] = {}
		else:
			raw = cls.read_git_blobs(store_root, tuple((f'HEAD:{n}' for n in rels)))
			r = {n: val for n in rels if None is not (val := raw.get(f'HEAD:{n}'))}
		return r