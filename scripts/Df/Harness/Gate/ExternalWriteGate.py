# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Command.ParsedInvocation import ParsedInvocation
from Df.Harness.Command.ShellLexer import ShellLexer
from agent_tools.hook_runtime import iter_turn_state_files
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
class ExternalWriteGate:
	NAME = 'SCOPE-2-EXTERNAL-WRITE-GATE'
	PRIORITY = 40
	TOOLS = frozenset({'run_command'})
	__DF_WRITE_SUBS = frozenset({'batch-close', 'batch-create', 'close', 'comment', 'create', 'edit', 'transfer-repo'})
	__GH_API_FIELD_FLAGS = ('--field', '--input', '--raw-field', '-F', '-f')
	__GH_ISSUE_WRITES = frozenset({'close', 'comment', 'create', 'delete', 'edit', 'reopen'})
	__GH_MUTATING_METHODS = frozenset({'DELETE', 'PATCH', 'POST', 'PUT'})
	# 2026-12-17 "Encapsulate GitHub release publishing and block unsafe PowerShell 5.1 release calls": https://github.com/dmitry-ai/harness/issues/777
	__GH_API_DENY = 'EXEC-5 / SCOPE-2: Direct mutating gh api calls (POST/PATCH/PUT/DELETE) in the shell are prohibited; use df_github_issue.py.'
	__GH_ISSUE_DENY = 'EXEC-5 / SCOPE-2: Direct gh issue write commands in the shell are prohibited; use df_github_issue.py with UTF-8 file input and mandatory API read-back verification.'
	__GH_RELEASE_DENY = 'EXEC-5 / SCOPE-2: Direct gh release write commands in the shell are prohibited; use harness.py github-release with UTF-8 JSON stdin and mandatory API read-back verification.'
	__GH_RELEASE_READ_ONLY = frozenset({'download', 'list', 'view'})
	__GH_ROOT_FLAGS = frozenset({'--help', '--version', '-h'})
	__GH_VALUE_FLAGS = frozenset({'--hostname', '--repo', '-R'})
	__HARNESS_ENTRYPOINTS = frozenset({'harness', 'upwork_project'})
	__HARNESS_WRITE_SUBS = frozenset({'github-release'})
	__PATH_FLAGS = frozenset({'--body-file', '--comment-file', '--notes-file', '--project-root', '--repo-root', '--spec-file', '--title-file', '-F', '-S'})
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
				path_obj = Path(raw_p)
				cands.append((base_dir / path_obj if None is not base_dir and (not path_obj.is_absolute()) else path_obj).resolve())
			except OSError:
				pass
	# @used-by :meth:`ExternalWriteGate.__turn_dirs_for_cmd()`
	# @used-by :meth:`ExternalWriteGate.__upwork_project_roots()`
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
			turn_records = ExternalWriteGate.__matching_open_turns(cmd, extra_words=inv.args, payload=payload)
			r = RepoOwnershipSpecification.evaluate(facade_kind, tool_label, inv.args, turn_records, payload=payload)
		return r
	# @used-by :meth:`ExternalWriteGate.__check_gh()`
	@staticmethod
	def __check_gh_api(args: tuple[str, ...]) -> str | None:
		method = ExternalWriteGate.__extract_gh_method(args)
		has_field = any((a in ExternalWriteGate.__GH_API_FIELD_FLAGS or a.startswith(tuple((f'{fl}=' for fl in ExternalWriteGate.__GH_API_FIELD_FLAGS))) for a in args))
		if method in ExternalWriteGate.__GH_MUTATING_METHODS:
			r: str | None = 'EXEC-5 / SCOPE-2: Direct mutating gh api calls (POST/PATCH/PUT/DELETE) in the shell are prohibited; use df_github_issue.py.'
		elif has_field and 'GET' != method:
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
			if unknown_flag or (act not in ExternalWriteGate.__GH_RELEASE_READ_ONLY and (not is_help)):
				r = 'EXEC-5 / SCOPE-2: Direct gh release write commands in the shell are prohibited; use harness.py github-release with UTF-8 JSON stdin and mandatory API read-back verification.'
			else:
				r = None
		return r
	# @used-by :meth:`ExternalWriteGate.check()`
	@staticmethod
	def __check_inv(inv: ParsedInvocation, cmd: str, payload: dict | None=None) -> str | None:
		r: str | None = None
		if 'gh' == inv.executable and inv.args:
			r = ExternalWriteGate.__check_gh(inv.args)
		else:
			# 2026-12-17 "Encapsulate GitHub release publishing and block unsafe PowerShell 5.1 release calls": https://github.com/dmitry-ai/harness/issues/777
			hit = CommandParser.classify_invocation(inv)
			if None is not hit and 'df_github_issue' == hit[0] and hit[1] in ExternalWriteGate.__DF_WRITE_SUBS:
				r = ExternalWriteGate.__check_facade_write('issue', f'df_github_issue.py {hit[1]}', inv, cmd, payload=payload)
			elif None is not hit and hit[0] in ExternalWriteGate.__HARNESS_ENTRYPOINTS and hit[1] in ExternalWriteGate.__HARNESS_WRITE_SUBS:
				r = ExternalWriteGate.__check_facade_write('release', 'harness.py github-release', inv, cmd, payload=payload)
		return r
	# 2026-12-17 "Encapsulate GitHub release publishing and block unsafe PowerShell 5.1 release calls": https://github.com/dmitry-ai/harness/issues/777
	# @used-by :meth:`ExternalWriteGate.__check_gh()`
	@staticmethod
	def __deny_hoisted_gh_flag(args: tuple[str, ...]) -> str | None:
		low_args = {a.lower() for a in args}
		if 'release' in low_args:
			r: str | None = ExternalWriteGate.__GH_RELEASE_DENY
		elif 'issue' in low_args:
			r = ExternalWriteGate.__GH_ISSUE_DENY
		elif 'api' in low_args:
			r = ExternalWriteGate.__GH_API_DENY
		else:
			r = None
		return r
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
	# @used-by :meth:`ExternalWriteGate.__check_gh_api()`
	@staticmethod
	def __extract_gh_method(args: tuple[str, ...]) -> str:
		r = ''
		for idx, tok in enumerate(args):
			if tok in ('--method', '-X') and idx + 1 < len(args):
				r = args[idx + 1].upper()
				break
			if tok.startswith('--method='):
				r = tok.split('=', 1)[1].upper()
				break
			if tok.startswith('-X') and 2 < len(tok):
				r = tok[2:].upper()
				break
		return r
	# 2026-12-17 "Encapsulate GitHub release publishing and block unsafe PowerShell 5.1 release calls": https://github.com/dmitry-ai/harness/issues/777
	# @used-by :meth:`ExternalWriteGate.__first_gh_subcommand()`
	@staticmethod
	def __is_skipped_gh_flag(tok: str, strict_flags: bool, allow_flags: frozenset[str]) -> bool:
		return tok in allow_flags or (tok.startswith(('--hostname=', '--repo=', '-R')) and 2 < len(tok)) or (tok.startswith('-') and (not strict_flags))
	# 2026-12-18 "Replace EXTERNAL_WRITE_INTENT_RE with RepoOwnershipSpecification and update EXEC-1/SCOPE-2 rules": https://github.com/dmitry-ai/harness/issues/784
	# @used-by :meth:`ExternalWriteGate.__turn_dirs_for_cmd()`
	@staticmethod
	def __match_turns_dir(cand: Path) -> Path | None:
		from agent_tools.path_registry import project_paths
		tdir = None
		try:
			pp = project_paths(cand)
			if pp.turns_dir.is_dir():
				tdir = pp.turns_dir.resolve()
		except (OSError, ValueError):
			pass
		if None is tdir:
			hit = next((anc / '\ua616/data/turns' for anc in (cand, *cand.parents) if (anc / '\ua616/data/turns').is_dir()), None)
			tdir = hit.resolve() if None is not hit else None
		return tdir
	# 2026-12-18 "Replace EXTERNAL_WRITE_INTENT_RE with RepoOwnershipSpecification and update EXEC-1/SCOPE-2 rules": https://github.com/dmitry-ai/harness/issues/784
	# @used-by :meth:`ExternalWriteGate.__matching_open_turns()`
	@staticmethod
	def __turn_dirs_for_cmd(cmd: str, extra_words: tuple[str, ...]=(), payload: dict | None=None) -> list[Path]:
		cands = ExternalWriteGate.__cand_paths_from_cmd(cmd, extra_words=extra_words, payload=payload, include_cwd=False)
		if not cands:
			ExternalWriteGate.__append_resolved_path(cands, str(Path.cwd()))
		tdirs: list[Path] = []
		for cand in cands:
			tdir = ExternalWriteGate.__match_turns_dir(cand)
			if None is not tdir and tdir not in tdirs:
				tdirs.append(tdir)
		return tdirs
	# 2026-12-18 "Replace EXTERNAL_WRITE_INTENT_RE with RepoOwnershipSpecification and update EXEC-1/SCOPE-2 rules": https://github.com/dmitry-ai/harness/issues/784
	# @used-by :meth:`ExternalWriteGate.__check_facade_write()`
	@staticmethod
	def __matching_open_turns(cmd: str, extra_words: tuple[str, ...]=(), payload: dict | None=None) -> list[dict]:
		active_cid = ExternalWriteGate.__active_conversation_id(payload)
		turns: list[dict] = []
		for turns_dir in ExternalWriteGate.__turn_dirs_for_cmd(cmd, extra_words=extra_words, payload=payload):
			for _, tdata in iter_turn_state_files(turns_dir):
				if active_cid and str(tdata.get('conversation_id') or '').strip().lower() not in ('', active_cid):
					continue
				if 'open' == tdata.get('status'):
					turns.append(tdata)
		return turns
	# @used-by :meth:`ExternalWriteGate.__upwork_project_roots()`
	@staticmethod
	def __match_upwork_root(cand: Path) -> Path | None:
		from agent_tools.path_registry import project_paths
		r = None
		try:
			pp = project_paths(cand)
			if pp.project_json.is_file():
				r = pp.root
		except (OSError, ValueError):
			pass
		if None is r:
			r = next((anc for anc in (cand, *cand.parents) if (anc / '\ua616/project.json').is_file()), None)
		return r
	# 2026-12-17 "Encapsulate GitHub release publishing and block unsafe PowerShell 5.1 release calls": https://github.com/dmitry-ai/harness/issues/777
	# @used-by :meth:`ExternalWriteGate.upwork_project_root_for_command()`
	@staticmethod
	def __upwork_project_roots(cmd: str, extra_words: tuple[str, ...]=(), payload: dict | None=None) -> list[Path]:
		roots: list[Path] = []
		for cand in ExternalWriteGate.__cand_paths_from_cmd(cmd, extra_words=extra_words, payload=payload):
			hit = ExternalWriteGate.__match_upwork_root(cand)
			if None is not hit and hit not in roots:
				roots.append(hit)
		return roots
	# @used-by :func:`agent_tools.gates.external_write.check()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_pretool_classes_cover_all_guards()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate_cov.DfHarnessS11Wave2bGateCovTests.test_browser_bulk_read_external_write_and_registry_gates()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tail_cov.DfHarnessS11Wave2bTailCovTests.test_gate_bulk_size_external_issue_and_subproc()`
	# @used-by :meth:`test_github_release_service.GitHubReleaseServiceTests.test_04_external_write_gate_blocks_gh_release_and_checks_scope2()`
	# @used-by :meth:`test_github_release_service.GitHubReleaseServiceTests.test_09_gate_persistent_flags_delete_asset_bindings_and_intent_liveness()`
	# @used-by :meth:`test_github_release_service.GitHubReleaseServiceTests.test_11_allowlist_upwork_entrypoint_var_path_and_intent_precision()`
	# @used-by :meth:`test_github_release_service.GitHubReleaseServiceTests.test_12_hoisted_gh_flags_cwd_multi_root_and_scoped_write_liveness()`
	# @used-by :meth:`test_github_release_service.GitHubReleaseServiceTests.test_13_v2_turns_dir_non_git_root_and_batch_spec_file_ownership()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_cdp_bypass_trace_review_and_gate_consumers_quine_safe()`
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r = None
		if 'run_command' == name:
			cmd = args.get('CommandLine') or ''
			for inv in CommandParser.parse_all(cmd):
				hit = ExternalWriteGate.__check_inv(inv, cmd, payload=payload)
				if None is not hit:
					r = hit
					break
		return r
	# @used-by :func:`agent_tools.gates.external_write._upwork_project_root_for_command()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate_cov.DfHarnessS11Wave2bGateCovTests.test_browser_bulk_read_external_write_and_registry_gates()`
	@staticmethod
	def upwork_project_root_for_command(cmd: str, extra_words: tuple[str, ...]=(), payload: dict | None=None) -> Path | None:
		roots = ExternalWriteGate.__upwork_project_roots(cmd, extra_words=extra_words, payload=payload)
		return roots[0] if roots else None
