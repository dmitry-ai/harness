# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-28
# "Expand shell iteration constructs fail-closed during static command parsing":
# https://github.com/dmitry-ai/harness/issues/1148
from collections.abc import Sequence
from Df.Harness.Command.ShellLexer import ShellLexer
from Df.Harness.Command.ShellToken import ShellToken
# 2026-12-07 "Implement Df.Harness.Command dialect shell lexer and CPython CLI parser": https://github.com/dmitry-ai/harness/issues/564
class LocalBindingResolver:
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	__FOREACH_MAX_ITEMS = 64
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.__parse_cached()`
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.expand_local_vars()`
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.extract_local_bindings()`
	# @used-by :meth:`LocalBindingResolver.clone()`
	# @used-by :meth:`LocalBindingResolver.without_local_vars()`
	# @used-by tests/61–80/62.py::T62::t1
	def __init__(self) -> None:
		self.local_vars: dict[str, str] = {}
		self.env_vars: dict[str, str] = {}
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`LocalBindingResolver.consume_assignment()`
	def __consume_spaced_assignment(self, tokens: list[ShellToken]) -> bool:
		if 3 == len(tokens) and 'word' == tokens[2].kind:
			rhs = tokens[2].value if 'single' == tokens[2].quote else self.__expand_string(tokens[2].value)
			r = self.__record_binding(tokens[0].value, rhs) if 'single' == tokens[2].quote or (not self.__has_dynamic_marker(rhs)) else self.__evict_binding(tokens[0].value)
		else:
			r = self.__evict_binding(tokens[0].value)
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`LocalBindingResolver.__consume_spaced_assignment()`
	# @used-by :meth:`LocalBindingResolver.__split_inline_assignment()`
	# @used-by :meth:`LocalBindingResolver.consume_assignment()`
	def __evict_binding(self, lhs: str) -> bool:
		r = False
		if lhs.lower().startswith('$env:') and LocalBindingResolver.is_ident((key := lhs[5:])):
			self.env_vars.pop(key.upper(), None)
			r = True
		elif lhs.startswith('$') and LocalBindingResolver.is_ident((key := lhs[1:])):
			self.local_vars.pop(key.lower(), None)
			r = True
		elif LocalBindingResolver.is_ident(lhs):
			self.env_vars.pop(lhs.upper(), None)
			self.local_vars.pop(lhs.lower(), None)
			r = True
		return r
	# @used-by :meth:`LocalBindingResolver.__expand_checked()`
	def __expand_at_dollar(self, value: str, pos: int) -> tuple[str, int]:
		if pos + 1 < len(value) and '{' == value[pos + 1]:
			r = self.__expand_braced(value, pos)
		elif 'env:' == value[pos + 1:pos + 5].lower():
			end = LocalBindingResolver.__scan_ident_end(value, pos + 5)
			hit = self.env_vars.get(value[pos + 5:end].upper()) if end > pos + 5 else None
			r = (hit if None is not hit else value[pos:end], end)
		else:
			end = LocalBindingResolver.__scan_ident_end(value, pos + 1)
			hit = self.__lookup(value[pos + 1:end]) if end > pos + 1 else None
			r = (hit if None is not hit else value[pos:end], end)
		return r
	# @used-by :meth:`LocalBindingResolver.__expand_at_dollar()`
	def __expand_braced(self, value: str, pos: int) -> tuple[str, int]:
		close = value.find('}', pos + 2)
		if -1 == close:
			r = ('$', pos + 1)
		else:
			hit = self.__lookup(value[pos + 2:close])
			r = (hit if None is not hit else value[pos:close + 1], close + 1)
		return r
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`LocalBindingResolver.__expand_string()`
	# @used-by :meth:`LocalBindingResolver.resolve_tokens()`
	def __expand_checked(self, value: str) -> tuple[str, bool]:
		if '$' not in value or (not self.local_vars and (not self.env_vars)):
			r = (value, '$' in value)
		else:
			i, n, parts, missed = (0, len(value), [], False)
			while i < n:
				if '$' == value[i]:
					rep, nxt = self.__expand_at_dollar(value, i)
					missed, i = (missed or rep == value[i:nxt], nxt)
					parts.append(rep)
				else:
					parts.append(value[i])
					i += 1
			r = (''.join(parts), missed)
		return r
	# @used-by :meth:`LocalBindingResolver.__consume_spaced_assignment()`
	# @used-by :meth:`LocalBindingResolver.__extract_foreach_item()`
	# @used-by :meth:`LocalBindingResolver.__split_inline_assignment()`
	# @used-by :meth:`LocalBindingResolver.expand_text()`
	# @used-by :meth:`LocalBindingResolver.expand_value()`
	def __expand_string(self, value: str) -> str:
		# 2026-12-28
		# "Expand shell iteration constructs fail-closed during static command parsing":
		# https://github.com/dmitry-ai/harness/issues/1148
		return self.__expand_checked(value)[0]
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`LocalBindingResolver.parse_literal_list()`
	def __extract_foreach_item(self, part: str) -> str | None:
		toks = ShellLexer(part.strip()).tokenize()
		r: str | None = None
		# 2026-12-28
		# "Expand shell iteration constructs fail-closed during static command parsing":
		# https://github.com/dmitry-ai/harness/issues/1148
		if 1 == len(toks) and 'word' == toks[0].kind and (toks[0].quote in ('single', 'double') or ('' == toks[0].quote and toks[0].value.isdigit()) or self.__is_pure_var_tok(toks[0])):
			tok = toks[0]
			val = tok.value if 'single' == tok.quote else self.__expand_string(tok.value)
			if val and (not any((ch in val for ch in ('$', '%', '*', '?')))):
				r = val
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`LocalBindingResolver.__consume_spaced_assignment()`
	# @used-by :meth:`LocalBindingResolver.__split_inline_assignment()`
	@staticmethod
	def __has_dynamic_marker(val: str) -> bool:
		return any((ch in val for ch in ('$', '%', '(', ')', '`')))
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`LocalBindingResolver.consume_assignment()`
	@staticmethod
	def __is_inline_dynamic_assign(tok: ShellToken) -> bool:
		r = False
		if 'word' == tok.kind and 'single' != tok.quote and '=' in tok.value:
			lhs, rhs = tok.value.split('=', 1)
			ps_lhs = (lhs.startswith('$') and LocalBindingResolver.is_ident(lhs[1:])) or (lhs.lower().startswith('$env:') and LocalBindingResolver.is_ident(lhs[5:]))
			r = ps_lhs or (LocalBindingResolver.is_ident(lhs) and any((ch in rhs for ch in ('(', '`'))))
		return r
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`LocalBindingResolver.__extract_foreach_item()`
	@staticmethod
	def __is_pure_var_tok(tok: ShellToken) -> bool:
		return '' == tok.quote and tok.value.startswith('$') and (LocalBindingResolver.is_ident(tok.value[1:]) or (tok.value.lower().startswith('$env:') and LocalBindingResolver.is_ident(tok.value[5:])))
	# @used-by :meth:`LocalBindingResolver.__expand_at_dollar()`
	# @used-by :meth:`LocalBindingResolver.__expand_braced()`
	def __lookup(self, name: str) -> str | None:
		low = name.lower()
		if low in self.local_vars:
			r: str | None = self.local_vars[low]
		elif name.upper() in self.env_vars:
			r = self.env_vars[name.upper()]
		else:
			r = None
		return r
	# @used-by :meth:`LocalBindingResolver.__consume_spaced_assignment()`
	# @used-by :meth:`LocalBindingResolver.__split_inline_assignment()`
	def __record_binding(self, lhs: str, rhs: str) -> bool:
		r = False
		if lhs.lower().startswith('$env:'):
			key = lhs[5:]
			if LocalBindingResolver.is_ident(key):
				self.env_vars[key.upper()] = rhs
				r = True
		elif lhs.startswith('$'):
			key = lhs[1:]
			if LocalBindingResolver.is_ident(key):
				self.local_vars[key.lower()] = rhs
				r = True
		elif LocalBindingResolver.is_ident(lhs):
			self.env_vars[lhs.upper()] = rhs
			self.local_vars[lhs.lower()] = rhs
			r = True
		return r
	# @used-by :meth:`LocalBindingResolver.__expand_at_dollar()`
	@staticmethod
	def __scan_ident_end(value: str, start: int) -> int:
		i, n = (start, len(value))
		while i < n and (value[i].isalnum() or '_' == value[i]):
			i += 1
		return i
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`LocalBindingResolver.parse_literal_list()`
	@classmethod
	def __split_foreach_rhs_parts(cls, rhs_text: str) -> list[str] | None:
		parts, buf, quote, ok = ([], [], '', True)
		for ch in rhs_text:
			quote, ok = cls.__step_rhs_char(ch, quote, buf, parts)
			if not ok:
				break
		tail = ''.join(buf).strip()
		if ok and tail:
			parts.append(tail)
		return parts if ok and (not quote) else None
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`LocalBindingResolver.__split_foreach_rhs_parts()`
	@staticmethod
	def __step_rhs_char(ch: str, quote: str, buf: list[str], parts: list[str]) -> tuple[str, bool]:
		r_q, ok = (quote, True)
		if quote:
			buf.append(ch)
			r_q = '' if ch == quote else quote
		elif ch in ("'", '"'):
			r_q = ch
			buf.append(ch)
		elif ch in (',', ';', '\n', '\r'):
			if (item := ''.join(buf).strip()):
				parts.append(item)
			buf.clear()
		elif ch in ('(', ')', '{', '}', '|', '&'):
			ok = False
		else:
			buf.append(ch)
		return (r_q, ok)
	# @used-by :meth:`LocalBindingResolver.consume_assignment()`
	def __split_inline_assignment(self, tok: ShellToken) -> bool:
		r = False
		if 'word' == tok.kind and 'single' != tok.quote and '=' in tok.value:
			lhs, rhs = tok.value.split('=', 1)
			if lhs and (lhs.startswith('$') or LocalBindingResolver.is_ident(lhs)):
				# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
				exp = self.__expand_string(rhs)
				r = self.__evict_binding(lhs) if self.__has_dynamic_marker(exp) else self.__record_binding(lhs, exp)
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.__parse_posix_tail()`
	# @used-by :meth:`Df.Harness.Command.ShellLoopExpander.ShellLoopExpander.__bind_and_parse()`
	# @used-by :meth:`Df.Harness.Command.ShellLoopExpander.ShellLoopExpander.__clone_and_parse()`
	# @used-by :meth:`Df.Harness.Command.ShellLoopExpander.ShellLoopExpander.try_expand_posix_for()`
	def clone(self) -> LocalBindingResolver:
		cloned = LocalBindingResolver()
		cloned.local_vars = dict(self.local_vars)
		cloned.env_vars = dict(self.env_vars)
		return cloned
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.__parse_posix_tail()`
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.__parse_segment()`
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.extract_local_bindings()`
	# @used-by :meth:`LocalBindingResolver.expand_text()`
	def consume_assignment(self, tokens: list[ShellToken]) -> bool:
		r = False
		if 1 == len(tokens):
			r = self.__split_inline_assignment(tokens[0])
		elif 2 <= len(tokens) and 'word' == tokens[0].kind and 'word' == tokens[1].kind and '=' == tokens[1].value:
			# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
			r = self.__consume_spaced_assignment(tokens)
		elif 2 <= len(tokens) and self.__is_inline_dynamic_assign(tokens[0]):
			r = self.__evict_binding(tokens[0].value.split('=', 1)[0])
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`Df.Harness.Command.ShellLoopExpander.ShellLoopExpander.__clone_and_parse()`
	# @used-by :meth:`Df.Harness.Command.ShellLoopExpander.ShellLoopExpander.__expand_posix_body()`
	# @used-by :meth:`Df.Harness.Command.ShellLoopExpander.ShellLoopExpander.expand_block()`
	# @used-by :meth:`Df.Harness.Command.ShellLoopExpander.ShellLoopExpander.expand_pipe_foreach()`
	def evict_changed_from(self, clones: list[LocalBindingResolver]) -> bool:
		changed = False
		for k, val in list(self.local_vars.items()):
			if any((c.local_vars.get(k) != val for c in clones)):
				self.local_vars.pop(k, None)
				changed = True
		for k, val in list(self.env_vars.items()):
			if any((c.env_vars.get(k) != val for c in clones)):
				self.env_vars.pop(k, None)
				changed = True
		return changed
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`Df.Harness.Command.ShellLoopExpander.ShellLoopExpander.__expand_posix_body()`
	# @used-by :meth:`Df.Harness.Command.ShellLoopExpander.ShellLoopExpander.expand_block()`
	# @used-by :meth:`Df.Harness.Command.ShellLoopExpander.ShellLoopExpander.expand_pipe_foreach()`
	def evict_local_var(self, name: str) -> None:
		self.local_vars.pop(name.lower(), None)
		self.env_vars.pop(name.upper(), None)
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.expand_local_vars()`
	def expand_text(self, command: str) -> str:
		text = str(command or '')
		lexer = ShellLexer(text)
		pieces: list[str] = []
		cursor = 0
		for seg in lexer.split_token_segments():
			if self.consume_assignment(seg):
				continue
			for tok in seg:
				if 'word' == tok.kind and 'single' != tok.quote and '$' in tok.value:
					expanded = self.__expand_string(tok.value)
					if expanded != tok.value:
						pieces.append(text[cursor:tok.span.start])
						pieces.append(f'"{expanded}"' if ' ' in expanded else expanded)
						cursor = tok.span.end
		pieces.append(text[cursor:])
		return ''.join(pieces)
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`Df.Harness.Command.ShellLoopExpander.ShellLoopExpander.__static_posix_item()`
	def expand_value(self, value: str) -> str:
		return self.__expand_string(value)
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`Df.Harness.Command.ShellLoopExpander.ShellLoopExpander.expand_block()`
	def extract_foreach_spec(self, seg: list[ShellToken]) -> tuple[str, list[str]] | None:
		r: tuple[str, list[str]] | None = None
		if any(('word' == t.kind and 'foreach' == t.value.lower() for t in seg)) and None is not (sub := next((t for t in seg if 'subshell' == t.kind), None)):
			r = self.parse_foreach_literal_header(sub.value)
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`Df.Harness.Command.ShellLoopExpander.ShellLoopExpander.expand_block()`
	@staticmethod
	def extract_foreach_var_name(seg: list[ShellToken]) -> str | None:
		r: str | None = None
		if any(('word' == t.kind and 'foreach' == t.value.lower() for t in seg)) and None is not (sub := next((t for t in seg if 'subshell' == t.kind), None)):
			toks = ShellLexer(sub.value.strip()).tokenize()
			if 3 <= len(toks) and 'word' == toks[0].kind and toks[0].value.startswith('$') and LocalBindingResolver.is_ident(toks[0].value[1:]) and 'word' == toks[1].kind and 'in' == toks[1].value.lower():
				r = toks[0].value[1:].lower()
		return r
	# @used-by :meth:`Df.Harness.Command.ShellLoopExpander.ShellLoopExpander.__parse_posix_header()`
	# @used-by :meth:`Df.Harness.Command.WrapperUnwrapper.WrapperUnwrapper.__split_env_pair()`
	# @used-by :meth:`LocalBindingResolver.__evict_binding()`
	# @used-by :meth:`LocalBindingResolver.__is_inline_dynamic_assign()`
	# @used-by :meth:`LocalBindingResolver.__is_pure_var_tok()`
	# @used-by :meth:`LocalBindingResolver.__record_binding()`
	# @used-by :meth:`LocalBindingResolver.__split_inline_assignment()`
	# @used-by :meth:`LocalBindingResolver.extract_foreach_var_name()`
	# @used-by :meth:`LocalBindingResolver.parse_foreach_literal_header()`
	@staticmethod
	def is_ident(name: str) -> bool:
		return bool(name) and (name[0].isalpha() or '_' == name[0]) and all((c.isalnum() or '_' == c for c in name))
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`LocalBindingResolver.extract_foreach_spec()`
	# @used-by tests/61–80/62.py::T62::t1
	def parse_foreach_literal_header(self, header: str) -> tuple[str, list[str]] | None:
		text = str(header or '').strip()
		toks = ShellLexer(text).tokenize()
		r: tuple[str, list[str]] | None = None
		if 3 <= len(toks) and 'word' == toks[0].kind and toks[0].value.startswith('$') and self.is_ident(toks[0].value[1:]) and 'word' == toks[1].kind and 'in' == toks[1].value.lower():
			# 2026-12-28
			# "Expand shell iteration constructs fail-closed during static command parsing":
			# https://github.com/dmitry-ai/harness/issues/1148
			vals = self.parse_literal_list(text[toks[2].span.start:].strip())
			if None is not vals:
				r = (toks[0].value[1:].lower(), vals)
		return r
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`Df.Harness.Command.ShellLoopExpander.ShellLoopExpander.__extract_pipe_items()`
	# @used-by :meth:`Df.Harness.Command.ShellLoopExpander.ShellLoopExpander.__extract_static_cmd_items()`
	# @used-by :meth:`LocalBindingResolver.parse_foreach_literal_header()`
	def parse_literal_list(self, raw_expr: str) -> list[str] | None:
		rhs = str(raw_expr or '').strip()
		if rhs.startswith('@(') and rhs.endswith(')'):
			rhs = rhs[2:-1]
		elif rhs.startswith('(') and rhs.endswith(')'):
			rhs = rhs[1:-1]
		parts = self.__split_foreach_rhs_parts(rhs)
		r: list[str] | None = None
		if None is not parts and parts and len(parts) <= self.__FOREACH_MAX_ITEMS:
			vals = [self.__extract_foreach_item(p) for p in parts]
			if all((None is not v for v in vals)):
				r = [v for v in vals if None is not v]
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.__build_from_words()`
	def resolve_redirects(self, raw_redirs: list[tuple[str, ShellToken | None]]) -> list[tuple[str, str]]:
		out: list[tuple[str, str]] = []
		for op, tok in raw_redirs:
			if None is tok:
				out.append((op, ''))
			elif 'subshell' == tok.kind:
				out.append((op, tok.raw))
			else:
				out.append((op, self.resolve_tokens([tok])[0].value))
		return out
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.__build_from_words()`
	# @used-by :meth:`LocalBindingResolver.resolve_redirects()`
	def resolve_tokens(self, tokens: list[ShellToken]) -> list[ShellToken]:
		r: list[ShellToken] = []
		for tok in tokens:
			if 'word' == tok.kind and 'single' != tok.quote and '$' in tok.value:
				# 2026-12-28
				# "Expand shell iteration constructs fail-closed during static command parsing":
				# https://github.com/dmitry-ai/harness/issues/1148
				expanded, missed = self.__expand_checked(tok.value)
				eff_q = 'single' if (not missed) and expanded != tok.value and '$(' not in tok.value and '%' not in tok.value else tok.quote
				r.append(ShellToken(raw=tok.raw, value=expanded, kind=tok.kind, quote=eff_q, span=tok.span) if expanded != tok.value else tok)
			else:
				r.append(tok)
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`Df.Harness.Command.ShellLoopExpander.ShellLoopExpander.__bind_and_parse()`
	def set_local_var(self, name: str, value: str) -> None:
		self.local_vars[name.lower()] = value
		self.env_vars.pop(name.upper(), None)
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by unused
	def without_local_var(self, name: str) -> LocalBindingResolver:
		return self.without_local_vars((name,))
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :meth:`Df.Harness.Command.ShellLoopExpander.ShellLoopExpander.__clone_and_parse()`
	# @used-by :meth:`LocalBindingResolver.without_local_var()`
	def without_local_vars(self, names: Sequence[str]) -> LocalBindingResolver:
		lows, ups = ({n.lower() for n in names}, {n.upper() for n in names})
		cloned = LocalBindingResolver()
		cloned.local_vars = {k: v for k, v in self.local_vars.items() if k not in lows}
		cloned.env_vars = {k: v for k, v in self.env_vars.items() if k not in ups}
		return cloned
