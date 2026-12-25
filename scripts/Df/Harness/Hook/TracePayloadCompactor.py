# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-21 "Implement turn sidecar cleanup with trace dedup and daemon quota client": https://github.com/dmitry-ai/harness/issues/809
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
import hashlib
import os
import subprocess
import time
class TracePayloadCompactor:
	DEDUP_MIN_BYTES = 512
	DIFF_MAX_BYTES = 4096
	# 2026-12-25 "Eliminate TracePayloadCompactor git-dedup budget starvation under parallel xdist load": https://github.com/dmitry-ai/harness/issues/919
	GIT_BUDGET_S = 1.5
	GIT_CALL_TIMEOUT_S = 1.0
	MAX_HIST_PROBES = 4
	# 2026-12-25 "Short-circuit loose Git blobs in TracePayloadCompactor via O(1) filesystem lookup": https://github.com/dmitry-ai/harness/issues/921
	__GIT_EXE_CACHE: tuple[str, str] | None = None
	# @used-by :meth:`TracePayloadCompactor.__compact_tool_args()`
	@classmethod
	def __compact_payload(cls, text: str, *, base_text: str, path_str: str, is_edit: bool, git_cache: dict[str, Any], repo_hint: Path | None) -> dict[str, Any]:
		raw = text.encode('utf-8')
		sha = hashlib.sha256(raw).hexdigest()
		if cls.__is_blob_committed(path_str, text, raw, is_edit=is_edit, git_cache=git_cache, repo_hint=repo_hint):
			r: dict[str, Any] = {'bytes': len(raw), 'git_committed': True, 'sha256': sha}
		else:
			r = {'bytes': len(raw), 'git_committed': False, 'sha256': sha, 'unified_diff': cls.__make_unified_diff(base_text, text, path_str)}
		return r
	# @used-by :meth:`TracePayloadCompactor.compact_tool_calls()`
	@classmethod
	def __compact_tool_args(cls, name: str, args: Mapping[str, Any], git_cache: dict[str, Any], prev_files: dict[str, str], repo_hint: Path | None) -> tuple[dict[str, Any], bool]:
		out, changed = (dict(args), False)
		path_str = str(args.get('Path') or '').strip()
		fields = ('Content',) if 'write_file' == name else ('Replacement', 'Target')
		for field in fields:
			val = args.get(field)
			if isinstance(val, str) and cls.DEDUP_MIN_BYTES < len(val.encode('utf-8')):
				base = str(args.get('Target') or '') if 'Replacement' == field else ('' if 'Target' == field else prev_files.get(path_str, ''))
				out[field] = cls.__compact_payload(val, base_text=base, path_str=path_str, is_edit='edit_file' == name, git_cache=git_cache, repo_hint=repo_hint)
				changed = True
		if 'write_file' == name and isinstance(args.get('Content'), str) and path_str:
			prev_files[path_str] = args['Content']
		return (out, changed)
	# @used-by :meth:`TracePayloadCompactor.__is_blob_committed()`
	@staticmethod
	def __find_git_repo(path_str: str, repo_hint: Path | None) -> tuple[Path, str] | None:
		r: tuple[Path, str] | None = None
		if path_str:
			fp = Path(path_str)
			fp = fp.resolve() if fp.is_absolute() else ((repo_hint / fp).resolve() if None is not repo_hint else fp.resolve())
			for anc in fp.parents:
				if (anc / '.git').exists():
					r = (anc, fp.relative_to(anc).as_posix())
					break
		return r
	# 2026-12-25 "Short-circuit loose Git blobs in TracePayloadCompactor via O(1) filesystem lookup": https://github.com/dmitry-ai/harness/issues/921
	# @used-by :meth:`TracePayloadCompactor.__resolve_objects_dir()`
	@staticmethod
	def __git_dir_from_dot(repo: Path) -> Path | None:
		dot_git = repo / '.git'
		r: Path | None = dot_git if dot_git.is_dir() else None
		if None is r and dot_git.is_file():
			raw = dot_git.read_text(encoding='utf-8', errors='replace').strip()
			r = (repo / raw[7:].strip()).resolve() if raw.lower().startswith('gitdir:') else None
		return r
	# 2026-12-25 "Eliminate TracePayloadCompactor git-dedup budget starvation under parallel xdist load": https://github.com/dmitry-ai/harness/issues/919
	# 2026-12-25 "Short-circuit loose Git blobs in TracePayloadCompactor via O(1) filesystem lookup": https://github.com/dmitry-ai/harness/issues/921
	# @used-by :meth:`TracePayloadCompactor.__is_blob_committed()`
	@classmethod
	def __git_has_blob(cls, repo: Path, raw: bytes, git_cache: dict[str, Any]) -> bool:
		lf = raw.replace(b'\r\n', b'\n')
		shas = tuple(dict.fromkeys((hashlib.sha1(f'blob {len(b)}\0'.encode('ascii') + b).hexdigest() for b in (lf, raw))))
		obj_dir = cls.__resolve_objects_dir(repo, git_cache)
		r = False
		for sha in shas:
			key = f'blob|{repo}|{sha}'
			if git_cache.get(key) or cls.__has_loose_blob(obj_dir, sha):
				git_cache[key] = True
				r = True
				break
		return r or cls.__probe_packed_blobs(repo, shas, git_cache)
	# 2026-12-25 "Eliminate TracePayloadCompactor git-dedup budget starvation under parallel xdist load": https://github.com/dmitry-ai/harness/issues/919
	# @used-by :meth:`TracePayloadCompactor.__is_blob_committed()`
	@classmethod
	def __git_head_text(cls, repo: Path, rel: str, git_cache: dict[str, Any]) -> str:
		key = f'head|{repo}|{rel}'
		if key not in git_cache:
			allow = True if 0 == int(git_cache.get('__probes__', 0)) and f'tree|{repo}' not in git_cache else rel in cls.__head_tree(repo, git_cache)[2]
			rc, out = cls.__run_git(repo, ('show', f'HEAD:{rel}'), git_cache) if allow else (-1, '')
			git_cache[key] = out if 0 == rc else ''
		return git_cache[key]
	# 2026-12-25 "Short-circuit loose Git blobs in TracePayloadCompactor via O(1) filesystem lookup": https://github.com/dmitry-ai/harness/issues/921
	# @used-by :meth:`TracePayloadCompactor.__git_has_blob()`
	@staticmethod
	def __has_loose_blob(obj_dir: Path | None, sha: str) -> bool:
		try:
			r = None is not obj_dir and (obj_dir / sha[:2] / sha[2:]).is_file()
		except OSError:
			r = False
		return r
	# 2026-12-25 "Eliminate TracePayloadCompactor git-dedup budget starvation under parallel xdist load": https://github.com/dmitry-ai/harness/issues/919
	# @used-by :meth:`TracePayloadCompactor.__git_head_text()`
	# @used-by :meth:`TracePayloadCompactor.__probe_packed_blobs()`
	@classmethod
	def __head_tree(cls, repo: Path, git_cache: dict[str, Any]) -> tuple[bool, set[str], set[str]]:
		key = f'tree|{repo}'
		if key not in git_cache:
			rc, out = cls.__run_git(repo, ('ls-tree', '-r', '-z', 'HEAD'), git_cache)
			blobs, paths = (set(), set())
			for ent in (out.replace('\0', '\n').splitlines() if 0 == rc and out else ()):
				meta, sep, rel = ent.partition('\t')
				if sep and ' blob ' in meta:
					blobs.add(meta.rpartition(' ')[2])
					paths.add(rel)
			git_cache[key] = (0 == rc, blobs, paths)
		return git_cache[key]
	# @used-by :meth:`TracePayloadCompactor.__compact_payload()`
	@classmethod
	def __is_blob_committed(cls, path_str: str, text: str, raw: bytes, *, is_edit: bool, git_cache: dict[str, Any], repo_hint: Path | None) -> bool:
		r = False
		found = cls.__find_git_repo(path_str, repo_hint)
		if None is not found:
			if is_edit:
				head_txt = cls.__git_head_text(found[0], found[1], git_cache)
				r = bool(head_txt) and (text in head_txt or text.replace('\r\n', '\n') in head_txt.replace('\r\n', '\n'))
			else:
				r = cls.__git_has_blob(found[0], raw, git_cache)
		return r
	# 2026-12-25 "Short-circuit loose Git blobs in TracePayloadCompactor via O(1) filesystem lookup": https://github.com/dmitry-ai/harness/issues/921
	# @used-by :meth:`TracePayloadCompactor.__scan_git_on_path()`
	@staticmethod
	def __is_shim_dir(entry: Path) -> bool:
		return 'shim' == entry.name.lower() and (entry.parent / 'git_shim.py').is_file()
	# @used-by :meth:`TracePayloadCompactor.__compact_payload()`
	@classmethod
	def __make_unified_diff(cls, before: str, after: str, path_str: str) -> str:
		import difflib
		name = Path(path_str).name or 'after'
		from_lbl = 'before' if before else '/dev/null'
		diff = '\n'.join(difflib.unified_diff(before.splitlines(), after.splitlines(), fromfile=from_lbl, tofile=name, lineterm='')) or after
		raw = diff.encode('utf-8')
		return diff if cls.DIFF_MAX_BYTES >= len(raw) else raw[:cls.DIFF_MAX_BYTES].decode('utf-8', errors='ignore')
	# 2026-12-25 "Eliminate TracePayloadCompactor git-dedup budget starvation under parallel xdist load": https://github.com/dmitry-ai/harness/issues/919
	# @used-by :meth:`TracePayloadCompactor.__probe_packed_blobs()`
	@classmethod
	def __probe_hist_blobs(cls, repo: Path, shas: tuple[str, ...], git_cache: dict[str, Any]) -> bool:
		miss = [s for s in shas if f'blob|{repo}|{s}' not in git_cache]
		probes = int(git_cache.get('__hist_probes__', 0))
		if miss and cls.MAX_HIST_PROBES > probes:
			git_cache['__hist_probes__'] = probes + 1
			rc, out = cls.__run_git(repo, ('cat-file', '--batch-check'), git_cache, '\n'.join(miss) + '\n')
			found = f'\n{out}' if 0 == rc else ''
			for s in miss:
				git_cache[f'blob|{repo}|{s}'] = f'\n{s} blob ' in found
		return any((bool(git_cache.get(f'blob|{repo}|{s}')) for s in shas))
	# 2026-12-25 "Eliminate TracePayloadCompactor git-dedup budget starvation under parallel xdist load": https://github.com/dmitry-ai/harness/issues/919
	# 2026-12-25 "Short-circuit loose Git blobs in TracePayloadCompactor via O(1) filesystem lookup": https://github.com/dmitry-ai/harness/issues/921
	# @used-by :meth:`TracePayloadCompactor.__git_has_blob()`
	@classmethod
	def __probe_packed_blobs(cls, repo: Path, shas: tuple[str, ...], git_cache: dict[str, Any]) -> bool:
		if 0 == int(git_cache.get('__probes__', 0)) and f'tree|{repo}' not in git_cache:
			r = cls.__probe_hist_blobs(repo, shas, git_cache)
		else:
			has_head, blobs, _ = cls.__head_tree(repo, git_cache)
			r = has_head if (not has_head) or any((s in blobs for s in shas)) else cls.__probe_hist_blobs(repo, shas, git_cache)
		return r
	# 2026-12-25 "Short-circuit loose Git blobs in TracePayloadCompactor via O(1) filesystem lookup": https://github.com/dmitry-ai/harness/issues/921
	# @used-by :meth:`TracePayloadCompactor.__git_has_blob()`
	@classmethod
	def __resolve_objects_dir(cls, repo: Path, git_cache: dict[str, Any]) -> Path | None:
		key = f'objdir|{repo}'
		if key not in git_cache:
			obj_dir: Path | None = None
			try:
				gdir = cls.__git_dir_from_dot(repo)
				if None is not gdir:
					cfile = gdir / 'commondir'
					cdir = (gdir / cfile.read_text(encoding='utf-8', errors='replace').strip()).resolve() if cfile.is_file() else gdir
					cand = cdir / 'objects'
					obj_dir = cand if cand.is_dir() else None
			except (OSError, ValueError):
				obj_dir = None
			git_cache[key] = obj_dir
		return git_cache[key]
	# 2026-12-25 "Eliminate TracePayloadCompactor git-dedup budget starvation under parallel xdist load": https://github.com/dmitry-ai/harness/issues/919
	# @used-by :meth:`TracePayloadCompactor.__git_head_text()`
	# @used-by :meth:`TracePayloadCompactor.__head_tree()`
	# @used-by :meth:`TracePayloadCompactor.__probe_hist_blobs()`
	@classmethod
	def __run_git(cls, repo: Path, args: tuple[str, ...], git_cache: dict[str, Any], stdin_text: str | None=None) -> tuple[int, str]:
		rem = 0.0 if git_cache.get('__timed_out__') else min(cls.GIT_CALL_TIMEOUT_S, float(git_cache.get('__deadline__', 0.0)) - time.monotonic())
		r = (-1, '')
		if 0.05 < rem:
			git_cache['__probes__'] = int(git_cache.get('__probes__', 0)) + 1
			flags = 0x08000000 if 'nt' == os.name else 0
			io_kw: dict[str, Any] = {'stdin': subprocess.DEVNULL} if None is stdin_text else {'input': stdin_text}
			try:
				# 2026-12-25 "Short-circuit loose Git blobs in TracePayloadCompactor via O(1) filesystem lookup": https://github.com/dmitry-ai/harness/issues/921
				proc = subprocess.run([cls.system_git_exe(), '--no-optional-locks', '-C', str(repo), *args], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=rem, creationflags=flags, check=False, **io_kw)
				r = (proc.returncode, proc.stdout)
			except (OSError, subprocess.TimeoutExpired):
				git_cache['__timed_out__'] = True
			except subprocess.SubprocessError:
				r = (-1, '')
		return r
	# 2026-12-25 "Short-circuit loose Git blobs in TracePayloadCompactor via O(1) filesystem lookup": https://github.com/dmitry-ai/harness/issues/921
	# @used-by :meth:`TracePayloadCompactor.system_git_exe()`
	@classmethod
	def __scan_git_on_path(cls, raw_path: str) -> str:
		names = ('git.exe', 'git.cmd', 'git.bat', 'git') if 'nt' == os.name else ('git',)
		r = 'git'
		for raw_dir in raw_path.split(os.pathsep):
			tok = raw_dir.strip().strip('"')
			if tok and os.path.isabs(tok):
				try:
					d = Path(tok).resolve()
					hit = next((str(d / nm) for nm in names if (d / nm).is_file()), '') if d.is_dir() and (not cls.__is_shim_dir(d)) else ''
				except (OSError, ValueError):
					hit = ''
				if hit:
					r = hit
					break
		return r
	# @used-by :func:`Df.Harness.lib.hook_trace_cache._to_index_entry()`
	# @used-by :meth:`test_pretool_trace_o1_journal.PretoolTraceO1JournalTests.test_02_cold_code_call_uses_shared_span_reader_append_journal_and_segment_cache()`
	# @used-by :meth:`test_pretool_trace_o1_journal.PretoolTraceO1JournalTests.test_03_trace_step_journal_compacts_at_threshold_and_recovers_truncated_tail()`
	# @used-by :meth:`test_pretool_trace_o1_journal.PretoolTraceO1JournalTests.test_07_trace_payload_compactor_resolves_worktree_commondir_loose_blobs_without_spawning_git()`
	@classmethod
	def compact_tool_calls(cls, tool_calls: Any, git_cache: dict[str, Any], prev_files: dict[str, str], repo_hint: Path | None) -> tuple[Any, bool]:
		if not isinstance(tool_calls, list):
			r, any_chg = (tool_calls, False)
		else:
			if '__deadline__' not in git_cache:
				git_cache['__deadline__'] = time.monotonic() + cls.GIT_BUDGET_S
			out, any_chg = ([], False)
			for tc in tool_calls:
				if isinstance(tc, Mapping) and tc.get('name') in ('edit_file', 'write_file') and isinstance(tc.get('args'), Mapping):
					new_args, chg = cls.__compact_tool_args(str(tc.get('name') or ''), tc['args'], git_cache, prev_files, repo_hint)
					out.append({**tc, 'args': new_args})
					any_chg = any_chg or chg
				else:
					out.append(tc)
			r = out
		return (r, any_chg)
	# 2026-12-25 "Short-circuit loose Git blobs in TracePayloadCompactor via O(1) filesystem lookup": https://github.com/dmitry-ai/harness/issues/921
	# @used-by :func:`test_pretool_trace_o1_journal._init_repo()`
	# @used-by :func:`test_sidecar_gc_and_quota_client._git()`
	# @used-by :meth:`TracePayloadCompactor.__run_git()`
	# @used-by :meth:`test_pretool_trace_o1_journal.PretoolTraceO1JournalTests.test_07_trace_payload_compactor_resolves_worktree_commondir_loose_blobs_without_spawning_git()`
	@classmethod
	def system_git_exe(cls) -> str:
		raw_path = os.environ.get('PATH', '')
		cached = cls.__GIT_EXE_CACHE
		if None is cached or cached[0] != raw_path:
			cached = (raw_path, cls.__scan_git_on_path(raw_path))
			cls.__GIT_EXE_CACHE = cached
		return cached[1]