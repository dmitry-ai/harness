# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Implement TurnBudgetPreToolGate with TurnBudgetCounter and code-workspace ceilings": https://github.com/dmitry-ai/harness/issues/521
from __future__ import annotations
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any
from Df.Harness.Completion.BudgetEvaluator import BudgetEvaluator
from Df.Harness.Gate.TurnBudgetCounter import TurnBudgetCounter
from Df.Harness.Hook.TraceEventCache import TraceEventCache
from Df.Harness.lib import journal as dfh_journal
from Df.Harness.lib.hook_stop_ops import dfh_extract_stop_context, dfh_is_child_conversation, dfh_resolve_ag_hook_paths, dfh_tracked_workspace
from Df.Harness.lib.turn_routing_ops import dfh_resolve_active_turn_state, dfh_resolve_handoff_target_root
import re
import shlex
_PYTHON_NAMES = frozenset({'py', 'py.exe', 'python', 'python.exe', 'python3', 'python3.exe'})
_RECOVERY_COMMANDS = frozenset({'answer-check', 'answer-prepare', 'arch-check', 'arch-record-review', 'git-read', 'land-status', 'lite-disable', 'lite-enable', 'lite-status', 'recover-checkpoint', 'worktree-status'})
_SAFE_PYTHON_FLAGS = frozenset({'-B', '-E', '-I', '-O', '-OO', '-S', '-b', '-bb', '-s', '-u', '-v', '-x'})
_SCRATCH_ANSWER_RE = re.compile(r'(?:^|/)(?:\ua616/)?data/scratch/answer-[^/]+\.md$')
_SHELL_FORBIDDEN_CHARS = frozenset({'&', "'", ';', '<', '>', '^', '|', '\u2018', '\u2019', '\u201a', '\u201b', '\u201c', '\u201d', '\u201e'})
_SHELL_UNSAFE_SEQS = ('$(', "$'", '`', '\\"', "\\'")
# @used-by :mod:`agent_tools.gates.turn_budget`
class TurnBudgetPreToolGate:
	NAME = 'EXEC-4-TURN-BUDGET-GATE'
	PRIORITY = 107
	TOOLS = frozenset({'edit_file', 'invoke_subagent', 'run_command', 'write_file'})
	__SCOPED_BINDINGS: ContextVar[dict[int, dict[str, Any] | None] | None] = ContextVar('df_turn_budget_scoped_bindings', default=None)
	# 2026-12-02 "Disable hard code-workspace volume ceilings in BudgetEvaluator and TurnBudgetPreToolGate": https://github.com/dmitry-ai/harness/issues/535
	# @used-by :func:`agent_tools.gates.turn_budget.check()`
	# @used-by :meth:`TurnBudgetPreToolGate.resolve_turn_context()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_allows_long_code_runs_and_blocks_client_compaction_ceiling()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_latency_stays_fast_on_multi_megabyte_transcript()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_multi_job_launcher_with_lazy_proxy_binds_open_turn_not_stale_handoff()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_recovery_exemptions_pass_through_when_tripped_and_reject_chaining()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_recovery_exemptions_reject_attached_flags_glued_quotes_substitution_and_redirection()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_registry_discovery_code_autonomy_and_client_blocking()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_routes_launcher_handoff_and_enforces_client_project_ceilings()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_skips_untracked_missing_context_and_child_conversations()`
	def __init__(self, *, backend_override: Path | None=None, settings_fn=None, max_checkpoints: int=2, max_tool_steps: int=120, max_window_5h_steps: int=400) -> None:
		self.__backend_override = backend_override
		self.__settings_fn = settings_fn
		self.__max_checkpoints = max_checkpoints
		self.__max_tool_steps = max_tool_steps
		self.__max_window_5h_steps = max_window_5h_steps
	# @used-by :meth:`TurnBudgetPreToolGate.check()`
	@staticmethod
	def __format_rejection(status: dict[str, Any]) -> str:
		metrics = f"tool_steps={status['tool_step_count']}/{status['max_tool_steps']}, checkpoints={status['checkpoint_count']}/{status['max_checkpoints']}"
		if status.get('client_artifacts_scoped'):
			metrics += f", window_5h={status['window_5h_tool_steps']}/{status['max_window_5h_tool_steps']}"
		return f'Turn budget ceiling exceeded ({metrics}). Persist verified state to \ua616/data/continuation.md and exit via harness.py answer-prepare --blocked-report, or ask the user for one-shot lite permission.'
	# @used-by :meth:`TurnBudgetPreToolGate.__is_recovery_command()`
	@staticmethod
	def __has_shell_metachars(cmd: str) -> bool:
		return any((seq in cmd for seq in _SHELL_UNSAFE_SEQS)) or any((ch in _SHELL_FORBIDDEN_CHARS for ch in cmd)) or TurnBudgetPreToolGate.__has_unquoted_parens(cmd)
	# @used-by :meth:`TurnBudgetPreToolGate.__has_shell_metachars()`
	@staticmethod
	def __has_unquoted_parens(cmd: str) -> bool:
		r, in_dq = (False, False)
		for ch in cmd:
			if '"' == ch:
				in_dq = not in_dq
			elif (not in_dq) and ch in ('(', ')'):
				r = True
				break
		return r or in_dq
	# @used-by :meth:`TurnBudgetPreToolGate.__matches_harness_recovery()`
	@staticmethod
	def __is_clean_prefix_token(tok: str) -> bool:
		return '"' not in tok or (2 <= len(tok) and '"' == tok[0] and '"' == tok[-1] and '"' not in tok[1:-1])
	# @used-by :meth:`TurnBudgetPreToolGate.is_recovery_exempt()`
	@staticmethod
	def __is_recovery_command(args: dict) -> bool:
		cmd = str(args.get('CommandLine') or args.get('command') or '').strip()
		r = False
		if cmd and '\n' not in cmd and '\r' not in cmd and (not TurnBudgetPreToolGate.__has_shell_metachars(cmd)):
			try:
				tokens = shlex.split(cmd, posix=False)
			except ValueError:
				tokens = []
			if 2 <= len(tokens):
				r = TurnBudgetPreToolGate.__matches_harness_recovery(tokens)
		return r
	# @used-by :meth:`TurnBudgetPreToolGate.is_recovery_exempt()`
	@staticmethod
	def __is_recovery_write(args: dict) -> bool:
		raw = str(args.get('Path') or args.get('path') or args.get('TargetFile') or '').strip()
		norm = raw.replace('\\', '/').lower()
		parts = norm.split('/')
		return bool(norm) and '..' not in parts and (norm.endswith('/data/continuation.md') or '\ua616/data/continuation.md' == norm or bool(_SCRATCH_ANSWER_RE.search(norm)))
	# @used-by :meth:`TurnBudgetPreToolGate.__resolve_turn_binding()`
	@staticmethod
	def __last_user_step(rows: list[Mapping[str, Any]]) -> int | None:
		r: int | None = None
		for idx, row in enumerate(rows):
			if isinstance(row, Mapping) and 'USER_INPUT' == row.get('type'):
				step = row.get('step_index')
				r = step if isinstance(step, int) and (not isinstance(step, bool)) else idx
		return r
	# @used-by :meth:`TurnBudgetPreToolGate.__is_recovery_command()`
	@staticmethod
	def __matches_harness_recovery(tokens: list[str]) -> bool:
		stripped = [tok.strip('"').replace('\\', '/') for tok in tokens]
		low = [tok.lower() for tok in stripped]
		first = low[0].rsplit('/', 1)[-1]
		idx = 0 if 'harness.py' == first else (1 if first in _PYTHON_NAMES else -1)
		while 0 < idx < len(stripped) - 1 and stripped[idx] in _SAFE_PYTHON_FLAGS:
			idx += 1
		clean_pfx = 0 <= idx < len(low) - 1 and all((TurnBudgetPreToolGate.__is_clean_prefix_token(t) for t in tokens[:idx + 2]))
		return clean_pfx and (not stripped[idx].startswith('-')) and 'harness.py' == low[idx].rsplit('/', 1)[-1] and low[idx + 1] in _RECOVERY_COMMANDS
	# @used-by :meth:`TurnBudgetPreToolGate.__resolve_tracked_context()`
	def __resolve_ag_paths(self, session_id: str, t_path: Path | None, fast_tracked: bool) -> tuple[Path, Path, Path, Path, Path | None]:
		if fast_tracked and None is self.__backend_override and None is self.__settings_fn and None is not t_path and 5 <= len(t_path.parents) and 'brain' == t_path.parents[3].name:
			backend, brain_dir = (t_path.parents[4], t_path.parents[3])
			r: tuple[Path, Path, Path, Path, Path | None] = (backend, brain_dir, backend / 'conversation_summaries.db', backend / 'conversations', None)
		else:
			r = dfh_resolve_ag_hook_paths(session_id, t_path=t_path, backend_override=self.__backend_override, swallow_errors=True, settings_fn=self.__settings_fn)
		return r
	# @used-by :meth:`TurnBudgetPreToolGate.__resolve_turn_binding()`
	@staticmethod
	def __resolve_log_file(brain_dir: Path, session_id: str, t_path: Path | None) -> Path | None:
		if None is not t_path and t_path.is_file():
			r: Path | None = t_path
		else:
			logs_dir = brain_dir / session_id / '.system_generated/logs'
			full_t, compact_t = (logs_dir / 'transcript_full.jsonl', logs_dir / 'transcript.jsonl')
			r = full_t if full_t.is_file() else (compact_t if compact_t.is_file() else None)
		return r
	# @used-by :meth:`TurnBudgetPreToolGate.__resolve_turn_binding()`
	@staticmethod
	def __resolve_routed_state(ctx: dict[str, Any], log_file: Path | None, rows: list[Mapping[str, Any]], last_user: int | None) -> tuple[Path, Path, dict | None]:
		canon_root, session_id = (ctx['canon_root'], ctx['session_id'])
		turns_dir = dfh_journal.dfh_turns_dir(canon_root)
		matched = dfh_resolve_active_turn_state(turns_dir, session_id, last_user, rows=rows) if None is not last_user else None
		if isinstance(matched, dict) and 'handed_off' == matched.get('status') and None is not last_user:
			u_text = next((str(row.get('content') or '') for row in rows if isinstance(row, Mapping) and 'USER_INPUT' == row.get('type') and last_user == row.get('step_index')), None)
			handoff_root = dfh_resolve_handoff_target_root(turns_dir, session_id, last_user, brain_dir=ctx['brain_dir'], conversations_dir=ctx['conversations_dir'], t_path=log_file, rows=rows, user_text=u_text)
			if None is handoff_root:
				matched = None
			else:
				canon_root, turns_dir = (handoff_root, dfh_journal.dfh_turns_dir(handoff_root))
				matched = dfh_resolve_active_turn_state(turns_dir, session_id, last_user, rows=rows, user_text=u_text)
		return (canon_root, turns_dir, matched)
	# @used-by :meth:`TurnBudgetPreToolGate.resolve_turn_context()`
	def __resolve_tracked_context(self, payload: dict[str, Any]) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		cwd_raw, session_id, t_path_raw = dfh_extract_stop_context(payload)
		if cwd_raw and session_id:
			root = Path(cwd_raw).resolve()
			t_path = Path(t_path_raw).resolve() if t_path_raw else None
			fast_tracked, canon_root = dfh_tracked_workspace(root, projects_dirs=())
			backend, brain_dir, conversations_db, conversations_dir, projects_dir = self.__resolve_ag_paths(session_id, t_path, fast_tracked)
			tracked = fast_tracked
			if not fast_tracked and None is not projects_dir:
				tracked, canon_root = dfh_tracked_workspace(root, projects_dirs=(projects_dir,))
			if tracked and (not dfh_is_child_conversation(backend, session_id, conversations_db=conversations_db)):
				r = {'backend': backend, 'brain_dir': brain_dir, 'canon_root': canon_root, 'conversations_db': conversations_db, 'conversations_dir': conversations_dir, 'session_id': session_id, 't_path': t_path}
		return r
	# @used-by :meth:`TurnBudgetPreToolGate.resolve_turn_context()`
	def __resolve_turn_binding(self, ctx: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any] | None:
		session_id = ctx['session_id']
		log_file = TurnBudgetPreToolGate.__resolve_log_file(ctx['brain_dir'], session_id, ctx['t_path'])
		rows = TraceEventCache(log_file, cwd=ctx['canon_root']).run() if None is not log_file else []
		last_user = TurnBudgetPreToolGate.__last_user_step(rows)
		canon_root, turns_dir, matched = TurnBudgetPreToolGate.__resolve_routed_state(ctx, log_file, rows, last_user)
		raw_key = str((matched or {}).get('key') or payload.get('turnKey') or payload.get('turn_key') or '').strip()
		fallback_key = f'{session_id}-{last_user}' if None is not last_user else ''
		turn_key = raw_key or fallback_key
		turn_id = str((matched or {}).get('native_turn_id') or '').strip() or (f'ag-{session_id}-{last_user}' if None is not last_user else None)
		return {'canon_root': canon_root, 'log_file': log_file, 'rows': rows, 'session_id': session_id, 'turn_id': turn_id, 'turn_key': turn_key, 'turns_dir': turns_dir} if turn_key else None
	# @used-by :func:`agent_tools.gates.turn_budget.check()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_allows_long_code_runs_and_blocks_client_compaction_ceiling()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_latency_stays_fast_on_multi_megabyte_transcript()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_multi_job_launcher_with_lazy_proxy_binds_open_turn_not_stale_handoff()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_recovery_exemptions_pass_through_when_tripped_and_reject_chaining()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_recovery_exemptions_reject_attached_flags_glued_quotes_substitution_and_redirection()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_registry_discovery_code_autonomy_and_client_blocking()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_routes_launcher_handoff_and_enforces_client_project_ceilings()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_skips_untracked_missing_context_and_child_conversations()`
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r: str | None = None
		# 2026-12-02 "Implement StallCircuitState and StallCircuitGate zero-progress loop detector": https://github.com/dmitry-ai/harness/issues/537
		if name in TurnBudgetPreToolGate.TOOLS and isinstance(payload, dict) and (not TurnBudgetPreToolGate.is_recovery_exempt(name, args or {})):
			binding = TurnBudgetPreToolGate.resolve_turn_context(payload, backend_override=self.__backend_override, settings_fn=self.__settings_fn)
			if None is not binding:
				counter = TurnBudgetCounter(binding['canon_root'], binding['turns_dir'], binding['turn_key'], binding['session_id'], transcript_path=binding['log_file'], turn_id=binding['turn_id'])
				turn_dict = counter.increment(rows=binding['rows'])
				# 2026-12-02 "Disable hard code-workspace volume ceilings in BudgetEvaluator and TurnBudgetPreToolGate": https://github.com/dmitry-ai/harness/issues/535
				status = BudgetEvaluator(binding['canon_root'], turn_dict, turns_dir=binding['turns_dir'], max_checkpoints=self.__max_checkpoints, max_tool_steps=self.__max_tool_steps, max_window_5h_steps=self.__max_window_5h_steps).run()
				if status.get('graceful_checkpoint_required'):
					r = TurnBudgetPreToolGate.__format_rejection(status)
		return r
	# 2026-12-02 "Implement StallCircuitState and StallCircuitGate zero-progress loop detector": https://github.com/dmitry-ai/harness/issues/537
	# @used-by :meth:`Df.Harness.Gate.StallCircuitGate.StallCircuitGate.__resolve_state()`
	# @used-by :meth:`TurnBudgetPreToolGate.check()`
	@staticmethod
	def is_recovery_exempt(name: str, args: dict | None) -> bool:
		eff_args = args or {}
		if 'run_command' == name:
			r = TurnBudgetPreToolGate.__is_recovery_command(eff_args)
		elif name in ('edit_file', 'write_file'):
			r = TurnBudgetPreToolGate.__is_recovery_write(eff_args)
		else:
			r = False
		return r
	# 2026-12-02 "Implement StallCircuitState and StallCircuitGate zero-progress loop detector": https://github.com/dmitry-ai/harness/issues/537
	# @used-by :meth:`Df.Harness.Gate.StallCircuitGate.StallCircuitGate.__resolve_state()`
	# @used-by :meth:`TurnBudgetPreToolGate.check()`
	@staticmethod
	def resolve_turn_context(payload: dict[str, Any], *, backend_override: Path | None=None, settings_fn=None) -> dict[str, Any] | None:
		cache = TurnBudgetPreToolGate.__SCOPED_BINDINGS.get() if None is backend_override and None is settings_fn else None
		key = id(payload)
		if None is not cache and key in cache:
			r = cache[key]
		else:
			gate = TurnBudgetPreToolGate(backend_override=backend_override, settings_fn=settings_fn)
			ctx = gate.__resolve_tracked_context(payload)
			r = gate.__resolve_turn_binding(ctx, payload) if None is not ctx else None
			if None is not cache:
				cache[key] = r
		return r
	# 2026-12-02 "Implement StallCircuitState and StallCircuitGate zero-progress loop detector": https://github.com/dmitry-ai/harness/issues/537
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.run()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.run()`
	@staticmethod
	@contextmanager
	def scoped_turn_context() -> Iterator[None]:
		tok = TurnBudgetPreToolGate.__SCOPED_BINDINGS.set({}) if None is TurnBudgetPreToolGate.__SCOPED_BINDINGS.get() else None
		try:
			yield
		finally:
			if None is not tok:
				TurnBudgetPreToolGate.__SCOPED_BINDINGS.reset(tok)
