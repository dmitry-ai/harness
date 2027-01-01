# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import ast
import re
# 2026-12-29
# "Enforce semantic unit-test quality gate and exempt one-shot Magento DataPatches":
# https://github.com/dmitry-ai/harness/issues/1235
class TestMeaningfulnessSpecification:
	MAX_PATCHES_PER_TEST = 9
	__CONFIG_FILES = frozenset({'paths.json', 'runtime.json'})
	# 2027-01-01
	# "Reject newly added import-time side effects in Python test modules":
	# https://github.com/dmitry-ai/harness/issues/1634
	__IMPORT_SIDE_EFFECT_ATTRS = frozenset({'dfh_replace_bytes', 'makedirs', 'mkdir', 'mkdtemp', 'open', 'prepare_package', 'read_bytes', 'read_text', 'remove', 'replace', 'replace_bytes', 'rmdir', 'rmtree', 'touch', 'unlink', 'write_bytes', 'write_text'})
	__IMPORT_SIDE_EFFECT_NAMES = frozenset({'dfh_replace_bytes', 'mkdtemp', 'open', 'replace_bytes'})
	__JS_LINT_RE = re.compile(r'(?:readdirSync\s*\(\s*__dirname\s*\)[\s\S]{0,400}\.(?:js|cjs|mjs|ts|tsx)[\'"][\s\S]{0,400}readFileSync|readFileSync\s*\(\s*path\.join\s*\(\s*__dirname\b[^)\n]*\.(?:js|cjs|mjs|ts|tsx|ps1|vbs)[\'"][\s\S]{0,200}(?:\.split\s*\(|assert\.(?:match|doesNotMatch)|\.includes\s*\())')
	__PATCH_ROOTS = frozenset({'mock.patch', 'patch', 'unittest.mock.patch'})
	__PATCH_SUBS = frozenset({'dict', 'multiple', 'object'})
	# 2027-01-01
	# "Reject PHP private SUT mangling in TestMeaningfulnessSpecification":
	# https://github.com/dmitry-ai/harness/issues/1620
	__PHP_ARG_TOK_RE = re.compile(r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"|[()[\]{},]")
	__PHP_BIND_TO_RE = re.compile(r'->\s*bindTo\s*\(', re.I)
	__PHP_DP_RE = re.compile(r'(?:Setup\\Patch\\Data\\|DataPatchInterface\b|AdapterInterface[\s\S]{0,2000}strpos\s*\(\s*\$sql\b)')
	__PHP_LINT_RE = re.compile(r'file_get_contents\s*\([^)\n]*(?:__DIR__|dirname\s*\(\s*__DIR__)[^)\n]*\$[^)\n]*\)(?:[\s\S]{0,400}\.php[\'"][\s\S]{0,200}(?:assertMatchesRegularExpression|assertStringContainsString|preg_match|strpos)|[\s\S]{0,400}(?:assertMatchesRegularExpression|assertStringContainsString|preg_match|strpos)[\s\S]{0,200}\.php[\'"])|file_get_contents\s*\([^)\n]*(?:__DIR__|dirname\s*\(\s*__DIR__)[^)\n]*\.php[\'"][^)\n]*\)[\s\S]{0,400}(?:assertMatchesRegularExpression|assertStringContainsString|preg_match|strpos)')
	# 2027-01-01
	# "Reject PHP private SUT mangling in TestMeaningfulnessSpecification":
	# https://github.com/dmitry-ai/harness/issues/1620
	__PHP_MASK_CHAR_RE = re.compile(r'[^\n]')
	__PHP_OM_RE = re.compile(r'(?i)^\\?(?:Magento\\Framework\\App\\)?ObjectManager$')
	__PHP_REFL_SET_RE = re.compile(r'(?is)->\s*getMethod\s*\([\s\S]{0,400}->\s*(?:setAccessible|invoke|invokeArgs|getClosure)\s*\(')
	__PHP_STRIP_RE = re.compile(r"<<<[ \t]*(['\"]?)([A-Za-z_]\w*)\1\r?\n[\s\S]*?\r?\n[ \t]*\2\b|'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"|(//[^\n]*|#(?!\[)[^\n]*|/\*[\s\S]*?\*/)")
	__PHP_USE_ITEM_RE = re.compile(r'(?i)^\\?([A-Za-z_][A-Za-z0-9_\\]*)(?:\s+as\s+([A-Za-z_][A-Za-z0-9_]*))?$')
	__PHP_USE_RE = re.compile(r'(?is)(?:^|[;{}]|<\?(?:php)?)\s*use\s+(?!function\b|const\b|\()([^;{}]+(?:\{[^}]+\})?)(?=;)')
	__PRIV_MANGLE_RE = re.compile(r'(?:^|\.)_[A-Z][A-Za-z0-9]*__[A-Za-z0-9_]+$')
	__REPO_ANCHORS = frozenset({'HARNESS_CODE', 'HARNESS_META', 'PRIMARY', 'PRIMARY_AGENTS_DIR', 'REPO_ROOT', 'SCRIPTS', 'SCRIPTS_DIR', 'SCRIPT_DIR', '__file__'})
	__TEMP_RE = re.compile(r'(?i)\b(?:tmp|temp|tmpdir|tmp_path|mkdtemp|fixture|sandbox|TemporaryDirectory)\b')
	# 2027-01-01
	# "Reject newly added import-time side effects in Python test modules":
	# https://github.com/dmitry-ai/harness/issues/1634
	# @used-by :meth:`TestMeaningfulnessSpecification.check_python_ast()`
	@classmethod
	def __check_import_side_effects(cls, p_name: str, tree: ast.Module, added_lines: set[int] | None) -> list[str]:
		errs: list[str] = []
		stack: list[ast.AST] = list(reversed(tree.body))
		while stack:
			cur = stack.pop()
			if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
				continue
			if isinstance(cur, ast.Call):
				end = getattr(cur, 'end_lineno', cur.lineno) or cur.lineno
				if (None is added_lines or any((cur.lineno <= ln <= end for ln in added_lines))) and None is not (lbl := cls.__import_side_effect_label(cur)):
					errs.append(f'IMPORT_TIME_SIDE_EFFECT_IN_TEST ({p_name}:{cur.lineno}): import-time call "{lbl}" outside test/setup method; move fixture setup into setUpClass/setUp/tN')
			stack.extend(reversed(list(ast.iter_child_nodes(cur))))
		return errs
	# 2026-12-29
	# "Enforce semantic unit-test quality gate and exempt one-shot Magento DataPatches":
	# https://github.com/dmitry-ai/harness/issues/1235
	# @used-by :meth:`TestMeaningfulnessSpecification.check_python_ast()`
	@classmethod
	def __check_py_func(cls, p_name: str, fn: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
		nodes = cls.__direct_body_nodes(fn)
		cfg_vars = cls.__collect_cfg_vars(nodes)
		errs, patches = ([], 0)
		for node in nodes:
			if isinstance(node, ast.Call):
				if cls.__is_patch_call(node):
					patches += 1
					if None is not (tgt := cls.__mangled_patch_target(node)):
						errs.append(f'PRIVATE_SUT_MANGLING_TEST ({p_name}:{node.lineno}): test patches private mangled SUT internal "{tgt}"; test public contract or inject dependency')
				elif None is not (cfg := cls.__is_live_config_read(node, cfg_vars)):
					errs.append(f'LIVE_CONFIG_READ_IN_TEST ({p_name}:{node.lineno}): test reads live repo config "{cfg}"; use a synthetic temporary fixture instead')
		if cls.MAX_PATCHES_PER_TEST < patches:
			errs.append(f'MOCK_THEATER_EXCESSIVE_PATCHES ({p_name}:{fn.lineno}): {fn.name} stacks {patches} mock patches (limit {cls.MAX_PATCHES_PER_TEST}); inject dependencies instead of mock-echo theater')
		return errs
	# 2026-12-29
	# "Enforce semantic unit-test quality gate and exempt one-shot Magento DataPatches":
	# https://github.com/dmitry-ai/harness/issues/1235
	# @used-by :meth:`TestMeaningfulnessSpecification.__check_py_func()`
	@classmethod
	def __collect_cfg_vars(cls, nodes: list[ast.AST]) -> dict[str, str]:
		out: dict[str, str] = {}
		for node in nodes:
			if isinstance(node, ast.Assign):
				cfg = cls.__expr_live_config(node.value, out)
				if None is not cfg:
					for tgt in node.targets:
						if isinstance(tgt, ast.Name):
							out[tgt.id] = cfg
			elif isinstance(node, ast.AnnAssign) and None is not node.value and isinstance(node.target, ast.Name):
				cfg = cls.__expr_live_config(node.value, out)
				if None is not cfg:
					out[node.target.id] = cfg
		return out
	# 2026-12-29
	# "Enforce semantic unit-test quality gate and exempt one-shot Magento DataPatches":
	# https://github.com/dmitry-ai/harness/issues/1235
	# @used-by :meth:`TestMeaningfulnessSpecification.__check_py_func()`
	@staticmethod
	def __direct_body_nodes(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> list[ast.AST]:
		out: list[ast.AST] = []
		stack: list[ast.AST] = list(reversed([*fn.decorator_list, *fn.body]))
		while stack:
			cur = stack.pop()
			if not isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
				out.append(cur)
				stack.extend(reversed(list(ast.iter_child_nodes(cur))))
		return out
	# 2026-12-29
	# "Enforce semantic unit-test quality gate and exempt one-shot Magento DataPatches":
	# https://github.com/dmitry-ai/harness/issues/1235
	# @used-by :meth:`TestMeaningfulnessSpecification.__import_side_effect_label()`
	# @used-by :meth:`TestMeaningfulnessSpecification.__is_patch_call()`
	@staticmethod
	def __dotted_name(node: ast.AST) -> str | None:
		parts: list[str] = []
		cur: ast.AST | None = node
		while isinstance(cur, ast.Attribute):
			parts.append(cur.attr)
			cur = cur.value
		return '.'.join(reversed([*parts, cur.id])) if isinstance(cur, ast.Name) else None
	# 2026-12-29
	# "Enforce semantic unit-test quality gate and exempt one-shot Magento DataPatches":
	# https://github.com/dmitry-ai/harness/issues/1235
	# @used-by :meth:`TestMeaningfulnessSpecification.__collect_cfg_vars()`
	# @used-by :meth:`TestMeaningfulnessSpecification.__is_live_config_read()`
	@classmethod
	def __expr_live_config(cls, expr: ast.AST, cfg_vars: dict[str, str]) -> str | None:
		r: str | None = cfg_vars.get(expr.id) if isinstance(expr, ast.Name) else None
		if None is r:
			names = {n.id for n in ast.walk(expr) if isinstance(n, ast.Name)}
			lits = [n.value for n in ast.walk(expr) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
			if names & cls.__REPO_ANCHORS:
				r = next((s for s in lits if Path(s).name.lower() in cls.__CONFIG_FILES), None)
		return r
	# 2026-12-29
	# "Enforce semantic unit-test quality gate and exempt one-shot Magento DataPatches":
	# https://github.com/dmitry-ai/harness/issues/1235
	# @used-by :meth:`TestMeaningfulnessSpecification.check_python_ast()`
	@staticmethod
	def __func_touched(fn: ast.FunctionDef | ast.AsyncFunctionDef, added_lines: set[int] | None) -> bool:
		if None is added_lines:
			r = True
		else:
			start = min((getattr(d, 'lineno', fn.lineno) for d in fn.decorator_list), default=fn.lineno)
			end = getattr(fn, 'end_lineno', fn.lineno) or fn.lineno
			r = any((start <= ln <= end for ln in added_lines))
		return r
	# 2027-01-01
	# "Reject newly added import-time side effects in Python test modules":
	# https://github.com/dmitry-ai/harness/issues/1634
	# @used-by :meth:`TestMeaningfulnessSpecification.__check_import_side_effects()`
	@classmethod
	def __import_side_effect_label(cls, node: ast.Call) -> str | None:
		fn = node.func
		if isinstance(fn, ast.Name) and fn.id in cls.__IMPORT_SIDE_EFFECT_NAMES:
			r: str | None = fn.id
		elif isinstance(fn, ast.Attribute) and fn.attr in cls.__IMPORT_SIDE_EFFECT_ATTRS:
			r = cls.__dotted_name(fn) or fn.attr
		else:
			r = None
		return r
	# 2026-12-29
	# "Enforce semantic unit-test quality gate and exempt one-shot Magento DataPatches":
	# https://github.com/dmitry-ai/harness/issues/1235
	# @used-by :meth:`TestMeaningfulnessSpecification.__check_py_func()`
	@classmethod
	def __is_live_config_read(cls, node: ast.Call, cfg_vars: dict[str, str]) -> str | None:
		fn = node.func
		target: ast.AST | None = None
		if isinstance(fn, ast.Attribute) and fn.attr in ('open', 'read_bytes', 'read_text'):
			target = fn.value
		elif isinstance(fn, ast.Name) and 'open' == fn.id and node.args:
			target = node.args[0]
		return cls.__expr_live_config(target, cfg_vars) if None is not target else None
	# 2026-12-29
	# "Enforce semantic unit-test quality gate and exempt one-shot Magento DataPatches":
	# https://github.com/dmitry-ai/harness/issues/1235
	# @used-by :meth:`TestMeaningfulnessSpecification.__check_py_func()`
	@classmethod
	def __is_patch_call(cls, node: ast.Call) -> bool:
		dotted = cls.__dotted_name(node.func)
		if None is dotted:
			r = False
		elif dotted in cls.__PATCH_ROOTS:
			r = True
		else:
			head, _, tail = dotted.rpartition('.')
			r = head in cls.__PATCH_ROOTS and tail in cls.__PATCH_SUBS
		return r
	# 2026-12-29
	# "Enforce semantic unit-test quality gate and exempt one-shot Magento DataPatches":
	# https://github.com/dmitry-ai/harness/issues/1235
	# @used-by :meth:`TestMeaningfulnessSpecification.__check_py_func()`
	@classmethod
	def __mangled_patch_target(cls, node: ast.Call) -> str | None:
		r: str | None = None
		for arg in node.args[:2]:
			if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and cls.__PRIV_MANGLE_RE.search(arg.value):
				r = arg.value
				break
		return r
	# 2026-12-29
	# "Enforce semantic unit-test quality gate and exempt one-shot Magento DataPatches":
	# https://github.com/dmitry-ai/harness/issues/1235
	# @used-by :meth:`TestMeaningfulnessSpecification.__php_has_private_mangling()`
	# @used-by :meth:`TestMeaningfulnessSpecification.check_nonpy_content()`
	@classmethod
	def __match_touched(cls, content: str, pattern: re.Pattern[str], added_lines: set[int] | None, *, skip_temp: bool=False) -> bool:
		r = False
		for m in pattern.finditer(content):
			if skip_temp and cls.__TEMP_RE.search(m.group(0)):
				continue
			if None is added_lines:
				r = True
				break
			start = content.count('\n', 0, m.start()) + 1
			end = content.count('\n', 0, m.end()) + 1
			if any((start <= ln <= end for ln in added_lines)):
				r = True
				break
		return r
	# 2027-01-01
	# "Reject PHP private SUT mangling in TestMeaningfulnessSpecification":
	# https://github.com/dmitry-ai/harness/issues/1620
	# @used-by :meth:`TestMeaningfulnessSpecification.__php_has_private_mangling()`
	@classmethod
	def __php_bind_mangles(cls, bufs: tuple[str, str], spec: tuple[re.Pattern[str], int], om_names: set[str], added_lines: set[int] | None) -> bool:
		code, clean = bufs
		pat, idx = spec
		r = False
		for m in pat.finditer(code):
			args, end = cls.__php_call_args(clean, m.end() - 1)
			if idx < len(args) and cls.__php_scope_is_mangling(args[idx], om_names):
				start_ln = code.count('\n', 0, m.start()) + 1
				end_ln = code.count('\n', 0, max(end, m.end())) + 1
				if None is added_lines or any((start_ln <= ln <= end_ln for ln in added_lines)):
					r = True
					break
		return r
	# 2027-01-01
	# "Reject PHP private SUT mangling in TestMeaningfulnessSpecification":
	# https://github.com/dmitry-ai/harness/issues/1620
	# @used-by :meth:`TestMeaningfulnessSpecification.__php_bind_mangles()`
	@classmethod
	def __php_call_args(cls, content: str, open_paren: int) -> tuple[list[str], int]:
		args, depth, start, end = ([], 0, open_paren + 1, open_paren)
		for m in cls.__PHP_ARG_TOK_RE.finditer(content, open_paren + 1):
			tok = m.group(0)
			if tok in ('(', '[', '{'):
				depth += 1
			elif tok in (')', ']', '}'):
				if 0 == depth:
					args.append(content[start:m.start()].strip())
					end = m.end()
					break
				depth -= 1
			elif ',' == tok and 0 == depth:
				args.append(content[start:m.start()].strip())
				start = m.end()
		return (args, end)
	# 2027-01-01
	# "Reject PHP private SUT mangling in TestMeaningfulnessSpecification":
	# https://github.com/dmitry-ai/harness/issues/1620
	# @used-by :meth:`TestMeaningfulnessSpecification.check_nonpy_content()`
	@classmethod
	def __php_has_private_mangling(cls, content: str, added_lines: set[int] | None) -> bool:
		clean = cls.__PHP_STRIP_RE.sub(lambda m: cls.__PHP_MASK_CHAR_RE.sub(' ', m.group(0)) if None is not m.group(3) else m.group(0), content)
		code = cls.__PHP_STRIP_RE.sub(lambda m: cls.__PHP_MASK_CHAR_RE.sub(' ', m.group(0)), content)
		cl, om, rm = cls.__php_use_aliases(code)
		cl_pat = '|'.join(sorted(map(re.escape, cl)))
		rm_pat = '|'.join(sorted(map(re.escape, rm)))
		cl_re = re.compile(rf'(?i)(?<![A-Za-z0-9_\\$])\\?(?:{cl_pat})\s*::\s*bind\s*\(')
		rm_re = re.compile(rf'(?is)new\s+\\?(?:{rm_pat})\b[\s\S]{{0,400}}->\s*(?:setAccessible|invoke|invokeArgs|getClosure)\s*\(')
		return (
			cls.__php_bind_mangles((code, clean), (cl_re, 2), om, added_lines)
			or cls.__php_bind_mangles((code, clean), (cls.__PHP_BIND_TO_RE, 1), om, added_lines)
			or cls.__match_touched(code, rm_re, added_lines)
			or cls.__match_touched(code, cls.__PHP_REFL_SET_RE, added_lines)
		)
	# 2027-01-01
	# "Reject PHP private SUT mangling in TestMeaningfulnessSpecification":
	# https://github.com/dmitry-ai/harness/issues/1620
	# @used-by :meth:`TestMeaningfulnessSpecification.__php_bind_mangles()`
	@classmethod
	def __php_scope_is_mangling(cls, arg: str, om_names: set[str]) -> bool:
		raw = arg.strip()
		quoted = 2 <= len(raw) and raw[0] == raw[-1] and raw[0] in ("'", '"')
		s = raw[1:-1].replace('\\\\', '\\').strip() if quoted else raw
		if (not quoted) and s.lower().endswith('::class'):
			s = s[:-7].strip()
		trimmed = s.lstrip('\\')
		low = trimmed.lower()
		return bool(low) and low not in ('null', 'self', 'static') and low not in om_names and (not cls.__PHP_OM_RE.match(trimmed))
	# 2027-01-01
	# "Reject PHP private SUT mangling in TestMeaningfulnessSpecification":
	# https://github.com/dmitry-ai/harness/issues/1620
	# @used-by :meth:`TestMeaningfulnessSpecification.__php_has_private_mangling()`
	@classmethod
	def __php_use_aliases(cls, code: str) -> tuple[set[str], set[str], set[str]]:
		cl, om, rm = ({'closure'}, {'objectmanager'}, {'reflectionmethod'})
		for body in cls.__PHP_USE_RE.findall(code):
			for item in cls.__php_use_items(body):
				if None is not (m := cls.__PHP_USE_ITEM_RE.match(item)):
					fqn, alias = (m.group(1), m.group(2))
					low, name = (fqn.lower(), (alias or fqn.rsplit('\\', 1)[-1]).lower())
					if 'closure' == low:
						cl.add(name)
					elif cls.__PHP_OM_RE.match(fqn):
						om.add(name)
					elif 'reflectionmethod' == low:
						rm.add(name)
		return (cl, om, rm)
	# 2027-01-01
	# "Reject PHP private SUT mangling in TestMeaningfulnessSpecification":
	# https://github.com/dmitry-ai/harness/issues/1620
	# @used-by :meth:`TestMeaningfulnessSpecification.__php_use_aliases()`
	@staticmethod
	def __php_use_items(body: str) -> list[str]:
		if '{' in body and '}' in body:
			pfx, rest = body.split('{', 1)
			base = pfx.strip().rstrip('\\')
			r = [f'{base}\\{s}' for raw in rest.split('}', 1)[0].split(',') if (s := raw.strip()) and (not s.lower().startswith(('function ', 'const ')))]
		else:
			r = [s for raw in body.split(',') if (s := raw.strip())]
		return r
	# 2026-12-29
	# "Enforce semantic unit-test quality gate and exempt one-shot Magento DataPatches":
	# https://github.com/dmitry-ai/harness/issues/1235
	# @used-by :meth:`Df.Harness.Tdd.SubstantiveTestChecker.SubstantiveTestChecker.source_text_assertion_issues()`
	# @used-by tests/121–140/129.py::T129::t10
	# @used-by tests/121–140/129.py::T129::t17
	# @used-by tests/121–140/129.py::T129::t8
	# @used-by tests/241–260/246.py::T246::t1
	# @used-by tests/241–260/246.py::T246::t2
	# @used-by tests/241–260/246.py::T246::t3
	# @used-by tests/241–260/246.py::T246::t4
	# @used-by tests/241–260/246.py::T246::t5
	# @used-by tests/241–260/246.py::T246::t6
	@classmethod
	def check_content(cls, path: str | Path, content: str, *, added_line_numbers: set[int] | None=None) -> list[str]:
		p = Path(str(path))
		if not isinstance(content, str) or (not content.strip()):
			r: list[str] = []
		elif '.py' == p.suffix.lower():
			r = cls.check_python_ast(p.name, content, added_line_numbers)
		else:
			r = cls.check_nonpy_content(p.name, content, added_line_numbers)
		return r
	# 2026-12-29
	# "Enforce semantic unit-test quality gate and exempt one-shot Magento DataPatches":
	# https://github.com/dmitry-ai/harness/issues/1235
	# @used-by :meth:`TestMeaningfulnessSpecification.check_content()`
	@classmethod
	def check_nonpy_content(cls, p_name: str, content: str, added_lines: set[int] | None=None) -> list[str]:
		errs: list[str] = []
		low = p_name.lower()
		if low.endswith('.php'):
			if cls.__match_touched(content, cls.__PHP_DP_RE, added_lines):
				errs.append(f'ONE_SHOT_DATA_PATCH_TEST ({p_name}): permanent unit test targets one-shot Magento DataPatchInterface or fake-SQL mock interpreter; verify DataPatches via deploy dry-run and DB state checks')
			if cls.__match_touched(content, cls.__PHP_LINT_RE, added_lines, skip_temp=True):
				errs.append(f'SOURCE_TEXT_LINTER_TEST ({p_name}): PHP unit test reads repo files via __DIR__ for regex/string linting instead of testing runtime behavior')
			# 2027-01-01
			# "Reject PHP private SUT mangling in TestMeaningfulnessSpecification":
			# https://github.com/dmitry-ai/harness/issues/1620
			if cls.__php_has_private_mangling(content, added_lines):
				errs.append(f'PRIVATE_SUT_MANGLING_TEST ({p_name}): PHP unit test invokes private SUT internals via Closure::bind/bindTo or ReflectionMethod::setAccessible; test public contract instead')
		elif low.endswith(('.cjs', '.js', '.mjs', '.ts', '.tsx')) and cls.__match_touched(content, cls.__JS_LINT_RE, added_lines, skip_temp=True):
			errs.append(f'SOURCE_TEXT_LINTER_TEST ({p_name}): JS/TS unit test scans repo source files via __dirname for line-count/regex linting instead of testing runtime behavior')
		return errs
	# 2026-12-29
	# "Enforce semantic unit-test quality gate and exempt one-shot Magento DataPatches":
	# https://github.com/dmitry-ai/harness/issues/1235
	# @used-by :meth:`TestMeaningfulnessSpecification.check_content()`
	@classmethod
	def check_python_ast(cls, p_name: str, content: str, added_line_numbers: set[int] | None=None) -> list[str]:
		try:
			tree = ast.parse(content)
		except SyntaxError:
			r: list[str] = []
		else:
			# 2027-01-01
			# "Reject newly added import-time side effects in Python test modules":
			# https://github.com/dmitry-ai/harness/issues/1634
			r = cls.__check_import_side_effects(p_name, tree, added_line_numbers)
			for node in ast.walk(tree):
				if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and cls.__func_touched(node, added_line_numbers):
					r.extend(cls.__check_py_func(p_name, node))
		return r
