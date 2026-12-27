# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Command.ParsedInvocation import ParsedInvocation
from Df.Harness.Command.ShellLexer import ShellLexer
from Df.Harness.Command.ShellToken import ShellToken
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
from agent_tools.shell_audit import normalize_host_path
import ast
import json
import re
# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
class ShellWriteTargetInspector:
	__MAGENTO_VALUE_FLAGS = frozenset({'--env', '--format', '--include-path', '--m2-versions-root', '--max-file-bytes', '--max-files', '--max-total-bytes', '--mode', '--path', '--store-root'})
	__PS_COPY_SKIP_FLAGS = frozenset({'-credential', '-exclude', '-filter', '-include'})
	__PS_PATH_FLAGS = frozenset({'-filepath', '-literalpath', '-path'})
	__PS_WRITE_EXES = frozenset({'add-content', 'out-file', 'set-content'})
	__SKIP_EXACT = frozenset({'$null', '&', '/dev/null', 'nul'})
	__STRIP_SUFFIXES = ('.bat', '.cmd', '.exe', '.phar')
	__UNRESOLVED_VAR_RE = re.compile(r'\$(?:env:[A-Za-z_][A-Za-z0-9_]*|[A-Za-z_][A-Za-z0-9_]*|\{[^}]+\})|%[A-Za-z_][A-Za-z0-9_]*%', re.IGNORECASE)
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__embedded_targets()`
	# @used-by :meth:`ShellWriteTargetInspector.__extract_inv_targets()`
	@staticmethod
	def __ast_write_paths(code: str, quote: str='') -> list[tuple[str, str, str]]:
		r: list[tuple[str, str, str]] = []
		try:
			tree = ast.parse(code)
		except SyntaxError:
			tree = None
		if None is not tree:
			pvars: dict[str, str] = {}
			for node in ast.walk(tree):
				if isinstance(node, ast.Assign) and 1 == len(node.targets) and isinstance(node.targets[0], ast.Name) and None is not (pv := ShellWriteTargetInspector.__path_lit(node.value)):
					pvars[node.targets[0].id] = pv
				elif isinstance(node, ast.Call) and None is not (tgt := ShellWriteTargetInspector.__call_write_target(node, pvars)):
					r.append((tgt, quote, 'word'))
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__flag_value_token()`
	# @used-by :meth:`ShellWriteTargetInspector.__step_magento_tok()`
	@staticmethod
	def __attached_quote(rhs_raw: str, fallback: str) -> str:
		toks = ShellLexer(rhs_raw).tokenize() if rhs_raw else []
		return toks[0].quote if 1 == len(toks) and toks[0].quote in ('single', 'double') else ('' if 'mixed' == fallback else fallback)
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__ast_write_paths()`
	@staticmethod
	def __call_write_target(node: ast.Call, pvars: dict[str, str]) -> str | None:
		fn, r = (node.func, None)
		if isinstance(fn, ast.Name) and 'open' == fn.id and ShellWriteTargetInspector.__open_is_write(node) and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
			r = node.args[0].value
		elif isinstance(fn, ast.Attribute) and fn.attr in ('write_bytes', 'write_text'):
			r = pvars.get(fn.value.id) if isinstance(fn.value, ast.Name) else ShellWriteTargetInspector.__path_lit(fn.value)
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__shell_tool_targets()`
	@classmethod
	def __copy_move_targets(cls, exe: str, toks: tuple[ShellToken, ...]) -> list[tuple[str, str, str]]:
		dest = cls.__flag_value_token(toks, frozenset({'-destination', '-t', '--target-directory'}))
		if None is not dest:
			r = [(dest.value, dest.quote, dest.kind)]
		else:
			is_ps = exe in ('copy-item', 'move-item')
			has_src = is_ps and None is not cls.__flag_value_token(toks, frozenset({'-path', '-literalpath'}))
			skip = (cls.__PS_COPY_SKIP_FLAGS | frozenset({'-path', '-literalpath'})) if is_ps else frozenset()
			pos = cls.__positional_tokens(toks, skip)
			tgt = (pos[0] if pos else None) if has_src else (pos[-1] if 2 <= len(pos) else None)
			r = [(tgt.value, tgt.quote, tgt.kind)] if None is not tgt else []
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__extract_inv_targets()`
	@classmethod
	def __embedded_targets(cls, inv: ParsedInvocation) -> list[tuple[str, str, str]]:
		out: list[tuple[str, str, str]] = []
		for idx, tok in enumerate(inv.tokens):
			if tok.kind in ('here_string', 'heredoc'):
				out.extend(cls.__ast_write_paths(tok.value, tok.quote))
			elif '[system.io.file]::writeall' in tok.value.lower():
				out.extend(cls.__writeall_token_targets(tok, inv.tokens[idx + 1] if idx + 1 < len(inv.tokens) else None))
		return out
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__partition_inv()`
	@classmethod
	def __extract_inv_targets(cls, inv: ParsedInvocation) -> list[tuple[str, str, str]]:
		r = [(tgt, quote, kind) for op, tgt, quote, kind in CommandParser.redirect_targets_with_meta(inv) if '>' in op and op not in ('1>&2', '2>&1') and tgt]
		exe, arg_toks = (cls.__norm_exe(inv.raw_executable), inv.tokens[1:])
		if exe in cls.__PS_WRITE_EXES:
			r.extend(cls.__ps_cmdlet_targets(arg_toks))
		elif inv.is_python and 'inline_code' == inv.python_target_kind:
			r.extend(cls.__ast_write_paths(inv.python_target, cls.__inline_code_quote(inv)))
		elif exe in ('copy-item', 'cp', 'move-item', 'mv', 'sed', 'tee'):
			r.extend(cls.__shell_tool_targets(exe, arg_toks))
		r.extend(cls.__embedded_targets(inv))
		r.extend(cls.__pull_snapshot_dynamic_targets(inv))
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__copy_move_targets()`
	# @used-by :meth:`ShellWriteTargetInspector.__ps_cmdlet_targets()`
	@staticmethod
	def __flag_value_token(toks: tuple[ShellToken, ...], flags: frozenset[str]) -> ShellToken | None:
		r: ShellToken | None = None
		for i, t in enumerate(toks):
			low = t.value.lower() if 'word' == t.kind else ''
			if low in flags and i + 1 < len(toks):
				r = toks[i + 1]
				break
			if (hit := next((fl for fl in flags if low.startswith(fl + ':') or low.startswith(fl + '=')), '')):
				vq = ShellWriteTargetInspector.__attached_quote(t.raw[len(hit) + 1:], t.quote)
				r = ShellToken(raw=t.raw, value=t.value[len(hit) + 1:], kind=t.kind, quote=vq, span=t.span)
				break
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__extract_inv_targets()`
	@staticmethod
	def __inline_code_quote(inv: ParsedInvocation) -> str:
		return next((inv.tokens[i + 1].quote for i, t in enumerate(inv.tokens[:-1]) if 'word' == t.kind and '-c' == t.value), '')
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__partition_inv()`
	# @used-by :meth:`ShellWriteTargetInspector.__pull_snapshot_dynamic_targets()`
	# @used-by :meth:`ShellWriteTargetInspector.magento_pull_snapshot_targets()`
	@classmethod
	def __is_unresolved_token(cls, raw: str, quote: str, kind: str) -> bool:
		return 'subshell' == kind or ('single' != quote and (raw.startswith('(') or '$(' in raw or bool(cls.__UNRESOLVED_VAR_RE.search(raw))))
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__extract_inv_targets()`
	@classmethod
	def __norm_exe(cls, raw_exe: str) -> str:
		base = Path(str(raw_exe or '').replace('\\', '/')).name.lower()
		hit = next((suf for suf in cls.__STRIP_SUFFIXES if base.endswith(suf)), '')
		return base[:-len(hit)] if hit else base
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__call_write_target()`
	@staticmethod
	def __open_is_write(node: ast.Call) -> bool:
		mode = node.args[1].value if 2 <= len(node.args) and isinstance(node.args[1], ast.Constant) and isinstance(node.args[1].value, str) else next((kw.value.value for kw in node.keywords if 'mode' == kw.arg and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str)), '')
		return bool(mode) and any((ch in mode for ch in ('+', 'a', 'w', 'x')))
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.concrete_targets_for_invocation()`
	# @used-by :meth:`ShellWriteTargetInspector.concrete_write_targets()`
	# @used-by :meth:`ShellWriteTargetInspector.unresolved_dynamic_write_targets()`
	# @used-by :meth:`ShellWriteTargetInspector.unresolved_targets_for_invocation()`
	@classmethod
	def __partition_inv(cls, inv: ParsedInvocation) -> tuple[list[str], list[str]]:
		concrete, unresolved = ([], [])
		for raw, quote, kind in cls.__extract_inv_targets(inv):
			txt = str(raw or '').strip()
			if not txt or txt.lower() in cls.__SKIP_EXACT or txt.startswith('&'):
				continue
			(unresolved if cls.__is_unresolved_token(txt, quote, kind) else concrete).append(txt)
		return (concrete, unresolved)
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__ast_write_paths()`
	# @used-by :meth:`ShellWriteTargetInspector.__call_write_target()`
	@staticmethod
	def __path_lit(node: ast.AST) -> str | None:
		name = (node.func.id if isinstance(node.func, ast.Name) else (node.func.attr if isinstance(node.func, ast.Attribute) else '')) if isinstance(node, ast.Call) else ''
		return node.args[0].value if name in ('Path', 'PosixPath', 'PurePath', 'PurePosixPath', 'PureWindowsPath', 'WindowsPath') and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str) else None
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__copy_move_targets()`
	@staticmethod
	def __positional_tokens(toks: tuple[ShellToken, ...], skip_val_flags: frozenset[str]) -> list[ShellToken]:
		pos, i = ([], 0)
		while i < len(toks):
			t = toks[i]
			if 'word' == t.kind and t.value.lower() in skip_val_flags:
				i += 2
				continue
			if 'subshell' == t.kind or ('word' == t.kind and t.value and (not t.value.startswith('-'))):
				pos.append(t)
			i += 1
		return pos
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__extract_inv_targets()`
	@classmethod
	def __ps_cmdlet_targets(cls, toks: tuple[ShellToken, ...]) -> list[tuple[str, str, str]]:
		hit = cls.__flag_value_token(toks, cls.__PS_PATH_FLAGS)
		if None is not hit:
			r = [(hit.value, hit.quote, hit.kind)]
		else:
			first = next((t for t in toks if 'subshell' == t.kind or ('word' == t.kind and t.value and (not t.value.startswith('-')))), None)
			r = [(first.value, first.quote, first.kind)] if None is not first else []
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__extract_inv_targets()`
	# @used-by :meth:`ShellWriteTargetInspector.has_unresolved_magento_pull_snapshot()`
	@classmethod
	def __pull_snapshot_dynamic_targets(cls, inv: ParsedInvocation) -> list[tuple[str, str, str]]:
		parsed = cls.__pull_snapshot_tokens(inv)
		return [(t.value, t.quote, t.kind) for t in (parsed[0], parsed[1]) if None is not t and cls.__is_unresolved_token(t.value, t.quote, t.kind)] if None is not parsed and (not parsed[2]) else []
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__pull_snapshot_dynamic_targets()`
	# @used-by :meth:`ShellWriteTargetInspector.magento_pull_snapshot_targets()`
	@classmethod
	def __pull_snapshot_tokens(cls, inv: ParsedInvocation) -> tuple[ShellToken | None, ShellToken | None, bool] | None:
		hit = CommandParser.classify_invocation(inv)
		r: tuple[ShellToken | None, ShellToken | None, bool] | None = None
		if None is not hit and hit[0] in ('harness', 'upwork_project') and 'magento-sync' == hit[1]:
			idx = next((i + 1 for i, t in enumerate(inv.tokens) if 'word' == t.kind and 'magento-sync' == t.value.lower()), len(inv.tokens))
			r = cls.__scan_magento_sync_tail(inv.tokens[idx:])
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.concrete_targets_for_invocation()`
	# @used-by :meth:`ShellWriteTargetInspector.concrete_write_targets()`
	@classmethod
	def __resolve_concrete_list(cls, raws: list[str], cwd: Path | None, classifications: tuple[str, ...] | None=None) -> list[Path]:
		base, seen, allowed, r = (Path(cwd).resolve() if None is not cwd else Path.cwd().resolve(), set(), set(classifications) if None is not classifications else None, [])
		for raw in raws:
			full = cls.__resolve_shell_target(raw, base)
			if (None is allowed or CodeClassifier(full).classify() in allowed) and (k := full.as_posix().lower()) not in seen:
				seen.add(k)
				r.append(full)
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.magento_pull_snapshot_targets()`
	@classmethod
	def __resolve_magento_store(cls, proj_raw: str, store_raw: str, base: Path) -> Path | None:
		if store_raw:
			r: Path | None = cls.__resolve_shell_target(store_raw, base)
		elif proj_raw:
			proj = cls.__resolve_shell_target(proj_raw, base)
			r = cls.__store_from_env_json(proj) or cls.__store_from_paths_json(proj)
		else:
			r = None
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__resolve_concrete_list()`
	# @used-by :meth:`ShellWriteTargetInspector.__resolve_magento_store()`
	@staticmethod
	def __resolve_shell_target(raw_target: str, base: Path) -> Path:
		cand = normalize_host_path(raw_target)
		return cand.resolve() if cand.is_absolute() else (base / cand).resolve()
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__pull_snapshot_tokens()`
	@classmethod
	def __scan_magento_sync_tail(cls, tail: tuple[ShellToken, ...]) -> tuple[ShellToken | None, ShellToken | None, bool] | None:
		st: dict[str, object] = {'dry': False, 'pos': [], 'store': None}
		i = 0
		while i < len(tail):
			i = cls.__step_magento_tok(tail, i, st)
		pos = st['pos'] if isinstance(st['pos'], list) else []
		return (pos[1] if 2 <= len(pos) else None, st['store'] if isinstance(st['store'], ShellToken) else None, bool(st['dry'])) if pos and 'word' == pos[0].kind and 'pull-snapshot' == pos[0].value.lower() else None
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__extract_inv_targets()`
	@classmethod
	def __shell_tool_targets(cls, exe: str, toks: tuple[ShellToken, ...]) -> list[tuple[str, str, str]]:
		if 'tee' == exe:
			r = [(t.value, t.quote, t.kind) for t in toks if 'subshell' == t.kind or ('word' == t.kind and t.value and (not t.value.startswith('-')))]
		elif 'sed' == exe:
			in_place = any(('word' == t.kind and (t.value.startswith('-i') or '--in-place' == t.value) for t in toks))
			pos = [t for t in toks if 'subshell' == t.kind or ('word' == t.kind and t.value and (not t.value.startswith('-')))]
			r = [(pos[-1].value, pos[-1].quote, pos[-1].kind)] if pos and in_place else []
		else:
			r = cls.__copy_move_targets(exe, toks)
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__scan_magento_sync_tail()`
	@classmethod
	def __step_magento_tok(cls, tail: tuple[ShellToken, ...], i: int, st: dict[str, object]) -> int:
		tok, low, nxt = (tail[i], tail[i].value.lower() if 'word' == tail[i].kind else '', i + 1)
		if '--dry-run' == low:
			st['dry'] = True
		elif '--store-root' == low and nxt < len(tail):
			st['store'], nxt = (tail[nxt], i + 2)
		elif low.startswith('--store-root='):
			st['store'] = ShellToken(raw=tok.raw, value=tok.value.split('=', 1)[1], kind=tok.kind, quote=cls.__attached_quote(tok.raw.split('=', 1)[1], tok.quote), span=tok.span)
		elif low in cls.__MAGENTO_VALUE_FLAGS and nxt < len(tail):
			nxt = i + 2
		elif 'subshell' == tok.kind or ('word' == tok.kind and (not tok.value.startswith('-'))):
			if isinstance(st['pos'], list):
				st['pos'].append(tok)
		return nxt
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__resolve_magento_store()`
	# @used-by :meth:`ShellWriteTargetInspector.resolve_project_store()`
	@staticmethod
	def __store_from_env_json(proj: Path) -> Path | None:
		env_f = next((p for p in (proj / '\ua616/environments.json', proj / '_/\ua616/environments.json') if p.is_file()), None)
		r: Path | None = None
		if None is not env_f:
			try:
				doc = json.loads(env_f.read_text(encoding='utf-8-sig'))
				raw = str(((doc.get('environments') or {}).get('local') or {}).get('root_dir') or '').strip()
				r = normalize_host_path(raw).resolve() if raw and '${' not in raw else None
			except (AttributeError, OSError, ValueError):
				r = None
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__resolve_magento_store()`
	# @used-by :meth:`ShellWriteTargetInspector.resolve_project_store()`
	@staticmethod
	def __store_from_paths_json(proj: Path) -> Path | None:
		try:
			from agent_tools.path_registry import project_paths
			pp = project_paths(proj)
			raw = str(pp.paths_str.get('client_code_dir') or pp.var('MAGENTO_CODE_DIR') or '').strip()
			r: Path | None = normalize_host_path(raw).resolve() if raw and '${' not in raw else None
		except (FileNotFoundError, OSError, ValueError):
			r = None
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__embedded_targets()`
	@staticmethod
	def __writeall_token_targets(tok: ShellToken, nxt: ShellToken | None) -> list[tuple[str, str, str]]:
		r: list[tuple[str, str, str]] = []
		if -1 != (lp := tok.value.find('(')):
			after = tok.value[lp + 1:].strip()
			if not after and None is not nxt:
				r = [(nxt.value.rstrip(',)'), nxt.quote, nxt.kind)]
			elif after.startswith(('(', '$(')):
				r = [(after.split(',', 1)[0].strip(), '', 'subshell')]
			elif after:
				raw_lp = tok.raw.find('(')
				q = 'single' if -1 != raw_lp and tok.raw[raw_lp + 1:].lstrip().startswith("'") else ''
				r = [(after.split(',', 1)[0].rstrip(')').strip(), q, 'word')]
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__collect_shell_targets()`
	@classmethod
	def concrete_targets_for_invocation(cls, inv: ParsedInvocation, *, cwd: Path | None=None) -> list[Path]:
		return cls.__resolve_concrete_list(cls.__partition_inv(inv)[0], cwd)
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`Df.Harness.Arch.ReviewerCallFilter.ReviewerCallFilter.is_unsafe_reviewer_command()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__can_skip_without_transcript()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__collect_pending_targets()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolReceipt.IssueFirstPreToolReceipt.__extract_shell_parts()`
	# @used-by :meth:`Df.Harness.Tdd.CommandInspector.CommandInspector.concrete_write_targets()`
	# @used-by :meth:`Df.Harness.Tdd.CommandInspector.CommandInspector.shell_write_targets()`
	# @used-by tests/61–80/62.py::T62::t11
	# @used-by tests/61–80/62.py::T62::t12
	# @used-by tests/61–80/62.py::T62::t14
	# @used-by tests/61–80/62.py::T62::t16
	# @used-by tests/61–80/62.py::T62::t17
	# @used-by tests/61–80/62.py::T62::t20
	# @used-by tests/61–80/62.py::T62::t21
	# @used-by tests/61–80/68.py
	@classmethod
	def concrete_write_targets(cls, cmd: str, *, cwd: Path | None=None, classifications: tuple[str, ...] | None=None) -> list[Path]:
		raws = [t for inv in CommandParser.parse_all(cmd) for t in cls.__partition_inv(inv)[0]] if isinstance(cmd, str) and cmd.strip() else []
		return cls.__resolve_concrete_list(raws, cwd, classifications) if raws else []
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__check_dynamic_targets()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__is_governed_dynamic_target()`
	@staticmethod
	def dynamic_probe_path(raw_tok: str, *, cwd: Path | None=None) -> Path | None:
		idxs = [i for ch in ('$', '%', '(') if -1 != (i := raw_tok.find(ch))]
		prefix = (raw_tok[:min(idxs)] if idxs else raw_tok).rstrip('/\\').strip()
		if not prefix:
			r = cwd
		else:
			cand = normalize_host_path(prefix)
			try:
				r = cand.resolve() if cand.is_absolute() else ((cwd / cand).resolve() if None is not cwd else cand.resolve())
			except OSError:
				r = cwd
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`Df.Harness.Arch.ReviewerCallFilter.ReviewerCallFilter.is_unsafe_reviewer_command()`
	# @used-by :meth:`Df.Harness.Tdd.CommandInspector.CommandInspector.has_unresolved_dynamic_write()`
	# @used-by tests/61–80/62.py::T62::t11
	# @used-by tests/61–80/62.py::T62::t12
	# @used-by tests/61–80/62.py::T62::t14
	# @used-by tests/61–80/62.py::T62::t15
	# @used-by tests/61–80/62.py::T62::t16
	# @used-by tests/61–80/62.py::T62::t20
	# @used-by tests/61–80/62.py::T62::t21
	@classmethod
	def has_unresolved_dynamic_write(cls, cmd: str, *, cwd: Path | None=None) -> bool:
		return bool(cls.unresolved_dynamic_write_targets(cmd, cwd=cwd))
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__unresolved_dynamic_write_error()`
	# @used-by tests/61–80/62.py::T62::t20
	@classmethod
	def has_unresolved_magento_pull_snapshot(cls, cmd: str) -> bool:
		return isinstance(cmd, str) and 'pull-snapshot' in cmd.lower() and any((bool(cls.__pull_snapshot_dynamic_targets(inv)) for inv in CommandParser.parse_all(cmd)))
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__can_skip_without_transcript()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__collect_extra_run_targets()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolReceipt.IssueFirstPreToolReceipt.__extract_shell_parts()`
	# @used-by tests/61–80/62.py::T62::t14
	# @used-by tests/61–80/62.py::T62::t18
	# @used-by tests/61–80/62.py::T62::t20
	@classmethod
	def magento_pull_snapshot_targets(cls, cmd: str, *, cwd: Path | None=None) -> list[Path]:
		r: list[Path] = []
		if isinstance(cmd, str) and 'pull-snapshot' in cmd.lower():
			base = Path(cwd).resolve() if None is not cwd else Path.cwd().resolve()
			stores: dict[str, Path] = {}
			for inv in CommandParser.parse_all(cmd):
				if None is not (p := cls.__pull_snapshot_tokens(inv)) and (not p[2]) and (None is p[1] or (not cls.__is_unresolved_token(p[1].value, p[1].quote, p[1].kind))):
					p_raw = '' if None is p[0] or cls.__is_unresolved_token(p[0].value, p[0].quote, p[0].kind) else p[0].value
					if None is not (store := cls.__resolve_magento_store(p_raw, '' if None is p[1] else p[1].value, base)):
						stores.setdefault(store.as_posix().lower(), store)
			r = list(stores.values())
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__has_governed_project_repo()`
	# @used-by tests/61–80/62.py::T62::t14
	@classmethod
	def resolve_project_store(cls, proj: Path) -> Path | None:
		return cls.__store_from_env_json(proj) or cls.__store_from_paths_json(proj)
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__can_skip_without_transcript()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__unresolved_dynamic_write_error()`
	# @used-by :meth:`Df.Harness.Tdd.CommandInspector.CommandInspector.unresolved_dynamic_write_targets()`
	# @used-by :meth:`ShellWriteTargetInspector.has_unresolved_dynamic_write()`
	@classmethod
	def unresolved_dynamic_write_targets(cls, cmd: str, *, cwd: Path | None=None) -> list[str]:
		raws = [t for inv in CommandParser.parse_all(cmd) for t in cls.__partition_inv(inv)[1]] if isinstance(cmd, str) and cmd.strip() else []
		return list(dict.fromkeys(raws))
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__collect_shell_targets()`
	@classmethod
	def unresolved_targets_for_invocation(cls, inv: ParsedInvocation) -> list[str]:
		return list(dict.fromkeys(cls.__partition_inv(inv)[1]))