# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Isolate live shell probe working directory from workspace root":
# https://github.com/dmitry-ai/harness/issues/782
from __future__ import annotations
from Df.Harness.Command.ParsedInvocation import ParsedInvocation
class NestedShellExtractor:
	BASH_EXES = frozenset({'bash', 'sh', 'zsh'})
	PWSH_STOP = frozenset({'-e', '-ea', '-ec', '-enc', '-encodedarguments', '-encodedcommand', '-f', '-file'})
	PWSH_VALUE = frozenset({'-configurationfile', '-configurationname', '-custompipename', '-ep', '-executionpolicy', '-if', '-inputformat', '-of', '-outputformat', '-settingsfile', '-w', '-wd', '-windowstyle', '-workingdirectory'})
	__PY_HINTS = ('Popen', 'call', 'check_call', 'check_output', 'popen', 'run', 'system')
	__PY_OS_FUNCS = frozenset({'popen', 'system'})
	__PY_SUBPROC_FUNCS = frozenset({'Popen', 'call', 'check_call', 'check_output', 'run'})
	# @used-by :meth:`NestedShellExtractor.__extract_py_argv_cmd()`
	# @used-by :meth:`NestedShellExtractor.__extract_py_call_cmds()`
	@staticmethod
	def __basename(tok: str) -> str:
		norm = str(tok or '').replace('\\', '/').lower().rsplit('/', 1)[-1]
		norm = norm[2:] if 2 <= len(norm) and norm[0].isalpha() and ':' == norm[1] else norm
		return norm[:-4] if norm.endswith('.exe') else norm
	# @used-by :meth:`NestedShellExtractor.__extract_py_call_cmds()`
	@classmethod
	def __extract_py_argv_cmd(cls, elems: list[str]) -> str:
		r = ''
		if elems:
			exe = cls.__basename(elems[0])
			args = tuple(elems[1:])
			if exe in cls.BASH_EXES:
				r = cls.extract_bash_cmd(args)
			elif 'pwsh' == exe:
				r = cls.__extract_pwsh_argv_cmd(args)
			elif 'cmd' == exe:
				idx = next((i for i, a in enumerate(args) if a.lower() in ('/c', '/k', '/r')), len(args))
				r = ' '.join(args[idx + 1:]) if idx + 1 < len(args) else ''
		return r
	# @used-by :meth:`NestedShellExtractor.__extract_py_call_cmds()`
	@staticmethod
	def __extract_py_argv_elems(node) -> list[str]:
		import ast
		r: list[str] = []
		if isinstance(node, (ast.List, ast.Tuple)):
			elems = [el.value for el in node.elts if isinstance(el, ast.Constant) and isinstance(el.value, str)]
			r = elems if len(elems) == len(node.elts) else []
		return r
	# @used-by :meth:`NestedShellExtractor.extract_python_subprocess_cmds()`
	@classmethod
	def __extract_py_call_cmds(cls, call) -> list[str]:
		import ast
		out: list[str] = []
		first = call.args[0] if call.args else next((kw.value for kw in call.keywords if 'args' == kw.arg), None)
		if isinstance(first, ast.Constant) and isinstance(first.value, str):
			out.append(first.value)
		else:
			elems = cls.__extract_py_argv_elems(first)
			if elems:
				cmd = cls.__extract_py_argv_cmd(elems)
				if cmd:
					out.append(cmd)
				if cls.__basename(elems[0]) in (cls.BASH_EXES | {'cmd', 'pwsh'}):
					inp = cls.__extract_py_input_cmd(call)
					if inp:
						out.append(inp)
		return out
	# @used-by :meth:`NestedShellExtractor.__extract_py_call_cmds()`
	@staticmethod
	def __extract_py_input_cmd(call) -> str:
		import ast
		inp = next((kw.value for kw in call.keywords if 'input' == kw.arg), None)
		if isinstance(inp, ast.Constant) and isinstance(inp.value, str):
			r = inp.value
		elif isinstance(inp, ast.Constant) and isinstance(inp.value, bytes):
			r = inp.value.decode('utf-8', errors='replace')
		else:
			r = ''
		return r
	# @used-by :meth:`NestedShellExtractor.__extract_py_argv_cmd()`
	# @used-by :meth:`NestedShellExtractor.extract_pwsh_cmd()`
	@classmethod
	def __extract_pwsh_argv_cmd(cls, args: tuple[str, ...]) -> str:
		r, idx, n = ('', 0, len(args))
		while idx < n and args[idx].startswith('-') and '--' != args[idx]:
			head, sep, inline = args[idx].partition(':')
			low = head.lower()
			if low in cls.PWSH_STOP:
				break
			if low in ('-c', '-command', '-cwa', '-commandwithargs'):
				r = inline if sep else ((args[idx + 1] if idx + 1 < n else '') if low in ('-cwa', '-commandwithargs') else ' '.join(args[idx + 1:]))
				break
			idx += 1 + int(low in cls.PWSH_VALUE and (not sep))
		return r
	# @used-by :meth:`NestedShellExtractor.extract_python_subprocess_cmds()`
	@classmethod
	def __is_py_exec_call(cls, call) -> bool:
		import ast
		fn = call.func
		if isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name):
			r = ('subprocess' == fn.value.id and fn.attr in cls.__PY_SUBPROC_FUNCS) or ('os' == fn.value.id and fn.attr in cls.__PY_OS_FUNCS)
		elif isinstance(fn, ast.Name):
			r = fn.id in cls.__PY_SUBPROC_FUNCS or fn.id in cls.__PY_OS_FUNCS
		else:
			r = False
		return r
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoDeployInvocationInspector.MagentoDeployInvocationInspector.__nested_commands()`
	# @used-by :meth:`Df.Harness.Gate.LegacyPowerShellGate.LegacyPowerShellGate.__check_nested()`
	# @used-by :meth:`Df.Harness.Gate.SubprocessHygienePreToolGate.SubprocessHygienePreToolGate.__check_nested()`
	# @used-by :meth:`NestedShellExtractor.__extract_py_argv_cmd()`
	@staticmethod
	def extract_bash_cmd(args: tuple[str, ...]) -> str:
		idx, saw_c = (0, False)
		while idx < len(args) and 2 <= len(args[idx]) and args[idx].startswith('-') and '--' != args[idx]:
			tok = args[idx]
			if tok in ('--init-file', '--rcfile', '-o', '-O'):
				idx += 2
			else:
				saw_c, idx = (saw_c or ((not tok.startswith('--')) and 'c' in tok[1:]), idx + 1)
		idx += int(idx < len(args) and '--' == args[idx])
		return args[idx] if saw_c and idx < len(args) else ''
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoDeployInvocationInspector.MagentoDeployInvocationInspector.__nested_commands()`
	# @used-by :meth:`Df.Harness.Gate.SubprocessHygienePreToolGate.SubprocessHygienePreToolGate.__check_nested()`
	@staticmethod
	def extract_cmd_payload(inv: ParsedInvocation) -> str:
		args, idx = (inv.args, 0)
		while idx < len(args) and args[idx].lower() not in ('/c', '/k', '/r'):
			idx += 1
		tail = inv.tokens[idx + 2:]
		if 1 == len(tail):
			r = tail[0].value
		else:
			r = ' '.join((t.raw if t.quote in ('single', 'double') and t.raw[1:-1] == t.value else t.value for t in tail))
		return r
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoDeployInvocationInspector.MagentoDeployInvocationInspector.__nested_commands()`
	# @used-by :meth:`Df.Harness.Gate.LegacyPowerShellGate.LegacyPowerShellGate.__check_nested()`
	# @used-by :meth:`Df.Harness.Gate.SubprocessHygienePreToolGate.SubprocessHygienePreToolGate.__check_nested()`
	@classmethod
	def extract_pwsh_cmd(cls, inv: ParsedInvocation) -> str:
		return cls.__extract_pwsh_argv_cmd(inv.args)
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoDeployInvocationInspector.MagentoDeployInvocationInspector.__extract_python_inline()`
	# @used-by :meth:`Df.Harness.Gate.SubprocessHygienePreToolGate.SubprocessHygienePreToolGate.__check_nested()`
	# @used-by tests/241–260/248.py::T248::t2
	@classmethod
	def extract_python_subprocess_cmds(cls, code: str) -> list[str]:
		out: list[str] = []
		if code and any((k in code for k in cls.__PY_HINTS)):
			# 2027-01-01
			# "Suppress SyntaxWarning in shell-fragment Python AST parsing via QuietPythonAst":
			# https://github.com/dmitry-ai/harness/issues/1641
			from Df.Harness.Command.QuietPythonAst import QuietPythonAst
			import ast
			tree = QuietPythonAst.parse(code)
			if None is not tree:
				for node in ast.walk(tree):
					if isinstance(node, ast.Call) and cls.__is_py_exec_call(node):
						out.extend(cls.__extract_py_call_cmds(node))
		return out