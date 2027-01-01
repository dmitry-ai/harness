# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
from Df.Harness.Command.CommandParser import CommandParser
# 2027-01-01
# "Suppress SyntaxWarning in shell-fragment Python AST parsing via QuietPythonAst":
# https://github.com/dmitry-ai/harness/issues/1641
from Df.Harness.Command.QuietPythonAst import QuietPythonAst
from Df.Harness.lib.trace_common import dfh_iter_antigravity_subagents, dfh_parse_tool_args
import ast
# 2026-12-14 "Track positive primary inspection steps across platform turn scanners": https://github.com/dmitry-ai/harness/issues/718
_DOTNET_WRITE_TOKENS = ('appendallbytes(', 'appendalllines(', 'appendalltext(', 'writeallbytes(', 'writealllines(', 'writealltext(')
_GH_MUTATING_PREFIXES = ('--field=', '--input=', '--raw-field=', '-F', '-f')
_GH_VAL_FLAGS = frozenset({'--hostname', '--jq', '--repo', '--template', '-R'})
_GIT_VAL_FLAGS = frozenset({'--config-env', '--git-dir', '--namespace', '--work-tree', '-C', '-c'})
_INSPECTION_HARNESS_SUBS = frozenset({'capture-dom', 'check-project', 'collect', 'collect-browser', 'collect-http', 'doctor', 'evidence-query', 'extract', 'extract-file', 'git-read', 'perf-profile-tests', 'perf-timesheet', 'run-tests', 'shadow-replay', 'test-watchdog', 'validate-analysis', 'xref-check'})
_INSPECTION_ISSUE_ACTIONS = frozenset({'audit-repo', 'fetch'})
_KB_PERSIST_SUBS = frozenset({'capture-dom', 'collect', 'collect-browser', 'collect-http', 'extract', 'extract-file', 'save-analysis'})
_NON_INSPECTION_SCRIPTS = frozenset({'check_markdown_slop.py', 'check_pre_invocation.py', 'check_rules_and_server_gate.py', 'check_stop_gate.py', 'df_article.py', 'df_proposal.py', 'df_text.py', 'generate_context.py', 'git_shim.py', 'safe_commit.py', 'snapshot_draft.py', 'split_project_rules.py', 'validate_anchors.py', 'validate_statements.py', 'validate_step.py'})
_NON_INSPECTION_SHELL_EXES = frozenset({'[console]::inputencoding', '[console]::outputencoding', '[system.console]::inputencoding', '[system.console]::outputencoding', 'cd', 'chcp', 'clear', 'cls', 'copy', 'copy-item', 'cp', 'del', 'echo', 'erase', 'mkdir', 'move', 'move-item', 'mv', 'new-item', 'ni', 'out-null', 'pop-location', 'popd', 'printf', 'push-location', 'pushd', 'pwd', 'rd', 'remove-item', 'ren', 'rename-item', 'ri', 'rm', 'rmdir', 'set-location', 'sleep', 'start-sleep', 'touch', 'true', 'write-host', 'write-output'})
_NON_INSPECTION_SUBAGENT_TYPES = frozenset({'arch-auditor', 'image-generator'})
_PY_WRITE_METHODS = frozenset({'write', 'write_bytes', 'write_text', 'writeallbytes', 'writealltext', 'writelines'})
_READONLY_GH_VERBS = frozenset({'checks', 'diff', 'list', 'status', 'view'})
_READONLY_GIT_SUBS = frozenset({'blame', 'cat-file', 'check-ignore', 'describe', 'diff', 'for-each-ref', 'grep', 'log', 'ls-files', 'ls-remote', 'ls-tree', 'merge-base', 'name-rev', 'reflog', 'rev-list', 'rev-parse', 'shortlog', 'show', 'show-ref', 'status', 'whatchanged'})
_READONLY_INSPECT_TOOLS = frozenset({'browser_subagent', 'find_by_name', 'glob', 'grep', 'grep_search', 'list', 'list_dir', 'list_resources', 'read_resource', 'read_url_content', 'view_code_item', 'view_file_outline'})
_SCRATCH_PATH_TOKENS = ('ꘖ/data/scratch/', 'ꘖ/data/continuation.md')
_SERVICE_SUBS = frozenset({'adopt-requests', 'answer-check', 'answer-prepare', 'authorize', 'evidence-query', 'journal-sync', 'native-executor-metadata', 'native-review-proof', 'prepare-review', 'reconcile-unprepared-delivery', 'record-review', 'recover-checkpoint', 'recover-turn-violation', 'review-disposition', 'review-input', 'turn-begin', 'unadopt-requests'})
_SHELL_WRITE_EXES = frozenset({'ac', 'add-content', 'clear-content', 'clc', 'out-file', 'sc', 'set-content', 'set-item', 'tee'})
_SUBAGENT_ROLE_KEYS = ('agent', 'agent_type', 'role', 'subagent_type', 'task_name', 'type_name')
# @used-by :func:`_gh_is_readonly()`
def _gh_api_is_mutating(args: tuple[str, ...]) -> bool:
	r, i, n = (False, 0, len(args))
	while i < n and (not r):
		a = args[i]
		if a in ('--field', '--input', '--raw-field', '-F', '-f') or a.startswith(_GH_MUTATING_PREFIXES):
			r = True
		else:
			r, i = _gh_method_mutates(args, i)
		i += 1
	return r
