# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
import hashlib
import os
# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
class IssueFirstPreToolReceipt:
	RECEIPT_KIND = 'issue_first_pretool'
	SHELL_TOOLS = frozenset({'bash', 'exec_command', 'run_command', 'shell'})
	WRITE_TOOLS = frozenset({'edit', 'edit_file', 'multi_replace_file_content', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	__PRE_INIT_ACTIONS = frozenset({'gh_repo_create', 'git_init', 'git_remote_add'})
	__SKIP_EMPTY_EXTS = frozenset({'.csv', '.log', '.md', '.rst', '.tmp', '.txt'})
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.load_and_apply()`
	@classmethod
	def __append_unconsumed_shell(cls, out: list[dict[str, Any]], receipts: Sequence[dict[str, Any]], used_rec: set[int], ctx: Mapping[str, Any]) -> bool:
		cmds = [ev for ev in (ctx['turn'].get('tdd_events') or ()) if isinstance(ev, Mapping) and 'command' == ev.get('kind') and (not ev.get('from_receipt'))]
		used, added = (cls.__used_shell_cmd_indices(cmds, ctx['units'], ctx.get('self_cid')) if cmds else set(), False)
		for idx, rec in enumerate(receipts if cmds else ()):
			if idx not in used_rec and (sha := str(rec.get('command_sha256') or '').strip()) and rec.get('resolved_targets') and None is not (hit := cls.__match_command_event(cmds, rec, used, ctx)):
				cls.__emit_receipt_events(out, rec, hit, sha)
				added = True
		return added
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.record_allowed_call()`
	@classmethod
	def __build_call_data(cls, name: str, args: Mapping[str, Any], parts: Mapping[str, Any] | None, ctx: tuple[Path, Path | None, Path | None, str, str | None]) -> dict[str, Any] | None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		anchor, pay_cwd, eff_turns, prim, eff_tk = ctx
		rows = ExecutionReceiptRepository.query(turns_dir=eff_turns, target_path=anchor, kind=cls.RECEIPT_KIND, conversation_id=prim or None, turn_key=eff_tk) if eff_tk else []
		prior = [ev for row in rows for ev in (row.get('repo_inits') or ()) if isinstance(ev, Mapping) and ev.get('action') in cls.__PRE_INIT_ACTIONS]
		return cls.__build_file_data(name, args, anchor, (pay_cwd, prior)) if None is parts else {'command_sha256': hashlib.sha256(parts['cmd'].encode('utf-8')).hexdigest(), 'concrete_paths': [str(p) for p in parts['concrete']], 'cwd': str(parts['exec_cwd'] or ''), 'repo_inits': parts['cmd_inits'], 'resolved_targets': cls.__resolve_shell_targets(parts['concrete'], parts['pull_tgts'], [*prior, *parts['cmd_inits']], parts['cmd_inits']), 'tool': name}
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.__build_call_data()`
	@classmethod
	def __build_file_data(cls, name: str, args: Mapping[str, Any], target: Path, ctx: tuple[Path | None, Sequence[Mapping[str, Any]]]) -> dict[str, Any] | None:
		from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
		hint = next((args[k] for k in ('Content', 'CodeContent', 'content') if isinstance(args.get(k), str)), None) if name in ('write', 'write_file', 'write_to_file') else None
		info, start = (IssueFirstPreToolEvaluator.resolve_target(target, content=hint, repo_inits=ctx[1]), target if target.is_dir() else target.parent)
		skip = None is info and target.suffix.lower() in cls.__SKIP_EMPTY_EXTS and (not any(((anc / '.git').exists() for anc in (start, *start.parents))))
		resolved = [{'classification': str(info.get('classification') or 'production'), 'path': str(target), 'rel_path': str(info.get('rel_path') or ''), 'repo_root': str(info.get('repo_root') or ''), 'repo_slug': str(info.get('repo_slug') or '')}] if None is not info else []
		return None if skip else {'cwd': str(ctx[0] or ''), 'resolved_targets': resolved, 'target_path': str(target), 'tool': name}
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.__reconcile_units()`
	@classmethod
	def __dp_match(cls, units: Sequence[dict[str, Any]], recs: Sequence[dict[str, Any]], ts_ctx: tuple[list[tuple[int, float]], frozenset[int]], is_sub: bool) -> dict[int, int]:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		n, m = (len(units), len(recs))
		r_ts = [ExecutionReceiptRepository.parse_iso_ts(rec.get('ts')) for rec in recs]
		dp: list[list[tuple[int, float, tuple[int, ...], tuple[tuple[int, int], ...]]]] = [[(0, 0.0, (), ())] * (m + 1) for _ in range(n + 1)]
		for i in range(n - 1, -1, -1):
			u_ev, et = (units[i]['ev'], str(units[i]['ev'].get('tool') or '').strip().lower())
			for j in range(m - 1, -1, -1):
				best, rt = (max((dp[i + 1][j], dp[i][j + 1]), key=lambda t: t[:3]), str(recs[j].get('tool') or '').strip().lower())
				dist = cls.__ts_dist(int(u_ev.get('step', 0)), r_ts[j], ts_ctx, is_sub) if (not et) or (et not in ('apply_patch', 'patch') and ((et in cls.SHELL_TOOLS) == (rt in cls.SHELL_TOOLS))) else None
				if None is not dist:
					cnt, neg_d, neg_js, pairs = dp[i + 1][j + 1]
					best = max(((cnt + 1, neg_d - dist, (-j, *neg_js), ((i, j), *pairs)), best), key=lambda t: t[:3])
				dp[i][j] = best
		return dict(dp[0][0][3])
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.__append_unconsumed_shell()`
	# @used-by :meth:`IssueFirstPreToolReceipt.__materialize_units()`
	@staticmethod
	def __emit_receipt_events(out: list[dict[str, Any]], rec: Mapping[str, Any], template: Mapping[str, Any], cmd_sha: str | None) -> None:
		extra = {k: v for k, v in (('cmd_sha256', cmd_sha), ('sub_step', int(template['sub_step']) if None is not template.get('sub_step') else None), ('subagent_id', str(template['subagent_id']) if template.get('subagent_id') else None)) if None is not v}
		step = int(template.get('step', 0))
		out.extend(({'classification': str(tgt.get('classification') or 'production'), 'from_receipt': True, 'kind': 'code_write', 'path': str(tgt.get('path') or ''), 'rel_path': str(tgt.get('rel_path') or ''), 'repo_root': str(tgt.get('repo_root') or ''), 'repo_slug': str(tgt.get('repo_slug') or ''), 'step': step, **extra} for tgt in (rec.get('resolved_targets') or ()) if isinstance(tgt, Mapping)))
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.load_and_apply()`
	@classmethod
	def __enrich_event_tools(cls, events: Sequence[dict[str, Any]], turn: Mapping[str, Any]) -> list[dict[str, Any]]:
		t_map = {((int(t.get('step', 0)), t.get('sub_step'), str(t.get('subagent_id') or '').strip().lower()), cls.__norm_path_key(t.get('path'))): str(t['tool']).strip() for t in (turn.get('tdd_events') or ()) if isinstance(t, Mapping) and 'file_write' == t.get('kind') and str(t.get('tool') or '').strip()}
		p_pos = {k[0] for k, v in t_map.items() if v.lower() in ('apply_patch', 'patch')}
		return [{**ev, 'tool': tl} if isinstance(ev, Mapping) and 'code_write' == ev.get('kind') and (not ev.get('tool')) and (not ev.get('cmd_sha256')) and (tl := t_map.get(((pos := (int(ev.get('step', 0)), ev.get('sub_step'), str(ev.get('subagent_id') or '').strip().lower())), cls.__norm_path_key(ev.get('path')))) or ('apply_patch' if pos in p_pos else '')) else ev for ev in events]
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.__resolve_identity()`
	# @used-by :meth:`IssueFirstPreToolReceipt.resolve_turn_binding()`
	@staticmethod
	def __extract_payload_cid(pay: Mapping[str, Any]) -> tuple[str, str, Path | None, Path | None, dict[str, Any]]:
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		exp = next((str(pay[k]).strip() for k in ('conversationId', 'conversation_id', 'sessionId', 'sessionID', 'session_id') if str(pay.get(k) or '').strip()), '')
		norm = dict(pay)
		if exp and (not norm.get('conversationId')) and (not norm.get('sessionId')):
			norm['sessionId' if exp.startswith('ses_') or pay.get('session_id') or pay.get('sessionID') else 'conversationId'] = exp
		loc, _, tp, ft = HookWorkspaceLocator.resolve_payload_workspace(norm)
		cid = exp or loc
		plat = str(pay.get('platform') or '').strip().lower() or next((p for cond, p in ((cid.startswith('ses_') and None is tp, 'opencode'), (bool(norm.get('conversationId')) or None is not tp, 'antigravity'), (bool(norm.get('sessionId')), 'codex')) if cond), '')
		return (plat, cid, tp, ft[1] if None is not ft else None, norm)
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.record_allowed_call()`
	@classmethod
	def __extract_shell_parts(cls, args: Mapping[str, Any], pay_cwd: Path | None) -> dict[str, Any] | None:
		cmd = str(args.get('CommandLine') or args.get('command') or args.get('cmd') or '')
		r: dict[str, Any] | None = None
		if cmd.strip():
			from Df.Harness.Command.ShellWriteTargetInspector import ShellWriteTargetInspector
			from Df.Harness.Issue.RepoInitExtractor import RepoInitExtractor
			exec_cwd = cls.__resolve_path(raw_wd, pay_cwd) if (raw_wd := str(args.get('workdir') or args.get('Cwd') or args.get('cwd') or '').strip()) else pay_cwd
			concrete, pull_tgts, cmd_inits = (ShellWriteTargetInspector.concrete_write_targets(cmd, cwd=exec_cwd), ShellWriteTargetInspector.magento_pull_snapshot_targets(cmd, cwd=exec_cwd), RepoInitExtractor(0, cmd, (), cwd=exec_cwd, require_success=False).extract())
			if concrete or pull_tgts or cmd_inits:
				anchors = [*concrete, *pull_tgts, *(Path(str(e['repo_root'])).resolve() for e in cmd_inits if e.get('repo_root'))]
				r = {'anchor': anchors[0] if anchors else (exec_cwd or Path.cwd()), 'cmd': cmd, 'cmd_inits': cmd_inits, 'concrete': concrete, 'exec_cwd': exec_cwd, 'pull_tgts': pull_tgts}
		return r
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.load_and_apply()`
	@classmethod
	def __group_event_units(cls, events: Sequence[dict[str, Any]], self_cid: str | None=None) -> list[dict[str, Any]]:
		units, idx, total, s_low = ([], 0, len(events), str(self_cid or '').strip().lower())
		while idx < total:
			ev = events[idx]
			if not isinstance(ev, Mapping) or 'code_write' != ev.get('kind'):
				units.append({'ev': ev, 'kind': 'raw'})
				idx += 1
			else:
				sha, raw_a = (str(ev.get('cmd_sha256') or '').strip(), str(ev.get('subagent_id') or '').strip().lower())
				actor = '' if raw_a == s_low else raw_a
				end = cls.__shell_unit_end(events, idx, sha) if sha else idx + 1
				units.append({'actor': (actor, bool(actor)), 'cmd_sha': sha or None, 'ev': ev, 'events': list(events[idx:end]), 'key': sha or cls.__norm_path_key(ev.get('path')), 'kind': 'shell' if sha else 'file'})
				idx = end
		return units
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.__append_unconsumed_shell()`
	@classmethod
	def __match_command_event(cls, cmds: Sequence[dict[str, Any]], rec: Mapping[str, Any], used: set[int], ctx: Mapping[str, Any]) -> dict[str, Any] | None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		sha, (actor, is_sub) = (str(rec.get('command_sha256') or '').strip(), ReceiptEventAdapter.receipt_actor(rec, self_actor_id=ctx.get('self_cid')))
		rts, best = (ExecutionReceiptRepository.parse_iso_ts(rec.get('ts')), None)
		for idx, ev in enumerate(cmds):
			out, cmd_s = (ev.get('outcome') or {}, str(ev.get('cmd') or ''))
			if idx not in used and bool(cmd_s) and (not out.get('is_failure')) and out.get('exit_code') in (0, None) and sha == hashlib.sha256(cmd_s.encode('utf-8')).hexdigest() and ReceiptEventAdapter.same_actor(ev, actor, is_sub) and None is not (dist := cls.__ts_dist(int(ev.get('step', 0)), rts, ctx['ts_ctx'], is_sub)) and (None is best or (dist, idx) < best):
				best = (dist, idx)
		if None is not best:
			used.add(best[1])
		return cmds[best[1]] if None is not best else None
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.load_and_apply()`
	@classmethod
	def __materialize_units(cls, units: Sequence[dict[str, Any]], matched: Mapping[int, Mapping[str, Any]], events: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
		init_keys = {cls.__norm_path_key(e.get('repo_root')) or f"slug:{str(e.get('repo_slug') or '').strip().lower()}" for e in events if isinstance(e, Mapping) and 'repo_init' == e.get('kind') and e.get('action') in cls.__PRE_INIT_ACTIONS and (e.get('repo_root') or e.get('repo_slug'))}
		out: list[dict[str, Any]] = []
		for idx, u in enumerate(units):
			if 'raw' == u['kind']:
				out.append(u['ev'])
			elif idx not in matched:
				out.extend(u['events'])
			elif matched[idx].get('resolved_targets'):
				cls.__emit_receipt_events(out, matched[idx], u['ev'], u['cmd_sha'])
			elif any((cls.__norm_path_key(e.get('repo_root')) in init_keys or f"slug:{str(e.get('repo_slug') or '').strip().lower()}" in init_keys for e in u['events'])):
				out.extend(u['events'])
		return out
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.__enrich_event_tools()`
	# @used-by :meth:`IssueFirstPreToolReceipt.__group_event_units()`
	# @used-by :meth:`IssueFirstPreToolReceipt.__materialize_units()`
	# @used-by :meth:`IssueFirstPreToolReceipt.__partition_receipts()`
	# @used-by :meth:`IssueFirstPreToolReceipt.__shell_unit_end()`
	@staticmethod
	def __norm_path_key(raw: Any) -> str:
		return Path(s).as_posix().lower() if (s := str(raw or '').strip()) else ''
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.__resolve_binding()`
	@staticmethod
	def __parent_bind(norm: Mapping[str, Any], plat: str, prim: str, tp: Path | None) -> dict[str, Any] | None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		be = HookWorkspaceLocator.active_backend(tp, None) if 'antigravity' == plat else None
		clean = {k: v for k, v in norm.items() if k not in ('conversationId', 'conversation_id', 'sessionId', 'sessionID', 'session_id', 'transcriptPath')}
		return ActiveTurnPointer.resolve_turn_context({**clean, 'sessionId' if 'opencode' == plat else 'conversationId': prim}, backend_override=be)
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.__reconcile_units()`
	@classmethod
	def __partition_receipts(cls, receipts: Sequence[dict[str, Any]], self_cid: str | None) -> dict[tuple[str, str, str, bool], list[tuple[int, dict[str, Any]]]]:
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		buckets: dict[tuple[str, str, str, bool], list[tuple[int, dict[str, Any]]]] = {}
		for idx, rec in enumerate(receipts):
			actor, is_sub = ReceiptEventAdapter.receipt_actor(rec, self_actor_id=self_cid)
			sha = str(rec.get('command_sha256') or '').strip()
			if (k := sha or cls.__norm_path_key(rec.get('target_path'))):
				buckets.setdefault(('shell' if sha else 'file', k, actor.lower() if is_sub else '', is_sub), []).append((idx, rec))
		return buckets
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.record_allowed_call()`
	@classmethod
	def __raw_file_target(cls, args: Mapping[str, Any], cwd_p: Path | None) -> Path | None:
		raw = str(args.get('Path') or args.get('TargetFile') or args.get('AbsolutePath') or args.get('filePath') or args.get('file_path') or args.get('path') or '').strip()
		target = cls.__resolve_path(raw, cwd_p) if raw else None
		return target if None is not target and (not cls.is_meta_path(target)) else None
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.load_and_apply()`
	@classmethod
	def __reconcile_units(cls, units: Sequence[dict[str, Any]], receipts: Sequence[dict[str, Any]], ts_ctx: tuple[list[tuple[int, float]], frozenset[int]], self_cid: str | None) -> tuple[dict[int, dict[str, Any]], set[int]]:
		u_parts: dict[tuple[str, str, str, bool], list[tuple[int, dict[str, Any]]]] = {}
		for idx, u in enumerate(units):
			if 'raw' != u['kind']:
				u_parts.setdefault((u['kind'], u['key'], u['actor'][0], u['actor'][1]), []).append((idx, u))
		r_parts, matched, used_rec = (cls.__partition_receipts(receipts, self_cid), {}, set())
		for pk, u_list in u_parts.items():
			if (r_list := r_parts.get(pk)):
				for ui, ri in cls.__dp_match([u for _, u in u_list], [r for _, r in r_list], ts_ctx, pk[3]).items():
					matched[u_list[ui][0]] = r_list[ri][1]
					used_rec.add(r_list[ri][0])
		return (matched, used_rec)
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.__resolve_identity()`
	# @used-by :meth:`IssueFirstPreToolReceipt.resolve_turn_binding()`
	@classmethod
	def __resolve_binding(cls, norm: Mapping[str, Any], plat: str, cid: str, tp: Path | None) -> tuple[str, Path | None, str | None]:
		if (not cid) or plat not in ('antigravity', 'codex', 'opencode'):
			r: tuple[str, Path | None, str | None] = (cid, None, None)
		elif 'codex' == plat:
			from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
			r = (TurnScopeResolver.resolve_primary_cid('codex', cid) or cid, None, None)
		else:
			from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
			bind = ActiveTurnPointer.resolve_turn_context(dict(norm))
			b_sid = str((bind or {}).get('session_id') or '').strip().lower()
			prim = cid if b_sid and b_sid == cid.lower() else cls.__resolve_sub_parent(norm, plat, cid, tp)
			if prim and prim.lower() != cid.lower() and (not b_sid or b_sid != prim.lower()):
				bind = cls.__parent_bind(norm, plat, prim, tp)
				b_sid = str((bind or {}).get('session_id') or '').strip().lower()
			hit = bool(b_sid and b_sid == prim.lower())
			r = (prim, Path(bind['turns_dir']).resolve() if hit and bind.get('turns_dir') else None, str(bind.get('turn_key') or '').strip() or None if hit else None)
		return r
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.__resolve_shell_targets()`
	@staticmethod
	def __resolve_concrete(wt: Path, all_inits: Sequence[Mapping[str, Any]]) -> dict[str, Any] | None:
		from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
		info = IssueFirstPreToolEvaluator.resolve_target(wt, repo_inits=all_inits)
		if None is not info:
			r: dict[str, Any] | None = {'classification': str(info.get('classification') or 'production'), 'path': str(wt), 'rel_path': str(info.get('rel_path') or ''), 'repo_root': str(info.get('repo_root') or ''), 'repo_slug': str(info.get('repo_slug') or '')}
		else:
			from Df.Harness.Tdd.CodeClassifier import CodeClassifier
			from Df.Harness.lib.issue import dfh_is_excluded_meta_rel
			r = next(({'classification': CodeClassifier(wt).classify(), 'path': str(wt), 'rel_path': rel, 'repo_root': str(rr), 'repo_slug': str(ev['repo_slug'])} for ev in all_inits if 'git_dir_copy' == ev.get('action') and ev.get('repo_slug') and ev.get('repo_root') and wt.is_relative_to(rr := Path(str(ev['repo_root'])).resolve()) and wt != rr and (not dfh_is_excluded_meta_rel(rel := wt.relative_to(rr).as_posix()))), None)
		return r
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.record_allowed_call()`
	@classmethod
	def __resolve_identity(cls, payload: Mapping[str, Any], anchor: Path, cwd_p: Path | None) -> tuple[str, str, str, Path | None, str | None]:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		plat, act_cid, tp, f_dir, norm = cls.__extract_payload_cid(payload)
		prim, b_dir, b_tk = cls.__resolve_binding(norm, plat, act_cid, tp)
		eff = None if str(os.environ.get('HARNESS_EXECUTION_RECEIPTS_DIR') or '').strip() else (next((d for d in (b_dir, f_dir) if None is not d and d.is_dir()), None) or (ExecutionReceiptRepository.resolve_turns_dir(target_path=cwd_p) if None is not cwd_p else None) or ExecutionReceiptRepository.resolve_turns_dir(target_path=anchor))
		exp_tk = str(payload.get('turn_key') or payload.get('turnKey') or '').strip()
		same_bind = None is eff or (None is not b_dir and eff.resolve() == b_dir)
		return (plat, prim, act_cid, eff, exp_tk or (b_tk if same_bind else None))
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.__extract_shell_parts()`
	# @used-by :meth:`IssueFirstPreToolReceipt.__raw_file_target()`
	@staticmethod
	def __resolve_path(raw: str, base: Path | None) -> Path:
		from Df.Harness.Git.HostPathNormalizer import HostPathNormalizer
		cand = HostPathNormalizer(raw).normalize()
		return cand.resolve() if cand.is_absolute() else ((base / cand).resolve() if None is not base else cand.resolve())
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.__build_call_data()`
	# @used-by tests/61–80/71.py::T71::t9
	@classmethod
	def __resolve_shell_targets(cls, concrete: Sequence[Path], pull_tgts: Sequence[Path], all_inits: Sequence[Mapping[str, Any]], cmd_inits: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
		# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
		from Df.Harness.Gate.RepoOwnershipSpecification import RepoOwnershipSpecification
		out = [e for wt in concrete if None is not (e := cls.__resolve_concrete(wt, all_inits))]
		out.extend(({'classification': 'production', 'path': str((rr := Path(str(ev['repo_root'])).resolve()) / '.git'), 'rel_path': '.git', 'repo_root': str(rr), 'repo_slug': str(ev['repo_slug'])} for ev in cmd_inits if 'git_dir_copy' == ev.get('action') and ev.get('repo_slug') and ev.get('repo_root')))
		out.extend(({'classification': 'production', 'path': str(store), 'rel_path': 'magento-sync:pull-snapshot', 'repo_root': str(rr), 'repo_slug': slug} for store in pull_tgts if (slug := RepoOwnershipSpecification.governed_origin_slug(rr := next((anc for anc in (store, *store.parents) if anc.is_dir() and (anc / '.git').exists()), store)))))
		return out
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.__resolve_binding()`
	@staticmethod
	def __resolve_sub_parent(norm: Mapping[str, Any], plat: str, cid: str, tp: Path | None) -> str:
		if 'opencode' == plat:
			from Df.Harness.lib.hook_opencode_pretool_ops import dfh_oc_root_parent_cid
			r = dfh_oc_root_parent_cid(dict(norm), cid) or cid
		else:
			from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
			from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
			be = HookWorkspaceLocator.active_backend(tp, None)
			r = (HookWorkspaceLocator.summary_parent_cid(be, cid.lower()) if None is not be and (be / 'conversation_summaries.db').is_file() else TurnScopeResolver.resolve_primary_cid('antigravity', cid)) or cid
		return r
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.__group_event_units()`
	@classmethod
	def __shell_unit_end(cls, events: Sequence[dict[str, Any]], idx: int, sha: str) -> int:
		ev, end, total = (events[idx], idx + 1, len(events))
		grp, seen = ((ev.get('step'), ev.get('sub_step'), ev.get('subagent_id'), sha), {cls.__norm_path_key(ev.get('path'))} - {''})
		while end < total and isinstance(events[end], Mapping) and 'code_write' == events[end].get('kind') and grp == (events[end].get('step'), events[end].get('sub_step'), events[end].get('subagent_id'), str(events[end].get('cmd_sha256') or '').strip()):
			if (npk := cls.__norm_path_key(events[end].get('path'))) and npk in seen:
				break
			seen.update((npk,) if npk else ())
			end += 1
		return end
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.__dp_match()`
	# @used-by :meth:`IssueFirstPreToolReceipt.__match_command_event()`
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
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.__append_unconsumed_shell()`
	@staticmethod
	def __used_shell_cmd_indices(cmds: Sequence[dict[str, Any]], units: Sequence[dict[str, Any]], self_cid: str | None=None) -> set[int]:
		used, s_low = (set(), str(self_cid or '').strip().lower())
		c_meta = [(idx, int(ev.get('step', 0)), ev.get('sub_step'), '' if (a := str(ev.get('subagent_id') or '').strip().lower()) == s_low else a, hashlib.sha256(str(ev.get('cmd') or '').encode('utf-8')).hexdigest()) for idx, ev in enumerate(cmds) if str(ev.get('cmd') or '') and (not (ev.get('outcome') or {}).get('is_failure')) and (ev.get('outcome') or {}).get('exit_code') in (0, None)]
		for u in (x for x in units if 'shell' == x['kind']):
			u_st, u_sub, u_act, u_sha = (int(u['ev'].get('step', 0)), u['ev'].get('sub_step'), u['actor'][0], u['key'])
			cands = [i for pred in (lambda ss: ss == u_sub, lambda ss: None is u_sub or None is ss) for i, st, ss, act, sha in c_meta if i not in used and st == u_st and act == u_act and sha == u_sha and pred(ss)]
			used.update(cands[:1])
		return used
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.__raw_file_target()`
	@staticmethod
	def is_meta_path(path: Path) -> bool:
		parts = path.parts
		wt = next((i + 4 for i in range(len(parts) - 3) if ('\ua616', 'data', 'worktrees') == (parts[i], parts[i + 1].lower(), parts[i + 2].lower())), 0)
		return any((p in ('\ua616', '\ua66e', '.git') for p in parts[wt:]))
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :func:`Df.Harness.lib.completion_checks.dfh_issue_first_status()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__reconcile_opencode_events()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.extract_antigravity_events()`
	# @used-by tests/61–80/68.py::T68::t10
	# @used-by tests/61–80/68.py::T68::t11
	# @used-by tests/61–80/68.py::T68::t12
	# @used-by tests/61–80/68.py::T68::t14
	# @used-by tests/61–80/68.py::T68::t4
	@classmethod
	def load_and_apply(cls, events: Sequence[dict[str, Any]], root: str | Path, turn: Mapping[str, Any], scope: Mapping[str, Any] | None=None) -> list[dict[str, Any]]:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		sc = scope or {}
		cid = str(sc.get('conversation_id') or turn.get('conversation_id') or '').strip() or None
		self_cid, tk = (str(sc.get('self_actor_id') or '').strip() or cid, str(sc.get('turn_key') or turn.get('turn_key') or '').strip() or None)
		receipts = ExecutionReceiptRepository.query(turns_dir=sc.get('turns_dir'), target_path=Path(root), kind=cls.RECEIPT_KIND, conversation_id=cid, turn_key=tk, start_ts=turn.get('request_timestamp'), end_ts=turn.get('response_timestamp')) if cid or tk else []
		if not receipts:
			r = list(events or ())
		else:
			ts_pairs = sorted([(int(k), ts) for k, v in (turn.get('step_timestamps') or {}).items() if str(k).lstrip('-').isdigit() and None is not (ts := ExecutionReceiptRepository.parse_iso_ts(v))], key=lambda item: (item[1], item[0]))
			act_steps = frozenset((int(e.get('step', 0)) for e in (*(events or ()), *(turn.get('tdd_events') or ())) if isinstance(e, Mapping) and (not e.get('from_receipt')) and (not e.get('subagent_id'))))
			units = cls.__group_event_units(cls.__enrich_event_tools(events or (), turn), self_cid)
			matched, used_rec = cls.__reconcile_units(units, receipts, (ts_pairs, act_steps), self_cid)
			r = cls.__materialize_units(units, matched, events or ())
			if cls.__append_unconsumed_shell(r, receipts, used_rec, {'self_cid': self_cid, 'ts_ctx': (ts_pairs, act_steps), 'turn': turn, 'units': units}):
				r.sort(key=lambda item: (int(item.get('step', 0)), int(item.get('sub_step', -1)), 0 if 'issue_action' == item.get('kind') else 1))
		return r
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`Df.Harness.Aspect.Observers.PreToolReceiptObserver.PreToolReceiptObserver.__record_issue_first_receipt()`
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__record_issue_first_receipt()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__flush_issue_first_receipt()`
	# @used-by tests/61–80/68.py::T68::t1
	# @used-by tests/61–80/68.py::T68::t10
	# @used-by tests/61–80/68.py::T68::t12
	# @used-by tests/61–80/68.py::T68::t13
	# @used-by tests/61–80/68.py::T68::t2
	# @used-by tests/61–80/68.py::T68::t3
	# @used-by tests/61–80/68.py::T68::t4
	# @used-by tests/61–80/68.py::T68::t7
	# @used-by tests/61–80/68.py::T68::t8
	# @used-by tests/61–80/68.py::T68::t9
	@classmethod
	def record_allowed_call(cls, name: str, args: Mapping[str, Any], payload: Mapping[str, Any], decision: Mapping[str, Any]) -> dict[str, Any] | None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		r: dict[str, Any] | None = None
		if 'allow' == decision.get('decision') and name in (cls.SHELL_TOOLS | cls.WRITE_TOOLS) and (not ExecutionReceiptRepository.is_suppressed(from_runner=True)):
			pay = payload or {}
			pay_cwd = Path(str(pay['cwd']).strip()).resolve() if str(pay.get('cwd') or '').strip() else None
			parts = cls.__extract_shell_parts(args or {}, pay_cwd) if name in cls.SHELL_TOOLS else None
			anchor = parts['anchor'] if None is not parts else cls.__raw_file_target(args or {}, pay_cwd)
			if None is not anchor and (name not in cls.SHELL_TOOLS or None is not parts):
				plat, prim, act_cid, eff_turns, eff_tk = cls.__resolve_identity(pay, anchor, pay_cwd)
				if None is not (data := cls.__build_call_data(name, args or {}, parts, (anchor, pay_cwd, eff_turns, prim, eff_tk))):
					r = ExecutionReceiptRepository.record(cls.RECEIPT_KIND, data, target_path=anchor, turns_dir=eff_turns, conversation_id=prim or None, actor_conversation_id=act_cid or None, platform=plat or None, turn_key=eff_tk, from_runner=True, skip_session_lookup=True)
		return r
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__antigravity_receipt_turn()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__reconcile_opencode_events()`
	@classmethod
	def resolve_turn_binding(cls, payload: Mapping[str, Any]) -> tuple[str, Path | None, str | None]:
		plat, act_cid, tp, _, norm = cls.__extract_payload_cid(payload or {})
		return cls.__resolve_binding(norm, plat, act_cid, tp)