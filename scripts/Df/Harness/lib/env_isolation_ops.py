# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
import ast
import os
# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
import textwrap
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
HOST_PROFILE_ENV_VARS = ('ANTIGRAVITY_ACCOUNT', 'ANTIGRAVITY_APP_DATA_DIR', 'CODEX_HOME')
# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
WORKTREE_LAND_GATE_CONTRACTS: dict[str, dict[str, tuple[tuple[str, str], ...]]] = {
	'run_parallel_tests': {'scaling_tests': (('1–20/5.py', 'T5.t6'),), 'timeout_tests': (('1–20/5.py', 'T5.t6'),)},
	'run_polyglot_land_tests': {'timeout_tests': (('1–20/19.py', 'T19.t1'),)},
	'run_repo_health_check': {'timeout_tests': (('1–20/19.py', 'T19.t2'),)},
	'verify_worktree_answer_gate_corpus': {'timeout_tests': (('1–20/19.py', 'T19.t3'),)},
	'verify_worktree_python_changes': {'scaling_tests': (('1–20/19.py', 'T19.t4'), ('1–20/6.py', 'T6.t4'))},
	'verify_worktree_xref_changes': {'scaling_tests': (('1–20/19.py', 'T19.t5'), ('1–20/6.py', 'T6.t9'))},
}
_ENV_AUDIT_TOKENS = ('answer-prepare', 'build_answer_metadata', 'build_github_issue_metadata', 'build_problem_metadata', 'cleanup-report', 'cleanup_report', 'format_answer_metadata_header', 'format_github_issue_metadata_header', 'format_problem_metadata_block', 'prepend_github_issue_metadata', 'problem-metadata', 'record_cleanup_answer')
# 2027-01-01
# "Skip UTF-8 decode on non-matching test files in dfh_audit_metadata_test_env_isolation":
# https://github.com/dmitry-ai/harness/issues/1622
_ENV_AUDIT_TOKENS_B, _HOST_PROFILE_ENV_BYTES = (tuple((t.encode('ascii') for t in _ENV_AUDIT_TOKENS)), tuple((v.encode('ascii') for v in HOST_PROFILE_ENV_VARS)))
_METADATA_CLI_COMMANDS = frozenset({'answer-prepare', 'cleanup-report', 'problem-metadata'})
_METADATA_SYMBOLS = frozenset({'build_answer_metadata', 'build_github_issue_metadata', 'build_problem_metadata', 'cleanup_report', 'format_answer_metadata_header', 'format_github_issue_metadata_header', 'format_problem_metadata_block', 'prepend_github_issue_metadata', 'record_cleanup_answer'})
_SUBPROCESS_RUNNERS = frozenset({'Popen', 'check_call', 'check_output', 'run'})
_WORKTREE_LAND_GATE_FUNCS = frozenset({'_merge_and_finalize', '_post_merge_checks', '_rebase_and_test', '_run_land_checks', '_run_land_tests', 'worktree_land', 'worktree_land_batch'})
# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
# @used-by :func:`dfh_audit_metadata_test_env_isolation()`
def _audit_file_full(rel: str, src: str) -> list[str]:
	errs, src_lines, tree = ([], src.splitlines(), ast.parse(src))
	for node in tree.body:
		if isinstance(node, ast.FunctionDef) and _node_has_env_token(src_lines, node):
			errs.extend(_audit_test_function(rel, node))
		elif isinstance(node, ast.ClassDef) and _node_has_env_token(src_lines, node):
			cls_iso = _class_setup_isolates_env(node)
			for item in node.body:
				if isinstance(item, ast.FunctionDef) and _node_has_env_token(src_lines, item):
					errs.extend(_audit_test_function(rel, item, class_isolated=cls_iso))
	return errs
# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
# @used-by :func:`dfh_audit_metadata_test_env_isolation()`
def _audit_file_slices(rel: str, slices: list[tuple[str | None, str, str]]) -> list[str] | None:
	cls_iso = _setup_iso_map(slices)
	errs, ok = ([], None is not cls_iso)
	if None is not cls_iso:
		for cls, _, chunk in slices:
			if _has_env_audit_signal(chunk):
				if None is (fn := _parse_def_slice(chunk)):
					ok = False
					break
				errs.extend(_audit_test_function(rel, fn, class_isolated=bool(cls_iso.get(cls or ''))))
	return errs if ok else None
