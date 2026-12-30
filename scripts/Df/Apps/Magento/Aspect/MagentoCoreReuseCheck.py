# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
from Df.Apps.Magento.Common.PhpLexer import PhpLexer
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
import tempfile
# 2026-12-30
# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
# https://github.com/dmitry-ai/harness/issues/1336
class MagentoCoreReuseCheck:
	ASPECT_ID = 'magento.core_reuse_first'
	RULE_REF = 'MAGENTO-5'
	__EQ_OPS = (('=', '=', '='), ('=', '='))
	__FAST_HINTS = ('array_key_exists', 'array_map', 'strcasecmp', 'stripos', 'strpos')
	__NEQ_OPS = (('!', '=', '='), ('!', '='))
	__WRITE_TOOLS = frozenset({'apply_patch', 'edit', 'edit_file', 'multi_replace_file_content', 'patch', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# @used-by tests/161–180/170.py::T170::_eval
	# @used-by tests/161–180/170.py::T170::t4
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		out: list[Violation] = []
		if self.__is_candidate(ctx):
			target, bound = self.__resolve_target(ctx)
			if None is not target:
				pkg_root, pkg_name = self.__locate_module(target, bound)
				if None is not pkg_root:
					rel = target.relative_to(pkg_root).as_posix() if target.is_relative_to(pkg_root) else target.name
					for key, msg in self.__collect_issues(pkg_name, rel, ctx.raw_text() or ''):
						out.append(Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=msg, fingerprint=key))
		return tuple(out)
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# @used-by :meth:`MagentoCoreReuseCheck.__scan_tokens()`
	@staticmethod
	def __call_end(toks: Sequence[tuple[str, str]], fn_idx: int) -> int:
		r = -1
		if fn_idx + 1 < len(toks) and '(' == toks[fn_idx + 1][1]:
			end = PhpLexer.skip_balanced(toks, fn_idx + 2, '(', ')')
			r = end if end <= len(toks) else -1
		return r
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# @used-by :meth:`MagentoCoreReuseCheck.evaluate()`
	@classmethod
	def __collect_issues(cls, pkg_name: str, rel: str, raw: str) -> list[tuple[str, str]]:
		low = rel.replace('\\', '/').lower()
		skip_core = 'mage2pro/core' == pkg_name and '/lib/' in f'/{low}'
		if skip_core or '/test/' in f'/{low}':
			r: list[tuple[str, str]] = []
		else:
			toks, _ = PhpLexer.tokenize(raw)
			r = cls.__scan_tokens(rel, toks) if toks else []
		return r
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# @used-by :meth:`MagentoCoreReuseCheck.__is_compared_with()`
	@staticmethod
	def __has_lhs_cmp(toks: Sequence[tuple[str, str]], lhs: int, target_val: str, ops: tuple[tuple[str, ...], ...]) -> bool:
		r = False
		for op in ops:
			st = lhs - len(op) - 1
			if 0 <= st and target_val == toks[st][1].lower() and tuple((toks[st + 1 + j][1] for j in range(len(op)))) == op:
				r = 0 == st or toks[st - 1][1] not in ('=', '!', '<', '>')
				break
		return r
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# @used-by :meth:`MagentoCoreReuseCheck.__is_compared_with()`
	@staticmethod
	def __has_rhs_cmp(toks: Sequence[tuple[str, str]], rhs: int, target_val: str, ops: tuple[tuple[str, ...], ...]) -> bool:
		r = False
		for op in ops:
			val_i = rhs + len(op)
			if val_i < len(toks) and tuple((toks[rhs + j][1] for j in range(len(op)))) == op and target_val == toks[val_i][1].lower():
				r = True
				break
		return r
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# @used-by :meth:`MagentoCoreReuseCheck.__match_helper_call()`
	@classmethod
	def __is_array_key_null_check(cls, toks: Sequence[tuple[str, str]], end: int) -> bool:
		r = False
		if end + 1 < len(toks) and '&' == toks[end][1] and '&' == toks[end + 1][1]:
			clause = cls.__slice_conjunction(toks, end + 2)
			for j, (_, val) in enumerate(clause):
				if 'null' == val.lower() and cls.__matches_null_neq(clause, j):
					r = True
					break
		return r
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# @used-by :meth:`MagentoCoreReuseCheck.evaluate()`
	@classmethod
	def __is_candidate(cls, ctx: StageContext) -> bool:
		r = False
		if Stage.GIT_STAGED == ctx.stage or str(ctx.target.tool_name or '') in cls.__WRITE_TOOLS:
			low_p = str(ctx.target.path or '').strip().replace('\\', '/').lower()
			if low_p.endswith('.php'):
				low_r = (ctx.raw_text() or '').lower()
				r = any((h in low_r for h in cls.__FAST_HINTS))
		return r
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# @used-by :meth:`MagentoCoreReuseCheck.__match_helper_call()`
	@classmethod
	def __is_compared_with(cls, toks: Sequence[tuple[str, str]], idx: int, end: int, target_val: str) -> bool:
		ops = cls.__EQ_OPS if '0' == target_val else cls.__NEQ_OPS
		lhs = idx - 1 if 0 < idx and 'NS' == toks[idx - 1][0] else idx
		rhs = end + 1 if end < len(toks) and ')' == toks[end][1] else end
		return cls.__has_lhs_cmp(toks, lhs, target_val, ops) or cls.__has_rhs_cmp(toks, end, target_val, ops) or (rhs != end and cls.__has_rhs_cmp(toks, rhs, target_val, ops))
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# @used-by :meth:`MagentoCoreReuseCheck.__match_helper_call()`
	@staticmethod
	def __is_csv_trim_pipeline(toks: Sequence[tuple[str, str]], idx: int, end: int) -> bool:
		inner = toks[idx + 2:max(idx + 2, end - 1)]
		r = False
		if bool(inner) and 'STR' == inner[0][0] and 'trim' == inner[0][1].strip('\'"').lower():
			for j in range(1, len(inner) - 2):
				if 'ID' == inner[j][0] and 'explode' == inner[j][1].lower() and '(' == inner[j + 1][1] and 'STR' == inner[j + 2][0] and ',' == inner[j + 2][1].strip('\'"'):
					r = True
					break
		return r
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# @used-by :meth:`MagentoCoreReuseCheck.__match_helper_call()`
	@staticmethod
	def __is_intval_map(toks: Sequence[tuple[str, str]], idx: int, end: int) -> bool:
		inner = toks[idx + 2:max(idx + 2, end - 1)]
		return bool(inner) and 'STR' == inner[0][0] and 'intval' == inner[0][1].strip('\'"').lower()
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# @used-by :meth:`MagentoCoreReuseCheck.evaluate()`
	@staticmethod
	def __locate_module(target: Path, bound: Path | None) -> tuple[Path | None, str]:
		tmp_root = Path(tempfile.gettempdir()).resolve()
		in_tmp = target.is_relative_to(tmp_root)
		pkg_root, pkg_name = (None, '')
		for anc in target.parents:
			if in_tmp and (anc == tmp_root or (not anc.is_relative_to(tmp_root))):
				break
			if ComposerModuleLocator.is_magento_composer_module(anc):
				mf = ComposerModuleLocator.read_manifest(anc) or {}
				name = str(mf.get('name') or '').strip().lower()
				reqs = {str(k).strip().lower() for k in (mf.get('require') or {})} if isinstance(mf.get('require'), dict) else set()
				if name.startswith('mage2pro/') or 'mage2pro/core' in reqs:
					pkg_root, pkg_name = (anc, name)
				break
			if None is not bound and anc == bound:
				break
		return (pkg_root, pkg_name)
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# @used-by :meth:`MagentoCoreReuseCheck.__scan_tokens()`
	@classmethod
	def __match_helper_call(cls, rel: str, toks: Sequence[tuple[str, str]], i: int, end: int) -> tuple[str, str] | None:
		low = toks[i][1].lower()
		r: tuple[str, str] | None = None
		if 'array_key_exists' == low and cls.__is_array_key_null_check(toks, end):
			r = ('reuse:dfa', f'MAGENTO-5 ({rel}): reuse dfa() from mage2pro/core instead of manual array_key_exists + null check')
		elif 'strcasecmp' == low and cls.__is_compared_with(toks, i, end, '0'):
			r = ('reuse:df_strings_are_equal_ci', f'MAGENTO-5 ({rel}): reuse df_strings_are_equal_ci() from mage2pro/core instead of strcasecmp() === 0')
		elif 'array_map' == low and cls.__is_csv_trim_pipeline(toks, i, end):
			r = ('reuse:df_csv_parse', f"MAGENTO-5 ({rel}): reuse df_clean(df_csv_parse()) from mage2pro/core instead of manual array_map('trim', explode(',', ...))")
		elif 'array_map' == low and cls.__is_intval_map(toks, i, end):
			r = ('reuse:df_int_simple', f"MAGENTO-5 ({rel}): reuse df_int_simple() from mage2pro/core instead of array_map('intval', ...)")
		elif low in ('stripos', 'strpos') and cls.__is_compared_with(toks, i, end, 'false'):
			r = ('reuse:df_contains', f'MAGENTO-5 ({rel}): reuse df_contains() / df_contains_ci() from mage2pro/core instead of false !== {low}()')
		return r
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# @used-by :meth:`MagentoCoreReuseCheck.__is_array_key_null_check()`
	@classmethod
	def __matches_null_neq(cls, clause: Sequence[tuple[str, str]], j: int) -> bool:
		rhs = any((j + len(op) < len(clause) and tuple((clause[j + 1 + k][1] for k in range(len(op)))) == op for op in cls.__NEQ_OPS))
		lhs = any((0 <= j - len(op) and tuple((clause[j - len(op) + k][1] for k in range(len(op)))) == op for op in cls.__NEQ_OPS))
		return rhs or lhs
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# @used-by :meth:`MagentoCoreReuseCheck.evaluate()`
	@classmethod
	def __resolve_target(cls, ctx: StageContext) -> tuple[Path | None, Path | None]:
		rr = Path(ctx.target.repo_root).resolve() if ctx.target.repo_root else None
		raw_p = str(ctx.target.path or '').strip()
		if raw_p:
			p = Path(raw_p)
			full: Path | None = p.resolve() if p.is_absolute() else ((rr / p).resolve() if None is not rr else p.resolve())
		else:
			full = None
		return (full, rr)
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# @used-by :meth:`MagentoCoreReuseCheck.__collect_issues()`
	@classmethod
	def __scan_tokens(cls, rel: str, toks: Sequence[tuple[str, str]]) -> list[tuple[str, str]]:
		out: list[tuple[str, str]] = []
		for i, (kind, val) in enumerate(toks):
			if 'ID' != kind or (0 < i and toks[i - 1][1] in ('->', '::')):
				continue
			end = cls.__call_end(toks, i)
			if 0 <= end:
				hit = cls.__match_helper_call(rel, toks, i, end)
				if None is not hit:
					out.append(hit)
		return out
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# @used-by :meth:`MagentoCoreReuseCheck.__is_array_key_null_check()`
	@staticmethod
	def __slice_conjunction(toks: Sequence[tuple[str, str]], start: int) -> list[tuple[str, str]]:
		out: list[tuple[str, str]] = []
		depth = 0
		for j in range(start, min(len(toks), start + 24)):
			v = toks[j][1]
			if v in ('(', '['):
				depth += 1
			elif v in (')', ']'):
				if 0 == depth:
					break
				depth -= 1
			elif 0 == depth and (v in (';', '{', '}', ',') or ('|' == v and j + 1 < len(toks) and '|' == toks[j + 1][1])):
				break
			out.append(toks[j])
		return out