# @used-by :func:`_inv_is_generic_inspection()`
def _gh_is_readonly(args: tuple[str, ...]) -> bool:
	pos = _gh_positional_args(args)
	if not pos:
		r = False
	elif pos[0] in ('search', 'status'):
		r = True
	elif 'api' == pos[0]:
		r = not _gh_api_is_mutating(args)
	else:
		r = 2 <= len(pos) and pos[1] in _READONLY_GH_VERBS
	return r
# @used-by :func:`_gh_api_is_mutating()`
def _gh_method_mutates(args: tuple[str, ...], i: int) -> tuple[bool, int]:
	a, r, nxt = (args[i], False, i)
	if a in ('--method', '-X'):
		nxt = i + 1
		r = 'GET' != (args[nxt].upper() if nxt < len(args) else '')
	elif a.startswith('--method='):
		r = 'GET' != a.split('=', 1)[1].upper()
	elif a.startswith('-X') and 2 < len(a):
		r = 'GET' != a[2:].lstrip('=').upper()
	return (r, nxt)
# @used-by :func:`_gh_is_readonly()`
def _gh_positional_args(args: tuple[str, ...]) -> list[str]:
	pos, i, n = ([], 0, len(args))
	while i < n:
		tok = args[i]
		if tok in _GH_VAL_FLAGS:
			i += 2
		elif tok.startswith('-'):
			i += 1
		else:
			pos.append(tok.lower())
			i += 1
	return pos
# @used-by :func:`_inv_is_generic_inspection()`
def _git_subcommand(args: tuple[str, ...]) -> str:
	r, i, n = ('', 0, len(args))
	while i < n:
		tok = args[i]
		if tok in _GIT_VAL_FLAGS:
			i += 2
		elif tok.startswith('-'):
			i += 1
		else:
			r = tok.lower()
			break
	return r
# @used-by :func:`dfh_is_investigation_subagent()`
def _has_non_inspection_role(raw_args: Any) -> bool:
	args = raw_args if isinstance(raw_args, dict) else dfh_parse_tool_args(raw_args)
	return any((str(args.get(k) or '').strip().lower() in _NON_INSPECTION_SUBAGENT_TYPES for k in _SUBAGENT_ROLE_KEYS if args.get(k)))