# @used-by :func:`_audit_file_full()`
# @used-by :func:`_audit_file_slices()`
def _audit_test_function(rel: str, fn: ast.FunctionDef, *, class_isolated: bool=False) -> list[str]:
	if class_isolated:
		errs: list[str] = []
	else:
		# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
		assigns, calls = _collect_fn_nodes(fn)
		isolated, errs = _patch_dict_env_status(rel, fn, assigns, calls)
		# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
		if TestLayoutSpecification.is_test_method_name(fn.name):
			for node in calls:
				if None is not (err := _check_one_metadata_call(rel, fn, node, isolated, assigns)):
					errs.append(err)
	return errs
# @used-by :func:`_check_one_metadata_call()`
# @used-by :func:`_dict_literal_keys()`
# @used-by :func:`_extract_fn_gate_names()`
# @used-by :func:`_has_substantive_assertion()`
# @used-by :func:`_is_metadata_cli_subprocess()`
def _call_name(node: ast.Call) -> str:
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	return node.func.id if isinstance(node.func, ast.Name) else (node.func.attr if isinstance(node.func, ast.Attribute) else '')
# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
# @used-by :func:`_extract_fn_gate_names()`
def _cb_gate_name(val: ast.AST) -> str:
	nm = val.attr if isinstance(val, ast.Attribute) else (val.id if isinstance(val, ast.Name) else '')
	return nm if nm.startswith(('run_', 'verify_')) else ''
# @used-by :func:`_audit_test_function()`
def _check_one_metadata_call(rel: str, fn: ast.FunctionDef, call: ast.Call, isolated: bool, assigns: dict[str, set[str]]) -> str | None:
	name, r = (_call_name(call), None)
	if _is_metadata_cli_subprocess(call) and (not _subprocess_env_isolated(call, isolated, assigns)):
		r = f'{rel}:{fn.name}: unisolated metadata CLI subprocess call'
	elif name in _METADATA_SYMBOLS and None is _kw_value(call, 'env') and (not isolated):
		r = f'{rel}:{fn.name}: metadata call {name} lacks host profile env isolation'
	return r
# @used-by :func:`_patch_dict_env_status()`
def _check_one_patch_dict(rel: str, fn: ast.FunctionDef, call: ast.Call, assigns: dict[str, set[str]]) -> tuple[bool, list[str]]:
	clear_kw = _kw_value(call, 'clear')
	if isinstance(clear_kw, ast.Constant) and True is clear_kw.value:
		r: tuple[bool, list[str]] = (True, [])
	else:
		keys = _dict_literal_keys(call.args[1], assigns)
		if None is keys:
			r = (False, [])
		else:
			missing = [k for k in HOST_PROFILE_ENV_VARS if k not in keys]
			if not missing:
				r = (True, [])
			elif keys & set(HOST_PROFILE_ENV_VARS):
				r = (False, [f"{rel}:{fn.name}: partial os.environ patch missing {', '.join(missing)}"])
			else:
				r = (False, [])
	return r
# @used-by :func:`_audit_file_full()`
def _class_setup_isolates_env(cls_node: ast.ClassDef) -> bool:
	r = False
	for item in cls_node.body:
		if isinstance(item, ast.FunctionDef) and 'setUp' == item.name:
			# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
			assigns, calls = _collect_fn_nodes(item)
			iso, errs = _patch_dict_env_status(cls_node.name, item, assigns, calls)
			r = iso and (not errs)
			break
	return r
# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
# @used-by :func:`_audit_test_function()`
# @used-by :func:`_class_setup_isolates_env()`
# @used-by :func:`_setup_iso_map()`
def _collect_fn_nodes(fn: ast.FunctionDef) -> tuple[dict[str, set[str]], list[ast.Call]]:
	assigns, calls = ({}, [])
	for node in ast.walk(fn):
		if isinstance(node, ast.Call):
			calls.append(node)
		elif isinstance(node, ast.Assign) and 1 == len(node.targets) and isinstance(node.targets[0], ast.Name) and None is not (keys := _dict_literal_keys(node.value, assigns)):
			assigns[node.targets[0].id] = keys
	return (assigns, calls)
# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
# @used-by :func:`_step_def_line()`
def _def_body_end(lines: list[str], start: int, ind: int) -> int | None:
	j, n = (start + 1, len(lines))
	while j < n and (not (s := lines[j].lstrip(' \t')) or s.startswith('#') or len(lines[j]) - len(s) > ind):
		j += 1
	return None if j < n and lines[j].lstrip(' \t').startswith((')', ']', '}')) else j
# @used-by :func:`_check_one_patch_dict()`
# @used-by :func:`_collect_fn_nodes()`
# @used-by :func:`_subprocess_env_isolated()`
def _dict_literal_keys(expr: ast.expr, assigns: dict[str, set[str]]) -> set[str] | None:
	if isinstance(expr, ast.Dict):
		r: set[str] | None = {k.value for k in expr.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)}
	elif isinstance(expr, ast.Name) and expr.id in assigns:
		r = assigns[expr.id]
	elif isinstance(expr, ast.Call) and _call_name(expr) in {'isolated_host_env', 'isolated_subprocess_env'}:
		r = set(HOST_PROFILE_ENV_VARS)
	else:
		r = None
	return r
# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
# @used-by :func:`_extract_wf_gates()`
def _extract_fn_gate_names(fn: ast.FunctionDef) -> set[str]:
	gates: set[str] = set()
	for sub in ast.walk(fn):
		if isinstance(sub, ast.Call):
			if (nm := _call_name(sub)).startswith(('run_', 'verify_')):
				gates.add(nm)
			gates.update((cb for kw in sub.keywords if None is not kw.arg and kw.arg.endswith('_fn') and (cb := _cb_gate_name(kw.value))))
		elif isinstance(sub, ast.Dict):
			gates.update((cb for k, v in zip(sub.keys, sub.values) if isinstance(k, ast.Constant) and isinstance(k.value, str) and k.value.endswith('_fn') and (cb := _cb_gate_name(v))))
	return gates
# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
# @used-by :func:`_extract_worktree_land_gates()`
def _extract_verifier_gates(src: str) -> set[str]:
	slices = _scan_def_slices(src)
	fns = [_parse_def_slice(c) for _, _, c in slices if 'run_' in c or 'verify_' in c] if None is not slices else None
	roots: list[ast.AST] = fns if None is not fns and all((None is not f for f in fns)) else [ast.parse(src)]
	return {sub.func.id for root in roots for sub in ast.walk(root) if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id.startswith(('run_', 'verify_'))}
# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
# @used-by :func:`_extract_worktree_land_gates()`
def _extract_wf_gates(src: str) -> set[str]:
	slices = _scan_def_slices(src)
	fns = [_parse_def_slice(c) for cls, nm, c in slices if None is cls and nm in _WORKTREE_LAND_GATE_FUNCS] if None is not slices else None
	targets = [f for f in fns if None is not f] if None is not fns and all((None is not f for f in fns)) else [n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name in _WORKTREE_LAND_GATE_FUNCS]
	return {g for fn in targets for g in _extract_fn_gate_names(fn)}
# @used-by :func:`dfh_audit_worktree_land_gate_contracts()`
def _extract_worktree_land_gates(worktree_flow_py: Path) -> set[str]:
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	gates = _extract_wf_gates(worktree_flow_py.read_text(encoding='utf-8'))
	verifier_py = worktree_flow_py.parents[1] / 'Df/Harness/Git/WorktreeRebaseVerifier.py' if 1 < len(worktree_flow_py.parents) else None
	if None is not verifier_py and verifier_py.is_file():
		gates.update(_extract_verifier_gates(verifier_py.read_text(encoding='utf-8')))
	return gates
# @used-by :func:`_resolve_test_method()`
def _find_test_method(tree: ast.Module, qualname: str) -> ast.FunctionDef | None:
	r: ast.FunctionDef | None = None
	if '.' not in qualname:
		r = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and qualname == n.name), None)
	else:
		cls_name, meth_name = qualname.split('.', 1)
		cls_node = next((n for n in tree.body if isinstance(n, ast.ClassDef) and cls_name == n.name), None)
		if None is not cls_node:
			r = next((item for item in cls_node.body if isinstance(item, ast.FunctionDef) and meth_name == item.name), None)
	return r
# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
# @used-by :func:`_audit_file_slices()`
# @used-by :func:`_node_has_env_token()`
# @used-by tests/1–20/19.py::T19::t9
def _has_env_audit_signal(text: str) -> bool:
	# 2026-12-27 "Eliminate PreToolUse lazy-import and env-audit duration regressions": https://github.com/dmitry-ai/harness/issues/1042
	return ('.dict' in text and 'environ' in text and any((v in text for v in HOST_PROFILE_ENV_VARS))) or any((tok in text for tok in _ENV_AUDIT_TOKENS))
# @used-by :func:`_verify_contract_test_ref()`
def _has_substantive_assertion(fn: ast.FunctionDef) -> bool:
	return any((isinstance(n, ast.Assert) or (isinstance(n, ast.Call) and _call_name(n).startswith('assert')) for n in ast.walk(fn)))
# @used-by :func:`_is_patch_dict_environ()`
def _is_environ_target(arg: ast.expr) -> bool:
	return (isinstance(arg, ast.Constant) and 'os.environ' == arg.value) or (isinstance(arg, ast.Attribute) and 'environ' == arg.attr)
# @used-by :func:`_check_one_metadata_call()`
def _is_metadata_cli_subprocess(call: ast.Call) -> bool:
	if not call.args or _call_name(call) not in _SUBPROCESS_RUNNERS:
		r = False
	else:
		strs = {n.value for n in ast.walk(call.args[0]) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
		r = bool(strs & _METADATA_CLI_COMMANDS) and (not (strs & {'-h', '--help'}))
	return r
# @used-by :func:`_patch_dict_env_status()`
def _is_patch_dict_environ(call: ast.Call) -> bool:
	return isinstance(call.func, ast.Attribute) and 'dict' == call.func.attr and 2 <= len(call.args) and _is_environ_target(call.args[0])
# @used-by :func:`_check_one_metadata_call()`
# @used-by :func:`_check_one_patch_dict()`
# @used-by :func:`_subprocess_env_isolated()`
def _kw_value(call: ast.Call, name: str) -> ast.expr | None:
	return next((kw.value for kw in call.keywords if name == kw.arg), None)
# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
# @used-by :func:`_audit_file_full()`
def _node_has_env_token(src_lines: list[str], node: ast.AST) -> bool:
	decs = getattr(node, 'decorator_list', ())
	st = max(0, min((int(d.lineno) for d in decs), default=int(getattr(node, 'lineno', 1))) - 1)
	return _has_env_audit_signal('\n'.join(src_lines[st:int(getattr(node, 'end_lineno', st + 1))]))
# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
# @used-by :func:`_audit_file_slices()`
# @used-by :func:`_extract_verifier_gates()`
# @used-by :func:`_extract_wf_gates()`
# @used-by :func:`_resolve_test_method()`
# @used-by :func:`_setup_iso_map()`
def _parse_def_slice(chunk: str) -> ast.FunctionDef | None:
	try:
		body = ast.parse(textwrap.dedent(chunk)).body
	except SyntaxError:
		r: ast.FunctionDef | None = None
	else:
		r = body[0] if 1 == len(body) and isinstance(body[0], ast.FunctionDef) else None
	return r
# @used-by :func:`_audit_test_function()`
# @used-by :func:`_class_setup_isolates_env()`
# @used-by :func:`_setup_iso_map()`
def _patch_dict_env_status(rel: str, fn: ast.FunctionDef, assigns: dict[str, set[str]], calls: list[ast.Call]) -> tuple[bool, list[str]]:
	isolated, errs = (False, [])
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	for node in calls:
		if _is_patch_dict_environ(node):
			iso, node_errs = _check_one_patch_dict(rel, fn, node, assigns)
			isolated = isolated or iso
			errs.extend(node_errs)
	return (isolated, errs)
# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
# @used-by :func:`_verify_contract_test_ref()`
def _resolve_test_method(path: Path, qualname: str, parsed: dict[Path, dict]) -> ast.FunctionDef | None:
	if path not in parsed:
		src = path.read_text(encoding='utf-8')
		parsed[path] = {'slices': _scan_def_slices(src), 'src': src, 'tree': None}
	entry, want = (parsed[path], tuple(qualname.split('.', 1)) if '.' in qualname else (None, qualname))
	if None is not entry['slices']:
		hit = next((c for cls, nm, c in entry['slices'] if want == (cls, nm)), None)
		r = None if None is hit else (_parse_def_slice(hit) or _find_test_method(entry['tree'] or ast.parse(entry['src']), qualname))
	else:
		entry['tree'] = entry['tree'] or ast.parse(entry['src'])
		r = _find_test_method(entry['tree'], qualname)
	return r
# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
# @used-by :func:`_extract_verifier_gates()`
# @used-by :func:`_extract_wf_gates()`
# @used-by :func:`_resolve_test_method()`
# @used-by :func:`dfh_audit_metadata_test_env_isolation()`
def _scan_def_slices(src: str) -> list[tuple[str | None, str, str]] | None:
	if '"""' in src or "'''" in src or '\\\n' in src:
		r: list[tuple[str | None, str, str]] | None = None
	else:
		lines, out, cur_cls, pend_dec, i, bad = (src.splitlines(), [], None, None, 0, False)
		while i < len(lines) and (not bad):
			s = lines[i].lstrip(' \t')
			if not s or s.startswith('#'):
				i += 1
			else:
				ind = len(lines[i]) - len(s)
				cur_cls = None if None is not cur_cls and ind <= cur_cls[1] else cur_cls
				i, cur_cls, pend_dec, bad = _step_def_line(lines, i, s, ind, cur_cls, pend_dec, out)
		r = None if bad else out
	return r
# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
# @used-by :func:`_audit_file_slices()`
def _setup_iso_map(slices: list[tuple[str | None, str, str]]) -> dict[str, bool] | None:
	iso_map, ok = ({}, True)
	for cls, fname, chunk in slices:
		# 2026-12-27 "Eliminate PreToolUse lazy-import and env-audit duration regressions": https://github.com/dmitry-ai/harness/issues/1042
		if None is not cls and 'setUp' == fname and '.dict' in chunk and 'environ' in chunk:
			if None is (fn := _parse_def_slice(chunk)):
				ok = False
				break
			assigns, calls = _collect_fn_nodes(fn)
			iso, se = _patch_dict_env_status(cls, fn, assigns, calls)
			iso_map[cls] = iso and (not se)
	return iso_map if ok else None
# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
# @used-by :func:`_scan_def_slices()`
def _step_def_line(lines: list[str], i: int, s: str, ind: int, cur_cls: tuple[str, int] | None, pend_dec: int | None, out: list[tuple[str | None, str, str]]) -> tuple[int, tuple[str, int] | None, int | None, bool]:
	if s.startswith('@'):
		r = (i + 1, cur_cls, i if None is pend_dec else pend_dec, s.count('(') != s.count(')'))
	elif s.startswith('class '):
		r = (i + 1, (s[6:].split('(', 1)[0].split(':', 1)[0].strip(), ind), None, 0 < ind or None is not pend_dec)
	elif s.startswith(('def ', 'async def ')):
		j = _def_body_end(lines, i, ind)
		if None is j:
			r = (len(lines), cur_cls, None, True)
		else:
			if s.startswith('def ') and (0 == ind or None is not cur_cls):
				st = i if None is pend_dec else pend_dec
				out.append(((cur_cls or (None, 0))[0], s[4:].split('(', 1)[0].strip(), '\n'.join(lines[st:j])))
			r = (j, cur_cls, None, False)
	else:
		r = (i + 1, cur_cls, None, False)
	return r
# @used-by :func:`_check_one_metadata_call()`
def _subprocess_env_isolated(call: ast.Call, isolated: bool, assigns: dict[str, set[str]]) -> bool:
	env_kw = _kw_value(call, 'env')
	if None is env_kw:
		r = isolated
	else:
		keys = _dict_literal_keys(env_kw, assigns)
		r = True if None is keys else set(HOST_PROFILE_ENV_VARS).issubset(keys)
	return r
# @used-by :func:`_verify_gate_entry()`
def _verify_contract_test_ref(tests_dir: Path, gate: str, filename: str, qualname: str, parsed: dict[Path, dict] | None=None) -> str | None:
	path = tests_dir / filename
	if not path.is_file():
		r: str | None = f'{gate}: missing contract test file {filename} ({qualname})'
	else:
		# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
		fn = _resolve_test_method(path, qualname, parsed if None is not parsed else {})
		if None is fn:
			r = f'{gate}: missing contract test method {filename}::{qualname}'
		elif not _has_substantive_assertion(fn):
			r = f'{gate}: contract test {filename}::{qualname} has no substantive assertion'
		else:
			r = None
	return r
# @used-by :func:`dfh_audit_worktree_land_gate_contracts()`
def _verify_gate_entry(tests_dir: Path, gate: str, entry: dict[str, tuple[tuple[str, str], ...]], parsed: dict[Path, dict] | None=None) -> list[str]:
	refs = [*entry.get('scaling_tests', ()), *entry.get('timeout_tests', ())]
	errs: list[str] = [] if refs else [f'{gate}: contract entry declares no scaling_tests or timeout_tests']
	for filename, qualname in refs:
		# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
		if None is not (err := _verify_contract_test_ref(tests_dir, gate, filename, qualname, parsed)):
			errs.append(err)
	return errs
# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
# @used-by :meth:`Df.Harness.Completion.EnvIsolationAuditor.EnvIsolationAuditor.run()`
# @used-by tests/1–20/19.py::T19::t7
# @used-by tests/1–20/19.py::T19::t9
# @used-by tests/1–20/2.py::T2::t5
def dfh_audit_metadata_test_env_isolation(tests_dir: Path) -> list[str]:
	errs, tdir = ([], Path(tests_dir))
	for path in TestLayoutSpecification.discover_test_files(tdir):
		# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
		# 2027-01-01
		# "Skip UTF-8 decode on non-matching test files in dfh_audit_metadata_test_env_isolation":
		# https://github.com/dmitry-ai/harness/issues/1622
		raw = path.read_bytes()
		if not ((b'.dict' in raw and b'environ' in raw and any((v in raw for v in _HOST_PROFILE_ENV_BYTES))) or (any((a in raw for a in (b'answer-prepare', b'cleanup', b'metadata'))) and any((t in raw for t in _ENV_AUDIT_TOKENS_B)))):
			continue
		rel, slices = (TestLayoutSpecification.module_selector(path, tdir), _scan_def_slices(src := raw.decode('utf-8')))
		fast = _audit_file_slices(rel, slices) if None is not slices else None
		errs.extend(fast if None is not fast else _audit_file_full(rel, src))
	return errs
# @used-by :meth:`Df.Harness.Completion.EnvIsolationAuditor.EnvIsolationAuditor.run()`
# @used-by tests/1–20/19.py::T19::t7
# @used-by tests/1–20/2.py::T2::t5
def dfh_audit_worktree_land_gate_contracts(scripts_dir: Path, tests_dir: Path, *, registry: dict[str, dict[str, tuple[tuple[str, str], ...]]] | None=None) -> list[str]:
	reg = WORKTREE_LAND_GATE_CONTRACTS if None is registry else registry
	wf_path = Path(scripts_dir) / 'agent_tools/worktree_flow.py'
	if not wf_path.is_file():
		errs = [f'Missing worktree_flow.py at {wf_path.as_posix()}']
	else:
		gates = _extract_worktree_land_gates(wf_path)
		# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
		if not gates:
			errs = [f'No worktree-land gates discovered in {wf_path.as_posix()}']
		else:
			errs = [f'Unregistered worktree-land gate: {g}' for g in sorted(gates) if g not in reg]
			errs.extend((f'Stale worktree-land gate contract (undiscovered): {g}' for g in sorted(set(reg) - gates)))
			parsed: dict[Path, dict] = {}
			for gate in sorted(gates & set(reg)):
				errs.extend(_verify_gate_entry(Path(tests_dir), gate, reg[gate], parsed))
	return errs
# @used-by :func:`dfh_isolated_subprocess_env()`
def dfh_isolated_host_env(**overrides: str) -> dict[str, str]:
	r = {k: '' for k in HOST_PROFILE_ENV_VARS}
	r.update(overrides)
	return r
# @used-by unused
def dfh_isolated_subprocess_env(base: dict[str, str] | None=None, **overrides: str) -> dict[str, str]:
	r = dict(os.environ if None is base else base)
	r.update(dfh_isolated_host_env(**overrides))
	return r