# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from Df.Core.Git.ImmutableGitReadCache import ImmutableGitReadCache
from Df.Core.Git.SystemGitResolver import SystemGitResolver
import os
import subprocess
# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
class GitBatchBlobReader:
	__HEAD_TEXT_CACHE: dict[str, tuple[str, dict[str, str | None]]] = {}
	__HEX_BYTES = frozenset(b'0123456789abcdefABCDEF')
	__INDEX_TEXT_CACHE: dict[str, tuple[tuple[int, int, bytes], dict[str, str | None]]] = {}
	__MAX_REPOS = 64
	__NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
	__OBJ_TYPES = frozenset({b'blob', b'commit', b'tag', b'tree'})
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :meth:`GitBatchBlobReader.__store_prewarm_batch()`
	# @used-by :meth:`GitBatchBlobReader.read_cached_head()`
	# @used-by :meth:`GitBatchBlobReader.read_cached_index()`
	@staticmethod
	def __bucket_for(cache: dict[str, tuple[Any, dict[str, str | None]]], rkey: str, gen: Any) -> dict[str, str | None]:
		entry = cache.get(rkey)
		if None is not entry and gen == entry[0]:
			r = entry[1]
		else:
			if GitBatchBlobReader.__MAX_REPOS <= len(cache) and rkey not in cache:
				cache.pop(next(iter(cache)))
			r = {}
			cache[rkey] = (gen, r)
		return r
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :meth:`GitBatchBlobReader.prewarm_staged()`
	# @used-by :meth:`GitBatchBlobReader.read_batch_bytes()`
	@staticmethod
	def __clean_specs(items: Sequence[str] | None) -> list[str]:
		return list(dict.fromkeys((s for s in (str(p) for p in (items or ())) if s and (not any((ch in s for ch in ('\n', '\r', '\x00')))))))
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :meth:`GitBatchBlobReader.__read_single_text()`
	# @used-by :meth:`GitBatchBlobReader.read_batch_text()`
	@staticmethod
	def __decode_blob(raw: bytes | None, *, strict_utf8: bool) -> str | None:
		r: str | None = None
		if None is not raw and b'\x00' not in raw:
			if not strict_utf8:
				txt: str | None = raw.decode('utf-8', errors='replace')
			else:
				try:
					txt = raw.decode('utf-8')
				except UnicodeDecodeError:
					txt = None
			if None is not txt:
				r = txt.replace('\r\n', '\n').replace('\r', '\n')
		return r
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :meth:`GitBatchBlobReader.__read_single_text()`
	# @used-by :meth:`GitBatchBlobReader.read_batch_bytes()`
	@staticmethod
	def __exec_batch_bytes(repo: Path, ordered: list[str]) -> tuple[bool, dict[str, bytes | None]]:
		ok, parsed = (False, {})
		if ordered and (repo / '.git').exists():
			payload = ('\n'.join(ordered) + '\n').encode('utf-8')
			git_bin = SystemGitResolver.resolve() or 'git'
			try:
				proc = subprocess.run([git_bin, '--no-optional-locks', '-C', str(repo), 'cat-file', '--batch'], input=payload, capture_output=True, env={**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}, timeout=30, check=False, creationflags=GitBatchBlobReader.__NO_WINDOW)
			except (OSError, subprocess.TimeoutExpired):
				proc = None
			if None is not proc and 0 == proc.returncode:
				parsed = GitBatchBlobReader.__parse_batch_stdout(proc.stdout, ordered)
				ok = len(parsed) == len(ordered)
		return (ok, parsed)
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :meth:`GitBatchBlobReader.prewarm_staged()`
	# @used-by :meth:`GitBatchBlobReader.read_cached_head()`
	@staticmethod
	def __git_head_sha(repo_root: Path) -> str | None:
		ctx = ImmutableGitReadCache.resolve_head_context(repo_root)
		return f'{ctx[1]}:{ctx[2]}' if None is not ctx else None
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :meth:`GitBatchBlobReader.prewarm_staged()`
	# @used-by :meth:`GitBatchBlobReader.read_cached_index()`
	@staticmethod
	def __git_index_sig(repo_root: Path) -> tuple[int, int, bytes] | None:
		gdir = ImmutableGitReadCache.resolve_git_dir(repo_root)
		r: tuple[int, int, bytes] | None = None
		if None is not gdir:
			idx_f = gdir / 'index'
			try:
				if idx_f.is_file():
					st = idx_f.stat()
					with idx_f.open('rb') as fh:
						fh.seek(max(0, st.st_size - 20))
						tail = fh.read(20)
					r = (int(st.st_mtime_ns), int(st.st_size), tail)
			except OSError:
				r = None
		return r
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :meth:`GitBatchBlobReader.__parse_header()`
	@staticmethod
	def __is_hex_oid(tok: bytes) -> bool:
		return len(tok) in (40, 64) and all((b in GitBatchBlobReader.__HEX_BYTES for b in tok))
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :meth:`GitBatchBlobReader.read_cached_head()`
	# @used-by :meth:`GitBatchBlobReader.read_cached_index()`
	@staticmethod
	def __lookup_cached(cache: dict[str, tuple[Any, dict[str, str | None]]], rkey: str, gen: Any, rel_posix: str) -> tuple[bool, str | None]:
		entry = cache.get(rkey)
		hit = None is not entry and gen == entry[0] and rel_posix in entry[1]
		return (hit, entry[1][rel_posix] if hit and None is not entry else None)
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :meth:`GitBatchBlobReader.prewarm_staged()`
	@staticmethod
	def __missing_rels(cache: dict[str, tuple[Any, dict[str, str | None]]], rkey: str, gen: Any, unique: list[str]) -> list[str]:
		entry = cache.get(rkey)
		known = entry[1] if None is not entry and gen == entry[0] else ()
		return [rel for rel in unique if rel not in known] if None is not gen else []
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :meth:`GitBatchBlobReader.__exec_batch_bytes()`
	@staticmethod
	def __parse_batch_stdout(out: bytes, ordered_specs: list[str]) -> dict[str, bytes | None]:
		res: dict[str, bytes | None] = {}
		pos = 0
		for spec in ordered_specs:
			nl = out.find(b'\n', pos)
			parsed = None if 0 > nl else GitBatchBlobReader.__parse_header(out[pos:nl])
			if None is parsed:
				break
			pos = nl + 1
			kind, size = parsed
			if b'missing' == kind:
				res[spec] = None
			else:
				end = pos + size
				if b'\n' != out[end:end + 1]:
					break
				res[spec] = out[pos:end] if b'blob' == kind else None
				pos = end + 1
		return res
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :meth:`GitBatchBlobReader.__parse_batch_stdout()`
	@staticmethod
	def __parse_header(hdr: bytes) -> tuple[bytes, int] | None:
		parts = hdr.split(b' ')
		if 3 == len(parts) and parts[1] in GitBatchBlobReader.__OBJ_TYPES and parts[2].isdigit() and GitBatchBlobReader.__is_hex_oid(parts[0]):
			r: tuple[bytes, int] | None = (parts[1], int(parts[2]))
		elif hdr.endswith((b' missing', b' ambiguous')):
			r = (b'missing', 0)
		else:
			r = None
		return r
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :meth:`GitBatchBlobReader.read_cached_head()`
	# @used-by :meth:`GitBatchBlobReader.read_cached_index()`
	@staticmethod
	def __read_single_text(repo: Path, spec: str) -> tuple[bool, str | None]:
		if any((ch in spec for ch in ('\n', '\r', '\x00'))):
			r: tuple[bool, str | None] = (False, None)
		else:
			ok, parsed = GitBatchBlobReader.__exec_batch_bytes(repo, [spec])
			r = (ok, GitBatchBlobReader.__decode_blob(parsed.get(spec), strict_utf8=False) if ok else None)
		return r
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :meth:`GitBatchBlobReader.prewarm_staged()`
	@staticmethod
	def __store_prewarm_batch(rkey: str, sha: str | None, sig: tuple[int, int, bytes] | None, h_miss: list[str], i_miss: list[str], batch: dict[str, str | None]) -> None:
		if None is not sha and h_miss:
			hb = GitBatchBlobReader.__bucket_for(GitBatchBlobReader.__HEAD_TEXT_CACHE, rkey, sha)
			for rel in h_miss:
				hb[rel] = batch.get(f'HEAD:{rel}')
		if None is not sig and i_miss:
			ib = GitBatchBlobReader.__bucket_for(GitBatchBlobReader.__INDEX_TEXT_CACHE, rkey, sig)
			for rel in i_miss:
				ib[rel] = batch.get(f':{rel}')
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by tests/1–20/6.py::T6::t5
	# @used-by tests/1–20/6.py::T6::t6
	@staticmethod
	def clear_cache() -> None:
		GitBatchBlobReader.__HEAD_TEXT_CACHE.clear()
		GitBatchBlobReader.__INDEX_TEXT_CACHE.clear()
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.prewarm_staged()`
	# @used-by tests/1–20/6.py::T6::t5
	@staticmethod
	def prewarm_staged(repo_root: Path, staged_paths: Sequence[str], *, use_index: bool=True) -> None:
		repo = Path(repo_root).resolve()
		unique = GitBatchBlobReader.__clean_specs(staged_paths)
		if unique and (repo / '.git').exists():
			rkey = str(repo).lower()
			sha = GitBatchBlobReader.__git_head_sha(repo)
			sig = GitBatchBlobReader.__git_index_sig(repo) if use_index else None
			h_miss = GitBatchBlobReader.__missing_rels(GitBatchBlobReader.__HEAD_TEXT_CACHE, rkey, sha, unique)
			i_miss = GitBatchBlobReader.__missing_rels(GitBatchBlobReader.__INDEX_TEXT_CACHE, rkey, sig, unique)
			specs = [*(f'HEAD:{rel}' for rel in h_miss), *(f':{rel}' for rel in i_miss)]
			if specs:
				try:
					batch = GitBatchBlobReader.read_batch_text(repo, specs, raise_on_error=True)
				except RuntimeError:
					batch = None
				if None is not batch:
					GitBatchBlobReader.__store_prewarm_batch(rkey, sha, sig, h_miss, i_miss, batch)
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__evaluate_staged()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.__read_staged_blobs()`
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoMonorepoPathMapper.MagentoMonorepoPathMapper.read_git_blobs()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.__default_git_blob()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.VendorOverlayRestorer.VendorOverlayRestorer.__read_head_or_disk()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__read_binary_pair_map()`
	# @used-by :meth:`Df.Harness.Gate.V3ContourStagedSpecification.V3ContourStagedSpecification.__read_blobs()`
	# @used-by :meth:`Df.Harness.Git.WorktreeAtomicityVerifier.WorktreeAtomicityVerifier.__eval_targets()`
	# @used-by :meth:`Df.Harness.Tdd.DiffExecutability.DiffExecutability.classify_git_range()`
	# @used-by :meth:`GitBatchBlobReader.read_batch_text()`
	# @used-by tests/1–20/6.py::T6::t1
	@staticmethod
	def read_batch_bytes(repo_root: Path, specs: Sequence[str], *, raise_on_error: bool=False) -> dict[str, bytes | None]:
		repo = Path(repo_root).resolve()
		ordered = GitBatchBlobReader.__clean_specs(specs)
		ok, parsed = GitBatchBlobReader.__exec_batch_bytes(repo, ordered) if ordered else (True, {})
		if raise_on_error and (not ok):
			raise RuntimeError('git cat-file --batch failed or truncated')
		return {s: parsed.get(s) for s in (specs or ())}
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :meth:`Df.Apps.Magento.Common.AuthorExemplarCatalog.AuthorExemplarCatalog.exemplars_for()`
	# @used-by :meth:`Df.Harness.Arch.DesignProxyEvaluator.DesignProxyEvaluator.conflict_head_imports()`
	# @used-by :meth:`Df.Harness.Arch.DiffCohesionSpecification.DiffCohesionSpecification.check_worktree()`
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__batch_base_texts()`
	# @used-by :meth:`Df.Harness.Arch.ReviewContextEnricher.ReviewContextEnricher.__baseline_texts()`
	# @used-by :meth:`Df.Harness.Gate.PythonIntegrity.PythonIntegrity.verify_worktree()`
	# @used-by :meth:`Df.Harness.Gate.RepoLinkGate.RepoLinkGate.verify_staged()`
	# @used-by :meth:`Df.Harness.Gate.RepoLinkResolver.RepoLinkResolver.__load_blob_text()`
	# @used-by :meth:`Df.Harness.Gate.XrefWorktreeGate.XrefWorktreeGate.verify()`
	# @used-by :meth:`Df.Harness.Git.BatchReplayEngine.BatchReplayEngine.__apply_relocations()`
	# @used-by :meth:`Df.Harness.Git.BatchReplayEngine.BatchReplayEngine.classify_files()`
	# @used-by :meth:`Df.Harness.Git.BatchReplayEngine.BatchReplayEngine.is_xref_comment_only()`
	# @used-by :meth:`Df.Harness.Git.DiffPlanePuritySpecification.DiffPlanePuritySpecification.verify_staged()`
	# @used-by :meth:`Df.Harness.Issue.AcceptanceGate.AcceptanceGate.__is_literal_unicode_only_commit()`
	# @used-by :meth:`Df.Harness.Tdd.DiffContract.DiffContract.check_staged_mixed_commit_warning()`
	# @used-by :meth:`Df.Harness.Tdd.DiffContract.DiffContract.check_touched_mixed_commit_warning()`
	# @used-by :meth:`Df.Harness.Tdd.DiffCoverage.DiffCoverage.find_added_production_functions()`
	# @used-by :meth:`Df.Harness.Tdd.DiffExecutability.DiffExecutability.__classify_last_commit_path()`
	# @used-by :meth:`Df.Harness.Tdd.MechanicalExemption.MechanicalExemption.__is_last_commit_exempt()`
	# @used-by :meth:`GitBatchBlobReader.prewarm_staged()`
	# @used-by tests/1–20/6.py::T6::t1
	@staticmethod
	def read_batch_text(repo_root: Path, specs: Sequence[str], *, strict_utf8: bool=False, raise_on_error: bool=False) -> dict[str, str | None]:
		raw_map = GitBatchBlobReader.read_batch_bytes(repo_root, specs, raise_on_error=raise_on_error)
		return {spec: GitBatchBlobReader.__decode_blob(raw, strict_utf8=strict_utf8) for spec, raw in raw_map.items()}
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :meth:`Df.Harness.Tdd.DiffExecutability.DiffExecutability.__classify_existing_git_path()`
	# @used-by :meth:`Df.Harness.Tdd.DiffExecutability.DiffExecutability.classify_git_path()`
	# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.git_head_text()`
	# @used-by :meth:`Df.Harness.Tdd.MechanicalExemption.MechanicalExemption.is_git_file_exempt()`
	# @used-by tests/1–20/6.py::T6::t5
	# @used-by tests/1–20/6.py::T6::t6
	@staticmethod
	def read_cached_head(repo_root: Path, rel_posix: str) -> str | None:
		repo = Path(repo_root).resolve()
		sha = GitBatchBlobReader.__git_head_sha(repo)
		if None is sha:
			_, r = GitBatchBlobReader.__read_single_text(repo, f'HEAD:{rel_posix}')
		else:
			rkey = str(repo).lower()
			hit, r = GitBatchBlobReader.__lookup_cached(GitBatchBlobReader.__HEAD_TEXT_CACHE, rkey, sha, rel_posix)
			if not hit:
				ok, r = GitBatchBlobReader.__read_single_text(repo, f'HEAD:{rel_posix}')
				if ok:
					GitBatchBlobReader.__bucket_for(GitBatchBlobReader.__HEAD_TEXT_CACHE, rkey, sha)[rel_posix] = r
		return r
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :meth:`Df.Harness.Tdd.DiffExecutability.DiffExecutability.__read_current_git_text()`
	# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.git_index_text()`
	# @used-by :meth:`Df.Harness.Tdd.Exemption.Exemption.__read_staged_code_text()`
	# @used-by :meth:`Df.Harness.Tdd.MechanicalExemption.MechanicalExemption.is_git_file_exempt()`
	# @used-by tests/1–20/6.py::T6::t6
	@staticmethod
	def read_cached_index(repo_root: Path, rel_posix: str) -> str | None:
		repo = Path(repo_root).resolve()
		sig = GitBatchBlobReader.__git_index_sig(repo)
		if None is sig:
			_, r = GitBatchBlobReader.__read_single_text(repo, f':{rel_posix}')
		else:
			rkey = str(repo).lower()
			hit, r = GitBatchBlobReader.__lookup_cached(GitBatchBlobReader.__INDEX_TEXT_CACHE, rkey, sig, rel_posix)
			if not hit:
				ok, r = GitBatchBlobReader.__read_single_text(repo, f':{rel_posix}')
				if ok:
					GitBatchBlobReader.__bucket_for(GitBatchBlobReader.__INDEX_TEXT_CACHE, rkey, sig)[rel_posix] = r
		return r