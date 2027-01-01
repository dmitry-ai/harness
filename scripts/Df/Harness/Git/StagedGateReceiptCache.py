# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from Df.Core.Git.ImmutableGitReadCache import ImmutableGitReadCache
from Df.Core.Git.SystemGitResolver import SystemGitResolver
from Df.Core.lib.time import df_utc_iso
from Df.Harness.lib.storage import dfh_replace_bytes
import hashlib
import json
import os
import subprocess
# 2026-12-31
# "Add StagedGateReceiptCache for deterministic per-file pre-commit checks":
# https://github.com/dmitry-ai/harness/issues/1578
class StagedGateReceiptCache:
	MAX_ENTRIES = 64
	SCHEMA_VERSION = 1
	__GATE_VER_SHA: str | None = None
	__NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
	# 2026-12-31
	# "Add StagedGateReceiptCache for deterministic per-file pre-commit checks":
	# https://github.com/dmitry-ai/harness/issues/1578
	# @used-by :meth:`StagedGateReceiptCache.compute_fingerprint()`
	@classmethod
	def __gate_version_sha(cls) -> str:
		if None is cls.__GATE_VER_SHA:
			base = Path(__file__).resolve().parents[1]
			parts: list[str] = []
			for rel in ('Gate/CodeSizeStagedGate.py', 'Gate/StagedGates.py', 'Git/StagedGateReceiptCache.py'):
				p = base / rel
				if p.is_file():
					st = p.stat()
					parts.append(f'{rel}:{st.st_mtime_ns}:{st.st_size}')
			cls.__GATE_VER_SHA = hashlib.sha256('\n'.join(parts).encode('utf-8')).hexdigest()
		return cls.__GATE_VER_SHA
	# 2026-12-31
	# "Add StagedGateReceiptCache for deterministic per-file pre-commit checks":
	# https://github.com/dmitry-ai/harness/issues/1578
	# @used-by :meth:`StagedGateReceiptCache.__load_store()`
	# @used-by :meth:`StagedGateReceiptCache.has_valid_receipt()`
	# @used-by :meth:`StagedGateReceiptCache.record_pass()`
	@staticmethod
	def __is_safe_path(path: Path) -> bool:
		return not any((p.is_symlink() for p in (path, path.parent, path.parent.parent) if p.exists() or p.is_symlink()))
	# 2026-12-31
	# "Add StagedGateReceiptCache for deterministic per-file pre-commit checks":
	# https://github.com/dmitry-ai/harness/issues/1578
	# @used-by :meth:`StagedGateReceiptCache.has_valid_receipt()`
	# @used-by :meth:`StagedGateReceiptCache.record_pass()`
	@classmethod
	def __load_store(cls, path: Path) -> dict:
		r: dict = {'entries': {}, 'schema_version': cls.SCHEMA_VERSION}
		if path.is_file() and cls.__is_safe_path(path):
			try:
				raw = json.loads(path.read_text(encoding='utf-8'))
				if isinstance(raw, dict) and cls.SCHEMA_VERSION == raw.get('schema_version') and isinstance(raw.get('entries'), dict):
					r = raw
			except (OSError, ValueError):
				pass
		return r
	# 2026-12-31
	# "Add StagedGateReceiptCache for deterministic per-file pre-commit checks":
	# https://github.com/dmitry-ai/harness/issues/1578
	# @used-by :meth:`StagedGateReceiptCache.has_valid_receipt()`
	# @used-by :meth:`StagedGateReceiptCache.record_pass()`
	# @used-by tests/201–220/213.py::T213::t10
	# @used-by tests/241–260/255.py::T255::t8
	@staticmethod
	def cache_path(repo_root: Path) -> Path:
		root = Path(repo_root).resolve()
		# 2027-01-02
		# "Route StagedGateReceiptCache to V3 local verify-receipts contour (Slice S2)":
		# https://github.com/dmitry-ai/harness/issues/1668
		base = next((p for p in (root, *root.parents) if (p / 'ꘖ').is_dir()), root)
		v3 = (s := base / 'ꘖ/Ⰿ/♕/.v3-layout.json').is_file() and (not any((x.is_symlink() or (hasattr(x, 'is_junction') and x.is_junction()) for x in (base / 'ꘖ', base / 'ꘖ/Ⰿ', base / 'ꘖ/Ⰿ/♕', s))))
		return base / ('ꘖ/Ⰿ/♙/verify-receipts/staged-gate-receipts.json' if v3 else 'ꘖ/data/caches/staged-gate-receipts.json')
	# 2026-12-31
	# "Add StagedGateReceiptCache for deterministic per-file pre-commit checks":
	# https://github.com/dmitry-ai/harness/issues/1578
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__verify_per_file_cached()`
	# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.verify_code_size_ratchet()`
	# @used-by tests/201–220/213.py::T213::t10
	@classmethod
	def compute_fingerprint(cls, repo_root: Path, scope: str, paths: Sequence[str], policy_sha256: str='') -> str | None:
		r: str | None = None
		norm_paths = sorted({str(p).strip().replace('\\', '/').lstrip('./') for p in (paths or ()) if str(p).strip()})
		if norm_paths and (idx_sig := cls.read_index_sig(repo_root, norm_paths)):
			head_oid = ImmutableGitReadCache.read_head_oid(Path(repo_root).resolve())
			payload = {'gate_ver': cls.__gate_version_sha(), 'head_oid': head_oid, 'index_sig': idx_sig, 'paths': norm_paths, 'policy_sha256': str(policy_sha256 or ''), 'schema_version': cls.SCHEMA_VERSION, 'scope': str(scope)}
			r = hashlib.sha256(json.dumps(payload, separators=(',', ':'), sort_keys=True).encode('utf-8')).hexdigest()
		return r
	# 2026-12-31
	# "Add StagedGateReceiptCache for deterministic per-file pre-commit checks":
	# https://github.com/dmitry-ai/harness/issues/1578
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__verify_per_file_cached()`
	# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.verify_code_size_ratchet()`
	# @used-by tests/201–220/213.py::T213::t10
	# @used-by tests/241–260/255.py::T255::t8
	@classmethod
	def has_valid_receipt(cls, repo_root: Path, fingerprint: str | None) -> bool:
		r = False
		if fingerprint:
			path = cls.cache_path(repo_root)
			if cls.__is_safe_path(path):
				entry = cls.__load_store(path)['entries'].get(fingerprint)
				r = isinstance(entry, dict) and True is entry.get('valid')
		return r
	# 2026-12-31
	# "Add StagedGateReceiptCache for deterministic per-file pre-commit checks":
	# https://github.com/dmitry-ai/harness/issues/1578
	# @used-by :meth:`StagedGateReceiptCache.compute_fingerprint()`
	@classmethod
	def read_index_sig(cls, repo_root: Path, paths: Sequence[str]) -> str | None:
		r: str | None = None
		root = Path(repo_root).resolve()
		if paths and (root / '.git').exists():
			git_bin = SystemGitResolver.resolve() or 'git'
			cp = subprocess.run([git_bin, '--no-optional-locks', '-C', str(root), 'ls-files', '-s', '--', *[f':(literal){p}' for p in paths]], stdin=subprocess.DEVNULL, capture_output=True, env={**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}, check=False, timeout=15, creationflags=cls.__NO_WINDOW)
			if 0 == cp.returncode and cp.stdout:
				r = hashlib.sha256(cp.stdout).hexdigest()
		return r
	# 2026-12-31
	# "Add StagedGateReceiptCache for deterministic per-file pre-commit checks":
	# https://github.com/dmitry-ai/harness/issues/1578
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__verify_per_file_cached()`
	# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.verify_code_size_ratchet()`
	# @used-by tests/201–220/213.py::T213::t10
	# @used-by tests/241–260/255.py::T255::t8
	@classmethod
	def record_pass(cls, repo_root: Path, fingerprint: str | None) -> None:
		if fingerprint:
			path = cls.cache_path(repo_root)
			if cls.__is_safe_path(path):
				store = cls.__load_store(path)
				entries = store['entries']
				entries[fingerprint] = {'recorded_at': df_utc_iso(), 'valid': True}
				if cls.MAX_ENTRIES < len(entries):
					keep = sorted(entries.items(), key=lambda kv: str((kv[1] or {}).get('recorded_at') or ''))[-cls.MAX_ENTRIES:]
					store['entries'] = dict(keep)
				try:
					# 2027-01-02
					# "Route StagedGateReceiptCache to V3 local verify-receipts contour (Slice S2)":
					# https://github.com/dmitry-ai/harness/issues/1668
					if '♙' == path.parents[1].name and (not (gi := path.parents[1] / '.gitignore').is_symlink()) and ((not gi.is_file()) or b'*\n' != gi.read_bytes()):
						dfh_replace_bytes(gi, b'*\n')
					dfh_replace_bytes(path, (json.dumps(store, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
				except OSError:
					pass