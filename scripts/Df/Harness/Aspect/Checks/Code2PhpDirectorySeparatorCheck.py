# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Aspect.ViolationRatchet import ViolationRatchet
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
from Df.Harness.Tdd.CommentDiff import CommentDiff
# 2026-12-30
# "Ban DIRECTORY_SEPARATOR in owned Magento PHP code via Code2PhpDirectorySeparatorCheck":
# https://github.com/dmitry-ai/harness/issues/1431
class Code2PhpDirectorySeparatorCheck:
	ASPECT_ID = 'code2.php_directory_separator'
	RULE_REF = 'CODE-2'
	__DECL_PREV = frozenset({'class', 'const', 'function', 'use'})
	__EXPR_KW = frozenset({'and', 'case', 'echo', 'include', 'include_once', 'or', 'print', 'require', 'require_once', 'return', 'xor', 'yield'})
	__OPEN_TAGS = frozenset({'<?', '<?=', '<?php'})
	# 2026-12-30
	# "Ban DIRECTORY_SEPARATOR in owned Magento PHP code via Code2PhpDirectorySeparatorCheck":
	# https://github.com/dmitry-ai/harness/issues/1431
	# @used-by tests/181–200/196.py::T196::_eval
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
	# "Ban DIRECTORY_SEPARATOR in owned Magento PHP code via Code2PhpDirectorySeparatorCheck":
	# https://github.com/dmitry-ai/harness/issues/1431
	# @used-by :meth:`Code2PhpDirectorySeparatorCheck.evaluate()`
	@classmethod
	def __eval_raw(cls, rel: str, raw: str) -> tuple[Violation, ...]:
		lexed = CommentDiff.lex_language('php', raw) if 'DIRECTORY_SEPARATOR' in raw else None
		toks = [t for t in lexed[0] if '\n' != t] if None is not lexed else []
		out, in_php = ([], False)
		for i, tok in enumerate(toks):
			low = tok.lower()
			if low in cls.__OPEN_TAGS:
				in_php = True
			elif '?>' == tok:
				in_php = False
			elif in_php and 'DIRECTORY_SEPARATOR' == tok and cls.__is_global_const(toks, i):
				out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f"CODE-2 ({rel}): Use '/' instead of DIRECTORY_SEPARATOR in owned Magento PHP code and tests (prevents Windows backslash URL/path bugs)", fingerprint=f'{rel}|DIRECTORY_SEPARATOR'))
		return tuple(out)
	# 2026-12-30
	# "Ban DIRECTORY_SEPARATOR in owned Magento PHP code via Code2PhpDirectorySeparatorCheck":
	# https://github.com/dmitry-ai/harness/issues/1431
	# @used-by :meth:`Code2PhpDirectorySeparatorCheck.evaluate()`
	@staticmethod
	def __is_candidate(ctx: StageContext, rel: str, raw: str) -> bool:
		ext = df_path_suffix(rel)
		return ext in ('.php', '.phtml') and 'DIRECTORY_SEPARATOR' in raw and NonPyCodeStyleSpecification.is_supported_rel(rel) and NonPyCodeStyleSpecification.is_magento_context(ctx) and (not NonPyCodeStyleSpecification.is_upstream_magento_core_file(ctx))
	# 2026-12-30
	# "Ban DIRECTORY_SEPARATOR in owned Magento PHP code via Code2PhpDirectorySeparatorCheck":
	# https://github.com/dmitry-ai/harness/issues/1431
	# @used-by :meth:`Code2PhpDirectorySeparatorCheck.__eval_raw()`
	@classmethod
	def __is_global_const(cls, toks: list[str], i: int) -> bool:
		prev = toks[i - 1] if 0 < i else ''
		prev2 = toks[i - 2] + prev if 1 < i else ''
		blocked = any((prev in ('->', '::'), prev2 in ('->', '::'), prev.lower() in cls.__DECL_PREV, cls.__is_non_ref_suffix(toks, i)))
		if blocked:
			r = False
		elif '\\' == prev:
			r = cls.__is_root_ns_backslash(toks, i)
		else:
			r = True
		return r
	# 2026-12-30
	# "Ban DIRECTORY_SEPARATOR in owned Magento PHP code via Code2PhpDirectorySeparatorCheck":
	# https://github.com/dmitry-ai/harness/issues/1431
	# @used-by :meth:`Code2PhpDirectorySeparatorCheck.__is_global_const()`
	@staticmethod
	def __is_non_ref_suffix(toks: list[str], i: int) -> bool:
		prev = toks[i - 1] if 0 < i else ''
		nxt = toks[i + 1] if i + 1 < len(toks) else ''
		nxt2 = toks[i + 2] if i + 2 < len(toks) else ''
		return ('=' == nxt and nxt2 not in ('=', '>')) or (':' == nxt and prev in ('(', ','))
	# 2026-12-30
	# "Ban DIRECTORY_SEPARATOR in owned Magento PHP code via Code2PhpDirectorySeparatorCheck":
	# https://github.com/dmitry-ai/harness/issues/1431
	# @used-by :meth:`Code2PhpDirectorySeparatorCheck.__is_global_const()`
	@classmethod
	def __is_root_ns_backslash(cls, toks: list[str], i: int) -> bool:
		b = toks[i - 2] if 1 < i else ''
		is_ident = bool(b) and (b[0].isalpha() or '_' == b[0])
		return not (is_ident and b.lower() not in cls.__EXPR_KW)