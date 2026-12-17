# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Command.ParsedInvocation import ParsedInvocation
from Df.Harness.Command.ShellLexer import ShellLexer
from agent_tools.hook_runtime import iter_turn_state_files
import re
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
class ExternalWriteGate:
	# 2026-12-17 "Encapsulate GitHub release publishing and block unsafe PowerShell 5.1 release calls": https://github.com/dmitry-ai/harness/issues/777
	EXTERNAL_WRITE_INTENT_RE = re.compile('(?i)(?:\\b(?:github|gh\\s+issue|df_github_issue|df-github-issue|issue\\s*#?\\d+|(?:create|open|close|edit|publish|repair|fix|update)\\s+(?:(?:a|an|the)\\s+)?(?:(?:new|broken|existing|latest|corrupt|invalid|draft)\\s+)?(?:issue|release)s?|comment\\s+on\\s+(?:the\\s+)?issue|git\\s+push|commit|pull\\s+request|\\u0438\\u0441\\u043f\\u0440\\u0430\\u0432\\w+|\\u0441\\u0434\\u0435\\u043b\\u0430\\u0439\\w*|\\u0440\\u0435\\u0430\\u043b\\u0438\\u0437\\u0443\\u0439\\w*|\\u043f\\u0435\\u0440\\u0435\\u0434\\u0435\\u043b\\u0430\\u0439\\w*|\\u0437\\u0430\\u043a\\u043e\\u043c\\u043c\\u0438\\u0442\\w+|\\u043e\\u043f\\u0443\\u0431\\u043b\\u0438\\u043a\\u0443\\u0439\\w*|\\u0432\\u044b\\u043f\\u0443\\u0441\\u0442\\u0438\\w*|\\u043f\\u043e\\u0447\\u0438\\u043d\\u0438\\w*|\\u043f\\u043e\\u043f\\u0440\\u0430\\u0432\\u044c\\w*|\\u043e\\u0431\\u043d\\u043e\\u0432\\u0438\\w*|\\u0434\\u043e\\u0431\\u0430\\u0432\\w+|\\u0441\\u043e\\u0437\\u0434\\u0430\\u0439\\w*|\\u0437\\u0430\\u043a\\u0440\\u043e\\u0439\\w*)\\b|(?:^|[\\n.!?]\\s*|\\b(?:please|(?:can|could|would|will)\\s+you(?:\\s+please)?)\\s+)(?:add|change|create|deploy|edit|fix|implement|modify|publish|refactor|remove|repair|replace|tag|update)\\b)')
	NAME = 'SCOPE-2-EXTERNAL-WRITE-GATE'
	PRIORITY = 40
	TOOLS = frozenset({'run_command'})
	__DF_WRITE_SUBS = frozenset({'batch-close', 'batch-create', 'close', 'comment', 'create', 'edit'})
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
	# @used-by :meth:`ExternalWriteGate.__check_df_issue_turn_intent()`
	@staticmethod
	def __active_conversation_id(payload: dict | None) -> str:
		src = payload or {}
		return next((val for k in ('conversationId', 'conversation_id', 'sessionId', 'session_id') if (val := str(src.get(k) or '').strip().lower())), '')
	# 2026-12-17 "Encapsulate GitHub release publishing and block unsafe PowerShell 5.1 release calls": https://github.com/dmitry-ai/harness/issues/777
	# @used-by :meth:`ExternalWriteGate.__cand_paths_from_cmd()`
	@staticmethod
	def __append_resolved_path(cands: list[Path], raw_p: str, base_dir: Path | None=None) -> None:
		if raw_p:
			try:
				path_obj = Path(raw_p)
				cands.append((base_dir / path_obj if None is not base_dir and (not path_obj.is_absolute()) else path_obj).resolve())
			except OSError:
				pass
	# @used-by :meth:`ExternalWriteGate.__upwork_project_roots()`
	@staticmethod
	def __cand_paths_from_cmd(cmd: str, extra_words: tuple[str, ...]=(), payload: dict | None=None) -> list[Path]:
		cands: list[Path] = []
		cwd_raw = str((payload or {}).get('cwd') or '').strip()
		base_dir = Path(cwd_raw) if cwd_raw else None
		words = [*extra_words, *(t.value for t in ShellLexer(cmd).tokenize() if 'word' == t.kind)]
		for idx, tok in enumerate(words):
			raw_p = words[idx + 1] if tok in ExternalWriteGate.__PATH_FLAGS and idx + 1 < len(words) else (tok.split('=', 1)[1] if '=' in tok and tok.split('=', 1)[0] in ExternalWriteGate.__PATH_FLAGS else '')
			ExternalWriteGate.__append_resolved_path(cands, raw_p, base_dir)
		ExternalWriteGate.__append_resolved_path(cands, cwd_raw)
		ExternalWriteGate.__append_resolved_path(cands, str(Path.cwd()))
		return cands
	# 2026-12-17 "Encapsulate GitHub release publishing and block unsafe PowerShell 5.1 release calls": https://github.com/dmitry-ai/harness/issues/777
	# @used-by :meth:`ExternalWriteGate.__check_inv()`
	@staticmethod
	def __check_df_issue_turn_intent(cmd: str, tool_label: str='df_github_issue.py create/edit/comment/close', *, extra_words: tuple[str, ...]=(), payload: dict | None=None) -> str | None:
		from agent_tools.path_registry import project_paths
		r = None
		active_cid = ExternalWriteGate.__active_conversation_id(payload)
		for proj_root in ExternalWriteGate.__upwork_project_roots(cmd, extra_words=extra_words, payload=payload):
			hit = ExternalWriteGate.__root_turn_denial(project_paths(proj_root).turns_dir, active_cid, tool_label)
			if None is not hit:
				r = hit
				break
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
				r = ExternalWriteGate.__check_df_issue_turn_intent(cmd, extra_words=inv.args, payload=payload)
			elif None is not hit and hit[0] in ExternalWriteGate.__HARNESS_ENTRYPOINTS and hit[1] in ExternalWriteGate.__HARNESS_WRITE_SUBS:
				r = ExternalWriteGate.__check_df_issue_turn_intent(cmd, 'harness.py github-release', extra_words=inv.args, payload=payload)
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
	# @used-by :meth:`ExternalWriteGate.__root_turn_denial()`
	@staticmethod
	def __is_uninstructed_open_turn(tdata: dict) -> bool:
		r = False
		if 'open' == tdata.get('status') and (True is not tdata.get('external_write_authorized')):
			req_text = '\n'.join((item.get('text', '') if isinstance(item, dict) else str(item) for item in tdata.get('requests') or []))
			r = bool(req_text.strip()) and (not ExternalWriteGate.EXTERNAL_WRITE_INTENT_RE.search(req_text))
		return r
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
	# @used-by :meth:`ExternalWriteGate.__check_df_issue_turn_intent()`
	@staticmethod
	def __root_turn_denial(turns_dir: Path, active_cid: str, tool_label: str) -> str | None:
		r = None
		for _, tdata in iter_turn_state_files(turns_dir):
			if active_cid and str(tdata.get('conversation_id') or '').strip().lower() not in ('', active_cid):
				continue
			if ExternalWriteGate.__is_uninstructed_open_turn(tdata):
				r = f'SCOPE-2 / EXEC-5: Uninstructed external GitHub write ({tool_label}) during a read-only analysis turn is prohibited without an explicit user instruction.'
				break
		return r
	# 2026-12-17 "Encapsulate GitHub release publishing and block unsafe PowerShell 5.1 release calls": https://github.com/dmitry-ai/harness/issues/777
	# @used-by :meth:`ExternalWriteGate.__check_df_issue_turn_intent()`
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
