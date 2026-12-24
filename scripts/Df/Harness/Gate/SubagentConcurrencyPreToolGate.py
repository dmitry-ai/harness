# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-21 "Enforce subagent concurrency cap and quota pacing guard": https://github.com/dmitry-ai/harness/issues/810
from __future__ import annotations
from collections.abc import Callable, Mapping
from datetime import datetime
from pathlib import Path
from typing import Any
import json
import re
import time
class SubagentConcurrencyPreToolGate:
	NAME = 'SUBAGENT-CONCURRENCY-GATE'
	PRIORITY = 47
	# 2026-12-22 "Implement cross-platform code-worker role and quota-gated flat orchestration": https://github.com/dmitry-ai/harness/issues/820
	TOOLS = frozenset({'invoke_subagent', 'subagent'})
	__DEFAULTS: dict[str, Any] = {
		'enforce_weekly_uniform_pacing': True,
		# 2026-12-23 "Retire policy-verifier role manifests and pre-tool filters": https://github.com/dmitry-ai/harness/issues/857
		'exempt_agent_types': ('af-worker', 'arch-auditor', 'arch-strategist', 'browser', 'upwork-aa', 'upwork-af'),
		'max_concurrent_workers': 2,
		'min_parallel_quota_fraction': 0.25,
		'quota_cache_ttl_seconds': 60.0,
		'ramp_window_seconds': 15.0,
		# 2026-12-24 "Raise hook watchdog budget with worktree self-repair allowlist and fast watchdog tests": https://github.com/dmitry-ai/harness/issues/879
		'self_repair_max_concurrent_workers': 1,
		'self_repair_min_5h_fraction': 0.10,
		'self_repair_min_weekly_fraction': 0.05,
		'self_repair_repo': 'dmitry-ai/harness',
		'weekly_pacing_tolerance': 0.0,
		'weekly_window_seconds': 604800.0,
	}
	__SAFE_ID_RE = re.compile(r'[^A-Za-z0-9_.-]+')
	# @used-by :func:`agent_tools.gates.subagent_concurrency.check()`
	# @used-by :meth:`test_arch_m92_wt5_code_worker_role.ArchM92Wt5CodeWorkerRoleTests.test_05_opencode_subagent_code_worker_enforces_subagent_concurrency_gate()`
	# @used-by :meth:`test_subagent_concurrency_pretool_gate.SubagentConcurrencyPreToolGateTests.test_01_exempt_auditors_and_upwork_reviewers_always_allowed()`
	# @used-by :meth:`test_subagent_concurrency_pretool_gate.SubagentConcurrencyPreToolGateTests.test_02_quota_5h_floor_and_weekly_uniform_pacing_block_workers()`
	# @used-by :meth:`test_subagent_concurrency_pretool_gate.SubagentConcurrencyPreToolGateTests.test_03_same_step_burst_ramp_and_running_count_enforce_max_concurrent()`
	# @used-by :meth:`test_subagent_concurrency_pretool_gate.SubagentConcurrencyPreToolGateTests.test_04_quota_cache_ttl_and_fail_open_when_daemon_unavailable()`
	# @used-by :meth:`test_subagent_concurrency_pretool_gate.SubagentConcurrencyPreToolGateTests.test_06_r1_sqlite_live_children_flat_and_paired_weekly_buckets_locator_and_runtime_exempt()`
	# @used-by :meth:`test_subagent_concurrency_pretool_gate.SubagentConcurrencyPreToolGateTests.test_07_stateless_research_payload_avoids_live_daemon_and_review_prompt_import()`
	# @used-by :meth:`test_watchdog_worktree_self_repair_and_quota.WatchdogWorktreeSelfRepairAndQuotaTests.test_04_subagent_concurrency_harness_self_repair_quota_carveout()`
	def __init__(self, *, now_fn: Callable[[], float] | None=None, policy_override: Mapping[str, Any] | None=None, quota_fn: Callable[[], Mapping[str, Any] | None] | None=None, running_fn: Callable[[dict, str], int] | None=None) -> None:
		self.__now_fn = now_fn or time.time
		self.__policy_override = policy_override
		self.__quota_fn = quota_fn
		self.__running_fn = running_fn
	# 2026-12-24 "Raise hook watchdog budget with worktree self-repair allowlist and fast watchdog tests": https://github.com/dmitry-ai/harness/issues/879
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__has_harness_self_repair_context()`
	@classmethod
	def __active_turn_start_ts(cls, turns_dir: Path, cid: str) -> float | None:
		from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES
		cid_low, r = (cid.lower(), None)
		for tf in sorted(turns_dir.glob('*.json'), key=lambda p: p.stat().st_mtime_ns, reverse=True):
			if tf.name.endswith(AUX_TURN_SUFFIXES):
				continue
			obj = cls.__read_json_dict(tf)
			if 'open' == obj.get('status') and str(obj.get('conversation_id') or '').strip().lower() == cid_low:
				r = cls.__parse_iso_ts(obj.get('started_at') or obj.get('created_at'))
				break
		return r
	# @used-by :meth:`SubagentConcurrencyPreToolGate.check()`
	def __check_and_record_ramp(self, turns_dir: Path | None, cid: str, requested: int, running: int, policy: dict[str, Any]) -> str | None:
		cap, win, now = (int(policy['max_concurrent_workers']), float(policy['ramp_window_seconds']), float(self.__now_fn()))
		safe = self.__safe_cid(cid)
		if None is turns_dir or (not safe):
			r: str | None = self.__format_cap_err(running, requested, cap) if cap < running + requested else None
		else:
			fp = turns_dir / 'subagent-concurrency' / f'{safe}-worker-ramp.json'
			try:
				r = self.__update_ramp_file(fp, safe, requested, running, cap, win, now)
			except (OSError, TimeoutError, ValueError):
				r = self.__format_cap_err(running, requested, cap) if cap < running + requested else None
		return r
	# @used-by :meth:`SubagentConcurrencyPreToolGate.check()`
	def __check_quota(self, turns_dir: Path | None, cid: str, policy: dict[str, Any]) -> tuple[str | None, bool]:
		q = self.__load_quota(turns_dir, float(policy['quota_cache_ttl_seconds']))
		r, used_sr = (None, False)
		if isinstance(q, Mapping):
			rem_5h, wk_pairs = self.__extract_buckets(q)
			floor_5h = float(policy['min_parallel_quota_fraction'])
			if None is not rem_5h and floor_5h > rem_5h:
				r = f'Subagent worker spawn blocked: 5h quota remaining is {rem_5h * 100:.1f}% (< {floor_5h * 100:.0f}% floor); execute sequentially in parent warm cache.'
			elif policy['enforce_weekly_uniform_pacing'] and wk_pairs:
				r = self.__check_weekly_pairs(wk_pairs, policy)
			if None is not r and self.__has_harness_self_repair_context(cid, turns_dir, policy):
				sr_err = self.__check_self_repair_quota(rem_5h, wk_pairs, policy)
				r, used_sr = (sr_err, None is sr_err)
		return (r, used_sr)
	# 2026-12-24 "Raise hook watchdog budget with worktree self-repair allowlist and fast watchdog tests": https://github.com/dmitry-ai/harness/issues/879
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__check_quota()`
	@staticmethod
	def __check_self_repair_quota(rem_5h: float | None, wk_pairs: list[tuple[float, float]], policy: Mapping[str, Any]) -> str | None:
		floor_5h, floor_wk = (float(policy['self_repair_min_5h_fraction']), float(policy['self_repair_min_weekly_fraction']))
		rem_wk = min((p[0] for p in wk_pairs)) if wk_pairs else None
		if None is not rem_5h and floor_5h > rem_5h:
			r: str | None = f'Subagent HARNESS_SELF_REPAIR blocked: 5h quota remaining is {rem_5h * 100:.1f}% (< {floor_5h * 100:.0f}% floor).'
		elif None is not rem_wk and floor_wk > rem_wk:
			r = f'Subagent HARNESS_SELF_REPAIR blocked: weekly quota remaining is {rem_wk * 100:.1f}% (< {floor_wk * 100:.0f}% floor).'
		else:
			r = None
		return r
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__check_quota()`
	def __check_weekly_pairs(self, pairs: list[tuple[float, float]], policy: dict[str, Any]) -> str | None:
		now = float(self.__now_fn())
		win_s = max(1.0, float(policy['weekly_window_seconds']))
		tol = float(policy['weekly_pacing_tolerance'])
		worst: tuple[float, float, float] | None = None
		for rem_wk, reset_ts in pairs:
			time_rem = max(0.0, min(1.0, (reset_ts - now) / win_s))
			slack = rem_wk - time_rem
			if slack < -tol and (None is worst or slack < worst[0]):
				worst = (slack, rem_wk, time_rem)
		if None is worst:
			r: str | None = None
		else:
			pace = (1.0 - worst[1]) / max(0.001, 1.0 - worst[2])
			r = f'Subagent worker spawn blocked: weekly quota burn exceeds uniform pace ({worst[1] * 100:.1f}% remaining vs {worst[2] * 100:.1f}% of week remaining; {pace:.2f}x uniform pace); execute sequentially in parent warm cache.'
		return r
	# 2026-12-22 "Implement cross-platform code-worker role and quota-gated flat orchestration": https://github.com/dmitry-ai/harness/issues/820
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__count_running()`
	@staticmethod
	def __count_opencode_running(db_raw: Any, cid: str) -> int:
		r = 0
		if isinstance(db_raw, (str, Path)) and str(db_raw).strip() and (db_p := Path(db_raw)).is_file():
			import sqlite3
			from contextlib import closing
			try:
				with closing(sqlite3.connect(f'file:{db_p.as_posix()}?mode=ro', uri=True, timeout=0.5)) as conn:
					row = conn.execute("SELECT COUNT(*) FROM session_v2 s WHERE s.parent_id=? AND NOT EXISTS (SELECT 1 FROM session_message m WHERE m.session_id=s.id AND m.type='idle' AND m.seq=(SELECT MAX(m2.seq) FROM session_message m2 WHERE m2.session_id=s.id))", (cid,)).fetchone()
					r = int(row[0]) if None is not row and row[0] else 0
			except (OSError, sqlite3.Error, ValueError):
				r = 0
		return r
	# @used-by :meth:`SubagentConcurrencyPreToolGate.check()`
	def __count_running(self, payload: dict, cid: str, t_path: Path | None) -> int:
		if None is not self.__running_fn:
			r = max(0, int(self.__running_fn(payload, cid)))
		elif not cid:
			r = 0
		elif payload.get('dbPath'):
			r = self.__count_opencode_running(payload.get('dbPath'), cid)
		elif None is t_path:
			r = 0
		else:
			from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
			from Df.Harness.lib.hook_subagent_ops import dfh_is_row_running, dfh_query_summary_children
			be = HookWorkspaceLocator.active_backend(t_path, None)
			db_p = (be / 'conversation_summaries.db') if None is not be else None
			rows = dfh_query_summary_children(db_p, cid) if None is not db_p else None
			r = sum((1 for row in (rows or ()) if dfh_is_row_running(row)))
		return r
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__load_quota()`
	@staticmethod
	def __default_quota_query() -> Mapping[str, Any] | None:
		try:
			from Df.Harness.Platform.Antigravity.DaemonQuotaClient import DaemonQuotaClient
			r: Mapping[str, Any] | None = DaemonQuotaClient(timeout=0.5).run()
		except (ImportError, OSError, RuntimeError, ValueError):
			r = None
		return r
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__check_quota()`
	@classmethod
	def __extract_buckets(cls, q: Mapping[str, Any]) -> tuple[float | None, list[tuple[float, float]]]:
		rem_5h: float | None = None
		wk_pairs: list[tuple[float, float]] = []
		for b in cls.__iter_quota_buckets(q):
			win, bid = (str(b.get('window') or '').lower(), str(b.get('bucketId') or '').lower())
			fval = cls.__parse_frac(b.get('remainingFraction'))
			if '5h' == win or '5h' in bid:
				rem_5h = cls.__min_opt(rem_5h, fval)
			elif 'weekly' == win or 'weekly' in bid:
				rts = cls.__parse_iso_ts(b.get('resetTime'))
				if None is not fval and None is not rts:
					wk_pairs.append((fval, rts))
		return (rem_5h, wk_pairs)
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__check_and_record_ramp()`
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__update_ramp_file()`
	@staticmethod
	def __format_cap_err(active: int, requested: int, cap: int) -> str:
		return f'Subagent worker burst blocked: {active} active + {requested} requested exceeds max_concurrent_workers={cap}; execute sequentially in parent warm cache or keep concurrent workers <= {cap}.'
	# 2026-12-24 "Raise hook watchdog budget with worktree self-repair allowlist and fast watchdog tests": https://github.com/dmitry-ai/harness/issues/879
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__check_quota()`
	@classmethod
	def __has_harness_self_repair_context(cls, cid: str, turns_dir: Path | None, policy: Mapping[str, Any]) -> bool:
		r = False
		if cid and None is not turns_dir:
			from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
			from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
			start_ts = cls.__active_turn_start_ts(turns_dir, cid)
			if any((rec.get('decision') in ('timeout_deny', 'timeout_self_repair_allow') for rec in HookTimingLogRepository().query(conversation_id=cid, start_ts=start_ts))):
				target = str(policy.get('self_repair_repo') or 'dmitry-ai/harness').strip().lower()
				opened: set[int] = set()
				for rec in ExecutionReceiptRepository.query(turns_dir=turns_dir, kind='issue_action', conversation_id=cid):
					if target == str(rec.get('repo') or '').strip().lower() and int is type(num := rec.get('number')):
						act, st = (str(rec.get('action') or '').strip().lower(), str(rec.get('state') or '').strip().lower())
						if 'close' == act or 'closed' == st:
							opened.discard(num)
						elif act in ('create', 'fetch'):
							opened.add(num)
				r = bool(opened)
		return r
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__iter_non_exempt_workers()`
	@classmethod
	def __is_exempt_reviewer(cls, item: Mapping[str, Any]) -> bool:
		r = False
		tname = cls.__item_agent_type(item)
		prompt_l = str(item.get('Prompt') or item.get('prompt') or '').lower()
		if 'arch-auditor' == tname or ('self' == tname and ('review-input' in prompt_l or '-inputs.json' in prompt_l)):
			from Df.Harness.Gate.ReviewPromptPreToolGate import ReviewPromptPreToolGate
			r = None is not ReviewPromptPreToolGate.classify_review_kind(dict(item))
		return r
	# 2026-12-22 "Implement cross-platform code-worker role and quota-gated flat orchestration": https://github.com/dmitry-ai/harness/issues/820
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__is_exempt_reviewer()`
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__iter_non_exempt_workers()`
	@staticmethod
	def __item_agent_type(item: Mapping[str, Any]) -> str:
		return str(item.get('TypeName') or item.get('subagent_type') or item.get('agent') or '').strip()
	# @used-by :meth:`SubagentConcurrencyPreToolGate.check()`
	@classmethod
	def __iter_non_exempt_workers(cls, args: Mapping[str, Any], exempt: frozenset[str], *, tool_name: str='invoke_subagent') -> list[dict[str, Any]]:
		from Df.Harness.Receipt.WorkerRoleClassifier import WorkerRoleClassifier
		raw_subs = args.get('Subagents')
		if isinstance(raw_subs, str):
			try:
				subs = json.loads(raw_subs)
			except ValueError:
				subs = []
		else:
			subs = raw_subs if isinstance(raw_subs, list) and raw_subs else [args]
		plat = 'opencode' if 'subagent' == tool_name else 'antigravity'
		return [it for it in subs if isinstance(it, dict) and ((tname := cls.__item_agent_type(it)) not in exempt or WorkerRoleClassifier.is_builder_agent(tname, platform=plat)) and (not cls.__is_exempt_reviewer(it))]
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__extract_buckets()`
	@staticmethod
	def __iter_quota_buckets(q: Mapping[str, Any]) -> list[Mapping[str, Any]]:
		summary = q.get('quota_summary') if isinstance(q.get('quota_summary'), Mapping) else q
		resp = summary.get('response') if isinstance(summary.get('response'), Mapping) else summary
		out = [b for b in (resp.get('buckets') or ()) if isinstance(b, Mapping)]
		for grp in (resp.get('groups') or ()) if isinstance(resp.get('groups'), list) else ():
			if isinstance(grp, Mapping):
				out.extend((b for b in (grp.get('buckets') or ()) if isinstance(b, Mapping)))
		return out
	# @used-by :meth:`SubagentConcurrencyPreToolGate.check()`
	def __load_policy(self) -> dict[str, Any]:
		pol = dict(self.__DEFAULTS)
		rt_path = Path(__file__).resolve().parents[4] / 'runtime.json'
		rt_data = self.__read_json_dict(rt_path)
		if isinstance(rt_data.get('delegation_policy'), Mapping):
			pol.update(rt_data['delegation_policy'])
		if isinstance(self.__policy_override, Mapping):
			pol.update(self.__policy_override)
		return pol
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__check_quota()`
	def __load_quota(self, turns_dir: Path | None, ttl_s: float) -> Mapping[str, Any] | None:
		now = float(self.__now_fn())
		cache_p = (turns_dir / 'subagent-concurrency' / 'quota-cache.json') if None is not turns_dir else None
		cached = self.__read_json_dict(cache_p) if None is not cache_p else {}
		ts = cached.get('fetched_at')
		if isinstance(ts, (int, float)) and ttl_s >= now - float(ts) >= 0.0 and isinstance(cached.get('data'), Mapping):
			r: Mapping[str, Any] | None = cached['data']
		else:
			q_fn = self.__quota_fn or self.__default_quota_query
			r = q_fn()
			if None is not cache_p and isinstance(r, Mapping):
				try:
					from Df.Harness.lib.storage import dfh_replace_bytes
					cache_p.parent.mkdir(parents=True, exist_ok=True)
					dfh_replace_bytes(cache_p, (json.dumps({'data': dict(r), 'fetched_at': now}, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
				except OSError:
					pass
		return r
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__extract_buckets()`
	@staticmethod
	def __min_opt(cur: float | None, val: float | None) -> float | None:
		if None is val:
			r = cur
		else:
			r = val if None is cur else min(cur, val)
		return r
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__extract_buckets()`
	@staticmethod
	def __parse_frac(raw: Any) -> float | None:
		return float(raw) if isinstance(raw, (int, float)) and (not isinstance(raw, bool)) else None
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__active_turn_start_ts()`
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__extract_buckets()`
	@staticmethod
	def __parse_iso_ts(raw: Any) -> float | None:
		s = str(raw or '').strip()
		r: float | None = None
		if s:
			try:
				r = datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp()
			except ValueError:
				r = None
		return r
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__active_turn_start_ts()`
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__load_policy()`
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__load_quota()`
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__update_ramp_file()`
	@staticmethod
	def __read_json_dict(fp: Path) -> dict[str, Any]:
		r: dict[str, Any] = {}
		if fp.is_file():
			try:
				raw = json.loads(fp.read_text(encoding='utf-8'))
				if isinstance(raw, dict):
					r = raw
			except (OSError, ValueError):
				r = {}
		return r
	# @used-by :meth:`SubagentConcurrencyPreToolGate.check()`
	@staticmethod
	def __resolve_session_context(p_map: dict) -> tuple[str, Path | None, Path | None]:
		if not any((p_map.get(k) for k in ('conversationId', 'sessionId', 'cwd', 'dbPath', 'transcriptPath', 'workspacePaths'))):
			r: tuple[str, Path | None, Path | None] = ('', None, None)
		else:
			from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
			cid, _, t_path, turns_pair = HookWorkspaceLocator.resolve_payload_workspace(p_map)
			r = (cid or str(p_map.get('sessionId') or p_map.get('conversationId') or '').strip(), t_path, turns_pair[1] if None is not turns_pair else None)
		return r
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__check_and_record_ramp()`
	@classmethod
	def __safe_cid(cls, cid: str) -> str:
		raw = str(cid or '').strip()
		return cls.__SAFE_ID_RE.sub('-', raw).strip('-.')[:64] if raw else ''
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__check_and_record_ramp()`
	def __update_ramp_file(self, fp: Path, cid: str, requested: int, running: int, cap: int, win: float, now: float) -> str | None:
		from Df.Harness.lib.storage import dfh_locked, dfh_replace_bytes
		fp.parent.mkdir(parents=True, exist_ok=True)
		r: str | None = None
		with dfh_locked(fp.with_suffix('.lock'), timeout=1.0):
			cur = self.__read_json_dict(fp)
			recent = [float(t) for t in (cur.get('timestamps') or ()) if isinstance(t, (int, float)) and win >= now - float(t) >= 0.0]
			active = max(running, len(recent))
			if cap < active + requested:
				r = self.__format_cap_err(active, requested, cap)
			else:
				recent.extend((now for _ in range(requested)))
				dfh_replace_bytes(fp, (json.dumps({'conversation_id': cid, 'timestamps': recent}, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
		return r
	# @used-by :func:`agent_tools.gates.subagent_concurrency.check()`
	# @used-by :meth:`test_arch_m92_wt5_code_worker_role.ArchM92Wt5CodeWorkerRoleTests.test_05_opencode_subagent_code_worker_enforces_subagent_concurrency_gate()`
	# @used-by :meth:`test_subagent_concurrency_pretool_gate.SubagentConcurrencyPreToolGateTests.test_01_exempt_auditors_and_upwork_reviewers_always_allowed()`
	# @used-by :meth:`test_subagent_concurrency_pretool_gate.SubagentConcurrencyPreToolGateTests.test_02_quota_5h_floor_and_weekly_uniform_pacing_block_workers()`
	# @used-by :meth:`test_subagent_concurrency_pretool_gate.SubagentConcurrencyPreToolGateTests.test_03_same_step_burst_ramp_and_running_count_enforce_max_concurrent()`
	# @used-by :meth:`test_subagent_concurrency_pretool_gate.SubagentConcurrencyPreToolGateTests.test_04_quota_cache_ttl_and_fail_open_when_daemon_unavailable()`
	# @used-by :meth:`test_subagent_concurrency_pretool_gate.SubagentConcurrencyPreToolGateTests.test_06_r1_sqlite_live_children_flat_and_paired_weekly_buckets_locator_and_runtime_exempt()`
	# @used-by :meth:`test_subagent_concurrency_pretool_gate.SubagentConcurrencyPreToolGateTests.test_07_stateless_research_payload_avoids_live_daemon_and_review_prompt_import()`
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r: str | None = None
		# 2026-12-22 "Implement cross-platform code-worker role and quota-gated flat orchestration": https://github.com/dmitry-ai/harness/issues/820
		if name in self.TOOLS and isinstance(args, Mapping):
			pol = self.__load_policy()
			exempt = frozenset((str(x) for x in (pol.get('exempt_agent_types') or ())))
			workers = self.__iter_non_exempt_workers(args, exempt, tool_name=name)
			if workers:
				p_map = payload if isinstance(payload, dict) else {}
				cid, t_path, tdir = self.__resolve_session_context(p_map)
				used_sr = False
				if None is not self.__quota_fn or cid or None is not tdir:
					r, used_sr = self.__check_quota(tdir, cid, pol)
				if None is r:
					eff_pol = {**pol, 'max_concurrent_workers': int(pol['self_repair_max_concurrent_workers'])} if used_sr else pol
					r = self.__check_and_record_ramp(tdir, cid, len(workers), self.__count_running(p_map, cid, t_path), eff_pol)
		return r