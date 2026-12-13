# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Command.ShellLexer import ShellLexer
from Df.Harness.Command.ShellToken import ShellToken
# 2026-12-07 "Implement Df.Harness.Command dialect shell lexer and CPython CLI parser": https://github.com/dmitry-ai/harness/issues/564
class LocalBindingResolver:
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.__parse_cached()`
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.expand_local_vars()`
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.extract_local_bindings()`
	def __init__(self) -> None:
		self.local_vars: dict[str, str] = {}
		self.env_vars: dict[str, str] = {}
	# @used-by :meth:`LocalBindingResolver.__expand_string()`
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
	# @used-by :meth:`LocalBindingResolver.__split_inline_assignment()`
	# @used-by :meth:`LocalBindingResolver.consume_assignment()`
	# @used-by :meth:`LocalBindingResolver.expand_text()`
	# @used-by :meth:`LocalBindingResolver.resolve_tokens()`
	def __expand_string(self, value: str) -> str:
		if '$' not in value or (not self.local_vars and (not self.env_vars)):
			r = value
		else:
			i, n, parts = (0, len(value), [])
			while i < n:
				if '$' == value[i]:
					rep, i = self.__expand_at_dollar(value, i)
					parts.append(rep)
				else:
					parts.append(value[i])
					i += 1
			r = ''.join(parts)
		return r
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
	# @used-by :meth:`LocalBindingResolver.__split_inline_assignment()`
	# @used-by :meth:`LocalBindingResolver.consume_assignment()`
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
	# @used-by :meth:`LocalBindingResolver.consume_assignment()`
	def __split_inline_assignment(self, tok: ShellToken) -> bool:
		r = False
		if 'word' == tok.kind and 'single' != tok.quote and '=' in tok.value:
			lhs, rhs = tok.value.split('=', 1)
			if lhs and (lhs.startswith('$') or LocalBindingResolver.is_ident(lhs)):
				r = self.__record_binding(lhs, self.__expand_string(rhs))
		return r
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.__parse_segment()`
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.extract_local_bindings()`
	# @used-by :meth:`LocalBindingResolver.expand_text()`
	def consume_assignment(self, tokens: list[ShellToken]) -> bool:
		r = False
		if 1 == len(tokens):
			r = self.__split_inline_assignment(tokens[0])
		elif 3 <= len(tokens) and 'word' == tokens[0].kind and 'word' == tokens[1].kind and '=' == tokens[1].value:
			rhs = tokens[2].value if 'single' == tokens[2].quote else self.__expand_string(tokens[2].value)
			r = self.__record_binding(tokens[0].value, rhs)
		return r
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
	# @used-by :meth:`Df.Harness.Command.WrapperUnwrapper.WrapperUnwrapper.__split_env_pair()`
	# @used-by :meth:`LocalBindingResolver.__record_binding()`
	# @used-by :meth:`LocalBindingResolver.__split_inline_assignment()`
	@staticmethod
	def is_ident(name: str) -> bool:
		return bool(name) and (name[0].isalpha() or '_' == name[0]) and all((c.isalnum() or '_' == c for c in name))
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.__parse_segment()`
	def resolve_tokens(self, tokens: list[ShellToken]) -> list[ShellToken]:
		r: list[ShellToken] = []
		for tok in tokens:
			if 'word' == tok.kind and 'single' != tok.quote and '$' in tok.value:
				expanded = self.__expand_string(tok.value)
				r.append(ShellToken(raw=tok.raw, value=expanded, kind=tok.kind, quote=tok.quote, span=tok.span) if expanded != tok.value else tok)
			else:
				r.append(tok)
		return r
