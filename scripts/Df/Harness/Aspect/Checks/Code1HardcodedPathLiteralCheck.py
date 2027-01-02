# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Aspect.ViolationRatchet import ViolationRatchet
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
from Df.Harness.Path.PathNameContract import PathNameContract as N
import re
# 2027-01-02
# "Enforce polyglot hardcoded path and URL literal ban": https://github.com/dmitry-ai/harness/issues/1718
class Code1HardcodedPathLiteralCheck:
	ASPECT_ID = 'code1.hardcoded_path_literal'
	RULE_REF = 'CODE-1'
	__DATE_FMTS = frozenset({'D/M/Y', 'DD/MM/YYYY', 'M/D/Y', 'MM/DD/YYYY', 'Y/M/D', 'YYYY/MM/DD'})
	__ESC_MAP = {'0': '\x00', '\\': '\\', 'b': '\b', 'f': '\f', 'n': '\n', 'r': '\r', 't': '\t', 'v': '\v'}
	__ESC_RE = re.compile(r'\\(.)')
	__EXEMPT_DIR_PARTS = ('scripts/df/core/lib/fs/path/ds/', 'scripts/df/core/lib/url/')
	__EXEMPT_SUFFIXES = ('code1hardcodedpathliteralcheck.py', 'layout.py', 'magentopathlayout.py', 'magentopathnamecontract.py', 'pathnamecontract.py', 'projectinitializer.py', 'urls.py', 'v3projectauditor.py', 'v3projectmigrator.py')
	__FS_SINGLE_NAMES = frozenset({item.value for item in N} | {'app', 'composer.json', 'composer.lock', 'config.json', 'core-helper-catalog', 'deferred-lock-sync.json', 'di.xml', 'env.php', 'etc', 'idea-inspect', 'idea-inspect-sandbox', 'magento-exemplar-cache', 'magento-exemplar-prime', 'magento-verify-receipts', 'module.xml', 'phpstan', 'phpstan-cache', 'phpstan.neon', 'vendor', 'verify-receipts'})
	__HINT_RE = re.compile(r'[/\\:]|' + '|'.join((re.escape(x) for x in sorted(__FS_SINGLE_NAMES, key=len, reverse=True))), re.IGNORECASE)
	__LEX_EXEMPT_CALLS = frozenset({'RegExp', 'preg_match', 'preg_match_all', 'preg_replace', 'querySelector', 'querySelectorAll', 'xpath'})
	__LEX_FS_FUNCS = frozenset({'File', 'df_cc_path', 'df_cc_path_t', 'file_get_contents', 'file_put_contents', 'fopen', 'readFileSync', 'writeFileSync'})
	__LEX_FS_METHODS = frozenset({('Path', 'of'), ('Paths', 'get'), ('path', 'join'), ('path', 'resolve'), ('posix', 'join'), ('posix', 'resolve'), ('win32', 'join'), ('win32', 'resolve')})
	__MIME_RE = re.compile(r'^(?:application|audio|font|image|message|model|multipart|text|video)/[a-z0-9.+-]+$', re.IGNORECASE)
	__PATH_SEG_RE = re.compile(r'^[^\s=<>;{}|^$?*()"\'`]+$')
	__PHP_SQ_ESC = {"'": "'", '\\': '\\'}
	__PY_EXEMPT_CALLS = frozenset({'compile', 'find', 'findall', 'finditer', 'fullmatch', 'iterfind', 'match', 'search', 'strftime', 'sub', 'xpath'})
	__PY_FS_CALLS = frozenset({'Path', 'PosixPath', 'PurePath', 'PurePosixPath', 'PureWindowsPath', 'WindowsPath', 'df_cc_path', 'df_cc_path_p', 'df_cc_path_t', 'glob', 'joinpath', 'mkdir', 'open', 'rglob', 'with_name'})
	__PY_JOIN_RECVS = frozenset({'ntpath', 'path', 'posixpath'})
	__SUPPORTED_EXTS = frozenset({'.py'}) | NonPyCodeStyleSpecification.PARAM_CHECK_EXTS
	__TEST_FILE_SUFFIXES = ('.test.cjs', '.test.js', '.test.mjs', '.test.ts', '.test.tsx', 'test.php')
	__URL_RE = re.compile(r'^(?:https?|wss?|file)://[^\s\'"]+$', re.IGNORECASE)
	__WIN_DRIVE_RE = re.compile(r'^[A-Za-z]:[/\\].+')
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__non_py_code_style_specs()`
	# @used-by tests/261–280/263.py::T263::t3
	# @used-by tests/261–280/263.py::T263::t4
	# @used-by tests/261–280/263.py::T263::t6
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		rel = NonPyCodeStyleSpecification.rel_for_context(ctx)
		suf = df_path_suffix(rel)
		raw = ctx.raw_text()
		out: tuple[Violation, ...] = ()
		if self.__is_candidate(ctx, rel, suf, raw):
			tree = ctx.py_ast() if '.py' == suf else None
			found = self.__eval_raw(rel, raw, py_tree=tree)
			if found:
				base = self.__resolve_baseline(ctx)
				out = ViolationRatchet.filter_new(found, self.__eval_raw(rel, base)) if None is not base else found
		return out
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.__enclosing_call()`
	@staticmethod
	def __call_target(toks: list[str], j: int) -> tuple[str, str]:
		callee = toks[j - 1] if 0 < j else ''
		recv = toks[j - 3] if 2 < j and toks[j - 2] in ('.', '::', '->') else ''
		return (recv, callee)
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.findings()`
	@classmethod
	def __classify_literal(cls, val: str, in_fs: bool) -> str | None:
		s = val.strip()
		if (not s) or any((ch in s for ch in ('\n', '\r', '\t'))) or s in ('/', '\\'):
			r: str | None = None
		elif cls.__is_hardcoded_url(s):
			r = 'hardcoded URL literal'
		elif in_fs and ('/' not in s) and ('\\' not in s) and s in cls.__FS_SINGLE_NAMES:
			r = 'single-segment path literal in FS context'
		elif cls.__is_multi_seg_path(s):
			r = 'hardcoded path literal'
		else:
			r = None
		return r
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.__extract_lexed()`
	@classmethod
	def __decode_lexed(cls, lang: str, tok: str) -> str:
		body = tok[3:-3] if tok.startswith('"""') and tok.endswith('"""') and 6 <= len(tok) else tok[1:-1]
		if 'php' == lang and "'" == tok[0]:
			r = cls.__ESC_RE.sub(lambda m: cls.__PHP_SQ_ESC.get(m.group(1), m.group(0)), body)
		else:
			r = cls.__ESC_RE.sub(lambda m: cls.__ESC_MAP.get(m.group(1), m.group(1)), body)
		return r
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.__is_lexed_exempt()`
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.__is_lexed_fs_arg()`
	@classmethod
	def __enclosing_call(cls, toks: list[str], idx: int) -> tuple[str, str, bool]:
		depth, in_arr, j = (0, False, idx - 1)
		while 0 <= j:
			t = toks[j]
			if t in (')', ']'):
				depth += 1
			elif 0 < depth:
				depth -= int(t in ('(', '['))
			elif '(' == t:
				break
			elif '[' == t:
				in_arr = True
			j -= 1
		return (*cls.__call_target(toks, j), in_arr)
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.evaluate()`
	@classmethod
	def __eval_raw(cls, rel: str, raw: str, *, py_tree: Any=None) -> tuple[Violation, ...]:
		return tuple((Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=cls.format_message(rel, kind, lit), fingerprint=fp) for fp, kind, lit in cls.findings(rel, raw, py_tree=py_tree)))
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.findings()`
	@classmethod
	def __extract_lexed(cls, norm: str, source: str) -> list[tuple[str, bool]]:
		from Df.Harness.Tdd.CommentDiff import CommentDiff
		lang = CommentDiff.detect_language(norm, content=source)
		lexed = CommentDiff.lex_language(lang, source) if None is not lang else None
		out: list[tuple[str, bool]] = []
		if None is not lang and None is not lexed:
			toks = [t for t in lexed[0] if '\n' != t]
			for i, tok in enumerate(toks):
				if cls.__is_quoted_tok(tok) and (not cls.__is_lexed_exempt(toks, i)):
					out.append((cls.__decode_lexed(lang, tok), cls.__is_lexed_fs_arg(toks, i)))
		return out
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.findings()`
	@classmethod
	def __extract_py(cls, source: str, py_tree: Any) -> list[tuple[str, bool]]:
		import ast
		tree = py_tree
		if None is tree:
			try:
				tree = ast.parse(source)
			except SyntaxError:
				tree = None
		out: list[tuple[str, bool]] = []
		if None is not tree:
			cls.__walk_py(tree, source.splitlines(), False, out)
		return out
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.evaluate()`
	@classmethod
	def __is_candidate(cls, ctx: StageContext, rel: str, suf: str, raw: str) -> bool:
		ok_path = suf in cls.__SUPPORTED_EXTS and (not rel.casefold().startswith(('ꘖ/', 'ꙮ/', '.git/'))) and (not cls.__is_exempt_file(rel))
		return ok_path and None is not cls.__HINT_RE.search(raw) and (not NonPyCodeStyleSpecification.is_upstream_magento_core_file(ctx))
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.__is_candidate()`
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.findings()`
	@classmethod
	def __is_exempt_file(cls, norm_rel: str) -> bool:
		low = Path(str(norm_rel or '')).as_posix().lower()
		is_test = low.startswith(('tests/', 'test/')) or '/tests/' in low or '/test/' in low or low.endswith(cls.__TEST_FILE_SUFFIXES)
		is_core = any((p in low for p in cls.__EXEMPT_DIR_PARTS)) or any((low == sfx or low.endswith(f'/{sfx}') for sfx in cls.__EXEMPT_SUFFIXES))
		return is_test or is_core
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.__classify_literal()`
	@classmethod
	def __is_hardcoded_url(cls, s: str) -> bool:
		low = s.lower()
		return bool(cls.__URL_RE.match(s)) and (not low.startswith('file://$')) and ('w3.org/' not in low)
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.__extract_lexed()`
	@classmethod
	def __is_lexed_exempt(cls, toks: list[str], i: int) -> bool:
		prev = toks[i - 1] if 0 < i else ''
		_, callee, in_arr = cls.__enclosing_call(toks, i)
		is_imp = prev in ('import', 'from', 'export') or callee in ('import', 'require') or (in_arr and callee in ('define', 'require', 'requirejs'))
		return is_imp or callee in cls.__LEX_EXEMPT_CALLS
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.__extract_lexed()`
	@classmethod
	def __is_lexed_fs_arg(cls, toks: list[str], i: int) -> bool:
		recv, callee, in_arr = cls.__enclosing_call(toks, i)
		return (not in_arr) and (callee in cls.__LEX_FS_FUNCS or (recv, callee) in cls.__LEX_FS_METHODS)
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.__classify_literal()`
	@classmethod
	def __is_multi_seg_path(cls, s: str) -> bool:
		if cls.__WIN_DRIVE_RE.match(s):
			r = True
		elif ('/' not in s and '\\' not in s) or any((ch in s for ch in (' ', '\t', '[', '@'))) or '::' in s or '%' in s or s.startswith(('//', '</', '-')) or s.upper() in cls.__DATE_FMTS or bool(cls.__MIME_RE.match(s.split(';', 1)[0])):
			r = False
		else:
			segs = [p for p in s.replace('\\', '/').split('/') if p and p not in ('.', '..')]
			r = 2 <= len(segs) and all((bool(cls.__PATH_SEG_RE.match(p)) for p in segs))
		return r
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.__walk_py_call()`
	@classmethod
	def __is_py_fs_call(cls, node: Any) -> bool:
		name = cls.__py_call_name(node)
		return cls.__py_recv_name(node) in cls.__PY_JOIN_RECVS if 'join' == name else name in cls.__PY_FS_CALLS
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.__walk_py()`
	@staticmethod
	def __is_py_raw_string(lines: list[str], node: Any) -> bool:
		ln = getattr(node, 'lineno', 0)
		col = getattr(node, 'col_offset', 0)
		raw_bytes = lines[ln - 1].encode('utf-8')[col:col + 3] if 1 <= ln <= len(lines) else b''
		prefix = raw_bytes.decode('utf-8', errors='ignore').lower()
		q_idx = next((i for i, ch in enumerate(prefix) if ch in ("'", '"')), -1)
		return 0 < q_idx and 'r' in prefix[:q_idx]
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.__extract_lexed()`
	@staticmethod
	def __is_quoted_tok(tok: str) -> bool:
		return 2 <= len(tok) and tok[0] in ("'", '"', '`') and tok[-1] == tok[0] and ('${' not in tok)
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.__is_py_fs_call()`
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.__walk_py_call()`
	@staticmethod
	def __py_call_name(node: Any) -> str:
		import ast
		fn = node.func
		return fn.id if isinstance(fn, ast.Name) else (fn.attr if isinstance(fn, ast.Attribute) else '')
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.__is_py_fs_call()`
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.__walk_py_call()`
	@staticmethod
	def __py_recv_name(node: Any) -> str:
		import ast
		val = node.func.value if isinstance(node.func, ast.Attribute) else None
		return val.id if isinstance(val, ast.Name) else (val.attr if isinstance(val, ast.Attribute) else '')
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.evaluate()`
	@staticmethod
	def __resolve_baseline(ctx: StageContext) -> str | None:
		base = ctx.baseline_text()
		resolver = ctx.extra.get('git_head_resolver')
		return resolver() if None is base and callable(resolver) else base
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.__extract_py()`
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.__walk_py_call()`
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.__walk_py_children()`
	@classmethod
	def __walk_py(cls, node: Any, lines: list[str], in_fs: bool, out: list[tuple[str, bool]]) -> None:
		import ast
		if isinstance(node, ast.Call):
			cls.__walk_py_call(node, lines, out)
		elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
			cls.__walk_py(node.left, lines, True, out)
			cls.__walk_py(node.right, lines, True, out)
		elif isinstance(node, ast.Subscript):
			cls.__walk_py(node.value, lines, False, out)
			cls.__walk_py(node.slice, lines, False, out)
		elif isinstance(node, ast.Constant) and isinstance(node.value, str) and (not cls.__is_py_raw_string(lines, node)):
			out.append((node.value, in_fs))
		else:
			cls.__walk_py_children(node, lines, in_fs, out)
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.__walk_py()`
	@classmethod
	def __walk_py_call(cls, node: Any, lines: list[str], out: list[tuple[str, bool]]) -> None:
		cls.__walk_py(node.func, lines, False, out)
		name = cls.__py_call_name(node)
		exempt = name in cls.__PY_EXEMPT_CALLS or ('split' == name and 're' == cls.__py_recv_name(node))
		arg_fs = False if exempt else cls.__is_py_fs_call(node)
		for arg in (node.args[1:] if exempt else node.args):
			cls.__walk_py(arg, lines, arg_fs, out)
		for kw in node.keywords:
			if not (exempt and kw.arg in ('path', 'pattern')):
				cls.__walk_py(kw.value, lines, arg_fs, out)
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.__walk_py()`
	@classmethod
	def __walk_py_children(cls, node: Any, lines: list[str], in_fs: bool, out: list[tuple[str, bool]]) -> None:
		import ast
		for ch in ast.iter_child_nodes(node):
			cls.__walk_py(ch, lines, in_fs, out)
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.__eval_raw()`
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.violations()`
	@classmethod
	def findings(cls, rel: str, source: str, *, py_tree: Any=None) -> list[tuple[str, str, str]]:
		norm = Path(str(rel or '')).as_posix()
		suf = df_path_suffix(norm)
		out: list[tuple[str, str, str]] = []
		if norm and source and (not cls.__is_exempt_file(norm)):
			pairs = cls.__extract_py(source, py_tree) if '.py' == suf else cls.__extract_lexed(norm, source)
			for val, in_fs in pairs:
				kind = cls.__classify_literal(val, in_fs)
				if None is not kind:
					lit = val.strip()
					out.append((f'{norm}|{kind}|{lit}', kind, lit))
		return out
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.__eval_raw()`
	# @used-by :meth:`Code1HardcodedPathLiteralCheck.violations()`
	@staticmethod
	def format_message(rel: str, kind: str, lit: str) -> str:
		return f"CODE-1 ({rel}): {kind} '{lit}' prohibited; use PathNameContract/Layout/Urls/df_cc_path constants and composition facades (code1.hardcoded_path_literal)."
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by tests/261–280/263.py::T263::t1
	# @used-by tests/261–280/263.py::T263::t2
	# @used-by tests/261–280/263.py::T263::t3
	# @used-by tests/261–280/263.py::T263::t6
	@classmethod
	def violations(cls, rel: str, source: str) -> list[str]:
		return [cls.format_message(rel, kind, lit) for _, kind, lit in cls.findings(rel, source)]