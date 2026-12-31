# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
from __future__ import annotations
from contextlib import closing
from pathlib import Path
from typing import Any
from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
from Df.Harness.Arch.ReviewStorageRouter import ReviewStorageRouter
from Df.Harness.Arch.ReviewStore import ReviewStore
# 2026-12-08 "Remove TurnCompactionAdapter and CONTEXT_ROTATION_REQUIRED blocks from convergence gates": https://github.com/dmitry-ai/harness/issues/630
from Df.Harness.Gate.ArchPrepareCommandParser import ArchPrepareCommandParser
# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
from Df.Harness.lib.path_template import dfh_is_linked
import re
import sqlite3
class EpistemicConvergenceGate:
	NAME = 'EPISTEMIC-CONVERGENCE-GATE'
	PRIORITY = 135
	# 2026-12-31
	# "Remove shell command parsing from EpistemicConvergenceGate":
	# https://github.com/dmitry-ai/harness/issues/1584
	TOOLS = frozenset({'invoke_subagent', 'send_message', 'subagent'})
	__PKG_RE = re.compile(r'arch-reviews/packages/', re.I)
	__TX_CID_RE = re.compile(r'(?:^|[\\/])brain[\\/]([0-9a-fA-F-]{36})[\\/]')
	# @used-by :meth:`EpistemicConvergenceGate.__check_subagent()`
	# @used-by :meth:`EpistemicConvergenceGate.check()`
	@staticmethod
	def __check_dispatch(args: dict, payload: dict) -> str | None:
		r: str | None = None
		if 'arch-auditor' == str(args.get('TypeName') or '').strip():
			refs = ArchPrepareCommandParser.extract_package_refs(str(args.get('Prompt') or ''))
			if refs:
				root = EpistemicConvergenceGate.__resolve_root_from_refs(refs, payload)
				if None is not root:
					cid = EpistemicConvergenceGate.__conversation_id(payload)
					res = ReviewStore.mark_packages_dispatched(root, refs, parent_id=cid)
					if not res.get('allowed', True):
						r = str(res.get('reason') or 'Dispatch blocked by convergence policy.')
		return r
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`EpistemicConvergenceGate.check()`
	@staticmethod
	def __check_send_message(args: dict, payload: dict) -> str | None:
		msg = str(args.get('Message') or args.get('message') or '')
		r: str | None = None
		if None is not EpistemicConvergenceGate.__PKG_RE.search(msg.replace('\\', '/')):
			refs = ArchPrepareCommandParser.extract_package_refs(msg)
			rec = str(args.get('Recipient') or args.get('recipient') or '').strip()
			par = EpistemicConvergenceGate.__sender_parent_id(payload)
			if refs and (not (par and rec and par == rec.lower())):
				r = EpistemicConvergenceGate.__check_warm_dispatch(refs, rec, payload)
		return r
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`EpistemicConvergenceGate.check()`
	@staticmethod
	def __check_subagent(args: dict, payload: dict) -> str | None:
		prompt = str(args.get('prompt') or args.get('Prompt') or '')
		sid = str(args.get('sessionID') or args.get('session_id') or '').strip()
		agent = str(args.get('subagent_type') or args.get('agent') or args.get('TypeName') or '').strip()
		r: str | None = None
		if sid and None is not EpistemicConvergenceGate.__PKG_RE.search(prompt.replace('\\', '/')):
			refs = ArchPrepareCommandParser.extract_package_refs(prompt)
			if refs:
				r = EpistemicConvergenceGate.__check_warm_dispatch(refs, sid, payload)
		elif 'arch-auditor' == agent:
			r = EpistemicConvergenceGate.__check_dispatch({'TypeName': 'arch-auditor', 'Prompt': prompt}, payload)
		return r
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`EpistemicConvergenceGate.__check_send_message()`
	# @used-by :meth:`EpistemicConvergenceGate.__check_subagent()`
	@staticmethod
	def __check_warm_dispatch(refs: list[str], recipient: str, payload: dict) -> str | None:
		root = EpistemicConvergenceGate.__resolve_root_from_refs(refs, payload)
		r: str | None = None
		if None is not root:
			index, idx_err = EpistemicConvergenceGate.__load_store_index(root)
			if None is not idx_err:
				r = idx_err
			elif isinstance(index, dict):
				is_upward, err = EpistemicConvergenceGate.__warm_block_reason(index, refs, recipient)
				if None is not err:
					r = err
				elif not is_upward:
					cid = EpistemicConvergenceGate.__conversation_id(payload)
					res = ReviewStore.mark_packages_dispatched(root, refs, parent_id=cid, warm_reviewer_id=recipient)
					if not res.get('allowed', True):
						r = str(res.get('reason') or 'Dispatch blocked by convergence policy.')
		return r
	# @used-by :meth:`EpistemicConvergenceGate.__check_dispatch()`
	# @used-by :meth:`EpistemicConvergenceGate.__check_warm_dispatch()`
	# @used-by :meth:`EpistemicConvergenceGate.__sender_parent_id()`
	@staticmethod
	def __conversation_id(payload: dict) -> str | None:
		cid = next((str(payload[k]) for k in ('conversationId', 'conversation_id', 'sessionId', 'session_id') if payload.get(k)), None)
		tx_raw = payload.get('transcriptPath') or payload.get('transcript_path')
		if None is cid and tx_raw:
			m = EpistemicConvergenceGate.__TX_CID_RE.search(str(tx_raw))
			cid = m.group(1) if None is not m else None
		return cid
	# @used-by :meth:`EpistemicConvergenceGate.__resolve_root_from_refs()`
	@staticmethod
	def __cwd_path(payload: dict) -> Path | None:
		raw = str(payload.get('cwd') or '').strip()
		return Path(raw).resolve() if raw else None
	# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
	# @used-by :meth:`EpistemicConvergenceGate.__check_warm_dispatch()`
	@staticmethod
	def __load_store_index(store: Path) -> tuple[dict[str, Any] | None, str | None]:
		idx_p = ReviewIndexRepository.index_path(store)
		if dfh_is_linked(idx_p):
			r: tuple[dict[str, Any] | None, str | None] = (None, f'Linked arch-reviews index refused: {idx_p}')
		elif not idx_p.is_file():
			r = (None, None)
		else:
			try:
				loaded = ReviewIndexRepository.load(store)
				r = (loaded if isinstance(loaded, dict) else None, None)
			except (OSError, ValueError):
				r = (None, None)
		return r
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`EpistemicConvergenceGate.__sender_parent_id()`
	@staticmethod
	def __query_parent_id(db_p: Path, sql: str, q_cid: str) -> str:
		r = ''
		if db_p.is_file():
			try:
				with closing(sqlite3.connect(db_p.resolve().as_uri() + '?mode=ro', uri=True, timeout=0.5)) as conn:
					row = conn.execute(sql, (q_cid,)).fetchone()
					r = str(row[0] or '').strip().lower() if None is not row and row[0] else ''
			except (OSError, sqlite3.Error):
				r = ''
		return r
	# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
	# @used-by :meth:`EpistemicConvergenceGate.__check_dispatch()`
	# @used-by :meth:`EpistemicConvergenceGate.__check_warm_dispatch()`
	@staticmethod
	def __resolve_root_from_refs(refs: list[str], payload: dict) -> Path | None:
		return ReviewStorageRouter.locate_package_root(EpistemicConvergenceGate.__cwd_path(payload), refs)
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`EpistemicConvergenceGate.__check_send_message()`
	@staticmethod
	def __sender_parent_id(payload: dict) -> str:
		r = next((str(payload[k]).strip().lower() for k in ('parentConversationId', 'parent_conversation_id', 'parentId', 'parent_id') if isinstance(payload, dict) and payload.get(k)), '')
		if (not r) and isinstance(payload, dict):
			cid = EpistemicConvergenceGate.__conversation_id(payload) or ''
			db_raw = str(payload.get('dbPath') or payload.get('db_path') or '').strip()
			tx_raw = str(payload.get('transcriptPath') or payload.get('transcript_path') or '').strip()
			if cid and db_raw:
				r = EpistemicConvergenceGate.__query_parent_id(Path(db_raw), 'SELECT parent_id FROM session_v2 WHERE LOWER(id)=LOWER(?) LIMIT 1', cid)
			elif cid and tx_raw:
				be = next((anc for anc in Path(tx_raw).resolve().parents[:6] if (anc / 'conversation_summaries.db').is_file()), None)
				r = EpistemicConvergenceGate.__query_parent_id(be / 'conversation_summaries.db', 'SELECT parent_conversation_id FROM conversation_summaries WHERE lower(conversation_id)=? LIMIT 1', cid.lower()) if None is not be else ''
		return r
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`EpistemicConvergenceGate.__check_warm_dispatch()`
	@staticmethod
	def __warm_block_reason(index: dict[str, Any], refs: list[str], recipient: str) -> tuple[bool, str | None]:
		found = next((ReviewPackageState.find_package(index, ref) for ref in refs if None is not ReviewPackageState.find_package(index, ref)), None)
		r: tuple[bool, str | None] = (False, None)
		if None is not found:
			pe = found[1]
			par_id = str(pe.get('parent_id') or '').strip().lower()
			if par_id and recipient and par_id == recipient.lower():
				r = (True, None)
			else:
				warm = ConvergenceLedger.evaluate_warm_continuation(index, issue_url=pe.get('issue_url'), kind=str(pe.get('subject_kind') or 'design'), target_repo=pe.get('target_repo'), module_hashes=pe.get('module_hashes'))
				act = str(warm.get('active_reviewer_id') or '').strip().lower()
				if (not warm.get('eligible')) or (not recipient) or act != recipient.lower():
					r = (False, f"Warm delta continuation blocked ({warm.get('reset_reason') or 'reviewer_mismatch'}): start a cold arch-auditor via invoke_subagent instead of reusing {recipient or 'unknown'}.")
		return r
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :func:`agent_tools.gates.epistemic_convergence.check()`
	# @used-by tests/221–240/235.py::T235::t1
	@staticmethod
	def check(name: str, args: dict, payload: dict) -> str | None:
		# 2026-12-31
		# "Remove shell command parsing from EpistemicConvergenceGate":
		# https://github.com/dmitry-ai/harness/issues/1584
		if 'invoke_subagent' == name:
			r = EpistemicConvergenceGate.__check_dispatch(args, payload)
		elif 'send_message' == name:
			r = EpistemicConvergenceGate.__check_send_message(args, payload)
		elif 'subagent' == name:
			r = EpistemicConvergenceGate.__check_subagent(args, payload)
		else:
			r = None
		return r