# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
from __future__ import annotations
from contextlib import closing
from pathlib import Path
from typing import Any
import re
import sqlite3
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
class EpistemicConvergenceGate:
	NAME = 'EPISTEMIC-CONVERGENCE-GATE'
	PRIORITY = 135
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	TOOLS = frozenset({'invoke_subagent', 'run_command', 'send_message', 'subagent'})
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
	# 2026-12-08 "Implement TurnCompactionAdapter and DispatchAborter trace-defect duality": https://github.com/dmitry-ai/harness/issues/609
	# 2026-12-08 "Remove TurnCompactionAdapter and CONTEXT_ROTATION_REQUIRED blocks from convergence gates": https://github.com/dmitry-ai/harness/issues/630
	# 2026-12-22 "Implement Lyapunov pivot divergence trigger and clean-head builder gate": https://github.com/dmitry-ai/harness/issues/827
	# @used-by :meth:`EpistemicConvergenceGate.__check_store_prepare()`
	@staticmethod
	def __check_ledger_prepare(index: dict[str, Any], cmd_info: dict[str, Any], *, store: Path, sess_root: Path | None, repo_p: Path | None, live_cid: str | None, arg_cid: str | None, payload: dict) -> str | None:
		kind = str(cmd_info.get('kind') or 'design')
		t_repo = repo_p.as_posix() if isinstance(repo_p, Path) else None
		n_ctx = {'backend': payload.get('backend'), 'db_path': payload.get('dbPath') or payload.get('db_path'), 'platform': payload.get('platform'), 'transcript_path': payload.get('transcriptPath') or payload.get('transcript_path')} if isinstance(payload, dict) else None
		# 2026-12-08 "Remove TurnCompactionAdapter and CONTEXT_ROTATION_REQUIRED blocks from convergence gates": https://github.com/dmitry-ai/harness/issues/630
		chk = ConvergenceLedger.check_prepare_allowed(index, issue_url=cmd_info.get('issue_url'), kind=kind, parent_id=arg_cid or live_cid, target_repo=t_repo, repo=repo_p if isinstance(repo_p, Path) else None, participant_count=len(cmd_info.get('files') or ()), store_root=store, sess_root=sess_root, pivot_builder_id=cmd_info.get('pivot_builder'), native_ctx=n_ctx)
		return None if chk.get('allowed', True) else str(chk.get('reason') or 'arch-prepare blocked by convergence ledger.')
	# 2026-12-08 "Implement TurnCompactionAdapter and DispatchAborter trace-defect duality": https://github.com/dmitry-ai/harness/issues/609
	# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
	# @used-by :meth:`EpistemicConvergenceGate.__check_run_command()`
	@staticmethod
	def __check_prepare_cmd(cmd_info: dict[str, Any], payload: dict) -> str | None:
		root = cmd_info.get('project') or EpistemicConvergenceGate.__cwd_path(payload)
		r: str | None = None
		if None is not root:
			kind = str(cmd_info.get('kind') or 'design')
			try:
				repo_p = ReviewStorageRouter.resolve_target_repo(root, cmd_info.get('repo'), kind=kind, issue_url=cmd_info.get('issue_url'))
				store = ReviewStorageRouter.resolve_storage_root(root, repo_p, kind=kind, issue_url=cmd_info.get('issue_url')) if None is not repo_p else root
			except ValueError as exc:
				r = str(exc)
			else:
				r = EpistemicConvergenceGate.__check_store_prepare(store, root, repo_p, kind, cmd_info, payload)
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
	# @used-by :meth:`EpistemicConvergenceGate.__check_run_command()`
	@staticmethod
	def __check_dispatch_cmd(cmd: str, payload: dict) -> str | None:
		r: str | None = None
		if 'arch-dispatch' in cmd:
			from Df.Harness.Command.ShellLexer import ShellLexer
			toks = [t.value for t in ShellLexer(cmd).tokenize() if 'word' == t.kind]
			pkg_ref = EpistemicConvergenceGate.__cli_flag(toks, '--package')
			rev_id = EpistemicConvergenceGate.__cli_flag(toks, '--reviewer')
			if pkg_ref and rev_id:
				r = EpistemicConvergenceGate.__check_warm_dispatch([pkg_ref], rev_id, payload, mark=False)
		return r
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`EpistemicConvergenceGate.__check_dispatch_cmd()`
	@staticmethod
	def __cli_flag(toks: list[str], flag: str) -> str:
		r = ''
		for idx, tok in enumerate(toks):
			cleaned = tok.strip('"\'')
			if flag == cleaned and idx + 1 < len(toks):
				r = toks[idx + 1].strip('"\'')
				break
			if cleaned.startswith(flag + '='):
				r = cleaned.split('=', 1)[1].strip('"\'')
				break
		return r
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`EpistemicConvergenceGate.__check_dispatch_cmd()`
	# @used-by :meth:`EpistemicConvergenceGate.__check_send_message()`
	# @used-by :meth:`EpistemicConvergenceGate.__check_subagent()`
	@staticmethod
	def __check_warm_dispatch(refs: list[str], recipient: str, payload: dict, *, mark: bool=True) -> str | None:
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
				elif mark and (not is_upward):
					cid = EpistemicConvergenceGate.__conversation_id(payload)
					res = ReviewStore.mark_packages_dispatched(root, refs, parent_id=cid, warm_reviewer_id=recipient)
					if not res.get('allowed', True):
						r = str(res.get('reason') or 'Dispatch blocked by convergence policy.')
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
	# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
	# @used-by :meth:`EpistemicConvergenceGate.__check_prepare_cmd()`
	@staticmethod
	def __check_store_prepare(store: Path, sess_root: Path | None, repo_p: Path | None, kind: str, cmd_info: dict[str, Any], payload: dict) -> str | None:
		index, idx_err = EpistemicConvergenceGate.__load_store_index(store)
		if None is not idx_err:
			r: str | None = idx_err
		else:
			live_cid, arg_cid = (EpistemicConvergenceGate.__conversation_id(payload), cmd_info.get('parent_id'))
			pending = ReviewPackageState.pending_dispatched(index, parent_id=arg_cid or live_cid, issue_url=cmd_info.get('issue_url'), subject_kind=kind) if None is not index else []
			r = f"An arch-auditor package ({pending[0].get('package')}) is already DISPATCHED in this scope; record its verdict with arch-record-review or abort it with arch-abort-dispatch before running arch-prepare." if pending else EpistemicConvergenceGate.__check_ledger_prepare(index or {}, cmd_info, store=store, sess_root=sess_root, repo_p=repo_p, live_cid=live_cid, arg_cid=arg_cid, payload=payload)
		return r
	# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
	# @used-by :meth:`EpistemicConvergenceGate.__check_store_prepare()`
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
	# @used-by :meth:`EpistemicConvergenceGate.check()`
	@staticmethod
	def __check_run_command(args: dict, payload: dict) -> str | None:
		cmd = str(args.get('CommandLine') or '')
		r = EpistemicConvergenceGate.__check_dispatch_cmd(cmd, payload)
		if None is r:
			for info in ArchPrepareCommandParser.parse_prepare_commands(cmd, cwd=EpistemicConvergenceGate.__cwd_path(payload)):
				err = EpistemicConvergenceGate.__check_prepare_cmd(info, payload)
				if None is not err:
					r = err
					break
		return r
	# @used-by :meth:`EpistemicConvergenceGate.__check_dispatch()`
	# @used-by :meth:`EpistemicConvergenceGate.__check_store_prepare()`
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
	# @used-by :meth:`EpistemicConvergenceGate.__check_prepare_cmd()`
	# @used-by :meth:`EpistemicConvergenceGate.__check_run_command()`
	# @used-by :meth:`EpistemicConvergenceGate.__resolve_root_from_refs()`
	@staticmethod
	def __cwd_path(payload: dict) -> Path | None:
		raw = str(payload.get('cwd') or '').strip()
		return Path(raw).resolve() if raw else None
	# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
	# @used-by :meth:`EpistemicConvergenceGate.__check_dispatch()`
	# @used-by :meth:`EpistemicConvergenceGate.__check_warm_dispatch()`
	@staticmethod
	def __resolve_root_from_refs(refs: list[str], payload: dict) -> Path | None:
		return ReviewStorageRouter.locate_package_root(EpistemicConvergenceGate.__cwd_path(payload), refs)
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :func:`agent_tools.gates.epistemic_convergence.check()`
	# @used-by :meth:`test_arch_clean_slate_cegar_pivot.ArchCleanSlateCegarPivotReplayTests.test_05_negative_security_matrix_envelope_spoof_builder_and_invariant_waiver_blocks()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_04_epistemic_convergence_gate_cross_root_dispatch_prepare_unindexed_and_linked_repo()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_05a_r1_f1_f2_real_junction_refusal_in_parser_gate_and_router()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_05b_r1_f3_f4_corrupt_or_linked_index_guard_and_single_repo_scan()`
	# @used-by :meth:`test_arch_convergence_contracts.ArchConvergenceContractsTests.test_01_epistemic_gate_never_blocks_on_compactions_and_adapter_removed()`
	# @used-by :meth:`test_arch_convergence_contracts.ArchConvergenceContractsTests.test_02_user_adr_and_hard_blocked_never_rotate_and_child_subagent_delegates()`
	# @used-by :meth:`test_arch_epistemic_convergence.EpistemicConvergenceTests.test_06_gate_never_locks_writes_enforces_single_flight_and_zero_lite_ask()`
	# @used-by :meth:`test_arch_pivot_divergence_and_builder_gate.ArchPivotDivergenceAndBuilderGateTests.test_04_epistemic_gate_blocks_pivot_required_and_verifies_writable_builder_receipt()`
	# @used-by :meth:`test_convergence_unlimited_rounds.ConvergenceUnlimitedRoundsTests.test_02_legacy_retired_lock_states_unblocked_while_single_flight_enforced()`
	# @used-by :meth:`test_convergence_unlimited_rounds.ConvergenceUnlimitedRoundsTests.test_03_cross_layer_gates_fail_closed_through_round3_and_clear_on_round4()`
	# @used-by :meth:`test_tier0_symbol_contract_verifier.Tier0SymbolContractVerifierTests.test_05_resolve_default_repo_acyclic_kind_scoping_and_convergence_key_roundtrip()`
	@staticmethod
	def check(name: str, args: dict, payload: dict) -> str | None:
		if 'run_command' == name:
			r = EpistemicConvergenceGate.__check_run_command(args, payload)
		elif 'invoke_subagent' == name:
			r = EpistemicConvergenceGate.__check_dispatch(args, payload)
		elif 'send_message' == name:
			r = EpistemicConvergenceGate.__check_send_message(args, payload)
		elif 'subagent' == name:
			r = EpistemicConvergenceGate.__check_subagent(args, payload)
		else:
			r = None
		return r
