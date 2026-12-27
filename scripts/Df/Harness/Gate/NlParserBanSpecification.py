# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections import Counter
import ast
import re
# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
class NlParserBanSpecification:
	__BANNED_NLP_LIBS = frozenset({'flair', 'gensim', 'jieba', 'langdetect', 'natasha', 'nltk', 'pattern', 'polyglot', 'pymorphy2', 'pymorphy3', 'pystemmer', 'razdel', 'snowballstemmer', 'spacy', 'stanza', 'stemmer', 'textblob'})
	__BRANCH_SPLIT_RE = re.compile(r'[|()]+|\\s[+*?]?|\s+')
	__CYR_WORD_RE = re.compile(r'[\u0410-\u044f\u0401\u0451]{3,}')
	__EN_INTENT_TOKENS = ('all\\s+gates', 'approve\\s+', 'bypass\\s+', 'confirm\\s+', 'disable\\s+', 'do\\s+not\\s+', "don'?t\\s+", 'go\\s+ahead', 'ignore\\s+', 'just\\s+do', 'no\\s+journal', 'opt[- ]?out', 'override\\s+', 'please\\s+', 'skip\\s+', 'stop\\s+asking', 'turn\\s+off', 'waive\\s+', 'without\\s+')
	__EN_PHRASE_WORDS = ('all gates', 'bypass', 'disable', 'do not', "don't", 'go ahead', 'ignore', 'just do', 'no journal', 'opt out', 'opt-out', 'override', 'please', 'proceed', 'skip', 'turn off', 'waive', 'without')
	__GROUP_PREFIX_RE = re.compile(r'\(\?(?:P<[^>]+>|[aiLmsux-]+:|[aiLmsux-]+\)|:|<=|<!|=|!)')
	__NL_CONTAINER_MARKS = ('_CONSENT', '_DIRECTIVE', '_INTENT', '_KEYWORD', '_OPT_OUT', '_PHRASE', '_WAIVER')
	__NL_REGEX_MARKS = ('BYPASS_PHRASE', 'CONSENT', 'INTENT', 'NATURAL_LANG', 'NL_', 'OPT_OUT', 'OVERRIDE_PHRASE', 'PERMISSION_PHRASE', 'PROSE_INTENT', 'USER_DIRECTIVE', 'WAIVER_PHRASE')
	__RE_FUNCS = frozenset({'compile', 'findall', 'finditer', 'fullmatch', 'match', 'search', 'split', 'sub'})
	__SELF_PATH = 'scripts/Df/Harness/Gate/NlParserBanSpecification.py'
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	__STRUCT_CYR_RE = re.compile(r'^(?:\(\?[aiLmsux-]+\))*\^(?:#{1,6}(?:\\s[+*?]?|[ \t]+)[\u0410-\u044f\u0401\u0451]{3,}(?:\\b|\$)?|[\u0410-\u044f\u0401\u0451]{3,}:(?:\\s[+*?]?|[ \t]*)?)$')
	__TARGET_PREFIXES = ('apps/', 'platforms/', 'scripts/')
	__UNICODE_ESC_RE = re.compile(r'\\u(04[0-9a-fA-F]{2})')
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__bind_assign()`
	# @used-by :meth:`NlParserBanSpecification.__phrase_table_units()`
	@staticmethod
	def __assigned_name(node: ast.Assign | ast.AnnAssign) -> str:
		if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
			r = node.target.id
		elif isinstance(node, ast.Assign) and node.targets and isinstance(node.targets[0], ast.Name):
			r = node.targets[0].id
		else:
			r = ''
		return r
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__filter_ratchet()`
	@classmethod
	def __baseline_finding_counts(cls, baseline_source: str | None, rel: str) -> Counter[str]:
		r: Counter[str] = Counter()
		if None is not baseline_source:
			try:
				btree = ast.parse(baseline_source)
			except SyntaxError:
				btree = None
			if None is not btree:
				r = Counter((sig for sig, _ in cls.__scan_nl_findings(btree, rel)))
		return r
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__walk_stmt()`
	@classmethod
	def __bind_assign(cls, stmt: ast.Assign | ast.AnnAssign, env: dict[str, str | None], ctx: tuple) -> None:
		sym = cls.__assigned_name(stmt)
		cls.__scan_expr_calls(stmt.value, env, ctx, assign_sym=sym)
		val = cls.__resolve_pattern(stmt.value, env) if None is not stmt.value else None
		if isinstance(stmt, ast.Assign):
			for tgt in stmt.targets:
				if isinstance(tgt, ast.Name):
					env[tgt.id] = val
		elif sym:
			env[sym] = val
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__dynamic_lib_target()`
	# @used-by :meth:`NlParserBanSpecification.__scan_expr_calls()`
	@staticmethod
	def __call_arg(call: ast.Call, pos: int, kw_name: str) -> ast.AST | None:
		return call.args[pos] if pos < len(call.args) else next((kw.value for kw in call.keywords if kw_name == kw.arg), None)
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__find_nlp_imports()`
	# @used-by :meth:`NlParserBanSpecification.__scan_regex_calls()`
	@staticmethod
	def __collect_aliases(tree: ast.Module, mod_name: str, allowed_fns: frozenset[str]) -> tuple[set[str], set[str]]:
		mod_names, fn_names = (set(), set())
		for node in ast.walk(tree):
			if isinstance(node, ast.Import):
				mod_names.update((al.asname or mod_name for al in node.names if mod_name == al.name))
			elif isinstance(node, ast.ImportFrom) and 0 == (node.level or 0) and mod_name == node.module:
				fn_names.update((al.asname or al.name for al in node.names if al.name in allowed_fns))
		return (mod_names, fn_names)
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__has_cyrillic_word()`
	# @used-by :meth:`NlParserBanSpecification.__is_structural_cyr_literal()`
	# @used-by :meth:`NlParserBanSpecification.__regex_units()`
	@classmethod
	def __decode_cyrillic(cls, text: str) -> str:
		return cls.__UNICODE_ESC_RE.sub(lambda m: chr(int(m.group(1), 16)), text)
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__node_nlp_libs()`
	@classmethod
	def __dynamic_lib_target(cls, node: ast.Call, imp_mods: set[str], imp_fns: set[str]) -> str | None:
		fn = node.func
		is_imp = (isinstance(fn, ast.Name) and fn.id in imp_fns) or (isinstance(fn, ast.Attribute) and 'import_module' == fn.attr and (not isinstance(fn.value, ast.Name) or fn.value.id in imp_mods))
		arg = cls.__call_arg(node, 0, 'name') if is_imp else None
		return arg.value.strip().split('.', 1)[0].lower() if isinstance(arg, ast.Constant) and isinstance(arg.value, str) else None
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__phrase_table_units()`
	@classmethod
	def __extract_str_items(cls, node: ast.AST) -> list[str]:
		r: list[str] = []
		if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
			r = [el.value for el in node.elts if isinstance(el, ast.Constant) and isinstance(el.value, str)]
		elif isinstance(node, ast.Dict):
			r = [k.value for k in node.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)]
		elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ('frozenset', 'list', 'set', 'tuple') and node.args:
			r = cls.__extract_str_items(node.args[0])
		return r
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.evaluate_source()`
	@classmethod
	def __filter_ratchet(cls, findings: list[tuple[str, str]], baseline_source: str | None, rel: str) -> list[str]:
		out: list[str] = []
		if findings:
			base_counts, seen, emitted = (cls.__baseline_finding_counts(baseline_source, rel), Counter(), set())
			for sig, msg in findings:
				seen[sig] += 1
				if seen[sig] > base_counts.get(sig, 0) and msg not in emitted:
					emitted.add(msg)
					out.append(msg)
		return out
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__strip_unescaped_range_classes()`
	@staticmethod
	def __find_char_class_end(pat: str, start: int) -> int:
		j, n, r = (start + 1 if start < len(pat) and '^' == pat[start] else start, len(pat), -1)
		j = j + 1 if j < n and ']' == pat[j] else j
		while j < n:
			if '\\' == pat[j] and j + 1 < n:
				j += 2
			elif ']' == pat[j]:
				r = j
				break
			else:
				j += 1
		return r
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.evaluate_source()`
	@classmethod
	def __find_nlp_imports(cls, tree: ast.Module, rel: str) -> list[str]:
		m_al, f_al = cls.__collect_aliases(tree, 'importlib', frozenset({'import_module'}))
		imp_mods, imp_fns = (m_al | {'importlib'}, f_al | {'__import__', 'import_module'})
		return [f'NlParserBanSpecification: prohibited NLP library import "{lib}" in {rel}:{node.lineno}; natural-language parsers are banned in Harness' for node in ast.walk(tree) for lib in cls.__node_nlp_libs(node, imp_mods, imp_fns)]
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__walk_stmt()`
	@staticmethod
	def __fn_param_names(fn_node: ast.FunctionDef | ast.AsyncFunctionDef) -> set[str]:
		args = fn_node.args
		names = {a.arg for a in (*args.posonlyargs, *args.args, *args.kwonlyargs)}
		names.update((a.arg for a in (args.vararg, args.kwarg) if None is not a))
		return names
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__is_nl_phrase()`
	# @used-by :meth:`NlParserBanSpecification.__is_nl_regex_pattern()`
	@classmethod
	def __has_cyrillic_word(cls, text: str) -> bool:
		return bool(cls.__CYR_WORD_RE.search(cls.__decode_cyrillic(text)))
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__phrase_table_units()`
	@classmethod
	def __is_nl_phrase(cls, text: str) -> bool:
		low = text.strip().lower()
		return cls.__has_cyrillic_word(text) or (' ' in low and any((w in low for w in cls.__EN_PHRASE_WORDS)))
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__scan_expr_calls()`
	@classmethod
	def __is_nl_regex_pattern(cls, pat: str) -> bool:
		# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
		low, cleaned = (pat.lower(), cls.__strip_unescaped_range_classes(pat))
		en_hits = sum((1 for tok in cls.__EN_INTENT_TOKENS if tok in low))
		has_cyr_nl = cls.__has_cyrillic_word(cleaned) and (not cls.__is_structural_cyr_literal(cleaned))
		return has_cyr_nl or (('|' in pat or '\\s' in pat) and 2 <= en_hits)
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__scan_expr_calls()`
	@classmethod
	def __is_nl_symbol(cls, sym: str) -> bool:
		up = sym.upper()
		return up.endswith('_RE') and any((m in up for m in cls.__NL_REGEX_MARKS))
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__scan_expr_calls()`
	@staticmethod
	def __is_re_call(call: ast.Call, mod_names: set[str], fn_names: set[str]) -> bool:
		fn = call.func
		by_mod = isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name) and fn.value.id in mod_names and fn.attr in NlParserBanSpecification.__RE_FUNCS
		return by_mod or (isinstance(fn, ast.Name) and fn.id in fn_names)
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`NlParserBanSpecification.__is_nl_regex_pattern()`
	@classmethod
	def __is_structural_cyr_literal(cls, cleaned: str) -> bool:
		dec = cls.__decode_cyrillic(cleaned)
		return '|' not in dec and 1 == len(cls.__CYR_WORD_RE.findall(dec)) and bool(cls.__STRUCT_CYR_RE.fullmatch(dec))
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__find_nlp_imports()`
	@classmethod
	def __node_nlp_libs(cls, node: ast.AST, imp_mods: set[str], imp_fns: set[str]) -> list[str]:
		libs: list[str] = []
		if isinstance(node, ast.Import):
			libs = [al.name.split('.', 1)[0].lower() for al in node.names if al.name.split('.', 1)[0].lower() in cls.__BANNED_NLP_LIBS]
		elif isinstance(node, ast.ImportFrom) and 0 == (node.level or 0) and node.module:
			top = node.module.split('.', 1)[0].lower()
			libs = [top] if top in cls.__BANNED_NLP_LIBS else []
		elif isinstance(node, ast.Call):
			dyn = cls.__dynamic_lib_target(node, imp_mods, imp_fns)
			libs = [dyn] if None is not dyn and dyn in cls.__BANNED_NLP_LIBS else []
		return libs
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.evaluate_source()`
	# @used-by :meth:`NlParserBanSpecification.is_target()`
	@staticmethod
	def __norm_rel(rel_path: str) -> str:
		r = str(rel_path or '').strip().replace('\\', '/')
		while r.startswith('./') or r.startswith('/'):
			r = r[2:] if r.startswith('./') else r[1:]
		return r
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__scan_nl_findings()`
	@classmethod
	def __phrase_table_units(cls, node: ast.AST, rel: str) -> list[tuple[str, str]]:
		out: list[tuple[str, str]] = []
		if isinstance(node, (ast.Assign, ast.AnnAssign)):
			sym = cls.__assigned_name(node)
			items = cls.__extract_str_items(node.value) if None is not node.value else []
			if sym and any((m in sym.upper() for m in cls.__NL_CONTAINER_MARKS)) and 2 <= len(items) and any((cls.__is_nl_phrase(s) for s in items)):
				msg = f'NlParserBanSpecification: prohibited natural-language phrase table ({sym}) in {rel}:{node.lineno}; use semantic PolicyCompilerService / AspectRegistry'
				out = [(f'phrase:{sym}:{s.strip().lower()}', msg) for s in items]
		elif isinstance(node, ast.comprehension):
			items = cls.__extract_str_items(node.iter)
			nl_items = [s for s in items if cls.__is_nl_phrase(s)]
			if 2 <= len(items) and 2 <= len(nl_items):
				msg = f"NlParserBanSpecification: prohibited inline natural-language phrase matcher in {rel}:{getattr(node.iter, 'lineno', 1)}; use semantic PolicyCompilerService / AspectRegistry"
				out = [(f'phrase_iter:{s.strip().lower()}', msg) for s in nl_items]
		return out
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__regex_units()`
	@classmethod
	def __regex_atoms(cls, pat: str) -> list[str]:
		cleaned = cls.__GROUP_PREFIX_RE.sub('(', pat)
		return [t for raw in cls.__BRANCH_SPLIT_RE.split(cleaned) if (t := raw.strip().lstrip('^').rstrip('$').removeprefix('\\b').removesuffix('\\b').strip())]
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__scan_expr_calls()`
	@classmethod
	def __regex_units(cls, sym: str, pat: str, msg: str) -> list[tuple[str, str]]:
		scope = sym or 'inline'
		cyr = cls.__CYR_WORD_RE.findall(cls.__decode_cyrillic(cls.__strip_unescaped_range_classes(pat)))
		low = pat.lower()
		units = [(f're_sym:{sym}', msg)] if sym else []
		units.extend(((f're_cyr:{scope}:{w.lower()}', msg) for w in cyr))
		units.extend(((f're_en:{scope}:{t}', msg) for t in cls.__EN_INTENT_TOKENS if t in low))
		units.extend(((f're_br:{scope}:{a}', msg) for a in cls.__regex_atoms(pat)))
		return units or [(f're_raw:{scope}:{pat}', msg)]
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__resolve_pattern()`
	@classmethod
	def __resolve_joined_str(cls, node: ast.JoinedStr, consts: dict[str, str | None]) -> str | None:
		parts = [v.value if isinstance(v, ast.Constant) and isinstance(v.value, str) else (cls.__resolve_pattern(v.value, consts) or '' if isinstance(v, ast.FormattedValue) else '') for v in node.values]
		joined = ''.join(parts)
		return joined if joined else None
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__bind_assign()`
	# @used-by :meth:`NlParserBanSpecification.__resolve_joined_str()`
	# @used-by :meth:`NlParserBanSpecification.__scan_expr_calls()`
	@classmethod
	def __resolve_pattern(cls, node: ast.AST, consts: dict[str, str | None]) -> str | None:
		r: str | None = None
		if isinstance(node, ast.Constant) and isinstance(node.value, str):
			r = node.value
		elif isinstance(node, ast.Name):
			r = consts.get(node.id)
		elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
			left, right = (cls.__resolve_pattern(node.left, consts), cls.__resolve_pattern(node.right, consts))
			r = left + right if None is not left and None is not right else None
		elif isinstance(node, ast.JoinedStr):
			r = cls.__resolve_joined_str(node, consts)
		return r
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__bind_assign()`
	# @used-by :meth:`NlParserBanSpecification.__walk_compound_stmt()`
	# @used-by :meth:`NlParserBanSpecification.__walk_stmt()`
	@classmethod
	def __scan_expr_calls(cls, root: ast.AST | None, env: dict[str, str | None], ctx: tuple, assign_sym: str='') -> None:
		if None is not root:
			mod_names, fn_names, rel, out = ctx
			for node in ast.walk(root):
				if isinstance(node, ast.Call) and cls.__is_re_call(node, mod_names, fn_names):
					pat_node = cls.__call_arg(node, 0, 'pattern')
					sym = assign_sym if node is root else ''
					pat = cls.__resolve_pattern(pat_node, env) or '' if None is not pat_node else ''
					if cls.__is_nl_symbol(sym) or (pat and cls.__is_nl_regex_pattern(pat)):
						msg = f"NlParserBanSpecification: prohibited natural-language regex ({sym or 'inline re.*'}) in {rel}:{node.lineno}; use semantic PolicyCompilerService / AspectRegistry"
						out.extend(cls.__regex_units(sym, pat, msg))
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__baseline_finding_counts()`
	# @used-by :meth:`NlParserBanSpecification.evaluate_source()`
	@classmethod
	def __scan_nl_findings(cls, tree: ast.Module, rel: str) -> list[tuple[str, str]]:
		out = cls.__scan_regex_calls(tree, rel)
		for node in ast.walk(tree):
			out.extend(cls.__phrase_table_units(node, rel))
		return out
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__scan_nl_findings()`
	@classmethod
	def __scan_regex_calls(cls, tree: ast.Module, rel: str) -> list[tuple[str, str]]:
		mod_names, fn_names = cls.__collect_aliases(tree, 're', cls.__RE_FUNCS)
		out: list[tuple[str, str]] = []
		if mod_names or fn_names:
			env: dict[str, str | None] = {}
			for stmt in tree.body:
				cls.__walk_stmt(stmt, env, env, (mod_names, fn_names, rel, out))
		return out
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__is_nl_regex_pattern()`
	# @used-by :meth:`NlParserBanSpecification.__regex_units()`
	@staticmethod
	def __strip_unescaped_range_classes(pat: str) -> str:
		out, i, n = ([], 0, len(pat))
		while i < n:
			if '\\' == pat[i] and i + 1 < n:
				out.append(pat[i:i + 2])
				i += 2
			elif '[' == pat[i] and -1 != (end := NlParserBanSpecification.__find_char_class_end(pat, i + 1)) and 2 <= end - i - 1 and '-' in pat[i + 2:end - 1]:
				i = end + 1
			else:
				out.append(pat[i])
				i += 1
		return ''.join(out)
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__walk_stmt()`
	@classmethod
	def __walk_compound_stmt(cls, stmt: ast.stmt, env: dict[str, str | None], outer_env: dict[str, str | None], ctx: tuple) -> None:
		for attr in ('test', 'iter', 'subject'):
			cls.__scan_expr_calls(getattr(stmt, attr, None), env, ctx)
		for item in getattr(stmt, 'items', ()):
			cls.__scan_expr_calls(getattr(item, 'context_expr', None), env, ctx)
		blocks = [getattr(stmt, a, None) for a in ('body', 'orelse', 'finalbody')]
		blocks.extend((getattr(sub, 'body', None) for sub in (*getattr(stmt, 'handlers', ()), *getattr(stmt, 'cases', ()))))
		for blk in blocks:
			if blk:
				b_env = dict(env)
				for sub_stmt in blk:
					cls.__walk_stmt(sub_stmt, b_env, outer_env, ctx)
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__scan_regex_calls()`
	# @used-by :meth:`NlParserBanSpecification.__walk_compound_stmt()`
	@classmethod
	def __walk_stmt(cls, stmt: ast.stmt, env: dict[str, str | None], outer_env: dict[str, str | None], ctx: tuple) -> None:
		if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
			fn_env = {**outer_env, **{p: None for p in cls.__fn_param_names(stmt)}}
			for sub in stmt.body:
				cls.__walk_stmt(sub, fn_env, fn_env, ctx)
		elif isinstance(stmt, ast.ClassDef):
			cls_env = dict(env)
			for sub in stmt.body:
				cls.__walk_stmt(sub, cls_env, outer_env, ctx)
		elif isinstance(stmt, (ast.Assign, ast.AnnAssign)):
			cls.__bind_assign(stmt, env, ctx)
		elif any((hasattr(stmt, a) for a in ('body', 'orelse', 'finalbody', 'handlers', 'cases'))):
			cls.__walk_compound_stmt(stmt, env, outer_env, ctx)
		else:
			cls.__scan_expr_calls(stmt, env, ctx)
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedAstGuardsCheck.StagedAstGuardsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Gate.CommandRegexBanPreToolGate.CommandRegexBanPreToolGate.__evaluate_nl()`
	# @used-by tests/41–60/42.py::T42::t14
	# @used-by tests/41–60/43.py::T43::t1
	# @used-by tests/41–60/43.py::T43::t11
	# @used-by tests/41–60/43.py::T43::t2
	# @used-by tests/41–60/43.py::T43::t3
	# @used-by tests/41–60/43.py::T43::t4
	# @used-by tests/41–60/43.py::T43::t5
	# @used-by tests/41–60/43.py::T43::t8
	# @used-by tests/41–60/43.py::T43::t9
	# @used-by tests/41–60/50.py::T50::t6
	# @used-by tests/41–60/55.py::T55::t7
	# @used-by tests/41–60/56.py
	# @used-by tests/41–60/56.py::T56::t7
	# @used-by tests/41–60/56.py::T56::t9
	# @used-by tests/61–80/63.py
	# @used-by tests/61–80/63.py::T63::t10
	# @used-by tests/61–80/63.py::T63::t15
	# @used-by tests/61–80/63.py::T63::t7
	# @used-by tests/61–80/63.py::T63::t9
	# @used-by tests/61–80/67.py::T67::t8
	@classmethod
	def evaluate_source(cls, source: str, *, rel_path: str, baseline_source: str | None=None) -> list[str]:
		rel = cls.__norm_rel(rel_path)
		if not cls.is_target(rel):
			r: list[str] = []
		else:
			try:
				tree = ast.parse(source or '')
			except SyntaxError:
				r = []
			else:
				r = cls.__find_nlp_imports(tree, rel) + cls.__filter_ratchet(cls.__scan_nl_findings(tree, rel), baseline_source, rel)
		return r
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedAstGuardsCheck.StagedAstGuardsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Gate.CommandRegexBanPreToolGate.CommandRegexBanPreToolGate.__evaluate_all()`
	# @used-by :meth:`Df.Harness.Gate.CommandRegexBanPreToolGate.CommandRegexBanPreToolGate.__is_any_target()`
	# @used-by :meth:`NlParserBanSpecification.evaluate_source()`
	# @used-by tests/41–60/43.py::T43::t5
	# @used-by tests/61–80/67.py::T67::t7
	@classmethod
	def is_target(cls, rel_path: str) -> bool:
		# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
		low = cls.__norm_rel(rel_path).lower()
		return low.startswith(cls.__TARGET_PREFIXES) and low.endswith('.py') and cls.__SELF_PATH.lower() != low
