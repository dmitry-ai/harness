# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Memoize immutable commit-addressed Git reads in ImmutableGitReadCache": https://github.com/dmitry-ai/harness/issues/908
from __future__ import annotations
from collections import OrderedDict
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from Df.Core.Git.SystemGitResolver import SystemGitResolver
import hashlib
import os
import re
import subprocess
import threading
class ImmutableGitReadCache:
	MAX_ENTRIES = 512
	_DECORATE_FMT_RE = re.compile(r'%(?:[dDS]|\((?:decorate|describe)\b)')
	_HEX40_RE = re.compile(r'^[0-9a-f]{40}$')
	_KNOWN_ANCESTORS: OrderedDict[tuple[str, str], set[str]] = OrderedDict()
	_LOCK = threading.Lock()
	_LRU: OrderedDict[tuple[Any, ...], str | None] = OrderedDict()
	_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
	_ORIG_RUN = subprocess.run
	# @used-by :meth:`ImmutableGitReadCache.__extract_verified_ancestors()`
	@classmethod
	def __ancestors_from_rs_records(cls, value: str) -> set[str]:
		r: set[str] = set()
		for seg in value.split('\x1e')[1:]:
			if 40 < len(seg) and '\x1f' == seg[40] and cls._HEX40_RE.match(seg[:40]):
				r.add(seg[:40])
		return r
	# @used-by :meth:`ImmutableGitReadCache.read_text()`
	@classmethod
	def __cache_get(cls, key: tuple[Any, ...]) -> tuple[bool, str | None]:
		with cls._LOCK:
			hit = key in cls._LRU
			val = cls._LRU.get(key)
			if hit:
				cls._LRU.move_to_end(key)
		return (hit, val)
	# @used-by :meth:`ImmutableGitReadCache.__store_miss()`
	@classmethod
	def __cache_put(cls, key: tuple[Any, ...], value: str | None, anc_scope: tuple[str, str] | None=None, found: set[str] | None=None) -> None:
		with cls._LOCK:
			cls._LRU[key] = value
			cls._LRU.move_to_end(key)
			while cls.MAX_ENTRIES < len(cls._LRU):
				cls._LRU.popitem(last=False)
			if found and None is not anc_scope:
				bucket = cls._KNOWN_ANCESTORS.setdefault(anc_scope, set())
				bucket.update(found)
				cls._KNOWN_ANCESTORS.move_to_end(anc_scope)
				while cls.MAX_ENTRIES < len(cls._KNOWN_ANCESTORS):
					cls._KNOWN_ANCESTORS.popitem(last=False)
	# @used-by :meth:`ImmutableGitReadCache.read_text()`
	@classmethod
	def __classify_key(cls, ctx: tuple[Path, str, str], args: tuple[str, ...]) -> tuple[tuple[Any, ...] | None, tuple[str, str] | None, str, bool]:
		common_dir, head_oid, shallow_sig = ctx
		fmt = cls.__extract_log_format(args)
		if None is not fmt:
			r: tuple[tuple[Any, ...] | None, tuple[str, str] | None, str, bool] = ((head_oid, shallow_sig, 'log', args), (head_oid, shallow_sig), fmt, False)
		elif 2 == len(args) and 'show' == args[0]:
			s_key, allow_neg = cls.__classify_show_key(common_dir, head_oid, shallow_sig, args[1])
			r = (s_key, None, '', allow_neg)
		else:
			r = (None, None, '', False)
		return r
	# @used-by :meth:`ImmutableGitReadCache.__classify_key()`
	@classmethod
	def __classify_show_key(cls, common_dir: Path, head_oid: str, shallow_sig: str, spec: str) -> tuple[tuple[Any, ...] | None, bool]:
		r: tuple[tuple[Any, ...] | None, bool] = (None, False)
		rev, sep, rel = spec.partition(':')
		if sep and rel and (not spec.startswith('-')):
			if rev in ('HEAD', 'HEAD^'):
				r = ((head_oid, shallow_sig, 'show', f'{head_oid}{rev[4:]}:{rel}'), True)
			elif cls.__is_hex_commit_rev(rev):
				base_sha = rev[:-1] if rev.endswith('^') else rev
				with cls._LOCK:
					known = base_sha == head_oid or base_sha in cls._KNOWN_ANCESTORS.get((head_oid, shallow_sig), ())
				norm = f'{rev}:{rel}'
				r = ((head_oid, shallow_sig, 'show', norm), True) if known else ((str(common_dir), head_oid, shallow_sig, 'show', norm), False)
		return r
	# @used-by :meth:`ImmutableGitReadCache.read_text()`
	@staticmethod
	def __exec_git(repo: str | Path, args: tuple[str, ...], timeout: int) -> tuple[int, str | None]:
		env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}
		git_bin = SystemGitResolver.resolve() or 'git'
		proc = subprocess.run([git_bin, '--no-optional-locks', '-C', str(Path(repo)), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', env=env, timeout=timeout, check=False, creationflags=ImmutableGitReadCache._NO_WINDOW)
		out = proc.stdout.decode('utf-8', errors='replace') if isinstance(proc.stdout, (bytes, bytearray)) else proc.stdout
		return (proc.returncode, out if 0 == proc.returncode else None)
	# @used-by :meth:`ImmutableGitReadCache.__classify_key()`
	@classmethod
	def __extract_log_format(cls, args: tuple[str, ...]) -> str | None:
		bounds = cls.__log_bounds(args)
		r: str | None = None
		if None is not bounds:
			idx, end = bounds
			fmt: str | None = ''
			while idx < end and None is not fmt:
				idx, fmt = cls.__step_log_token(args, idx, end, fmt)
			r = fmt or None
		return r
	# @used-by :meth:`ImmutableGitReadCache.__store_miss()`
	@classmethod
	def __extract_verified_ancestors(cls, args: tuple[str, ...], fmt: str, value: str | None) -> set[str]:
		txt = value or ''
		if not txt:
			r: set[str] = set()
		elif fmt.startswith('%x1e%H%x1f'):
			r = cls.__ancestors_from_rs_records(txt)
		elif '%H' == fmt and (not {'--name-only', '--name-status'}.intersection(args)):
			r = set(filter(cls._HEX40_RE.match, map(str.strip, txt.splitlines())))
		elif fmt.startswith(('%H%x00', '%H%x1f', '%H ')) and cls.__is_single_commit_log(args):
			r = set(filter(cls._HEX40_RE.match, (txt[:40],)))
		else:
			r = set()
		return r
	# @used-by :meth:`ImmutableGitReadCache.resolve_head_context()`
	@staticmethod
	def __has_history_overrides(common_dir: Path, git_dir: Path) -> bool:
		r = (common_dir / 'info' / 'grafts').is_file() or (git_dir / 'info' / 'grafts').is_file()
		if not r:
			rep = common_dir / 'refs' / 'replace'
			r = rep.is_dir() and any((p.is_file() for p in rep.rglob('*')))
		if (not r) and (common_dir / 'packed-refs').is_file():
			try:
				r = 'refs/replace/' in (common_dir / 'packed-refs').read_text(encoding='utf-8', errors='replace')
			except OSError:
				r = True
		return r
	# @used-by :meth:`ImmutableGitReadCache.__step_log_token()`
	@staticmethod
	def __is_head_log_token(tok: str) -> bool:
		if tok in ('--fixed-strings', '--name-only', '--name-status', '--no-decorate', 'HEAD'):
			r = True
		elif (tok.startswith('-n') and tok[2:].isdigit()) or (tok.startswith('--max-count=') and tok[12:].isdigit()) or tok.startswith('--grep='):
			r = True
		else:
			r = False
		return r
	# @used-by :meth:`ImmutableGitReadCache.__classify_show_key()`
	@classmethod
	def __is_hex_commit_rev(cls, rev: str) -> bool:
		base = rev[:-1] if rev.endswith('^') else rev
		return bool(cls._HEX40_RE.match(base))
	# @used-by :meth:`ImmutableGitReadCache.__extract_verified_ancestors()`
	@staticmethod
	def __is_single_commit_log(args: tuple[str, ...]) -> bool:
		bounds = ImmutableGitReadCache.__log_bounds(args)
		toks = args[bounds[0]:bounds[1]] if None is not bounds else ()
		has_flag = '-n1' in toks or '--max-count=1' in toks
		has_pair = any((('-n', '1') == toks[i:i + 2] for i in range(len(toks))))
		return has_flag or has_pair
	# @used-by :meth:`ImmutableGitReadCache.__store_miss()`
	@staticmethod
	def __is_tree_show_output(args: tuple[str, ...], out: str | None) -> bool:
		return 2 == len(args) and 'show' == args[0] and isinstance(out, str) and out.startswith(f'tree {args[1]}\n\n')
	# @used-by :meth:`ImmutableGitReadCache.__extract_log_format()`
	# @used-by :meth:`ImmutableGitReadCache.__is_single_commit_log()`
	@staticmethod
	def __log_bounds(args: tuple[str, ...]) -> tuple[int, int] | None:
		start = 2 if ('-c', 'core.quotepath=false') == args[:2] else 0
		r: tuple[int, int] | None = None
		if start < len(args) and 'log' == args[start]:
			end = args.index('--', start + 1) if '--' in args[start + 1:] else len(args)
			r = (start + 1, end)
		return r
	# @used-by :meth:`ImmutableGitReadCache.__step_log_token()`
	@classmethod
	def __parse_custom_format(cls, tok: str) -> str | None:
		raw = tok.split('=', 1)[1]
		tpl = raw[8:] if raw.startswith('tformat:') else (raw[7:] if raw.startswith('format:') else raw)
		return tpl if '%' in tpl and (not cls._DECORATE_FMT_RE.search(tpl)) else None
	# @used-by :meth:`ImmutableGitReadCache.resolve_head_context()`
	@staticmethod
	def __shallow_signature(common_dir: Path, git_dir: Path) -> str | None:
		paths = (common_dir / 'shallow',) if common_dir == git_dir else (common_dir / 'shallow', git_dir / 'shallow')
		present = [p for p in paths if p.is_file()]
		r: str | None = ''
		if present:
			try:
				h = hashlib.sha256()
				for idx, p in enumerate(present):
					lines = sorted((ln.strip() for ln in p.read_text(encoding='utf-8', errors='replace').splitlines() if ln.strip()))
					h.update((f'{idx}:' + '|'.join(lines) + '\n').encode('utf-8'))
				r = h.hexdigest()
			except OSError:
				r = None
		return r
	# @used-by :meth:`ImmutableGitReadCache.__extract_log_format()`
	@classmethod
	def __step_log_token(cls, args: tuple[str, ...], idx: int, end: int, fmt: str) -> tuple[int, str | None]:
		tok = args[idx]
		if '-n' == tok and idx + 1 < end and args[idx + 1].isdigit():
			r: tuple[int, str | None] = (idx + 2, fmt)
		elif tok.startswith(('--format=', '--pretty=')):
			r = (idx + 1, cls.__parse_custom_format(tok))
		elif cls.__is_head_log_token(tok):
			r = (idx + 1, fmt)
		else:
			r = (end, None)
		return r
	# @used-by :meth:`ImmutableGitReadCache.read_text()`
	@classmethod
	def __store_miss(cls, tup: tuple[str, ...], meta: tuple[tuple[Any, ...] | None, tuple[str, str] | None, str, bool], code: int, out: str | None) -> None:
		key, anc_scope, fmt, allow_neg = meta
		if None is not key:
			if 0 == code and (not cls.__is_tree_show_output(tup, out)):
				cls.__cache_put(key, out, anc_scope, cls.__extract_verified_ancestors(tup, fmt, out))
			elif allow_neg and 128 == code:
				cls.__cache_put(key, None)
	# @used-by unused
	@classmethod
	def clear(cls) -> None:
		with cls._LOCK:
			cls._LRU.clear()
			cls._KNOWN_ANCESTORS.clear()
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__diff_base_ref()`
	# @used-by :meth:`Df.Harness.Arch.ReviewContextEnricher.ReviewContextEnricher.__has_diverged_main()`
	# @used-by :meth:`Df.Harness.Completion.AnswerCheckReceipt.AnswerCheckReceipt.__repos_head_sig()`
	# @used-by :meth:`Df.Harness.Gate.RepoOwnershipSpecification.RepoOwnershipSpecification.__is_commitless_tagged_release()`
	# @used-by :meth:`Df.Harness.Gate.XrefChecker.XrefChecker.has_worktree_xref_diff()`
	# @used-by :meth:`Df.Harness.Git.StagedGateReceiptCache.StagedGateReceiptCache.compute_fingerprint()`
	# @used-by :meth:`Df.Harness.Issue.ReadCache.ReadCache.__read_head_oid()`
	# @used-by :meth:`ImmutableGitReadCache.resolve_head_context()`
	@classmethod
	def read_head_oid(cls, repo: str | Path) -> str:
		gdir = cls.resolve_git_dir(Path(repo).resolve())
		r = ''
		if None is not gdir and (gdir / 'HEAD').is_file():
			try:
				head_txt = (gdir / 'HEAD').read_text(encoding='utf-8', errors='replace').strip()
			except OSError:
				head_txt = ''
			if not head_txt.startswith('ref:'):
				r = head_txt
			else:
				ref_name = head_txt.split(':', 1)[1].strip()
				r = cls.read_ref_oid(gdir, cls.resolve_common_dir(gdir), ref_name) or head_txt
		return r
	# @used-by :meth:`Df.Harness.Issue.ReadCache.ReadCache.__read_packed_ref()`
	# @used-by :meth:`ImmutableGitReadCache.read_ref_oid()`
	@staticmethod
	def read_packed_ref(gdir: Path, ref_name: str) -> str:
		r = ''
		packed = gdir / 'packed-refs'
		if packed.is_file():
			try:
				for line in packed.read_text(encoding='utf-8', errors='replace').splitlines():
					if line and (not line.startswith(('#', '^'))) and line.endswith(' ' + ref_name):
						r = line.split(' ', 1)[0].strip()
						break
			except OSError:
				r = ''
		return r
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__diff_base_ref()`
	# @used-by :meth:`Df.Harness.Arch.ReviewContextEnricher.ReviewContextEnricher.__has_diverged_main()`
	# @used-by :meth:`Df.Harness.Gate.XrefChecker.XrefChecker.has_worktree_xref_diff()`
	# @used-by :meth:`Df.Harness.Issue.ReadCache.ReadCache.__read_ref_oid()`
	# @used-by :meth:`ImmutableGitReadCache.read_head_oid()`
	@classmethod
	def read_ref_oid(cls, gdir: Path, common_dir: Path, ref_name: str) -> str:
		r = ''
		for base in (gdir, common_dir) if common_dir != gdir else (gdir,):
			ref_file = base / ref_name
			if ref_file.is_file():
				try:
					r = ref_file.read_text(encoding='utf-8', errors='replace').strip()
				except OSError:
					r = ''
				if r:
					break
		if not r:
			r = cls.read_packed_ref(common_dir, ref_name) or (cls.read_packed_ref(gdir, ref_name) if common_dir != gdir else '')
		return r
	# @used-by :func:`Df.Core.lib.git.df_git_read_text()`
	# @used-by :meth:`Df.Harness.Issue.ReadCache.ReadCache.__load_log()`
	# @used-by :meth:`Df.Harness.Issue.ReadCache.ReadCache.tags_for_commit()`
	@classmethod
	def read_text(cls, repo: str | Path, args: Sequence[str], *, timeout: int=30) -> str | None:
		tup = tuple(map(str, args))
		ctx = cls.resolve_head_context(repo) if cls._ORIG_RUN is subprocess.run else None
		meta = cls.__classify_key(ctx, tup) if None is not ctx else (None, None, '', False)
		hit, cached = cls.__cache_get(meta[0]) if None is not meta[0] else (False, None)
		if hit:
			r = cached
		else:
			code, r = cls.__exec_git(repo, tup, timeout)
			cls.__store_miss(tup, meta, code, r)
		return r
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__diff_base_ref()`
	# @used-by :meth:`Df.Harness.Arch.ReviewContextEnricher.ReviewContextEnricher.__has_diverged_main()`
	# @used-by :meth:`Df.Harness.Gate.XrefChecker.XrefChecker.has_worktree_xref_diff()`
	# @used-by :meth:`Df.Harness.Git.LocalTagRefReader.LocalTagRefReader.resolve_tag_oid()`
	# @used-by :meth:`Df.Harness.Issue.ReadCache.ReadCache.__read_ref_oid()`
	# @used-by :meth:`ImmutableGitReadCache.read_head_oid()`
	# @used-by :meth:`ImmutableGitReadCache.resolve_head_context()`
	@staticmethod
	def resolve_common_dir(gdir: Path) -> Path:
		cfile = gdir / 'commondir'
		r = gdir
		if cfile.is_file():
			try:
				rel = cfile.read_text(encoding='utf-8', errors='replace').strip()
				if rel:
					cand = Path(rel)
					r = cand.resolve() if cand.is_absolute() else (gdir / cand).resolve()
			except OSError:
				r = gdir
		return r
	# @used-by :meth:`Df.Core.Git.GitBatchBlobReader.GitBatchBlobReader.__git_index_sig()`
	# @used-by :meth:`Df.Harness.Arch.DesignProxyEvaluator.DesignProxyEvaluator.conflict_head_imports()`
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__diff_base_ref()`
	# @used-by :meth:`Df.Harness.Arch.ReviewContextEnricher.ReviewContextEnricher.__has_diverged_main()`
	# @used-by :meth:`Df.Harness.Gate.XrefChecker.XrefChecker.has_worktree_xref_diff()`
	# @used-by :meth:`Df.Harness.Git.LocalTagRefReader.LocalTagRefReader.__resolve_any_git_dir()`
	# @used-by :meth:`Df.Harness.Issue.ReadCache.ReadCache.__resolve_git_dir()`
	# @used-by :meth:`ImmutableGitReadCache.read_head_oid()`
	# @used-by :meth:`ImmutableGitReadCache.resolve_head_context()`
	@staticmethod
	def resolve_git_dir(repo: Path) -> Path | None:
		dot = repo / '.git'
		r: Path | None = None
		if dot.is_dir():
			r = dot
		elif dot.is_file():
			try:
				txt = dot.read_text(encoding='utf-8', errors='replace').strip()
				if txt.lower().startswith('gitdir:'):
					cand = Path(txt.split(':', 1)[1].strip())
					r = cand.resolve() if cand.is_absolute() else (repo / cand).resolve()
			except OSError:
				r = None
		return r
	# @used-by :meth:`Df.Core.Git.GitBatchBlobReader.GitBatchBlobReader.__git_head_sha()`
	# @used-by :meth:`ImmutableGitReadCache.read_text()`
	@classmethod
	def resolve_head_context(cls, repo: str | Path) -> tuple[Path, str, str] | None:
		resolved = Path(repo).resolve()
		gdir = cls.resolve_git_dir(resolved)
		r: tuple[Path, str, str] | None = None
		if None is not gdir:
			cdir = cls.resolve_common_dir(gdir)
			oid = cls.read_head_oid(resolved)
			shallow_sig = cls.__shallow_signature(cdir, gdir)
			if None is not shallow_sig and cls._HEX40_RE.match(oid) and (not cls.__has_history_overrides(cdir, gdir)):
				r = (cdir, oid, shallow_sig)
		return r