# @used-by :func:`_inv_is_generic_inspection()`
def _inv_is_data_segment(inv: Any) -> bool:
	if not inv.tokens:
		r = True
	elif 'here_string' == inv.tokens[0].kind:
		r = True
	elif 1 == len(inv.tokens):
		tok0 = inv.tokens[0]
		r = inv.raw_segment.strip().startswith('$') or (bool(tok0.quote) and ('/' not in tok0.value) and ('\\' not in tok0.value))
	else:
		r = False
	return r
# @used-by :func:`_inv_is_inspection()`
def _inv_is_generic_inspection(inv: Any, prev_herestr: str) -> bool:
	if _inv_is_data_segment(inv) or _inv_is_non_inspection_shell(inv):
		r = False
	elif 'git' == inv.executable:
		r = _git_subcommand(inv.args) in _READONLY_GIT_SUBS
	elif 'gh' == inv.executable:
		r = _gh_is_readonly(inv.args)
	elif inv.is_python:
		r = _py_inv_is_inspection(inv, prev_herestr)
	else:
		r = _inv_script_name(inv) not in _NON_INSPECTION_SCRIPTS
	return r
# @used-by :func:`_inv_is_inspection()`
def _inv_is_hit_inspection(hit: tuple[str, str]) -> bool:
	if hit[0] in ('harness', 'upwork_project'):
		r = hit[1] in _INSPECTION_HARNESS_SUBS
	elif 'df_github_issue' == hit[0]:
		r = hit[1] in _INSPECTION_ISSUE_ACTIONS
	else:
		r = False
	return r
# @used-by :func:`dfh_classify_shell_tracking()`
def _inv_is_inspection(inv: Any, hit: tuple[str, str] | None, prev_herestr: str) -> bool:
	if inv.is_non_exec:
		r = False
	elif None is not hit:
		r = _inv_is_hit_inspection(hit)
	else:
		r = _inv_is_generic_inspection(inv, prev_herestr)
	return r
# @used-by :func:`dfh_classify_shell_tracking()`
def _inv_is_kb_write(inv: Any, sub: str, has_kb: bool) -> bool:
	return has_kb and ('answer-prepare' != sub) and (inv.executable in _SHELL_WRITE_EXES or any((k in inv.python_target.lower() for k in ('write_bytes', 'write_text'))) or any((k in inv.raw_segment.lower() for k in _DOTNET_WRITE_TOKENS)))
# @used-by :func:`_inv_is_generic_inspection()`
def _inv_is_non_inspection_shell(inv: Any) -> bool:
	low = inv.raw_segment.lower()
	is_cat_stdin = 'cat' == inv.executable and (not any((a and (not a.startswith('-')) for a in inv.args)))
	is_dotnet_wr = any((k in low for k in _DOTNET_WRITE_TOKENS))
	return inv.executable in _NON_INSPECTION_SHELL_EXES or inv.executable in _SHELL_WRITE_EXES or is_cat_stdin or is_dotnet_wr
# @used-by :func:`_inv_is_generic_inspection()`
# @used-by :func:`_py_inv_is_inspection()`
def _inv_script_name(inv: Any) -> str:
	raw = inv.python_target if inv.is_python and 'script' == inv.python_target_kind else inv.raw_executable
	return str(raw or '').replace('\\', '/').rstrip('/').lower().rsplit('/', 1)[-1]
# @used-by :func:`_py_inv_is_inspection()`
def _is_non_inspection_inline(code: str) -> bool:
	# 2027-01-01
	# "Suppress SyntaxWarning in shell-fragment Python AST parsing via QuietPythonAst":
	# https://github.com/dmitry-ai/harness/issues/1641
	tree = QuietPythonAst.parse(code.strip())
	return None is tree or (not tree.body) or any((_is_write_call_node(n) for n in ast.walk(tree))) or all((_is_trivial_stmt(st) for st in tree.body))
# @used-by :func:`dfh_is_investigation_subagent()`
def _is_spawn_tool(name: str) -> bool:
	return _tool_leaf_name(name) in ('invoke_subagent', 'spawn_agent', 'subagent')
