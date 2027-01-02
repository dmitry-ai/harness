# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-28
# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
# https://github.com/dmitry-ai/harness/issues/1107
from collections.abc import Collection, Iterator, Mapping, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from Df.Harness.Receipt.AtomicJsonlAppender import AtomicJsonlAppender
import json
import os
import sys
# 2026-12-07 "Add ExecutionReceiptRepository and migrate Issue-First gate off command regexes": https://github.com/dmitry-ai/harness/issues/565
class ExecutionReceiptRepository:
	RECEIPT_FILENAME = 'execution-receipts.jsonl'
	# 2026-12-28
	# "Resolve clean non-tested worktree landings in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1135
	WORKTREE_LAND_KIND = 'worktree_land'
	WORKTREE_MERGE_KIND = 'worktree_merge'
	# 2026-12-13 "Eliminate redundant OpenCode PreToolUse scanning and outcome regex overhead": https://github.com/dmitry-ai/harness/issues/698
	__SCOPED_READ_CACHE: ContextVar[dict[str, tuple[tuple[tuple[int, int] | None, tuple[int, int] | None], list[dict[str, Any]]]] | None] = ContextVar('df_harness_execution_receipt_read_cache', default=None)
	__SUPPRESS: ContextVar[bool] = ContextVar('df_harness_execution_receipt_suppress', default=False)
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ExecutionReceiptRepository.record()`
	@staticmethod
	def __enrich_test_started_ts(kind: str, data: dict[str, Any], env: Mapping[str, str], now_dt: datetime) -> dict[str, Any]:
		r = dict(data)
		# 2026-12-28
		# "Resolve clean non-tested worktree landings in UnresolvedActionLedger":
		# https://github.com/dmitry-ai/harness/issues/1135
		if kind in ('test_run', ExecutionReceiptRepository.WORKTREE_LAND_KIND, ExecutionReceiptRepository.WORKTREE_MERGE_KIND) and (not str(r.get('started_ts') or '').strip()):
			env_ts = str(env.get('HARNESS_RECEIPT_STARTED_TS') or '').strip()
			if env_ts:
				r['started_ts'] = env_ts
			else:
				dur = r.get('elapsed') if None is not r.get('elapsed') else r.get('duration_seconds')
				if isinstance(dur, (int, float)) and (not isinstance(dur, bool)) and 0 <= float(dur):
					r['started_ts'] = (now_dt - timedelta(seconds=float(dur))).isoformat()
		if 'test_run' == kind and (not str(r.get('command_text') or '').strip()) and str(env.get('HARNESS_RECEIPT_COMMAND_TEXT') or '').strip():
			r['command_text'] = str(env['HARNESS_RECEIPT_COMMAND_TEXT']).strip()
		return r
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
	def __matches_filters(rec: dict[str, Any], kind: str | None, kinds: frozenset[str] | None, cid: str | None, actor_cid: str | None, turn_key: str | None, start_ts: float | None, end_ts: float | None) -> bool:
		kind_ok = (None is kind or kind == rec.get('kind')) and (None is kinds or rec.get('kind') in kinds)
		r = kind_ok and ExecutionReceiptRepository.__matches_cid(rec, cid, actor_cid)
		if r and None is not turn_key:
			rec_tk = str(rec.get('turn_key') or '').strip().lower()
			if rec_tk and rec_tk != turn_key:
				r = False
		if r and (None is not start_ts or None is not end_ts):
			rec_ts = ExecutionReceiptRepository.parse_iso_ts(rec.get('ts'))
			r = None is not rec_ts and (None is start_ts or rec_ts >= start_ts) and (None is end_ts or rec_ts <= end_ts)
		return r
	# 2026-12-13 "Eliminate redundant OpenCode PreToolUse scanning and outcome regex overhead": https://github.com/dmitry-ai/harness/issues/698
	# @used-by :meth:`ExecutionReceiptRepository.__read_records_cached()`
	@staticmethod
	def __file_sig(path: Path) -> tuple[int, int] | None:
		try:
			st = path.stat()
			r: tuple[int, int] | None = (st.st_mtime_ns, st.st_size)
		except OSError:
			r = None
		return r
	# @used-by :meth:`ExecutionReceiptRepository.query()`
	@classmethod
	def __read_records_cached(cls, receipt_path: Path) -> list[dict[str, Any]]:
		appender = AtomicJsonlAppender(receipt_path)
		cache = cls.__SCOPED_READ_CACHE.get()
		if None is cache:
			r = appender.read_records()
		else:
			key = str(receipt_path.resolve())
			sig = (cls.__file_sig(appender.backup_path()), cls.__file_sig(receipt_path))
			hit = cache.get(key)
			if None is not hit and hit[0] == sig:
				r = hit[1]
			else:
				r = appender.read_records()
				cache[key] = (sig, r)
		return r
	# @used-by :meth:`ExecutionReceiptRepository.__workspace_existing_turns()`
	@staticmethod
	def __parent_turns_from_worktree(start: Path) -> Path | None:
		# 2027-01-02
		# "Resolve V3 parent turns directory for ꘖ/♺/worktrees in ExecutionReceiptRepository (Slice R3)":
		# https://github.com/dmitry-ai/harness/issues/1699
		from Df.Harness.lib.path_template import dfh_is_linked
		r, parts = (None, start.parts)
		for idx in range(len(parts) - 3):
			seg, ag = ((parts[idx], parts[idx + 1].lower(), parts[idx + 2].lower()), Path(*parts[:idx + 1]))
			cand = (ag / 'Ⰿ/♕/turns') if ('ꘖ', '♺', 'worktrees') == seg and (ag / 'Ⰿ/♕/.v3-layout.json').is_file() else ((ag / 'data/turns') if ('ꘖ', 'data', 'worktrees') == seg else None)
			if None is not cand and cand.is_dir() and (not any((dfh_is_linked(p) for p in (ag, cand.parent.parent, cand.parent, cand.parent / '.v3-layout.json', cand)))):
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
	# @used-by :meth:`Df.Harness.Gate.PreToolPostAllowRecorder.PreToolPostAllowRecorder.__receipts_suppressed()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolReceipt.IssueFirstPreToolReceipt.record_allowed_call()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolReceipt.IssueFirstPreToolReceipt.record_post_tool_call()`
	# @used-by :meth:`Df.Harness.Tdd.WriteClassificationReceipt.WriteClassificationReceipt.record_allowed_write()`
	# @used-by :meth:`ExecutionReceiptRepository.record()`
	@classmethod
	def is_suppressed(cls, *, explicit_turns_dir: str | Path | None=None, env: Mapping[str, str] | None=None, from_runner: bool=False) -> bool:
		eff_env = os.environ if None is env else env
		if None is not explicit_turns_dir or str(eff_env.get('HARNESS_EXECUTION_RECEIPTS_DIR') or '').strip():
			r = False
		else:
			in_test_mod = (not from_runner) and ('unittest' in sys.modules)
			r = bool(cls.__SUPPRESS.get() or '1' == str(eff_env.get('HARNESS_RECEIPT_SUPPRESS') or '').strip() or '1' == str(eff_env.get('HARNESS_TEST_IN_WORKER') or '').strip() or str(eff_env.get('PYTEST_CURRENT_TEST') or '').strip() or str(eff_env.get('PYTEST_XDIST_WORKER') or '').strip() or in_test_mod)
		return r
	# @used-by :meth:`Df.Harness.Gate.LandedRepoResolutionSpecification.LandedRepoResolutionSpecification.__collect_cleanup()`
	# @used-by :meth:`Df.Harness.Gate.LandedRepoResolutionSpecification.LandedRepoResolutionSpecification.__collect_removal_cleanup()`
	# @used-by :meth:`Df.Harness.Gate.LandedRepoResolutionSpecification.LandedRepoResolutionSpecification.__issue_write_ts()`
	# @used-by :meth:`Df.Harness.Gate.LandedRepoResolutionSpecification.LandedRepoResolutionSpecification.__record_ts()`
	# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.read_unresolved()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.__receipts_require_replay()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstReceiptReconciler.IssueFirstReceiptReconciler.__dp_match()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstReceiptReconciler.IssueFirstReceiptReconciler.__match_command_event()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstReceiptReconciler.IssueFirstReceiptReconciler.load_and_apply()`
	# @used-by :meth:`Df.Harness.Perf.LandTimeoutIncidentDetector.LandTimeoutIncidentDetector.is_cleared_by_receipt()`
	# @used-by :meth:`Df.Harness.Receipt.AuxTddReceiptAdapter.AuxTddReceiptAdapter.__apply_wc_group()`
	# @used-by :meth:`Df.Harness.Receipt.AuxTddReceiptAdapter.AuxTddReceiptAdapter.__project_cleanup_receipt()`
	# @used-by :meth:`Df.Harness.Receipt.ReceiptEventAdapter.ReceiptEventAdapter.__resolve_subagent_step()`
	# @used-by :meth:`Df.Harness.Receipt.ReceiptEventAdapter.ReceiptEventAdapter.__resolve_tdd_step()`
	# @used-by :meth:`Df.Harness.Receipt.ReceiptEventAdapter.ReceiptEventAdapter.__sorted_step_ts()`
	# @used-by :meth:`Df.Harness.Receipt.ReceiptEventAdapter.ReceiptEventAdapter.merge_issue_first_events()`
	# @used-by :meth:`Df.Harness.Tdd.TddCheckpointProjection.TddCheckpointProjection.__delta_rec_needs_replay()`
	# @used-by :meth:`Df.Harness.Tdd.TddCheckpointProjection.TddCheckpointProjection.__receipts_require_replay()`
	# @used-by :meth:`ExecutionReceiptRepository.__matches_filters()`
	# @used-by :meth:`ExecutionReceiptRepository.query()`
	# @used-by tests/61–80/66.py::T66::t15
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
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :mod:`Df.Harness.Receipt.ReceiptEventAdapter`
	@staticmethod
	def collect_target_paths(cwd: str | Path | None, events: Sequence[Mapping[str, Any]]=(), *, payload: Mapping[str, Any] | None=None) -> tuple[Path, ...]:
		from Df.Harness.Receipt.CrossRepoReceiptLocator import CrossRepoReceiptLocator
		return CrossRepoReceiptLocator.collect_target_paths(cwd, events, payload=payload)
	# @used-by :meth:`Df.Harness.Gate.LandedRepoResolutionSpecification.LandedRepoResolutionSpecification.__resolve_channels()`
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.__has_open_owned_receipt()`
	# @used-by :meth:`Df.Harness.Gate.SelfRepairContextSpecification.SelfRepairContextSpecification.__has_open_harness_issue()`
	# @used-by :meth:`Df.Harness.Git.WorktreePathResolver.WorktreePathResolver.__receipt_main_repo()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__antigravity_receipt_turn()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolReceipt.IssueFirstPreToolReceipt.__build_call_data()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstReceiptReconciler.IssueFirstReceiptReconciler.load_and_apply()`
	# @used-by :meth:`Df.Harness.Issue.ParentRequirementSpecification.ParentRequirementSpecification.__collect_receipt_issues()`
	# @used-by :meth:`Df.Harness.Perf.LandTimeoutIncidentDetector.LandTimeoutIncidentDetector.is_cleared_by_receipt()`
	# @used-by :meth:`Df.Harness.Receipt.ReceiptEventAdapter.ReceiptEventAdapter.load_issue_receipts()`
	# @used-by :meth:`Df.Harness.Receipt.ReceiptEventAdapter.ReceiptEventAdapter.load_tdd_receipts()`
	# @used-by tests/101–120/109.py::T109::t10
	# @used-by tests/101–120/111.py::T111::t1
	# @used-by tests/101–120/119.py::T119::t12
	# @used-by tests/101–120/119.py::T119::t2
	# @used-by tests/121–140/139.py::T139::t5
	# @used-by tests/61–80/68.py::T68::t12
	# @used-by tests/61–80/68.py::T68::t13
	# @used-by tests/61–80/68.py::T68::t4
	# @used-by tests/61–80/68.py::T68::t6
	# @used-by tests/61–80/68.py::T68::t8
	# @used-by tests/61–80/68.py::T68::t9
	@classmethod
	def query(cls, *, turns_dir: str | Path | Sequence[str | Path] | None=None, target_path: str | Path | Sequence[str | Path] | None=None, kind: str | None=None, kinds: Collection[str] | None=None, conversation_id: str | None=None, actor_conversation_id: str | None=None, turn_key: str | None=None, start_ts: str | float | None=None, end_ts: str | float | None=None, env: Mapping[str, str] | None=None) -> list[dict[str, Any]]:
		# 2026-12-28
		# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
		# https://github.com/dmitry-ai/harness/issues/1107
		from Df.Harness.Receipt.CrossRepoReceiptLocator import CrossRepoReceiptLocator
		tdirs = CrossRepoReceiptLocator.resolve_tagged_turns_dirs(turns_dir, target_path, env=env)
		r: list[dict[str, Any]] = []
		if tdirs:
			filters = {'actor_cid': str(actor_conversation_id).strip().lower() if actor_conversation_id else None, 'cid': str(conversation_id).strip().lower() if conversation_id else None, 'end_ts': cls.parse_iso_ts(end_ts), 'kind': kind, 'kinds': frozenset(kinds) if None is not kinds else None, 'match_fn': cls.__matches_filters, 'read_fn': cls.__read_records_cached, 'start_ts': cls.parse_iso_ts(start_ts), 'turn_key': str(turn_key).strip().lower() if turn_key else None}
			r = CrossRepoReceiptLocator.query_aggregated(cls, tdirs, filters)
		return r
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__record_one_receipt()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCleaner.WorktreeCleaner.cleanup()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__record_land_receipt()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPostToolReceipt.IssueFirstPostToolReceipt.record_post_tool_delta()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolReceipt.IssueFirstPreToolReceipt.__persist_allowed()`
	# @used-by :meth:`Df.Harness.Receipt.PytestReceiptPlugin.PytestReceiptPlugin.pytest_sessionfinish()`
	# @used-by :meth:`Df.Harness.Tdd.WriteClassificationReceipt.WriteClassificationReceipt.record_allowed_write()`
	# @used-by :meth:`Df.Harness.TestRunner.ParallelRunner.ParallelRunner.__emit_test_receipt()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__emit_receipt()`
	# @used-by :meth:`Df.Harness.TestRunner.WatchdogRunner.WatchdogRunner.__emit_fallback_receipt()`
	# @used-by :meth:`ExecutionReceiptRepository.record_issue_action()`
	# @used-by tests/61–80/63.py::T63::t14
	# @used-by tests/61–80/63.py::T63::t19
	# @used-by tests/61–80/63.py::T63::t2
	@classmethod
	def record(cls, kind: str, data: dict[str, Any], *, target_path: str | Path | None=None, turns_dir: str | Path | None=None, conversation_id: str | None=None, actor_conversation_id: str | None=None, platform: str | None=None, turn_key: str | None=None, env: Mapping[str, str] | None=None, from_runner: bool=False, skip_session_lookup: bool=False) -> dict[str, Any] | None:
		eff_env = os.environ if None is env else env
		r: dict[str, Any] | None = None
		if not cls.is_suppressed(explicit_turns_dir=turns_dir, env=eff_env, from_runner=from_runner):
			tdir = cls.resolve_turns_dir(target_path, explicit_turns_dir=turns_dir, env=eff_env)
			if None is not tdir and tdir.is_dir():
				if skip_session_lookup:
					prim_s = str(conversation_id or '').strip()
					plat, primary_cid, actor_cid = (str(platform or '').strip().lower(), prim_s, str(actor_conversation_id or prim_s).strip())
				else:
					plat, primary_cid, actor_cid = cls.__resolve_session_identity(conversation_id, eff_env)
				eff_tk = str(turn_key).strip() if turn_key else (cls.__find_open_turn_key(tdir, primary_cid) or '')
				now_dt = datetime.now(timezone.utc)
				# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
				eff_data = cls.__enrich_test_started_ts(kind, data, eff_env, now_dt)
				rec: dict[str, Any] = {'ts': now_dt.isoformat(), 'kind': kind, 'platform': plat, 'conversation_id': primary_cid, 'actor_conversation_id': actor_cid, 'turn_key': eff_tk or None, 'pid': os.getpid(), 'argv': list(sys.argv), 'orig_argv': list(getattr(sys, 'orig_argv', ())), 'xoptions': {str(k): v for k, v in getattr(sys, '_xoptions', {}).items()}, **eff_data}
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
	# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.__receipt_turns_dirs()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__record_one_receipt()`
	# @used-by :meth:`Df.Harness.Git.LandAttemptLedger.LandAttemptLedger.__resolve_turns_dir()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__record_land_receipt()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__turn_hygiene_preflight()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolReceipt.IssueFirstPreToolReceipt.__resolve_identity()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolReceipt.IssueFirstPreToolReceipt.__shell_ctx()`
	# @used-by :meth:`Df.Harness.Issue.ParentRequirementSpecification.ParentRequirementSpecification.__resolve_turn_roots()`
	# @used-by :meth:`Df.Harness.Receipt.CrossRepoReceiptLocator.CrossRepoReceiptLocator.__resolve_one_target()`
	# @used-by :meth:`Df.Harness.Receipt.CrossRepoReceiptLocator.CrossRepoReceiptLocator.resolve_tagged_turns_dirs()`
	# @used-by :meth:`Df.Harness.Tdd.WriteClassificationReceipt.WriteClassificationReceipt.__resolve_turns_dir()`
	# @used-by :meth:`ExecutionReceiptRepository.has_run_id()`
	# @used-by :meth:`ExecutionReceiptRepository.record()`
	# @used-by tests/241–260/241.py
	# @used-by tests/241–260/260.py::T260::t14
	# @used-by tests/61–80/63.py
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
	# 2026-12-13 "Eliminate redundant OpenCode PreToolUse scanning and outcome regex overhead": https://github.com/dmitry-ai/harness/issues/698
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.run()`
	@classmethod
	@contextmanager
	def scoped_read_cache(cls) -> Iterator[None]:
		tok = cls.__SCOPED_READ_CACHE.set({}) if None is cls.__SCOPED_READ_CACHE.get() else None
		try:
			yield
		finally:
			if None is not tok:
				cls.__SCOPED_READ_CACHE.reset(tok)
	# @used-by :meth:`Df.Harness.Receipt.PytestReceiptPlugin.PytestReceiptPlugin.pytest_runtest_setup()`
	@classmethod
	@contextmanager
	def suppress_context(cls) -> Iterator[None]:
		tok = cls.__SUPPRESS.set(True)
		try:
			yield
		finally:
			cls.__SUPPRESS.reset(tok)
