# 2026-12-17 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Core.lib.fs import df_path_suffix
from Df.Core.lib.git import df_git_root
from Df.Harness.Xref.Js.Lexer import Lexer as JsLexer
from Df.Harness.Xref.Js.Tags import Tags as JsTags
from agent_tools.shell_audit import normalize_host_path
import re
# 2026-12-17 "Enforce mage2pro non-Python coding conventions in rules and gates": https://github.com/dmitry-ai/harness/issues/772
class NonPyCodeStyleSpecification:
	EXTS = frozenset({'.html', '.js', '.json', '.less', '.mjs', '.php', '.phtml', '.xml'})
	__JS_SKIP_NAMES = frozenset({'catch', 'constructor', 'define', 'else', 'for', 'function', 'if', 'require', 'return', 'switch', 'while', 'with'})
	__PHP_UNALIASED_RE = re.compile(r'^\s*use\s+[A-Za-z0-9_\\]*(?:LayoutInterface|StoreInterface|UrlInterface)\s*;', re.M)
	__PHTML_UNALIASED_RE = re.compile(r'^\s*use\s+[A-Za-z0-9_\\]+\s*;', re.M)
	# @used-by :meth:`Df.Harness.Gate.CodeStylePreToolGate.CodeStylePreToolGate.check()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleStagedGate.CodeStyleStagedGate.verify()`
	def __init__(self, repo_root: Path | None, rel: str, source: str) -> None:
		self.__repo_root = repo_root
		self.__rel = rel
		self.__source = source or ''
		self.__ext = df_path_suffix(rel)
	# @used-by :meth:`NonPyCodeStyleSpecification.__check_js()`
	@staticmethod
	def __check_js_entry(lines: list[str], rel: str, ln: int, name: str, seen_priv: bool) -> tuple[list[str], bool]:
		errs: list[str] = []
		is_priv_name = name.startswith('_') and (not name.startswith('__'))
		has_priv_tag = NonPyCodeStyleSpecification.__has_private_tag(lines, ln, rel)
		if has_priv_tag and (not is_priv_name):
			errs.append(f"CODE-2 ({rel}:{ln}): JS '@private' symbol '{name}' must start with '_' (mage2pro/JavaScript.md#3.4)")
		if is_priv_name and (not has_priv_tag):
			errs.append(f"CODE-2 ({rel}:{ln}): JS '_'-prefixed symbol '{name}' must be marked '@private' (https://jsdoc.app/tags-private)")
		is_priv = is_priv_name or has_priv_tag
		if (not is_priv) and seen_priv:
			errs.append(f"CODE-2 ({rel}:{ln}): JS public symbol '{name}' must precede private symbols (mage2pro/JavaScript.md#3.5)")
		return (errs, seen_priv or is_priv)
	# @used-by :meth:`NonPyCodeStyleSpecification.__check_js()`
	@staticmethod
	def __collect_js_decls(src: str) -> list[tuple[int, str, str]]:
		toks, stack, seq, out = (JsLexer(src).tokenize(), [0], 0, [])
		for i, (kind, text, _) in enumerate(toks):
			hit = NonPyCodeStyleSpecification.__match_decl(toks, i, stack[-1])
			if None is not hit:
				out.append(hit)
			if 'punct' == kind and '{' == text:
				seq += 1
				stack.append(seq)
			elif 'punct' == kind and '}' == text and 1 < len(stack):
				stack.pop()
		return out
	# @used-by :meth:`NonPyCodeStyleSpecification.__check_js_entry()`
	@staticmethod
	def __has_private_tag(lines: list[str], anchor_line: int, rel: str) -> bool:
		blk = JsTags(lines, anchor_line, rel).parse_jsdoc_block()
		r = False
		if blk['has_block']:
			raw = '\n'.join(lines[blk['start_line'] - 1:blk['end_line']])
			r = bool(re.search(r'(?m)^\s*(?:/\*\*|\*)?\s*@private\b', raw))
		return r
	# @used-by :meth:`NonPyCodeStyleSpecification.__match_member_fn()`
	# @used-by :meth:`NonPyCodeStyleSpecification.__match_var_fn()`
	@staticmethod
	def __is_fn_after(toks: list[tuple[str, str, int]], idx: int) -> bool:
		n = len(toks)
		j = idx + 1 if idx < n and 'async' == toks[idx][1] else idx
		return j < n and 'function' == toks[j][1]
	# @used-by :meth:`NonPyCodeStyleSpecification.__collect_js_decls()`
	@staticmethod
	def __match_decl(toks: list[tuple[str, str, int]], i: int, scope_id: int) -> tuple[int, str, str] | None:
		kind, text, _ = toks[i]
		r = None
		if 'word' == kind:
			if text in ('const', 'let', 'var'):
				r = NonPyCodeStyleSpecification.__match_var_fn(toks, i, scope_id)
			elif 'function' == text:
				r = NonPyCodeStyleSpecification.__match_func_kw(toks, i, scope_id)
			else:
				r = NonPyCodeStyleSpecification.__match_member_fn(toks, i, scope_id)
		return r
	# @used-by :meth:`NonPyCodeStyleSpecification.__match_decl()`
	@staticmethod
	def __match_func_kw(toks: list[tuple[str, str, int]], i: int, scope_id: int) -> tuple[int, str, str] | None:
		prev = toks[i - 1][1] if 0 < i else ''
		r = None
		if prev in ('', ';', '{', '}', 'export', 'default', 'async') and i + 2 < len(toks):
			if 'word' == toks[i + 1][0] and '(' == toks[i + 2][1]:
				r = (toks[i + 1][2], f's:{scope_id}', toks[i + 1][1])
		return r
	# @used-by :meth:`NonPyCodeStyleSpecification.__match_decl()`
	@staticmethod
	def __match_member_fn(toks: list[tuple[str, str, int]], i: int, scope_id: int) -> tuple[int, str, str] | None:
		prev, name, n, r = (toks[i - 1][1] if 0 < i else '', toks[i][1], len(toks), None)
		if prev in ('', ';', '{', '}', ',', 'async', 'static', 'get', 'set') and name not in NonPyCodeStyleSpecification.__JS_SKIP_NAMES and i + 1 < n:
			nxt = toks[i + 1][1]
			if ':' == nxt and prev in ('{', ',') and (-1 != JsLexer.find_arrow_after_eq(toks, i + 1) or NonPyCodeStyleSpecification.__is_fn_after(toks, i + 2)):
				r = (toks[i][2], f's:{scope_id}', name)
			elif '(' == nxt:
				close_i = JsLexer.match_delim(toks, i + 1, '(', ')')
				if close_i + 1 < n and '{' == toks[close_i + 1][1]:
					r = (toks[i][2], f's:{scope_id}', name)
		return r
	# @used-by :meth:`NonPyCodeStyleSpecification.__match_decl()`
	@staticmethod
	def __match_var_fn(toks: list[tuple[str, str, int]], i: int, scope_id: int) -> tuple[int, str, str] | None:
		r = None
		if i + 2 < len(toks) and 'word' == toks[i + 1][0] and '=' == toks[i + 2][1]:
			if -1 != JsLexer.find_arrow_after_eq(toks, i + 2) or NonPyCodeStyleSpecification.__is_fn_after(toks, i + 3):
				r = (toks[i + 1][2], f's:{scope_id}', toks[i + 1][1])
		return r
	# @used-by :meth:`NonPyCodeStyleSpecification.violations()`
	@staticmethod
	def is_magento_repo(repo_root: Path | None) -> bool:
		r = False
		if None is not repo_root:
			if (repo_root / 'app/etc/env.php').is_file() or (repo_root / 'bin/magento').is_file():
				r = True
			elif (repo_root / 'composer.json').is_file():
				txt = (repo_root / 'composer.json').read_text(encoding='utf-8', errors='replace')
				r = 'magento2-' in txt or 'mage2pro/' in txt
		return r
	# @used-by :meth:`Df.Harness.Gate.CodeStyleStagedGate.CodeStyleStagedGate.verify()`
	# @used-by :meth:`NonPyCodeStyleSpecification.resolve_target()`
	@staticmethod
	def is_supported_rel(rel: str) -> bool:
		return (not rel.casefold().startswith(('\ua616/', '\ua66e/', '.git/'))) and df_path_suffix(rel) in NonPyCodeStyleSpecification.EXTS
	# @used-by :meth:`Df.Harness.Gate.CodeStylePreToolGate.CodeStylePreToolGate.check()`
	@staticmethod
	def resolve_target(args: dict, payload: dict) -> tuple[Path, Path, str] | None:
		r, raw_p = (None, str(args.get('Path') or '').strip())
		if raw_p:
			cwd_raw = str(payload.get('cwd') or '').strip()
			cand = normalize_host_path(raw_p)
			target = cand.resolve() if cand.is_absolute() else ((Path(cwd_raw).resolve() / cand).resolve() if cwd_raw else cand.resolve())
			repo_root = df_git_root(target)
			if None is not repo_root and target.is_relative_to(repo_root):
				rel = target.relative_to(repo_root).as_posix()
				if NonPyCodeStyleSpecification.is_supported_rel(rel):
					r = (repo_root, target, rel)
		return r
	# @used-by :meth:`NonPyCodeStyleSpecification.violations()`
	def __check_eof(self) -> list[str]:
		errs: list[str] = []
		if self.__source.endswith(('\n', '\r')):
			errs.append(f'CODE-1 ({self.__rel}): Remove trailing newline/blank line at EOF (mage2pro/General.md#1.2)')
		return errs
	# @used-by :meth:`NonPyCodeStyleSpecification.violations()`
	def __check_js(self) -> list[str]:
		errs: list[str] = []
		if self.__ext in ('.js', '.mjs'):
			lines, seen_priv_by_scope = (self.__source.splitlines(), {})
			for ln, scope, name in NonPyCodeStyleSpecification.__collect_js_decls(self.__source):
				item_errs, seen_next = NonPyCodeStyleSpecification.__check_js_entry(lines, self.__rel, ln, name, seen_priv_by_scope.get(scope, False))
				seen_priv_by_scope[scope] = seen_next
				errs.extend(item_errs)
		return errs
	# @used-by :meth:`NonPyCodeStyleSpecification.violations()`
	def __check_php_aliases(self) -> list[str]:
		errs: list[str] = []
		rx = NonPyCodeStyleSpecification.__PHTML_UNALIASED_RE if '.phtml' == self.__ext else (NonPyCodeStyleSpecification.__PHP_UNALIASED_RE if '.php' == self.__ext else None)
		if None is not rx and rx.search(self.__source):
			errs.append(f"CODE-2 ({self.__rel}): Assign short uppercase alias to imported classes/interfaces (mage2pro/PHP.md#1.6)")
		return errs
	# @used-by :meth:`Df.Harness.Gate.CodeStylePreToolGate.CodeStylePreToolGate.check()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleStagedGate.CodeStyleStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.SingleCodecAstVisitor.SingleCodecAstVisitor.evaluate_source()`
	# @used-by :meth:`test_tdd_comment_exemption.CommentOnlyExemptionTests.test_auditor_exempts_committed_comment_only_js_from_per_file_issue_url()`
	# @used-by :meth:`test_tdd_mechanical_exemption.MechanicalExemptionTests.test_auditor_and_evaluator_accept_committed_mechanical_diff_and_reject_drift()`
	def violations(self) -> list[str]:
		errs: list[str] = []
		if NonPyCodeStyleSpecification.is_magento_repo(self.__repo_root):
			errs.extend(self.__check_eof())
			errs.extend(self.__check_php_aliases())
			errs.extend(self.__check_js())
		return errs