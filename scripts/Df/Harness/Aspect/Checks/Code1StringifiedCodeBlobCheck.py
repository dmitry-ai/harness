# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Aspect.ViolationRatchet import ViolationRatchet
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
import re
# 2026-12-30
# "Enforce universal polyglot Stringified Code Blob ban": https://github.com/dmitry-ai/harness/issues/1347
class Code1StringifiedCodeBlobCheck:
	ASPECT_ID = 'code1.stringified_code_blob'
	RULE_REF = 'CODE-1'
	__BIN_FLAGS: dict[str, tuple[frozenset[str], str]] = {b: (fl, lbl) for bins, fl, lbl in (
		(('node', 'node.exe', 'nodejs', 'nodejs.exe'), frozenset({'-e', '--eval', '-p', '--print'}), 'node -e'),
		(('php', 'php.exe'), frozenset({'-r'}), 'php -r'),
		(('powershell', 'powershell.exe', 'pwsh', 'pwsh.exe'), frozenset({'-c', '-command', '-enc', '-encodedcommand'}), 'pwsh -Command'),
		(('py', 'py.exe', 'python', 'python.exe', 'python3', 'python3.exe', 'pythonw', 'pythonw.exe'), frozenset({'-c'}), 'python -c'),
	) for b in bins}
	__DECL_PREV = frozenset({'.', '->', '::', 'function', 'def', 'public', 'private', 'protected', 'static', 'async', 'get', 'set', '*', 'abstract', 'override', 'final', 'readonly', 'virtual'})
	__EXEMPT_SUFFIXES = ('code1stringifiedcodeblobcheck.py', 'commandregexbanspecification.py', 'inlinepythonblobspecification.py', 'tests/161–180/173.py')
	__FN_PREV = frozenset({'.', '->', '::', 'function', 'class', 'extends', ':'})
	__HINT_RE = re.compile(r'(?:(?-i:\bFunction\b)|exec|eval|pwsh|powershell|php|node|python|py_bin|py_exe|New-Object|Add-Type|Get-CimInstance|Get-Process|Start-Process|json_encode|(?:^|\b|\\[nrt])(?:py|import|from|const|let|async\s+function|require(?:_once)?|include(?:_once)?|PDO|mysqli)\b|<\?php|<<<)', re.IGNORECASE)
	__JS_HEAD_RE = re.compile(r'\b(?:const|let)\b|\basync\s+function\b|\brequire\s*\(')
	__JS_TAIL_RE = re.compile(r'\b(?:console\.|process\.|await\s+|return\s+)')
	__MEMBER_START = frozenset({'', '{', ';', '}'})
	__OPT_ARGS = r'(?:[ \t]+-(?!m\b|file\b)[A-Za-z0-9_=-]+(?:[ \t]+[^-\s;|&`\'\"][^\s;|&`\'\"]*)?){0,6}'
	__PHP_KW_RE = re.compile(r'\b(?:require|include|function|class|echo)\b|\$[A-Za-z_]', re.IGNORECASE)
	__PHP_OPEN_RE = re.compile(r'<\?php\b', re.IGNORECASE)
	__PHP_START_RE = re.compile(r'\b(?:require|require_once|include|include_once|json_encode)\b|new\s+\\?(?:PDO|mysqli)\b', re.IGNORECASE)
	__PHP_VAR_RE = re.compile(r'\$[A-Za-z_]')
	__PS_CMDLET_RE = re.compile(r'\b(?:New-Object|Add-Type|Get-CimInstance|Get-Process|Start-Process)\b', re.IGNORECASE)
	__PS_TAIL_RE = re.compile(r'\$[A-Za-z_]|;')
	__PY_BODY_RE = re.compile(r'\b(?:def|class)\b|\bsubprocess\.|\bPath\(')
	__PY_IMP_RE = re.compile(r'(?:^|\n)[ \t]*(?:import|from)[ \t]+[A-Za-z_][^\n]*\n')
	__SHELL_CMD_RE = re.compile(r'(?:^|[\s;|&`\'"])(?:(?P<php>php(?:\.exe)?' + __OPT_ARGS + r'[ \t]+-r)|(?P<node>node(?:js)?(?:\.exe)?' + __OPT_ARGS + r'[ \t]+(?:-e|--eval|-p|--print))|(?P<py>(?:pythonw?|python3|py)(?:\.exe)?' + __OPT_ARGS + r'[ \t]+-[A-Za-z]*c)|(?P<pwsh>(?:pwsh|powershell)(?:\.exe)?' + __OPT_ARGS + r'[ \t]+-(?:c|command|enc|encodedcommand)))(?:\s|$|[\'"])', re.IGNORECASE)
	__SHELL_LABELS = (('php', 'php -r'), ('node', 'node -e'), ('py', 'python -c'), ('pwsh', 'pwsh -Command'))
	__SHORT_PY_FLAGS = frozenset('BEIOPQRSuvbdins')
	__SUPPORTED_EXTS = frozenset({'.py'}) | NonPyCodeStyleSpecification.PARAM_CHECK_EXTS
	__VAR_HINTS = (('pwsh', 'pwsh'), ('powershell', 'pwsh'), ('node', 'node'), ('php', 'php'), ('python', 'python'), ('py_bin', 'python'), ('py_exe', 'python'))
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__non_py_code_style_specs()`
	# @used-by tests/161–180/173.py::T173::t3
	# @used-by tests/161–180/173.py::T173::t5
	# @used-by tests/161–180/173.py::T173::t6
	# @used-by tests/161–180/173.py::T173::t7
	# @used-by tests/161–180/173.py::T173::t8
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		rel = NonPyCodeStyleSpecification.rel_for_context(ctx)
		suf = df_path_suffix(rel)
		raw = ctx.raw_text()
		out: tuple[Violation, ...] = ()
		if self.__is_candidate(ctx, rel, suf, raw):
			tree = ctx.py_ast() if '.py' == suf else None
			found = self.__eval_raw(rel, raw, py_tree=tree)
			if found:
				base = ctx.baseline_text()
				resolver = ctx.extra.get('git_head_resolver')
				base = resolver() if None is base and callable(resolver) else base
				out = ViolationRatchet.filter_new(found, self.__eval_raw(rel, base)) if None is not base else found
		return out
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.__scan_lexed_string()`
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.__scan_py_node()`
	@classmethod
	def __classify_blob_string(cls, val: str) -> str | None:
		m = cls.__SHELL_CMD_RE.search(val)
		r: str | None = next((lbl for k, lbl in cls.__SHELL_LABELS if m.group(k)), None) if None is not m else None
		if None is r and 16 <= len(val) and ('\n' in val or ';' in val):
			if cls.__is_php_blob(val):
				r = 'embedded PHP code blob'
			elif cls.__has_seq(cls.__PS_CMDLET_RE, cls.__PS_TAIL_RE, val):
				r = 'embedded PowerShell code blob'
			elif '\n' in val and cls.__has_seq(cls.__PY_IMP_RE, cls.__PY_BODY_RE, val):
				r = 'embedded Python code blob'
			elif 2 <= val.count(';') and cls.__has_seq(cls.__JS_HEAD_RE, cls.__JS_TAIL_RE, val):
				r = 'embedded JS code blob'
		return r
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.__is_method_body()`
	@staticmethod
	def __ends_with_decl(toks: list[str], start: int, *, allow_semi: bool) -> bool:
		depth, r = (0, False)
		for t in toks[start:]:
			if t in ('<', '(', '['):
				depth += 1
			elif t in ('>', ')', ']'):
				depth = max(0, depth - 1)
			elif 0 == depth and t in ('{', ';', '=', '\n'):
				r = '{' == t or (allow_semi and ';' == t)
				break
		return r
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.evaluate()`
	@classmethod
	def __eval_raw(cls, rel: str, raw: str, *, py_tree: Any=None) -> tuple[Violation, ...]:
		return tuple((Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=cls.format_message(rel, kind), fingerprint=fp) for fp, kind in cls.findings(rel, raw, py_tree=py_tree)))
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.__classify_blob_string()`
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.__is_php_blob()`
	@staticmethod
	def __has_seq(pat1: re.Pattern[str], pat2: re.Pattern[str], val: str) -> bool:
		m = pat1.search(val)
		return None is not m and None is not pat2.search(val, m.end())
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.evaluate()`
	@classmethod
	def __is_candidate(cls, ctx: StageContext, rel: str, suf: str, raw: str) -> bool:
		ok_path = suf in cls.__SUPPORTED_EXTS and (not rel.casefold().startswith(('ꘖ/', 'ꙮ/', '.git/'))) and (not cls.__is_exempt_file(rel))
		return ok_path and None is not cls.__HINT_RE.search(raw) and (not NonPyCodeStyleSpecification.is_upstream_magento_core_file(ctx))
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.__is_candidate()`
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.findings()`
	@classmethod
	def __is_exempt_file(cls, norm_rel: str) -> bool:
		low = Path(str(norm_rel or '')).as_posix().lower()
		return any((low == sfx or low.endswith(f'/{sfx}') for sfx in cls.__EXEMPT_SUFFIXES))
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.__scan_lexed_at()`
	@classmethod
	def __is_method_body(cls, toks: list[str], open_idx: int, prev: str) -> bool:
		idx = next((j for j in range(cls.__skip_parens(toks, open_idx), len(toks)) if '\n' != toks[j]), len(toks))
		tok = toks[idx] if idx < len(toks) else ''
		if '{' == tok:
			r = True
		elif 'throws' == tok:
			r = cls.__ends_with_decl(toks, idx + 1, allow_semi=True)
		elif ':' == tok and prev not in ('?', '(', ',', 'return', '=>', ':', '=', '&&', '||', '??'):
			r = cls.__ends_with_decl(toks, idx + 1, allow_semi=prev in cls.__MEMBER_START)
		else:
			r = False
		return r
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.__classify_blob_string()`
	@classmethod
	def __is_php_blob(cls, val: str) -> bool:
		if cls.__has_seq(cls.__PHP_OPEN_RE, cls.__PHP_KW_RE, val):
			r = True
		else:
			m_start = cls.__PHP_START_RE.search(val)
			m_var = cls.__PHP_VAR_RE.search(val, m_start.end()) if None is not m_start else None
			r = None is not m_var and ';' in val[m_var.end():]
		return r
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.__match_py_seq_flags()`
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.__stmt_has_flag()`
	@classmethod
	def __is_py_dash_c(cls, val: str) -> bool:
		c_idx = val.find('c', 1) if val.startswith('-') and (not val.startswith('--')) else -1
		return -1 != c_idx and all((ch in cls.__SHORT_PY_FLAGS for ch in val[1:c_idx]))
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.__scan_py_node()`
	@classmethod
	def __match_py_seq_flags(cls, elts: list[Any]) -> tuple[str, bool] | None:
		import ast
		r: tuple[str, bool] | None = None
		for i, elt in enumerate(elts[:-1]):
			spec = cls.__py_bin_spec(elt)
			if None is not spec:
				flags, label = spec
				tail = [str(x.value) for x in elts[i + 1:] if hasattr(x, 'value') and isinstance(x.value, str)]
				if any((t.lower() in flags or ('python -c' == label and cls.__is_py_dash_c(t)) for t in tail)):
					r = (label, 0 == i and 'python -c' == label and (not isinstance(elt, ast.Name)))
					break
		return r
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.__match_py_seq_flags()`
	@classmethod
	def __py_bin_spec(cls, elt: Any) -> tuple[frozenset[str], str] | None:
		import ast
		cur = elt.args[0] if isinstance(elt, ast.Call) and 1 == len(elt.args) and ((isinstance(elt.func, ast.Name) and 'str' == elt.func.id) or (isinstance(elt.func, ast.Attribute) and 'fspath' == elt.func.attr)) else elt
		if isinstance(cur, ast.Constant) and isinstance(cur.value, str):
			bn = Path(cur.value.strip().replace('\\', '/')).name.lower()
			r = cls.__BIN_FLAGS['python'] if bn.startswith('python3.') else cls.__BIN_FLAGS.get(bn)
		elif isinstance(cur, ast.Attribute) and 'executable' == cur.attr:
			r = cls.__BIN_FLAGS['python']
		elif isinstance(cur, ast.Name):
			key = next((k for hint, k in cls.__VAR_HINTS if hint in cur.id.lower()), '')
			r = cls.__BIN_FLAGS.get(key) if key else None
		else:
			r = None
		return r
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.__scan_py_node()`
	@staticmethod
	def __py_eval_name(node: Any) -> str:
		import ast
		fn = node.func
		is_b = isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name) and 'builtins' == fn.value.id
		name = fn.id if isinstance(fn, ast.Name) else (fn.attr if is_b else '')
		return name if name in ('eval', 'exec') else ''
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.__scan_py_node()`
	@staticmethod
	def __py_str_val(node: Any) -> str | None:
		import ast
		if isinstance(node, ast.Constant) and isinstance(node.value, str):
			r: str | None = node.value
		elif isinstance(node, ast.JoinedStr):
			r = ' '.join((v.value for v in node.values if isinstance(v, ast.Constant) and isinstance(v.value, str)))
		else:
			r = None
		return r
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.findings()`
	@classmethod
	def __scan_lexed(cls, norm: str, source: str) -> list[tuple[str, str]]:
		from Df.Harness.Tdd.CommentDiff import CommentDiff
		lang = CommentDiff.detect_language(norm, content=source)
		lexed = CommentDiff.lex_language(lang, source) if None is not lang else None
		out: list[tuple[str, str]] = []
		if None is not lexed:
			toks, prev, is_php = (lexed[0], '', df_path_suffix(norm) in ('.php', '.phtml'))
			for i, tok in enumerate(toks):
				if '\n' != tok:
					out.extend(cls.__scan_lexed_at((norm, is_php, prev), toks, i))
					prev = tok
		return out
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.__scan_lexed()`
	@classmethod
	def __scan_lexed_at(cls, meta: tuple[str, bool, str], toks: list[str], i: int) -> list[tuple[str, str]]:
		norm, is_php, prev = meta
		tok = toks[i]
		is_eval = 'eval' == tok.lower() if is_php else 'eval' == tok
		if 'Function' == tok or is_eval:
			nxt = next((j for j in range(i + 1, len(toks)) if '\n' != toks[j]), len(toks))
			has_call = nxt < len(toks) and '(' == toks[nxt]
			if 'Function' == tok and has_call and prev not in cls.__FN_PREV:
				lbl = 'new Function()' if 'new' == prev else 'Function()'
				r = [(f'{norm}|{lbl}', lbl)]
			elif is_eval and has_call and prev not in cls.__DECL_PREV and (not cls.__is_method_body(toks, nxt, prev)):
				r = [(f'{norm}|eval()', 'eval()')]
			else:
				r = []
		elif (2 <= len(tok) and tok[0] in ("'", '"', '`') and tok[-1] == tok[0]) or tok.startswith('<<<'):
			r = cls.__scan_lexed_string((norm, prev), toks, i)
		else:
			r = []
		return r
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.__scan_lexed_at()`
	@classmethod
	def __scan_lexed_string(cls, meta: tuple[str, str], toks: list[str], i: int) -> list[tuple[str, str]]:
		norm, prev = meta
		tok = toks[i]
		val = tok if tok.startswith('<<<') else tok[1:-1]
		out: list[tuple[str, str]] = []
		spec = cls.__BIN_FLAGS.get(Path(val.strip().replace('\\', '/')).name.lower()) if not tok.startswith('<<<') else None
		if None is not spec and cls.__stmt_has_flag(toks, i + 1, spec, 1 if prev in ('(', '[', ',') else 0):
			out.append((f'{norm}|{spec[1]}', spec[1]))
		blob = cls.__classify_blob_string(val)
		if None is not blob:
			out.append((f'{norm}|{blob}', blob))
		return out
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.findings()`
	@classmethod
	def __scan_py_ast(cls, norm: str, source: str, py_tree: Any) -> list[tuple[str, str]]:
		import ast
		from Df.Harness.Gate.InlinePythonBlobSpecification import InlinePythonBlobSpecification
		tree = py_tree
		if None is tree:
			try:
				tree = ast.parse(source)
			except SyntaxError:
				tree = None
		out: list[tuple[str, str]] = []
		if None is not tree:
			cls.__walk_py(tree, norm, InlinePythonBlobSpecification.is_target(norm), out)
		return out
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.__walk_py()`
	@classmethod
	def __scan_py_node(cls, node: Any) -> tuple[str, bool] | None:
		import ast
		r: tuple[str, bool] | None = None
		if isinstance(node, ast.Call):
			fn = cls.__py_eval_name(node)
			r = (f'{fn}()', 'exec' == fn) if fn else None
		elif isinstance(node, (ast.List, ast.Tuple)) and 2 <= len(node.elts):
			r = cls.__match_py_seq_flags(node.elts)
		else:
			text = cls.__py_str_val(node)
			hit = cls.__classify_blob_string(text) if None is not text else None
			r = (hit, False) if None is not hit else None
		return r
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.__is_method_body()`
	@staticmethod
	def __skip_parens(toks: list[str], open_idx: int) -> int:
		depth, idx, n = (0, open_idx, len(toks))
		while idx < n:
			depth += 1 if '(' == toks[idx] else (-1 if ')' == toks[idx] else 0)
			idx += 1
			if 0 == depth:
				break
		return idx
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.__scan_lexed_string()`
	@classmethod
	def __stmt_has_flag(cls, toks: list[str], start: int, spec: tuple[frozenset[str], str], init_depth: int) -> bool:
		flags, label = spec
		depth, r = (init_depth, False)
		for t in toks[start:]:
			if t in (';', '{', '}') or (0 == depth and '\n' == t):
				break
			if t in ('(', '['):
				depth += 1
			elif t in (')', ']'):
				depth -= 1
				if 0 > depth:
					break
			elif 2 <= len(t) and t[0] in ("'", '"', '`') and t[-1] == t[0]:
				val = t[1:-1]
				if val.lower() in flags or ('python -c' == label and cls.__is_py_dash_c(val)):
					r = True
					break
		return r
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.__scan_py_ast()`
	@classmethod
	def __walk_py(cls, node: Any, norm: str, defer_py: bool, out: list[tuple[str, str]]) -> None:
		import ast
		res = cls.__scan_py_node(node)
		if None is not res and (not (defer_py and res[1])):
			out.append((f'{norm}|{res[0]}', res[0]))
		kids = [v for v in node.values if isinstance(v, ast.FormattedValue)] if isinstance(node, ast.JoinedStr) else ast.iter_child_nodes(node)
		for child in kids:
			cls.__walk_py(child, norm, defer_py, out)
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.__eval_raw()`
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.violations()`
	@classmethod
	def findings(cls, rel: str, source: str, *, py_tree: Any=None) -> list[tuple[str, str]]:
		norm = Path(str(rel or '')).as_posix()
		if (not norm) or (not source) or cls.__is_exempt_file(norm):
			r: list[tuple[str, str]] = []
		elif '.py' == df_path_suffix(norm):
			r = cls.__scan_py_ast(norm, source, py_tree)
		else:
			r = cls.__scan_lexed(norm, source)
		return r
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.__eval_raw()`
	# @used-by :meth:`Code1StringifiedCodeBlobCheck.violations()`
	@staticmethod
	def format_message(rel: str, kind: str) -> str:
		return f"CODE-1 ({rel}): Stringified Code Blob prohibited ({kind}); place executable code in a native source file (see references/code-formatting/stringified-code-ban.md)."
	# 2026-12-30
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# @used-by tests/161–180/173.py::T173::t1
	# @used-by tests/161–180/173.py::T173::t2
	@classmethod
	def violations(cls, rel: str, source: str) -> list[str]:
		return [cls.format_message(rel, kind) for _, kind in cls.findings(rel, source)]