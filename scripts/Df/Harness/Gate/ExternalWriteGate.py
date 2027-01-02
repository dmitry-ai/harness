# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Command.ParsedInvocation import ParsedInvocation
# 2026-12-31
# "Support read-only GraphQL and owned-repo soft-redirect in ExternalWriteGate":
# https://github.com/dmitry-ai/harness/issues/1587
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
from Df.Harness.Command.ShellLexer import ShellLexer
from agent_tools.hook_runtime import iter_turn_state_files
import re
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
class ExternalWriteGate:
	NAME = 'SCOPE-2-EXTERNAL-WRITE-GATE'
	PRIORITY = 40
	# 2026-12-31
	# "Support read-only GraphQL and owned-repo soft-redirect in ExternalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1587
	TOOLS = ShellCallNormalizer.SHELL_TOOLS
	__CD_EXES = frozenset({'cd', 'chdir', 'pop-location', 'popd', 'push-location', 'pushd', 'set-location', 'sl'})
	__DF_WRITE_SUBS = frozenset({'batch-close', 'batch-create', 'close', 'comment', 'create', 'edit', 'transfer-repo'})
	__GH_API_VAL_FLAGS = frozenset({'--cache', '--field', '--header', '--hostname', '--input', '--jq', '--method', '--preview', '--raw-field', '--template', '-F', '-H', '-X', '-f', '-p', '-q', '-t'})
	__GH_ISSUE_WRITES = frozenset({'close', 'comment', 'create', 'delete', 'edit', 'reopen'})
	__GH_MUTATING_METHODS = frozenset({'DELETE', 'PATCH', 'POST', 'PUT'})
	# 2026-12-17 "Encapsulate GitHub release publishing and block unsafe PowerShell 5.1 release calls": https://github.com/dmitry-ai/harness/issues/777
	__GH_API_DENY = 'EXEC-5 / SCOPE-2: Direct mutating gh api calls (POST/PATCH/PUT/DELETE) in the shell are prohibited; use df_github_issue.py.'
	__GH_ISSUE_DENY = 'EXEC-5 / SCOPE-2: Direct gh issue write commands in the shell are prohibited; use df_github_issue.py with UTF-8 file input and mandatory API read-back verification.'
	__GH_RELEASE_DENY = 'EXEC-5 / SCOPE-2: Direct gh release write commands in the shell are prohibited; use harness.py github-release with UTF-8 JSON stdin and mandatory API read-back verification.'
	__GH_RELEASE_READ_ONLY = frozenset({'download', 'list', 'view'})
	__GH_ROOT_FLAGS = frozenset({'--help', '--version', '-h'})
	__GH_VALUE_FLAGS = frozenset({'--hostname', '--repo', '-R'})
	__GQL_MASK_RE = re.compile(r'#[^\r\n]*|"""(?:\\"""|[\s\S])*?"""|"(?:\\.|[^"\\\r\n])*"')
	__GQL_READ_DEFS = frozenset({'fragment', 'query'})
	__GQL_SHELL_EXP = ('$(', '${', '$env:', '`')
	__HARNESS_ENTRYPOINTS = frozenset({'harness', 'upwork_project'})
	__HARNESS_WRITE_SUBS = frozenset({'github-release'})
	__NON_REPO_VAL_FLAGS = frozenset({'--body', '--body-file', '--comment', '--comment-file', '--notes', '--notes-file', '--tag', '--title', '--title-file', '-F', '-b', '-m', '-t'})
	__PATH_FLAGS = frozenset({'--body-file', '--comment-file', '--notes-file', '--project-root', '--repo-root', '--spec-file', '--title-file', '-F', '-S'})
	# @used-by :func:`agent_tools.gates.external_write.check()`
	# @used-by tests/221–240/237.py
	# @used-by tests/221–240/237.py::T237::t1
	# @used-by tests/221–240/237.py::T237::t2
	# @used-by tests/221–240/237.py::T237::t3
	# @used-by tests/221–240/237.py::T237::t4
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | dict | None:
		r: str | dict | None = None
		# 2026-12-31
		# "Support read-only GraphQL and owned-repo soft-redirect in ExternalWriteGate":
		# https://github.com/dmitry-ai/harness/issues/1587
		if ShellCallNormalizer.is_shell_tool(name):
			cmd = ShellCallNormalizer.normalize_args(name, args).get('CommandLine') or ''
			invs = CommandParser.parse_all(cmd)
			has_cd = False
			for inv in invs:
				has_cd = has_cd or inv.executable in ExternalWriteGate.__CD_EXES
				hit = ExternalWriteGate.__check_inv(inv, cmd, payload=payload, has_cd=has_cd)
				if isinstance(hit, str):
					r = hit
					break
				if None is r and isinstance(hit, dict):
					r = hit
		return r
	# 2026-12-17 "Encapsulate GitHub release publishing and block unsafe PowerShell 5.1 release calls": https://github.com/dmitry-ai/harness/issues/777
	# @used-by :meth:`ExternalWriteGate.__matching_open_turns()`
	@staticmethod
	def __active_conversation_id(payload: dict | None) -> str:
		src = payload or {}
		return next((val for k in ('conversationId', 'conversation_id', 'sessionId', 'session_id') if (val := str(src.get(k) or '').strip().lower())), '')
	# 2026-12-17 "Encapsulate GitHub release publishing and block unsafe PowerShell 5.1 release calls": https://github.com/dmitry-ai/harness/issues/777
	# @used-by :meth:`ExternalWriteGate.__cand_paths_from_cmd()`
	# @used-by :meth:`ExternalWriteGate.__turn_dirs_for_cmd()`
	@staticmethod
	def __append_resolved_path(cands: list[Path], raw_p: str, base_dir: Path | None=None) -> None:
		if raw_p:
			try:
				p = Path(raw_p)
				cands.append((base_dir / p if None is not base_dir and (not p.is_absolute()) else p).resolve())
			except OSError:
				pass
	# @used-by :meth:`ExternalWriteGate.__turn_dirs_for_cmd()`
	# @used-by :meth:`ExternalWriteGate.upwork_project_root_for_command()`
	@staticmethod
	def __cand_paths_from_cmd(cmd: str, extra_words: tuple[str, ...]=(), payload: dict | None=None, *, include_cwd: bool=True) -> list[Path]:
		cands: list[Path] = []
		cwd_raw = str((payload or {}).get('cwd') or '').strip()
		base_dir = Path(cwd_raw) if cwd_raw else None
		words = [*extra_words, *(t.value for t in ShellLexer(cmd).tokenize() if 'word' == t.kind)]
		for idx, tok in enumerate(words):
			raw_p = words[idx + 1] if tok in ExternalWriteGate.__PATH_FLAGS and idx + 1 < len(words) else (tok.split('=', 1)[1] if '=' in tok and tok.split('=', 1)[0] in ExternalWriteGate.__PATH_FLAGS else (tok[2:] if tok.startswith(('-F', '-S')) and 2 < len(tok) else ''))
			ExternalWriteGate.__append_resolved_path(cands, raw_p, base_dir)
		ExternalWriteGate.__append_resolved_path(cands, cwd_raw)
		if include_cwd:
			ExternalWriteGate.__append_resolved_path(cands, str(Path.cwd()))
		return cands
	# 2026-12-18 "Replace EXTERNAL_WRITE_INTENT_RE with RepoOwnershipSpecification and update EXEC-1/SCOPE-2 rules": https://github.com/dmitry-ai/harness/issues/784
	# @used-by :meth:`ExternalWriteGate.__check_inv()`
	@staticmethod
	def __check_facade_write(facade_kind: str, tool_label: str, inv: ParsedInvocation, cmd: str, payload: dict | None=None) -> str | None:
		r = None
		if '-h' not in inv.args and '--help' not in inv.args:
			from Df.Harness.Gate.RepoOwnershipSpecification import RepoOwnershipSpecification
			r = RepoOwnershipSpecification.evaluate(facade_kind, tool_label, inv.args, ExternalWriteGate.__matching_open_turns(cmd, extra_words=inv.args, payload=payload), payload=payload)
		return r
	# @used-by :meth:`ExternalWriteGate.__check_gh()`
	@staticmethod
	def __check_gh_api(args: tuple[str, ...]) -> str | None:
		# 2026-12-31
		# "Support read-only GraphQL and owned-repo soft-redirect in ExternalWriteGate":
		# https://github.com/dmitry-ai/harness/issues/1587
		methods = ExternalWriteGate.__extract_gh_methods(args)
		has_field = any((0 < ExternalWriteGate.__extract_api_field(args, i)[2] or '--input' == a or a.startswith('--input=') for i, a in enumerate(args)))
		if all(('POST' == m for m in methods)) and ExternalWriteGate.__is_readonly_graphql(args):
			r: str | None = None
		elif any((m in ExternalWriteGate.__GH_MUTATING_METHODS for m in methods)):
			r = ExternalWriteGate.__GH_API_DENY
		elif has_field and (not (methods and all(('GET' == m for m in methods)))):
			r = 'EXEC-5 / SCOPE-2: Direct mutating gh api calls with input/field arguments are prohibited; use df_github_issue.py.'
		else:
			r = None
		return r
	# 2026-12-17 "Encapsulate GitHub release publishing and block unsafe PowerShell 5.1 release calls": https://github.com/dmitry-ai/harness/issues/777
	# @used-by :meth:`ExternalWriteGate.__check_inv()`
	@staticmethod
	def __check_gh(args: tuple[str, ...]) -> str | None:
		sub, rest, unknown_flag = ExternalWriteGate.__first_gh_subcommand(args, strict_flags=True, allow_flags=ExternalWriteGate.__GH_ROOT_FLAGS)
		r: str | None = None
		if unknown_flag:
			r = ExternalWriteGate.__deny_hoisted_gh_flag(args)
		elif 'issue' == sub:
			act, _, _ = ExternalWriteGate.__first_gh_subcommand(rest, strict_flags=False)
			if act in ExternalWriteGate.__GH_ISSUE_WRITES:
				r = ExternalWriteGate.__GH_ISSUE_DENY
		elif 'release' == sub:
			r = ExternalWriteGate.__check_gh_release(rest)
		elif 'api' == sub:
			r = ExternalWriteGate.__check_gh_api(rest)
		return r
	# 2026-12-17 "Encapsulate GitHub release publishing and block unsafe PowerShell 5.1 release calls": https://github.com/dmitry-ai/harness/issues/777
	# @used-by :meth:`ExternalWriteGate.__check_gh()`
	@staticmethod
	def __check_gh_release(rest: tuple[str, ...]) -> str | None:
		if not rest or rest[0] in ('-h', '--help'):
			r: str | None = None
		else:
			act, tail, unknown_flag = ExternalWriteGate.__first_gh_subcommand(rest, strict_flags=True)
			is_help = bool(tail) and tail[0] in ('-h', '--help')
			r = ExternalWriteGate.__GH_RELEASE_DENY if unknown_flag or (act not in ExternalWriteGate.__GH_RELEASE_READ_ONLY and (not is_help)) else None
		return r
	# @used-by :meth:`ExternalWriteGate.check()`
	@staticmethod
	def __check_inv(inv: ParsedInvocation, cmd: str, payload: dict | None=None, *, has_cd: bool=False) -> str | dict | None:
		r: str | dict | None = None
		if 'gh' == inv.executable and inv.args:
			# 2026-12-31
			# "Support read-only GraphQL and owned-repo soft-redirect in ExternalWriteGate":
			# https://github.com/dmitry-ai/harness/issues/1587
			deny = ExternalWriteGate.__check_gh(inv.args)
			r = ExternalWriteGate.__maybe_soft_redirect(inv, deny, cmd, (payload, has_cd)) if None is not deny else None
		else:
			# 2026-12-17 "Encapsulate GitHub release publishing and block unsafe PowerShell 5.1 release calls": https://github.com/dmitry-ai/harness/issues/777
			hit = CommandParser.classify_invocation(inv)
			if None is not hit and 'df_github_issue' == hit[0] and hit[1] in ExternalWriteGate.__DF_WRITE_SUBS:
				r = ExternalWriteGate.__check_facade_write('issue', f'df_github_issue.py {hit[1]}', inv, cmd, payload=payload)
			elif None is not hit and hit[0] in ExternalWriteGate.__HARNESS_ENTRYPOINTS and hit[1] in ExternalWriteGate.__HARNESS_WRITE_SUBS:
				r = ExternalWriteGate.__check_facade_write('release', 'harness.py github-release', inv, cmd, payload=payload)
		return r
	# 2026-12-31
	# "Support read-only GraphQL and owned-repo soft-redirect in ExternalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1587
	# @used-by :meth:`ExternalWriteGate.__maybe_soft_redirect()`
	@classmethod
	def __collect_gh_target_slugs(cls, inv: ParsedInvocation, cmd: str, payload: dict | None, has_cd: bool) -> list[str]:
		from Df.Harness.Gate.RepoOwnershipSpecification import RepoOwnershipSpecification
		env_map = {**(CommandParser.extract_local_bindings(cmd).get('env') or {}), **dict(inv.env_overrides or ())}
		env_up = {str(k).upper(): str(v).strip() for k, v in env_map.items()}
		explicit: list[str] = [RepoOwnershipSpecification._normalize_repo_slug(env_up['GH_REPO']) or ''] if env_up.get('GH_REPO') else []
		explicit.extend(cls.__explicit_arg_slugs(inv.args, RepoOwnershipSpecification._normalize_repo_slug))
		if explicit:
			r = explicit
		elif has_cd or env_up.get('GIT_DIR') or env_up.get('GIT_WORK_TREE'):
			r = ['']
		else:
			r = RepoOwnershipSpecification.resolve_target_repos(inv.args, payload=payload)
		return r
	# 2026-12-17 "Encapsulate GitHub release publishing and block unsafe PowerShell 5.1 release calls": https://github.com/dmitry-ai/harness/issues/777
	# @used-by :meth:`ExternalWriteGate.__check_gh()`
	@staticmethod
	def __deny_hoisted_gh_flag(args: tuple[str, ...]) -> str | None:
		low_args = {a.lower() for a in args}
		return ExternalWriteGate.__GH_RELEASE_DENY if 'release' in low_args else (ExternalWriteGate.__GH_ISSUE_DENY if 'issue' in low_args else (ExternalWriteGate.__GH_API_DENY if 'api' in low_args else None))
	# 2026-12-31
	# "Support read-only GraphQL and owned-repo soft-redirect in ExternalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1587
	# @used-by :meth:`ExternalWriteGate.__collect_gh_target_slugs()`
	@classmethod
	def __explicit_arg_slugs(cls, args: tuple[str, ...], norm_fn) -> list[str]:
		out, idx = ([], 0)
		while idx < len(args):
			tok = args[idx]
			if tok in ('--repo', '-R'):
				out.append(norm_fn(args[idx + 1]) or '' if idx + 1 < len(args) else '')
				idx += 2
			elif tok.startswith('--repo=') or (tok.startswith('-R') and 2 < len(tok)):
				out.append(norm_fn(tok.partition('=')[2] if tok.startswith('--repo=') else tok[2:]) or '')
				idx += 1
			elif tok in cls.__NON_REPO_VAL_FLAGS:
				idx += 2
			else:
				if (not tok.startswith('-')) and ('github.com/' in tok.lower() or 'github.com:' in tok.lower()):
					out.append(norm_fn(tok) or '')
				idx += 1
		return out
	# 2026-12-31
	# "Support read-only GraphQL and owned-repo soft-redirect in ExternalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1587
	# @used-by :meth:`ExternalWriteGate.__check_gh_api()`
	# @used-by :meth:`ExternalWriteGate.__is_readonly_graphql()`
	@staticmethod
	def __extract_api_field(args: tuple[str, ...], idx: int) -> tuple[str, str, int]:
		tok = args[idx]
		head, sep, rhs = tok.partition('=')
		if tok in ('-f', '-F', '--field', '--raw-field'):
			r = (tok, args[idx + 1], 2) if idx + 1 < len(args) else (tok, '', 1)
		elif sep and head in ('-f', '-F', '--field', '--raw-field'):
			r = (head, rhs, 1)
		elif tok.startswith(('-f', '-F')) and 2 < len(tok):
			r = (tok[:2], tok[2:], 1)
		else:
			r = ('', '', 0)
		return r
	# 2026-12-31
	# "Support read-only GraphQL and owned-repo soft-redirect in ExternalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1587
	# @used-by :meth:`ExternalWriteGate.__check_gh_api()`
	@staticmethod
	def __extract_gh_methods(args: tuple[str, ...]) -> list[str]:
		out: list[str] = []
		for idx, tok in enumerate(args):
			if tok in ('--method', '-X') and idx + 1 < len(args):
				out.append(args[idx + 1].upper())
			elif tok.startswith('--method='):
				out.append(tok.split('=', 1)[1].upper())
			elif tok.startswith('-X') and 2 < len(tok):
				out.append(tok[2:].upper())
		return out
	# 2026-12-17 "Encapsulate GitHub release publishing and block unsafe PowerShell 5.1 release calls": https://github.com/dmitry-ai/harness/issues/777
	# @used-by :meth:`ExternalWriteGate.__check_gh()`
	# @used-by :meth:`ExternalWriteGate.__check_gh_release()`
	@staticmethod
	def __first_gh_subcommand(args: tuple[str, ...], *, strict_flags: bool, allow_flags: frozenset[str]=frozenset()) -> tuple[str, tuple[str, ...], bool]:
		r: tuple[str, tuple[str, ...], bool] = ('', (), False)
		idx = 0
		while idx < len(args):
			tok = args[idx]
			if tok in ExternalWriteGate.__GH_VALUE_FLAGS:
				idx += 2
			elif ExternalWriteGate.__is_skipped_gh_flag(tok, strict_flags, allow_flags):
				idx += 1
			elif tok.startswith('-'):
				r = ('', args[idx:], True)
				break
			else:
				r = (tok.lower(), args[idx + 1:], False)
				break
		return r
	# 2026-12-31
	# "Support read-only GraphQL and owned-repo soft-redirect in ExternalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1587
	# @used-by :meth:`ExternalWriteGate.__is_readonly_graphql()`
	@classmethod
	def __is_gql_query_only(cls, text: str) -> bool:
		low, masked = (text.lower(), cls.__GQL_MASK_RE.sub(' ', text))
		bad = '"' in masked or any((tok in low for tok in cls.__GQL_SHELL_EXP))
		st = [0, 0, False, True, bad]
		buf: list[str] = []
		for ch in masked + ' ':
			if ch.isalnum() or '_' == ch:
				buf.append(ch)
			else:
				cls.__step_gql_token(st, ''.join(buf), ch)
				buf.clear()
		return (not st[4]) and st[2] and 0 == st[0] and 0 == st[1] and st[3]
	# 2026-12-31
	# "Support read-only GraphQL and owned-repo soft-redirect in ExternalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1587
	# @used-by :meth:`ExternalWriteGate.__check_gh_api()`
	@classmethod
	def __is_readonly_graphql(cls, args: tuple[str, ...]) -> bool:
		ep, queries, unsafe, idx = ('', [], False, 0)
		while idx < len(args) and (not unsafe):
			tok = args[idx]
			fl, val, step = cls.__extract_api_field(args, idx)
			if step:
				k, sep, rhs = val.partition('=')
				if sep and 'query' == k.strip().lower():
					unsafe = fl in ('-F', '--field') and rhs.startswith('@')
					queries.append(rhs)
				idx += step
			elif '--input' == tok or tok.startswith('--input='):
				unsafe = True
			elif tok in cls.__GH_API_VAL_FLAGS:
				idx += 2
			elif tok.startswith('-'):
				idx += 1
			else:
				ep, idx = (ep or tok.strip().lower().lstrip('/'), idx + 1)
		return (not unsafe) and 'graphql' == ep and 1 == len(queries) and cls.__is_gql_query_only(queries[0])
	# 2026-12-17 "Encapsulate GitHub release publishing and block unsafe PowerShell 5.1 release calls": https://github.com/dmitry-ai/harness/issues/777
	# @used-by :meth:`ExternalWriteGate.__first_gh_subcommand()`
	@staticmethod
	def __is_skipped_gh_flag(tok: str, strict_flags: bool, allow_flags: frozenset[str]) -> bool:
		return tok in allow_flags or (tok.startswith(('--hostname=', '--repo=', '-R')) and 2 < len(tok)) or (tok.startswith('-') and (not strict_flags))
	# 2026-12-18 "Replace EXTERNAL_WRITE_INTENT_RE with RepoOwnershipSpecification and update EXEC-1/SCOPE-2 rules": https://github.com/dmitry-ai/harness/issues/784
	# @used-by :meth:`ExternalWriteGate.__turn_dirs_for_cmd()`
	# @used-by :meth:`ExternalWriteGate.upwork_project_root_for_command()`
	@staticmethod
	def __match_project_path(cand: Path, attr: str, rels: tuple[str, ...], *, is_file: bool=False) -> Path | None:
		from agent_tools.path_registry import project_paths
		# 2027-01-02
		# "Route Gate and TurnStatePerimeterCheck runtime lookups to V3 contours (Slice B2)":
		# https://github.com/dmitry-ai/harness/issues/1711
		chk, pick = (Path.is_file, lambda rt, _p: rt) if is_file else (Path.is_dir, lambda _rt, p: p.resolve())
		r: Path | None = None
		try:
			pp = project_paths(cand)
			tgt = getattr(pp, attr)
			if chk(tgt):
				r = pick(pp.root, tgt)
		except (OSError, ValueError):
			pass
		return r if None is not r else next((pick(anc, p) for anc in (cand, *cand.parents) for rel in rels if chk(p := anc / rel)), None)
	# 2026-12-18 "Replace EXTERNAL_WRITE_INTENT_RE with RepoOwnershipSpecification and update EXEC-1/SCOPE-2 rules": https://github.com/dmitry-ai/harness/issues/784
	# @used-by :meth:`ExternalWriteGate.__check_facade_write()`
	@staticmethod
	def __matching_open_turns(cmd: str, extra_words: tuple[str, ...]=(), payload: dict | None=None) -> list[dict]:
		active_cid = ExternalWriteGate.__active_conversation_id(payload)
		return [td for tdir in ExternalWriteGate.__turn_dirs_for_cmd(cmd, extra_words=extra_words, payload=payload) for _, td in iter_turn_state_files(tdir) if 'open' == td.get('status') and ((not active_cid) or str(td.get('conversation_id') or '').strip().lower() in ('', active_cid))]
	# 2026-12-31
	# "Support read-only GraphQL and owned-repo soft-redirect in ExternalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1587
	# @used-by :meth:`ExternalWriteGate.__check_inv()`
	@classmethod
	def __maybe_soft_redirect(cls, inv: ParsedInvocation, deny_msg: str, cmd: str, ctx: tuple[dict | None, bool]) -> str | dict:
		r: str | dict = deny_msg
		if deny_msg in (cls.__GH_ISSUE_DENY, cls.__GH_RELEASE_DENY):
			from Df.Harness.Hook.AdvisoryBus import AdvisoryBus
			if (ov := AdvisoryBus.parse_override(cmd)):
				from Df.Harness.Gate.RepoOwnershipSpecification import RepoOwnershipSpecification
				slugs = cls.__collect_gh_target_slugs(inv, cmd, ctx[0], ctx[1])
				if slugs and all((bool(s) and RepoOwnershipSpecification.is_owned_repo(s) for s in slugs)):
					r = {'advisory': {'hint': deny_msg, 'override_reason': ov, 'rule_id': 'SCOPE-2-EXTERNAL-WRITE-OVERRIDE'}, 'decision': 'allow'}
		return r
	# 2026-12-31
	# "Support read-only GraphQL and owned-repo soft-redirect in ExternalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1587
	# @used-by :meth:`ExternalWriteGate.__is_gql_query_only()`
	@classmethod
	def __step_gql_token(cls, st: list, word: str, ch: str) -> None:
		if word and 0 == st[0] and 0 == st[1]:
			st[4] = st[4] or (st[3] and word not in cls.__GQL_READ_DEFS)
			st[3] = False
		if '{' == ch:
			st[0], st[2], st[3] = (st[0] + 1, True, False)
		elif '}' == ch:
			st[0] -= 1
			st[4] = st[4] or 0 > st[0]
			st[3] = 0 == st[0] and 0 == st[1]
		elif '(' == ch and 0 == st[0]:
			st[1] += 1
		elif ')' == ch and 0 == st[0]:
			st[1] -= 1
			st[4] = st[4] or 0 > st[1]
		elif 0 == st[0] and 0 == st[1] and (not ch.isspace()) and ch not in (',', '@'):
			st[4] = True
	# 2026-12-18 "Replace EXTERNAL_WRITE_INTENT_RE with RepoOwnershipSpecification and update EXEC-1/SCOPE-2 rules": https://github.com/dmitry-ai/harness/issues/784
	# @used-by :meth:`ExternalWriteGate.__matching_open_turns()`
	@staticmethod
	def __turn_dirs_for_cmd(cmd: str, extra_words: tuple[str, ...]=(), payload: dict | None=None) -> list[Path]:
		cands = ExternalWriteGate.__cand_paths_from_cmd(cmd, extra_words=extra_words, payload=payload, include_cwd=False)
		if not cands:
			ExternalWriteGate.__append_resolved_path(cands, str(Path.cwd()))
		# 2027-01-02
		# "Route Gate and TurnStatePerimeterCheck runtime lookups to V3 contours (Slice B2)":
		# https://github.com/dmitry-ai/harness/issues/1711
		return list(dict.fromkeys((td for cand in cands if None is not (td := ExternalWriteGate.__match_project_path(cand, 'turns_dir', ('ꘖ/Ⰿ/♕/turns', 'ꘖ/data/turns'))))))
	# @used-by :func:`agent_tools.gates.external_write._upwork_project_root_for_command()`
	# @used-by tests/221–240/237.py::T237::t3
	@staticmethod
	def upwork_project_root_for_command(cmd: str, extra_words: tuple[str, ...]=(), payload: dict | None=None) -> Path | None:
		# 2027-01-02
		# "Route Gate and TurnStatePerimeterCheck runtime lookups to V3 contours (Slice B2)":
		# https://github.com/dmitry-ai/harness/issues/1711
		return next((hit for cand in ExternalWriteGate.__cand_paths_from_cmd(cmd, extra_words=extra_words, payload=payload) if None is not (hit := ExternalWriteGate.__match_project_path(cand, 'project_json', ('ꘖ/Ⰿ/♕/project.json', 'ꘖ/project.json'), is_file=True))), None)