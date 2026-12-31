# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
# 2026-12-31
# "Widen Antigravity shell hook matchers with legacy parity":
# https://github.com/dmitry-ai/harness/issues/1493
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
import hashlib
# 2026-12-28
# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
# https://github.com/dmitry-ai/harness/issues/1156
class IssueFirstReceiptReconciler:
	POST_KIND = 'issue_first_posttool'
	PRE_KIND = 'issue_first_pretool'
	SHELL_TOOLS = ShellCallNormalizer.SHELL_TOOLS
	__PRE_INIT_ACTIONS = frozenset({'gh_repo_create', 'git_init', 'git_remote_add'})
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstReceiptReconciler.__match_exact_step()`
	# @used-by :meth:`IssueFirstReceiptReconciler.__match_posttool_step()`
	# @used-by :meth:`IssueFirstReceiptReconciler.__match_pre_idx()`
	# @used-by :meth:`IssueFirstReceiptReconciler.authoritative_steps()`
	@staticmethod
	def __actor_key(rec: Mapping[str, Any], self_cid: str | None) -> tuple[str, bool]:
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		actor, is_sub = ReceiptEventAdapter.receipt_actor(rec, self_actor_id=self_cid)
		return (actor.lower() if is_sub else '', is_sub)
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstReceiptReconciler.load_and_apply()`
	@staticmethod
	def __append_unconsumed_shell(out: list[dict[str, Any]], receipts: Sequence[dict[str, Any]], used_rec: set[int], ctx: Mapping[str, Any]) -> bool:
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		cmds = [ev for ev in (ctx['turn'].get('tdd_events') or ()) if isinstance(ev, Mapping) and 'command' == ev.get('kind') and (not ev.get('from_receipt'))]
		used, added = (IssueFirstReceiptReconciler.__used_shell_cmd_indices(cmds, ctx['units'], ctx.get('self_cid')) if cmds else set(), False)
		for idx, rec in enumerate(receipts):
			if idx in used_rec or (not rec.get('resolved_targets')):
				continue
			sha = str(rec.get('command_sha256') or '').strip() or None
			_, is_sub = ReceiptEventAdapter.receipt_actor(rec, self_actor_id=ctx.get('self_cid'))
			if cmds and sha and None is not (hit := IssueFirstReceiptReconciler.__match_command_event(cmds, rec, used, ctx)):
				IssueFirstReceiptReconciler.__emit_receipt_events(out, rec, hit, sha)
				added = True
			elif (not is_sub) and rec.get('has_posttool') and rec.get('post_targets') and int is type(st := rec.get('step_idx')):
				IssueFirstReceiptReconciler.__emit_receipt_events(out, {'resolved_targets': rec['post_targets']}, {'step': st}, sha)
				added = True
		return added
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstReceiptReconciler.__reconcile_units()`
	@staticmethod
	def __dp_match(units: Sequence[dict[str, Any]], recs: Sequence[dict[str, Any]], ts_ctx: tuple[list[tuple[int, float]], frozenset[int]], is_sub: bool) -> dict[int, int]:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		n, m = (len(units), len(recs))
		r_ts = [ExecutionReceiptRepository.parse_iso_ts(rec.get('ts')) for rec in recs]
		dp: list[list[tuple[int, float, tuple[int, ...], tuple[tuple[int, int], ...]]]] = [[(0, 0.0, (), ())] * (m + 1) for _ in range(n + 1)]
		for i in range(n - 1, -1, -1):
			u_ev, et, u_st = (units[i]['ev'], str(units[i]['ev'].get('tool') or '').strip().lower(), int(units[i]['ev'].get('step', 0)))
			for j in range(m - 1, -1, -1):
				best, rt, r_st = (max((dp[i + 1][j], dp[i][j + 1]), key=lambda t: t[:3]), str(recs[j].get('tool') or '').strip().lower(), recs[j].get('step_idx'))
				st_ok = is_sub or (int is not type(r_st)) or r_st == u_st
				dist = IssueFirstReceiptReconciler.__ts_dist(u_st, r_ts[j], ts_ctx, is_sub) if st_ok and ((not et) or (et not in ('apply_patch', 'patch') and ((et in IssueFirstReceiptReconciler.SHELL_TOOLS) == (rt in IssueFirstReceiptReconciler.SHELL_TOOLS)))) else None
				if None is not dist:
					cnt, neg_d, neg_js, pairs = dp[i + 1][j + 1]
					best = max(((cnt + 1, neg_d - dist, (-j, *neg_js), ((i, j), *pairs)), best), key=lambda t: t[:3])
				dp[i][j] = best
		return dict(dp[0][0][3])
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstReceiptReconciler.__materialize_units()`
	@staticmethod
	def __emit_matched_unit(out: list[dict[str, Any]], u: Mapping[str, Any], rec: Mapping[str, Any], has_init: bool) -> None:
		if rec.get('has_posttool') and (not rec.get('has_pretool')) and (not rec.get('delta_captured')):
			out.extend(u['events'])
			if rec.get('resolved_targets'):
				seen_p = {IssueFirstReceiptReconciler.__norm_path_key(e.get('path')) for e in u['events']}
				extra_t = [t for t in rec['resolved_targets'] if isinstance(t, Mapping) and IssueFirstReceiptReconciler.__norm_path_key(t.get('path')) not in seen_p]
				IssueFirstReceiptReconciler.__emit_receipt_events(out, {'resolved_targets': extra_t}, u['ev'], u['cmd_sha'])
		elif rec.get('resolved_targets'):
			IssueFirstReceiptReconciler.__emit_receipt_events(out, rec, u['ev'], u['cmd_sha'])
		elif has_init:
			out.extend(u['events'])
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstReceiptReconciler.__append_unconsumed_shell()`
	# @used-by :meth:`IssueFirstReceiptReconciler.__emit_matched_unit()`
	@staticmethod
	def __emit_receipt_events(out: list[dict[str, Any]], rec: Mapping[str, Any], template: Mapping[str, Any], cmd_sha: str | None) -> None:
		extra = {k: v for k, v in (('cmd_sha256', cmd_sha), ('sub_step', int(template['sub_step']) if None is not template.get('sub_step') else None), ('subagent_id', str(template['subagent_id']) if template.get('subagent_id') else None)) if None is not v}
		step = int(template.get('step', 0))
		out.extend(({'classification': str(tgt.get('classification') or 'production'), 'from_receipt': True, 'kind': 'code_write', 'path': str(tgt.get('path') or ''), 'rel_path': str(tgt.get('rel_path') or ''), 'repo_root': str(tgt.get('repo_root') or ''), 'repo_slug': str(tgt.get('repo_slug') or ''), 'step': step, **extra} for tgt in (rec.get('resolved_targets') or ()) if isinstance(tgt, Mapping)))
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstReceiptReconciler.load_and_apply()`
	@staticmethod
	def __enrich_event_tools(events: Sequence[dict[str, Any]], turn: Mapping[str, Any]) -> list[dict[str, Any]]:
		t_map = {((int(t.get('step', 0)), t.get('sub_step'), str(t.get('subagent_id') or '').strip().lower()), IssueFirstReceiptReconciler.__norm_path_key(t.get('path'))): str(t['tool']).strip() for t in (turn.get('tdd_events') or ()) if isinstance(t, Mapping) and 'file_write' == t.get('kind') and str(t.get('tool') or '').strip()}
		p_pos = {k[0] for k, v in t_map.items() if v.lower() in ('apply_patch', 'patch')}
		return [{**ev, 'tool': tl} if isinstance(ev, Mapping) and 'code_write' == ev.get('kind') and (not ev.get('tool')) and (not ev.get('cmd_sha256')) and (tl := t_map.get(((pos := (int(ev.get('step', 0)), ev.get('sub_step'), str(ev.get('subagent_id') or '').strip().lower())), IssueFirstReceiptReconciler.__norm_path_key(ev.get('path')))) or ('apply_patch' if pos in p_pos else '')) else ev for ev in events]
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstReceiptReconciler.load_and_apply()`
	@staticmethod
	def __group_event_units(events: Sequence[dict[str, Any]], self_cid: str | None=None) -> list[dict[str, Any]]:
		units, idx, total, s_low = ([], 0, len(events), str(self_cid or '').strip().lower())
		while idx < total:
			ev = events[idx]
			if not isinstance(ev, Mapping) or 'code_write' != ev.get('kind'):
				units.append({'ev': ev, 'kind': 'raw'})
				idx += 1
			else:
				sha, raw_a = (str(ev.get('cmd_sha256') or '').strip(), str(ev.get('subagent_id') or '').strip().lower())
				actor = '' if raw_a == s_low else raw_a
				end = IssueFirstReceiptReconciler.__shell_unit_end(events, idx, sha) if sha else idx + 1
				units.append({'actor': (actor, bool(actor)), 'cmd_sha': sha or None, 'ev': ev, 'events': list(events[idx:end]), 'key': sha or IssueFirstReceiptReconciler.__norm_path_key(ev.get('path')), 'kind': 'shell' if sha else 'file'})
				idx = end
		return units
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstReceiptReconciler.__append_unconsumed_shell()`
	@staticmethod
	def __match_command_event(cmds: Sequence[dict[str, Any]], rec: Mapping[str, Any], used: set[int], ctx: Mapping[str, Any]) -> dict[str, Any] | None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		sha, (actor, is_sub) = (str(rec.get('command_sha256') or '').strip(), ReceiptEventAdapter.receipt_actor(rec, self_actor_id=ctx.get('self_cid')))
		rts, r_st, best = (ExecutionReceiptRepository.parse_iso_ts(rec.get('ts')), rec.get('step_idx'), None)
		for idx, ev in enumerate(cmds):
			out, cmd_s, ev_st = (ev.get('outcome') or {}, str(ev.get('cmd') or ''), int(ev.get('step', 0)))
			if (is_sub or (int is not type(r_st)) or r_st == ev_st) and idx not in used and bool(cmd_s) and (not out.get('is_failure')) and out.get('exit_code') in (0, None) and sha == hashlib.sha256(cmd_s.encode('utf-8')).hexdigest() and ReceiptEventAdapter.same_actor(ev, actor, is_sub) and None is not (dist := IssueFirstReceiptReconciler.__ts_dist(ev_st, rts, ctx['ts_ctx'], is_sub)) and (None is best or (dist, idx) < best):
				best = (dist, idx)
		if None is not best:
			used.add(best[1])
		return cmds[best[1]] if None is not best else None
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstReceiptReconciler.match_step_units()`
	@staticmethod
	def __match_exact_step(units: Sequence[dict[str, Any]], receipts: Sequence[dict[str, Any]], self_cid: str | None) -> tuple[dict[int, dict[str, Any]], set[int]]:
		matched, used_rec, by_exact = ({}, set(), {})
		for r_idx, rec in enumerate(receipts):
			act_k = IssueFirstReceiptReconciler.__actor_key(rec, self_cid)
			if (not act_k[1]) and int is type(st := rec.get('step_idx')) and (k := str(rec.get('command_sha256') or '').strip() or IssueFirstReceiptReconciler.__norm_path_key(rec.get('target_path'))):
				by_exact.setdefault(('shell' if rec.get('command_sha256') else 'file', act_k, st, k), []).append((r_idx, rec))
		for u_idx, u in enumerate(units):
			et = str(u['ev'].get('tool') or '').strip().lower()
			if 'raw' != u['kind'] and (not u['actor'][1]) and et not in ('apply_patch', 'patch') and (cand := by_exact.get((u['kind'], u['actor'], int(u['ev'].get('step', 0)), u['key']))):
				r_idx, rec = cand.pop(0)
				matched[u_idx] = rec
				used_rec.add(r_idx)
		return (matched, used_rec)
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstReceiptReconciler.match_step_units()`
	@staticmethod
	def __match_posttool_step(units: Sequence[dict[str, Any]], receipts: Sequence[dict[str, Any]], state: tuple[dict[int, dict[str, Any]], set[int]], ctx: tuple[str | None, set[tuple[tuple[str, bool], int]]]) -> None:
		matched, used_rec = state
		self_cid, auth_steps = ctx
		u_rem, r_rem = ({}, {})
		for u_idx, u in enumerate(units):
			if 'shell' == u['kind'] and (not u['actor'][1]) and u_idx not in matched:
				u_rem.setdefault((u['actor'], int(u['ev'].get('step', 0))), []).append(u_idx)
		for r_idx, rec in enumerate(receipts):
			act_k = IssueFirstReceiptReconciler.__actor_key(rec, self_cid)
			if r_idx not in used_rec and (not act_k[1]) and rec.get('has_posttool') and rec.get('delta_captured') and int is type(st := rec.get('step_idx')):
				r_rem.setdefault((act_k, st), []).append((r_idx, rec))
		for bk, u_ids in u_rem.items():
			if bk in auth_steps and (r_ids := r_rem.get(bk)):
				for u_idx, (r_idx, rec) in zip(u_ids, r_ids):
					matched[u_idx] = rec
					used_rec.add(r_idx)
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstReceiptReconciler.pair_receipts()`
	@staticmethod
	def __match_pre_idx(post: Mapping[str, Any], pre_recs: Sequence[dict[str, Any]], used_pre: set[int], self_cid: str | None) -> int | None:
		p_act = IssueFirstReceiptReconciler.__actor_key(post, self_cid)
		tcid, st, sha = (str(post.get('tool_call_id') or '').strip(), post.get('step_idx') if int is type(post.get('step_idx')) else None, str(post.get('command_sha256') or '').strip())
		hit = next((i for i, pre in enumerate(pre_recs) if i not in used_pre and pre.get('command_sha256') and IssueFirstReceiptReconciler.__actor_key(pre, self_cid) == p_act and tcid and str(pre.get('tool_call_id') or '').strip() == tcid), None)
		if None is hit and None is not st and sha:
			hit = next((i for i, pre in enumerate(pre_recs) if i not in used_pre and IssueFirstReceiptReconciler.__actor_key(pre, self_cid) == p_act and pre.get('step_idx') == st and str(pre.get('command_sha256') or '').strip() == sha), None)
		return hit
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstReceiptReconciler.load_and_apply()`
	@staticmethod
	def __materialize_units(units: Sequence[dict[str, Any]], matched: Mapping[int, Mapping[str, Any]], events: Sequence[dict[str, Any]], auth_steps: set[tuple[tuple[str, bool], int]]) -> list[dict[str, Any]]:
		init_keys = {IssueFirstReceiptReconciler.__norm_path_key(e.get('repo_root')) or f"slug:{str(e.get('repo_slug') or '').strip().lower()}" for e in events if isinstance(e, Mapping) and 'repo_init' == e.get('kind') and e.get('action') in IssueFirstReceiptReconciler.__PRE_INIT_ACTIONS and (e.get('repo_root') or e.get('repo_slug'))}
		out: list[dict[str, Any]] = []
		for idx, u in enumerate(units):
			has_init = 'raw' != u['kind'] and any((IssueFirstReceiptReconciler.__norm_path_key(e.get('repo_root')) in init_keys or f"slug:{str(e.get('repo_slug') or '').strip().lower()}" in init_keys for e in u['events']))
			if 'raw' == u['kind']:
				out.append(u['ev'])
			elif idx not in matched:
				if has_init or 'shell' != u['kind'] or (u['actor'], int(u['ev'].get('step', 0))) not in auth_steps:
					out.extend(u['events'])
			else:
				IssueFirstReceiptReconciler.__emit_matched_unit(out, u, matched[idx], has_init)
		return out
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstReceiptReconciler.pair_receipts()`
	@staticmethod
	def __merge_paired_targets(pre: Mapping[str, Any], post: Mapping[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
		from Df.Harness.Issue.IssueFirstPostToolReceipt import IssueFirstPostToolReceipt
		post_t = [dict(t) for t in (post.get('resolved_targets') or ()) if isinstance(t, Mapping)]
		if not post.get('delta_captured'):
			merged = IssueFirstPostToolReceipt.merge_targets(pre.get('resolved_targets'), post_t)
		elif isinstance(raw_cap := post.get('captured_repos'), Sequence) and (not isinstance(raw_cap, (str, bytes))):
			cap = {IssueFirstReceiptReconciler.__norm_path_key(r) for r in raw_cap}
			pre_ext = [t for t in (pre.get('resolved_targets') or ()) if isinstance(t, Mapping) and IssueFirstReceiptReconciler.__norm_path_key(t.get('repo_root')) not in cap]
			merged = IssueFirstPostToolReceipt.merge_targets(pre_ext, post_t)
		else:
			merged = post_t
		return (merged, post_t)
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstReceiptReconciler.__emit_matched_unit()`
	# @used-by :meth:`IssueFirstReceiptReconciler.__enrich_event_tools()`
	# @used-by :meth:`IssueFirstReceiptReconciler.__group_event_units()`
	# @used-by :meth:`IssueFirstReceiptReconciler.__match_exact_step()`
	# @used-by :meth:`IssueFirstReceiptReconciler.__materialize_units()`
	# @used-by :meth:`IssueFirstReceiptReconciler.__merge_paired_targets()`
	# @used-by :meth:`IssueFirstReceiptReconciler.__partition_receipts()`
	# @used-by :meth:`IssueFirstReceiptReconciler.__shell_unit_end()`
	@staticmethod
	def __norm_path_key(raw: Any) -> str:
		return Path(s).as_posix().lower() if (s := str(raw or '').strip()) else ''
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstReceiptReconciler.__reconcile_units()`
	@staticmethod
	def __partition_receipts(receipts: Sequence[dict[str, Any]], self_cid: str | None, skip_idxs: set[int]) -> dict[tuple[str, str, str, bool], list[tuple[int, dict[str, Any]]]]:
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		buckets: dict[tuple[str, str, str, bool], list[tuple[int, dict[str, Any]]]] = {}
		for idx, rec in enumerate(receipts):
			if idx in skip_idxs:
				continue
			actor, is_sub = ReceiptEventAdapter.receipt_actor(rec, self_actor_id=self_cid)
			sha = str(rec.get('command_sha256') or '').strip()
			if (k := sha or IssueFirstReceiptReconciler.__norm_path_key(rec.get('target_path'))):
				buckets.setdefault(('shell' if sha else 'file', k, actor.lower() if is_sub else '', is_sub), []).append((idx, rec))
		return buckets
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstReceiptReconciler.load_and_apply()`
	@staticmethod
	def __prepare_receipts(raw_recs: Sequence[dict[str, Any]], turn: Mapping[str, Any], self_cid: str | None) -> tuple[list[dict[str, Any]], set[tuple[tuple[str, bool], int]]]:
		pre_recs = [x for x in raw_recs if IssueFirstReceiptReconciler.PRE_KIND == x.get('kind')]
		post_recs = [x for x in raw_recs if IssueFirstReceiptReconciler.POST_KIND == x.get('kind')]
		if not post_recs:
			r: tuple[list[dict[str, Any]], set[tuple[tuple[str, bool], int]]] = (pre_recs, set())
		else:
			paired = IssueFirstReceiptReconciler.pair_receipts(pre_recs, post_recs, self_cid)
			r = (paired, IssueFirstReceiptReconciler.authoritative_steps(paired, turn, self_cid))
		return r
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstReceiptReconciler.load_and_apply()`
	@staticmethod
	def __reconcile_units(units: Sequence[dict[str, Any]], receipts: Sequence[dict[str, Any]], ts_ctx: tuple[list[tuple[int, float]], frozenset[int]], ctx: tuple[str | None, set[tuple[tuple[str, bool], int]]]) -> tuple[dict[int, dict[str, Any]], set[int]]:
		self_cid, auth_steps = ctx
		matched, used_rec = IssueFirstReceiptReconciler.match_step_units(units, receipts, self_cid, auth_steps) if any((int is type(r.get('step_idx')) for r in receipts)) else ({}, set())
		u_parts: dict[tuple[str, str, str, bool], list[tuple[int, dict[str, Any]]]] = {}
		for idx, u in enumerate(units):
			if 'raw' != u['kind'] and idx not in matched:
				u_parts.setdefault((u['kind'], u['key'], u['actor'][0], u['actor'][1]), []).append((idx, u))
		r_parts = IssueFirstReceiptReconciler.__partition_receipts(receipts, self_cid, used_rec)
		for pk, u_list in u_parts.items():
			if (r_list := r_parts.get(pk)):
				for ui, ri in IssueFirstReceiptReconciler.__dp_match([u for _, u in u_list], [r for _, r in r_list], ts_ctx, pk[3]).items():
					matched[u_list[ui][0]] = r_list[ri][1]
					used_rec.add(r_list[ri][0])
		return (matched, used_rec)
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstReceiptReconciler.__group_event_units()`
	@staticmethod
	def __shell_unit_end(events: Sequence[dict[str, Any]], idx: int, sha: str) -> int:
		ev, end, total = (events[idx], idx + 1, len(events))
		grp, seen = ((ev.get('step'), ev.get('sub_step'), ev.get('subagent_id'), sha), {IssueFirstReceiptReconciler.__norm_path_key(ev.get('path'))} - {''})
		while end < total and isinstance(events[end], Mapping) and 'code_write' == events[end].get('kind') and grp == (events[end].get('step'), events[end].get('sub_step'), events[end].get('subagent_id'), str(events[end].get('cmd_sha256') or '').strip()):
			if (npk := IssueFirstReceiptReconciler.__norm_path_key(events[end].get('path'))) and npk in seen:
				break
			seen.update((npk,) if npk else ())
			end += 1
		return end
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstReceiptReconciler.__dp_match()`
	# @used-by :meth:`IssueFirstReceiptReconciler.__match_command_event()`
	@staticmethod
	def __ts_dist(step: int, rts: float | None, ts_ctx: tuple[list[tuple[int, float]], frozenset[int]], is_sub: bool) -> float | None:
		ts_pairs, act_steps = ts_ctx
		if is_sub or (not ts_pairs) or None is rts:
			r: float | None = 0.0
		else:
			lo_ts = max((ts for st, ts in ts_pairs if st <= step), default=None)
			burst = None is not lo_ts and any((st != step and abs(ts - lo_ts) < 1.0 for st, ts in ts_pairs))
			raw_hi = min((ts for st, ts in ts_pairs if st > step and (None is lo_ts or ts >= lo_ts + 1.0) and ((not burst) or st in act_steps)), default=None)
			eff_hi = raw_hi + float(0.0 == raw_hi % 1.0) if None is not raw_hi else float('inf')
			r = None if (None is not lo_ts and rts < lo_ts - 2.0) or rts > eff_hi else abs(rts - (lo_ts or raw_hi or rts))
		return r
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstReceiptReconciler.__append_unconsumed_shell()`
	@staticmethod
	def __used_shell_cmd_indices(cmds: Sequence[dict[str, Any]], units: Sequence[dict[str, Any]], self_cid: str | None=None) -> set[int]:
		used, s_low = (set(), str(self_cid or '').strip().lower())
		c_meta = [(idx, int(ev.get('step', 0)), ev.get('sub_step'), '' if (a := str(ev.get('subagent_id') or '').strip().lower()) == s_low else a, hashlib.sha256(str(ev.get('cmd') or '').encode('utf-8')).hexdigest()) for idx, ev in enumerate(cmds) if str(ev.get('cmd') or '') and (not (ev.get('outcome') or {}).get('is_failure')) and (ev.get('outcome') or {}).get('exit_code') in (0, None)]
		for u in (x for x in units if 'shell' == x['kind']):
			u_st, u_sub, u_act, u_sha = (int(u['ev'].get('step', 0)), u['ev'].get('sub_step'), u['actor'][0], u['key'])
			cands = [i for pred in (lambda ss: ss == u_sub, lambda ss: None is u_sub or None is ss) for i, st, ss, act, sha in c_meta if i not in used and st == u_st and act == u_act and sha == u_sha and pred(ss)]
			used.update(cands[:1])
		return used
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstReceiptReconciler.__prepare_receipts()`
	@staticmethod
	def authoritative_steps(receipts: Sequence[dict[str, Any]], turn: Mapping[str, Any], self_cid: str | None) -> set[tuple[tuple[str, bool], int]]:
		ok_cnt, bad_keys, cmd_cnt, s_low = ({}, set(), {}, str(self_cid or '').strip().lower())
		for rec in receipts:
			act_k = IssueFirstReceiptReconciler.__actor_key(rec, self_cid)
			if (not act_k[1]) and rec.get('has_posttool') and int is type(st := rec.get('step_idx')):
				k = (act_k, st)
				if rec.get('delta_captured'):
					ok_cnt[k] = ok_cnt.get(k, 0) + 1
				else:
					bad_keys.add(k)
		for ev in (turn.get('tdd_events') or ()):
			if isinstance(ev, Mapping) and 'command' == ev.get('kind') and (not ev.get('from_receipt')) and (not (ev.get('outcome') or {}).get('is_failure')) and (ev.get('outcome') or {}).get('exit_code') in (0, None):
				raw_a = str(ev.get('subagent_id') or '').strip().lower()
				if (not raw_a) or raw_a == s_low:
					ck = (('', False), int(ev.get('step', 0)))
					cmd_cnt[ck] = cmd_cnt.get(ck, 0) + 1
		return {k for k, cnt in ok_cnt.items() if k not in bad_keys and 0 < cmd_cnt.get(k, 0) <= cnt}
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolReceipt.IssueFirstPreToolReceipt.load_and_apply()`
	@staticmethod
	def load_and_apply(events: Sequence[dict[str, Any]], root: str | Path, turn: Mapping[str, Any], scope: Mapping[str, Any] | None=None) -> list[dict[str, Any]]:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		sc = scope or {}
		cid = str(sc.get('conversation_id') or turn.get('conversation_id') or '').strip() or None
		self_cid, tk = (str(sc.get('self_actor_id') or '').strip() or cid, str(sc.get('turn_key') or turn.get('turn_key') or '').strip() or None)
		raw_recs = ExecutionReceiptRepository.query(turns_dir=sc.get('turns_dir'), target_path=Path(root), kinds=(IssueFirstReceiptReconciler.PRE_KIND, IssueFirstReceiptReconciler.POST_KIND), conversation_id=cid, turn_key=tk, start_ts=turn.get('request_timestamp'), end_ts=turn.get('response_timestamp')) if cid or tk else []
		if not raw_recs:
			r = list(events or ())
		else:
			receipts, auth_steps = IssueFirstReceiptReconciler.__prepare_receipts(raw_recs, turn, self_cid)
			ts_pairs = sorted([(int(k), ts) for k, v in (turn.get('step_timestamps') or {}).items() if str(k).lstrip('-').isdigit() and None is not (ts := ExecutionReceiptRepository.parse_iso_ts(v))], key=lambda item: (item[1], item[0]))
			act_steps = frozenset((int(e.get('step', 0)) for e in (*(events or ()), *(turn.get('tdd_events') or ())) if isinstance(e, Mapping) and (not e.get('from_receipt')) and (not e.get('subagent_id'))))
			units = IssueFirstReceiptReconciler.__group_event_units(IssueFirstReceiptReconciler.__enrich_event_tools(events or (), turn), self_cid)
			matched, used_rec = IssueFirstReceiptReconciler.__reconcile_units(units, receipts, (ts_pairs, act_steps), (self_cid, auth_steps))
			r = IssueFirstReceiptReconciler.__materialize_units(units, matched, events or (), auth_steps)
			if IssueFirstReceiptReconciler.__append_unconsumed_shell(r, receipts, used_rec, {'self_cid': self_cid, 'ts_ctx': (ts_pairs, act_steps), 'turn': turn, 'units': units}):
				r.sort(key=lambda item: (int(item.get('step', 0)), int(item.get('sub_step', -1)), 0 if 'issue_action' == item.get('kind') else 1))
		return r
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstReceiptReconciler.__reconcile_units()`
	@staticmethod
	def match_step_units(units: Sequence[dict[str, Any]], receipts: Sequence[dict[str, Any]], self_cid: str | None, auth_steps: set[tuple[tuple[str, bool], int]]) -> tuple[dict[int, dict[str, Any]], set[int]]:
		matched, used_rec = IssueFirstReceiptReconciler.__match_exact_step(units, receipts, self_cid)
		IssueFirstReceiptReconciler.__match_posttool_step(units, receipts, (matched, used_rec), (self_cid, auth_steps))
		return (matched, used_rec)
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstReceiptReconciler.__prepare_receipts()`
	# @used-by tests/101–120/109.py
	# @used-by tests/101–120/111.py
	@staticmethod
	def pair_receipts(pre_recs: Sequence[dict[str, Any]], post_recs: Sequence[dict[str, Any]], self_cid: str | None) -> list[dict[str, Any]]:
		used_pre, paired, extra = (set(), {}, [])
		for post in post_recs:
			hit = IssueFirstReceiptReconciler.__match_pre_idx(post, pre_recs, used_pre, self_cid)
			if None is hit:
				post_t = [dict(t) for t in (post.get('resolved_targets') or ()) if isinstance(t, Mapping)]
				extra.append({**post, 'delta_captured': bool(post.get('delta_captured')), 'has_posttool': True, 'has_pretool': False, 'post_targets': post_t, 'resolved_targets': post_t})
			else:
				used_pre.add(hit)
				pre = pre_recs[hit]
				merged, post_t = IssueFirstReceiptReconciler.__merge_paired_targets(pre, post)
				st = post.get('step_idx') if int is type(post.get('step_idx')) else pre.get('step_idx')
				paired[hit] = {**pre, 'command_sha256': str(post.get('command_sha256') or pre.get('command_sha256') or ''), 'delta_captured': bool(post.get('delta_captured')), 'has_posttool': True, 'has_pretool': True, 'post_targets': post_t, 'resolved_targets': merged, 'step_idx': st, 'tool_call_id': str(post.get('tool_call_id') or pre.get('tool_call_id') or '').strip()}
		return [paired[i] if i in paired else {**pre, 'delta_captured': False, 'has_posttool': False, 'has_pretool': True, 'post_targets': []} for i, pre in enumerate(pre_recs)] + extra