# @used-by :func:`_is_write_call_node()`
def _is_stream_write(fn: ast.Attribute) -> bool:
	val = fn.value
	is_std = (isinstance(val, ast.Name) and val.id in ('stderr', 'stdout')) or (isinstance(val, ast.Attribute) and val.attr in ('stderr', 'stdout'))
	return is_std and fn.attr.lower() in ('write', 'writelines')
# @used-by :func:`_is_non_inspection_inline()`
def _is_trivial_stmt(stmt: ast.stmt) -> bool:
	r = isinstance(stmt, (ast.Import, ast.ImportFrom, ast.Pass))
	if (not r) and isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call):
		fn = stmt.value.func
		is_noop = (isinstance(fn, ast.Name) and 'print' == fn.id) or (isinstance(fn, ast.Attribute) and 'exit' == fn.attr)
		if is_noop:
			args = list(stmt.value.args) + [kw.value for kw in stmt.value.keywords]
			r = not any((isinstance(sub, ast.Call) for a in args for sub in ast.walk(a)))
	return r
# @used-by :func:`_is_non_inspection_inline()`
def _is_write_call_node(node: ast.AST) -> bool:
	r = False
	if isinstance(node, ast.Call):
		fn = node.func
		if isinstance(fn, ast.Attribute):
			if 'open' == fn.attr:
				pos_idx = 1 if isinstance(fn.value, ast.Name) and fn.value.id in ('builtins', 'codecs', 'io') else 0
				r = _open_mode_is_write(node, pos_idx=pos_idx)
			else:
				r = fn.attr.lower() in _PY_WRITE_METHODS and (not _is_stream_write(fn))
		elif isinstance(fn, ast.Name) and 'open' == fn.id:
			r = _open_mode_is_write(node)
	return r
# @used-by :func:`dfh_is_inspection_read_path()`
# @used-by :func:`dfh_is_scratch_path()`
def _norm_slashes(text: str) -> str:
	r = str(text or '').strip().lower().replace('\\ua616', 'ꘖ').replace('\\', '/')
	while '//' in r:
		r = r.replace('//', '/')
	return r
# @used-by :func:`_is_write_call_node()`
def _open_mode_is_write(node: ast.Call, *, pos_idx: int=1) -> bool:
	mode_arg = node.args[pos_idx] if pos_idx < len(node.args) else None
	if None is mode_arg:
		for kw in node.keywords:
			if 'mode' == kw.arg:
				mode_arg = kw.value
				break
	return isinstance(mode_arg, ast.Constant) and isinstance(mode_arg.value, str) and any((ch in mode_arg.value for ch in 'wax+'))
# @used-by :func:`_inv_is_generic_inspection()`
def _py_inv_is_inspection(inv: Any, prev_herestr: str) -> bool:
	if 'inline_code' == inv.python_target_kind:
		r = not _is_non_inspection_inline(inv.python_target)
	elif 'stdin' == inv.python_target_kind:
		r = bool(prev_herestr) and (not _is_non_inspection_inline(prev_herestr))
	elif 'script' == inv.python_target_kind:
		r = _inv_script_name(inv) not in _NON_INSPECTION_SCRIPTS
	else:
		r = 'module' == inv.python_target_kind
	return r
# @used-by :func:`_is_spawn_tool()`
# @used-by :func:`dfh_is_investigation_subagent()`
def _tool_leaf_name(name: str) -> str:
	return str(name or '').strip().rsplit(':', 1)[-1].rsplit('/', 1)[-1].rsplit('.', 1)[-1].lower()
