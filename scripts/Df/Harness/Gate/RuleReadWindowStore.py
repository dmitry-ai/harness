# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-31
# "Convert OnDemandRuleReadGate to atomic advisory auto-credit":
# https://github.com/dmitry-ai/harness/issues/1520
from collections.abc import Mapping, Sequence
from contextlib import closing, suppress
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import hashlib
import json
import os
import re
import sqlite3
# 2026-12-27
# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
# https://github.com/dmitry-ai/harness/issues/1112
class RuleReadWindowStore:
	__PREFIX_BYTES = 4096
	__SAFE_KEY_RE = re.compile(r'[^A-Za-z0-9_.-]+')
	__TAIL_BYTES = 256
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`Df.Harness.Gate.OnDemandRuleReadGate.OnDemandRuleReadGate.has_rule_read()`
	# @used-by :meth:`Df.Harness.Gate.OnDemandRuleReadGate.OnDemandRuleReadGate.record_rule_read()`
	# @used-by :meth:`RuleReadWindowStore.from_binding()`
	# @used-by tests/201–220/217.py::T217::t4
	# @used-by tests/241–260/260.py::T260::t13
	def __init__(self, turns_dir: Path, turn_key: str, *, actor_id: str | None=None, is_child: bool=False) -> None:
		self.__turns_dir, self.__turn_key = (Path(turns_dir), str(turn_key or '').strip())
		self.__actor_id, self.__is_child = (RuleReadWindowStore.__norm_actor_id(actor_id), bool(is_child))
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.record_reads()`
	def __merge_read_doc(self, doc: Mapping[str, Any], rid: str, watermark: int) -> dict[str, Any]:
		now, wm = (datetime.now(timezone.utc).isoformat(), int(watermark))
		if self.__is_child:
			actors = {k: dict(v) for k, v in (doc.get('actor_reads') or {}).items() if isinstance(v, dict)}
			bucket = actors.setdefault(self.__actor_id, {})
			bucket[rid] = max(bucket[rid] if int is type(bucket.get(rid)) else 0, wm)
			r = {**doc, 'actor_reads': actors, 'turn_key': self.__turn_key, 'updated_at': now}
		else:
			reads = dict(doc.get('rule_reads')) if isinstance(doc.get('rule_reads'), dict) else {}
			reads[rid] = max(reads[rid] if int is type(reads.get(rid)) else 0, wm)
			r = {**doc, 'checkpoint_watermark': max(int(doc.get('checkpoint_watermark') or 0), wm), 'rule_reads': reads, 'turn_key': self.__turn_key, 'updated_at': now}
		return r
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`Df.Harness.Gate.OnDemandRuleReadGate.OnDemandRuleReadGate.__missing_required_rules()`
	# @used-by :meth:`Df.Harness.Gate.OnDemandRuleReadGate.OnDemandRuleReadGate.has_rule_read()`
	# @used-by tests/201–220/217.py::T217::t4
	# @used-by tests/201–220/217.py::T217::t5
	# @used-by tests/241–260/260.py::T260::t13
	def has_read(self, rule_id: str, *, watermark: int=0) -> bool:
		data = RuleReadWindowStore.__read_store(RuleReadWindowStore.store_path(self.__turns_dir, self.__turn_key), self.__turn_key)
		actors = data.get('actor_reads') if self.__is_child and isinstance(data.get('actor_reads'), dict) else {}
		reads = (actors.get(self.__actor_id) if self.__actor_id and isinstance(actors.get(self.__actor_id), dict) else {}) if self.__is_child else (data.get('rule_reads') if isinstance(data.get('rule_reads'), dict) else {})
		val = reads.get(str(rule_id or '').strip())
		return int is type(val) and int(watermark) <= val
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`Df.Harness.Gate.OnDemandRuleReadGate.OnDemandRuleReadGate.record_allowed_read()`
	# @used-by :meth:`Df.Harness.Gate.OnDemandRuleReadGate.OnDemandRuleReadGate.record_rule_read()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCreator.WorktreeCreator.__precredit_code_rules()`
	# @used-by tests/81–100/98.py::T98::t6
	def record_read(self, rule_id: str, *, watermark: int=0) -> bool:
		# 2026-12-31
		# "Convert OnDemandRuleReadGate to atomic advisory auto-credit":
		# https://github.com/dmitry-ai/harness/issues/1520
		return self.record_reads((rule_id,), watermark=watermark)
	# 2026-12-31
	# "Convert OnDemandRuleReadGate to atomic advisory auto-credit":
	# https://github.com/dmitry-ai/harness/issues/1520
	# @used-by :meth:`Df.Harness.Gate.OnDemandRuleReadGate.OnDemandRuleReadGate.__credit_missing()`
	# @used-by :meth:`RuleReadWindowStore.record_read()`
	# @used-by tests/201–220/217.py::T217::t4
	# @used-by tests/241–260/260.py::T260::t13
	def record_reads(self, rule_ids: Sequence[str], *, watermark: int=0) -> bool:
		from Df.Harness.lib.storage import dfh_locked, dfh_replace_bytes
		rids, r = ([s for raw in rule_ids if (s := str(raw or '').strip())], False)
		if self.__turn_key and rids and ((not self.__is_child) or bool(self.__actor_id)):
			with suppress(OSError, TimeoutError, ValueError):
				# 2027-01-02
				# "Route V3 compaction and rule read-digests to ꘖ/♺/turns/read-digests (Slice R2)":
				# https://github.com/dmitry-ai/harness/issues/1698
				fp = RuleReadWindowStore.store_path(self.__turns_dir, self.__turn_key, ensure_gitignore=True)
				fp.parent.mkdir(parents=True, exist_ok=True)
				with dfh_locked(fp.with_suffix('.lock'), timeout=2.0):
					out = RuleReadWindowStore.__read_store(fp, self.__turn_key)
					for rid in rids:
						out = self.__merge_read_doc(out, rid, watermark)
					dfh_replace_bytes(fp, (json.dumps(out, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
					r = True
		return r
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`Df.Harness.Gate.OnDemandRuleReadGate.OnDemandRuleReadGate.__missing_required_rules()`
	# @used-by :meth:`Df.Harness.Gate.OnDemandRuleReadGate.OnDemandRuleReadGate.record_allowed_read()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCreator.WorktreeCreator.__precredit_code_rules()`
	# @used-by tests/81–100/98.py::T98::t6
	def watermark(self, binding: Mapping[str, Any] | None=None) -> int:
		return RuleReadWindowStore.current_watermark(self.__turns_dir, self.__turn_key, binding=binding)
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.__scan_log_delta()`
	@staticmethod
	def __apply_log_line(lb: bytes, cur_step: int, *, is_child: bool=False) -> tuple[bool, int]:
		if (not lb.strip()) or (lb.endswith(b'\n') and (not RuleReadWindowStore.__line_has_marker(lb, is_child))):
			r = (True, cur_step)
		else:
			try:
				obj = json.loads(lb.decode('utf-8'))
			except (UnicodeDecodeError, ValueError):
				r = (lb.endswith(b'\n'), cur_step)
			else:
				r = (True, RuleReadWindowStore.__next_step(obj, cur_step, is_child))
		return r
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.__child_log_file()`
	@staticmethod
	def __brain_root(pbind: Mapping[str, Any], ag_be: Path | None) -> Path | None:
		raw_be = pbind.get('backend') or ag_be
		lf = Path(pbind['log_file']).resolve() if (not raw_be) and pbind.get('log_file') else None
		return Path(raw_be).resolve() if raw_be else (next((par.parent for par in lf.parents if 'brain' == par.name.lower()), None) if None is not lf else None)
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.__resolve_child_binding()`
	@classmethod
	def __build_child_binding(cls, pbind: Mapping[str, Any], raw_cid: str, t_path: Path | None, meta: tuple[bool, Path | None, Path | None]) -> dict[str, Any]:
		is_oc, oc_db, ag_be = meta
		lf = None if is_oc else cls.__child_log_file(pbind, raw_cid, t_path, ag_be)
		return {'actor_id': cls.__norm_actor_id(raw_cid), 'backend': pbind.get('backend') or ag_be, 'canon_root': pbind.get('canon_root'), 'db_path': oc_db or pbind.get('db_path'), 'is_child': True, 'log_file': lf, 'native_start_step': None, 'platform': 'opencode' if is_oc else str(pbind.get('platform') or 'antigravity'), 'rows': [], 'session_id': raw_cid, 'turn_id': pbind.get('turn_id'), 'turn_key': str(pbind['turn_key']), 'turns_dir': Path(pbind['turns_dir'])}
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.__resolve_child_binding()`
	@classmethod
	def __can_have_parent(cls, turns_dir: Path, raw_cid: str) -> bool:
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		safe = cls.__SAFE_KEY_RE.sub('_', raw_cid.strip().lower()).strip('_')
		p = turns_dir / f'{safe}-active-context.json' if safe else None
		is_prim = None is not p and p.is_file() and (not HookWorkspaceLocator.is_link(p)) and 'primary' == str(cls.__read_json_dict(p).get('role') or '').strip().lower()
		return turns_dir.is_dir() and any(turns_dir.glob('*.json')) and (not is_prim)
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.__build_child_binding()`
	@classmethod
	def __child_log_file(cls, pbind: Mapping[str, Any], raw_cid: str, t_path: Path | None, ag_be: Path | None) -> Path | None:
		be = cls.__brain_root(pbind, ag_be) if None is t_path else None
		return (cls.__effective_log_path(t_path) or Path(t_path).resolve()) if None is not t_path else (cls.__effective_log_path(be / 'brain' / cls.__norm_actor_id(raw_cid) / '.system_generated/logs/transcript.jsonl') if None is not be else None)
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.__child_log_file()`
	# @used-by :meth:`RuleReadWindowStore.__trace_watermark()`
	@staticmethod
	def __effective_log_path(log_file: Path) -> Path | None:
		p = Path(log_file)
		full = p.with_name('transcript_full.jsonl') if 'transcript.jsonl' == p.name.lower() else None
		return full.resolve() if None is not full and full.is_file() else (p.resolve() if p.is_file() else None)
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.__scan_from_handle()`
	@classmethod
	def __file_hashes(cls, fh: Any, offset: int) -> tuple[str | None, str | None]:
		r: tuple[str | None, str | None] = (None, None)
		if 0 <= offset <= os.fstat(fh.fileno()).st_size:
			fh.seek(0)
			p_sha = hashlib.sha256(fh.read(min(cls.__PREFIX_BYTES, offset))).hexdigest()
			t_start = max(0, offset - cls.__TAIL_BYTES)
			fh.seek(t_start)
			r = (p_sha, hashlib.sha256(fh.read(offset - t_start)).hexdigest())
		return r
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.__trace_watermark()`
	@classmethod
	def __incremental_log_watermark(cls, turns_dir: Path, turn_key: str, eff_p: Path, actor_key: str) -> int:
		saved = cls.__read_store(cls.store_path(turns_dir, turn_key), turn_key).get('cursors')
		cur = saved.get(actor_key) if isinstance(saved, dict) else None
		res = cls.__with_handle(eff_p, lambda fh: cls.__scan_from_handle(fh, os.path.normcase(str(eff_p)), cur, is_child=actor_key.startswith('child:')))
		if None is not res and res[2] and turns_dir.is_dir() and turn_key:
			cls.__persist_cursor(turns_dir, turn_key, actor_key, res[1])
		return 0 if None is res else res[0]
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.__trace_watermark()`
	@staticmethod
	def __last_checkpoint_from_rows(rows: Any, *, is_child: bool=False) -> int:
		seq = rows or ()
		last_u = -1 if is_child else max((i for i, row in enumerate(seq) if isinstance(row, Mapping) and 'USER_INPUT' == row.get('type')), default=-1)
		tail = seq[last_u + 1:] if 0 <= last_u else seq
		return max((row['step_index'] for row in tail if isinstance(row, Mapping) and 'CHECKPOINT' == row.get('type') and int is type(row.get('step_index'))), default=0)
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.__apply_log_line()`
	@staticmethod
	def __line_has_marker(lb: bytes, is_child: bool) -> bool:
		return b'CHECKPOINT' in lb or ((not is_child) and b'USER_INPUT' in lb)
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.__resolve_child_binding()`
	@classmethod
	def __lookup_parent_binding(cls, norm: dict[str, Any], raw_cid: str, t_path: Path | None) -> tuple[dict[str, Any] | None, bool, Path | None, Path | None]:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		is_oc = raw_cid.startswith('ses_') and None is t_path
		oc_be, oc_db = HookWorkspaceLocator.active_opencode_backend(norm, None) if is_oc else (None, None)
		be = oc_be if is_oc else HookWorkspaceLocator.active_backend(t_path, None)
		prim = cls.__parent_cid(norm, raw_cid, t_path, (be, oc_db))
		pbind: dict[str, Any] | None = None
		if prim and prim.lower() != raw_cid.lower():
			parent_pay = {**{k: v for k, v in norm.items() if k not in ('conversationId', 'conversation_id', 'sessionId', 'session_id', 'transcriptPath')}, 'sessionId' if is_oc else 'conversationId': prim}
			pbind = ActiveTurnPointer.resolve_turn_context(parent_pay, backend_override=oc_db if is_oc else be)
		return (pbind, is_oc, oc_db, None if is_oc else be)
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.__apply_log_line()`
	@staticmethod
	def __next_step(obj: Any, cur_step: int, is_child: bool) -> int:
		tp = obj.get('type') if isinstance(obj, dict) else None
		return 0 if (not is_child) and 'USER_INPUT' == tp else (max(cur_step, obj['step_index']) if 'CHECKPOINT' == tp and int is type(obj.get('step_index')) else cur_step)
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.__build_child_binding()`
	# @used-by :meth:`RuleReadWindowStore.__child_log_file()`
	# @used-by :meth:`RuleReadWindowStore.__init__()`
	# @used-by :meth:`RuleReadWindowStore.__trace_watermark()`
	# @used-by :meth:`RuleReadWindowStore.resolve_actor_binding()`
	@staticmethod
	def __norm_actor_id(raw: Any) -> str:
		val = str(raw or '').strip()
		return val if val.startswith('ses_') else val.lower()
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.resolve_actor_binding()`
	@staticmethod
	def __normalize_payload(payload: Mapping[str, Any]) -> dict[str, Any]:
		return {**payload, **({'conversationId': payload['conversation_id']} if payload.get('conversation_id') and (not payload.get('conversationId')) else {}), **({'sessionId': payload['session_id']} if payload.get('session_id') and (not payload.get('sessionId')) else {})}
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.__oc_compaction_step()`
	@staticmethod
	def __oc_compaction_query(sid: str, start: Any, is_child: bool) -> tuple[str, tuple[Any, ...]]:
		base = "SELECT MAX(seq) FROM session_message WHERE session_id=? AND type='compaction'"
		return (base, (sid,)) if is_child else ((f'{base} AND seq>=?', (sid, start)) if int is type(start) else (f"{base} AND seq>=COALESCE((SELECT MAX(seq) FROM session_message WHERE session_id=? AND type='user'), 0)", (sid, sid)))
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.__trace_watermark()`
	@staticmethod
	def __oc_compaction_step(binding: Mapping[str, Any]) -> int:
		raw_db, sid = (binding.get('db_path'), str(binding.get('session_id') or '').strip())
		db_p, start, r = (Path(raw_db).resolve() if raw_db else None, binding.get('native_start_step'), 0)
		if None is not db_p and db_p.is_file() and sid:
			with suppress(Exception), closing(sqlite3.connect(db_p.as_uri() + '?mode=ro', uri=True)) as conn:
				sql, params = RuleReadWindowStore.__oc_compaction_query(sid, start, bool(binding.get('is_child')))
				row = conn.execute(sql, params).fetchone()
				r = int(row[0]) if row and None is not row[0] else 0
		return r
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.__parent_cid()`
	@staticmethod
	def __oc_parent_cid(db_p: Path | None, raw_cid: str) -> str | None:
		cur, seen, r = (raw_cid.strip(), {raw_cid.strip().lower()}, None)
		if None is not db_p and db_p.is_file() and cur:
			with suppress(OSError, sqlite3.Error), closing(sqlite3.connect(db_p.resolve().as_uri() + '?mode=ro', uri=True, timeout=5)) as conn:
				for _ in range(8):
					row = conn.execute('SELECT parent_id FROM session_v2 WHERE id=?', (cur,)).fetchone() or conn.execute('SELECT parent_id FROM session_v2 WHERE LOWER(id)=LOWER(?) LIMIT 1', (cur,)).fetchone()
					nxt = str(row[0] or '').strip() if row else ''
					if (not nxt) or nxt.lower() in seen:
						break
					seen.add(nxt.lower())
					cur, r = (nxt, nxt)
		return r
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.__lookup_parent_binding()`
	@classmethod
	def __parent_cid(cls, norm: dict[str, Any], raw_cid: str, t_path: Path | None, backend: tuple[Path | None, Path | None]) -> str | None:
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
		be, oc_db = backend
		is_oc = raw_cid.startswith('ses_') and None is t_path
		prim = cls.__oc_parent_cid(oc_db, raw_cid) if is_oc else (HookWorkspaceLocator.summary_parent_cid(be, raw_cid.lower()) if None is not be else None)
		if None is prim:
			plat = 'opencode' if is_oc else ('antigravity' if norm.get('conversationId') or None is not t_path else 'codex')
			prim = TurnScopeResolver.resolve_primary_cid(plat, raw_cid)
		return prim
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.__incremental_log_watermark()`
	@classmethod
	def __persist_cursor(cls, turns_dir: Path, turn_key: str, actor_key: str, cursor: dict[str, Any]) -> None:
		from Df.Harness.lib.storage import dfh_locked, dfh_replace_bytes
		# 2027-01-02
		# "Route V3 compaction and rule read-digests to ꘖ/♺/turns/read-digests (Slice R2)":
		# https://github.com/dmitry-ai/harness/issues/1698
		fp = cls.store_path(turns_dir, turn_key, ensure_gitignore=True)
		with suppress(OSError, TimeoutError, ValueError):
			fp.parent.mkdir(parents=True, exist_ok=True)
			with dfh_locked(fp.with_suffix('.lock'), timeout=2.0):
				doc = cls.__read_store(fp, turn_key)
				cursors = {**(doc.get('cursors') if isinstance(doc.get('cursors'), dict) else {}), actor_key: cursor}
				dfh_replace_bytes(fp, (json.dumps({**doc, 'cursors': cursors, 'turn_key': turn_key, 'updated_at': datetime.now(timezone.utc).isoformat()}, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.__can_have_parent()`
	# @used-by :meth:`RuleReadWindowStore.__read_store()`
	# @used-by :meth:`RuleReadWindowStore.__recovery_step()`
	@staticmethod
	def __read_json_dict(path: Path) -> dict[str, Any]:
		r: dict[str, Any] = {}
		if path.is_file():
			with suppress(OSError, ValueError):
				parsed = json.loads(path.read_text(encoding='utf-8'))
				if isinstance(parsed, dict):
					r = parsed
		return r
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.__incremental_log_watermark()`
	# @used-by :meth:`RuleReadWindowStore.__persist_cursor()`
	# @used-by :meth:`RuleReadWindowStore.has_read()`
	# @used-by :meth:`RuleReadWindowStore.record_reads()`
	@classmethod
	def __read_store(cls, path: Path, turn_key: str) -> dict[str, Any]:
		data = cls.__read_json_dict(path)
		return dict(data) if turn_key and turn_key == str(data.get('turn_key') or '').strip() else {}
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.current_watermark()`
	@classmethod
	def __recovery_step(cls, turns_dir: Path, turn_key: str) -> int:
		raw = cls.__read_json_dict(Path(turns_dir) / f'{cls.__safe_key(turn_key)}-checkpoint-recovery.json').get('covered_checkpoint_step')
		return raw if int is type(raw) and 0 <= raw else 0
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.resolve_actor_binding()`
	@classmethod
	def __resolve_child_binding(cls, norm: dict[str, Any]) -> dict[str, Any] | None:
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		raw_cid, _, t_path, found = HookWorkspaceLocator.resolve_payload_workspace(norm)
		r: dict[str, Any] | None = None
		if raw_cid and None is not found and cls.__can_have_parent(found[1], raw_cid):
			pbind, is_oc, oc_db, ag_be = cls.__lookup_parent_binding(norm, raw_cid, t_path)
			if None is not pbind and pbind.get('turn_key'):
				r = cls.__build_child_binding(pbind, raw_cid, t_path, (is_oc, oc_db, ag_be))
		return r
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.__recovery_step()`
	# @used-by :meth:`RuleReadWindowStore.store_path()`
	@staticmethod
	def __safe_key(turn_key: str) -> str:
		return RuleReadWindowStore.__SAFE_KEY_RE.sub('_', str(turn_key or '').strip()).strip('_') or 'turn'
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.__incremental_log_watermark()`
	@classmethod
	def __scan_from_handle(cls, fh: Any, norm_p: str, saved: Mapping[str, Any] | None, *, is_child: bool=False) -> tuple[int, dict[str, Any], bool]:
		st_size = os.fstat(fh.fileno()).st_size
		off = saved.get('byte_offset') if isinstance(saved, Mapping) and norm_p == saved.get('path') and int is type(saved.get('byte_offset')) else None
		prev_step = saved.get('checkpoint_step') if isinstance(saved, Mapping) and int is type(saved.get('checkpoint_step')) else 0
		valid_cur = None is not off and 0 <= off <= st_size and (saved.get('prefix_sha256'), saved.get('tail_sha256')) == cls.__file_hashes(fh, off)
		if valid_cur and st_size == off:
			r = (prev_step, dict(saved), False)
		else:
			start_off, base_step = (off, prev_step) if valid_cur and None is not off else (0, 0)
			fh.seek(start_off)
			step, new_off = cls.__scan_log_delta(fh.read(), start_off, base_step, is_child=is_child)
			p_sha, t_sha = cls.__file_hashes(fh, new_off)
			r = (step, {'byte_offset': new_off, 'checkpoint_step': step, 'path': norm_p, 'prefix_sha256': p_sha, 'tail_sha256': t_sha}, True)
		return r
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.__scan_from_handle()`
	@classmethod
	def __scan_log_delta(cls, raw: bytes, start_off: int, cur_step: int, *, is_child: bool=False) -> tuple[int, int]:
		pos, step = (start_off, cur_step)
		for lb in raw.splitlines(keepends=True):
			ok, step = cls.__apply_log_line(lb, step, is_child=is_child)
			if not ok:
				break
			pos += len(lb)
		return (step, pos)
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.current_watermark()`
	@classmethod
	def __trace_watermark(cls, turns_dir: Path, turn_key: str, binding: Mapping[str, Any] | None) -> int:
		r = 0
		if isinstance(binding, Mapping):
			rows, is_ch = (binding.get('rows'), bool(binding.get('is_child')))
			if 'opencode' == str(binding.get('platform') or '').strip().lower() or binding.get('db_path'):
				r = max(cls.__oc_compaction_step(binding), cls.__last_checkpoint_from_rows(rows, is_child=is_ch))
			elif rows:
				r = cls.__last_checkpoint_from_rows(rows, is_child=is_ch)
			elif binding.get('log_file') and None is not (eff := cls.__effective_log_path(Path(binding['log_file']))):
				akey = f"child:{cls.__norm_actor_id(binding.get('actor_id') or binding.get('session_id'))}" if is_ch else 'primary'
				r = cls.__incremental_log_watermark(turns_dir, turn_key, eff, akey)
		return r
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.__incremental_log_watermark()`
	@staticmethod
	def __with_handle(eff_p: Path, fn: Any) -> Any:
		from Df.Harness.Hook.TranscriptSpanReader import TranscriptSpanReader
		r: Any = None
		with suppress(OSError):
			shared = TranscriptSpanReader.get_session_handle(eff_p)
			if None is not shared:
				r = fn(shared)
			else:
				with eff_p.open('rb') as fh:
					r = fn(fh)
		return r
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`Df.Harness.Gate.OnDemandRuleReadGate.OnDemandRuleReadGate.current_watermark()`
	# @used-by :meth:`RuleReadWindowStore.watermark()`
	# @used-by tests/81–100/98.py::T98::t3
	# @used-by tests/81–100/98.py::T98::t7
	@classmethod
	def current_watermark(cls, turns_dir: Path, turn_key: str, *, binding: Mapping[str, Any] | None=None) -> int:
		rec_step = 0 if isinstance(binding, Mapping) and binding.get('is_child') else cls.__recovery_step(turns_dir, turn_key)
		return max(rec_step, cls.__trace_watermark(turns_dir, turn_key, binding))
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`Df.Harness.Gate.OnDemandRuleReadGate.OnDemandRuleReadGate.__credit_missing()`
	# @used-by :meth:`Df.Harness.Gate.OnDemandRuleReadGate.OnDemandRuleReadGate.__missing_required_rules()`
	# @used-by :meth:`Df.Harness.Gate.OnDemandRuleReadGate.OnDemandRuleReadGate.record_allowed_read()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCreator.WorktreeCreator.__precredit_code_rules()`
	# @used-by tests/201–220/217.py::T217::t5
	# @used-by tests/81–100/98.py::T98::t6
	@classmethod
	def from_binding(cls, binding: Mapping[str, Any]) -> RuleReadWindowStore:
		return cls(Path(binding['turns_dir']), str(binding['turn_key']), actor_id=binding.get('actor_id') or binding.get('session_id'), is_child=bool(binding.get('is_child')))
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`Df.Harness.Gate.OnDemandRuleReadGate.OnDemandRuleReadGate.check_pre_tool()`
	# @used-by :meth:`Df.Harness.Gate.OnDemandRuleReadGate.OnDemandRuleReadGate.record_allowed_read()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCreator.WorktreeCreator.__child_actor_binding()`
	# @used-by tests/81–100/98.py::T98::t6
	@classmethod
	def resolve_actor_binding(cls, payload: Mapping[str, Any] | None) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if isinstance(payload, Mapping) and payload:
			from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
			norm = cls.__normalize_payload(payload)
			prim = ActiveTurnPointer.resolve_turn_context(norm)
			r = {**prim, 'actor_id': cls.__norm_actor_id(prim.get('session_id') or norm.get('conversationId') or norm.get('sessionId')), 'is_child': False} if None is not prim else cls.__resolve_child_binding(norm)
		return r
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`RuleReadWindowStore.__incremental_log_watermark()`
	# @used-by :meth:`RuleReadWindowStore.__persist_cursor()`
	# @used-by :meth:`RuleReadWindowStore.has_read()`
	# @used-by :meth:`RuleReadWindowStore.record_reads()`
	@classmethod
	def store_path(cls, turns_dir: Path, turn_key: str, *, ensure_gitignore: bool=False) -> Path:
		# 2027-01-02
		# "Route V3 compaction and rule read-digests to ꘖ/♺/turns/read-digests (Slice R2)":
		# https://github.com/dmitry-ai/harness/issues/1698
		from Df.Harness.Completion.CompactionHashVerifier import CompactionHashVerifier
		return CompactionHashVerifier.read_digests_dir(turns_dir, ensure_gitignore=ensure_gitignore) / f'{cls.__safe_key(turn_key)}-rules.json'