# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Tdd.CommentDiff import CommentDiff
from Df.Harness.Tdd.CommentScanners import CommentScanners
from Df.Harness.lib.grounding_md import dfh_mask_fenced_lines
import ast
import difflib
import io
import re
import tokenize
# 2026-12-27
# "Strip comments from DiffPlanePuritySpecification contract tokens"
# https://github.com/dmitry-ai/harness/issues/1060
class DiffContractTokenExtractor:
	__BT_IDENT_RE = re.compile(r'\b[A-Z][A-Za-z0-9_]{3,}\b')
	__BT_SPAN_RE = re.compile(r'`([^`\r\n]+)`')
	__CAMEL_RE = re.compile(r'\b(?:[A-Z][a-z0-9]+[A-Z][A-Za-z0-9]*|[a-z][a-z0-9]*[A-Z][A-Za-z0-9]*)\b')
	__CLI_FLAG_RE = re.compile(r'(?<![A-Za-z0-9_-])--[a-z][a-z0-9]*(?:-[a-z0-9]+)+(?![A-Za-z0-9_-])')
	__COMPOUND_RE = re.compile(r'\b(?:_+[A-Za-z][A-Za-z0-9_]{3,}|[A-Za-z_][A-Za-z0-9_.:-]*[_.:-][A-Za-z0-9_.:-]*)\b')
	__C_LIKE_LANGS = frozenset({'c', 'cpp', 'csharp', 'css', 'go', 'groovy', 'hcl', 'java', 'javascript', 'kotlin', 'less', 'objc', 'php', 'proto', 'rust', 'scala', 'scss', 'swift', 'typescript', 'zig'})
	__DASH_LANGS = frozenset({'lua', 'sql'})
	__GENERIC_STEMS = frozenset({'__init__', 'base', 'client', 'common', 'config', 'core', 'helpers', 'index', 'init', 'main', 'models', 'server', 'service', 'test', 'types', 'util', 'utils'})
	__HASH_LANGS = frozenset({'awk', 'cmake', 'dockerfile', 'graphql', 'hcl', 'justfile', 'makefile', 'perl', 'php', 'powershell', 'ruby', 'sed', 'shell', 'tcl'})
	__HTML_BLK_RE = re.compile(r'^ {0,3}<!--')
	__HYPHEN_CMD_RE = re.compile(r'[a-z]{2,}(?:-[a-z]{2,})+')
	__NESTED_BLK_LANGS = frozenset({'kotlin', 'rust', 'scala', 'swift'})
	__QUOTED_CMD_RE = re.compile(r"""['"]([a-z]{2,}(?:-[a-z]{2,})+)['"]""")
	__STOP_IDENTS = frozenset({
		'False', 'None', 'Path', 'True', '__init__', 'bool', 'dict', 'elif', 'else', 'from', 'import', 'isinstance', 'list', 'pass', 'return', 'self', 'tuple', 'with',
	})
	__UPPER_RE = re.compile(r'\b[A-Z][A-Z0-9_]{3,}\b')
	__URL_RE = re.compile(r'https?://[^\s<>)\]`"\']+', re.I)
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :meth:`DiffContractTokenExtractor.extract_contract_tokens()`
	@classmethod
	def __add_compound_tokens(cls, toks: set[str], text: str, *, allow_hyphen_lower: bool=False) -> None:
		for tok in cls.__COMPOUND_RE.findall(text):
			if cls.__is_compound_allowed(tok, allow_hyphen_lower=allow_hyphen_lower):
				toks.add(tok)
				if '.' in tok:
					cls.__add_dotted_segments(toks, tok)
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :meth:`DiffContractTokenExtractor.__add_compound_tokens()`
	@classmethod
	def __add_dotted_segments(cls, toks: set[str], tok: str) -> None:
		parts = tok.strip('.').split('.')
		if 2 <= len(parts) and all(parts):
			if cls.__is_contract_ident(parts[-1], allow_pascal=3 <= len(parts)):
				toks.add(parts[-1])
			if 2 == len(parts) and parts[1][:1].islower() and cls.__is_contract_ident(parts[0], allow_pascal=True):
				toks.add(parts[0])
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :meth:`DiffContractTokenExtractor.__strip_inline_html_comments()`
	@classmethod
	def __advance_code_span(cls, para: str, start: int) -> int:
		j, n = (start, len(para))
		while j < n and '`' == para[j]:
			j += 1
		close = cls.__find_exact_ticks(para, j, j - start)
		return close if 0 <= close else j
	# 2026-12-28
	# "Extract enclosing module and class multiline AST assignments in DiffContractTokenExtractor":
	# https://github.com/dmitry-ai/harness/issues/1172
	# @used-by :meth:`DiffContractTokenExtractor.__collect_scope_assigns()`
	@staticmethod
	def __assign_target_names(stmt: ast.Assign | ast.AnnAssign) -> list[str]:
		tgts = stmt.targets if isinstance(stmt, ast.Assign) else (stmt.target,)
		return [nm for tgt in tgts if (nm := tgt.id if isinstance(tgt, ast.Name) else (tgt.attr if isinstance(tgt, ast.Attribute) else ''))]
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :meth:`DiffContractTokenExtractor.__blank_polyglot()`
	@staticmethod
	def __blank_comment_span(src: str, start: int, end: int) -> str:
		return ''.join(('\n' if '\n' == ch else ' ' for ch in src[start:end]))
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :meth:`DiffContractTokenExtractor.strip_code_comments()`
	@classmethod
	def __blank_polyglot(cls, src: str, lang: str) -> str:
		out: list[str] = []
		i, n = (0, len(src))
		if src.startswith('#!') and lang in cls.__HASH_LANGS:
			nl = src.find('\n')
			i = n if -1 == nl else nl + 1
			out.append(src[:i])
		while i < n:
			nxt, is_cmt = cls.__scan_polyglot_step(src, i, lang)
			if nxt <= i:
				out.append(src[i])
				i += 1
			else:
				out.append(cls.__blank_comment_span(src, i, nxt) if is_cmt else src[i:nxt])
				i = nxt
		return ''.join(out)
	# 2026-12-28
	# "Extract enclosing module and class multiline AST assignments in DiffContractTokenExtractor":
	# https://github.com/dmitry-ai/harness/issues/1172
	# @used-by :meth:`DiffContractTokenExtractor.ast_defs_on_lines()`
	@classmethod
	def __collect_scope_assigns(cls, stmts: list[ast.stmt], changed: set[int], out: set[str]) -> None:
		for stmt in stmts:
			if isinstance(stmt, ast.ClassDef):
				cls.__collect_scope_assigns(stmt.body, changed, out)
			elif isinstance(stmt, (ast.Assign, ast.AnnAssign)) and isinstance((ln := getattr(stmt, 'lineno', None)), int):
				end = getattr(stmt, 'end_lineno', ln)
				if any((ln <= c <= (end if isinstance(end, int) else ln) for c in changed)):
					out.update((nm for nm in cls.__assign_target_names(stmt) if cls.__is_contract_ident(nm, allow_pascal=True)))
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :meth:`DiffContractTokenExtractor.__advance_code_span()`
	@staticmethod
	def __find_exact_ticks(text: str, start: int, run_len: int) -> int:
		i, n, r = (start, len(text), -1)
		while i < n:
			if '`' == text[i]:
				j = i
				while j < n and '`' == text[j]:
					j += 1
				if j - i == run_len:
					r = j
					break
				i = j
			else:
				i += 1
		return r
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :meth:`DiffContractTokenExtractor.__add_compound_tokens()`
	@classmethod
	def __is_compound_allowed(cls, tok: str, *, allow_hyphen_lower: bool=False) -> bool:
		clean = str(tok or '').strip('.:-_')
		if 4 > len(clean) or clean in cls.__STOP_IDENTS or tok in cls.__STOP_IDENTS or (not any((ch.isalpha() for ch in clean))):
			r = False
		elif '-' in clean and clean.islower() and (not any((ch in clean for ch in ('_', ':', '.')))):
			r = allow_hyphen_lower and bool(cls.__HYPHEN_CMD_RE.fullmatch(clean))
		else:
			r = True
		return r
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :meth:`DiffContractTokenExtractor.__add_dotted_segments()`
	# @used-by :meth:`DiffContractTokenExtractor.__collect_scope_assigns()`
	# @used-by :meth:`DiffContractTokenExtractor.ast_defs_on_lines()`
	# @used-by :meth:`DiffContractTokenExtractor.extract_contract_tokens()`
	# @used-by :meth:`DiffContractTokenExtractor.stem_token()`
	@classmethod
	def __is_contract_ident(cls, tok: str, *, allow_pascal: bool=False) -> bool:
		clean = str(tok or '').strip('.:-_')
		if 4 > len(clean) or clean in cls.__STOP_IDENTS or tok in cls.__STOP_IDENTS:
			r = False
		elif any((ch in tok for ch in ('_', ':', '.'))) and any((ch.isalpha() for ch in clean)):
			r = True
		else:
			r = bool(cls.__CAMEL_RE.search(clean) or cls.__UPPER_RE.fullmatch(clean)) or (allow_pascal and clean[:1].isupper())
		return r
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :meth:`DiffContractTokenExtractor.ast_defs_on_lines()`
	@staticmethod
	def __node_ident_on_lines(node: ast.AST, changed: set[int]) -> str:
		ln = getattr(node, 'lineno', None)
		end = getattr(node, 'end_lineno', ln)
		if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and isinstance(ln, int):
			r = node.name if any((ln <= c <= (end if isinstance(end, int) else ln) for c in changed)) else ''
		elif isinstance(node, ast.Attribute) and isinstance(ln, int) and ln in changed:
			r = node.attr
		else:
			r = ''
		return r
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :meth:`DiffContractTokenExtractor.__scan_polyglot_step()`
	@classmethod
	def __scan_comment_start(cls, src: str, i: int, lang: str) -> int:
		r = -1
		if lang in cls.__C_LIKE_LANGS and src.startswith('//', i):
			r = CommentScanners.scan_line_comment(src, i)
		elif (lang in cls.__C_LIKE_LANGS or 'sql' == lang or 'sfc' == lang) and src.startswith('/*', i):
			r = CommentScanners.scan_block_comment(src, i, '/*', '*/', nested=lang in cls.__NESTED_BLK_LANGS)
		elif lang in cls.__HASH_LANGS and '#' == src[i]:
			r = CommentScanners.scan_line_comment(src, i)
		elif 'powershell' == lang and src.startswith('<#', i):
			r = CommentScanners.scan_block_comment(src, i, '<#', '#>')
		elif 'sfc' == lang and src.startswith('<!--', i):
			r = CommentScanners.scan_block_comment(src, i, '<!--', '-->')
		elif 'lua' == lang and src.startswith('--[[', i):
			r = CommentScanners.scan_block_comment(src, i, '--[[', ']]')
		elif lang in cls.__DASH_LANGS and src.startswith('--', i):
			r = CommentScanners.scan_line_comment(src, i)
		return r
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :meth:`DiffContractTokenExtractor.__blank_polyglot()`
	@classmethod
	def __scan_polyglot_step(cls, src: str, i: int, lang: str) -> tuple[int, bool]:
		ch = src[i]
		if 'csharp' == lang and src.startswith('@"', i):
			end = CommentScanners.scan_quoted(src, i + 1, '"', backslash=False, doubled=True)
			r = (end if end > i else i + 2, False)
		elif ch in ('"', "'") or ('`' == ch and lang in ('go', 'javascript', 'typescript')):
			end = CommentScanners.scan_quoted(src, i, ch, backslash='sql' != lang, doubled='sql' == lang, allow_nl='`' == ch)
			r = (end if end > i else i + 1, False)
		else:
			c_end = cls.__scan_comment_start(src, i, lang)
			r = (c_end, True) if c_end > i else (i, False)
		return r
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :meth:`DiffContractTokenExtractor.strip_doc_noise()`
	@classmethod
	def __strip_inline_html_comments(cls, para: str) -> str:
		out: list[str] = []
		i, n = (0, len(para))
		while i < n:
			if '\\' == para[i] and i + 1 < n and para[i + 1] in ('\\', '`'):
				out.append(para[i:i + 2])
				i += 2
			elif '`' == para[i]:
				nxt = cls.__advance_code_span(para, i)
				out.append(para[i:nxt])
				i = nxt
			elif para.startswith('<!--', i) and 0 <= (end := para.find('-->', i + 4)):
				out.append(' ')
				i = end + 3
			else:
				out.append(para[i])
				i += 1
		return ''.join(out)
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :meth:`DiffContractTokenExtractor.strip_code_comments()`
	@staticmethod
	def __strip_py_comments(source: str) -> str:
		out, last_ln = ((source or '').splitlines(), 0)
		try:
			for tok in tokenize.generate_tokens(io.StringIO(source or '').readline):
				last_ln = max(last_ln, tok.start[0])
				if tokenize.COMMENT == tok.type and 1 <= tok.start[0] <= len(out):
					out[tok.start[0] - 1] = out[tok.start[0] - 1][:tok.start[1]].rstrip()
		except (IndentationError, tokenize.TokenError):
			for idx in range(max(0, last_ln - 1), len(out)):
				if out[idx].lstrip().startswith('#'):
					out[idx] = ''
		return '\n'.join(out)
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :meth:`Df.Harness.Git.DiffPlanePuritySpecification.DiffPlanePuritySpecification.__prod_contract_tokens()`
	# @used-by tests/81–100/86.py::T86::t10
	@classmethod
	def ast_defs_on_lines(cls, source: str, changed: set[int]) -> set[str]:
		try:
			tree = ast.parse(source or '') if changed else None
		except SyntaxError:
			tree = None
		out: set[str] = set()
		if None is not tree:
			for node in ast.walk(tree):
				name = cls.__node_ident_on_lines(node, changed)
				if name and cls.__is_contract_ident(name, allow_pascal=True):
					out.add(name)
			# 2026-12-28
			# "Extract enclosing module and class multiline AST assignments in DiffContractTokenExtractor":
			# https://github.com/dmitry-ai/harness/issues/1172
			cls.__collect_scope_assigns(tree.body, changed, out)
		return out
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :meth:`Df.Harness.Git.DiffPlanePuritySpecification.DiffPlanePuritySpecification.__extract_doc_tokens()`
	# @used-by :meth:`Df.Harness.Git.DiffPlanePuritySpecification.DiffPlanePuritySpecification.__prod_contract_tokens()`
	@staticmethod
	def diff_line_spans(old_txt: str | None, new_txt: str | None) -> tuple[set[int], set[int], str]:
		old_l = (old_txt or '').splitlines() if None is not old_txt else []
		new_l = (new_txt or '').splitlines() if None is not new_txt else []
		old_idx, new_idx, lines = (set(), set(), [])
		for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, old_l, new_l).get_opcodes():
			if 'equal' != tag:
				old_idx.update(range(i1 + 1, i2 + 1))
				new_idx.update(range(j1 + 1, j2 + 1))
				lines.extend((*old_l[i1:i2], *new_l[j1:j2]))
		return (old_idx, new_idx, '\n'.join(lines))
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :meth:`Df.Harness.Git.DiffPlanePuritySpecification.DiffPlanePuritySpecification.__extract_doc_tokens()`
	# @used-by :meth:`Df.Harness.Git.DiffPlanePuritySpecification.DiffPlanePuritySpecification.__prod_contract_tokens()`
	@classmethod
	def extract_contract_tokens(cls, text: str, *, include_backticks: bool=False) -> set[str]:
		cleaned = cls.__URL_RE.sub('', text)
		toks: set[str] = set()
		cls.__add_compound_tokens(toks, cleaned)
		for tok in (*cls.__CAMEL_RE.findall(cleaned), *cls.__UPPER_RE.findall(cleaned)):
			if cls.__is_contract_ident(tok):
				toks.add(tok)
		if include_backticks:
			for span in cls.__BT_SPAN_RE.findall(cleaned):
				toks.update(cls.__CLI_FLAG_RE.findall(span))
				cls.__add_compound_tokens(toks, span, allow_hyphen_lower=True)
				toks.update((m for m in cls.__BT_IDENT_RE.findall(span) if cls.__is_contract_ident(m, allow_pascal=True)))
		else:
			toks.update(cls.__CLI_FLAG_RE.findall(cleaned), cls.__QUOTED_CMD_RE.findall(cleaned))
		return toks
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :meth:`Df.Harness.Git.DiffPlanePuritySpecification.DiffPlanePuritySpecification.__prod_contract_tokens()`
	@classmethod
	def stem_token(cls, stem: str) -> str | None:
		ok = stem.lower() not in cls.__GENERIC_STEMS and cls.__is_contract_ident(stem, allow_pascal=True)
		return stem if ok else None
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :meth:`Df.Harness.Git.DiffPlanePuritySpecification.DiffPlanePuritySpecification.__prod_contract_tokens()`
	# @used-by :meth:`Df.Harness.Git.DiffPlanePuritySpecification.DiffPlanePuritySpecification.__script_references_prod()`
	@classmethod
	def strip_code_comments(cls, rel: str, source: str | None) -> tuple[str | None, bool]:
		if None is source:
			r: tuple[str | None, bool] = (None, False)
		else:
			lang = CommentDiff.detect_language(rel, content=source)
			if 'python' == lang:
				r = (cls.__strip_py_comments(source), True)
			elif None is not lang:
				r = (cls.__blank_polyglot(source, lang), False)
			else:
				r = (source, False)
		return r
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :meth:`Df.Harness.Git.DiffPlanePuritySpecification.DiffPlanePuritySpecification.__extract_doc_tokens()`
	@classmethod
	def strip_doc_noise(cls, text: str) -> str:
		out, para, in_html = ([], [], False)
		for _, ln, fenced in dfh_mask_fenced_lines(text or ''):
			if fenced or (not ln.strip()) or in_html or bool(cls.__HTML_BLK_RE.match(ln)):
				if para:
					out.append(cls.__strip_inline_html_comments('\n'.join(para)))
					para.clear()
				if fenced or (not ln.strip()):
					out.append(ln)
				else:
					out.append('')
					in_html = '-->' not in ln
			else:
				para.append(ln)
		if para:
			out.append(cls.__strip_inline_html_comments('\n'.join(para)))
		return cls.__URL_RE.sub('', '\n'.join(out))