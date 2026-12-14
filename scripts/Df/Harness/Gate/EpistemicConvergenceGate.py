# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
from __future__ import annotations
from pathlib import Path
from typing import Any
import re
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
	TOOLS = frozenset({'invoke_subagent', 'run_command'})
	__TX_CID_RE = re.compile(r'(?:^|[\\/])brain[\\/]([0-9a-fA-F-]{36})[\\/]')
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
	# @used-by :meth:`EpistemicConvergenceGate.__check_store_prepare()`
	@staticmethod
	def __check_ledger_prepare(index: dict[str, Any], cmd_info: dict[str, Any], *, repo_p: Path | None, live_cid: str | None, arg_cid: str | None) -> str | None:
		kind = str(cmd_info.get('kind') or 'design')
		t_repo = repo_p.as_posix() if isinstance(repo_p, Path) else None
		# 2026-12-08 "Remove TurnCompactionAdapter and CONTEXT_ROTATION_REQUIRED blocks from convergence gates": https://github.com/dmitry-ai/harness/issues/630
		chk = ConvergenceLedger.check_prepare_allowed(index, issue_url=cmd_info.get('issue_url'), kind=kind, parent_id=arg_cid or live_cid, target_repo=t_repo, repo=repo_p if isinstance(repo_p, Path) else None, participant_count=len(cmd_info.get('files') or ()))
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
				r = EpistemicConvergenceGate.__check_store_prepare(store, repo_p, kind, cmd_info, payload)
		return r
	# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
	# @used-by :meth:`EpistemicConvergenceGate.__check_prepare_cmd()`
	@staticmethod
	def __check_store_prepare(store: Path, repo_p: Path | None, kind: str, cmd_info: dict[str, Any], payload: dict) -> str | None:
		index, idx_err = EpistemicConvergenceGate.__load_store_index(store)
		if None is not idx_err:
			r: str | None = idx_err
		else:
			live_cid, arg_cid = (EpistemicConvergenceGate.__conversation_id(payload), cmd_info.get('parent_id'))
			pending = ReviewPackageState.pending_dispatched(index, parent_id=arg_cid or live_cid, issue_url=cmd_info.get('issue_url'), subject_kind=kind) if None is not index else []
			r = f"An arch-auditor package ({pending[0].get('package')}) is already DISPATCHED in this scope; record its verdict with arch-record-review or abort it with arch-abort-dispatch before running arch-prepare." if pending else EpistemicConvergenceGate.__check_ledger_prepare(index or {}, cmd_info, repo_p=repo_p, live_cid=live_cid, arg_cid=arg_cid)
		return r
	# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
	# @used-by :meth:`EpistemicConvergenceGate.__check_store_prepare()`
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
	# @used-by :meth:`EpistemicConvergenceGate.check()`
	@staticmethod
	def __check_run_command(args: dict, payload: dict) -> str | None:
		cmd = str(args.get('CommandLine') or '')
		r: str | None = None
		for info in ArchPrepareCommandParser.parse_prepare_commands(cmd, cwd=EpistemicConvergenceGate.__cwd_path(payload)):
			err = EpistemicConvergenceGate.__check_prepare_cmd(info, payload)
			if None is not err:
				r = err
				break
		return r
	# @used-by :meth:`EpistemicConvergenceGate.__check_dispatch()`
	# @used-by :meth:`EpistemicConvergenceGate.__check_store_prepare()`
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
	@staticmethod
	def __resolve_root_from_refs(refs: list[str], payload: dict) -> Path | None:
		return ReviewStorageRouter.locate_package_root(EpistemicConvergenceGate.__cwd_path(payload), refs)
	# @used-by :func:`agent_tools.gates.epistemic_convergence.check()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_04_epistemic_convergence_gate_cross_root_dispatch_prepare_unindexed_and_linked_repo()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_05a_r1_f1_f2_real_junction_refusal_in_parser_gate_and_router()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_05b_r1_f3_f4_corrupt_or_linked_index_guard_and_single_repo_scan()`
	# @used-by :meth:`test_arch_convergence_contracts.ArchConvergenceContractsTests.test_01_epistemic_gate_never_blocks_on_compactions_and_adapter_removed()`
	# @used-by :meth:`test_arch_convergence_contracts.ArchConvergenceContractsTests.test_02_user_adr_and_hard_blocked_never_rotate_and_child_subagent_delegates()`
	# @used-by :meth:`test_arch_epistemic_convergence.EpistemicConvergenceTests.test_06_gate_never_locks_writes_enforces_single_flight_and_zero_lite_ask()`
	# @used-by :meth:`test_convergence_unlimited_rounds.ConvergenceUnlimitedRoundsTests.test_02_legacy_retired_lock_states_unblocked_while_single_flight_enforced()`
	# @used-by :meth:`test_convergence_unlimited_rounds.ConvergenceUnlimitedRoundsTests.test_03_cross_layer_gates_fail_closed_through_round3_and_clear_on_round4()`
	# @used-by :meth:`test_tier0_symbol_contract_verifier.Tier0SymbolContractVerifierTests.test_05_resolve_default_repo_acyclic_kind_scoping_and_convergence_key_roundtrip()`
	@staticmethod
	def check(name: str, args: dict, payload: dict) -> str | None:
		if 'run_command' == name:
			r = EpistemicConvergenceGate.__check_run_command(args, payload)
		elif 'invoke_subagent' == name:
			r = EpistemicConvergenceGate.__check_dispatch(args, payload)
		else:
			r = None
		return r
