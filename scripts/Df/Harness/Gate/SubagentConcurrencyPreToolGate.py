# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-21 "Enforce subagent concurrency cap and quota pacing guard": https://github.com/dmitry-ai/harness/issues/810
from __future__ import annotations
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any
# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
from Df.Harness.Gate.QuotaCachePolicy import QuotaCachePolicy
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
		# 2026-12-30
		# "Enforce quota-gated ORACLE concurrency and upwork-aa role classification":
		# https://github.com/dmitry-ai/harness/issues/1353
		'exempt_agent_types': ('arch-auditor', 'arch-strategist', 'browser', 'research', 'upwork-aa'),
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
	# @used-by tests/161–180/171.py::T171::t6
	# @used-by tests/161–180/171.py::T171::t7
	# @used-by tests/1–20/11.py::T11::t1
	# @used-by tests/1–20/11.py::T11::t11
	# @used-by tests/1–20/11.py::T11::t13
	# @used-by tests/1–20/11.py::T11::t14
	# @used-by tests/1–20/11.py::T11::t2
	# @used-by tests/1–20/11.py::T11::t3
	# @used-by tests/1–20/11.py::T11::t6
	# @used-by tests/1–20/11.py::T11::t7
	# @used-by tests/1–20/11.py::T11::t8
	# @used-by tests/1–20/11.py::T11::t9
	def __init__(self, *, now_fn: Callable[[], float] | None=None, policy_override: Mapping[str, Any] | None=None, quota_fn: Callable[[], Mapping[str, Any] | None] | None=None, running_fn: Callable[[dict, str], int] | None=None) -> None:
		self.__now_fn = now_fn or time.time
		self.__policy_override = policy_override
		self.__quota_fn = quota_fn
		self.__running_fn = running_fn
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__check_workers()`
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
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__check_workers()`
	def __check_quota(self, turns_dir: Path | None, cid: str, policy: dict[str, Any], *, workers: list[dict[str, Any]], p_map: Mapping[str, Any], t_path: Path | None, tool_name: str) -> tuple[str | None, bool, bool]:
		# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
		be = self.__resolve_backend(p_map, t_path)
		# 2026-12-30
		# "Enforce quota-gated ORACLE concurrency and upwork-aa role classification":
		# https://github.com/dmitry-ai/harness/issues/1353
		r, used_sr, quota_ok = (None, False, False)
		if None is not self.__quota_fn or QuotaCachePolicy.is_antigravity_session(p_map, be, t_path, tool_name):
			inst_key = QuotaCachePolicy.resolve_instance_key(backend=be, instance=p_map.get('instance'), transcript_path=t_path, db_path=p_map.get('dbPath'))
			q = self.__load_quota(turns_dir, float(policy['quota_cache_ttl_seconds']), inst_key, be)
			if isinstance(q, Mapping):
				r, used_sr, quota_ok = self.__evaluate_quota_payload(q, turns_dir, cid, inst_key, policy, workers=workers, p_map=p_map, t_path=t_path, tool_name=tool_name)
		return (r, used_sr, quota_ok)
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__check_quota()`
	def __evaluate_quota_payload(self, q: Mapping[str, Any], turns_dir: Path | None, cid: str, inst_key: str, policy: dict[str, Any], *, workers: list[dict[str, Any]], p_map: Mapping[str, Any], t_path: Path | None, tool_name: str) -> tuple[str | None, bool, bool]:
		parent_fam = QuotaCachePolicy.resolve_parent_model_family(p_map, t_path=t_path)
		fam = QuotaCachePolicy.resolve_model_family(workers, p_map, t_path=t_path)
		rem_5h, wk_pairs = QuotaCachePolicy.extract_buckets(q, model_family=fam)
		r, used_sr = (self.__evaluate_regular_quota(rem_5h, wk_pairs, policy), False)
		if None is not r:
			# 2026-12-27
			# "Expand Harness self-repair pacing bypass to active gate blockers":
			# https://github.com/dmitry-ai/harness/issues/1108
			from Df.Harness.Gate.SelfRepairContextSpecification import SelfRepairContextSpecification
			sr_err = QuotaCachePolicy.check_emergency_floors(rem_5h, wk_pairs, policy)
			piv_ts = QuotaCachePolicy.active_pivot_recorded_at(turns_dir, cid, workers, tool_name=tool_name)
			if None is sr_err and (None is not piv_ts or SelfRepairContextSpecification.has_self_repair_context(cid, turns_dir, policy)):
				r, used_sr = (None, True)
			elif None is not piv_ts:
				QuotaCachePolicy.record_pivot_breach(turns_dir, cid, inst_key, pivot_recorded_at=piv_ts, parent_family=parent_fam, workers=workers, data=q, now_ts=float(self.__now_fn()))
		# 2026-12-30
		# "Enforce quota-gated ORACLE concurrency and upwork-aa role classification":
		# https://github.com/dmitry-ai/harness/issues/1353
		quota_ok = None is r and (not used_sr) and (None is not rem_5h or bool(wk_pairs))
		return (r, used_sr, quota_ok)
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__evaluate_quota_payload()`
	def __evaluate_regular_quota(self, rem_5h: float | None, wk_pairs: list[tuple[float, float]], policy: dict[str, Any]) -> str | None:
		floor_5h = float(policy['min_parallel_quota_fraction'])
		# 2026-12-27
		# "Expand Harness self-repair pacing bypass to active gate blockers":
		# https://github.com/dmitry-ai/harness/issues/1108
		return f'Subagent worker spawn blocked: 5h quota remaining is {rem_5h * 100:.1f}% (< {floor_5h * 100:.0f}% floor); execute sequentially in parent warm cache.' if None is not rem_5h and floor_5h > rem_5h else (self.__check_weekly_pairs(wk_pairs, policy) if policy['enforce_weekly_uniform_pacing'] and wk_pairs else None)
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__evaluate_regular_quota()`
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
	# 2026-12-30
	# "Enforce quota-gated ORACLE concurrency and upwork-aa role classification":
	# https://github.com/dmitry-ai/harness/issues/1353
	# @used-by :meth:`SubagentConcurrencyPreToolGate.check()`
	def __check_workers(self, name: str, workers: list[dict[str, Any]], pol: dict[str, Any], p_map: dict) -> str | None:
		all_oracle = self.__is_all_oracle(workers)
		if all_oracle and self.__is_user_freestyle(p_map):
			r: str | None = None
		else:
			cid, t_path, tdir = self.__resolve_session_context(p_map)
			r, used_sr, quota_ok = self.__check_quota(tdir, cid, pol, workers=workers, p_map=p_map, t_path=t_path, tool_name=name) if (None is not self.__quota_fn or cid or None is not tdir) else (None, False, False)
			cap_override = int(pol['self_repair_max_concurrent_workers']) if used_sr else (1 if all_oracle and (not quota_ok) else None)
			if all_oracle and None is not r:
				r = None
			if None is r:
				eff_pol = {**pol, 'max_concurrent_workers': cap_override} if None is not cap_override else pol
				r = self.__check_and_record_ramp(tdir, cid, len(workers), self.__count_running(p_map, cid, t_path), eff_pol)
		return r
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__check_workers()`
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
	# @used-by :meth:`SubagentConcurrencyPreToolGate.check()`
	def __load_policy(self) -> dict[str, Any]:
		pol = dict(self.__DEFAULTS)
		rt_path = Path(__file__).resolve().parents[4] / 'runtime.json'
		rt_data = QuotaCachePolicy.read_json_dict(rt_path)
		if isinstance(rt_data.get('delegation_policy'), Mapping):
			pol.update(rt_data['delegation_policy'])
		if isinstance(self.__policy_override, Mapping):
			pol.update(self.__policy_override)
		return pol
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__check_quota()`
	def __load_quota(self, turns_dir: Path | None, ttl_s: float, instance_key: str, backend: Path | None) -> Mapping[str, Any] | None:
		now = float(self.__now_fn())
		# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
		cache_p = QuotaCachePolicy.cache_path(turns_dir, instance_key) if None is not turns_dir else None
		cached = QuotaCachePolicy.read_json_dict(cache_p) if None is not cache_p else {}
		ts = cached.get('fetched_at')
		if isinstance(ts, (int, float)) and ttl_s >= now - float(ts) >= 0.0 and isinstance(cached.get('data'), Mapping):
			r: Mapping[str, Any] | None = cached['data']
		else:
			r = self.__query_and_cache_quota(cache_p, instance_key, backend, now)
		return r
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__load_quota()`
	def __query_and_cache_quota(self, cache_p: Path | None, instance_key: str, backend: Path | None, now: float) -> Mapping[str, Any] | None:
		inst_arg = None if 'default' == instance_key or instance_key.startswith('be-') else instance_key
		r = self.__quota_fn() if None is not self.__quota_fn else (self.__default_quota_query(backend=backend, instance=inst_arg) if None is not backend or None is not inst_arg else None)
		if None is not cache_p and isinstance(r, Mapping):
			try:
				from Df.Harness.lib.storage import dfh_replace_bytes
				cache_p.parent.mkdir(parents=True, exist_ok=True)
				dfh_replace_bytes(cache_p, (json.dumps({'data': dict(r), 'fetched_at': now}, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
			except OSError:
				pass
		return r
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__check_and_record_ramp()`
	def __update_ramp_file(self, fp: Path, cid: str, requested: int, running: int, cap: int, win: float, now: float) -> str | None:
		from Df.Harness.lib.storage import dfh_locked, dfh_replace_bytes
		fp.parent.mkdir(parents=True, exist_ok=True)
		r: str | None = None
		with dfh_locked(fp.with_suffix('.lock'), timeout=1.0):
			cur = QuotaCachePolicy.read_json_dict(fp)
			recent = [float(t) for t in (cur.get('timestamps') or ()) if isinstance(t, (int, float)) and win >= now - float(t) >= 0.0]
			active = max(running, len(recent))
			if cap < active + requested:
				r = self.__format_cap_err(active, requested, cap)
			else:
				recent.extend((now for _ in range(requested)))
				dfh_replace_bytes(fp, (json.dumps({'conversation_id': cid, 'timestamps': recent}, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
		return r
	# @used-by :func:`agent_tools.gates.subagent_concurrency.check()`
	# @used-by tests/161–180/171.py::T171::t6
	# @used-by tests/161–180/171.py::T171::t7
	# @used-by tests/1–20/11.py::T11::t1
	# @used-by tests/1–20/11.py::T11::t11
	# @used-by tests/1–20/11.py::T11::t13
	# @used-by tests/1–20/11.py::T11::t14
	# @used-by tests/1–20/11.py::T11::t2
	# @used-by tests/1–20/11.py::T11::t3
	# @used-by tests/1–20/11.py::T11::t6
	# @used-by tests/1–20/11.py::T11::t7
	# @used-by tests/1–20/11.py::T11::t8
	# @used-by tests/1–20/11.py::T11::t9
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r: str | None = None
		# 2026-12-22 "Implement cross-platform code-worker role and quota-gated flat orchestration": https://github.com/dmitry-ai/harness/issues/820
		if name in self.TOOLS and isinstance(args, Mapping):
			pol = self.__load_policy()
			exempt = frozenset((str(x) for x in (pol.get('exempt_agent_types') or ())))
			workers = self.__iter_non_exempt_workers(args, exempt, tool_name=name)
			if workers:
				# 2026-12-30
				# "Enforce quota-gated ORACLE concurrency and upwork-aa role classification":
				# https://github.com/dmitry-ai/harness/issues/1353
				r = self.__check_workers(name, workers, pol, payload if isinstance(payload, dict) else {})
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
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__query_and_cache_quota()`
	@staticmethod
	def __default_quota_query(backend: Path | None=None, instance: str | None=None) -> Mapping[str, Any] | None:
		try:
			# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
			from Df.Harness.Platform.Antigravity.DaemonQuotaClient import DaemonQuotaClient
			r: Mapping[str, Any] | None = DaemonQuotaClient(backend=backend, instance=instance, timeout=0.5).run()
		except (ImportError, OSError, RuntimeError, ValueError):
			r = None
		return r
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__check_and_record_ramp()`
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__update_ramp_file()`
	@staticmethod
	def __format_cap_err(active: int, requested: int, cap: int) -> str:
		return f'Subagent worker burst blocked: {active} active + {requested} requested exceeds max_concurrent_workers={cap}; execute sequentially in parent warm cache or keep concurrent workers <= {cap}.'
	# 2026-12-30
	# "Enforce quota-gated ORACLE concurrency and upwork-aa role classification":
	# https://github.com/dmitry-ai/harness/issues/1353
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__check_workers()`
	@classmethod
	def __is_all_oracle(cls, workers: list[dict[str, Any]]) -> bool:
		from Df.Harness.Receipt.WorkerRoleClassifier import WorkerRoleClassifier
		return bool(workers) and all(('ORACLE' == WorkerRoleClassifier.classify_role('', cls.__item_agent_type(it)) for it in workers))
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
	# 2026-12-30
	# "Enforce quota-gated ORACLE concurrency and upwork-aa role classification":
	# https://github.com/dmitry-ai/harness/issues/1353
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__check_workers()`
	@staticmethod
	def __is_user_freestyle(p_map: Mapping[str, Any]) -> bool:
		from Df.Harness.Gate.FreestyleReadOnlyGuard import FreestyleReadOnlyGuard
		return 'user_freestyle' == FreestyleReadOnlyGuard.classify_payload(p_map)
	# 2026-12-22 "Implement cross-platform code-worker role and quota-gated flat orchestration": https://github.com/dmitry-ai/harness/issues/820
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__is_all_oracle()`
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
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__check_quota()`
	@staticmethod
	def __resolve_backend(p_map: Mapping[str, Any], t_path: Path | None) -> Path | None:
		raw_be = str(p_map.get('backend') or '').strip()
		if raw_be:
			r: Path | None = Path(raw_be).resolve()
		else:
			# 2026-12-27
			# "Expand Harness self-repair pacing bypass to active gate blockers":
			# https://github.com/dmitry-ai/harness/issues/1108
			from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
			r = HookWorkspaceLocator.active_backend(t_path, None) if None is not t_path else None
		return r
	# @used-by :meth:`SubagentConcurrencyPreToolGate.__check_workers()`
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