# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Tdd.CommandInspector import CommandInspector
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
# @used-by :mod:`agent_tools.tdd.service_exempt`
class ServiceExempt:
	__HARNESS_SUBS = frozenset({'answer-check', 'answer-prepare', 'issue-first-check', 'journal-sync', 'reconcile-unprepared-delivery', 'recover-checkpoint', 'recover-turn-violation', 'similar-project-exempt', 'sync-conversation-title', 'tdd-check', 'turn-begin'})
	__ISSUE_SUBS = frozenset({'audit', 'close', 'comment', 'create', 'edit', 'fetch', 'list'})
	# @used-by :meth:`ServiceExempt.is_exempt()`
	@staticmethod
	def __is_service_command(cmd: str, cwd: Path | None) -> bool:
		r = False
		if isinstance(cmd, str) and cmd.strip():
			invs = CommandParser.parse_all(cmd)
			if invs and all((ServiceExempt.__is_service_inv(inv.raw_segment) for inv in invs)):
				r = (not CommandInspector.shell_code_write_targets(cmd, cwd=cwd)) and (not CommandInspector.shell_test_delete_targets(cmd, cwd=cwd))
		return r
	# @used-by :meth:`ServiceExempt.__is_service_command()`
	@staticmethod
	def __is_service_inv(raw_seg: str) -> bool:
		hit = CommandParser.classify_harness_tool(raw_seg)
		if None is hit:
			r = False
		else:
			tool, sub = hit
			r = (tool in ('harness', 'upwork_project') and sub in ServiceExempt.__HARNESS_SUBS) or ('df_github_issue' == tool and sub in ServiceExempt.__ISSUE_SUBS)
		return r
	# @used-by :meth:`ServiceExempt.is_exempt()`
	@staticmethod
	def __is_service_write_path(raw_path: str) -> bool:
		norm = raw_path.strip().replace('\\', '/')
		low = norm.lower()
		parts = [p for p in low.split('/') if p]
		is_cont = '\ua616/data/continuation.md' == low or low.endswith('/\ua616/data/continuation.md')
		is_scratch = low.endswith('.md') and 4 <= len(parts) and ('\ua616', 'data', 'scratch') == tuple(parts[-4:-1])
		return bool(norm) and ('..' not in Path(norm).parts) and (is_cont or is_scratch)
	# @used-by :func:`agent_tools.tdd.service_exempt.is_service_finalization_call()`
	# @used-by :meth:`Df.Harness.Gate.TddPreToolGate.TddPreToolGate.check()`
	# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.evaluate_pre_tool_use()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd.DfHarnessS11Wave2bTddTests.test_tdd_enforcement_evaluator_events_and_guards()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_outcome_service_substantive_and_worktree_scope()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_command_inspector_and_service_exempt_with_cpython_x_and_w_flags()`
	def is_exempt(self, name: str, args: dict[str, Any], payload: dict[str, Any] | None=None) -> bool:
		if name in ('write_file', 'edit_file'):
			r = ServiceExempt.__is_service_write_path(str(args.get('Path') or ''))
		elif 'run_command' == name:
			cwd_raw = str((payload or {}).get('cwd') or '').strip()
			cwd = Path(cwd_raw).resolve() if cwd_raw else None
			r = ServiceExempt.__is_service_command(str(args.get('CommandLine') or ''), cwd)
		else:
			r = False
		return r
