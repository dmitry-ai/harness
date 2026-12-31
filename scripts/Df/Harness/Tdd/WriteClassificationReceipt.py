# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
import os
class WriteClassificationReceipt:
	WRITE_TOOLS = frozenset({'edit', 'edit_file', 'multi_replace_file_content', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	__EDIT_FAMILY = frozenset({'edit', 'edit_file', 'multi_replace_file_content', 'replace_file_content'})
	__FAST_NON_CODE_EXTS = frozenset({'.csv', '.ini', '.json', '.jsonl', '.log', '.md', '.rst', '.toml', '.txt', '.xml', '.yaml', '.yml'})
	__WRITE_FAMILY = frozenset({'write', 'write_file', 'write_to_file'})
	# @used-by :meth:`WriteClassificationReceipt.resolve_write_texts()`
	@classmethod
	def __apply_chunks(cls, old_disk: str | None, chunks: Any) -> str | None:
		r: str | None = None
		if None is not old_disk and isinstance(chunks, Sequence) and (not isinstance(chunks, (str, bytes))) and chunks:
			spans: list[tuple[int, int, str]] = []
			ok = True
			for ch in chunks:
				hits = cls.__find_chunk_spans(old_disk, ch) if isinstance(ch, Mapping) else []
				if not hits:
					ok = False
					break
				spans.extend(hits)
			if ok:
				r = cls.__splice_spans(old_disk, spans)
		return r
	# @used-by :meth:`WriteClassificationReceipt.resolve_write_texts()`
	@classmethod
	def __apply_edits(cls, old_disk: str | None, edits: Sequence[Mapping[str, Any]]) -> str | None:
		r: str | None = None
		if None is not old_disk and edits:
			spans: list[tuple[int, int, str]] = []
			ok = True
			for ed in edits:
				tgt = ed.get('Target') if isinstance(ed, Mapping) else None
				repl = ed.get('Replacement') if isinstance(ed, Mapping) else None
				hits = cls.__find_all_spans(old_disk, tgt, repl) if isinstance(tgt, str) and tgt and isinstance(repl, str) else []
				if not hits:
					ok = False
					break
				spans.extend(hits)
			if ok:
				r = cls.__splice_spans(old_disk, spans)
		return r
	# @used-by :meth:`WriteClassificationReceipt.__resolve_payload_identity()`
	@staticmethod
	def __detect_platform(norm_pay: Mapping[str, Any], raw_cid: str, t_path: Path | None) -> str:
		p_raw = str(norm_pay.get('platform') or '').strip().lower()
		if 'opencode' == p_raw or (raw_cid.startswith('ses_') and None is t_path):
			r = 'opencode'
		elif norm_pay.get('conversationId') or None is not t_path:
			r = 'antigravity'
		elif norm_pay.get('sessionId'):
			r = 'codex'
		else:
			r = ''
		return r
	# @used-by :meth:`WriteClassificationReceipt.resolve_write_texts()`
	@staticmethod
	def __extract_edit_pairs(args: Mapping[str, Any]) -> list[dict[str, Any]]:
		raw_edits = args.get('Edits')
		if isinstance(raw_edits, Sequence) and (not isinstance(raw_edits, (str, bytes))) and raw_edits:
			r = [dict(ed) for ed in raw_edits if isinstance(ed, Mapping)]
		elif isinstance(args.get('Target'), str) and isinstance(args.get('Replacement'), str):
			r = [{'Target': args['Target'], 'Replacement': args['Replacement']}]
		elif isinstance(args.get('oldString'), str) and isinstance(args.get('newString'), str):
			r = [{'Target': args['oldString'], 'Replacement': args['newString']}]
		else:
			r = []
		return r
	# @used-by :meth:`WriteClassificationReceipt.record_allowed_write()`
	@classmethod
	def __extract_target_and_cwd(cls, args: Mapping[str, Any] | None, payload: Mapping[str, Any] | None) -> tuple[Path | None, Path | None]:
		raw_p = str((args or {}).get('Path') or (args or {}).get('TargetFile') or (args or {}).get('AbsolutePath') or (args or {}).get('path') or '').strip()
		p_obj = Path(raw_p) if raw_p else None
		r: tuple[Path | None, Path | None] = (None, None)
		if None is not p_obj and (p_obj.suffix.lower() not in cls.__FAST_NON_CODE_EXTS or 'cmakelists.txt' == p_obj.name.lower()):
			from agent_tools.shell_audit import normalize_host_path
			cwd_raw = str((payload or {}).get('cwd') or '').strip()
			cwd_p = Path(cwd_raw).resolve() if cwd_raw else None
			cand = normalize_host_path(raw_p)
			r = (cand.resolve() if cand.is_absolute() else ((cwd_p / cand).resolve() if None is not cwd_p else cand.resolve()), cwd_p)
		return r
	# 2026-12-29
	# "Reduce WriteClassificationReceipt signatures to four total parameters":
	# https://github.com/dmitry-ai/harness/issues/1204
	# @used-by :meth:`WriteClassificationReceipt.__apply_edits()`
	# @used-by :meth:`WriteClassificationReceipt.__find_chunk_spans()`
	# @used-by tests/1–20/19.py::T19::t15
	@staticmethod
	def __find_all_spans(text: str, tgt: str, repl: str, *, window: tuple[int, int] | None=None) -> list[tuple[int, int, str]]:
		lo, end = (0, len(text)) if None is window else window
		spans: list[tuple[int, int, str]] = []
		pos = text.find(tgt, lo, end)
		while -1 != pos:
			spans.append((pos, pos + len(tgt), repl))
			pos = text.find(tgt, pos + len(tgt), end)
		return spans
	# @used-by :meth:`WriteClassificationReceipt.__apply_chunks()`
	@classmethod
	def __find_chunk_spans(cls, old_disk: str, chunk: Mapping[str, Any]) -> list[tuple[int, int, str]]:
		tgt, repl = (chunk.get('TargetContent'), chunk.get('ReplacementContent'))
		r: list[tuple[int, int, str]] = []
		if isinstance(tgt, str) and tgt and isinstance(repl, str):
			win = cls.__line_window(old_disk, chunk.get('StartLine'), chunk.get('EndLine'))
			if None is not win:
				# 2026-12-29
				# "Reduce WriteClassificationReceipt signatures to four total parameters":
				# https://github.com/dmitry-ai/harness/issues/1204
				hits = cls.__find_all_spans(old_disk, tgt, repl, window=win)
				if hits and (bool(chunk.get('AllowMultiple')) or 1 == len(hits)):
					r = hits
		return r
	# @used-by :meth:`WriteClassificationReceipt.__find_chunk_spans()`
	@staticmethod
	def __line_window(text: str, start_line: Any, end_line: Any) -> tuple[int, int] | None:
		r: tuple[int, int] | None = None
		if None is start_line and None is end_line:
			r = (0, len(text))
		elif isinstance(start_line, int) and (not isinstance(start_line, bool)) and isinstance(end_line, int) and (not isinstance(end_line, bool)) and 1 <= start_line <= end_line:
			lines = text.splitlines(keepends=True)
			lo = sum((len(ln) for ln in lines[:start_line - 1]))
			hi = sum((len(ln) for ln in lines[:min(end_line, len(lines))]))
			if lo < hi:
				r = (lo, hi)
		return r
	# @used-by :meth:`WriteClassificationReceipt.__resolve_payload_identity()`
	@staticmethod
	def __normalize_payload(payload: Mapping[str, Any] | None) -> tuple[dict[str, Any], str]:
		pay = dict(payload or {})
		alt_cid = str(pay.get('conversation_id') or '').strip()
		alt_sid = str(pay.get('sessionID') or pay.get('session_id') or '').strip()
		if alt_cid and (not str(pay.get('conversationId') or '').strip()):
			pay['conversationId'] = alt_cid
		if alt_sid and (not str(pay.get('sessionId') or '').strip()):
			pay['sessionId'] = alt_sid
		raw_cid = str(pay.get('conversationId') or pay.get('sessionId') or '').strip()
		return (pay, raw_cid)
	# @used-by :meth:`WriteClassificationReceipt.__resolve_parent_for_platform()`
	@staticmethod
	def __resolve_antigravity_parent(norm_pay: Mapping[str, Any], raw_cid: str, t_path: Path | None) -> tuple[str, str | None, Path | None]:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		binding = ActiveTurnPointer.resolve_turn_context(norm_pay)
		if None is not binding and str(binding.get('session_id') or '').strip().lower() == raw_cid.lower():
			b_dir = binding.get('turns_dir')
			r: tuple[str, str | None, Path | None] = (raw_cid, str(binding.get('turn_key') or '').strip() or None, Path(b_dir).resolve() if b_dir else None)
		else:
			be = HookWorkspaceLocator.active_backend(t_path, None)
			local_db = None is not be and (be / 'conversation_summaries.db').is_file()
			prim = HookWorkspaceLocator.summary_parent_cid(be, raw_cid.lower()) if local_db else None
			if None is prim and (not local_db):
				from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
				prim = TurnScopeResolver.resolve_primary_cid('antigravity', raw_cid)
			r = (prim or raw_cid, None, None)
		return r
	# @used-by :meth:`WriteClassificationReceipt.resolve_write_texts()`
	@staticmethod
	def __resolve_full_content(name: str, args: Mapping[str, Any], old_disk: str | None) -> str | None:
		raw = args.get('CodeContent') if 'write_to_file' == name and isinstance(args.get('CodeContent'), str) else (args.get('Content') if isinstance(args.get('Content'), str) else args.get('content'))
		if not isinstance(raw, str):
			r: str | None = None
		else:
			r = (old_disk + raw) if bool(args.get('Append')) and None is not old_disk else raw
		return r
	# 2026-12-29
	# "Reduce WriteClassificationReceipt signatures to four total parameters":
	# https://github.com/dmitry-ai/harness/issues/1204
	# @used-by :meth:`WriteClassificationReceipt.__resolve_payload_identity()`
	# @used-by tests/1–20/19.py::T19::t15
	@staticmethod
	def __resolve_parent_for_platform(norm_pay: Mapping[str, Any], plat: str, raw_cid: str, t_path: Path | None) -> tuple[str, str | None, Path | None]:
		if not raw_cid:
			r: tuple[str, str | None, Path | None] = ('', None, None)
		elif 'opencode' == plat:
			from Df.Harness.lib.hook_opencode_pretool_ops import dfh_oc_root_parent_cid
			r = (dfh_oc_root_parent_cid(norm_pay, raw_cid) or raw_cid, None, None)
		elif 'antigravity' == plat:
			r = WriteClassificationReceipt.__resolve_antigravity_parent(norm_pay, raw_cid, t_path)
		elif 'codex' == plat:
			from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
			r = (TurnScopeResolver.resolve_primary_cid('codex', raw_cid) or raw_cid, None, None)
		else:
			r = (raw_cid, None, None)
		return r
	# @used-by :meth:`WriteClassificationReceipt.record_allowed_write()`
	@classmethod
	def __resolve_payload_identity(cls, payload: Mapping[str, Any] | None, target: Path) -> tuple[str, str, str, Path | None, str | None]:
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		norm_pay, exp_cid = cls.__normalize_payload(payload)
		loc_cid, _, t_path, found_turns = HookWorkspaceLocator.resolve_payload_workspace(norm_pay)
		raw_cid = exp_cid or loc_cid
		plat = cls.__detect_platform(norm_pay, raw_cid, t_path)
		prim, ptr_tk, bind_turns = cls.__resolve_parent_for_platform(norm_pay, plat, raw_cid, t_path)
		eff_turns = cls.__resolve_turns_dir(target, bind_turns, found_turns)
		return (plat, prim, raw_cid, eff_turns, cls.__resolve_turn_key(norm_pay, ptr_tk, bind_turns, eff_turns))
	# @used-by :meth:`WriteClassificationReceipt.__resolve_payload_identity()`
	@staticmethod
	def __resolve_turn_key(norm_pay: Mapping[str, Any], ptr_tk: str | None, bind_turns: Path | None, eff_turns: Path | None) -> str | None:
		tk = str(norm_pay.get('turn_key') or norm_pay.get('turnKey') or '').strip()
		if tk:
			r: str | None = tk
		else:
			same_bind = None is eff_turns or (None is not bind_turns and eff_turns.resolve() == bind_turns.resolve())
			r = ptr_tk if same_bind else None
		return r
	# @used-by :meth:`WriteClassificationReceipt.__resolve_payload_identity()`
	@staticmethod
	def __resolve_turns_dir(target: Path, bind_turns: Path | None, found_turns: tuple[Path, Path] | None) -> Path | None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		if str(os.environ.get('HARNESS_EXECUTION_RECEIPTS_DIR') or '').strip():
			r: Path | None = None
		else:
			found_dir = found_turns[1] if None is not found_turns else None
			r = ExecutionReceiptRepository.resolve_turns_dir(target_path=target) or bind_turns or found_dir
		return r
	# @used-by :meth:`WriteClassificationReceipt.__apply_chunks()`
	# @used-by :meth:`WriteClassificationReceipt.__apply_edits()`
	@staticmethod
	def __splice_spans(text: str, spans: list[tuple[int, int, str]]) -> str | None:
		ordered = sorted(spans, key=lambda item: (item[0], item[1]))
		out: list[str] = []
		cursor, ok = (0, True)
		for start, end, repl in ordered:
			if start < cursor:
				ok = False
				break
			out.append(text[cursor:start])
			out.append(repl)
			cursor = end
		out.append(text[cursor:])
		return ''.join(out) if ok else None
	# @used-by :meth:`Df.Harness.Receipt.AuxTddReceiptAdapter.AuxTddReceiptAdapter.__apply_explicit_step_wc()`
	# @used-by :meth:`Df.Harness.Receipt.AuxTddReceiptAdapter.AuxTddReceiptAdapter.__apply_wc_group()`
	# @used-by :meth:`Df.Harness.Receipt.AuxTddReceiptAdapter.AuxTddReceiptAdapter.__group_write_events()`
	@classmethod
	def canonical_tool_family(cls, tool_name: Any) -> str:
		low = str(tool_name or '').strip().lower()
		if low in cls.__WRITE_FAMILY or low.endswith(('write_file', 'write_to_file')):
			r = 'write'
		elif low in cls.__EDIT_FAMILY or low.endswith(('edit_file', 'replace_file_content', 'multi_replace_file_content')):
			r = 'edit'
		elif 'shell' == low:
			r = 'shell'
		elif 'patch' == low or 'apply_patch' in low:
			r = 'patch'
		else:
			r = ''
		return r
	# 2026-12-29
	# "Reduce WriteClassificationReceipt signatures to four total parameters":
	# https://github.com/dmitry-ai/harness/issues/1204
	# @used-by :meth:`WriteClassificationReceipt.record_allowed_write()`
	# @used-by tests/1–20/19.py::T19::t15
	# @used-by tests/61–80/68.py
	@staticmethod
	def classify_write(name: str, args: Mapping[str, Any], target_path: Path, *, cwd: Path | None=None) -> dict[str, Any] | None:
		from Df.Harness.Tdd.CodeClassifier import CodeClassifier
		from Df.Harness.Tdd.DiffExecutability import DiffExecutability
		from Df.Harness.Tdd.WorktreeScope import WorktreeScope
		old_disk, new_text = WriteClassificationReceipt.resolve_write_texts(name, args, target_path)
		hint = new_text if None is not new_text else old_disk
		path_cls = CodeClassifier(target_path, content=hint).classify()
		if 'non_code' == path_cls:
			r: dict[str, Any] | None = None
		else:
			scope = CodeClassifier.resolve_code_scope(target_path)
			cat = DiffExecutability.classify_text_diff(target_path, old_disk, new_text, repo_root=scope, project_root=cwd or scope)
			r = {'classification': path_cls, 'diff_category': cat, 'non_executable': cat in DiffExecutability.NON_EXECUTABLE_CATEGORIES, 'path': str(target_path), 'scope': str(scope), 'scope_key': WorktreeScope.resolve_key(target_path, scope), 'tool': name}
		return r
	# 2026-12-29
	# "Reduce WriteClassificationReceipt signatures to four total parameters":
	# https://github.com/dmitry-ai/harness/issues/1204
	# @used-by :meth:`Df.Harness.Aspect.Observers.PreToolReceiptObserver.PreToolReceiptObserver.__record_write_classification()`
	# @used-by :meth:`Df.Harness.Gate.PreToolPostAllowRecorder.PreToolPostAllowRecorder.__record_write_classification()`
	# @used-by tests/1–20/19.py::T19::t15
	@staticmethod
	def record_allowed_write(name: str, args: Mapping[str, Any], payload: Mapping[str, Any], decision: Mapping[str, Any]) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if 'allow' == decision.get('decision') and name in WriteClassificationReceipt.WRITE_TOOLS:
			target, cwd_p = WriteClassificationReceipt.__extract_target_and_cwd(args, payload)
			if None is not target:
				from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
				if not ExecutionReceiptRepository.is_suppressed(from_runner=True):
					info = WriteClassificationReceipt.classify_write(name, args or {}, target, cwd=cwd_p)
					if None is not info:
						plat, prim_cid, act_cid, eff_turns, eff_tk = WriteClassificationReceipt.__resolve_payload_identity(payload, target)
						r = ExecutionReceiptRepository.record('write_classification', info, target_path=target, turns_dir=eff_turns, conversation_id=prim_cid or None, actor_conversation_id=act_cid or None, platform=plat or None, turn_key=eff_tk, from_runner=True, skip_session_lookup=True)
		return r
	# @used-by :meth:`WriteClassificationReceipt.classify_write()`
	# @used-by tests/1–20/19.py::T19::t15
	@classmethod
	def resolve_write_texts(cls, name: str, args: Mapping[str, Any], target_path: Path) -> tuple[str | None, str | None]:
		old_disk = target_path.read_text(encoding='utf-8', errors='replace') if target_path.is_file() else None
		if name in ('write', 'write_file', 'write_to_file'):
			new_text = cls.__resolve_full_content(name, args, old_disk)
		elif name in ('edit', 'edit_file'):
			new_text = cls.__apply_edits(old_disk, cls.__extract_edit_pairs(args))
		elif 'replace_file_content' == name:
			new_text = cls.__apply_chunks(old_disk, [args])
		elif 'multi_replace_file_content' == name:
			new_text = cls.__apply_chunks(old_disk, args.get('ReplacementChunks'))
		else:
			new_text = None
		return (old_disk, new_text)