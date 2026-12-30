# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
import json
import os
import subprocess
import tempfile
# 2026-12-31
# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
# https://github.com/dmitry-ai/harness/issues/1446
class LkgConfigHealer:
	CANONICAL_NAMES: frozenset[str] = frozenset({'paths.json', 'runtime.json'})
	__NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
	__V2_CODE_TAIL = ('Ⰿ', '≻', '♕', '⛯')
	# 2026-12-31
	# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
	# https://github.com/dmitry-ai/harness/issues/1446
	# @used-by :meth:`LkgConfigHealer.resolve_lkg_bytes()`
	@classmethod
	def __candidate_release_files(cls, store: Path, filename: str) -> list[Path]:
		rel_root = store / 'releases'
		out: list[Path] = []
		if rel_root.is_dir():
			seen: set[str] = set()
			for name in cls.__read_pointer_releases(store):
				if name not in seen and (rel_root / name / filename).is_file():
					seen.add(name)
					out.append(rel_root / name / filename)
			others = sorted((d for d in rel_root.iterdir() if d.is_dir() and d.name not in seen), key=cls.__safe_mtime_ns, reverse=True)
			out.extend((d / filename for d in others if (d / filename).is_file()))
		return out
	# 2026-12-31
	# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
	# https://github.com/dmitry-ai/harness/issues/1446
	# @used-by :meth:`LkgConfigHealer.is_healable_target()`
	@staticmethod
	def __is_under_tempdir(path: Path) -> bool:
		try:
			r = path.resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
		except (OSError, ValueError):
			r = False
		return r
	# 2026-12-31
	# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
	# https://github.com/dmitry-ai/harness/issues/1446
	# @used-by :meth:`LkgConfigHealer.is_healable_target()`
	@staticmethod
	def __is_worktree_dir(parent: Path) -> bool:
		return (parent / '.git').is_file() or 'worktrees' in {p.lower() for p in parent.parts}
	# 2026-12-31
	# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
	# https://github.com/dmitry-ai/harness/issues/1446
	# @used-by :meth:`LkgConfigHealer.__read_pointer_releases()`
	# @used-by :meth:`LkgConfigHealer.resolve_lkg_bytes()`
	@classmethod
	def __parse_valid_json_dict(cls, raw: bytes) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if not cls.is_power_loss_corrupt(raw):
			try:
				parsed = json.loads(raw.decode('utf-8-sig'))
				if isinstance(parsed, dict):
					r = parsed
			except (UnicodeDecodeError, ValueError):
				r = None
		return r
	# 2026-12-31
	# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
	# https://github.com/dmitry-ai/harness/issues/1446
	# @used-by :meth:`LkgConfigHealer.__candidate_release_files()`
	@classmethod
	def __read_pointer_releases(cls, store: Path) -> list[str]:
		ptr_file = store / 'current.json'
		names: list[str] = []
		if ptr_file.is_file():
			try:
				ptr = cls.__parse_valid_json_dict(ptr_file.read_bytes())
			except OSError:
				ptr = None
			if isinstance(ptr, dict):
				for key in ('current', 'previous'):
					val = str(ptr.get(key) or '').strip()
					if val and '/' not in val and '\\' not in val and '..' not in val:
						names.append(val)
		return names
	# 2026-12-31
	# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
	# https://github.com/dmitry-ai/harness/issues/1446
	# @used-by :meth:`LkgConfigHealer.__candidate_release_files()`
	@staticmethod
	def __safe_mtime_ns(path: Path) -> int:
		try:
			r = path.stat().st_mtime_ns
		except OSError:
			r = 0
		return r
	# 2026-12-31
	# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
	# https://github.com/dmitry-ai/harness/issues/1446
	# @used-by :meth:`LkgConfigHealer.resolve_lkg_bytes()`
	@classmethod
	def _git_head_bytes(cls, repo: Path, rel: str) -> bytes | None:
		r: bytes | None = None
		if (repo / '.git').exists():
			from Df.Core.Git.SystemGitResolver import SystemGitResolver
			env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}
			git_bin = SystemGitResolver.resolve() or 'git'
			try:
				proc = subprocess.run([git_bin, '--no-optional-locks', '-C', str(repo), 'show', f'HEAD:{rel}'], stdin=subprocess.DEVNULL, capture_output=True, env=env, timeout=15, check=False, creationflags=cls.__NO_WINDOW)
				if 0 == proc.returncode:
					r = proc.stdout
			except (OSError, subprocess.SubprocessError):
				r = None
		return r
	# 2026-12-31
	# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
	# https://github.com/dmitry-ai/harness/issues/1446
	# @used-by :func:`Df.Harness.lib.path_resolve.dfh_load_registry()`
	# @used-by :func:`Df.Harness.lib.runtime_cache._has_corrupt_config()`
	@classmethod
	def has_corrupt_bytes(cls, path: Path) -> bool:
		try:
			r = cls.is_power_loss_corrupt(Path(path).read_bytes())
		except OSError:
			r = False
		return r
	# 2026-12-31
	# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
	# https://github.com/dmitry-ai/harness/issues/1446
	# @used-by :meth:`LkgConfigHealer.load_json_with_heal()`
	# @used-by tests/181–200/198.py::T198::t5
	@classmethod
	def is_healable_target(cls, target: Path, *, store_dir: Path | None=None) -> bool:
		p = Path(target)
		if p.name not in cls.CANONICAL_NAMES or p.is_symlink() or p.is_junction():
			r = False
		else:
			parent = p.resolve().parent
			explicit = None is not store_dir or bool(str(os.environ.get('HARNESS_RUNTIME_STORE') or '').strip())
			is_primary = (parent / 'scripts/check_rules_and_server_gate.py').is_file() and (not (parent / 'snapshot.json').is_file())
			r = (not cls.__is_worktree_dir(parent)) and is_primary and (explicit or (not cls.__is_under_tempdir(parent)))
		return r
	# 2026-12-31
	# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
	# https://github.com/dmitry-ai/harness/issues/1446
	# @used-by :meth:`LkgConfigHealer.__parse_valid_json_dict()`
	# @used-by :meth:`LkgConfigHealer.has_corrupt_bytes()`
	# @used-by :meth:`LkgConfigHealer.load_json_with_heal()`
	@staticmethod
	def is_power_loss_corrupt(raw: bytes) -> bool:
		return 0 == len(raw) or b'\x00' in raw
	# 2026-12-31
	# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
	# https://github.com/dmitry-ai/harness/issues/1446
	# @used-by :func:`Df.Harness.lib.path_resolve._load_uncached_registry()`
	# @used-by :func:`Df.Harness.lib.runtime_cache._load_uncached_settings()`
	# @used-by tests/181–200/198.py::T198::t2
	# @used-by tests/181–200/198.py::T198::t3
	# @used-by tests/181–200/198.py::T198::t5
	@classmethod
	def load_json_with_heal(cls, target: Path, *, store_dir: Path | None=None) -> tuple[dict[str, Any], bool]:
		p = Path(target)
		raw = p.read_bytes()
		if not cls.is_power_loss_corrupt(raw):
			r = (json.loads(raw.decode('utf-8-sig')), False)
		else:
			hit = cls.resolve_lkg_bytes(p, store_dir=store_dir) if cls.is_healable_target(p, store_dir=store_dir) else None
			if None is hit:
				raise ValueError(f'Power-loss corrupted config (NUL/empty) without valid LKG source: {p}')
			lkg_bytes, parsed = hit
			from Df.Harness.Config.AtomicWriter import AtomicWriter
			AtomicWriter(p, lkg_bytes).run()
			r = (parsed, True)
		return r
	# 2026-12-31
	# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
	# https://github.com/dmitry-ai/harness/issues/1446
	# @used-by :meth:`LkgConfigHealer.load_json_with_heal()`
	@classmethod
	def resolve_lkg_bytes(cls, target: Path, *, store_dir: Path | None=None) -> tuple[bytes, dict[str, Any]] | None:
		p = Path(target).resolve()
		store = cls.resolve_store_dir(p, store_dir=store_dir)
		r: tuple[bytes, dict[str, Any]] | None = None
		if None is not store:
			for cand in cls.__candidate_release_files(store, p.name):
				try:
					raw = cand.read_bytes()
				except OSError:
					continue
				if None is not (parsed := cls.__parse_valid_json_dict(raw)):
					r = (raw, parsed)
					break
		if None is r and None is not (git_raw := cls._git_head_bytes(p.parent, p.name)):
			if None is not (git_obj := cls.__parse_valid_json_dict(git_raw)):
				r = (git_raw, git_obj)
		return r
	# 2026-12-31
	# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
	# https://github.com/dmitry-ai/harness/issues/1446
	# @used-by :meth:`LkgConfigHealer.resolve_lkg_bytes()`
	@classmethod
	def resolve_store_dir(cls, target: Path, *, store_dir: Path | None=None) -> Path | None:
		env_store = str(os.environ.get('HARNESS_RUNTIME_STORE') or '').strip()
		parent = Path(target).resolve().parent
		if None is not store_dir:
			r: Path | None = Path(store_dir).resolve()
		elif env_store:
			r = Path(env_store).resolve()
		elif 4 <= len(parent.parts) and cls.__V2_CODE_TAIL == parent.parts[-4:]:
			r = parent.parents[3] / 'ꘖ/data/runtime-snapshots'
		elif 'code' == parent.name and (parent.parent / 'ꘖ').is_dir():
			r = parent.parent / 'ꘖ/data/runtime-snapshots'
		else:
			r = None
		return r