# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
from Df.Core.lib.state import df_is_windows
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
from Df.Harness.Tdd.WorktreeScope import WorktreeScope
from Df.Harness.TestRunner.ProcessTree import ProcessTree
import os
import subprocess
import sys
import time
import uuid
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class WatchdogRunner:
	DEFAULT_WATCHDOG_TIMEOUT = 300.0
	__UNITTEST_VALUE_FLAGS = frozenset({'-k', '-p', '-s', '-t'})
	# @used-by :func:`agent_tools.watchdog_runner.run_test_watchdog()`
	# @used-by :meth:`WatchdogRunner.run_cli()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_perf_and_test_runner_classes()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_runners_and_diff_coverage_receipt_isolation()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_16_r8_command_parser_wrappers_and_receipt_enrichment()`
	def __init__(self, argv: list[str] | tuple[str, ...], *, timeout: float=DEFAULT_WATCHDOG_TIMEOUT, timeout_sec: float | None=None, cwd: Path | str | None=None, env: dict[str, str] | None=None) -> None:
		self.__argv = argv
		self.__timeout = timeout_sec if None is not timeout_sec else timeout
		self.__cwd = cwd
		self.__env = env
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`WatchdogRunner.__extract_targets()`
	@staticmethod
	def __append_unittest_target(targets: list[str], scope: Path, tok: str) -> None:
		cand_rel = tok.replace('\\', '/') if tok.endswith('.py') else tok.replace('.', '/') + '.py'
		resolved = (scope / cand_rel).resolve() if (scope / cand_rel).is_file() else None
		item = str(resolved) if None is not resolved else tok
		if item not in targets:
			targets.append(item)
	# @used-by :meth:`WatchdogRunner.run()`
	@staticmethod
	def __build_popen_kwargs(cwd: Path | str | None, env: dict[str, str] | None) -> dict:
		kwargs: dict = {'cwd': str(Path(cwd).resolve()) if None is not cwd else None, 'env': env}
		if df_is_windows():
			kwargs['creationflags'] = ProcessTree.NO_WINDOW
		else:
			kwargs['start_new_session'] = True
		return kwargs
	# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`WatchdogRunner.run()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_01_watchdog_emits_started_ts_worktree_scope_root_and_unittest_targets()`
	@staticmethod
	def __emit_fallback_receipt(cmd: list[str], run_id: str, rc: int, timed_out: bool, elapsed: float, cwd: Path | str | None, env: dict[str, str], *, started_ts: str | None=None) -> None:
		scope = WatchdogRunner.__resolve_scope_root(cmd, cwd, env)
		if not ExecutionReceiptRepository.has_run_id(run_id, target_path=scope, env=env):
			from Df.Harness.Tdd.CommandInspector import CommandInspector
			cmd_s = WatchdogRunner.__quote_cmd(cmd)
			t_info = CommandInspector(cmd_s, scope_root=scope).classify_test_command()
			targets = WatchdogRunner.__extract_targets(cmd, scope, t_info)
			payload = {'runner': 'watchdog', 'scope_root': str(scope), 'is_full_suite': bool(t_info.get('ordinary_full_suite')), 'exit_code': int(rc), 'timed_out': bool(timed_out), 'targets': targets, 'argv': list(cmd), 'command_text': cmd_s, 'run_id': run_id, 'elapsed': elapsed, **({'started_ts': started_ts} if started_ts else {})}
			ExecutionReceiptRepository.record('test_run', payload, target_path=scope, env=env, from_runner=True)
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`WatchdogRunner.__emit_fallback_receipt()`
	@staticmethod
	def __extract_targets(cmd: list[str], scope: Path, t_info: dict) -> list[str]:
		targets = list(t_info.get('target_paths') or ())
		uni_idx = next((i for i, tok in enumerate(cmd) if 'unittest' == tok.lower()), None)
		if None is not uni_idx:
			skip_next = False
			for tok in cmd[uni_idx + 1:]:
				if skip_next:
					skip_next = False
				elif tok in WatchdogRunner.__UNITTEST_VALUE_FLAGS:
					skip_next = True
				elif (not tok.startswith('-')) and 'discover' != tok.lower():
					WatchdogRunner.__append_unittest_target(targets, scope, tok)
		return targets
	# @used-by :meth:`WatchdogRunner.run()`
	@staticmethod
	def __normalize_cmd(argv: list[str] | tuple[str, ...]) -> list[str]:
		cmd = [str(tok) for tok in argv if None is not tok]
		if cmd and '--' == cmd[0]:
			cmd = cmd[1:]
		if not cmd:
			raise ValueError('test-watchdog requires a command to execute')
		return cmd
	# @used-by :meth:`WatchdogRunner.run()`
	@staticmethod
	def __poll_until_exit(proc: subprocess.Popen, deadline: float) -> tuple[bool, int]:
		timed_out = False
		while None is proc.poll():
			if time.monotonic() >= deadline:
				timed_out = True
				ProcessTree(proc).kill()
				break
			time.sleep(0.05)
		try:
			rc = proc.wait(timeout=5)
		except (OSError, subprocess.TimeoutExpired):
			rc = 124 if timed_out else -1
		return (timed_out, 124 if timed_out else int(rc))
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`WatchdogRunner.__emit_fallback_receipt()`
	# @used-by :meth:`WatchdogRunner.run()`
	@staticmethod
	def __quote_cmd(cmd: list[str]) -> str:
		return ' '.join(("'" + s.replace("'", "'\"'\"'") + "'" if (not s) or any((c in s for c in ' \t\n\r\'"&|;<>()$`\\*?[]{}~#')) else s for s in cmd))
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`WatchdogRunner.__emit_fallback_receipt()`
	@staticmethod
	def __resolve_scope_root(cmd: list[str], cwd: Path | str | None, env: dict[str, str]) -> Path:
		scope = Path(cwd).resolve() if None is not cwd else Path.cwd().resolve()
		if None is WorktreeScope.extract_worktree_scope_id(scope):
			cands = [tok for tok in cmd if not WorktreeScope.is_runner_script(tok)]
			cands.extend((seg for seg in str(env.get('PYTHONPATH') or '').split(os.pathsep) if seg.strip()))
			for raw in cands:
				wt = WorktreeScope.extract_worktree_root(raw, cwd=scope)
				if None is not wt:
					scope = wt
					break
		return scope
	# @used-by :func:`agent_tools.watchdog_runner.run_test_watchdog()`
	# @used-by :meth:`WatchdogRunner.run_cli()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_perf_and_test_runner_classes()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_runners_and_diff_coverage_receipt_isolation()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_16_r8_command_parser_wrappers_and_receipt_enrichment()`
	def run(self) -> dict:
		cmd = WatchdogRunner.__normalize_cmd(self.__argv)
		eff_timeout = max(0.1, float(self.__timeout))
		base_env = dict(os.environ) if None is self.__env else dict(self.__env)
		run_id = str(base_env.get('HARNESS_RECEIPT_RUN_ID') or '').strip() or uuid.uuid4().hex
		base_env['HARNESS_RECEIPT_RUN_ID'] = run_id
		# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
		started_ts = datetime.now(timezone.utc).isoformat()
		base_env['HARNESS_RECEIPT_STARTED_TS'] = started_ts
		base_env['HARNESS_RECEIPT_COMMAND_TEXT'] = str(base_env.get('HARNESS_RECEIPT_COMMAND_TEXT') or '').strip() or WatchdogRunner.__quote_cmd(cmd)
		started = time.monotonic()
		proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, **WatchdogRunner.__build_popen_kwargs(self.__cwd, base_env))
		timed_out, rc = WatchdogRunner.__poll_until_exit(proc, started + eff_timeout)
		elapsed = round(time.monotonic() - started, 3)
		if timed_out:
			sys.stderr.write(f'TIMEOUT: test command exceeded --timeout={eff_timeout:g}s ({elapsed:.3f}s); process tree terminated.\n')
			sys.stderr.flush()
		# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
		WatchdogRunner.__emit_fallback_receipt(cmd, run_id, rc, timed_out, elapsed, self.__cwd, base_env, started_ts=started_ts)
		return {'ok': (not timed_out) and (0 == rc), 'timed_out': timed_out, 'exit_code': rc, 'returncode': rc, 'timeout': eff_timeout, 'elapsed': elapsed, 'command': cmd}
	# @used-by :func:`agent_tools.watchdog_runner.run_watchdog_cli()`
	# @used-by :meth:`test_df_harness_s11_wave2b_perf_runner_cov.DfHarnessS11Wave2bPerfRunnerCovTests.test_runner_process_tree_watchdog_semaphore_and_pytest_modes()`
	@staticmethod
	def run_cli(args) -> dict:
		res = WatchdogRunner(list(args.cmd or ()), timeout=args.timeout, cwd=args.cwd).run()
		return {k: v for k, v in res.items() if 'returncode' != k}