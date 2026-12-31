# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
# 2026-12-31
# "Widen Antigravity shell hook matchers with legacy parity":
# https://github.com/dmitry-ai/harness/issues/1493
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
import hashlib
import os
# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
class IssueFirstPreToolReceipt:
	RECEIPT_KIND = 'issue_first_pretool'
	SHELL_TOOLS = ShellCallNormalizer.SHELL_TOOLS
	WRITE_TOOLS = frozenset({'edit', 'edit_file', 'multi_replace_file_content', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	__PRE_INIT_ACTIONS = frozenset({'gh_repo_create', 'git_init', 'git_remote_add'})
	__SKIP_EMPTY_EXTS = frozenset({'.csv', '.log', '.md', '.rst', '.tmp', '.txt'})
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.__persist_allowed()`
	@staticmethod
	def __build_call_data(name: str, args: Mapping[str, Any], parts: Mapping[str, Any] | None, ctx: tuple[Path, Path | None, Path | None, str, str | None]) -> dict[str, Any] | None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		anchor, pay_cwd, eff_turns, prim, eff_tk = ctx
		rows = ExecutionReceiptRepository.query(turns_dir=eff_turns, target_path=anchor, kind=IssueFirstPreToolReceipt.RECEIPT_KIND, conversation_id=prim or None, turn_key=eff_tk) if eff_tk else []
		prior = [ev for row in rows for ev in (row.get('repo_inits') or ()) if isinstance(ev, Mapping) and ev.get('action') in IssueFirstPreToolReceipt.__PRE_INIT_ACTIONS]
		return IssueFirstPreToolReceipt.__build_file_data(name, args, anchor, (pay_cwd, prior)) if None is parts else {'command_sha256': hashlib.sha256(parts['cmd'].encode('utf-8')).hexdigest(), 'concrete_paths': [str(p) for p in parts['concrete']], 'cwd': str(parts['exec_cwd'] or ''), 'repo_inits': parts['cmd_inits'], 'resolved_targets': IssueFirstPreToolReceipt.__resolve_shell_targets(parts['concrete'], parts['pull_tgts'], [*prior, *parts['cmd_inits']], parts['cmd_inits']), 'tool': name}
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.__build_call_data()`
	@staticmethod
	def __build_file_data(name: str, args: Mapping[str, Any], target: Path, ctx: tuple[Path | None, Sequence[Mapping[str, Any]]]) -> dict[str, Any] | None:
		from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
		hint = next((args[k] for k in ('Content', 'CodeContent', 'content') if isinstance(args.get(k), str)), None) if name in ('write', 'write_file', 'write_to_file') else None
		info, start = (IssueFirstPreToolEvaluator.resolve_target(target, content=hint, repo_inits=ctx[1]), target if target.is_dir() else target.parent)
		skip = None is info and target.suffix.lower() in IssueFirstPreToolReceipt.__SKIP_EMPTY_EXTS and (not any(((anc / '.git').exists() for anc in (start, *start.parents))))
		resolved = [{'classification': str(info.get('classification') or 'production'), 'path': str(target), 'rel_path': str(info.get('rel_path') or ''), 'repo_root': str(info.get('repo_root') or ''), 'repo_slug': str(info.get('repo_slug') or '')}] if None is not info else []
		return None if skip else {'cwd': str(ctx[0] or ''), 'resolved_targets': resolved, 'target_path': str(target), 'tool': name}
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstPreToolReceipt.record_allowed_call()`
	# @used-by :meth:`IssueFirstPreToolReceipt.record_post_tool_call()`
	@staticmethod
	def __call_meta(pay: Mapping[str, Any]) -> tuple[str, int | None]:
		tc = pay.get('toolCall') if isinstance(pay.get('toolCall'), Mapping) else {}
		tcid = next((s for raw in (tc.get('id'), pay.get('tool_call_id'), pay.get('toolCallId')) if (s := str(raw or '').strip())), '')
		raw_st = next((v for k in ('stepIdx', 'step_idx', 'stepIndex') if int is type(v := pay.get(k))), None)
		return (tcid, raw_st)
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
	@staticmethod
	def __extract_shell_parts(args: Mapping[str, Any], pay_cwd: Path | None) -> dict[str, Any] | None:
		cmd = str(args.get('CommandLine') or args.get('command') or args.get('cmd') or '')
		r: dict[str, Any] | None = None
		if cmd.strip():
			from Df.Harness.Command.ShellWriteTargetInspector import ShellWriteTargetInspector
			from Df.Harness.Issue.RepoInitExtractor import RepoInitExtractor
			exec_cwd = IssueFirstPreToolReceipt.__resolve_path(raw_wd, pay_cwd) if (raw_wd := str(args.get('workdir') or args.get('Cwd') or args.get('cwd') or '').strip()) else pay_cwd
			concrete, pull_tgts, cmd_inits = (ShellWriteTargetInspector.concrete_write_targets(cmd, cwd=exec_cwd), ShellWriteTargetInspector.magento_pull_snapshot_targets(cmd, cwd=exec_cwd), RepoInitExtractor(0, cmd, (), cwd=exec_cwd, require_success=False).extract())
			if concrete or pull_tgts or cmd_inits:
				anchors = [*concrete, *pull_tgts, *(Path(str(e['repo_root'])).resolve() for e in cmd_inits if e.get('repo_root'))]
				r = {'anchor': anchors[0] if anchors else (exec_cwd or Path.cwd()), 'cmd': cmd, 'cmd_inits': cmd_inits, 'concrete': concrete, 'exec_cwd': exec_cwd, 'pull_tgts': pull_tgts}
		return r
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.__resolve_binding()`
	@staticmethod
	def __parent_bind(norm: Mapping[str, Any], plat: str, prim: str, tp: Path | None) -> dict[str, Any] | None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		be = HookWorkspaceLocator.active_backend(tp, None) if 'antigravity' == plat else None
		clean = {k: v for k, v in norm.items() if k not in ('conversationId', 'conversation_id', 'sessionId', 'sessionID', 'session_id', 'transcriptPath')}
		return ActiveTurnPointer.resolve_turn_context({**clean, 'sessionId' if 'opencode' == plat else 'conversationId': prim}, backend_override=be)
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstPreToolReceipt.record_allowed_call()`
	@staticmethod
	def __persist_allowed(name: str, args: Mapping[str, Any], pay: Mapping[str, Any], ctx: tuple[bool, Mapping[str, Any] | None, Path, Path | None, str, int | None]) -> dict[str, Any] | None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		is_sh, parts, anchor, pay_cwd, tcid, step_idx = ctx
		plat, prim, act_cid, eff_turns, eff_tk = IssueFirstPreToolReceipt.__resolve_identity(pay, anchor, pay_cwd)
		if is_sh and (tcid or None is not step_idx):
			from Df.Harness.Issue.IssueFirstPostToolReceipt import IssueFirstPostToolReceipt
			IssueFirstPostToolReceipt.capture_pre_call_snapshot(args, pay, IssueFirstPreToolReceipt.__shell_ctx(name, args, parts, (plat, prim, act_cid, eff_turns, eff_tk, pay_cwd)))
		data = IssueFirstPreToolReceipt.__build_call_data(name, args, parts, (anchor, pay_cwd, eff_turns, prim, eff_tk)) if (not is_sh) or None is not parts else None
		if None is not data:
			data.update({k: v for k, v in (('step_idx', step_idx), ('tool_call_id', tcid)) if None is not v and '' != v})
			r = ExecutionReceiptRepository.record(IssueFirstPreToolReceipt.RECEIPT_KIND, data, target_path=anchor, turns_dir=eff_turns, conversation_id=prim or None, actor_conversation_id=act_cid or None, platform=plat or None, turn_key=eff_tk, from_runner=True, skip_session_lookup=True)
		else:
			r = None
		return r
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.record_allowed_call()`
	@staticmethod
	def __raw_file_target(args: Mapping[str, Any], cwd_p: Path | None) -> Path | None:
		raw = str(args.get('Path') or args.get('TargetFile') or args.get('AbsolutePath') or args.get('filePath') or args.get('file_path') or args.get('path') or '').strip()
		target = IssueFirstPreToolReceipt.__resolve_path(raw, cwd_p) if raw else None
		return target if None is not target and (not IssueFirstPreToolReceipt.is_meta_path(target)) else None
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.__resolve_identity()`
	# @used-by :meth:`IssueFirstPreToolReceipt.resolve_turn_binding()`
	@staticmethod
	def __resolve_binding(norm: Mapping[str, Any], plat: str, cid: str, tp: Path | None) -> tuple[str, Path | None, str | None]:
		if (not cid) or plat not in ('antigravity', 'codex', 'opencode'):
			r: tuple[str, Path | None, str | None] = (cid, None, None)
		elif 'codex' == plat:
			from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
			r = (TurnScopeResolver.resolve_primary_cid('codex', cid) or cid, None, None)
		else:
			from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
			bind = ActiveTurnPointer.resolve_turn_context(dict(norm))
			b_sid = str((bind or {}).get('session_id') or '').strip().lower()
			prim = cid if b_sid and b_sid == cid.lower() else IssueFirstPreToolReceipt.__resolve_sub_parent(norm, plat, cid, tp)
			if prim and prim.lower() != cid.lower() and (not b_sid or b_sid != prim.lower()):
				bind = IssueFirstPreToolReceipt.__parent_bind(norm, plat, prim, tp)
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
	# @used-by :meth:`IssueFirstPreToolReceipt.__persist_allowed()`
	# @used-by :meth:`IssueFirstPreToolReceipt.record_post_tool_call()`
	@staticmethod
	def __resolve_identity(payload: Mapping[str, Any], anchor: Path, cwd_p: Path | None) -> tuple[str, str, str, Path | None, str | None]:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		plat, act_cid, tp, f_dir, norm = IssueFirstPreToolReceipt.__extract_payload_cid(payload)
		prim, b_dir, b_tk = IssueFirstPreToolReceipt.__resolve_binding(norm, plat, act_cid, tp)
		eff = None if str(os.environ.get('HARNESS_EXECUTION_RECEIPTS_DIR') or '').strip() else (next((d for d in (b_dir, f_dir) if None is not d and d.is_dir()), None) or (ExecutionReceiptRepository.resolve_turns_dir(target_path=cwd_p) if None is not cwd_p else None) or ExecutionReceiptRepository.resolve_turns_dir(target_path=anchor))
		exp_tk = str(payload.get('turn_key') or payload.get('turnKey') or '').strip()
		same_bind = None is eff or (None is not b_dir and eff.resolve() == b_dir)
		return (plat, prim, act_cid, eff, exp_tk or (b_tk if same_bind else None))
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.__extract_shell_parts()`
	# @used-by :meth:`IssueFirstPreToolReceipt.__raw_file_target()`
	# @used-by :meth:`IssueFirstPreToolReceipt.__shell_anchor()`
	# @used-by :meth:`IssueFirstPreToolReceipt.__shell_ctx()`
	@staticmethod
	def __resolve_path(raw: str, base: Path | None) -> Path:
		from Df.Harness.Git.HostPathNormalizer import HostPathNormalizer
		cand = HostPathNormalizer(raw).normalize()
		return cand.resolve() if cand.is_absolute() else ((base / cand).resolve() if None is not base else cand.resolve())
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`IssueFirstPreToolReceipt.__build_call_data()`
	# @used-by tests/61–80/71.py::T71::t9
	@staticmethod
	def __resolve_shell_targets(concrete: Sequence[Path], pull_tgts: Sequence[Path], all_inits: Sequence[Mapping[str, Any]], cmd_inits: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
		# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
		from Df.Harness.Gate.RepoOwnershipSpecification import RepoOwnershipSpecification
		out = [e for wt in concrete if None is not (e := IssueFirstPreToolReceipt.__resolve_concrete(wt, all_inits))]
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
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstPreToolReceipt.record_allowed_call()`
	# @used-by :meth:`IssueFirstPreToolReceipt.record_post_tool_call()`
	@staticmethod
	def __shell_anchor(args: Mapping[str, Any], pay: Mapping[str, Any], parts: Mapping[str, Any] | None, pay_cwd: Path | None) -> Path | None:
		if None is not parts:
			r: Path | None = parts['anchor']
		else:
			raw_wd = str(args.get('workdir') or args.get('Cwd') or args.get('cwd') or '').strip()
			ws = pay.get('workspacePaths')
			ws0 = ws if isinstance(ws, str) else (ws[0] if isinstance(ws, Sequence) and ws else '')
			r = IssueFirstPreToolReceipt.__resolve_path(raw_wd, pay_cwd) if raw_wd else (pay_cwd or (IssueFirstPreToolReceipt.__resolve_path(str(ws0).strip(), None) if str(ws0).strip() else None))
		return r
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstPreToolReceipt.__persist_allowed()`
	# @used-by :meth:`IssueFirstPreToolReceipt.record_post_tool_call()`
	@staticmethod
	def __shell_ctx(name: str, args: Mapping[str, Any], parts: Mapping[str, Any] | None, ident: tuple[Any, ...]) -> dict[str, Any]:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		plat, prim, act_cid, eff_turns, eff_tk, pay_cwd = ident
		exec_cwd = parts['exec_cwd'] if None is not parts else (IssueFirstPreToolReceipt.__resolve_path(rw, pay_cwd) if (rw := str(args.get('workdir') or args.get('Cwd') or args.get('cwd') or '').strip()) else pay_cwd)
		cmd = str(args.get('CommandLine') or args.get('command') or args.get('cmd') or '')
		extra = [*parts['concrete'], *parts['pull_tgts'], *(Path(str(e['repo_root'])) for e in parts['cmd_inits'] if e.get('repo_root'))] if None is not parts else []
		tdir = ExecutionReceiptRepository.resolve_turns_dir(exec_cwd or pay_cwd, explicit_turns_dir=eff_turns)
		return {'actor_cid': act_cid, 'cmd_sha': hashlib.sha256(cmd.encode('utf-8')).hexdigest() if cmd.strip() else '', 'exec_cwd': exec_cwd, 'extra_roots': extra, 'platform': plat, 'primary_cid': prim, 'tool': name, 'turn_key': eff_tk, 'turns_dir': tdir}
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
	# @used-by tests/101–120/109.py
	# @used-by tests/101–120/109.py::T109::t12
	# @used-by tests/101–120/109.py::T109::t13
	# @used-by tests/101–120/109.py::T109::t14
	# @used-by tests/101–120/109.py::T109::t16
	# @used-by tests/101–120/109.py::T109::t4
	# @used-by tests/101–120/109.py::T109::t6
	# @used-by tests/101–120/109.py::T109::t7
	# @used-by tests/101–120/109.py::T109::t8
	# @used-by tests/101–120/109.py::T109::t9
	# @used-by tests/101–120/111.py
	# @used-by tests/101–120/111.py::T111::t1
	# @used-by tests/61–80/68.py::T68::t10
	# @used-by tests/61–80/68.py::T68::t11
	# @used-by tests/61–80/68.py::T68::t12
	# @used-by tests/61–80/68.py::T68::t14
	# @used-by tests/61–80/68.py::T68::t4
	@staticmethod
	def load_and_apply(events: Sequence[dict[str, Any]], root: str | Path, turn: Mapping[str, Any], scope: Mapping[str, Any] | None=None) -> list[dict[str, Any]]:
		# 2026-12-28
		# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
		# https://github.com/dmitry-ai/harness/issues/1156
		from Df.Harness.Issue.IssueFirstReceiptReconciler import IssueFirstReceiptReconciler
		return IssueFirstReceiptReconciler.load_and_apply(events, root, turn, scope)
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`Df.Harness.Aspect.Observers.PreToolReceiptObserver.PreToolReceiptObserver.__record_issue_first_receipt()`
	# @used-by :meth:`Df.Harness.Gate.PreToolPostAllowRecorder.PreToolPostAllowRecorder.__record_issue_first_receipt()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__flush_issue_first_receipt()`
	# @used-by tests/101–120/109.py::T109::t10
	# @used-by tests/101–120/109.py::T109::t5
	# @used-by tests/101–120/109.py::T109::t6
	# @used-by tests/101–120/111.py::T111::t1
	# @used-by tests/61–80/68.py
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
	@staticmethod
	def record_allowed_call(name: str, args: Mapping[str, Any], payload: Mapping[str, Any], decision: Mapping[str, Any]) -> dict[str, Any] | None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		r: dict[str, Any] | None = None
		if 'allow' == decision.get('decision') and name in (IssueFirstPreToolReceipt.SHELL_TOOLS | IssueFirstPreToolReceipt.WRITE_TOOLS) and (not ExecutionReceiptRepository.is_suppressed(from_runner=True)):
			pay, is_sh = (payload or {}, name in IssueFirstPreToolReceipt.SHELL_TOOLS)
			pay_cwd = Path(str(pay['cwd']).strip()).resolve() if str(pay.get('cwd') or '').strip() else None
			parts = IssueFirstPreToolReceipt.__extract_shell_parts(args or {}, pay_cwd) if is_sh else None
			anchor = IssueFirstPreToolReceipt.__shell_anchor(args or {}, pay, parts, pay_cwd) if is_sh else IssueFirstPreToolReceipt.__raw_file_target(args or {}, pay_cwd)
			# 2026-12-28
			# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
			# https://github.com/dmitry-ai/harness/issues/1156
			tcid, step_idx = IssueFirstPreToolReceipt.__call_meta(pay)
			if None is not anchor and ((not is_sh) or None is not parts or tcid or None is not step_idx):
				r = IssueFirstPreToolReceipt.__persist_allowed(name, args or {}, pay, (is_sh, parts, anchor, pay_cwd, tcid, step_idx))
		return r
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`Df.Harness.Hook.PostToolDeltaHook.PostToolDeltaHook.evaluate()`
	# @used-by tests/101–120/109.py::T109::t10
	# @used-by tests/101–120/109.py::T109::t14
	# @used-by tests/101–120/109.py::T109::t6
	@staticmethod
	def record_post_tool_call(name: str, args: Mapping[str, Any], payload: Mapping[str, Any]) -> dict[str, Any] | None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		r, pay = (None, payload or {})
		tcid, step_idx = IssueFirstPreToolReceipt.__call_meta(pay)
		if name in IssueFirstPreToolReceipt.SHELL_TOOLS and (tcid or None is not step_idx) and (not ExecutionReceiptRepository.is_suppressed(from_runner=True)):
			pay_cwd = Path(str(pay['cwd']).strip()).resolve() if str(pay.get('cwd') or '').strip() else None
			anchor = IssueFirstPreToolReceipt.__shell_anchor(args or {}, pay, None, pay_cwd)
			if None is not anchor:
				from Df.Harness.Issue.IssueFirstPostToolReceipt import IssueFirstPostToolReceipt
				plat, prim, act_cid, eff_turns, eff_tk = IssueFirstPreToolReceipt.__resolve_identity(pay, anchor, pay_cwd)
				r = IssueFirstPostToolReceipt.record_post_tool_delta(args or {}, pay, IssueFirstPreToolReceipt.__shell_ctx(name, args or {}, None, (plat, prim, act_cid, eff_turns, eff_tk, pay_cwd)))
		return r
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__antigravity_receipt_turn()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__reconcile_opencode_events()`
	@staticmethod
	def resolve_turn_binding(payload: Mapping[str, Any]) -> tuple[str, Path | None, str | None]:
		plat, act_cid, tp, _, norm = IssueFirstPreToolReceipt.__extract_payload_cid(payload or {})
		return IssueFirstPreToolReceipt.__resolve_binding(norm, plat, act_cid, tp)