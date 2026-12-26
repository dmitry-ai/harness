# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from typing import Any
from Df.Apps.Magento.Common.WinAdaptationCatalog import WinAdaptationCatalog
# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
class SnapshotPolicySpecification:
	ALLOWLIST_PUB_FILES = frozenset({'pub/.htaccess', 'pub/.user.ini', 'pub/cron.php', 'pub/get.php', 'pub/health_check.php', 'pub/index.php', 'pub/robots.txt', 'pub/static.php'})
	ALLOWLIST_PUB_SUBPATHS = ('pub/errors', 'pub/static/.htaccess')
	# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
	ALLOWLIST_ROOT_FILES = frozenset({'.htaccess', '.php-cs-fixer.dist.php', '.user.ini', 'auth.json.sample', 'composer.json', 'composer.lock', 'grunt-config.json', 'grunt-config.json.sample', 'Gruntfile.js', 'Gruntfile.js.sample', 'index.php', 'package.json', 'package.json.sample', 'php.ini', 'php.ini.sample', 'robots.txt'})
	ALLOWLIST_TOP_DIRS = ('app', 'bin', 'lib', 'phpserver', 'setup', 'vendor')
	__ALLOWLIST_ROOT_LOW = frozenset({p.lower() for p in ALLOWLIST_ROOT_FILES})
	DEFAULT_MAX_FILE_BYTES = 10 * 1024 * 1024
	DEFAULT_MAX_FILES = 150000
	DEFAULT_MAX_TOTAL_BYTES = 512 * 1024 * 1024
	# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
	DENIED_DIR_SEGMENTS = frozenset({'.git', '.idea', 'node_modules'})
	DENIED_EXACT_SECRETS = frozenset({'.env', 'app/etc/env.php', 'auth.json'})
	DENIED_JUNK_SUFFIXES = ('.7z', '.bak', '.backup', '.bz2', '.dmp', '.dump', '.gz', '.log', '.old', '.orig', '.rar', '.rej', '.sql', '.swp', '.tar', '.tgz', '.xz', '.zip')
	DENIED_PREFIXES = ('backup/', 'backups/', 'generated/', 'pub/media/', 'tmp/', 'var/', 'vendor/bin/')
	DENIED_SECRET_SUFFIXES = ('.kdbx', '.key', '.p12', '.pfx')
	KNOWN_TOP_LEVEL_NAMES = frozenset({'.editorconfig', '.git', '.gitignore', '.htaccess', '.php-cs-fixer.dist.php', '.user.ini', 'app', 'auth.json', 'auth.json.sample', 'bin', 'changelog.md', 'composer.json', 'composer.lock', 'copying.txt', 'generated', 'grunt-config.json', 'grunt-config.json.sample', 'gruntfile.js', 'gruntfile.js.sample', 'index.php', 'lib', 'license.txt', 'license_afl.txt', 'nginx.conf.sample', 'package.json', 'package.json.sample', 'php.ini', 'php.ini.sample', 'phpserver', 'pub', 'readme.md', 'robots.txt', 'security.md', 'setup', 'var', 'vendor'})
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__exec_sync_remote()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.inspect_remote()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.pull_snapshot()`
	# @used-by tests/1–20/16.py::T16::t11
	# @used-by tests/21–40/38.py::T38::t1
	# @used-by tests/21–40/38.py::T38::t4
	# @used-by tests/41–60/46.py::T46::t6
	def __init__(self, *, extra_includes: Sequence[str]=(), max_file_bytes: int=DEFAULT_MAX_FILE_BYTES, max_total_bytes: int=DEFAULT_MAX_TOTAL_BYTES, max_files: int=DEFAULT_MAX_FILES) -> None:
		clean_inc = tuple(sorted({WinAdaptationCatalog.normalize_path(p).rstrip('/') for p in extra_includes if str(p or '').strip()}))
		self.__extra_includes = clean_inc
		self.__extra_low = tuple((p.lower() for p in clean_inc))
		self.__max_file_bytes = max(0, int(max_file_bytes))
		self.__max_total_bytes = max(0, int(max_total_bytes))
		self.__max_files = max(0, int(max_files))
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`SnapshotPolicySpecification.is_path_allowed()`
	def __is_extra_included(self, low: str) -> bool:
		return any((low == ex or low.startswith(f'{ex}/') for ex in self.__extra_low))
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`SnapshotPolicySpecification.is_path_allowed()`
	@classmethod
	def __is_secret_path(cls, low: str) -> bool:
		base = low.rsplit('/', 1)[-1]
		is_pem = low.endswith('.pem') and (not low.startswith('vendor/composer/ca-bundle/'))
		return any((low in cls.DENIED_EXACT_SECRETS, base.startswith(('.env.', 'id_rsa', 'id_ed25519')), low.endswith(cls.DENIED_SECRET_SUFFIXES), is_pem))
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`SnapshotPolicySpecification.is_path_allowed()`
	@classmethod
	def __matches_canonical(cls, low: str) -> bool:
		top_pfxs = tuple((f'{d}/' for d in cls.ALLOWLIST_TOP_DIRS))
		return any((low in cls.__ALLOWLIST_ROOT_LOW, low in cls.ALLOWLIST_PUB_FILES, 'pub/static/.htaccess' == low, low.startswith(('pub/errors/', *top_pfxs))))
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__build_stream_script()`
	# @used-by tests/41–60/46.py::T46::t6
	def allowlist_roots(self) -> tuple[str, ...]:
		roots = (*self.ALLOWLIST_TOP_DIRS, *sorted(self.ALLOWLIST_ROOT_FILES), *sorted(self.ALLOWLIST_PUB_FILES), *self.ALLOWLIST_PUB_SUBPATHS, *self.__extra_includes)
		return tuple(dict.fromkeys(roots))
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__build_stream_script()`
	@classmethod
	def build_find_exclusion_args(cls, quote_fn) -> str:
		sufs = ' '.join((f"! -iname {quote_fn('*' + sf)}" for sf in (*cls.DENIED_JUNK_SUFFIXES, *cls.DENIED_SECRET_SUFFIXES)))
		pem = "\\( ! -iname '*.pem' -o -path 'vendor/composer/ca-bundle/*' -o -path './vendor/composer/ca-bundle/*' \\)"
		sec = "! -path 'app/etc/env.php' ! -path './app/etc/env.php' ! -path 'auth.json' ! -path './auth.json' ! -path '.env' ! -path './.env' ! -iname '.env.*' ! -iname 'id_rsa*' ! -iname 'id_ed25519*'"
		return f'{sec} {pem} {sufs}'
	# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__build_stream_script()`
	# @used-by tests/41–60/46.py::T46::t6
	@classmethod
	def build_find_prune_args(cls, quote_fn) -> str:
		parts = [f'-name {quote_fn(seg)}' for seg in sorted(cls.DENIED_DIR_SEGMENTS)]
		for d in (*sorted((p.rstrip('/') for p in cls.DENIED_PREFIXES)), 'pub/static'):
			parts.extend((f'-path {quote_fn(d)}', f'-path {quote_fn('./' + d)}'))
		return ' -o '.join(parts)
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__write_bounded_member()`
	# @used-by :meth:`SnapshotPolicySpecification.validate_member()`
	def check_budget(self, *, member_size: int, total_files: int, total_bytes: int) -> str | None:
		r: str | None = None
		if 0 < self.__max_file_bytes and self.__max_file_bytes < member_size:
			r = f'SNAPSHOT_FILE_TOO_LARGE: {member_size} > {self.__max_file_bytes}'
		elif 0 < self.__max_files and self.__max_files < total_files:
			r = f'SNAPSHOT_FILE_COUNT_EXCEEDED: {total_files} > {self.__max_files}'
		elif 0 < self.__max_total_bytes and self.__max_total_bytes < total_bytes:
			r = f'SNAPSHOT_TOTAL_BYTES_EXCEEDED: {total_bytes} > {self.__max_total_bytes}'
		return r
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.inspect_remote()`
	# @used-by tests/1–20/16.py::T16::t11
	# @used-by tests/21–40/38.py::T38::t4
	def classify_anomalies(self, inventory: Mapping[str, Any]) -> dict[str, Any]:
		blocking: list[str] = []
		warnings: list[str] = []
		extra_top = {ex.split('/', 1)[0] for ex in self.__extra_low}
		for item in inventory.get('top_level') or ():
			nm = str(item.get('name') or '').strip() if isinstance(item, Mapping) else str(item or '').strip()
			if nm and nm.lower() not in self.KNOWN_TOP_LEVEL_NAMES and nm.lower() not in extra_top:
				blocking.append(f'UNEXPECTED_TOP_LEVEL:{nm}')
		blocking.extend((f'REMOTE_JUNK:{str(p)}' for p in inventory.get('junk_hits') or () if str(p or '').strip()))
		for lf in inventory.get('large_files') or ():
			if isinstance(lf, Mapping) and 0 < self.__max_file_bytes and self.__max_file_bytes < int(lf.get('bytes') or 0):
				blocking.append(f"LARGE_FILE:{lf.get('path')}:{int(lf.get('bytes') or 0)}")
		warnings.extend((f'SECRET_EXCLUDED:{str(p)}' for p in inventory.get('secret_hits') or () if str(p or '').strip()))
		blk, wrn = (tuple(dict.fromkeys(blocking)), tuple(dict.fromkeys(warnings)))
		return {'anomalies': (*blk, *wrn), 'blocking': blk, 'warnings': wrn}
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__prune_subtree_dir()`
	# @used-by :meth:`SnapshotPolicySpecification.validate_member()`
	# @used-by tests/1–20/16.py::T16::t11
	# @used-by tests/21–40/38.py::T38::t1
	# @used-by tests/41–60/46.py::T46::t6
	def is_path_allowed(self, rel_path: str) -> tuple[bool, str]:
		norm = WinAdaptationCatalog.normalize_path(rel_path)
		low = norm.lower()
		parts = low.split('/')
		if self.__is_secret_path(low):
			r = (False, 'DENIED_SECRET')
		elif any((seg in self.DENIED_DIR_SEGMENTS for seg in parts)):
			r = (False, 'DENIED_SEGMENT')
		# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
		elif low.startswith(self.DENIED_PREFIXES) or (low.startswith('pub/static/') and 'pub/static/.htaccess' != low):
			r = (False, 'DENIED_PREFIX')
		elif low.endswith(self.DENIED_JUNK_SUFFIXES):
			r = (False, 'DENIED_JUNK_SUFFIX')
		elif self.__is_extra_included(low):
			r = (True, 'ok')
		else:
			r = (True, 'ok') if self.__matches_canonical(low) else (False, 'OUTSIDE_ALLOWLIST')
		return r
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.inspect_remote()`
	@property
	def max_file_bytes(self) -> int:
		return self.__max_file_bytes
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__stream_and_finalize()`
	@property
	def max_total_bytes(self) -> int:
		return self.__max_total_bytes
	# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__prune_stale_in_place()`
	def prune_subtree_roots(self) -> tuple[str, ...]:
		return tuple(dict.fromkeys((*self.ALLOWLIST_TOP_DIRS, 'pub/errors', *self.__extra_includes)))
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__validate_tar_members()`
	# @used-by tests/1–20/16.py::T16::t11
	def validate_member(self, rel_path: str, size: int, *, total_files: int, total_bytes: int) -> str | None:
		ok, reason = self.is_path_allowed(rel_path)
		if not ok:
			r: str | None = f'SNAPSHOT_MEMBER_REJECTED:{reason}:{rel_path}'
		else:
			r = self.check_budget(member_size=size, total_files=total_files, total_bytes=total_bytes)
		return r