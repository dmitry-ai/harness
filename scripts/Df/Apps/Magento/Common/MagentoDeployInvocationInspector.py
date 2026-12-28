# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from typing import Any
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Command.NestedShellExtractor import NestedShellExtractor
import ast
import re
# 2026-12-28
# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
# https://github.com/dmitry-ai/harness/issues/1158
class MagentoDeployInvocationInspector:
	__CMD_VAR_RE = re.compile(r'%[A-Za-z_][A-Za-z0-9_]*%')
	__HARNESS_MODULES = frozenset({'agent_tools.harness_cli', 'agent_tools.upwork_project', 'harness', 'upwork_project'})
	__HARNESS_SCRIPTS = frozenset({'harness.py', 'harness_cli.py', 'upwork_project.py'})
	__MAX_DEPTH = 4
	__PWSH_EXES = frozenset({'powershell', 'pwsh'})
	__PY_EXECL = frozenset({'execl', 'execle', 'execlp', 'execlpe'})
	__PY_EXECV = frozenset({'execv', 'execve', 'execvp', 'execvpe'})
	__PY_EXEC_FUNCS = frozenset({'Popen', 'call', 'check_call', 'check_output', 'execl', 'execle', 'execlp', 'execlpe', 'execv', 'execve', 'execvp', 'execvpe', 'popen', 'run', 'spawnl', 'spawnle', 'spawnlp', 'spawnlpe', 'spawnv', 'spawnve', 'spawnvp', 'spawnvpe', 'system'})
	__PY_EXEC_MODS = frozenset({'os', 'subprocess'})
	__PY_SPAWNL = frozenset({'spawnl', 'spawnle', 'spawnlp', 'spawnlpe'})
	__PY_SPAWNV = frozenset({'spawnv', 'spawnve', 'spawnvp', 'spawnvpe'})
	__SHELL_DYN_MARKERS = ('$(', '`', '<(', '>(')
	__VAR_REF_RE = re.compile(r'\$(?:env:[A-Za-z_][A-Za-z0-9_]*|[A-Za-z_][A-Za-z0-9_]*|\{[^}]+\})', re.IGNORECASE)
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by :meth:`MagentoDeployInvocationInspector.inspect_invocation()`
	@staticmethod
	def __arg_items(inv: Any) -> tuple[Any, ...]:
		args = tuple(getattr(inv, 'args', ()) or ())
		toks = tuple(getattr(inv, 'tokens', ()) or ())
		return toks[-len(args):] if args and len(toks) >= len(args) else args
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by :meth:`MagentoDeployInvocationInspector.__is_harness_cli()`
	@staticmethod
	def __basename(raw: str) -> str:
		return str(raw or '').replace('\\', '/').rstrip('/').lower().rsplit('/', 1)[-1]
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by :meth:`MagentoDeployInvocationInspector.__extract_python_inline()`
	@classmethod
	def __collect_py_exec_bindings(cls, tree: ast.AST) -> tuple[set[str], dict[str, str]]:
		mods, fns = (set(), {})
		for node in ast.walk(tree):
			if isinstance(node, ast.Import):
				mods.update((a.asname or a.name for a in node.names if a.name in cls.__PY_EXEC_MODS))
			elif isinstance(node, ast.ImportFrom) and node.module in cls.__PY_EXEC_MODS:
				for a in node.names:
					if '*' == a.name:
						fns.update({k: k for k in cls.__PY_EXEC_FUNCS})
					elif a.name in cls.__PY_EXEC_FUNCS:
						fns[a.asname or a.name] = a.name
		return (mods, fns)
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by :meth:`MagentoDeployInvocationInspector.expand_invocations()`
	@classmethod
	def __expand_into(cls, cmd: str, invs: Sequence[Any], state: tuple[list[tuple[str, Any]], list[bool]], depth: int) -> None:
		out, flags = state
		for inv in invs:
			out.append((cmd, inv))
			nested_cmds, opaque = cls.__nested_commands(inv)
			if opaque or (nested_cmds and depth >= cls.__MAX_DEPTH):
				flags[0] = True
			elif nested_cmds:
				for nested in nested_cmds:
					cls.__expand_into(nested, CommandParser.parse_all(nested), state, depth + 1)
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by :meth:`MagentoDeployInvocationInspector.__extract_python_inline()`
	@classmethod
	def __extract_py_call(cls, call: ast.Call, fn_name: str) -> tuple[list[str], bool]:
		if fn_name in cls.__PY_EXECL or fn_name in cls.__PY_SPAWNL:
			r = cls.__extract_py_variadic_call(call, fn_name)
		elif fn_name in cls.__PY_EXECV or fn_name in cls.__PY_SPAWNV:
			b_idx, a_idx = (0, 1) if fn_name in cls.__PY_EXECV else (1, 2)
			r = cls.__py_seq_cmd(call.args[a_idx], call.args[b_idx]) if a_idx < len(call.args) and isinstance(call.args[a_idx], (ast.List, ast.Tuple)) else ([], True)
		else:
			r = cls.__extract_py_first_arg(call)
		return r
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by :meth:`MagentoDeployInvocationInspector.__extract_py_call()`
	@classmethod
	def __extract_py_first_arg(cls, call: ast.Call) -> tuple[list[str], bool]:
		first = call.args[0] if call.args else next((kw.value for kw in call.keywords if 'args' == kw.arg), None)
		if isinstance(first, ast.Constant) and isinstance(first.value, str):
			r: tuple[list[str], bool] = ([first.value], False)
		elif isinstance(first, (ast.List, ast.Tuple)):
			r = cls.__py_seq_cmd(first)
		else:
			r = ([], True)
		return r
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by :meth:`MagentoDeployInvocationInspector.__extract_py_call()`
	@classmethod
	def __extract_py_variadic_call(cls, call: ast.Call, fn_name: str) -> tuple[list[str], bool]:
		b_idx = 0 if fn_name in cls.__PY_EXECL else 1
		end = len(call.args) - 1 if fn_name.endswith('e') else len(call.args)
		if end <= b_idx + 1:
			r: tuple[list[str], bool] = ([], True)
		else:
			r = cls.__py_nodes_cmd([call.args[b_idx], *call.args[b_idx + 2:end]])
		return r
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by :meth:`MagentoDeployInvocationInspector.__nested_commands()`
	@classmethod
	def __extract_python_inline(cls, code: str) -> tuple[tuple[str, ...], bool]:
		cmds, opaque = (list(NestedShellExtractor.extract_python_subprocess_cmds(code)), False)
		tree = cls.__parse_py_tree(code)
		if None is not tree:
			mods, fns = cls.__collect_py_exec_bindings(tree)
			for node in ast.walk(tree):
				if isinstance(node, ast.Call):
					if cls.__is_dynamic_exec_import(node):
						opaque = True
					elif (fn_name := cls.__resolve_py_exec_name(node, mods, fns)):
						c_list, is_op = cls.__extract_py_call(node, fn_name)
						cmds.extend(c_list)
						opaque = opaque or is_op
		return (tuple(dict.fromkeys((c for c in cmds if str(c or '').strip()))), opaque)
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by :meth:`MagentoDeployInvocationInspector.inspect_invocation()`
	@classmethod
	def __has_dynamic_redirect(cls, inv: Any) -> bool:
		return any((any((m in f'{op}{tgt}' for m in cls.__SHELL_DYN_MARKERS)) for op, tgt in (getattr(inv, 'redirects', ()) or ())))
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by :meth:`MagentoDeployInvocationInspector.__extract_python_inline()`
	@classmethod
	def __is_dynamic_exec_import(cls, call: ast.Call) -> bool:
		fn = call.func
		is_imp = (isinstance(fn, ast.Name) and '__import__' == fn.id) or (isinstance(fn, ast.Attribute) and 'import_module' == fn.attr)
		arg0 = call.args[0] if is_imp and call.args else None
		return is_imp and (None is arg0 or (not isinstance(arg0, ast.Constant)) or (isinstance(arg0.value, str) and arg0.value.split('.', 1)[0] in cls.__PY_EXEC_MODS))
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by :meth:`MagentoDeployInvocationInspector.inspect_invocation()`
	@classmethod
	def __is_dynamic_token(cls, tok: Any) -> bool:
		kind, quote = (str(getattr(tok, 'kind', '') or ''), str(getattr(tok, 'quote', '') or ''))
		val = str(getattr(tok, 'value', tok) or '')
		raw = str(getattr(tok, 'raw', val) or '')
		if 'subshell' == kind:
			r = True
		elif 'single' == quote:
			r = False
		else:
			head = raw.split('=', 1)[0].strip('"')
			esc_flag = ('\\' in head or '^' in head) and head.replace('\\', '').replace('^', '').startswith('--')
			splat = '' == quote and val.startswith('@') and 1 < len(val)
			dyn_text = any((m in val or m in raw for m in cls.__SHELL_DYN_MARKERS)) or bool(cls.__VAR_REF_RE.search(val)) or bool(cls.__VAR_REF_RE.search(raw)) or bool(cls.__CMD_VAR_RE.search(val)) or bool(cls.__CMD_VAR_RE.search(raw))
			r = esc_flag or splat or dyn_text
		return r
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by :meth:`MagentoDeployInvocationInspector.harness_subcommand()`
	# @used-by :meth:`MagentoDeployInvocationInspector.inspect_invocation()`
	@classmethod
	def __is_harness_cli(cls, inv: Any) -> bool:
		hit = CommandParser.classify_invocation(inv)
		if None is not hit and hit[0] in ('harness', 'upwork_project'):
			r = True
		elif bool(getattr(inv, 'is_python', False)):
			kind, target = (str(getattr(inv, 'python_target_kind', '') or ''), str(getattr(inv, 'python_target', '') or ''))
			r = ('script' == kind and cls.__basename(target) in cls.__HARNESS_SCRIPTS) or ('module' == kind and target.strip().lower() in cls.__HARNESS_MODULES)
		else:
			r = cls.__basename(str(getattr(inv, 'raw_executable', '') or '')) in cls.__HARNESS_SCRIPTS
		return r
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by :meth:`MagentoDeployInvocationInspector.__expand_into()`
	@classmethod
	def __nested_commands(cls, inv: Any) -> tuple[tuple[str, ...], bool]:
		exe = str(getattr(inv, 'executable', '') or '').lower()
		args = tuple((str(a) for a in (getattr(inv, 'args', ()) or ())))
		opaque = False
		if exe in NestedShellExtractor.BASH_EXES:
			raw: tuple[str, ...] = (NestedShellExtractor.extract_bash_cmd(args),)
		elif exe in cls.__PWSH_EXES:
			raw = (NestedShellExtractor.extract_pwsh_cmd(inv),)
		elif 'cmd' == exe:
			raw = (NestedShellExtractor.extract_cmd_payload(inv),)
		elif bool(getattr(inv, 'is_python', False)) and 'inline_code' == str(getattr(inv, 'python_target_kind', '') or ''):
			raw, opaque = cls.__extract_python_inline(str(getattr(inv, 'python_target', '') or ''))
		else:
			raw = ()
		return (tuple((c for c in raw if str(c or '').strip())), opaque)
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by :meth:`MagentoDeployInvocationInspector.__extract_python_inline()`
	@staticmethod
	def __parse_py_tree(code: str) -> ast.AST | None:
		try:
			r: ast.AST | None = ast.parse(code) if code else None
		except SyntaxError:
			r = None
		return r
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by :meth:`MagentoDeployInvocationInspector.__extract_py_variadic_call()`
	# @used-by :meth:`MagentoDeployInvocationInspector.__py_seq_cmd()`
	@staticmethod
	def __py_nodes_cmd(nodes: Sequence[ast.expr]) -> tuple[list[str], bool]:
		elems = [el.value for el in nodes if isinstance(el, ast.Constant) and isinstance(el.value, str)]
		joined = ' '.join(("'" + s.replace("'", "'\"'\"'") + "'" for s in elems)) if elems else ''
		return ([joined] if joined else [], False) if len(elems) == len(nodes) else ([], True)
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by :meth:`MagentoDeployInvocationInspector.__extract_py_call()`
	# @used-by :meth:`MagentoDeployInvocationInspector.__extract_py_first_arg()`
	@classmethod
	def __py_seq_cmd(cls, node: ast.List | ast.Tuple, bin_node: ast.expr | None=None) -> tuple[list[str], bool]:
		nodes = [bin_node, *node.elts[1:]] if None is not bin_node and node.elts else list(node.elts)
		return cls.__py_nodes_cmd(nodes)
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by :meth:`MagentoDeployInvocationInspector.__extract_python_inline()`
	@classmethod
	def __resolve_py_exec_name(cls, call: ast.Call, mods: set[str], fns: dict[str, str]) -> str:
		fn = call.func
		if isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name) and fn.value.id in mods and fn.attr in cls.__PY_EXEC_FUNCS:
			r = fn.attr
		elif isinstance(fn, ast.Name) and fn.id in fns:
			r = fns[fn.id]
		else:
			r = ''
		return r
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoCommandClassifier.MagentoCommandClassifier.classify()`
	# @used-by :meth:`MagentoDeployInvocationInspector.inspect_command()`
	@classmethod
	def expand_invocations(cls, command: str, *, invocations: Sequence[Any] | None=None) -> tuple[tuple[tuple[str, Any], ...], bool]:
		src = command or ''
		top = tuple(invocations) if None is not invocations else tuple(CommandParser.parse_all(src))
		out: list[tuple[str, Any]] = []
		flags = [False]
		cls.__expand_into(src, top, (out, flags), 0)
		return (tuple(out), flags[0])
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoCommandClassifier.MagentoCommandClassifier.__classify_one()`
	@classmethod
	def harness_subcommand(cls, inv: Any) -> str:
		r = ''
		if cls.__is_harness_cli(inv):
			args = tuple((str(a or '') for a in (getattr(inv, 'args', ()) or ())))
			r = next((a.lower() for a in args if a and (not a.startswith('-'))), '')
		return r
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoEnvConfigTransferCheck.MagentoEnvConfigTransferCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoCommandClassifier.MagentoCommandClassifier.extract_magento_deploy_flags()`
	@classmethod
	def inspect_command(cls, command: str, *, invocations: Sequence[Any] | None=None) -> dict[str, Any]:
		pairs, opaque = cls.expand_invocations(command, invocations=invocations)
		flags, dynamic = ([], opaque)
		for _, inv in pairs:
			info = cls.inspect_invocation(inv)
			if info['is_magento_deploy']:
				flags.extend(info['flags'])
				dynamic = dynamic or bool(info['dynamic'])
		return {'dynamic': dynamic, 'flags': tuple(flags)}
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoCommandClassifier.MagentoCommandClassifier.__classify_one()`
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoCommandClassifier.MagentoCommandClassifier.__classify_sanctioned()`
	# @used-by :meth:`MagentoDeployInvocationInspector.inspect_command()`
	@classmethod
	def inspect_invocation(cls, inv: Any) -> dict[str, Any]:
		r: dict[str, Any] = {'dynamic': False, 'flags': (), 'is_magento_deploy': False}
		if cls.__is_harness_cli(inv):
			items = cls.__arg_items(inv)
			sub_idx = next((i for i, x in enumerate(items) if (v := str(getattr(x, 'value', x) or '')) and (not v.startswith('-'))), -1)
			if 0 <= sub_idx:
				sub_tok = items[sub_idx]
				sub_val = str(getattr(sub_tok, 'value', sub_tok) or '').lower()
				if cls.__is_dynamic_token(sub_tok):
					r = {'dynamic': True, 'flags': (), 'is_magento_deploy': True}
				elif 'magento-deploy' == sub_val:
					tail_raw = items[sub_idx + 1:]
					t_vals = [str(getattr(x, 'value', x) or '') for x in tail_raw]
					tail = tail_raw[:t_vals.index('--')] if '--' in t_vals else tail_raw
					dyn = cls.__has_dynamic_redirect(inv) or any((cls.__is_dynamic_token(x) for x in tail))
					flags = tuple((str(getattr(x, 'value', x) or '').split('=', 1)[0].lower() for x in tail if str(getattr(x, 'value', x) or '').startswith('--')))
					r = {'dynamic': dyn, 'flags': flags, 'is_magento_deploy': True}
		return r