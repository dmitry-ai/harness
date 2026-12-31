# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections import Counter
# 2026-12-27
# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
# https://github.com/dmitry-ai/harness/issues/1085
from Df.Harness.Gate.NlPatternResolver import NlPatternResolver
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
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# 2026-12-29
	# "Harden NlPatternResolver AST coverage in NlParserBanSpecification":
	# https://github.com/dmitry-ai/harness/issues/1215
	__RU_CTX_DIRECTIVE_RE = re.compile(r'(?:без|не)(?:\s+|\\s[+*?]?)(?:гейт|журнал|проверк)')
	__RU_DIRECTIVE_STEMS = ('выключ', 'давай', 'делай', 'игнор', 'исправь', 'исправля', 'обойд', 'обход', 'отключ', 'отмени', 'отменя', 'подтвер', 'пожалуйста', 'проверяй', 'продолжай', 'продолжи', 'пропуст', 'разреш', 'сделай', 'соглас', 'спрашивай')
	__SELF_PATH = 'scripts/Df/Harness/Gate/NlParserBanSpecification.py'
	__TARGET_PREFIXES = ('apps/', 'platforms/', 'scripts/')
	__UNESCAPED_PIPE_RE = re.compile(r'(?<!\\)(?:\\\\)*\|')
	# 2026-12-31
	# "Decode printable Unicode escapes in NlParserBanSpecification ratchet signatures":
	# https://github.com/dmitry-ai/harness/issues/1510
	__UNICODE_ESC_RE = re.compile(r'(\\+)(?:u([0-9a-fA-F]{4})|U([0-9a-fA-F]{8}))')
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
	# @used-by :meth:`NlParserBanSpecification.__has_cyrillic_word()`
	# @used-by :meth:`NlParserBanSpecification.__has_ru_directive()`
	# @used-by :meth:`NlParserBanSpecification.__is_nl_regex_pattern()`
	# @used-by :meth:`NlParserBanSpecification.__regex_units()`
	@classmethod
	def __decode_cyrillic(cls, text: str) -> str:
		# 2026-12-31
		# "Decode printable Unicode escapes in NlParserBanSpecification ratchet signatures":
		# https://github.com/dmitry-ai/harness/issues/1510
		return cls.__UNICODE_ESC_RE.sub(lambda m: m.group(1)[:-1] + chr(cp) if 1 == len(m.group(1)) % 2 and 0x80 <= (cp := int(m.group(2) or m.group(3), 16)) <= 0x10FFFF and not (0xD800 <= cp <= 0xDFFF) else m.group(0), text)
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__node_nlp_libs()`
	@classmethod
	def __dynamic_lib_target(cls, node: ast.Call, imp_mods: set[str], imp_fns: set[str]) -> str | None:
		fn = node.func
		is_imp = (isinstance(fn, ast.Name) and fn.id in imp_fns) or (isinstance(fn, ast.Attribute) and 'import_module' == fn.attr and (not isinstance(fn.value, ast.Name) or fn.value.id in imp_mods))
		# 2026-12-27
		# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
		# https://github.com/dmitry-ai/harness/issues/1085
		arg = NlPatternResolver.call_arg(node, 0, 'name') if is_imp else None
		return arg.value.strip().split('.', 1)[0].lower() if isinstance(arg, ast.Constant) and isinstance(arg.value, str) else None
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
		# 2026-12-27
		# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
		# https://github.com/dmitry-ai/harness/issues/1085
		m_al, f_al = NlPatternResolver.collect_aliases(tree, frozenset({'importlib'}), frozenset({'import_module'}))
		imp_mods, imp_fns = (m_al | {'importlib'}, f_al | {'__import__', 'import_module'})
		return [f'NlParserBanSpecification: prohibited NLP library import "{lib}" in {rel}:{node.lineno}; natural-language parsers are banned in Harness' for node in ast.walk(tree) for lib in cls.__node_nlp_libs(node, imp_mods, imp_fns)]
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__is_nl_phrase()`
	@classmethod
	def __has_cyrillic_word(cls, text: str) -> bool:
		return bool(cls.__CYR_WORD_RE.search(cls.__decode_cyrillic(text)))
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :meth:`NlParserBanSpecification.__is_directive_phrase()`
	# @used-by :meth:`NlParserBanSpecification.__is_nl_regex_pattern()`
	@classmethod
	def __has_ru_directive(cls, text: str) -> bool:
		low = cls.__decode_cyrillic(text).lower()
		# 2026-12-29
		# "Harden NlPatternResolver AST coverage in NlParserBanSpecification":
		# https://github.com/dmitry-ai/harness/issues/1215
		return any((stem in low for stem in cls.__RU_DIRECTIVE_STEMS)) or bool(cls.__RU_CTX_DIRECTIVE_RE.search(low))
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :meth:`NlParserBanSpecification.__scan_nl_findings()`
	@classmethod
	def __is_directive_phrase(cls, text: str) -> bool:
		low = text.strip().lower()
		return cls.__has_ru_directive(text) or (' ' in low and any((w in low for w in cls.__EN_PHRASE_WORDS)))
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__scan_nl_findings()`
	@classmethod
	def __is_nl_phrase(cls, text: str) -> bool:
		low = text.strip().lower()
		return cls.__has_cyrillic_word(text) or (' ' in low and any((w in low for w in cls.__EN_PHRASE_WORDS)))
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__scan_nl_findings()`
	@classmethod
	def __is_nl_regex_pattern(cls, pat: str) -> bool:
		# 2026-12-27
		# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
		# https://github.com/dmitry-ai/harness/issues/1085
		low, dec = (pat.lower(), cls.__decode_cyrillic(cls.__strip_unescaped_range_classes(pat)))
		en_hits = sum((1 for tok in cls.__EN_INTENT_TOKENS if tok in low))
		cyr_words = cls.__CYR_WORD_RE.findall(dec)
		# 2026-12-29
		# "Harden NlPatternResolver AST coverage in NlParserBanSpecification":
		# https://github.com/dmitry-ai/harness/issues/1215
		has_pipe = bool(cls.__UNESCAPED_PIPE_RE.search(dec))
		has_cyr_nl = bool(cyr_words) and (has_pipe or cls.__has_ru_directive(dec))
		return has_cyr_nl or ((bool(cls.__UNESCAPED_PIPE_RE.search(pat)) or '\\s' in pat) and 2 <= en_hits)
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__scan_nl_findings()`
	@classmethod
	def __is_nl_symbol(cls, sym: str) -> bool:
		up = sym.upper()
		return up.endswith('_RE') and any((m in up for m in cls.__NL_REGEX_MARKS))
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
	# @used-by :meth:`NlParserBanSpecification.__regex_units()`
	@classmethod
	def __regex_atoms(cls, pat: str) -> list[str]:
		cleaned = cls.__GROUP_PREFIX_RE.sub('(', pat)
		return [t for raw in cls.__BRANCH_SPLIT_RE.split(cleaned) if (t := raw.strip().lstrip('^').rstrip('$').removeprefix('\\b').removesuffix('\\b').strip())]
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__scan_nl_findings()`
	@classmethod
	def __regex_units(cls, sym: str, pat: str, msg: str) -> list[tuple[str, str]]:
		scope = sym or 'inline'
		# 2026-12-31
		# "Decode printable Unicode escapes in NlParserBanSpecification ratchet signatures":
		# https://github.com/dmitry-ai/harness/issues/1510
		dec = cls.__decode_cyrillic(pat)
		cyr = cls.__CYR_WORD_RE.findall(cls.__strip_unescaped_range_classes(dec))
		low = dec.lower()
		units = [(f're_sym:{sym}', msg)] if sym else []
		units.extend(((f're_cyr:{scope}:{w.lower()}', msg) for w in cyr))
		units.extend(((f're_en:{scope}:{t}', msg) for t in cls.__EN_INTENT_TOKENS if t in low))
		units.extend(((f're_br:{scope}:{a}', msg) for a in cls.__regex_atoms(dec)))
		return units or [(f're_raw:{scope}:{dec}', msg)]
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`NlParserBanSpecification.__baseline_finding_counts()`
	# @used-by :meth:`NlParserBanSpecification.evaluate_source()`
	@classmethod
	def __scan_nl_findings(cls, tree: ast.Module, rel: str) -> list[tuple[str, str]]:
		# 2026-12-27
		# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
		# https://github.com/dmitry-ai/harness/issues/1085
		events = NlPatternResolver.collect_events(tree)
		out: list[tuple[str, str]] = []
		for ln, sym, pat in events['re_calls']:
			if cls.__is_nl_symbol(sym) or (pat and cls.__is_nl_regex_pattern(pat)):
				msg = f"NlParserBanSpecification: prohibited natural-language regex ({sym or 'inline re.*'}) in {rel}:{ln}; use semantic PolicyCompilerService / AspectRegistry"
				out.extend(cls.__regex_units(sym, pat, msg))
		for ln, sym, items in events['named_seqs']:
			if any((m in sym.upper() for m in cls.__NL_CONTAINER_MARKS)) and 2 <= len(items) and any((cls.__is_nl_phrase(s) for s in items)):
				msg = f'NlParserBanSpecification: prohibited natural-language phrase table ({sym}) in {rel}:{ln}; use semantic PolicyCompilerService / AspectRegistry'
				out.extend(((f'phrase:{sym}:{s.strip().lower()}', msg) for s in items))
		for ln, items in (*events['iter_seqs'], *events['affix_calls']):
			nl_items = [s for s in items if cls.__is_directive_phrase(s)]
			if 2 <= len(items) and 2 <= len(nl_items):
				msg = f'NlParserBanSpecification: prohibited inline natural-language phrase matcher in {rel}:{ln}; use semantic PolicyCompilerService / AspectRegistry'
				out.extend(((f'phrase_iter:{s.strip().lower()}', msg) for s in nl_items))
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
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedAstGuardsCheck.StagedAstGuardsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Gate.CommandRegexBanPreToolGate.CommandRegexBanPreToolGate.__evaluate_nl()`
	# @used-by tests/41–60/42.py::T42::t14
	# @used-by tests/41–60/43.py::T43::t1
	# @used-by tests/41–60/43.py::T43::t11
	# @used-by tests/41–60/43.py::T43::t12
	# @used-by tests/41–60/43.py::T43::t13
	# @used-by tests/41–60/43.py::T43::t14
	# @used-by tests/41–60/43.py::T43::t15
	# @used-by tests/41–60/43.py::T43::t16
	# @used-by tests/41–60/43.py::T43::t17
	# @used-by tests/41–60/43.py::T43::t18
	# @used-by tests/41–60/43.py::T43::t2
	# @used-by tests/41–60/43.py::T43::t3
	# @used-by tests/41–60/43.py::T43::t4
	# @used-by tests/41–60/43.py::T43::t5
	# @used-by tests/41–60/43.py::T43::t8
	# @used-by tests/41–60/43.py::T43::t9
	# @used-by tests/41–60/50.py::T50::t16
	# @used-by tests/41–60/50.py::T50::t6
	# @used-by tests/41–60/55.py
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
	# @used-by tests/81–100/100.py
	# @used-by tests/81–100/100.py::T100::t11
	# @used-by tests/81–100/100.py::T100::t12
	# @used-by tests/81–100/100.py::T100::t13
	# @used-by tests/81–100/100.py::T100::t14
	# @used-by tests/81–100/98.py
	# @used-by tests/81–100/98.py::T98::t5
	# @used-by tests/81–100/98.py::T98::t8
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