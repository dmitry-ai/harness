# 2026-12-05 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Git.ShellSegmenter import ShellSegmenter
import re
import shlex
class ArchThrashCommandParser:
	__ABS_PATH_RE = re.compile(r'^(?:[A-Za-z]:[\\/]|/)')
	__PKG_PATH_RE = re.compile(r'([^\s`"\'<>|()]*arch-reviews[\\/]packages[\\/][A-Za-z0-9_.-]+\.json)')
	__PKG_SHA_RE = re.compile(r'package_sha256["\'`]?\s*[:=]\s*["\'`]?([0-9a-fA-F]{64})\b')
	__PY_NAMES = frozenset({'py', 'py.exe', 'python', 'python.exe', 'python3', 'python3.exe'})
	__PY_VALUE_FLAGS = frozenset({'-W', '-X'})
	__VALUE_OPTS = frozenset({'--codex-profile', '--file', '--instance', '--issue', '--kind', '--parent', '--platform', '--repo', '--response-file', '--spec-file'})
	# @used-by :meth:`ArchThrashCommandParser.__parse_prepare_args()`
	@staticmethod
	def __consume_opt(rest: list[str], idx: int) -> tuple[str, str | None, int]:
		tok = rest[idx]
		if '=' in tok:
			k, v = tok.split('=', 1)
			r: tuple[str, str | None, int] = (k, v.strip('\'"'), 1)
		elif tok in ArchThrashCommandParser.__VALUE_OPTS and idx + 1 < len(rest):
			r = (tok, rest[idx + 1], 2)
		else:
			r = (tok, None, 1)
		return r
	# @used-by :meth:`ArchThrashCommandParser.prefix_root_for_pkg_path()`
	@staticmethod
	def __index_file_for(rt: Path) -> Path | None:
		p1, p2 = (rt / '\ua616/data/arch-reviews/index.json', rt / '_/\ua616/data/arch-reviews/index.json')
		return p1 if p1.is_file() else (p2 if p2.is_file() else None)
	# @used-by :meth:`ArchThrashCommandParser.__parse_segment_prepare()`
	@staticmethod
	def __parse_prepare_args(rest: list[str], cwd: Path | None, session_id: str | None) -> dict[str, Any] | None:
		opts: dict[str, str] = {}
		files: list[str] = []
		pos: str | None = None
		i = 0
		while i < len(rest):
			tok = rest[i]
			if tok.startswith('--'):
				k, v, step = ArchThrashCommandParser.__consume_opt(rest, i)
				if '--file' == k and v:
					files.append(v)
				elif v:
					opts[k] = v
				i += step
			else:
				if None is pos:
					pos = tok
				i += 1
		proj = ArchThrashCommandParser.__resolve_opt_path(pos, cwd) or cwd
		return {'project': proj, 'parent_id': opts.get('--parent') or session_id, 'kind': opts.get('--kind'), 'issue_url': opts.get('--issue'), 'repo': ArchThrashCommandParser.__resolve_opt_path(opts.get('--repo'), cwd), 'files': files, 'response_file': ArchThrashCommandParser.__resolve_opt_path(opts.get('--response-file'), cwd), 'spec_file': ArchThrashCommandParser.__resolve_opt_path(opts.get('--spec-file'), cwd)} if None is not proj else None
	# @used-by :meth:`ArchThrashCommandParser.parse_prepare_commands()`
	@staticmethod
	def __parse_segment_prepare(toks: list[str], cwd: Path | None, session_id: str | None) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if 2 <= len(toks):
			low = [t.replace('\\', '/').lower() for t in toks]
			first = low[0].rsplit('/', 1)[-1]
			idx = 0 if 'harness.py' == first else (1 if first in ArchThrashCommandParser.__PY_NAMES else -1)
			while 0 < idx < len(toks) - 1 and toks[idx].startswith('-'):
				idx += 2 if toks[idx] in ArchThrashCommandParser.__PY_VALUE_FLAGS and idx + 1 < len(toks) - 1 else 1
			if 0 <= idx < len(low) - 1 and 'harness.py' == low[idx].rsplit('/', 1)[-1] and 'arch-prepare' == low[idx + 1]:
				r = ArchThrashCommandParser.__parse_prepare_args(toks[idx + 2:], cwd, session_id)
		return r
	# @used-by :meth:`ArchThrashCommandParser.__parse_prepare_args()`
	@staticmethod
	def __resolve_opt_path(raw: str | None, cwd: Path | None) -> Path | None:
		r: Path | None = None
		if raw and raw.strip():
			from agent_tools.shell_audit import normalize_host_path
			cand = normalize_host_path(raw.strip())
			r = cand.resolve() if cand.is_absolute() else ((cwd / cand).resolve() if None is not cwd else cand.resolve())
		return r
	# @used-by :meth:`Df.Harness.Gate.ArchThrashGate.ArchThrashGate.__check_dispatch()`
	@staticmethod
	def extract_package_refs(prompt: str) -> list[tuple[Path | None, str]]:
		out: list[tuple[Path | None, str]] = []
		seen: set[tuple[str, str]] = set()
		for m in ArchThrashCommandParser.__PKG_PATH_RE.finditer(prompt):
			raw = m.group(1)
			pref = ArchThrashCommandParser.prefix_root_for_pkg_path(raw)
			key = (str(pref or '').lower(), raw.replace('\\', '/').lower())
			if key not in seen:
				seen.add(key)
				out.append((pref, raw))
		for m_sha in ArchThrashCommandParser.__PKG_SHA_RE.finditer(prompt):
			key = ('', m_sha.group(1).lower())
			if key not in seen:
				seen.add(key)
				out.append((None, m_sha.group(1)))
		return out
	# @used-by :meth:`Df.Harness.Gate.ArchThrashGate.ArchThrashGate.__check_command()`
	@staticmethod
	def parse_prepare_commands(cmd: str, cwd: Path | None, session_id: str | None) -> list[dict[str, Any]]:
		out: list[dict[str, Any]] = []
		for seg in ShellSegmenter(cmd).split():
			if 'arch-prepare' not in seg.lower():
				continue
			try:
				toks = [t.strip('\'"') for t in shlex.split(seg, posix=False)]
			except ValueError:
				toks = []
			parsed = ArchThrashCommandParser.__parse_segment_prepare(toks, cwd, session_id)
			if None is not parsed:
				out.append(parsed)
		return out
	# @used-by :meth:`ArchThrashCommandParser.extract_package_refs()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_r3_f3_v2_nested_prefix_root_and_write_index_context()`
	@staticmethod
	def prefix_root_for_pkg_path(raw: str) -> Path | None:
		r: Path | None = None
		if ArchThrashCommandParser.__ABS_PATH_RE.search(raw):
			from agent_tools.shell_audit import normalize_host_path
			p = normalize_host_path(raw).resolve()
			for anc in p.parents[2:6]:
				if '_' != anc.name and None is not ArchThrashCommandParser.__index_file_for(anc):
					r = anc
					break
			if None is r and 4 < len(p.parents):
				r = p.parents[5] if 5 < len(p.parents) and '_' == p.parents[4].name else p.parents[4]
		return r
