# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from dataclasses import replace
from functools import lru_cache
from pathlib import Path
from typing import Any
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
import ast
import json
import os
import tempfile
# 2026-12-30
# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
# https://github.com/dmitry-ai/harness/issues/1351
class AnalyticalToolCallSpecification:
	MUTATING_TOOLS = frozenset({'apply_patch', 'edit', 'edit_file', 'multi_replace_file_content', 'patch', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	READ_TOOLS = frozenset({'command_status', 'find_by_name', 'glob', 'grep', 'grep_search', 'list_dir', 'list_resources', 'read', 'read_file', 'read_resource', 'read_terminal', 'search_web', 'view_code_item', 'view_file', 'view_file_outline'})
	SHELL_TOOLS = frozenset({'bash', 'exec', 'exec_command', 'run_command', 'shell'})
	__ALWAYS_STRICT_BINS = frozenset({'ac', 'add-content', 'copy', 'copy-item', 'cp', 'cpi', 'dd', 'ftp', 'install', 'lftp', 'ln', 'mi', 'move', 'move-item', 'mv', 'ncftp', 'node', 'out-file', 'patch', 'perl', 'rclone', 'rename-item', 'rni', 'robocopy', 'rsync', 'ruby', 'sc', 'scp', 'set-content', 'sftp', 'shred', 'tee', 'truncate', 'wget', 'xcopy'})
	__CURL_MUT_LONG = ('--data', '--form', '--json', '--output', '--remote-name', '--request', '--upload-file')
	__CURL_MUT_SHORT = frozenset('FOTXdo')
	__DYNAMIC_EXEC_FUNCS = frozenset({'__import__', 'compile', 'delattr', 'eval', 'exec', 'getattr', 'import_module', 'setattr'})
	__GH_API_MUT_PFX = ('--field', '--input', '--method', '--raw-field', '-F', '-X', '-f')
	__GH_RO_SUBS = frozenset({'checks', 'diff', 'list', 'status', 'view'})
	__GH_VAL_FLAGS = frozenset({'--assignee', '--author', '--base', '--head', '--hostname', '--jq', '--label', '--limit', '--repo', '--search', '--state', '--template', '-A', '-B', '-H', '-L', '-R', '-S', '-a', '-l', '-q', '-s', '-t'})
	__GIT_RO_SUBS = frozenset({'blame', 'cat-file', 'check-ignore', 'describe', 'diff', 'diff-files', 'diff-index', 'diff-tree', 'for-each-ref', 'grep', 'log', 'ls-files', 'ls-remote', 'ls-tree', 'merge-base', 'name-rev', 'rev-list', 'rev-parse', 'shortlog', 'show', 'show-ref', 'status', 'version'})
	__GIT_SAFE_C_KEYS = frozenset({'color.ui', 'core.quotepath', 'diff.algorithm', 'log.date'})
	# 2026-12-30
	# "Admit journal-read and journal-resolve on analytical fast path":
	# https://github.com/dmitry-ai/harness/issues/1418
	__HARNESS_RO_SUBS = frozenset({'arch-check', 'arch-pivot-input', 'arch-review-input', 'code-outline', 'collect', 'collect-browser', 'collect-http', 'doctor', 'evidence-excerpt', 'extract', 'git-read', 'journal-read', 'journal-resolve', 'policy-instructions', 'read-rule', 'recover-checkpoint', 'rules-audit', 'test-watchdog', 'validate-links', 'xref-check'})
	__PY_MUTATE_FUNCS = frozenset({'FileIO', 'Popen', 'call', 'check_call', 'check_output', 'chmod', 'chown', 'copy', 'copy2', 'copyfile', 'copytree', 'create_subprocess_exec', 'create_subprocess_shell', 'execl', 'execle', 'execlp', 'execlpe', 'execv', 'execve', 'execvp', 'execvpe', 'hardlink_to', 'link', 'makedirs', 'mkdir', 'move', 'popen', 'remove', 'rename', 'replace', 'rmdir', 'rmtree', 'run', 'spawnl', 'spawnle', 'spawnlp', 'spawnlpe', 'spawnv', 'spawnve', 'spawnvp', 'spawnvpe', 'symlink', 'symlink_to', 'system', 'touch', 'truncate', 'unlink', 'write_bytes', 'write_text'})
	__PY_RO_MODS = frozenset({'dis', 'inspect', 'platform', 'site', 'sysconfig'})
	__TARGET_MUTATE_BINS = frozenset({'chmod', 'chown', 'clear-content', 'del', 'erase', 'mkdir', 'new-item', 'ni', 'rd', 'remove-item', 'ri', 'rm', 'rmdir', 'touch', 'unlink'})
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.allows_call()`
	@classmethod
	def __allows_mutating_tool(cls, name: str, args: Mapping[str, Any], payload: Mapping[str, Any] | None, workspace: tuple[Path | None, Path | None] | None=None) -> bool:
		from Df.Harness.App.AppWriteContentProjector import AppWriteContentProjector
		proj, cwd_p = cls.__extract_workspace(payload) if None is workspace else workspace
		tgts = AppWriteContentProjector.target_paths(name, args, payload if isinstance(payload, Mapping) else {})
		return bool(tgts) and all((cls.is_scratch_or_temp_path(p if (p := Path(raw)).is_absolute() else ((cwd_p / p) if None is not cwd_p else p), proj) for raw in tgts))
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.__inv_mutates()`
	# @used-by :meth:`AnalyticalToolCallSpecification.allows_call()`
	@classmethod
	def __allows_shell(cls, cmd: str, cwd_p: Path | None, proj: Path | None, depth: int=0) -> bool:
		r = False
		if cmd.strip() and 3 >= depth:
			from Df.Harness.Command.CommandParser import CommandParser
			from Df.Harness.Command.ShellWriteTargetInspector import ShellCwdTracker, ShellWriteTargetInspector
			conc, unres = cls.__scan_shell_targets(cmd, str(cwd_p) if None is not cwd_p else '') if 'pull-snapshot' not in cmd.lower() else (ShellWriteTargetInspector.concrete_write_targets(cmd, cwd=cwd_p), ShellWriteTargetInspector.unresolved_dynamic_write_targets(cmd, cwd=cwd_p))
			if all((cls.is_scratch_or_temp_path(p, proj) for p in conc)) and all((cls.__is_temp_unresolved(t) for t in unres)):
				exp = CommandParser.expand_local_vars(cmd) if '$' in cmd or '%' in cmd else cmd
				srcs = (cmd, exp) if exp != cmd else (cmd,)
				r = not any((cls.__inv_mutates(inv, src, (trk, proj, depth)) for src in srcs for inv, trk in ShellCwdTracker.iter_command_invocations(src, CommandParser.parse_all(src), cwd=cwd_p)))
		return r
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.__extract_nested_cmd()`
	@staticmethod
	def __extract_bash_cmd(args: list[str]) -> tuple[bool, str | None]:
		saw_c, i = (False, 0)
		while i < len(args) and args[i].startswith(('-', '+')) and 1 < len(args[i]):
			a = args[i]
			if '--' == a:
				i += 1
				break
			saw_c = saw_c or (a.startswith('-') and (not a.startswith('--')) and 'c' in a[1:])
			i += 2 if a in ('+O', '+o', '--init-file', '--rcfile', '-O', '-o') else 1
		return (True, args[i]) if saw_c and i < len(args) else (True, None)
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.__is_mutating_python()`
	@staticmethod
	def __extract_heredocs(cmd: str) -> list[str]:
		lns, out, i = (cmd.replace('\r\n', '\n').splitlines(), [], 0)
		while i < len(lns):
			tail = lns[i].split('<<', 1)[1].lstrip('-').strip() if '<<' in lns[i] else ''
			if (tok := (tail.split(None, 1)[0].strip('\'"\\') if tail else '')) and tok.replace('_', '').isalnum():
				end = next((j for j in range(i + 1, len(lns)) if lns[j].strip() == tok), len(lns))
				out.append('\n'.join(lns[i + 1:end]))
				i = end
			i += 1
		return out
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.__inv_mutates()`
	@classmethod
	def __extract_nested_cmd(cls, inv: Any) -> tuple[bool, str | None]:
		exe, args = (str(getattr(inv, 'executable', '') or '').strip().lower().removesuffix('.exe'), [str(a) for a in (getattr(inv, 'args', ()) or ())])
		idx = next((i for i, a in enumerate(args) if a.lower() in ('/c', '/k')), -1) if 'cmd' == exe else -1
		return cls.__extract_pwsh_cmd(args) if exe in ('powershell', 'pwsh') else (cls.__extract_bash_cmd(args) if exe in ('bash', 'dash', 'ksh', 'sh', 'zsh') else (((True, ' '.join(args[idx + 1:])) if 0 <= idx and idx + 1 < len(args) else (True, None)) if 'cmd' == exe else (False, None)))
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.__extract_nested_cmd()`
	@staticmethod
	def __extract_pwsh_cmd(args: list[str]) -> tuple[bool, str | None]:
		r: tuple[bool, str | None] = (True, None)
		for i, raw in enumerate(args):
			low = raw.lower()
			if low.startswith(('-ec', '-enc', '-encodedcommand', '-f', '-file')) or '-e' == low:
				break
			if (low in ('-c', '-command') and i + 1 < len(args)) or low.startswith(('-c:', '-command:')):
				r = (True, ' '.join(args[i + 1:]) if low in ('-c', '-command') else ' '.join([raw.split(':', 1)[1], *args[i + 1:]]).strip())
				break
		return r
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.__allows_mutating_tool()`
	# @used-by :meth:`AnalyticalToolCallSpecification.allows_call()`
	@staticmethod
	def __extract_workspace(payload: Mapping[str, Any] | None) -> tuple[Path | None, Path | None]:
		canon, _, _ = AnalyticalToolCallSpecification.extract_payload_workspace(payload)
		cwd_raw = str(payload.get('cwd') or '').strip() if isinstance(payload, Mapping) else ''
		cwd_p = Path(cwd_raw).resolve() if cwd_raw else canon
		return (canon or cwd_p, cwd_p or canon)
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.__allows_shell()`
	@classmethod
	def __inv_mutates(cls, inv: Any, cmd: str, ctx: tuple[Any, Path | None, int]) -> bool:
		trk, proj, depth = ctx
		exe = str(getattr(inv, 'executable', '') or '').strip().lower().removesuffix('.exe')
		is_wrap, inner = cls.__extract_nested_cmd(inv)
		if is_wrap:
			r = (None is inner) or (not cls.__allows_shell(inner, trk.resolve_target('.'), proj, depth + 1))
		elif exe in cls.__ALWAYS_STRICT_BINS:
			r = True
		elif exe in cls.__TARGET_MUTATE_BINS:
			r = cls.__target_args_mutate(inv, trk, proj)
		else:
			r = cls.__is_mutating_cli(exe, inv, cmd)
		return r
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.__inv_mutates()`
	@classmethod
	def __is_mutating_cli(cls, exe: str, inv: Any, cmd: str) -> bool:
		args = [str(a) for a in (getattr(inv, 'args', ()) or ())]
		return cls.__is_mutating_git(inv) if 'git' == exe else (cls.__is_mutating_gh(inv) if 'gh' == exe else (any((a.startswith(cls.__CURL_MUT_LONG) or (a.startswith('-') and (not a.startswith('--')) and bool(set(a[1:]) & cls.__CURL_MUT_SHORT)) for a in args)) if 'curl' == exe else (any((a.startswith('--in-place') or (a.startswith('-') and (not a.startswith('--')) and 'i' in a[1:]) for a in args)) if 'sed' == exe else (cls.__is_mutating_python(inv, cmd) if getattr(inv, 'is_python', False) else False))))
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.__is_mutating_cli()`
	@classmethod
	def __is_mutating_gh(cls, inv: Any) -> bool:
		args, pos, i = ([str(a) for a in (getattr(inv, 'args', ()) or ())], [], 0)
		while i < len(args):
			if args[i] in cls.__GH_VAL_FLAGS:
				i += 2
			else:
				if not args[i].startswith('-'):
					pos.append(args[i].lower())
				i += 1
		return (not any((a in ('--help', '--version', '-h') for a in args))) if not pos else (any((a.startswith(cls.__GH_API_MUT_PFX) for a in args)) if 'api' == pos[0] else (not (2 <= len(pos) and pos[1] in cls.__GH_RO_SUBS)))
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.__is_mutating_cli()`
	@classmethod
	def __is_mutating_git(cls, inv: Any) -> bool:
		args = [str(a) for a in (getattr(inv, 'args', ()) or ())]
		sub, unsafe, i = ('', any((a in ('--config-env', '--output') or a.startswith(('--config-env=', '--output=')) for a in args)), 0)
		while i < len(args) and (not unsafe) and (not sub):
			a = args[i]
			if a in ('--git-dir', '--work-tree', '-C'):
				i += 2
			elif '-c' == a or a.startswith('-c'):
				kv = (args[i + 1] if '-c' == a and i + 1 < len(args) else a[2:]).split('=', 1)[0].strip().lower()
				unsafe, i = (kv not in cls.__GIT_SAFE_C_KEYS, i + (2 if '-c' == a else 1))
			elif a.startswith('-'):
				i += 1
			else:
				sub = a.lower()
		return unsafe or ((sub not in cls.__GIT_RO_SUBS) if sub else (not any((a in ('--help', '--version', '-h', '-v') for a in args))))
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.__is_mutating_python()`
	@classmethod
	def __is_mutating_py_target(cls, kind: str, tgt: str, args: list[str]) -> bool:
		sub, stem = (next((a for a in args if a and (not a.startswith('-'))), ''), tgt.replace('\\', '/').rsplit('/', 1)[-1].removesuffix('.py').rsplit('.', 1)[-1])
		if kind not in ('module', 'script'):
			r = 'non_exec' != kind
		elif 'script' == kind and 'record_step' == stem:
			r = False
		elif stem in ('harness', 'harness_cli', 'upwork_project'):
			r = not (sub in cls.__HARNESS_RO_SUBS or ('magento-sync' == sub and 'audit-drift' in args))
		elif 'df_github_issue' == stem:
			r = sub not in ('audit-repo', 'fetch', 'lint')
		else:
			r = 'module' != kind or tgt not in cls.__PY_RO_MODS
		return r
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.__is_mutating_cli()`
	@classmethod
	def __is_mutating_python(cls, inv: Any, cmd: str) -> bool:
		from Df.Harness.Command.CommandParser import CommandParser
		hit, tgt = (CommandParser.classify_invocation(inv), str(getattr(inv, 'python_target', '') or '').strip().lower())
		kind, args = (str(getattr(inv, 'python_target_kind', '') or '').strip().lower(), [str(a).strip().lower() for a in (getattr(inv, 'args', ()) or ())])
		if 'inline_code' == kind or getattr(inv, 'has_heredoc', False):
			bodies = [str(getattr(inv, 'python_target', '') or '')] if 'inline_code' == kind else cls.__extract_heredocs(cmd)
			r = (not bodies) or any((cls.__py_ast_mutates(b) for b in bodies))
		elif None is not hit and hit[0] in ('harness', 'upwork_project'):
			r = not (hit[1] in cls.__HARNESS_RO_SUBS or ('magento-sync' == hit[1] and 'audit-drift' in args))
		elif None is not hit and 'df_github_issue' == hit[0]:
			r = hit[1] not in ('audit-repo', 'fetch', 'lint')
		else:
			r = cls.__is_mutating_py_target(kind, tgt, args)
		return r
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.__allows_shell()`
	# @used-by :meth:`AnalyticalToolCallSpecification.__target_args_mutate()`
	@staticmethod
	def __is_temp_unresolved(raw_tok: str) -> bool:
		n = str(raw_tok or '').strip().strip('\'"').replace('\\', '/')
		low = n.lower()
		return any((low == p or low.startswith(f'{p}/') for p in ('$env:temp', '$env:tmp', '$temp', '$tmp', '%temp%', '%tmp%', '/tmp', '/var/tmp'))) and ('..' not in n.split('/')) and ('%2e%2e' not in low)
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.allows_payload()`
	@staticmethod
	def __parse_tool_args(raw_args: Any) -> Mapping[str, Any] | None:
		try:
			doc = json.loads(raw_args) if isinstance(raw_args, str) else ({} if None is raw_args else raw_args)
			r: Mapping[str, Any] | None = doc if isinstance(doc, Mapping) else None
		except ValueError:
			r = None
		return r
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.__is_mutating_python()`
	@classmethod
	def __py_ast_mutates(cls, code: str) -> bool:
		try:
			nodes = list(ast.walk(ast.parse(code)))
			bad = any((isinstance(n, ast.ImportFrom) and any(('*' == al.name for al in n.names)) for n in nodes)) or any((isinstance(n, ast.Attribute) and (n.attr in cls.__PY_MUTATE_FUNCS or n.attr in cls.__DYNAMIC_EXEC_FUNCS) for n in nodes)) or any((isinstance(n, ast.Assign) and isinstance(n.value, ast.Name) and 'open' == n.value.id for n in nodes))
			aliases = cls.__py_collect_aliases(nodes)
			r = bad or any((cls.__py_call_mutates(n, aliases) for n in nodes if isinstance(n, ast.Call)))
		except SyntaxError:
			r = True
		return r
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.__py_ast_mutates()`
	@classmethod
	def __py_call_mutates(cls, node: ast.Call, aliases: tuple[set[str], set[str], set[str]]) -> bool:
		open_al, mut_al, mod_al = aliases
		fn = node.func
		fname = fn.attr if isinstance(fn, ast.Attribute) else (fn.id if isinstance(fn, ast.Name) else '')
		return cls.__py_open_mutates(node, mod_al) if 'open' == fname or (isinstance(fn, ast.Name) and fn.id in open_al) else (fname in cls.__DYNAMIC_EXEC_FUNCS or fname in mut_al or (isinstance(fn, ast.Attribute) and fname in cls.__PY_MUTATE_FUNCS))
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.__py_ast_mutates()`
	@classmethod
	def __py_collect_aliases(cls, nodes: list[ast.AST]) -> tuple[set[str], set[str], set[str]]:
		open_al, mut_al, mod_al = ({'open'}, set(), {'builtins', 'codecs', 'io', 'os'})
		for n in nodes:
			if isinstance(n, ast.ImportFrom):
				for al in n.names:
					if 'open' == al.name:
						open_al.add(al.asname or al.name)
					elif al.name in cls.__PY_MUTATE_FUNCS or al.name in cls.__DYNAMIC_EXEC_FUNCS:
						mut_al.add(al.asname or al.name)
			elif isinstance(n, ast.Import):
				mod_al.update((al.asname or al.name for al in n.names if al.name in ('builtins', 'codecs', 'io', 'os')))
		return (open_al, mut_al, mod_al)
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.__py_call_mutates()`
	@staticmethod
	def __py_open_mutates(node: ast.Call, mod_al: set[str]) -> bool:
		fn, kws = (node.func, {k.arg: k.value for k in node.keywords})
		is_mod = isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name) and fn.value.id in mod_al
		is_pm = isinstance(fn, ast.Attribute) and (not is_mod)
		m_node = node.args[0 if is_pm else 1] if (0 if is_pm else 1) < len(node.args) else kws.get('mode')
		return (is_pm and 1 < len(node.args)) or (None is not m_node and (not (isinstance(m_node, ast.Constant) and isinstance(m_node.value, str) and set(m_node.value) <= {'U', 'b', 'r', 't'})))
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.is_system_temp_path()`
	@staticmethod
	@lru_cache(maxsize=8)
	def __resolve_temp_roots(raws: tuple[str, ...]) -> tuple[Path, ...]:
		out: list[Path] = []
		for raw in (s for s in raws if s.strip()):
			try:
				out.append(Path(raw).resolve())
			except OSError:
				pass
		return tuple(dict.fromkeys(out))
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.extract_payload_workspace()`
	@staticmethod
	def __resolve_ws_fallback(payload: Mapping[str, Any]) -> tuple[Path | None, Path | None, str]:
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		norm = {**payload, **{d: v for d, srcs in (('conversationId', ('conversation_id', 'trajectory_id')), ('dbPath', ('db_path',)), ('sessionId', ('session_id',)), ('transcriptPath', ('transcript_path',))) if d not in payload and None is not (v := next((payload.get(s) for s in srcs if payload.get(s)), None))}}
		cid, raw_r, _, found = HookWorkspaceLocator.resolve_payload_workspace(norm)
		# 2027-01-02
		# "Recognize V3 scratch and turns paths in AnalyticalToolCallSpecification (Slice S3)":
		# https://github.com/dmitry-ai/harness/issues/1673
		t_rel = 'ꘖ/Ⰿ/♕/turns' if None is not raw_r and HookWorkspaceLocator.is_v3_root(raw_r) else 'ꘖ/data/turns'
		canon, tdir = (found[0], found[1]) if None is not found else (HookWorkspaceLocator.unwrap_project_root(raw_r) if None is not raw_r else None, raw_r / t_rel if None is not raw_r and (raw_r / t_rel).is_dir() else None)
		return (canon, tdir, str(cid or norm.get('conversationId') or norm.get('sessionId') or '').strip().lower())
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.__allows_shell()`
	@staticmethod
	@lru_cache(maxsize=64)
	def __scan_shell_targets(cmd: str, cwd_str: str) -> tuple[tuple[Path, ...], tuple[str, ...]]:
		from Df.Harness.Command.ShellWriteTargetInspector import ShellWriteTargetInspector
		cwd_p = Path(cwd_str) if cwd_str else None
		return (tuple(ShellWriteTargetInspector.concrete_write_targets(cmd, cwd=cwd_p)), tuple(ShellWriteTargetInspector.unresolved_dynamic_write_targets(cmd, cwd=cwd_p)))
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.__inv_mutates()`
	@classmethod
	def __target_args_mutate(cls, inv: Any, trk: Any, proj: Path | None) -> bool:
		from Df.Harness.Command.ShellWriteTargetInspector import ShellCwdTracker
		pos = [s for a in (getattr(inv, 'args', ()) or ()) if (s := str(a).strip()) and (not s.startswith('-'))]
		return (not pos) or any((not (cls.__is_temp_unresolved(a) or ((not ShellCwdTracker.is_unresolved_token(a, '', 'word')) and None is not (p := trk.resolve_target(a)) and cls.is_scratch_or_temp_path(p, proj))) for a in pos))
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.allows_payload()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleReadOnlyGuard.FreestyleReadOnlyGuard.__is_mutating_emergency_call()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleReadOnlyGuard.FreestyleReadOnlyGuard.fast_path_decision()`
	# @used-by tests/161–180/175.py::T175::t10
	# @used-by tests/161–180/175.py::T175::t3
	# @used-by tests/161–180/175.py::T175::t6
	# @used-by tests/161–180/175.py::T175::t7
	# @used-by tests/161–180/175.py::T175::t9
	@classmethod
	def allows_call(cls, name: str, args: Mapping[str, Any] | None, payload: Mapping[str, Any] | None, *, workspace: tuple[Path | None, Path | None] | None=None) -> bool:
		tname, safe = (str(name or '').strip(), args if isinstance(args, Mapping) else {})
		if tname in cls.READ_TOOLS:
			r = True
		elif tname in cls.MUTATING_TOOLS:
			r = cls.__allows_mutating_tool(tname, safe, payload, workspace)
		elif tname in cls.SHELL_TOOLS:
			proj, cwd_p = cls.__extract_workspace(payload) if None is workspace else workspace
			r = cls.__allows_shell(str(safe.get('CommandLine') or safe.get('command') or safe.get('cmd') or ''), cwd_p, proj)
		else:
			r = False
		return r
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.enforce_pre_tool_policy()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleReadOnlyGuard.FreestyleReadOnlyGuard.is_fast_path_payload()`
	# @used-by tests/161–180/175.py::T175::t2
	@classmethod
	def allows_payload(cls, payload: Mapping[str, Any] | None, *, workspace: tuple[Path | None, Path | None] | None=None) -> bool:
		tc = payload.get('toolCall') if isinstance(payload, Mapping) and isinstance(payload.get('toolCall'), Mapping) else None
		tname = str(tc.get('name') or '').strip() if None is not tc else ''
		parsed = cls.__parse_tool_args(tc.get('args')) if None is not tc and tname else None
		return None is not parsed and cls.allows_call(tname, parsed, payload, workspace=workspace)
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.refresh_on_pre_tool_denial()`
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_policy_for_pre_tool()`
	# @used-by :meth:`Df.Harness.Policy.DenialPolicyRefresher.DenialPolicyRefresher.recompile_for_pre_tool()`
	@classmethod
	def enforce_pre_tool_policy(cls, policy: TurnAspectPolicy | None, payload: Mapping[str, Any] | None) -> TurnAspectPolicy | None:
		return cls.strip_analytical(policy) if None is not policy and policy.is_analytical() and (not cls.allows_payload(payload)) else policy
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.__extract_workspace()`
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.__resolve_turns_and_cid()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleReadOnlyGuard.FreestyleReadOnlyGuard.__extract_workspace()`
	@classmethod
	def extract_payload_workspace(cls, payload: Mapping[str, Any] | None) -> tuple[Path | None, Path | None, str]:
		r: tuple[Path | None, Path | None, str] = (None, None, '')
		if isinstance(payload, Mapping):
			from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
			cwd_raw = str(payload.get('cwd') or '').strip()
			cid_raw = str(payload.get('conversationId') or payload.get('conversation_id') or payload.get('trajectory_id') or payload.get('sessionId') or payload.get('session_id') or '').strip().lower()
			fast = HookWorkspaceLocator.fast_turns_dir(Path(cwd_raw).resolve()) if cwd_raw and (not cwd_raw.lower().startswith('file://')) and (not any((payload.get(k) for k in ('transcriptPath', 'transcript_path', 'workspacePaths')))) else None
			r = (fast[0], fast[1], cid_raw) if None is not fast else cls.__resolve_ws_fallback(payload)
		return r
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.__allows_mutating_tool()`
	# @used-by :meth:`AnalyticalToolCallSpecification.__allows_shell()`
	# @used-by :meth:`AnalyticalToolCallSpecification.__target_args_mutate()`
	# @used-by tests/241–260/256.py::T256::t5
	@classmethod
	def is_scratch_or_temp_path(cls, path: Path, project_root: Path | None=None) -> bool:
		r = cls.is_system_temp_path(path, project_root)
		if (not r) and None is not project_root:
			from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
			try:
				# 2027-01-02
				# "Recognize V3 scratch and turns paths in AnalyticalToolCallSpecification (Slice S3)":
				# https://github.com/dmitry-ai/harness/issues/1673
				scr, res = ((project_root / ('ꘖ/♺/scratch' if HookWorkspaceLocator.is_v3_root(project_root) else 'ꘖ/data/scratch')).resolve(), path.resolve())
				depth = len(res.relative_to(scr).parts) if res != scr and res.is_relative_to(scr) else 0
				r = 0 < depth and (not HookWorkspaceLocator.is_link(path)) and (not any((HookWorkspaceLocator.is_link(a) for a in path.parents[:depth] if a.exists())))
			except OSError:
				r = False
		return r
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.is_scratch_or_temp_path()`
	# @used-by :meth:`Df.Harness.Gate.FreestylePyAstScanner.FreestylePyAstScanner.__arg_is_temp()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleReadOnlyGuard.FreestyleReadOnlyGuard.is_system_temp_path()`
	@classmethod
	def is_system_temp_path(cls, path: Path, project_root: Path | None=None) -> bool:
		try:
			res, proj_res = (path.resolve(), project_root.resolve() if None is not project_root else None)
			roots = cls.__resolve_temp_roots((tempfile.gettempdir(), *(os.environ.get(k) or '' for k in ('TEMP', 'TMP', 'TMPDIR'))))
			r = (None is proj_res or (not res.is_relative_to(proj_res))) and any((res.is_relative_to(tr) for tr in roots))
		except OSError:
			r = False
		return r
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`AnalyticalToolCallSpecification.enforce_pre_tool_policy()`
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.allows_aspect_for_turn()`
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_live_policy()`
	@staticmethod
	def strip_analytical(policy: TurnAspectPolicy) -> TurnAspectPolicy:
		return replace(policy, presets=frozenset((p for p in policy.presets if TurnAspectPolicy.ANALYTICAL_PRESET != p))) if policy.is_analytical() else policy