# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-25 "Reject wildcard RATCHET-OK targets and closed-turn receipts in RatchetGuard": https://github.com/dmitry-ai/harness/issues/926
from __future__ import annotations
from collections.abc import Callable, Sequence
from pathlib import Path
import json
import os
import sys
class RatchetTurnScope:
	__EXP_SESSION_KEYS = frozenset({'conversationId', 'conversation_id', 'sessionID', 'sessionId', 'session_id'})
	__PAYLOAD_KEYS = __EXP_SESSION_KEYS | frozenset({'dbPath', 'db_path', 'transcriptPath', 'transcript_path'})
	# @used-by :meth:`RatchetTurnScope.scoped_dir_receipts()`
	@staticmethod
	def __active_cid_turn_file(td: Path, cid: str, prim: str) -> list[Path]:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		eff_prim = prim or cid
		ptr = ActiveTurnPointer.read(td, eff_prim)
		ptk = str(ptr.get('turn_key') or '').strip() if isinstance(ptr, dict) else ''
		if ptk and RatchetTurnScope.__is_active_turn_state(td / f'{ptk}.json'):
			rf = td / f'{ptk}-ratchet-ok.json'
			r = [rf] if rf.is_file() else []
		else:
			cids = {eff_prim.lower(), cid.lower()} - {''}
			hits = [rf for rf in sorted(td.glob('*-ratchet-ok.json')) if RatchetTurnScope.__is_active_turn_receipt(rf, cids=cids)]
			r = hits if 1 == len(hits) else []
		return r
	# @used-by :meth:`RatchetTurnScope.__payload_identity()`
	@staticmethod
	def __detect_platform(norm: dict, cid: str, t_path: Path | None) -> str:
		p_raw = str(norm.get('platform') or '').strip().lower()
		if 'opencode' == p_raw or (cid.startswith('ses_') and None is t_path):
			r = 'opencode'
		elif norm.get('conversationId') or None is not t_path:
			r = 'antigravity'
		elif norm.get('sessionId'):
			r = 'codex'
		else:
			r = p_raw
		return r
	# @used-by :meth:`RatchetTurnScope.__prune_receipt_file()`
	@staticmethod
	def __has_wildcard_entry(rf: Path, is_wild_fn: Callable[[str], bool]) -> bool:
		_, raw = RatchetTurnScope.__read_receipt_payload(rf)
		return None is not raw and any((isinstance(e, dict) and is_wild_fn(str(e.get('file') or e.get('target') or '')) for e in raw))
	# @used-by :meth:`RatchetTurnScope.__resolve_parent_cid()`
	# @used-by :meth:`RatchetTurnScope.caller_identity()`
	@staticmethod
	def __in_test_env() -> bool:
		if '1' == os.environ.get('HARNESS_ALLOW_HOST_SESSION'):
			r = False
		else:
			r = '1' == os.environ.get('HARNESS_TEST_IN_WORKER') or '1' == os.environ.get('HARNESS_TEST_NO_FSYNC') or bool(os.environ.get('PYTEST_CURRENT_TEST')) or ('unittest' in sys.modules)
		return r
	# @used-by :meth:`RatchetTurnScope.__active_cid_turn_file()`
	# @used-by :meth:`RatchetTurnScope.__unscoped_dir_receipts()`
	# @used-by :meth:`RatchetTurnScope.scoped_dir_receipts()`
	@staticmethod
	def __is_active_turn_receipt(rf: Path, *, cids: set[str] | None=None) -> bool:
		key = rf.name[:-len('-ratchet-ok.json')] if rf.name.endswith('-ratchet-ok.json') else ''
		return bool(key) and RatchetTurnScope.__is_active_turn_state(rf.parent / f'{key}.json', cids=cids)
	# @used-by :meth:`RatchetTurnScope.__active_cid_turn_file()`
	# @used-by :meth:`RatchetTurnScope.__is_active_turn_receipt()`
	# @used-by :meth:`RatchetTurnScope.__unscoped_dir_receipts()`
	@staticmethod
	def __is_active_turn_state(tf: Path, *, cids: set[str] | None=None) -> bool:
		r = False
		if tf.is_file():
			try:
				st = json.loads(tf.read_text(encoding='utf-8'))
			except (OSError, ValueError):
				st = None
			cid_ok = None is cids or str((st or {}).get('conversation_id') or '').strip().lower() in cids
			r = isinstance(st, dict) and cid_ok and 'open' == st.get('status') and ((None, None, None) == (st.get('prepared'), st.get('journal_record'), st.get('delivery')))
		return r
	# @used-by :meth:`RatchetTurnScope.__prune_receipt_file()`
	# @used-by :meth:`RatchetTurnScope.load_receipt_file()`
	@staticmethod
	def __keep_non_wildcard(raw: list | None, is_wild_fn: Callable[[str], bool]) -> list[dict]:
		return [] if None is raw else [e for e in raw if isinstance(e, dict) and (not is_wild_fn(str(e.get('file') or e.get('target') or '')))]
	# @used-by :meth:`RatchetTurnScope.__payload_identity()`
	@staticmethod
	def __normalize_payload(payload: dict) -> dict:
		pay = dict(payload)
		for src, dst in (('conversation_id', 'conversationId'), ('db_path', 'dbPath'), ('sessionID', 'sessionId'), ('session_id', 'sessionId'), ('transcript_path', 'transcriptPath')):
			val = str(pay.get(src) or '').strip()
			if val and (not str(pay.get(dst) or '').strip()):
				pay[dst] = val
		return pay
	# @used-by :meth:`RatchetTurnScope.caller_identity()`
	@staticmethod
	def __payload_identity(payload: dict) -> tuple[str, str, str, str]:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		norm = RatchetTurnScope.__normalize_payload(payload)
		ctx = ActiveTurnPointer.resolve_turn_context(norm)
		tk = str(ctx.get('turn_key') or '').strip() if isinstance(ctx, dict) else ''
		if tk:
			r = (tk, '', '', '')
		else:
			exp_cid = str(norm.get('conversationId') or norm.get('sessionId') or '').strip()
			loc_cid, _, t_path = HookWorkspaceLocator.extract_payload_context(norm)
			cid = exp_cid or loc_cid
			if not cid:
				r = ('__unmatched__', '', '', '') if any((k in payload for k in RatchetTurnScope.__EXP_SESSION_KEYS)) else ('', '', '', '')
			else:
				plat = RatchetTurnScope.__detect_platform(norm, cid, t_path)
				r = ('', plat, cid, RatchetTurnScope.__resolve_parent_cid(norm, plat, cid, t_path))
		return r
	# @used-by :meth:`RatchetTurnScope.prune_wildcard_receipts()`
	@staticmethod
	def __prune_receipt_file(rf: Path, is_wild_fn: Callable[[str], bool], locked_fn, replace_fn) -> int:
		r = 0
		key = rf.name[:-len('-ratchet-ok.json')] if rf.name.endswith('-ratchet-ok.json') else ''
		if key and RatchetTurnScope.__has_wildcard_entry(rf, is_wild_fn):
			with locked_fn(rf.parent / f'turn-{key}.lock'):
				data, raw = RatchetTurnScope.__read_receipt_payload(rf)
				if None is not raw:
					kept = RatchetTurnScope.__keep_non_wildcard(raw, is_wild_fn)
					r = len(raw) - len(kept)
					if 0 < r:
						payload = {**data, 'approvals': kept} if isinstance(data, dict) else kept
						replace_fn(rf, (json.dumps(payload, ensure_ascii=False, indent='\t') + '\n').encode('utf-8'))
		return r
	# @used-by :meth:`RatchetTurnScope.__has_wildcard_entry()`
	# @used-by :meth:`RatchetTurnScope.__prune_receipt_file()`
	# @used-by :meth:`RatchetTurnScope.load_receipt_file()`
	@staticmethod
	def __read_receipt_payload(rf: Path) -> tuple[dict | list | None, list | None]:
		try:
			data = json.loads(rf.read_text(encoding='utf-8'))
		except (OSError, ValueError):
			data = None
		raw = data.get('approvals') if isinstance(data, dict) else data
		return (data, raw if isinstance(raw, list) else None)
	# @used-by :meth:`RatchetTurnScope.__payload_identity()`
	# @used-by :meth:`RatchetTurnScope.caller_identity()`
	@staticmethod
	def __resolve_parent_cid(norm: dict, plat: str, cid: str, t_path: Path | None) -> str:
		if 'opencode' == plat and (bool(norm.get('dbPath')) or (not RatchetTurnScope.__in_test_env())):
			from Df.Harness.lib.hook_opencode_pretool_ops import dfh_oc_root_parent_cid
			r = dfh_oc_root_parent_cid(norm, cid) or cid
		elif 'antigravity' == plat and None is not t_path:
			from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
			be = HookWorkspaceLocator.active_backend(t_path, None)
			r = (HookWorkspaceLocator.summary_parent_cid(be, cid.lower()) if None is not be else None) or cid
		elif plat in ('antigravity', 'codex') and (not RatchetTurnScope.__in_test_env()):
			from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
			r = TurnScopeResolver.resolve_primary_cid(plat, cid) or cid
		else:
			r = cid
		return r
	# @used-by :meth:`RatchetTurnScope.scoped_dir_receipts()`
	@staticmethod
	def __unscoped_dir_receipts(td: Path) -> list[Path]:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		suf_len = len(ActiveTurnPointer.SUFFIX)
		ptrs = [ptr for p in sorted(td.glob(f'*{ActiveTurnPointer.SUFFIX}')) if 'primary' == (ptr := (ActiveTurnPointer.read(td, p.name[:-suf_len]) or {})).get('role')]
		keys = {ptk for ptr in ptrs if (ptk := str(ptr.get('turn_key') or '').strip()) and RatchetTurnScope.__is_active_turn_state(td / f'{ptk}.json')}
		if 1 < len(keys):
			r = []
		elif 1 == len(keys):
			rf = td / f'{next(iter(keys))}-ratchet-ok.json'
			r = [rf] if rf.is_file() else []
		else:
			hits = [rf for rf in sorted(td.glob('*-ratchet-ok.json')) if RatchetTurnScope.__is_active_turn_receipt(rf)]
			r = hits if 1 == len(hits) else []
		return r
	# @used-by :meth:`Df.Harness.Tdd.RatchetGuard.RatchetGuard.load_turn_receipts()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_payload_child_subagent_and_stale_pointer_scoping()`
	@staticmethod
	def caller_identity(turn_key: str | None, payload: dict | None) -> tuple[str, str, str, str]:
		p_tk = str((payload or {}).get('turnKey', (payload or {}).get('turn_key', ''))).strip()
		tk = str(turn_key or p_tk or os.environ.get('HARNESS_TURN_KEY', '')).strip()
		has_sess = isinstance(payload, dict) and bool({*payload} & RatchetTurnScope.__PAYLOAD_KEYS)
		if tk:
			r = (tk, '', '', '')
		elif has_sess:
			r = RatchetTurnScope.__payload_identity(payload)
		elif RatchetTurnScope.__in_test_env():
			r = ('', '', '', '')
		else:
			from Df.Harness.Issue.SessionDetector import SessionDetector
			plat, cid = SessionDetector().detect()
			r = ('', plat, cid, RatchetTurnScope.__resolve_parent_cid({}, plat, cid, None) if cid else '')
		return r
	# @used-by :meth:`Df.Harness.Tdd.RatchetGuard.RatchetGuard.load_turn_receipts()`
	@staticmethod
	def load_receipt_file(rf: Path, is_wild_fn: Callable[[str], bool]) -> list[dict]:
		_, raw = RatchetTurnScope.__read_receipt_payload(rf)
		return RatchetTurnScope.__keep_non_wildcard(raw, is_wild_fn)
	# @used-by :meth:`Df.Harness.Tdd.RatchetGuard.RatchetGuard.prune_wildcard_receipts()`
	@staticmethod
	def prune_wildcard_receipts(cands: Sequence[Path], is_wild_fn: Callable[[str], bool]) -> int:
		from agent_tools.storage import locked, replace_bytes
		r = 0
		seen: set[Path] = set()
		for td in cands:
			rp = Path(td).resolve()
			if rp not in seen and rp.is_dir():
				seen.add(rp)
				for rf in sorted(rp.glob('*-ratchet-ok.json')):
					r += RatchetTurnScope.__prune_receipt_file(rf, is_wild_fn, locked, replace_bytes)
		return r
	# @used-by :meth:`Df.Harness.Tdd.RatchetGuard.RatchetGuard.load_turn_receipts()`
	@staticmethod
	def scoped_dir_receipts(td: Path, tk: str, cid: str, prim: str='') -> list[Path]:
		if tk:
			rf = td / f'{tk}-ratchet-ok.json'
			r = [rf] if rf.is_file() and RatchetTurnScope.__is_active_turn_receipt(rf) else []
		elif cid:
			r = RatchetTurnScope.__active_cid_turn_file(td, cid, prim)
		else:
			r = RatchetTurnScope.__unscoped_dir_receipts(td)
		return r
