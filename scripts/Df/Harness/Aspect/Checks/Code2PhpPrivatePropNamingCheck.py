# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Aspect.ViolationRatchet import ViolationRatchet
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
from Df.Harness.Tdd.CommentDiff import CommentDiff
import re
# 2026-12-30
# "Enforce mage2pro PHP private property naming via Code2PhpPrivatePropNamingCheck":
# https://github.com/dmitry-ai/harness/issues/1432
class Code2PhpPrivatePropNamingCheck:
	ASPECT_ID = 'code2.php_private_prop_naming'
	RULE_REF = 'CODE-2'
	__INST_RE = re.compile(r'^\$_[a-z][A-Za-z0-9]*$')
	__MODS = frozenset({'abstract', 'final', 'private', 'protected', 'public', 'readonly', 'static', 'var'})
	__STAT_RE = re.compile(r'^\$[A-Z][A-Z0-9_]*$')
	__TYPE_KW = frozenset({'class', 'trait'})
	# 2026-12-30
	# "Enforce mage2pro PHP private property naming via Code2PhpPrivatePropNamingCheck":
	# https://github.com/dmitry-ai/harness/issues/1432
	# @used-by tests/181–200/195.py::T195::_eval
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		rel = NonPyCodeStyleSpecification.rel_for_context(ctx)
		raw = ctx.raw_text() or ''
		out: tuple[Violation, ...] = ()
		if self.__is_candidate(ctx, rel, raw):
			found = self.__eval_raw(rel, raw)
			if found:
				base = ctx.baseline_text()
				resolver = ctx.extra.get('git_head_resolver')
				base = resolver() if None is base and callable(resolver) else base
				out = ViolationRatchet.filter_new(found, self.__eval_raw(rel, base)) if None is not base else found
		return out
	# 2026-12-30
	# "Enforce mage2pro PHP private property naming via Code2PhpPrivatePropNamingCheck":
	# https://github.com/dmitry-ai/harness/issues/1432
	# @used-by :meth:`Code2PhpPrivatePropNamingCheck.__validate_vars()`
	@classmethod
	def __append_var_violation(cls, rel: str, var_name: str, is_static: bool, out: list[Violation]) -> None:
		if is_static and (not cls.__STAT_RE.match(var_name)):
			out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f"CODE-2 ({rel}): private static property '{var_name}' must use UPPER_SNAKE_CASE without leading '_' (mage2pro/Programming/PHP.md#II/A.2.9)", fingerprint=f'{rel}|static|{var_name}'))
		elif (not is_static) and (not cls.__INST_RE.match(var_name)):
			out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f"CODE-2 ({rel}): private property '{var_name}' must use '$_camelCase' naming with leading '_' (mage2pro/Programming/PHP.md#II/A.2.8)", fingerprint=f'{rel}|inst|{var_name}'))
	# 2026-12-30
	# "Enforce mage2pro PHP private property naming via Code2PhpPrivatePropNamingCheck":
	# https://github.com/dmitry-ai/harness/issues/1432
	# @used-by :meth:`Code2PhpPrivatePropNamingCheck.__scan_type_body()`
	@classmethod
	def __attr_end(cls, toks: Sequence[str], i: int, end: int) -> int:
		if '#[' == toks[i]:
			r = cls.__skip_balanced(toks, i + 1, '[', ']')
		elif '#' == toks[i] and i + 1 < end and '[' == toks[i + 1]:
			r = cls.__skip_balanced(toks, i + 2, '[', ']')
		else:
			r = -1
		return r
	# 2026-12-30
	# "Enforce mage2pro PHP private property naming via Code2PhpPrivatePropNamingCheck":
	# https://github.com/dmitry-ai/harness/issues/1432
	# @used-by :meth:`Code2PhpPrivatePropNamingCheck.__scan_type_body()`
	@classmethod
	def __check_prop_decl(cls, rel: str, toks: Sequence[str], i: int, end: int) -> tuple[list[Violation], int]:
		mods, j = (set(), i)
		while j < end and toks[j].lower() in cls.__MODS:
			mods.add(toks[j].lower())
			j += 1
		if j < end and toks[j].lower() in ('const', 'function'):
			r: tuple[list[Violation], int] = ([], cls.__skip_member(toks, j + 1, end))
		else:
			stmt_end = cls.__skip_stmt(toks, j, end)
			r = (cls.__validate_vars(rel, toks[j:stmt_end], 'static' in mods) if 'private' in mods else [], stmt_end)
		return r
	# 2026-12-30
	# "Enforce mage2pro PHP private property naming via Code2PhpPrivatePropNamingCheck":
	# https://github.com/dmitry-ai/harness/issues/1432
	# @used-by :meth:`Code2PhpPrivatePropNamingCheck.evaluate()`
	@classmethod
	def __eval_raw(cls, rel: str, raw: str) -> tuple[Violation, ...]:
		toks = cls.__lex_php(raw)
		out, i, n = ([], 0, len(toks))
		while i < n:
			if cls.__is_type_decl(toks, i) and -1 != (j := cls.__find_type_brace(toks, i)):
				end = cls.__skip_balanced(toks, j + 1, '{', '}')
				out.extend(cls.__scan_type_body(rel, toks, j + 1, min(n, end - 1)))
				i = end
			else:
				i += 1
		return tuple(out)
	# 2026-12-30
	# "Enforce mage2pro PHP private property naming via Code2PhpPrivatePropNamingCheck":
	# https://github.com/dmitry-ai/harness/issues/1432
	# @used-by :meth:`Code2PhpPrivatePropNamingCheck.__eval_raw()`
	@staticmethod
	def __find_type_brace(toks: Sequence[str], i: int) -> int:
		j, n = (i + 1, len(toks))
		while j < n and toks[j] not in ('{', ';'):
			j += 1
		return j if j < n and '{' == toks[j] else -1
	# 2026-12-30
	# "Enforce mage2pro PHP private property naming via Code2PhpPrivatePropNamingCheck":
	# https://github.com/dmitry-ai/harness/issues/1432
	# @used-by :meth:`Code2PhpPrivatePropNamingCheck.evaluate()`
	@staticmethod
	def __is_candidate(ctx: StageContext, rel: str, raw: str) -> bool:
		return '.php' == df_path_suffix(rel) and 'private' in raw.lower() and NonPyCodeStyleSpecification.is_supported_rel(rel) and NonPyCodeStyleSpecification.is_magento_context(ctx) and (not NonPyCodeStyleSpecification.is_upstream_magento_core_file(ctx))
	# 2026-12-30
	# "Enforce mage2pro PHP private property naming via Code2PhpPrivatePropNamingCheck":
	# https://github.com/dmitry-ai/harness/issues/1432
	# @used-by :meth:`Code2PhpPrivatePropNamingCheck.__eval_raw()`
	@classmethod
	def __is_type_decl(cls, toks: Sequence[str], i: int) -> bool:
		prev = toks[i - 1].lower() if 0 < i else ''
		prev2 = toks[i - 2] + toks[i - 1] if 1 < i else ''
		return toks[i].lower() in cls.__TYPE_KW and prev not in ('->', '::', '\\', 'function', 'new') and prev2 not in ('->', '::')
	# 2026-12-30
	# "Enforce mage2pro PHP private property naming via Code2PhpPrivatePropNamingCheck":
	# https://github.com/dmitry-ai/harness/issues/1432
	# @used-by :meth:`Code2PhpPrivatePropNamingCheck.__eval_raw()`
	@staticmethod
	def __lex_php(raw: str) -> list[str]:
		lexed = CommentDiff.lex_language('php', raw) if 'private' in raw.lower() else None
		return [t for t in lexed[0] if '\n' != t] if None is not lexed else []
	# 2026-12-30
	# "Enforce mage2pro PHP private property naming via Code2PhpPrivatePropNamingCheck":
	# https://github.com/dmitry-ai/harness/issues/1432
	# @used-by :meth:`Code2PhpPrivatePropNamingCheck.__eval_raw()`
	@classmethod
	def __scan_type_body(cls, rel: str, toks: Sequence[str], start: int, end: int) -> list[Violation]:
		out, i = ([], start)
		while i < end:
			low = toks[i].lower()
			if -1 != (a_end := cls.__attr_end(toks, i, end)):
				i = a_end
			elif low in ('const', 'function'):
				i = cls.__skip_member(toks, i + 1, end)
			elif low in cls.__MODS:
				vs, i = cls.__check_prop_decl(rel, toks, i, end)
				out.extend(vs)
			elif '{' == toks[i]:
				i = cls.__skip_balanced(toks, i + 1, '{', '}')
			else:
				i += 1
		return out
	# 2026-12-30
	# "Enforce mage2pro PHP private property naming via Code2PhpPrivatePropNamingCheck":
	# https://github.com/dmitry-ai/harness/issues/1432
	# @used-by :meth:`Code2PhpPrivatePropNamingCheck.__attr_end()`
	# @used-by :meth:`Code2PhpPrivatePropNamingCheck.__eval_raw()`
	# @used-by :meth:`Code2PhpPrivatePropNamingCheck.__scan_type_body()`
	# @used-by :meth:`Code2PhpPrivatePropNamingCheck.__skip_member()`
	@staticmethod
	def __skip_balanced(toks: Sequence[str], i: int, open_t: str, close_t: str) -> int:
		depth, n = (1, len(toks))
		while i < n and 0 < depth:
			if open_t == toks[i]:
				depth += 1
			elif close_t == toks[i]:
				depth -= 1
			i += 1
		return i
	# 2026-12-30
	# "Enforce mage2pro PHP private property naming via Code2PhpPrivatePropNamingCheck":
	# https://github.com/dmitry-ai/harness/issues/1432
	# @used-by :meth:`Code2PhpPrivatePropNamingCheck.__check_prop_decl()`
	# @used-by :meth:`Code2PhpPrivatePropNamingCheck.__scan_type_body()`
	@classmethod
	def __skip_member(cls, toks: Sequence[str], i: int, end: int) -> int:
		while i < end and toks[i] not in ('{', ';'):
			i += 1
		return cls.__skip_balanced(toks, i + 1, '{', '}') if i < end and '{' == toks[i] else min(end, i + 1)
	# 2026-12-30
	# "Enforce mage2pro PHP private property naming via Code2PhpPrivatePropNamingCheck":
	# https://github.com/dmitry-ai/harness/issues/1432
	# @used-by :meth:`Code2PhpPrivatePropNamingCheck.__check_prop_decl()`
	@staticmethod
	def __skip_stmt(toks: Sequence[str], i: int, end: int) -> int:
		depth = 0
		while i < end:
			v = toks[i]
			if v in ('(', '[', '{'):
				depth += 1
			elif v in (')', ']', '}'):
				depth = max(0, depth - 1)
			elif 0 == depth and ';' == v:
				i += 1
				break
			i += 1
		return i
	# 2026-12-30
	# "Enforce mage2pro PHP private property naming via Code2PhpPrivatePropNamingCheck":
	# https://github.com/dmitry-ai/harness/issues/1432
	# @used-by :meth:`Code2PhpPrivatePropNamingCheck.__check_prop_decl()`
	@classmethod
	def __validate_vars(cls, rel: str, decl: Sequence[str], is_static: bool) -> list[Violation]:
		out, depth, in_init = ([], 0, False)
		for tok in decl:
			if tok in ('(', '[', '{'):
				depth += 1
			elif tok in (')', ']', '}'):
				depth = max(0, depth - 1)
			elif 0 == depth and '=' == tok:
				in_init = True
			elif 0 == depth and ',' == tok:
				in_init = False
			elif 0 == depth and (not in_init) and tok.startswith('$') and 1 < len(tok):
				cls.__append_var_violation(rel, tok, is_static, out)
		return out