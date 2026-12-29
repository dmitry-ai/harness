# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable
from typing import Any
from Df.Harness.Xref.Java.Lexer import Lexer
# 2026-12-28
# "Extract Java EnumConstScanner to harden Java CODE-4 checks":
# https://github.com/dmitry-ai/harness/issues/1167
class EnumConstScanner:
	# 2026-12-28
	# "Extract Java EnumConstScanner to harden Java CODE-4 checks":
	# https://github.com/dmitry-ai/harness/issues/1167
	# @used-by :meth:`EnumConstScanner.scan()`
	@staticmethod
	def __record_body(toks: list[tuple[str, str, int]], span: tuple[int, int, int], ctx: dict[str, Any], parse_body: Callable[..., None]) -> None:
		name_i, open_i, close_i = span
		state = ctx['state']
		cname = toks[name_i][1] if 0 <= name_i else f'<const#{open_i}>'
		cqual = f"{ctx['type_qual']}.{cname}"
		cfqn = f"{state['package']}.{cqual}" if state['package'] else cqual
		fields: dict[str, str] = {}
		parent_bases = (state['types'].get(ctx['type_fqn']) or {}).get('bases') or ()
		bases = list(dict.fromkeys((ctx['type_name'], *parent_bases)))
		ln = toks[name_i][2] if 0 <= name_i else toks[open_i][2]
		state['types'][cfqn] = {'anon_super': ctx['type_name'], 'bases': bases, 'fields': fields, 'fqn': cfqn, 'is_anon': True, 'kind': 'anon', 'lineno': ln, 'name': cqual, 'qualname': cqual}
		c_ctx = {'anon_super': ctx['type_name'], 'enclosing_res': ctx['enclosing_res'], 'is_anon': True, 'kind': 'anon', 'state': state, 'type_fields': fields, 'type_fqn': cfqn, 'type_name': cname, 'type_qual': cqual}
		parse_body(toks, open_i + 1, close_i, c_ctx)
	# 2026-12-28
	# "Extract Java EnumConstScanner to harden Java CODE-4 checks":
	# https://github.com/dmitry-ai/harness/issues/1167
	# @used-by :meth:`Df.Harness.Xref.Java.Model.Model.__parse_type_body()`
	@classmethod
	def scan(cls, toks: list[tuple[str, str, int]], span: tuple[int, int], ctx: dict[str, Any], callbacks: tuple[Callable[..., None], Callable[..., None]]) -> int:
		(i, end), (parse_body, scan_anon), name_i = (span, callbacks, -1)
		while i < end and ';' != toks[i][1]:
			kind, t, _ = toks[i]
			if '@' == t:
				i = Lexer.skip_annotation(toks, i, end)
			elif '(' == t:
				cl = Lexer.match_delim(toks, i, '(', ')')
				scan_anon(toks, i + 1, cl, ctx['state'], ctx['type_qual'], ctx['type_fqn'])
				i = cl + 1
			elif '{' == t:
				cl = Lexer.match_delim(toks, i, '{', '}')
				cls.__record_body(toks, (name_i, i, cl), ctx, parse_body)
				i = cl + 1
			else:
				name_i, i = (i if 'word' == kind else name_i, i + 1)
		return i + 1 if i < end else end