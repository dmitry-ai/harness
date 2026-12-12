# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from Df.Harness.Receipt.AtomicJsonlAppender import AtomicJsonlAppender
import json
import os
import sys
# 2026-12-07 "Add ExecutionReceiptRepository and migrate Issue-First gate off command regexes": https://github.com/dmitry-ai/harness/issues/565
class ExecutionReceiptRepository:
	RECEIPT_FILENAME = 'execution-receipts.jsonl'
	__SUPPRESS: ContextVar[bool] = ContextVar('df_harness_execution_receipt_suppress', default=False)
	# @used-by :meth:`ExecutionReceiptRepository.record_issue_action()`
	@staticmethod
	def __extract_issue_number(fetched: Mapping[str, Any], kind: str) -> int | None:
		num = fetched.get('number') if 'issue' == kind else None
		if None is num:
			url_s = str(fetched.get('html_url') or fetched.get('issue_url') or '')
			parts = url_s.split('/issues/')
			if 2 == len(parts):
				tail = parts[1].split('#', 1)[0].split('?', 1)[0]
				num = int(tail) if tail.isdigit() else None
		return int(num) if isinstance(num, int) and (not isinstance(num, bool)) else None
	# @used-by :meth:`ExecutionReceiptRepository.record()`
	@staticmethod
	def __find_open_turn_key(turns_dir: Path, primary_cid: str) -> str | None:
		r: str | None = None
		if primary_cid and turns_dir.is_dir():
			from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES
			cid_low = primary_cid.lower()
			for tf in sorted(turns_dir.glob('*.json'), key=lambda p: p.stat().st_mtime_ns, reverse=True):
				if tf.name.endswith(AUX_TURN_SUFFIXES):
					continue
				try:
					obj = json.loads(tf.read_text(encoding='utf-8'))
				except (OSError, ValueError):
					continue
				if isinstance(obj, dict) and 'open' == obj.get('status') and str(obj.get('conversation_id') or '').strip().lower() == cid_low:
					r = str(obj.get('key') or tf.stem)
					break
		return r
	# @used-by :meth:`ExecutionReceiptRepository.__matches_filters()`
	@staticmethod
	def __matches_cid(rec: dict[str, Any], cid: str | None, actor_cid: str | None) -> bool:
		r = True
		if None is not cid:
			rec_cid = str(rec.get('conversation_id') or '').strip().lower()
			rec_actor = str(rec.get('actor_conversation_id') or '').strip().lower()
			r = cid in (rec_cid, rec_actor)
		if r and None is not actor_cid:
			rec_actor = str(rec.get('actor_conversation_id') or '').strip().lower()
			rec_cid = str(rec.get('conversation_id') or '').strip().lower()
			r = actor_cid == (rec_actor or rec_cid)
		return r
	# @used-by :meth:`ExecutionReceiptRepository.query()`
	@staticmethod
	def __matches_filters(rec: dict[str, Any], kind: str | None, cid: str | None, actor_cid: str | None, turn_key: str | None, start_ts: float | None, end_ts: float | None) -> bool:
		r = (None is kind or kind == rec.get('kind')) and ExecutionReceiptRepository.__matches_cid(rec, cid, actor_cid)
		if r and None is not turn_key:
			rec_tk = str(rec.get('turn_key') or '').strip().lower()
			if rec_tk and rec_tk != turn_key:
				r = False
		if r and (None is not start_ts or None is not end_ts):
			rec_ts = ExecutionReceiptRepository.parse_iso_ts(rec.get('ts'))
			r = None is not rec_ts and (None is start_ts or rec_ts >= start_ts) and (None is end_ts or rec_ts <= end_ts)
		return r
	# @used-by :meth:`ExecutionReceiptRepository.__workspace_existing_turns()`
	@staticmethod
	def __parent_turns_from_worktree(start: Path) -> Path | None:
		r: Path | None = None
		parts = start.parts
		for idx in range(len(parts) - 3):
			if ('\ua616', 'data', 'worktrees') == (parts[idx], parts[idx + 1].lower(), parts[idx + 2].lower()):
				cand = Path(*parts[:idx + 2]) / 'turns'
				if cand.is_dir():
					r = cand.resolve()
					break
		return r
	# @used-by :meth:`ExecutionReceiptRepository.record()`
	@staticmethod
	def __resolve_session_identity(conversation_id: str | None, env: Mapping[str, str]) -> tuple[str, str, str]:
		from Df.Harness.Issue.SessionDetector import SessionDetector
		from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
		plat, active_cid = SessionDetector(conversation_id=conversation_id, env=dict(env)).detect()
		primary_cid = TurnScopeResolver.resolve_primary_cid(plat, active_cid, env=env) if active_cid else ''
		return (plat, primary_cid or active_cid, active_cid)
	# @used-by :meth:`ExecutionReceiptRepository.resolve_turns_dir()`
	@staticmethod
	def __workspace_existing_turns(cand: Path) -> Path | None:
		r = ExecutionReceiptRepository.__parent_turns_from_worktree(cand)
		if None is r:
			from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
			pair = EvidenceWorkspace.issue_target_for_path(cand)
			if None is not pair and pair[1].is_dir():
				r = pair[1].resolve()
		return r
	# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
	# @used-by :meth:`Df.Harness.TestRunner.WatchdogRunner.WatchdogRunner.__emit_fallback_receipt()`
	@classmethod
	def has_run_id(cls, run_id: str, *, target_path: str | Path | None=None, turns_dir: str | Path | None=None, env: Mapping[str, str] | None=None) -> bool:
		r = False
		if run_id:
			tdir = cls.resolve_turns_dir(target_path, explicit_turns_dir=turns_dir, env=env)
			if None is not tdir and tdir.is_dir():
				r = any((run_id == rec.get('run_id') for rec in AtomicJsonlAppender(tdir / cls.RECEIPT_FILENAME).read_records()))
		return r
	# @used-by :meth:`ExecutionReceiptRepository.record()`
	# @used-by :meth:`test_execution_receipts_issue_first.TestExecutionReceiptsIssueFirst.test_receipt_repository_suppression_and_no_perf_import()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_pytest_receipt_plugin_emits_receipt_and_suppresses_in_test_items()`
	@classmethod
	def is_suppressed(cls, *, explicit_turns_dir: str | Path | None=None, env: Mapping[str, str] | None=None, from_runner: bool=False) -> bool:
		eff_env = os.environ if None is env else env
		if None is not explicit_turns_dir or str(eff_env.get('HARNESS_EXECUTION_RECEIPTS_DIR') or '').strip():
			r = False
		else:
			in_test_mod = (not from_runner) and ('unittest' in sys.modules)
			r = bool(cls.__SUPPRESS.get() or '1' == str(eff_env.get('HARNESS_RECEIPT_SUPPRESS') or '').strip() or '1' == str(eff_env.get('HARNESS_TEST_IN_WORKER') or '').strip() or str(eff_env.get('PYTEST_CURRENT_TEST') or '').strip() or str(eff_env.get('PYTEST_XDIST_WORKER') or '').strip() or in_test_mod)
		return r
	# @used-by :meth:`Df.Harness.Receipt.ReceiptEventAdapter.ReceiptEventAdapter.__sorted_step_ts()`
	# @used-by :meth:`Df.Harness.Receipt.ReceiptEventAdapter.ReceiptEventAdapter.merge_issue_first_events()`
	# @used-by :meth:`Df.Harness.Receipt.ReceiptEventAdapter.ReceiptEventAdapter.merge_tdd_events()`
	# @used-by :meth:`ExecutionReceiptRepository.__matches_filters()`
	# @used-by :meth:`ExecutionReceiptRepository.query()`
	@staticmethod
	def parse_iso_ts(raw: Any) -> float | None:
		r: float | None = None
		if isinstance(raw, (int, float)) and (not isinstance(raw, bool)):
			r = float(raw)
		elif isinstance(raw, str) and raw.strip():
			txt = raw.strip()
			if txt.endswith('Z'):
				txt = txt[:-1] + '+00:00'
			try:
				dt = datetime.fromisoformat(txt)
				if None is dt.tzinfo:
					dt = dt.replace(tzinfo=timezone.utc)
				r = dt.timestamp()
			except ValueError:
				r = None
		return r
	# @used-by :meth:`Df.Harness.Receipt.ReceiptEventAdapter.ReceiptEventAdapter.load_issue_receipts()`
	# @used-by :meth:`Df.Harness.Receipt.ReceiptEventAdapter.ReceiptEventAdapter.load_tdd_receipts()`
	# @used-by :meth:`test_execution_receipts_issue_first.TestExecutionReceiptsIssueFirst.test_issue_fetcher_and_service_emit_receipts_and_satisfy_issue_first()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_pytest_receipt_plugin_emits_receipt_and_suppresses_in_test_items()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_runners_and_diff_coverage_receipt_isolation()`
	@classmethod
	def query(cls, *, turns_dir: str | Path | None=None, target_path: str | Path | None=None, kind: str | None=None, conversation_id: str | None=None, actor_conversation_id: str | None=None, turn_key: str | None=None, start_ts: str | float | None=None, end_ts: str | float | None=None, env: Mapping[str, str] | None=None) -> list[dict[str, Any]]:
		tdir = cls.resolve_turns_dir(target_path, explicit_turns_dir=turns_dir, env=env)
		r: list[dict[str, Any]] = []
		if None is not tdir and tdir.is_dir():
			cid_l = str(conversation_id).strip().lower() if conversation_id else None
			actor_l = str(actor_conversation_id).strip().lower() if actor_conversation_id else None
			tk_l = str(turn_key).strip().lower() if turn_key else None
			s_ts = cls.parse_iso_ts(start_ts)
			e_ts = cls.parse_iso_ts(end_ts)
			rows = AtomicJsonlAppender(tdir / cls.RECEIPT_FILENAME).read_records()
			r = [rec for rec in rows if cls.__matches_filters(rec, kind, cid_l, actor_l, tk_l, s_ts, e_ts)]
			r.sort(key=lambda item: str(item.get('ts') or ''))
		return r
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.land()`
	# @used-by :meth:`Df.Harness.Receipt.PytestReceiptPlugin.PytestReceiptPlugin.pytest_sessionfinish()`
	# @used-by :meth:`Df.Harness.TestRunner.ParallelRunner.ParallelRunner.__emit_test_receipt()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__emit_receipt()`
	# @used-by :meth:`Df.Harness.TestRunner.WatchdogRunner.WatchdogRunner.__emit_fallback_receipt()`
	# @used-by :meth:`ExecutionReceiptRepository.record_issue_action()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_tdd_receipt_adapter_enforces_red_green_and_enforcement_mock_compat()`
	@classmethod
	def record(cls, kind: str, data: dict[str, Any], *, target_path: str | Path | None=None, turns_dir: str | Path | None=None, conversation_id: str | None=None, turn_key: str | None=None, env: Mapping[str, str] | None=None, from_runner: bool=False) -> dict[str, Any] | None:
		eff_env = os.environ if None is env else env
		r: dict[str, Any] | None = None
		if not cls.is_suppressed(explicit_turns_dir=turns_dir, env=eff_env, from_runner=from_runner):
			tdir = cls.resolve_turns_dir(target_path, explicit_turns_dir=turns_dir, env=eff_env)
			if None is not tdir and tdir.is_dir():
				plat, primary_cid, actor_cid = cls.__resolve_session_identity(conversation_id, eff_env)
				eff_tk = str(turn_key).strip() if turn_key else (cls.__find_open_turn_key(tdir, primary_cid) or '')
				rec: dict[str, Any] = {'ts': datetime.now(timezone.utc).isoformat(), 'kind': kind, 'platform': plat, 'conversation_id': primary_cid, 'actor_conversation_id': actor_cid, 'turn_key': eff_tk or None, 'pid': os.getpid(), 'argv': list(sys.argv), 'orig_argv': list(getattr(sys, 'orig_argv', ())), 'xoptions': {str(k): v for k, v in getattr(sys, '_xoptions', {}).items()}, **data}
				if AtomicJsonlAppender(tdir / cls.RECEIPT_FILENAME).append_line(rec):
					r = rec
		return r
	# @used-by :meth:`Df.Harness.Issue.IssueFetcher.IssueFetcher.fetch()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__edit_parent_only()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__finalize_close()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__post_close_comment()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__verify_mutation_readback()`
	@classmethod
	def record_issue_action(cls, action: str, repo: str, fetched: Mapping[str, Any], *, project_root: str | Path | None=None, parent_number: int | None=None, conversation_id: str | None=None, kind: str='issue') -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if isinstance(fetched, Mapping) and action and repo:
			num = cls.__extract_issue_number(fetched, kind)
			if None is not num:
				data: dict[str, Any] = {'action': str(action), 'repo': str(repo), 'number': num, 'state': fetched.get('state'), 'url': str(fetched.get('html_url') or f'https://github.com/{repo}/issues/{num}'), 'exit_code': 0}
				if isinstance(parent_number, int) and (not isinstance(parent_number, bool)):
					data['parent_number'] = int(parent_number)
				r = cls.record('issue_action', data, target_path=project_root, conversation_id=conversation_id)
		return r
	# @used-by :meth:`ExecutionReceiptRepository.has_run_id()`
	# @used-by :meth:`ExecutionReceiptRepository.query()`
	# @used-by :meth:`ExecutionReceiptRepository.record()`
	@classmethod
	def resolve_turns_dir(cls, target_path: str | Path | None=None, *, explicit_turns_dir: str | Path | None=None, env: Mapping[str, str] | None=None) -> Path | None:
		eff_env = os.environ if None is env else env
		env_dir = str(eff_env.get('HARNESS_EXECUTION_RECEIPTS_DIR') or '').strip()
		if None is not explicit_turns_dir and str(explicit_turns_dir).strip():
			cand = Path(explicit_turns_dir).resolve()
			r: Path | None = cand if cand.is_dir() else None
		elif env_dir:
			cand = Path(env_dir).resolve()
			r = cand if cand.is_dir() else None
		else:
			start = Path(target_path).resolve() if None is not target_path and str(target_path).strip() else Path.cwd().resolve()
			r = cls.__workspace_existing_turns(start)
		return r
	# @used-by :meth:`Df.Harness.Receipt.PytestReceiptPlugin.PytestReceiptPlugin.pytest_runtest_setup()`
	# @used-by :meth:`test_execution_receipts_issue_first.TestExecutionReceiptsIssueFirst.test_receipt_repository_suppression_and_no_perf_import()`
	# @used-by :meth:`test_opencode_turn_scanner_and_runner_env.OpenCodeTurnScannerAndRunnerEnvTests.test_03_test_runners_strip_opencode_and_xdg_host_env_vars_in_workers()`
	@classmethod
	@contextmanager
	def suppress_context(cls) -> Iterator[None]:
		tok = cls.__SUPPRESS.set(True)
		try:
			yield
		finally:
			cls.__SUPPRESS.reset(tok)
