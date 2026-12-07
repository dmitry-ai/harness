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
	EXTERNAL_WRITE_INTENT_RE = re.compile('(?i)\\b(?:github|gh\\s+issue|df_github_issue|df-github-issue|issue\\s*#?\\d+|create\\s+(?:an?\\s+)?issue|open\\s+(?:an?\\s+)?issue|close\\s+(?:the\\s+)?issue|edit\\s+(?:the\\s+)?issue|comment\\s+on\\s+issue|git\\s+push|commit|pull\\s+request|\\u0438\\u0441\\u043f\\u0440\\u0430\\u0432\\w+|\\u0441\\u0434\\u0435\\u043b\\u0430\\u0439\\w*|\\u0440\\u0435\\u0430\\u043b\\u0438\\u0437\\u0443\\u0439\\w*|\\u043f\\u0435\\u0440\\u0435\\u0434\\u0435\\u043b\\u0430\\u0439\\w*|\\u0437\\u0430\\u043a\\u043e\\u043c\\u043c\\u0438\\u0442\\w+|\\u043e\\u043f\\u0443\\u0431\\u043b\\u0438\\u043a\\u0443\\u0439\\w*|\\u0441\\u043e\\u0437\\u0434\\u0430\\u0439\\w*\\s+issue|\\u0437\\u0430\\u043a\\u0440\\u043e\\u0439\\w*\\s+issue|\\u043e\\u0431\\u043d\\u043e\\u0432\\u0438\\w*\\s+issue)\\b')
	NAME = 'SCOPE-2-EXTERNAL-WRITE-GATE'
	PRIORITY = 40
	TOOLS = frozenset({'run_command'})
	__DF_WRITE_SUBS = frozenset({'batch-close', 'batch-create', 'close', 'comment', 'create', 'edit'})
	__GH_API_FIELD_FLAGS = ('--field', '--input', '--raw-field', '-F', '-f')
	__GH_ISSUE_WRITES = frozenset({'close', 'comment', 'create', 'delete', 'edit', 'reopen'})
	__GH_MUTATING_METHODS = frozenset({'DELETE', 'PATCH', 'POST', 'PUT'})
	__PATH_FLAGS = frozenset({'--body-file', '--comment-file', '--project-root', '--spec-file', '--title-file', '-F', '-S'})
	# @used-by :meth:`ExternalWriteGate.upwork_project_root_for_command()`
	@staticmethod
	def __cand_paths_from_cmd(cmd: str) -> list[Path]:
		cands: list[Path] = []
		words = [t.value for t in ShellLexer(cmd).tokenize() if 'word' == t.kind]
		for idx, tok in enumerate(words):
			raw_p = words[idx + 1] if tok in ExternalWriteGate.__PATH_FLAGS and idx + 1 < len(words) else (tok.split('=', 1)[1] if '=' in tok and tok.split('=', 1)[0] in ExternalWriteGate.__PATH_FLAGS else '')
			if raw_p:
				try:
					cands.append(Path(raw_p).resolve())
				except OSError:
					pass
		try:
			cands.append(Path.cwd().resolve())
		except OSError:
			pass
		return cands
	# @used-by :meth:`ExternalWriteGate.__check_inv()`
	@staticmethod
	def __check_df_issue_turn_intent(cmd: str) -> str | None:
		from agent_tools.path_registry import project_paths
		r = None
		proj_root = ExternalWriteGate.upwork_project_root_for_command(cmd)
		turns_dir = project_paths(proj_root).turns_dir if None is not proj_root else None
		if None is not turns_dir and any((ExternalWriteGate.__is_uninstructed_open_turn(tdata) for _, tdata in iter_turn_state_files(turns_dir))):
			r = 'SCOPE-2 / EXEC-5: Uninstructed external GitHub write (df_github_issue.py create/edit/comment/close) during a read-only analysis turn is prohibited without an explicit user instruction.'
		return r
	# @used-by :meth:`ExternalWriteGate.__check_inv()`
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
	# @used-by :meth:`ExternalWriteGate.check()`
	@staticmethod
	def __check_inv(inv: ParsedInvocation, cmd: str) -> str | None:
		r: str | None = None
		if 'gh' == inv.executable and inv.args:
			sub = inv.args[0].lower()
			if 'issue' == sub and 2 <= len(inv.args) and inv.args[1].lower() in ExternalWriteGate.__GH_ISSUE_WRITES:
				r = 'EXEC-5 / SCOPE-2: Direct gh issue write commands in the shell are prohibited; use df_github_issue.py with UTF-8 file input and mandatory API read-back verification.'
			elif 'api' == sub:
				r = ExternalWriteGate.__check_gh_api(inv.args[1:])
		else:
			hit = CommandParser.classify_harness_tool(inv.raw_segment)
			if None is not hit and 'df_github_issue' == hit[0] and hit[1] in ExternalWriteGate.__DF_WRITE_SUBS:
				r = ExternalWriteGate.__check_df_issue_turn_intent(cmd)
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
	# @used-by :meth:`ExternalWriteGate.__check_df_issue_turn_intent()`
	@staticmethod
	def __is_uninstructed_open_turn(tdata: dict) -> bool:
		r = False
		if 'open' == tdata.get('status') and (True is not tdata.get('external_write_authorized')):
			req_text = '\n'.join((item.get('text', '') if isinstance(item, dict) else str(item) for item in tdata.get('requests') or []))
			r = bool(req_text.strip()) and (not ExternalWriteGate.EXTERNAL_WRITE_INTENT_RE.search(req_text))
		return r
	# @used-by :meth:`ExternalWriteGate.upwork_project_root_for_command()`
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
	# @used-by :func:`agent_tools.gates.external_write.check()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_pretool_classes_cover_all_guards()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate_cov.DfHarnessS11Wave2bGateCovTests.test_browser_bulk_read_external_write_and_registry_gates()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tail_cov.DfHarnessS11Wave2bTailCovTests.test_gate_bulk_size_external_issue_and_subproc()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_cdp_bypass_trace_review_and_gate_consumers_quine_safe()`
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r = None
		if 'run_command' == name:
			cmd = args.get('CommandLine') or ''
			for inv in CommandParser.parse_all(cmd):
				hit = ExternalWriteGate.__check_inv(inv, cmd)
				if None is not hit:
					r = hit
					break
		return r
	# @used-by :func:`agent_tools.gates.external_write._upwork_project_root_for_command()`
	# @used-by :meth:`ExternalWriteGate.__check_df_issue_turn_intent()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate_cov.DfHarnessS11Wave2bGateCovTests.test_browser_bulk_read_external_write_and_registry_gates()`
	@staticmethod
	def upwork_project_root_for_command(cmd: str) -> Path | None:
		return next((hit for cand in ExternalWriteGate.__cand_paths_from_cmd(cmd) if None is not (hit := ExternalWriteGate.__match_upwork_root(cand))), None)