# @used-by :func:`Df.Harness.lib.trace_effects._track_turn_steps()`
# @used-by tests/241–260/248.py::T248::t2
def dfh_classify_shell_tracking(shell_cmd: str, has_kb: bool) -> tuple[bool, bool, bool, bool, bool]:
	is_kb, is_svc, is_prep, is_rec, has_insp, prev_hs = (False, False, False, False, False, '')
	for inv in CommandParser.parse_all(shell_cmd):
		hit = CommandParser.classify_invocation(inv)
		sub = hit[1] if None is not hit else ''
		is_prep = is_prep or 'answer-prepare' == sub
		is_rec = is_rec or ('recover-checkpoint' == sub and '--dry-run' not in inv.args)
		is_kb = is_kb or sub in _KB_PERSIST_SUBS or _inv_is_kb_write(inv, sub, has_kb)
		is_svc = is_svc or (None is not hit and (hit[0] in ('df_github_issue', 'validate_links') or sub in _SERVICE_SUBS))
		has_insp = has_insp or _inv_is_inspection(inv, hit, prev_hs)
		prev_hs = inv.tokens[0].value if inv.tokens and 'here_string' == inv.tokens[0].kind else ''
	return (is_kb, is_svc, is_prep, is_rec, has_insp)
# @used-by :func:`Df.Harness.lib.trace_effects.dfh_summarize_turn_activity()`
def dfh_count_inspection_steps(inspection_steps, sub_steps, kb_steps, f_reads) -> int:
	if None is not inspection_steps:
		r = len(set(inspection_steps))
	else:
		read_steps = {st for st, p in f_reads if dfh_is_inspection_read_path(p)}
		r = len(read_steps | set(sub_steps) | set(kb_steps))
	return r
# @used-by :func:`dfh_count_inspection_steps()`
# @used-by :func:`dfh_is_primary_inspection_step()`
def dfh_is_inspection_read_path(target_path: str, transcript_tokens: tuple[str, ...]=()) -> bool:
	norm = _norm_slashes(target_path)
	t_tokens = tuple((tok.lower() for tok in (('transcript_full.jsonl', 'transcript.jsonl') + tuple(transcript_tokens or ()))))
	return bool(norm) and (not dfh_is_scratch_path(target_path)) and (not any((tok in norm for tok in t_tokens)))
# @used-by :func:`Df.Harness.lib.trace_effects._track_turn_steps()`
def dfh_is_investigation_subagent(name: str, raw_args: Any) -> bool:
	leaf = _tool_leaf_name(name)
	if 'invoke_subagent' == leaf:
		subs = dfh_iter_antigravity_subagents({'args': raw_args, 'name': 'invoke_subagent'})
		r = any((str(s.get('TypeName') or '').strip().lower() not in _NON_INSPECTION_SUBAGENT_TYPES for s in subs))
	elif _is_spawn_tool(name):
		r = not _has_non_inspection_role(raw_args)
	else:
		r = False
	return r
# @used-by :func:`Df.Harness.lib.trace_effects._track_turn_steps()`
def dfh_is_primary_inspection_step(name: str, is_read_tool: bool, target_path: str, shell_insp: bool, has_subagent: bool, transcript_tokens: tuple[str, ...]=()) -> bool:
	norm = str(name or '').strip().rsplit(':', 1)[-1].rsplit('/', 1)[-1].lower()
	is_mcp = norm.startswith(('mcp_', 'mcp__')) or any((seg.startswith(('mcp_', 'mcp__')) for seg in norm.split('.')))
	leaf = norm.rsplit('.', 1)[-1]
	return has_subagent or shell_insp or is_mcp or (leaf in _READONLY_INSPECT_TOOLS) or (is_read_tool and dfh_is_inspection_read_path(target_path, transcript_tokens))
# @used-by :func:`Df.Harness.lib.trace_effects._track_kb_and_service_steps()`
# @used-by :func:`dfh_is_inspection_read_path()`
def dfh_is_scratch_path(text: str) -> bool:
	norm = _norm_slashes(text)
	return any((tok in norm for tok in _SCRATCH_PATH_TOKENS))