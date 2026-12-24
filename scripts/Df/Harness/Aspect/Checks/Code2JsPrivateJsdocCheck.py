# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Implement JsLexerProvider and non-Python code-style checks on GateEngine": https://github.com/dmitry-ai/harness/issues/889
from __future__ import annotations
from collections.abc import Sequence
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
from Df.Harness.Xref.Js.Lexer import Lexer as JsLexer
from Df.Harness.Xref.Js.Tags import Tags as JsTags
import re
class Code2JsPrivateJsdocCheck:
	ASPECT_ID = 'code2.js_private_jsdoc'
	RULE_REF = 'CODE-2'
	__JS_SKIP_NAMES = frozenset({'catch', 'constructor', 'define', 'else', 'for', 'function', 'if', 'require', 'return', 'switch', 'while', 'with'})
	# @used-by :meth:`Code2JsPrivateJsdocCheck.evaluate()`
	@classmethod
	def __check_js_entry(cls, lines: list[str], rel: str, ln: int, name: str, seen_priv: bool) -> tuple[list[Violation], bool]:
		errs: list[Violation] = []
		is_priv_name = name.startswith('_') and (not name.startswith('__'))
		has_priv_tag = cls.__has_private_tag(lines, ln, rel)
		if has_priv_tag and (not is_priv_name):
			errs.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f"CODE-2 ({rel}:{ln}): JS '@private' symbol '{name}' must start with '_' (mage2pro/JavaScript.md#3.4)", line=ln))
		if is_priv_name and (not has_priv_tag):
			errs.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f"CODE-2 ({rel}:{ln}): JS '_'-prefixed symbol '{name}' must be marked '@private' (https://jsdoc.app/tags-private)", line=ln))
		is_priv = is_priv_name or has_priv_tag
		if (not is_priv) and seen_priv:
			errs.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f"CODE-2 ({rel}:{ln}): JS public symbol '{name}' must precede private symbols (mage2pro/JavaScript.md#3.5)", line=ln))
		return (errs, seen_priv or is_priv)
	# @used-by :meth:`Code2JsPrivateJsdocCheck.evaluate()`
	@classmethod
	def __collect_js_decls(cls, toks: Sequence[tuple[str, str, int]]) -> list[tuple[int, str, str]]:
		tok_list, stack, seq, out = (list(toks), [0], 0, [])
		for i, (kind, text, _) in enumerate(tok_list):
			hit = cls.__match_decl(tok_list, i, stack[-1])
			if None is not hit:
				out.append(hit)
			if 'punct' == kind and '{' == text:
				seq += 1
				stack.append(seq)
			elif 'punct' == kind and '}' == text and 1 < len(stack):
				stack.pop()
		return out
	# @used-by :meth:`Code2JsPrivateJsdocCheck.__check_js_entry()`
	@staticmethod
	def __has_private_tag(lines: list[str], anchor_line: int, rel: str) -> bool:
		blk = JsTags(lines, anchor_line, rel).parse_jsdoc_block()
		r = False
		if blk['has_block']:
			raw = '\n'.join(lines[blk['start_line'] - 1:blk['end_line']])
			r = bool(re.search(r'(?m)^\s*(?:/\*\*|\*)?\s*@private\b', raw))
		return r
	# @used-by :meth:`Code2JsPrivateJsdocCheck.__match_member_fn()`
	# @used-by :meth:`Code2JsPrivateJsdocCheck.__match_var_fn()`
	@staticmethod
	def __is_fn_after(toks: list[tuple[str, str, int]], idx: int) -> bool:
		n = len(toks)
		j = idx + 1 if idx < n and 'async' == toks[idx][1] else idx
		return j < n and 'function' == toks[j][1]
	# @used-by :meth:`Code2JsPrivateJsdocCheck.__collect_js_decls()`
	@classmethod
	def __match_decl(cls, toks: list[tuple[str, str, int]], i: int, scope_id: int) -> tuple[int, str, str] | None:
		kind, text, _ = toks[i]
		r = None
		if 'word' == kind:
			if text in ('const', 'let', 'var'):
				r = cls.__match_var_fn(toks, i, scope_id)
			elif 'function' == text:
				r = cls.__match_func_kw(toks, i, scope_id)
			else:
				r = cls.__match_member_fn(toks, i, scope_id)
		return r
	# @used-by :meth:`Code2JsPrivateJsdocCheck.__match_decl()`
	@staticmethod
	def __match_func_kw(toks: list[tuple[str, str, int]], i: int, scope_id: int) -> tuple[int, str, str] | None:
		prev = toks[i - 1][1] if 0 < i else ''
		r = None
		if prev in ('', ';', '{', '}', 'export', 'default', 'async') and i + 2 < len(toks):
			if 'word' == toks[i + 1][0] and '(' == toks[i + 2][1]:
				r = (toks[i + 1][2], f's:{scope_id}', toks[i + 1][1])
		return r
	# @used-by :meth:`Code2JsPrivateJsdocCheck.__match_decl()`
	@classmethod
	def __match_member_fn(cls, toks: list[tuple[str, str, int]], i: int, scope_id: int) -> tuple[int, str, str] | None:
		prev, name, n, r = (toks[i - 1][1] if 0 < i else '', toks[i][1], len(toks), None)
		if prev in ('', ';', '{', '}', ',', 'async', 'static', 'get', 'set') and name not in cls.__JS_SKIP_NAMES and i + 1 < n:
			nxt = toks[i + 1][1]
			if ':' == nxt and prev in ('{', ',') and (-1 != JsLexer.find_arrow_after_eq(toks, i + 1) or cls.__is_fn_after(toks, i + 2)):
				r = (toks[i][2], f's:{scope_id}', name)
			elif '(' == nxt:
				close_i = JsLexer.match_delim(toks, i + 1, '(', ')')
				if close_i + 1 < n and '{' == toks[close_i + 1][1]:
					r = (toks[i][2], f's:{scope_id}', name)
		return r
	# @used-by :meth:`Code2JsPrivateJsdocCheck.__match_decl()`
	@classmethod
	def __match_var_fn(cls, toks: list[tuple[str, str, int]], i: int, scope_id: int) -> tuple[int, str, str] | None:
		r = None
		if i + 2 < len(toks) and 'word' == toks[i + 1][0] and '=' == toks[i + 2][1]:
			if -1 != JsLexer.find_arrow_after_eq(toks, i + 2) or cls.__is_fn_after(toks, i + 3):
				r = (toks[i + 1][2], f's:{scope_id}', toks[i + 1][1])
		return r
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__non_py_code_style_specs()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		rel = NonPyCodeStyleSpecification.rel_for_context(ctx)
		out: list[Violation] = []
		if df_path_suffix(rel) in ('.js', '.mjs') and NonPyCodeStyleSpecification.is_supported_rel(rel) and NonPyCodeStyleSpecification.is_magento_context(ctx):
			lines, seen_priv_by_scope = (ctx.raw_text().splitlines(), {})
			for ln, scope, name in self.__collect_js_decls(ctx.js_tokens()):
				item_errs, seen_next = self.__check_js_entry(lines, rel, ln, name, seen_priv_by_scope.get(scope, False))
				seen_priv_by_scope[scope] = seen_next
				out.extend(item_errs)
		return tuple(out)