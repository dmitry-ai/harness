# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Core.Git.SystemGitResolver import SystemGitResolver
import os
import re
import subprocess
# 2027-01-01
# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
# https://github.com/dmitry-ai/harness/issues/1623
class GitLineAttribution:
	DEFAULT_RUNNER = staticmethod(subprocess.run)
	__BLAME_HDR_RE = re.compile(r'^([0-9a-f]{40}) \d+ (\d+)(?: \d+)?$')
	__HUNK_RE = re.compile(r'^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@')
	__NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
	# 2027-01-01
	# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
	# https://github.com/dmitry-ai/harness/issues/1623
	# @used-by :meth:`GitLineAttribution.__collect_files()`
	@classmethod
	def __blame_diff_files(cls, root: Path, until: str, diff_map: Mapping[str, list[tuple[int, int]]], ctx: tuple[set[str], Callable[..., Any]]) -> tuple[list[dict[str, Any]], int, str | None]:
		post, run_fn = ctx
		rows: list[dict[str, Any]] = []
		err: str | None = None
		for rel in sorted(diff_map):
			b_cp = cls.__git(root, ('blame', '--line-porcelain', until, '--', rel), run_fn)
			if 0 != int(getattr(b_cp, 'returncode', 1)):
				err = cls.__err_msg(b_cp, f'git blame failed for {rel}')
				break
			rows.append(cls.__build_file_entry(rel, diff_map[rel], str(getattr(b_cp, 'stdout', '') or ''), post))
		return (rows, len(post), err)
	# 2027-01-01
	# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
	# https://github.com/dmitry-ai/harness/issues/1623
	# @used-by :meth:`GitLineAttribution.__blame_diff_files()`
	@classmethod
	def __build_file_entry(cls, rel: str, diff_ranges: Sequence[tuple[int, int]], blame_text: str, post_commits: set[str]) -> dict[str, Any]:
		line_shas, meta = cls.__parse_blame_porcelain(blame_text)
		diff_set = {ln for start, end in diff_ranges for ln in range(start, end + 1)}
		post_lines = {ln for ln, sha in line_shas.items() if sha in post_commits}
		attr_lines = sorted(diff_set & post_lines)
		counts: dict[str, int] = {}
		for ln in attr_lines:
			sha = line_shas[ln]
			counts[sha] = counts.get(sha, 0) + 1
		commits = [{'author': meta.get(s, {}).get('author', ''), 'lines': counts[s], 'sha': s[:12], 'summary': meta.get(s, {}).get('summary', '')} for s in sorted(counts)]
		total = len(line_shas)
		return {'attributed_line_count': len(attr_lines), 'attributed_lines': attr_lines, 'attributed_ranges': cls.__collapse_ranges(attr_lines), 'commits': commits, 'diff_ranges': [[a, b] for a, b in diff_ranges], 'legacy_line_count': total - len(attr_lines), 'path': rel, 'total_lines': total}
	# 2027-01-01
	# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
	# https://github.com/dmitry-ai/harness/issues/1623
	# @used-by :meth:`GitLineAttribution.__build_file_entry()`
	@staticmethod
	def __collapse_ranges(lines: Sequence[int]) -> list[list[int]]:
		out: list[list[int]] = []
		for ln in lines:
			if out and ln == out[-1][1] + 1:
				out[-1][1] = ln
			else:
				out.append([ln, ln])
		return out
	# 2027-01-01
	# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
	# https://github.com/dmitry-ai/harness/issues/1623
	# @used-by :meth:`GitLineAttribution.analyze()`
	@classmethod
	def __collect_files(cls, root: Path, ref_pair: tuple[str, str], files: tuple[str, ...], run_fn: Callable[..., Any]) -> tuple[list[dict[str, Any]], int, str | None]:
		since, until = ref_pair
		rev_cp = cls.__git(root, ('rev-list', f'{since}..{until}'), run_fn)
		if 0 != int(getattr(rev_cp, 'returncode', 1)):
			r: tuple[list[dict[str, Any]], int, str | None] = ([], 0, cls.__err_msg(rev_cp, f'git rev-list {since}..{until} failed'))
		else:
			post = {ln.strip() for ln in str(getattr(rev_cp, 'stdout', '') or '').splitlines() if 40 == len(ln.strip())}
			diff_args = ['-c', 'core.quotepath=false', 'diff', '-U0', '--no-renames', '--no-ext-diff', '--src-prefix=a/', '--dst-prefix=b/', '--ignore-submodules=all', f'{since}..{until}']
			if files:
				diff_args.extend(['--', *files])
			diff_cp = cls.__git(root, tuple(diff_args), run_fn)
			if 0 != int(getattr(diff_cp, 'returncode', 1)):
				r = ([], len(post), cls.__err_msg(diff_cp, f'git diff -U0 {since}..{until} failed'))
			else:
				r = cls.__blame_diff_files(root, until, cls.__parse_diff_ranges(str(getattr(diff_cp, 'stdout', '') or '')), (post, run_fn))
		return r
	# 2027-01-01
	# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
	# https://github.com/dmitry-ai/harness/issues/1623
	# @used-by :meth:`GitLineAttribution.__blame_diff_files()`
	# @used-by :meth:`GitLineAttribution.__collect_files()`
	@staticmethod
	def __err_msg(cp: Any, fallback: str) -> str:
		detail = str(getattr(cp, 'stderr', '') or getattr(cp, 'stdout', '') or '').strip()
		return detail if detail else fallback
	# 2027-01-01
	# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
	# https://github.com/dmitry-ai/harness/issues/1623
	# @used-by :meth:`GitLineAttribution.__blame_diff_files()`
	# @used-by :meth:`GitLineAttribution.__collect_files()`
	@classmethod
	def __git(cls, root: Path, args: Sequence[str], run_fn: Callable[..., Any]) -> Any:
		git_bin = SystemGitResolver.resolve() or 'git'
		cmd = [git_bin, '--no-optional-locks', '-C', str(root), *args]
		return run_fn(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', env={**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}, check=False, timeout=60, creationflags=cls.__NO_WINDOW)
	# 2027-01-01
	# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
	# https://github.com/dmitry-ai/harness/issues/1623
	# @used-by :meth:`GitLineAttribution.analyze()`
	@staticmethod
	def __invalid_ref_error(since: str, until: str) -> str | None:
		if (not since) or since.startswith('-'):
			r: str | None = f'Invalid --since ref: {since!r}'
		elif (not until) or until.startswith('-'):
			r = f'Invalid --until ref: {until!r}'
		else:
			r = None
		return r
	# 2027-01-01
	# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
	# https://github.com/dmitry-ai/harness/issues/1623
	# @used-by :meth:`GitLineAttribution.__build_file_entry()`
	@classmethod
	def __parse_blame_porcelain(cls, text: str) -> tuple[dict[int, str], dict[str, dict[str, str]]]:
		line_shas: dict[int, str] = {}
		meta: dict[str, dict[str, str]] = {}
		cur_sha = ''
		for raw in text.splitlines():
			if raw.startswith('\t'):
				cur_sha = ''
			elif None is not (m := cls.__BLAME_HDR_RE.match(raw)):
				cur_sha = m.group(1)
				line_shas[int(m.group(2))] = cur_sha
				meta.setdefault(cur_sha, {})
			elif cur_sha and raw.startswith('author '):
				meta[cur_sha]['author'] = raw[7:].strip()
			elif cur_sha and raw.startswith('summary '):
				meta[cur_sha]['summary'] = raw[8:].strip()
		return (line_shas, meta)
	# 2027-01-01
	# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
	# https://github.com/dmitry-ai/harness/issues/1623
	# @used-by :meth:`GitLineAttribution.__collect_files()`
	@classmethod
	def __parse_diff_ranges(cls, text: str) -> dict[str, list[tuple[int, int]]]:
		out: dict[str, list[tuple[int, int]]] = {}
		cur, in_hdr = (None, False)
		for raw in text.splitlines():
			if raw.startswith('diff --git '):
				cur, in_hdr = (None, True)
			elif in_hdr and raw.startswith('+++ '):
				target = raw[4:].strip()
				cur, in_hdr = (None if '/dev/null' == target else target.removeprefix('b/'), False)
				if None is not cur:
					out.setdefault(cur, [])
			elif None is not cur and None is not (rng := cls.__parse_hunk_range(raw)):
				in_hdr = False
				out[cur].append(rng)
		return {k: v for k, v in out.items() if v}
	# 2027-01-01
	# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
	# https://github.com/dmitry-ai/harness/issues/1623
	# @used-by :meth:`GitLineAttribution.__parse_diff_ranges()`
	@classmethod
	def __parse_hunk_range(cls, raw: str) -> tuple[int, int] | None:
		m = cls.__HUNK_RE.match(raw) if raw.startswith('@@ ') else None
		if None is m:
			r: tuple[int, int] | None = None
		else:
			start, cnt = (int(m.group(1)), 1 if None is m.group(2) else int(m.group(2)))
			r = (start, start + cnt - 1) if 0 < cnt else None
		return r
	# 2027-01-01
	# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
	# https://github.com/dmitry-ai/harness/issues/1623
	# @used-by :meth:`GitLineAttribution.exec_cli()`
	# @used-by tests/241–260/249.py::T249::t1
	# @used-by tests/241–260/249.py::T249::t2
	# @used-by tests/241–260/249.py::T249::t3
	# @used-by tests/241–260/249.py::T249::t5
	@classmethod
	def analyze(cls, repo: Path | str, since: str, *, opts: Mapping[str, Any] | None=None, runner_fn: Callable[..., Any] | None=None) -> dict[str, Any]:
		root, cfg = (Path(repo).resolve(), opts or {})
		s_ref, u_ref = (str(since or '').strip(), str(cfg.get('until') or 'HEAD').strip())
		files = tuple((str(f).replace('\\', '/') for f in (cfg.get('files') or ()) if str(f).strip()))
		bad_ref = cls.__invalid_ref_error(s_ref, u_ref)
		if None is not bad_ref or (not root.is_dir()):
			err_s = bad_ref if None is not bad_ref else f'Repository directory does not exist: {repo}'
			r: dict[str, Any] = {'error': err_s, 'file_count': 0, 'files': [], 'post_commit_count': 0, 'repo': root.as_posix(), 'since': s_ref, 'total_attributed_lines': 0, 'total_legacy_lines': 0, 'until': u_ref, 'valid': False}
		else:
			rows, post_n, err = cls.__collect_files(root, (s_ref, u_ref), files, cls.DEFAULT_RUNNER if None is runner_fn else runner_fn)
			r = {'error': err, 'file_count': 0, 'files': [], 'post_commit_count': post_n, 'repo': root.as_posix(), 'since': s_ref, 'total_attributed_lines': 0, 'total_legacy_lines': 0, 'until': u_ref, 'valid': False} if None is not err else {'file_count': len(rows), 'files': rows, 'post_commit_count': post_n, 'repo': root.as_posix(), 'since': s_ref, 'total_attributed_lines': sum((f['attributed_line_count'] for f in rows)), 'total_legacy_lines': sum((f['legacy_line_count'] for f in rows)), 'until': u_ref, 'valid': True}
		return r
	# 2027-01-01
	# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
	# https://github.com/dmitry-ai/harness/issues/1623
	# @used-by :meth:`GitLineAttribution.register_commands()`
	# @used-by tests/241–260/249.py::T249::t4
	@classmethod
	def exec_cli(cls, args: Any) -> dict[str, Any]:
		opts = {'files': tuple(getattr(args, 'file', ()) or ()), 'until': str(getattr(args, 'until', 'HEAD') or 'HEAD')}
		return cls.analyze(getattr(args, 'repo', Path('.')), str(getattr(args, 'since', '') or ''), opts=opts)
	# 2027-01-01
	# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
	# https://github.com/dmitry-ai/harness/issues/1623
	# @used-by :meth:`GitLineAttribution.register_commands()`
	# @used-by tests/241–260/249.py::T249::t4
	@classmethod
	def format_result(cls, res: Mapping[str, Any], args: Any) -> str | None:
		if 'json' == getattr(args, 'format', 'json'):
			r: str | None = None
		elif not res.get('valid'):
			r = f"git-blame-scope: FAIL ({res.get('error') or 'unknown error'})\n"
		else:
			lines = [f"git-blame-scope: {res.get('since')}..{res.get('until')} ({res.get('file_count', 0)} files, attributed={res.get('total_attributed_lines', 0)}, legacy={res.get('total_legacy_lines', 0)})"]
			for row in res.get('files') or ():
				rng = ', '.join((f'{a}-{b}' if a != b else str(a) for a, b in row.get('attributed_ranges') or ())) or 'none'
				lines.append(f"  {row['path']}: lines=[{rng}] attributed={row['attributed_line_count']} legacy={row['legacy_line_count']}")
			r = '\n'.join(lines) + '\n'
		return r
	# 2027-01-01
	# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
	# https://github.com/dmitry-ai/harness/issues/1623
	# @used-by :func:`Df.Harness.lib.cli_registry_defs._register_tool_group()`
	@classmethod
	def register_commands(cls, register_fn: Callable) -> None:
		specs = (('repo', {'type': Path, 'help': 'Git repository root to inspect'}), ('--since', {'required': True, 'help': 'Baseline Git ref or tag (exclusive)'}), ('--until', {'default': 'HEAD', 'help': 'Upper Git ref (inclusive; default: HEAD)'}), ('--file', {'action': 'append', 'default': [], 'help': 'Optional repository-relative file filter (repeatable)'}), ('--format', {'choices': ('json', 'text'), 'default': 'json', 'help': 'Output format (default: json)'}))
		register_fn('git-blame-scope', 'Intersect git diff -U0 hunks with git blame --line-porcelain to report exact post-baseline changed line ranges per file', specs, cls.exec_cli, exit_code_fn=lambda res: 0 if res.get('valid') else 2, text_fn=cls.format_result)