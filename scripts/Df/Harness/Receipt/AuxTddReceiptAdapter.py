# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
from __future__ import annotations
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
class AuxTddReceiptAdapter:
	# @used-by :meth:`AuxTddReceiptAdapter.__apply_wc_group()`
	@classmethod
	def __apply_explicit_step_wc(cls, ev_idxs: Sequence[int], recs: Sequence[Mapping[str, Any]], merged: list[dict[str, Any]], used_evs: set[int], used_recs: set[int]) -> None:
		from Df.Harness.Tdd.WriteClassificationReceipt import WriteClassificationReceipt
		for r_i, rec in enumerate(recs):
			step_v = rec.get('step')
			if isinstance(step_v, int) and (not isinstance(step_v, bool)):
				r_fam = WriteClassificationReceipt.canonical_tool_family(rec.get('tool'))
				hit = next((j for j, e_idx in enumerate(ev_idxs) if j not in used_evs and int(merged[e_idx].get('step', 0)) == step_v and cls.__tool_compatible(WriteClassificationReceipt.canonical_tool_family(merged[e_idx].get('tool')), r_fam)), None)
				if None is not hit:
					used_evs.add(hit)
					used_recs.add(r_i)
					cls.__stamp_write_event(merged, ev_idxs[hit], rec)
	# @used-by :meth:`AuxTddReceiptAdapter.__merge_write_classifications()`
	@classmethod
	def __apply_wc_group(cls, merged: list[dict[str, Any]], ev_idxs: Sequence[int], recs: Sequence[Mapping[str, Any]], ts_pairs: Sequence[tuple[int, float]], ts_map: Mapping[int, float], is_sub: bool, single_sub: bool, denied_steps: Sequence[int]) -> None:
		from Df.Harness.Tdd.WriteClassificationReceipt import WriteClassificationReceipt
		used_evs, used_recs = (set(), set())
		cls.__apply_explicit_step_wc(ev_idxs, recs, merged, used_evs, used_recs)
		rem_evs = [ev_idxs[j] for j in range(len(ev_idxs)) if j not in used_evs]
		rem_recs = [recs[i] for i in range(len(recs)) if i not in used_recs]
		# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
		if rem_evs and rem_recs and (ts_pairs or (is_sub and single_sub)):
			windows = [cls.__event_window(merged[e_idx], ts_pairs, ts_map, is_sub, single_sub, denied_steps) for e_idx in rem_evs]
			ev_fams = [WriteClassificationReceipt.canonical_tool_family(merged[e_idx].get('tool')) for e_idx in rem_evs]
			rec_times = [ExecutionReceiptRepository.parse_iso_ts(rec.get('ts')) for rec in rem_recs]
			rec_fams = [WriteClassificationReceipt.canonical_tool_family(rec.get('tool')) for rec in rem_recs]
			for j, i in cls.__dp_match(windows, ev_fams, rec_times, rec_fams):
				cls.__stamp_write_event(merged, rem_evs[j], rem_recs[i])
	# @used-by :meth:`AuxTddReceiptAdapter.__resolve_ts_step()`
	@staticmethod
	def __cleanup_step_eligible(st: int, ts: float, rec_ts: float, rec_sec: int, write_only: Collection[int]) -> bool:
		return ts <= rec_ts and (st not in write_only or ts < rec_sec)
	# @used-by :meth:`AuxTddReceiptAdapter.__cmd_target_matches()`
	@staticmethod
	def __cmd_matches_main(ev: Mapping[str, Any], main_raw: str) -> bool:
		if not main_raw:
			r = True
		else:
			from agent_tools.shell_audit import normalize_host_path
			want_m = normalize_host_path(main_raw).resolve().as_posix().lower()
			cmd_low = str(ev.get('cmd') or '').replace('\\', '/').lower()
			cwd_raw = str(ev.get('cwd') or '').strip()
			cwd_ok = bool(cwd_raw) and want_m == normalize_host_path(cwd_raw).resolve().as_posix().lower()
			r = want_m in cmd_low or cwd_ok
		return r
	# @used-by :meth:`AuxTddReceiptAdapter.__match_cleanup_cmd()`
	@classmethod
	def __cmd_target_matches(cls, ev: Mapping[str, Any], wt_id: str, wt_raw: str, main_raw: str) -> bool:
		if not cls.__is_ok_cleanup_cmd(ev, wt_id):
			r = False
		elif not wt_raw:
			r = True
		else:
			from agent_tools.shell_audit import normalize_host_path
			want_wt = normalize_host_path(wt_raw).resolve().as_posix().lower()
			roots = cls.__cmd_worktree_roots(ev, wt_id.lower())
			r = (want_wt in roots and all((rt == want_wt for rt in roots))) if roots else cls.__cmd_matches_main(ev, main_raw)
		return r
	# @used-by :meth:`AuxTddReceiptAdapter.__cmd_target_matches()`
	@staticmethod
	def __cmd_worktree_roots(ev: Mapping[str, Any], wt_low: str) -> list[str]:
		from Df.Harness.Command.ShellLexer import ShellLexer
		from Df.Harness.Tdd.WorktreeScope import WorktreeScope
		cwd_v = ev.get('cwd') or None
		toks = [t.value for t in ShellLexer(str(ev.get('cmd') or '')).tokenize() if 'word' == t.kind]
		if None is not cwd_v:
			toks.append(str(cwd_v))
		out: list[str] = []
		for tok in toks:
			wr = WorktreeScope.extract_worktree_root(tok, cwd=cwd_v)
			if None is not wr and wt_low == str(WorktreeScope.extract_worktree_scope_id(wr) or '').lower():
				out.append(wr.as_posix().lower())
		return out
	# @used-by :meth:`AuxTddReceiptAdapter.__apply_wc_group()`
	@classmethod
	def __dp_match(cls, windows: Sequence[tuple[float, float] | None], ev_fams: Sequence[str], rec_times: Sequence[float | None], rec_fams: Sequence[str]) -> list[tuple[int, int]]:
		m, k = (len(windows), len(rec_times))
		dp: list[list[tuple[int, float, tuple[tuple[int, int], ...]]]] = [[(0, 0.0, ())] * (k + 1) for _ in range(m + 1)]
		for j in range(m - 1, -1, -1):
			win = windows[j]
			for i in range(k - 1, -1, -1):
				best = max(dp[j + 1][i], dp[j][i + 1])
				r_ts = rec_times[i]
				if None is not win and None is not r_ts and win[0] <= r_ts < win[1] and cls.__tool_compatible(ev_fams[j], rec_fams[i]):
					cnt, neg_lag, pairs = dp[j + 1][i + 1]
					cand = (cnt + 1, neg_lag - (r_ts - win[0]), ((j, i), *pairs))
					if cand > best:
						best = cand
				dp[j][i] = best
		return list(dp[0][0][2])
	# @used-by :meth:`AuxTddReceiptAdapter.__apply_wc_group()`
	@classmethod
	def __event_window(cls, ev: Mapping[str, Any], ts_pairs: Sequence[tuple[int, float]], ts_map: Mapping[int, float], is_sub: bool, single_sub: bool, denied_steps: Sequence[int]) -> tuple[float, float] | None:
		step = int(ev.get('step', 0))
		lo = ts_map.get(step)
		# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
		if is_sub and single_sub:
			r: tuple[float, float] | None = None if denied_steps else (0.0, float('inf'))
		elif None is lo or cls.__has_ambiguous_denied(step, lo, ts_pairs, ts_map, denied_steps):
			r = None
		else:
			hi_next = cls.__step_hi_next(step, ts_pairs)
			hi_den = min((ts_map[ds] for ds in denied_steps if ds > step), default=float('inf'))
			r = (lo, min(hi_next, hi_den))
		return r
	# @used-by :meth:`AuxTddReceiptAdapter.__merge_write_classifications()`
	@classmethod
	def __group_write_events(cls, merged: Sequence[dict[str, Any]]) -> tuple[dict[tuple[str, str, bool], list[int]], dict[str, set[int]]]:
		from Df.Harness.Tdd.WriteClassificationReceipt import WriteClassificationReceipt
		ev_groups: dict[tuple[str, str, bool], list[int]] = {}
		sub_steps_by_actor: dict[str, set[int]] = {}
		for idx, ev in enumerate(merged):
			sub_low = str(ev.get('subagent_id') or '').strip().lower()
			if sub_low and (not ev.get('from_receipt')):
				sub_steps_by_actor.setdefault(sub_low, set()).add(int(ev.get('step', 0)))
			if 'file_write' == ev.get('kind'):
				fam = WriteClassificationReceipt.canonical_tool_family(ev.get('tool'))
				norm_p = cls.__norm_path(ev.get('path'))
				if norm_p and fam not in ('patch', 'shell'):
					ev_groups.setdefault((norm_p, sub_low, bool(sub_low)), []).append(idx)
		return (ev_groups, sub_steps_by_actor)
	# @used-by :meth:`AuxTddReceiptAdapter.__event_window()`
	@classmethod
	def __has_ambiguous_denied(cls, step: int, lo: float, ts_pairs: Sequence[tuple[int, float]], ts_map: Mapping[int, float], denied_steps: Sequence[int]) -> bool:
		return any((ds == step or ds not in ts_map or (ds < step and (ts_map[ds] >= lo or cls.__step_hi_next(ds, ts_pairs) > lo)) for ds in denied_steps))
	# @used-by :meth:`AuxTddReceiptAdapter.__cmd_target_matches()`
	@staticmethod
	def __is_ok_cleanup_cmd(ev: Mapping[str, Any], wt_id: str) -> bool:
		from Df.Harness.Command.CommandParser import CommandParser
		from Df.Harness.Tdd.WorktreeScope import WorktreeScope
		out, cmd_s = (ev.get('outcome') or {}, str(ev.get('cmd') or ''))
		ok_rc = (not bool(out.get('is_failure'))) and out.get('exit_code') in (0, None)
		return ok_rc and wt_id.lower() in WorktreeScope.extract_command_worktree_ids(ev) and any((('harness', 'worktree-cleanup') == CommandParser.classify_invocation(inv) for inv in CommandParser.parse_all(cmd_s)))
	# @used-by :meth:`AuxTddReceiptAdapter.__project_cleanup_receipt()`
	@classmethod
	def __match_cleanup_cmd(cls, merged: Sequence[dict[str, Any]], wt_id: str, wt_raw: str, main_raw: str, actor: str, is_sub: bool, rec_ts: float | None, ts_map: Mapping[int, float], used_cmds: set[int]) -> tuple[int, dict[str, Any]] | None:
		cands = [(pos, ev) for pos, ev in enumerate(merged) if pos not in used_cmds and 'command' == ev.get('kind') and (not ev.get('from_receipt')) and ReceiptEventAdapter.same_actor(ev, actor, is_sub) and cls.__cmd_target_matches(ev, wt_id, wt_raw, main_raw)]
		# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
		if (not cands) or None is rec_ts or (not ts_map) or (is_sub and 1 == len({int(ev.get('step', 0)) for _, ev in cands})):
			r = cands[0] if cands else None
		else:
			r = cls.__pick_causal_cleanup_cmd(cands, rec_ts, ts_map)
		return r
	# @used-by :meth:`AuxTddReceiptAdapter.merge_aux_receipts()`
	@classmethod
	def __merge_write_classifications(cls, merged: list[dict[str, Any]], wc_recs: Sequence[Mapping[str, Any]], ts_pairs: Sequence[tuple[int, float]], denied_map: Mapping[tuple[str, str], list[int]], self_actor_id: str | None) -> None:
		ev_groups, sub_steps_by_actor = cls.__group_write_events(merged)
		ts_map = dict(ts_pairs)
		rec_groups: dict[tuple[str, str, bool], list[Mapping[str, Any]]] = {}
		for rec in wc_recs:
			norm_p = cls.__norm_path(rec.get('path'))
			if norm_p and isinstance(rec.get('non_executable'), bool):
				actor, is_sub = ReceiptEventAdapter.receipt_actor(rec, self_actor_id=self_actor_id)
				rec_groups.setdefault((norm_p, actor.lower() if is_sub else '', is_sub), []).append(rec)
		for gkey, recs in rec_groups.items():
			ev_idxs = ev_groups.get(gkey)
			if ev_idxs:
				norm_p, act_low, is_sub = gkey
				single_sub = is_sub and 1 == len(sub_steps_by_actor.get(act_low, ()))
				den_steps = sorted(set(denied_map.get((norm_p, act_low), ())) | set(denied_map.get(('', act_low), ())))
				cls.__apply_wc_group(merged, ev_idxs, recs, ts_pairs, ts_map, is_sub, single_sub, den_steps)
	# @used-by :meth:`AuxTddReceiptAdapter.merge_aux_receipts()`
	@classmethod
	def __norm_denied_writes(cls, denied_writes: Any) -> dict[tuple[str, str], list[int]]:
		out: dict[tuple[str, str], set[int]] = {}
		for item in denied_writes or ():
			if isinstance(item, int) and (not isinstance(item, bool)):
				out.setdefault(('', ''), set()).add(item)
			elif isinstance(item, Sequence) and (not isinstance(item, (str, bytes))) and 2 <= len(item):
				st_v, raw_p = (item[0], item[1])
				act_v = str(item[2] or '').strip().lower() if 3 <= len(item) else ''
				if isinstance(st_v, int) and (not isinstance(st_v, bool)):
					out.setdefault((cls.__norm_path(raw_p), act_v), set()).add(st_v)
		return {k: sorted(v) for k, v in out.items()}
	# @used-by :meth:`AuxTddReceiptAdapter.__group_write_events()`
	# @used-by :meth:`AuxTddReceiptAdapter.__merge_write_classifications()`
	# @used-by :meth:`AuxTddReceiptAdapter.__norm_denied_writes()`
	@staticmethod
	def __norm_path(raw: Any) -> str:
		s = str(raw or '').strip()
		return Path(s).as_posix().lower() if s else ''
	# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
	# @used-by :meth:`AuxTddReceiptAdapter.__match_cleanup_cmd()`
	@staticmethod
	def __pick_causal_cleanup_cmd(cands: Sequence[tuple[int, dict[str, Any]]], rec_ts: float, ts_map: Mapping[int, float]) -> tuple[int, dict[str, Any]] | None:
		causal = [(ts_map[st], pos, ev) for pos, ev in cands if (st := int(ev.get('step', 0))) in ts_map and ts_map[st] <= rec_ts]
		if not causal:
			r = None
		else:
			max_ts = max((t for t, _, _ in causal))
			r = next(((pos, ev) for t, pos, ev in causal if t == max_ts), None)
		return r
	# @used-by :meth:`AuxTddReceiptAdapter.merge_aux_receipts()`
	@classmethod
	def __project_cleanup_receipt(cls, rec: Mapping[str, Any], idx: int, merged: Sequence[dict[str, Any]], ts_pairs: Sequence[tuple[int, float]], ts_map: Mapping[int, float], cmd_pairs: Sequence[tuple[int, float]], sub_pairs: Sequence[tuple[int, float]], write_only: Collection[int], default_step: int, self_actor_id: str | None, used_cmds: set[int]) -> dict[str, Any] | None:
		from Df.Harness.Tdd.WorktreeScope import WorktreeScope
		wt_p = str(rec.get('worktree_path') or '').strip()
		r: dict[str, Any] | None = None
		if wt_p and bool(rec.get('ok')) and (not bool(rec.get('merged'))):
			actor, is_sub = ReceiptEventAdapter.receipt_actor(rec, self_actor_id=self_actor_id)
			wt_id = WorktreeScope.extract_worktree_scope_id(wt_p) or WorktreeScope.split_key(str(rec.get('scope_key') or ''))[1]
			rec_ts = ExecutionReceiptRepository.parse_iso_ts(rec.get('ts'))
			main_raw = str(rec.get('main_repo') or '').strip()
			hit = cls.__match_cleanup_cmd(merged, wt_id, wt_p, main_raw, actor, is_sub, rec_ts, ts_map, used_cmds) if None is not wt_id else None
			if None is not hit:
				used_cmds.add(hit[0])
				step, sub_step, is_conc, eff_sub = (int(hit[1].get('step', 0)), cls.__sub_int(hit[1]), True, str(hit[1].get('subagent_id') or actor) if is_sub else '')
			else:
				step, sub_step, is_conc, eff_sub = (cls.__resolve_cleanup_step(rec, actor, is_sub, merged, rec_ts, ts_pairs, cmd_pairs, sub_pairs, write_only, default_step), 950 + idx, False, actor if is_sub else '')
			r = {'from_receipt': True, 'kind': 'worktree_cleanup', 'main_repo': str(rec.get('main_repo') or ''), 'same_step_concurrent': is_conc, 'scope_key': str(rec.get('scope_key') or ''), 'step': step, 'sub_step': sub_step, 'worktree_path': wt_p, **({'subagent_id': eff_sub} if eff_sub else {})}
		return r
	# @used-by :meth:`AuxTddReceiptAdapter.__project_cleanup_receipt()`
	@classmethod
	def __resolve_cleanup_step(cls, rec: Mapping[str, Any], actor: str, is_sub: bool, merged: Sequence[dict[str, Any]], rec_ts: float | None, ts_pairs: Sequence[tuple[int, float]], cmd_pairs: Sequence[tuple[int, float]], sub_pairs: Sequence[tuple[int, float]], write_only: Collection[int], default_step: int) -> int:
		step_v = rec.get('step')
		if isinstance(step_v, int) and (not isinstance(step_v, bool)):
			r = int(step_v)
		else:
			sub_steps = sorted({int(ev.get('step', 0)) for ev in merged if (not ev.get('from_receipt')) and ReceiptEventAdapter.same_actor(ev, actor, True)}) if is_sub else []
			r = sub_steps[0] if 1 == len(sub_steps) else cls.__resolve_ts_step(rec_ts, sub_pairs if is_sub else cmd_pairs, ts_pairs, write_only, default_step)
		return r
	# @used-by :meth:`AuxTddReceiptAdapter.__resolve_cleanup_step()`
	@classmethod
	def __resolve_ts_step(cls, rec_ts: float | None, eff_pairs: Sequence[tuple[int, float]], ts_pairs: Sequence[tuple[int, float]], write_only: Collection[int], default_step: int) -> int:
		if None is rec_ts or (not eff_pairs):
			r = default_step
		else:
			rec_sec = int(rec_ts)
			earlier = [st for st, ts in eff_pairs if cls.__cleanup_step_eligible(st, ts, rec_ts, rec_sec, write_only)]
			if earlier:
				r = earlier[-1]
			else:
				bound = min((st for st, ts in (*eff_pairs, *ts_pairs) if ts >= rec_sec), default=eff_pairs[0][0])
				r = max(0, bound - 1)
		return r
	# @used-by :meth:`AuxTddReceiptAdapter.__apply_explicit_step_wc()`
	# @used-by :meth:`AuxTddReceiptAdapter.__apply_wc_group()`
	@staticmethod
	def __stamp_write_event(merged: list[dict[str, Any]], ev_idx: int, rec: Mapping[str, Any]) -> None:
		ev = dict(merged[ev_idx])
		ev['non_executable'], ev['non_executable_source'] = (bool(rec['non_executable']), 'receipt')
		if rec.get('diff_category'):
			ev['diff_category'] = str(rec['diff_category'])
		merged[ev_idx] = ev
	# @used-by :meth:`AuxTddReceiptAdapter.__event_window()`
	# @used-by :meth:`AuxTddReceiptAdapter.__has_ambiguous_denied()`
	@staticmethod
	def __step_hi_next(step: int, ts_pairs: Sequence[tuple[int, float]]) -> float:
		nxt = next((ts for st, ts in ts_pairs if st > step), None)
		return float('inf') if None is nxt else (nxt + 1.0 if 0.0 == nxt % 1.0 else nxt)
	# @used-by :meth:`AuxTddReceiptAdapter.__project_cleanup_receipt()`
	@staticmethod
	def __sub_int(ev: Mapping[str, Any]) -> int:
		return int(ev['sub_step']) if isinstance(ev.get('sub_step'), int) and (not isinstance(ev.get('sub_step'), bool)) else 0
	# @used-by :meth:`AuxTddReceiptAdapter.__apply_explicit_step_wc()`
	# @used-by :meth:`AuxTddReceiptAdapter.__dp_match()`
	@staticmethod
	def __tool_compatible(ev_fam: str, rec_fam: str) -> bool:
		return ev_fam not in ('patch', 'shell') and ((not ev_fam) or (not rec_fam) or ev_fam == rec_fam)
	# @used-by :meth:`AuxTddReceiptAdapter.merge_aux_receipts()`
	@staticmethod
	def __write_only_steps(merged: Sequence[dict[str, Any]], subagent_steps: Collection[int]) -> set[int]:
		cmds, writes = ({int(s) for s in subagent_steps}, set())
		for ev in merged:
			if not ev.get('subagent_id'):
				st, kind = (int(ev.get('step', 0)), ev.get('kind'))
				if 'command' == kind and (not ev.get('from_receipt')):
					cmds.add(st)
				elif 'file_write' == kind:
					writes.add(st)
		return writes - cmds
	# @used-by :meth:`Df.Harness.Receipt.ReceiptEventAdapter.ReceiptEventAdapter.merge_tdd_events()`
	# @used-by tests/21–40/35.py::T35::t6
	# @used-by tests/21–40/35.py::T35::t8
	@classmethod
	def merge_aux_receipts(cls, merged: list[dict[str, Any]], receipts: Sequence[Mapping[str, Any]], *, ts_pairs: Sequence[tuple[int, float]]=(), default_step: int=0, self_actor_id: str | None=None, subagent_steps: Collection[int] | None=None, denied_writes: Any=None) -> None:
		wc_recs = [rec for rec in receipts if 'write_classification' == str(rec.get('kind') or '')]
		cl_recs = [rec for rec in receipts if 'worktree_cleanup' == str(rec.get('kind') or '')]
		if wc_recs:
			cls.__merge_write_classifications(merged, wc_recs, ts_pairs, cls.__norm_denied_writes(denied_writes), self_actor_id)
		if cl_recs:
			cmd_pairs, _, sub_pairs = ReceiptEventAdapter.candidate_step_pairs(merged, list(ts_pairs), subagent_steps)
			ts_map, used_cmds, write_only = (dict(ts_pairs), set(), cls.__write_only_steps(merged, subagent_steps or ()))
			for idx, rec in enumerate(cl_recs):
				if None is not (ev := cls.__project_cleanup_receipt(rec, idx, merged, ts_pairs, ts_map, cmd_pairs, sub_pairs, write_only, default_step, self_actor_id, used_cmds)):
					merged.append(ev)