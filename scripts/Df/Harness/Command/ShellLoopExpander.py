# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Sequence
from dataclasses import replace
from Df.Harness.Command.AnchorSpan import AnchorSpan
from Df.Harness.Command.LocalBindingResolver import LocalBindingResolver
from Df.Harness.Command.ParsedInvocation import ParsedInvocation
from Df.Harness.Command.ShellLexer import ShellLexer
from Df.Harness.Command.ShellToken import ShellToken
import re
# 2026-12-28
# "Expand shell iteration constructs fail-closed during static command parsing":
# https://github.com/dmitry-ai/harness/issues/1148
class ShellLoopExpander:
	PIPE_FOREACH_EXES = frozenset({'%', 'foreach', 'foreach-object'})
	__ARITH_ASSIGN_RE = re.compile(r'(?:(?<![A-Za-z0-9_])\$?([A-Za-z_][A-Za-z0-9_]*)\s*(?:<<=|>>=|[+\-*/%&|^]=|=(?!=)|\+\+|--)|(?:\+\+|--)\s*\$?([A-Za-z_][A-Za-z0-9_]*))')
	__COMPOUND_LEAD_KWS = frozenset({'!', 'do', 'elif', 'else', 'then', 'time'})
	__DYN_QUOTED_CHARS = frozenset({'$', '%', '`'})
	__DYN_UNQUOTED_CHARS = frozenset({'$', '%', '(', ')', '*', '?', '[', ']', '`', '{', '}'})
	__MAX_LOOP_DEPTH = 2
	__MAX_LOOP_EXPANSIONS = 64
	__PIPE_LOOP_VARS = ('_', 'psitem')
	__PIPE_STATIC_CMDS = frozenset({'echo', 'write-output'})
	__SEP_OPS = frozenset({'\n', '&&', ';', '|', '|&', '||'})
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`ShellLoopExpander.__extract_pipe_blocks()`
	@staticmethod
	def __assign_pos_blocks(named: dict[str, list[tuple[str, int]]], pos: Sequence[tuple[str, int]]) -> None:
		if 1 == len(pos):
			named['process'].extend(pos)
		elif 2 == len(pos):
			named['begin'].append(pos[0])
			named['process'].append(pos[1])
		elif 3 <= len(pos):
			named['begin'].append(pos[0])
			named['process'].extend(pos[1:-1])
			named['end'].append(pos[-1])
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`ShellLoopExpander.__expand_posix_body()`
	# @used-by :meth:`ShellLoopExpander.__run_pipe_process()`
	# @used-by :meth:`ShellLoopExpander.expand_block()`
	@staticmethod
	def __bind_and_parse(bodies: Sequence[tuple[str, int]], binding: tuple[Sequence[str], Sequence[str]], resolver: LocalBindingResolver, state: tuple[Callable, tuple[int, list[int]]]) -> tuple[list[ParsedInvocation], list[LocalBindingResolver]]:
		var_names, items = binding
		parse_fn, (depth, budget) = state
		loop_res, out = (resolver.clone(), [])
		for val in items:
			for vn in var_names:
				loop_res.set_local_var(vn, val)
			for body, off in bodies:
				out.extend(ShellLoopExpander.__shift_spans(parse_fn(body, loop_res, (True, depth, budget)), off))
		return (out, [loop_res])
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`ShellLoopExpander.expand_block()`
	@staticmethod
	def __block_evict_vars(seg: Sequence[ShellToken], fe_var: str | None, seg_loop: bool) -> tuple[str, ...]:
		if None is not fe_var:
			r: tuple[str, ...] = (fe_var,)
		elif seg_loop and any(('word' == t.kind and 'for' == t.value.lower() for t in seg)) and None is not (sub := next((t for t in seg if 'subshell' == t.kind), None)):
			r = ShellLoopExpander.__extract_arith_vars(sub.value)
		else:
			r = ()
		return r
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`ShellLoopExpander.__expand_posix_body()`
	# @used-by :meth:`ShellLoopExpander.__run_pipe_process()`
	# @used-by :meth:`ShellLoopExpander.expand_block()`
	# @used-by :meth:`ShellLoopExpander.expand_pipe_foreach()`
	@staticmethod
	def __clone_and_parse(bodies: Sequence[tuple[str, int]], evict_vars: Sequence[str], resolver: LocalBindingResolver, state: tuple[Callable, tuple[bool, int, list[int]]]) -> tuple[list[ParsedInvocation], list[LocalBindingResolver]]:
		parse_fn, (is_loop, depth, budget) = state
		base = resolver.without_local_vars(evict_vars) if evict_vars else resolver.clone()
		out, clones = ([], [])
		for body, off in bodies:
			b_res = base.clone()
			out.extend(ShellLoopExpander.__shift_spans(parse_fn(body, b_res, (is_loop, depth, budget)), off))
			clones.append(b_res)
		if is_loop and base.evict_changed_from(clones):
			for body, off in bodies:
				b_res = base.clone()
				out.extend(ShellLoopExpander.__shift_spans(parse_fn(body, b_res, (True, depth, budget)), off))
				clones.append(b_res)
		return (out, clones)
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`ShellLoopExpander.try_expand_posix_for()`
	@staticmethod
	def __expand_posix_body(body_pair: tuple[str, int], spec: tuple[tuple[str, ...], list[str] | None], resolver: LocalBindingResolver, state: tuple[Callable, tuple[bool, int, list[int]]]) -> list[ParsedInvocation]:
		evict_vars, static_items = spec
		parse_fn, (_, depth, budget) = state
		r: list[ParsedInvocation] = []
		if body_pair[0].strip():
			if None is not static_items and 1 == len(evict_vars) and depth < ShellLoopExpander.__MAX_LOOP_DEPTH and len(static_items) <= budget[0]:
				budget[0] -= len(static_items)
				r, clones = ShellLoopExpander.__bind_and_parse([body_pair], (evict_vars, static_items), resolver, (parse_fn, (depth + 1, budget)))
			else:
				r, clones = ShellLoopExpander.__clone_and_parse([body_pair], evict_vars, resolver, (parse_fn, (True, depth + 1, budget)))
			resolver.evict_changed_from(clones)
		for vn in evict_vars:
			resolver.evict_local_var(vn)
		return r
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`ShellLoopExpander.__block_evict_vars()`
	# @used-by :meth:`ShellLoopExpander.__parse_posix_header()`
	@staticmethod
	def __extract_arith_vars(expr: str) -> tuple[str, ...]:
		return tuple(dict.fromkeys((a or b for a, b in ShellLoopExpander.__ARITH_ASSIGN_RE.findall(expr) if a or b)))
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`ShellLoopExpander.expand_pipe_foreach()`
	@staticmethod
	def __extract_pipe_blocks(seg: Sequence[ShellToken]) -> tuple[list[tuple[str, int]], list[tuple[str, int]], list[tuple[str, int]]]:
		named: dict[str, list[tuple[str, int]]] = {'begin': [], 'end': [], 'process': []}
		pos, pending = ([], '')
		flag_map = {'-begin': 'begin', '-end': 'end', '-parallel': 'process', '-process': 'process'}
		for tok in seg:
			if 'word' == tok.kind:
				pending = flag_map.get(tok.value.lower(), '')
			elif 'scriptblock' == tok.kind and tok.value.strip():
				(named[pending] if pending else pos).append((tok.value, tok.span.start + 1))
				pending = ''
		ShellLoopExpander.__assign_pos_blocks(named, pos)
		return (named['begin'], named['process'], named['end'])
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`ShellLoopExpander.expand_pipe_foreach()`
	@staticmethod
	def __extract_pipe_items(raw_cmd: str, prev_seg: Sequence[ShellToken], resolver: LocalBindingResolver) -> list[str] | None:
		r: list[str] | None = None
		if prev_seg and (not any((t.kind in ('here_string', 'heredoc', 'redirect', 'scriptblock') for t in prev_seg))):
			if 'word' == prev_seg[0].kind and '' == prev_seg[0].quote and prev_seg[0].value.lower() in ShellLoopExpander.__PIPE_STATIC_CMDS:
				r = ShellLoopExpander.__extract_static_cmd_items(raw_cmd, prev_seg, resolver)
			else:
				r = resolver.parse_literal_list(raw_cmd[prev_seg[0].span.start:prev_seg[-1].span.end].strip())
		return r
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`ShellLoopExpander.__extract_pipe_items()`
	@staticmethod
	def __extract_static_cmd_items(raw_cmd: str, prev_seg: Sequence[ShellToken], resolver: LocalBindingResolver) -> list[str] | None:
		skip_dd = 2 <= len(prev_seg) and 'word' == prev_seg[1].kind and '--' == prev_seg[1].value
		arg_toks = prev_seg[2 if skip_dd else 1:]
		if not arg_toks:
			r: list[str] | None = None
		elif any(('subshell' == t.kind or (',' in t.raw and t.quote not in ('single', 'double')) for t in arg_toks)):
			r = resolver.parse_literal_list(raw_cmd[arg_toks[0].span.start:arg_toks[-1].span.end].strip())
		else:
			vals = [ShellLoopExpander.__static_ps_arg(t, resolver) for t in arg_toks]
			r = [str(v) for v in vals] if len(vals) <= ShellLoopExpander.__MAX_LOOP_EXPANSIONS and None not in vals else None
		return r
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`ShellLoopExpander.try_expand_posix_for()`
	@staticmethod
	def __find_posix_done(items: Sequence[tuple[str, list[ShellToken], str]], do_idx: int) -> tuple[int, int, list[ShellToken]]:
		depth, r = (1, (len(items) - 1, -1, []))
		for j in range(do_idx + 1, len(items)):
			hit = ShellLoopExpander.__step_done_depth(items[j][1], depth)
			if None is not hit[1]:
				r = (j, hit[1][0], hit[1][1])
				break
			depth = hit[0]
		return r
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`ShellLoopExpander.try_expand_posix_for()`
	@staticmethod
	def __find_posix_for_head(seg: Sequence[ShellToken]) -> int:
		i = 0
		while i < len(seg) and 'word' == seg[i].kind and '' == seg[i].quote and seg[i].value in ShellLoopExpander.__COMPOUND_LEAD_KWS:
			i += 1
		return i if i < len(seg) and 'word' == seg[i].kind and '' == seg[i].quote and 'for' == seg[i].value else -1
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`ShellLoopExpander.try_expand_posix_for()`
	@staticmethod
	def __parse_posix_header(seg: Sequence[ShellToken], for_idx: int, resolver: LocalBindingResolver) -> tuple[tuple[str, ...], list[str] | None, list[ShellToken]] | None:
		r: tuple[tuple[str, ...], list[str] | None, list[ShellToken]] | None = None
		if for_idx + 1 < len(seg):
			nxt = seg[for_idx + 1]
			if 'subshell' == nxt.kind and for_idx + 2 == len(seg):
				ev = ShellLoopExpander.__extract_arith_vars(nxt.value)
				h_toks = [ShellToken(raw=nxt.raw, value=nxt.value, kind='word', quote='double', span=nxt.span)] if '$(' in nxt.value else ([] if nxt.raw.startswith('((') else [nxt])
				r = (ev, None, h_toks)
			elif 'word' == nxt.kind and '' == nxt.quote and LocalBindingResolver.is_ident(nxt.value):
				if for_idx + 2 == len(seg):
					r = ((nxt.value,), None, [])
				elif 'word' == seg[for_idx + 2].kind and '' == seg[for_idx + 2].quote and 'in' == seg[for_idx + 2].value:
					itoks = list(seg[for_idx + 3:])
					r = ((nxt.value,), ShellLoopExpander.__resolve_posix_items(itoks, resolver), itoks)
		return r
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`ShellLoopExpander.try_expand_posix_for()`
	@staticmethod
	def __posix_for_do_idx(items: Sequence[tuple[str, list[ShellToken], str]], idx: int, for_idx: int) -> tuple[list[ShellToken], int] | None:
		seg, sep = (items[idx][1], items[idx][2])
		nxt = items[idx + 1][1] if idx + 1 < len(items) else []
		has_nl_in = '\n' == sep and for_idx + 2 == len(seg) and bool(nxt) and 'word' == nxt[0].kind and '' == nxt[0].quote and 'in' == nxt[0].value
		h_seg, do_idx = (seg + nxt, idx + 2) if has_nl_in else (seg, idx + 1)
		d_seg = items[do_idx][1] if do_idx < len(items) else []
		return (h_seg, do_idx) if bool(d_seg) and 'word' == d_seg[0].kind and '' == d_seg[0].quote and 'do' == d_seg[0].value else None
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`ShellLoopExpander.__parse_posix_header()`
	@staticmethod
	def __resolve_posix_items(item_toks: Sequence[ShellToken], resolver: LocalBindingResolver) -> list[str] | None:
		r: list[str] | None = None
		if item_toks and len(item_toks) <= ShellLoopExpander.__MAX_LOOP_EXPANSIONS:
			vals = [ShellLoopExpander.__static_posix_item(t, resolver) for t in item_toks]
			if all((None is not v for v in vals)):
				r = [v for v in vals if None is not v]
		return r
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`ShellLoopExpander.expand_pipe_foreach()`
	@staticmethod
	def __run_pipe_process(proc_b: Sequence[tuple[str, int]], items: Sequence[str] | None, resolver: LocalBindingResolver, state: tuple[Callable, tuple[bool, int, list[int]]]) -> tuple[list[ParsedInvocation], list[LocalBindingResolver]]:
		parse_fn, (_, depth, budget) = state
		if None is not items and depth < ShellLoopExpander.__MAX_LOOP_DEPTH and len(items) <= budget[0]:
			budget[0] -= len(items)
			r = ShellLoopExpander.__bind_and_parse(proc_b, (ShellLoopExpander.__PIPE_LOOP_VARS, items), resolver, (parse_fn, (depth + 1, budget)))
		else:
			r = ShellLoopExpander.__clone_and_parse(proc_b, ShellLoopExpander.__PIPE_LOOP_VARS, resolver, (parse_fn, (True, depth + 1, budget)))
		return r
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`ShellLoopExpander.__bind_and_parse()`
	# @used-by :meth:`ShellLoopExpander.__clone_and_parse()`
	@staticmethod
	def __shift_spans(invs: Sequence[ParsedInvocation], offset: int) -> list[ParsedInvocation]:
		return [replace(inv, span=AnchorSpan(inv.span.start + offset, inv.span.end + offset), tokens=tuple((replace(t, span=AnchorSpan(t.span.start + offset, t.span.end + offset)) for t in inv.tokens))) for inv in invs] if 0 < offset else list(invs)
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`ShellLoopExpander.__resolve_posix_items()`
	# @used-by :meth:`ShellLoopExpander.__static_ps_arg()`
	@staticmethod
	def __static_posix_item(tok: ShellToken, resolver: LocalBindingResolver) -> str | None:
		r: str | None = None
		if 'word' == tok.kind:
			if 'single' == tok.quote:
				r = tok.value if tok.value else None
			elif 'double' == tok.quote:
				val = resolver.expand_value(tok.value)
				r = val if val and (not any((ch in val for ch in ShellLoopExpander.__DYN_QUOTED_CHARS))) else None
			elif not tok.raw.startswith('~'):
				val = resolver.expand_value(tok.value)
				bad = (not val) or val.startswith('~') or any((ch in val for ch in ShellLoopExpander.__DYN_UNQUOTED_CHARS)) or any((c.isspace() for c in val))
				r = None if bad else val
		return r
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`ShellLoopExpander.__extract_static_cmd_items()`
	@staticmethod
	def __static_ps_arg(tok: ShellToken, resolver: LocalBindingResolver) -> str | None:
		return None if 'word' == tok.kind and '' == tok.quote and tok.value.startswith(('-', '@')) else ShellLoopExpander.__static_posix_item(tok, resolver)
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`ShellLoopExpander.__find_posix_done()`
	@staticmethod
	def __step_done_depth(seg: Sequence[ShellToken], depth: int) -> tuple[int, tuple[int, list[ShellToken]] | None]:
		cur, hit = (depth, None)
		for k, tok in enumerate(seg):
			if 'word' != tok.kind or '' != tok.quote:
				break
			if 'do' == tok.value:
				cur += 1
			elif 'done' == tok.value:
				cur -= 1
				if 0 == cur:
					hit = (tok.span.start, list(seg[k + 1:]))
					break
			elif tok.value not in ShellLoopExpander.__COMPOUND_LEAD_KWS:
				break
		return (cur, hit)
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.__parse_item()`
	@staticmethod
	def expand_block(seg: list[ShellToken], meta: tuple[list[tuple[str, int]], bool, tuple[str, list[ShellToken]] | None], resolver: LocalBindingResolver, state: tuple[Callable, tuple[bool, int, list[int]]]) -> list[ParsedInvocation]:
		bodies, seg_loop, pipe_src = meta
		parse_fn, (is_loop, depth, budget) = state
		fe_var = LocalBindingResolver.extract_foreach_var_name(seg) if seg_loop else None
		if None is fe_var and any(('word' == t.kind and t.value.lower() in ShellLoopExpander.PIPE_FOREACH_EXES for t in seg)):
			r = ShellLoopExpander.expand_pipe_foreach(seg, pipe_src, resolver, state)
		else:
			evict_vars = ShellLoopExpander.__block_evict_vars(seg, fe_var, seg_loop)
			fe = resolver.extract_foreach_spec(seg) if None is not fe_var else None
			if None is not fe and depth < ShellLoopExpander.__MAX_LOOP_DEPTH and len(fe[1]) <= budget[0]:
				budget[0] -= len(fe[1])
				r, clones = ShellLoopExpander.__bind_and_parse(bodies, ((fe[0],), fe[1]), resolver, (parse_fn, (depth + 1, budget)))
			else:
				r, clones = ShellLoopExpander.__clone_and_parse(bodies, evict_vars, resolver, (parse_fn, (is_loop or seg_loop, depth + 1, budget)))
			resolver.evict_changed_from(clones)
			for vn in evict_vars:
				resolver.evict_local_var(vn)
		return r
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`ShellLoopExpander.expand_block()`
	@staticmethod
	def expand_pipe_foreach(seg: list[ShellToken], pipe_src: tuple[str, list[ShellToken]] | None, resolver: LocalBindingResolver, state: tuple[Callable, tuple[bool, int, list[int]]]) -> list[ParsedInvocation]:
		parse_fn, (is_loop, depth, budget) = state
		begin_b, proc_b, end_b = ShellLoopExpander.__extract_pipe_blocks(seg)
		items = ShellLoopExpander.__extract_pipe_items(pipe_src[0], pipe_src[1], resolver) if None is not pipe_src else None
		out: list[ParsedInvocation] = []
		for stage_b, is_proc in ((begin_b, False), (proc_b, True), (end_b, False)):
			if stage_b:
				s_out, s_cl = ShellLoopExpander.__run_pipe_process(stage_b, items, resolver, state) if is_proc else ShellLoopExpander.__clone_and_parse(stage_b, ShellLoopExpander.__PIPE_LOOP_VARS, resolver, (parse_fn, (is_loop, depth + 1, budget)))
				out.extend(s_out)
				resolver.evict_changed_from(s_cl)
		for vn in ShellLoopExpander.__PIPE_LOOP_VARS:
			resolver.evict_local_var(vn)
		return out
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.__parse_tokens()`
	@staticmethod
	def split_segments_with_ops(raw_cmd: str) -> list[tuple[str, list[ShellToken], str]]:
		items, cur, prev_op = ([], [], '')
		for tok in ShellLexer(raw_cmd).tokenize():
			is_sep = 'op' == tok.kind and (tok.value in ShellLoopExpander.__SEP_OPS or ('&' == tok.value and bool(cur)))
			if is_sep:
				if cur:
					items.append((prev_op, cur, tok.value))
					cur = []
				if '\n' != tok.value or prev_op not in ('&&', '|', '|&', '||'):
					prev_op = tok.value
			else:
				cur.append(tok)
		if cur:
			items.append((prev_op, cur, ''))
		return items
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.__parse_tokens()`
	@staticmethod
	def try_expand_posix_for(src: tuple[str, Sequence[tuple[str, list[ShellToken], str]], int], resolver: LocalBindingResolver, callbacks: tuple[Callable, Callable, Callable], ctx: tuple[bool, int, list[int]]) -> tuple[int, list[ParsedInvocation]] | None:
		raw_cmd, items, idx = src
		for_idx = ShellLoopExpander.__find_posix_for_head(items[idx][1])
		do_hit = ShellLoopExpander.__posix_for_do_idx(items, idx, for_idx) if -1 != for_idx else None
		header = ShellLoopExpander.__parse_posix_header(do_hit[0], for_idx, resolver) if None is not do_hit else None
		r: tuple[int, list[ParsedInvocation]] | None = None
		if None is not header and None is not do_hit:
			parse_fn, sub_fn, redir_fn = callbacks
			evict_vars, static_items, h_toks = header
			out = sub_fn(h_toks, resolver.clone(), ctx)
			do_idx = do_hit[1]
			end_idx, done_start, done_tail = ShellLoopExpander.__find_posix_done(items, do_idx)
			do_seg = items[do_idx][1]
			b_start = do_seg[1].span.start if 1 < len(do_seg) else (items[do_idx + 1][1][0].span.start if do_idx + 1 < len(items) else do_seg[0].span.end)
			out.extend(ShellLoopExpander.__expand_posix_body((raw_cmd[b_start:done_start if 0 <= done_start else len(raw_cmd)], b_start), (evict_vars, static_items), resolver, (parse_fn, ctx)))
			if any(('redirect' == t.kind for t in done_tail)):
				out.extend(sub_fn(done_tail, resolver.clone(), ctx))
				out.extend(redir_fn((raw_cmd, items[end_idx][1]), resolver, ctx))
			r = (end_idx + 1, out)
		return r