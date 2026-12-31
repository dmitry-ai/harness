# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Iterator, Sequence
from functools import lru_cache
from itertools import takewhile
from pathlib import Path
from Df.Harness.Command.AnchorSpan import AnchorSpan
from Df.Harness.Command.ParsedInvocation import ParsedInvocation
from Df.Harness.Command.ShellLexer import ShellLexer
from Df.Harness.Command.ShellToken import ShellToken
from agent_tools.shell_audit import normalize_host_path
import re
# 2026-12-27
# "Track virtual working directories across shell write-target analysis":
# https://github.com/dmitry-ai/harness/issues/1099
class ShellCwdTracker:
	__CD_EXES = frozenset({'cd', 'chdir', 'set-location', 'sl'})
	__CD_PATH_FLAGS = frozenset({'-literalpath', '-path'})
	__CD_VAL_FLAGS = frozenset({'-ea', '-erroraction', '-errorvariable', '-ev', '-infa', '-informationaction', '-informationvariable', '-iv', '-ob', '-outbuffer', '-outvariable', '-ov', '-pipelinevariable', '-pv', '-wa', '-warningaction', '-warningvariable', '-wv'})
	__CHAIN_KEEP_OPS = frozenset({'&&', '|', '|&'})
	__DIR_EXES = __CD_EXES | frozenset({'pop-location', 'popd', 'push-location', 'pushd'})
	__POP_SAFE_FLAGS = frozenset({'-debug', '-passthru', '-usetransaction', '-verbose'})
	__POSIX_CLOSE_KWS = frozenset({'done', 'esac', 'fi'})
	__POSIX_OPEN_KWS = frozenset({'case', 'for', 'if', 'until', 'while'})
	__POSIX_FLOW_KWS = __POSIX_OPEN_KWS | __POSIX_CLOSE_KWS | frozenset({'!', 'do', 'elif', 'else', 'then', 'time'})
	__PS_ACT_FLAGS = frozenset({'-ea', '-erroraction', '-infa', '-informationaction', '-wa', '-warningaction'})
	__PS_ACT_VALS = frozenset({'break', 'continue', 'ignore', 'inquire', 'silentlycontinue', 'stop', 'suspend'})
	__PS_ONLY_DIR_EXES = frozenset({'push-location', 'set-location', 'sl'})
	__SEG_PREFIX_KWS = frozenset({'!', '.', 'builtin', 'case', 'command', 'do', 'elif', 'else', 'env', 'exec', 'for', 'if', 'in', 'nohup', 'then', 'time', 'until', 'while'})
	__SEP_OPS = frozenset({'\n', '&&', ';', '|', '|&', '||'})
	__TAINT_OPS = frozenset({'&', '|', '|&', '||'})
	__UNRESOLVED_VAR_RE = re.compile(r'\$(?:env:[A-Za-z_][A-Za-z0-9_]*|[A-Za-z_][A-Za-z0-9_]*|\{[^}]+\})|%[A-Za-z_][A-Za-z0-9_]*%', re.IGNORECASE)
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.concrete_targets_for_invocation()`
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.unresolved_targets_for_invocation()`
	# @used-by :meth:`ShellCwdTracker.iter_command_invocations()`
	def __init__(self, initial_cwd: Path | None=None) -> None:
		base = Path(initial_cwd).resolve() if None is not initial_cwd else Path.cwd().resolve()
		self.__initial_cwd: Path = base
		self.__cwd: Path | None = base
		self.__stack: list[Path | None] = []
		self.__chain_cond_cd: bool = False
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellCwdTracker.advance()`
	def __advance_cd(self, exe: str, arg_toks: tuple[ShellToken, ...]) -> None:
		mode, tok, lit = self.__extract_cd_target(exe, arg_toks)
		if 'target' == mode and None is not tok:
			self.__apply_target(tok, lit)
		else:
			self.__cwd = self.__taint() if 'taint' == mode else None
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellCwdTracker.advance()`
	def __advance_push(self, exe: str, arg_toks: tuple[ShellToken, ...]) -> None:
		mode, tok, lit = self.__extract_cd_target(exe, arg_toks)
		prev = self.__cwd
		if 'none' == mode and 'push-location' == exe:
			self.__stack.append(prev)
		elif 'target' == mode and None is not tok and (lit or (not tok.value.startswith('+'))) and (self.__apply_target(tok, lit) or ((not self.__stack) and None is not prev)):
			self.__stack.append(prev)
		else:
			self.__taint()
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellCwdTracker.iter_command_invocations()`
	def __advance_scoped(self, inv: ParsedInvocation, seg_meta: tuple[str, AnchorSpan, str, bool, bool] | None) -> None:
		if self.norm_exe(inv.raw_executable) in self.__DIR_EXES:
			tainted = None is seg_meta or seg_meta[4] or seg_meta[0] in self.__TAINT_OPS or seg_meta[2] in self.__TAINT_OPS or ('&&' == seg_meta[0] and '&&' != seg_meta[2])
			if tainted or any(('call_op' != w.kind for w in inv.wrappers)):
				self.__taint()
			else:
				if None is not seg_meta and '&&' in (seg_meta[0], seg_meta[2]):
					self.__chain_cond_cd = True
				self.advance(inv)
		elif self.__chain_cond_cd and None is not seg_meta and seg_meta[2] not in self.__CHAIN_KEEP_OPS:
			self.__taint()
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellCwdTracker.__advance_cd()`
	# @used-by :meth:`ShellCwdTracker.__advance_push()`
	def __apply_target(self, target: ShellToken, is_literal_path: bool=False) -> bool:
		raw = str(target.value or '').strip()
		bad = raw in ('', '-', '+') or raw.startswith('~') or ((not is_literal_path) and any((ch in raw for ch in ('*', '?', '[', ']')))) or self.is_unresolved_token(raw, target.quote, target.kind) or self.__has_unsafe_drive_or_colon(raw, normalize_host_path(raw))
		self.__cwd = None if bad else self.resolve_target(raw)
		return None is not self.__cwd
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellCwdTracker.iter_command_invocations()`
	def __sync_before_seg(self, segs: Sequence[tuple[str, AnchorSpan, str, bool, bool]], prev_idx: int, hit_idx: int) -> None:
		if hit_idx > prev_idx and ((self.__chain_cond_cd and 0 <= prev_idx and any((segs[j][2] not in self.__CHAIN_KEEP_OPS for j in range(prev_idx, hit_idx)))) or any((segs[j][4] for j in range(prev_idx + 1, hit_idx + 1)))):
			self.__taint()
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellCwdTracker.__advance_cd()`
	# @used-by :meth:`ShellCwdTracker.__advance_push()`
	# @used-by :meth:`ShellCwdTracker.__advance_scoped()`
	# @used-by :meth:`ShellCwdTracker.__sync_before_seg()`
	# @used-by :meth:`ShellCwdTracker.advance()`
	def __taint(self) -> None:
		self.__cwd = None
		self.__stack.clear()
		self.__chain_cond_cd = False
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellCwdTracker.__advance_scoped()`
	def advance(self, inv: ParsedInvocation) -> None:
		exe, arg_toks = (self.norm_exe(inv.raw_executable), inv.tokens[1:])
		if exe in self.__CD_EXES:
			self.__advance_cd(exe, arg_toks)
		elif exe in ('push-location', 'pushd'):
			self.__advance_push(exe, arg_toks)
		elif exe in ('pop-location', 'popd'):
			self.__cwd = self.__stack.pop() if ((not arg_toks) if 'popd' == exe else self.__is_safe_pop_args(arg_toks)) and self.__stack else self.__taint()
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.__pull_tainted_token()`
	@property
	def is_tainted(self) -> bool:
		return None is self.__cwd
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.__pull_tainted_token()`
	def is_unresolvable(self, raw_target: str) -> bool:
		cand = normalize_host_path(raw_target)
		return self.__has_unsafe_drive_or_colon(raw_target, cand) or (None is self.__cwd and (not cand.is_absolute()))
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.concrete_targets_for_invocation()`
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.unresolved_targets_for_invocation()`
	def partition_resolved(self, concrete_raws: Sequence[str], unresolved_raws: Sequence[str], dotnet_raws: Sequence[str]=()) -> tuple[list[Path], list[str]]:
		resolved, unres, dn_set = ([], [], set(dotnet_raws))
		for raw in concrete_raws:
			if None is not (path := self.resolve_target(raw)):
				resolved.append(path)
			else:
				unres.append(self.qualify_tainted(raw))
		for raw in (dn_set & set(concrete_raws) if self.__initial_cwd != self.__cwd else ()):
			if None is not (init_p := self.resolve_target(raw, use_initial=True)):
				resolved.append(init_p)
		unres.extend((self.qualify_unresolved(raw, use_initial=raw in dn_set and None is not self.__cwd) for raw in unresolved_raws))
		return (resolved, unres)
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.__pull_snapshot_unresolved()`
	# @used-by :meth:`ShellCwdTracker.partition_resolved()`
	def qualify_unresolved(self, raw_tok: str, *, use_initial: bool=False) -> str:
		base, prefix = (self.__initial_cwd if use_initial else self.__cwd, self.__dynamic_prefix(raw_tok))
		rel = (not prefix) or (not normalize_host_path(prefix).is_absolute())
		tainted = None is base or ((not prefix) and self.__climb_out_of_meta(base) != base)
		return self.qualify_tainted(raw_tok) if rel and tainted else (f"{base.as_posix().rstrip('/')}/{raw_tok}" if rel and self.__initial_cwd != base else raw_tok)
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.__resolve_magento_store()`
	# @used-by :meth:`ShellCwdTracker.__apply_target()`
	# @used-by :meth:`ShellCwdTracker.partition_resolved()`
	def resolve_target(self, raw_target: str, *, use_initial: bool=False) -> Path | None:
		cand, base = (normalize_host_path(raw_target), self.__initial_cwd if use_initial else self.__cwd)
		return None if self.__has_unsafe_drive_or_colon(raw_target, cand) else (cand.resolve() if cand.is_absolute() else ((base / cand).resolve() if None is not base else None))
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellCwdTracker.__top_level_segments()`
	@classmethod
	def __build_top_seg(cls, item: tuple[str, list[ShellToken], str, bool], depth: list[int]) -> tuple[str, AnchorSpan, str, bool, bool]:
		po, g, no, next_sb = item
		has_sb = any(('scriptblock' == t.kind for t in g))
		opens, closes = (0, 0) if (1 < len(g) and 'subshell' == g[1].kind and (has_sb or next_sb)) else cls.__posix_kw_deltas(g)
		p_open, p_close = cls.__paren_deltas(g)
		depth[0], depth[1] = (depth[0] + opens, depth[1] + p_open)
		in_ctx = 0 < depth[0] or 0 < depth[1]
		depth[0], depth[1] = (max(0, depth[0] - closes), max(0, depth[1] - p_close))
		nested = in_ctx or has_sb or any(('subshell' == t.kind for t in g))
		d_idx = cls.__seg_dir_head_idx(g)
		has_dir = cls.__nested_has_dir(g) or (in_ctx and 0 <= d_idx) or (0 < d_idx and (not (1 == d_idx and 'op' == g[0].kind and '&' == g[0].value)))
		return (po, AnchorSpan(g[0].span.start, g[-1].span.end), no, nested, has_dir)
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellCwdTracker.__step_cd_opt()`
	@classmethod
	def __cd_path_flag(cls, toks: tuple[ShellToken, ...], i: int) -> tuple[ShellToken | None, bool, int] | None:
		t, low = (toks[i], toks[i].value.lower())
		if low in cls.__CD_PATH_FLAGS:
			r: tuple[ShellToken | None, bool, int] | None = (toks[i + 1], '-literalpath' == low, i + 2) if i + 1 < len(toks) else (None, False, -1)
		else:
			hit = next((fl for fl in cls.__CD_PATH_FLAGS if low.startswith(fl + ':')), '')
			r = (ShellToken(raw=t.raw, value=t.value[len(hit) + 1:], kind=t.kind, quote=cls.attached_quote(t.raw[len(hit) + 1:], t.quote), span=t.span), '-literalpath' == hit, i + 1) if hit else None
		return r
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellCwdTracker.probe_dynamic_path()`
	# @used-by :meth:`ShellCwdTracker.qualify_unresolved()`
	@staticmethod
	def __climb_out_of_meta(cwd: Path) -> Path:
		cur = cwd if cwd.is_absolute() else cwd.resolve()
		parts = cur.parts
		wt = next((i + 4 for i in range(len(parts) - 3) if ('ꘖ', 'data', 'worktrees') == (parts[i], parts[i + 1].lower(), parts[i + 2].lower())), 0)
		m = next((i for i in range(wt, len(parts)) if parts[i] in ('ꘖ', 'ꙮ', '.git')), None)
		m = m - 1 if None is not m and 1 < m and '_' == parts[m - 1] else m
		return Path(*parts[:m]) if None is not m and 0 < m else cur
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellCwdTracker.probe_dynamic_path()`
	# @used-by :meth:`ShellCwdTracker.qualify_unresolved()`
	@staticmethod
	def __dynamic_prefix(raw_tok: str) -> str:
		idxs = [i for ch in ('$', '%', '(') if -1 != (i := raw_tok.find(ch))]
		return (raw_tok[:min(idxs)] if idxs else raw_tok).rstrip('/\\').strip()
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellCwdTracker.__advance_cd()`
	# @used-by :meth:`ShellCwdTracker.__advance_push()`
	@classmethod
	def __extract_cd_target(cls, exe: str, toks: tuple[ShellToken, ...]) -> tuple[str, ShellToken | None, bool]:
		st: list[object] = [exe in cls.__PS_ONLY_DIR_EXES, False, None, False, True]
		i = 0
		while st[4] and i < len(toks):
			i = cls.__step_cd_arg(toks, i, st)
		tgt = st[2] if isinstance(st[2], ShellToken) else None
		return ('taint', None, False) if not st[4] else (('target', tgt, bool(st[3])) if None is not tgt else ('none', None, False))
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellCwdTracker.__apply_target()`
	# @used-by :meth:`ShellCwdTracker.is_unresolvable()`
	# @used-by :meth:`ShellCwdTracker.resolve_target()`
	@staticmethod
	def __has_unsafe_drive_or_colon(raw: str, cand: Path) -> bool:
		return (1 < raw.count(':')) or ((not cand.is_absolute()) and ((':' in raw) or bool(cand.drive) or bool(cand.root)))
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellCwdTracker.advance()`
	@classmethod
	def __is_safe_pop_args(cls, toks: tuple[ShellToken, ...]) -> bool:
		ok, i = (True, 0)
		while ok and i < len(toks):
			step = cls.__ps_flag_step(toks, i) if 'word' == toks[i].kind else 0
			ok, i = (0 < step, i + step)
		return ok
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellCwdTracker.iter_command_invocations()`
	@staticmethod
	def __match_nested_seg(cmd: str, inv: ParsedInvocation, segs: Sequence[tuple[str, AnchorSpan, str, bool, bool]], cur: tuple[int, int]) -> tuple[int, int] | None:
		c_idx, c_pos = cur
		return next(((idx, pos + len(inv.raw_segment)) for idx in range(max(0, c_idx), len(segs)) if (idx != c_idx or segs[idx][3]) and -1 != (pos := cmd.find(inv.raw_segment, segs[idx][1].start if (idx != c_idx or inv.is_inside_loop) else c_pos, segs[idx][1].end))), None) if inv.raw_segment else None
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellCwdTracker.iter_command_invocations()`
	@staticmethod
	def __match_top_seg(cmd: str, inv: ParsedInvocation, segs: Sequence[tuple[str, AnchorSpan, str, bool, bool]], cursor: int) -> int | None:
		return None if inv.is_inside_loop else next((idx for idx in range(cursor, len(segs)) if (not segs[idx][3]) and inv.span == segs[idx][1] and cmd[segs[idx][1].start:segs[idx][1].end].strip() == inv.raw_segment), None)
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellCwdTracker.__build_top_seg()`
	# @used-by :meth:`ShellCwdTracker.__word_nested_has_dir()`
	@classmethod
	def __nested_has_dir(cls, toks: Sequence[ShellToken], depth: int=0) -> bool:
		return 4 > depth and any((any((0 <= cls.__seg_dir_head_idx(s) or cls.__nested_has_dir(s, depth + 1) for s in ShellLexer(t.value).split_token_segments())) if t.kind in ('scriptblock', 'subshell') else ('word' == t.kind and 'single' != t.quote and cls.__word_nested_has_dir(toks, i, depth)) for i, t in enumerate(toks)))
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellCwdTracker.__build_top_seg()`
	@staticmethod
	def __paren_deltas(g: Sequence[ShellToken]) -> tuple[int, int]:
		ws = [t.raw for t in g if 'word' == t.kind and t.quote not in ('single', 'double')]
		return (sum((r.split("'", 1)[0].split('"', 1)[0].count('(') for r in ws)), sum((r.rsplit("'", 1)[-1].rsplit('"', 1)[-1].count(')') for r in ws)))
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellCwdTracker.__build_top_seg()`
	@classmethod
	def __posix_kw_deltas(cls, g: Sequence[ShellToken]) -> tuple[int, int]:
		lead = [t.value.lower() for t in takewhile(lambda t: 'word' == t.kind and '' == t.quote and t.value.lower() in cls.__POSIX_FLOW_KWS, g)]
		return (sum((k in cls.__POSIX_OPEN_KWS for k in lead)), sum((k in cls.__POSIX_CLOSE_KWS for k in lead)))
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellCwdTracker.__is_safe_pop_args()`
	# @used-by :meth:`ShellCwdTracker.__step_cd_opt()`
	@classmethod
	def __ps_flag_step(cls, toks: tuple[ShellToken, ...], i: int) -> int:
		t = toks[i]
		head, sep, val = t.value.lower().partition(':') if 'word' == t.kind and t.quote not in ('single', 'double') and t.raw.startswith('-') else ('', '', '')
		v = val if sep else (toks[i + 1].value.lower() if i + 1 < len(toks) and 'word' == toks[i + 1].kind else '')
		val_ok = bool(v) and (not v.startswith('-')) and (head not in cls.__PS_ACT_FLAGS or v in cls.__PS_ACT_VALS)
		return (1 if sep else 2) if head in cls.__CD_VAL_FLAGS and val_ok else (1 if head in cls.__POP_SAFE_FLAGS and ((not sep) or val in ('$false', '$true', '0', '1')) else 0)
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellCwdTracker.__build_top_seg()`
	# @used-by :meth:`ShellCwdTracker.__nested_has_dir()`
	# @used-by :meth:`ShellCwdTracker.__word_nested_has_dir()`
	@classmethod
	def __seg_dir_head_idx(cls, seg: Sequence[ShellToken]) -> int:
		i = 0
		while i < len(seg):
			t = seg[i]
			step = 1 if 'op' == t.kind and '&' == t.value else ((1 if t.value in ('1>&2', '2>&1') else 2) if 'redirect' == t.kind else (cls.__seg_word_step(seg, i) if 'word' == t.kind else 0))
			if 0 == step:
				break
			i += step
		return i if i < len(seg) and 'word' == seg[i].kind and cls.norm_exe(seg[i].value) in cls.__DIR_EXES else -1
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellCwdTracker.__seg_dir_head_idx()`
	@classmethod
	def __seg_word_step(cls, seg: Sequence[ShellToken], i: int) -> int:
		t, low = (seg[i], seg[i].value.lower())
		if '' != t.quote:
			r = 0
		elif 'case' == low:
			end = next((j for j in range(i + 1, len(seg)) if 'word' == seg[j].kind and seg[j].value.endswith(')')), -1)
			r = (end - i + 1) if -1 != end else 1
		else:
			r = 1 if low in cls.__SEG_PREFIX_KWS or low.endswith(')') or ('=' in low and (not low.startswith('='))) else (2 if low.startswith(('$', '[')) and i + 1 < len(seg) and 'word' == seg[i + 1].kind and seg[i + 1].value in ('=', '+=') else 0)
		return r
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellCwdTracker.__extract_cd_target()`
	@classmethod
	def __step_cd_arg(cls, toks: tuple[ShellToken, ...], i: int, st: list[object]) -> int:
		t, nxt = (toks[i], i + 1)
		is_opt = 'word' == t.kind and t.quote not in ('single', 'double') and (t.raw.startswith('-') or '/d' == t.raw.lower())
		if st[1] or ('word' == t.kind and (not ('' == t.quote and t.value.startswith('@'))) and ('--' != t.value or '' != t.quote) and (not is_opt)):
			st[2], st[4] = (t, True) if None is st[2] else (st[2], False)
		elif 'word' != t.kind or ('' == t.quote and t.value.startswith('@')):
			st[4] = False
		elif '--' == t.value and '' == t.quote:
			st[1] = True
		else:
			nxt = cls.__step_cd_opt(toks, i, st)
		return nxt
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellCwdTracker.__step_cd_arg()`
	@classmethod
	def __step_cd_opt(cls, toks: tuple[ShellToken, ...], i: int, st: list[object]) -> int:
		pf = cls.__cd_path_flag(toks, i) if st[0] else None
		if None is not pf:
			st[2], st[3], nxt, st[4] = (pf[0], pf[1], pf[2], True) if None is st[2] and 0 < pf[2] else (st[2], st[3], i + 1, False)
		elif st[0] and 0 < (step := cls.__ps_flag_step(toks, i)):
			nxt = i + step
		else:
			st[4], nxt = (False, i + 1)
		return nxt
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellCwdTracker.iter_command_invocations()`
	@classmethod
	@lru_cache(maxsize=256)
	def __top_level_segments(cls, cmd: str) -> tuple[tuple[str, AnchorSpan, str, bool, bool], ...]:
		segs, cur, prev_op, depth = ([], [], '', [0, 0])
		for tok in ShellLexer(cmd).tokenize():
			if 'op' == tok.kind and (tok.value in cls.__SEP_OPS or ('&' == tok.value and bool(cur))):
				if cur:
					segs.append((prev_op, cur, tok.value))
					cur = []
				if '\n' != tok.value or prev_op not in ('&&', '|', '|&', '||'):
					prev_op = tok.value
			else:
				cur.append(tok)
		if cur:
			segs.append((prev_op, cur, ''))
		return tuple((cls.__build_top_seg((*item, idx + 1 < len(segs) and 'scriptblock' == segs[idx + 1][1][0].kind), depth) for idx, item in enumerate(segs)))
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellCwdTracker.__nested_has_dir()`
	@classmethod
	def __word_nested_has_dir(cls, toks: Sequence[ShellToken], idx: int, depth: int) -> bool:
		t = toks[idx]
		if -1 != (pos := t.value.find('$(')):
			r = any((0 <= cls.__seg_dir_head_idx(s) or cls.__nested_has_dir(s, depth + 1) for s in ShellLexer(t.value[pos:]).split_token_segments()))
		elif 'double' != t.quote and -1 != (apos := t.raw.split("'", 1)[0].split('"', 1)[0].rfind('(')):
			tail = t.value[apos + 1:].rstrip(')')
			r = 0 <= cls.__seg_dir_head_idx(([ShellToken(raw=tail, value=tail, kind='word', quote='', span=t.span)] if tail else []) + list(toks[idx + 1:]))
		else:
			r = False
		return r
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`Df.Harness.Command.PowerShellBuiltinTokenFilter.PowerShellBuiltinTokenFilter.__consume_attached()`
	# @used-by :meth:`Df.Harness.Command.PowerShellBuiltinTokenFilter.PowerShellBuiltinTokenFilter.__record_target_tok()`
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.__gnu_flag_value()`
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.__step_magento_tok()`
	# @used-by :meth:`ShellCwdTracker.__cd_path_flag()`
	@staticmethod
	def attached_quote(rhs_raw: str, fallback: str) -> str:
		toks = ShellLexer(rhs_raw).tokenize() if rhs_raw else []
		return toks[0].quote if 1 == len(toks) and toks[0].quote in ('single', 'double') else ('' if 'mixed' == fallback else fallback)
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.__partition_inv()`
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.__pull_snapshot_unresolved()`
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.magento_pull_snapshot_targets()`
	# @used-by :meth:`Df.Harness.Gate.AnalyticalToolCallSpecification.AnalyticalToolCallSpecification.__target_args_mutate()`
	# @used-by :meth:`ShellCwdTracker.__apply_target()`
	@staticmethod
	def is_unresolved_token(raw: str, quote: str, kind: str) -> bool:
		return 'subshell' == kind or ('single' != quote and (raw.startswith('(') or '$(' in raw or bool(ShellCwdTracker.__UNRESOLVED_VAR_RE.search(raw))))
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.__scan_command_targets()`
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.has_unresolved_magento_pull_snapshot()`
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.magento_pull_snapshot_targets()`
	# @used-by :meth:`Df.Harness.Gate.AnalyticalToolCallSpecification.AnalyticalToolCallSpecification.__allows_shell()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleReadOnlyGuard.FreestyleReadOnlyGuard.__check_shell_readonly()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPostToolReceipt.IssueFirstPostToolReceipt.__visited_cmd_cwds()`
	@classmethod
	def iter_command_invocations(cls, cmd: str, invs: Sequence[ParsedInvocation], cwd: Path | None=None) -> Iterator[tuple[ParsedInvocation, ShellCwdTracker]]:
		trk, top_segs, cur_seg, seg_pos = (cls(cwd), cls.__top_level_segments(cmd), -1, 0)
		for inv in invs:
			hit = cls.__match_top_seg(cmd, inv, top_segs, max(0, cur_seg + 1))
			if None is not hit:
				trk.__sync_before_seg(top_segs, cur_seg, hit)
				cur_seg, seg_pos = (hit, top_segs[hit][1].end)
			elif None is not (n_hit := cls.__match_nested_seg(cmd, inv, top_segs, (cur_seg, seg_pos))):
				trk.__sync_before_seg(top_segs, cur_seg, n_hit[0])
				cur_seg, seg_pos = n_hit
			yield (inv, trk)
			trk.__advance_scoped(inv, top_segs[hit] if None is not hit else None)
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.__extract_inv_targets()`
	# @used-by :meth:`ShellCwdTracker.__advance_scoped()`
	# @used-by :meth:`ShellCwdTracker.__seg_dir_head_idx()`
	# @used-by :meth:`ShellCwdTracker.advance()`
	@staticmethod
	def norm_exe(raw_exe: str) -> str:
		base = Path(str(raw_exe or '').replace('\\', '/')).name.lower()
		hit = next((suf for suf in ('.bat', '.cmd', '.exe', '.phar') if base.endswith(suf)), '')
		return base[:-len(hit)] if hit else base
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.dynamic_probe_path()`
	@classmethod
	def probe_dynamic_path(cls, raw_tok: str, cwd: Path | None) -> Path | None:
		if '$PWD' == raw_tok or raw_tok.startswith('$PWD/'):
			r = cls.__climb_out_of_meta(cwd) if None is not cwd else None
		elif not (prefix := cls.__dynamic_prefix(raw_tok)):
			r = cwd
		else:
			cand = normalize_host_path(prefix)
			try:
				r = cand.resolve() if cand.is_absolute() else ((cwd / cand).resolve() if None is not cwd else cand.resolve())
			except OSError:
				r = cwd
		return r
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.__pull_tainted_token()`
	# @used-by :meth:`ShellCwdTracker.partition_resolved()`
	# @used-by :meth:`ShellCwdTracker.qualify_unresolved()`
	@staticmethod
	def qualify_tainted(raw: str) -> str:
		return raw if '$PWD' == raw or raw.startswith('$PWD/') else f'$PWD/{raw}'