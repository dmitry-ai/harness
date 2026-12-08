# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
from __future__ import annotations
from pathlib import Path
from typing import Any
import re
from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
from Df.Harness.Arch.ReviewStore import ReviewStore
# 2026-12-08 "Implement TurnCompactionAdapter and DispatchAborter trace-defect duality": https://github.com/dmitry-ai/harness/issues/609
from Df.Harness.Arch.TurnCompactionAdapter import TurnCompactionAdapter
from Df.Harness.Gate.ArchPrepareCommandParser import ArchPrepareCommandParser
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
	# @used-by :meth:`EpistemicConvergenceGate.__check_prepare_cmd()`
	@staticmethod
	def __check_ledger_prepare(root: Path, index: dict[str, Any], cmd_info: dict[str, Any], payload: dict, *, live_cid: str | None, arg_cid: str | None) -> str | None:
		kind = str(cmd_info.get('kind') or 'design')
		# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
		repo_p = RepoReceiptSpecification.resolve_default_repo(root, cmd_info.get('repo'), kind=kind)
		t_repo = repo_p.as_posix() if isinstance(repo_p, Path) else None
		comp = EpistemicConvergenceGate.__compaction_count(root, payload, live_cid=live_cid, arg_cid=arg_cid)
		chk = ConvergenceLedger.check_prepare_allowed(index, issue_url=cmd_info.get('issue_url'), kind=kind, parent_id=arg_cid or live_cid, target_repo=t_repo, repo=repo_p if isinstance(repo_p, Path) else None, participant_count=len(cmd_info.get('files') or ()), compaction_count=comp)
		return None if chk.get('allowed', True) else str(chk.get('reason') or 'arch-prepare blocked by convergence ledger.')
	# 2026-12-08 "Implement TurnCompactionAdapter and DispatchAborter trace-defect duality": https://github.com/dmitry-ai/harness/issues/609
	# @used-by :meth:`EpistemicConvergenceGate.__check_run_command()`
	@staticmethod
	def __check_prepare_cmd(cmd_info: dict[str, Any], payload: dict) -> str | None:
		root = cmd_info.get('project') or EpistemicConvergenceGate.__cwd_path(payload)
		r: str | None = None
		if None is not root:
			has_idx = ReviewIndexRepository.index_path(root).is_file()
			index = ReviewIndexRepository.load(root) if has_idx else {}
			live_cid, arg_cid = (EpistemicConvergenceGate.__conversation_id(payload), cmd_info.get('parent_id'))
			kind = str(cmd_info.get('kind') or 'design')
			pending = ReviewPackageState.pending_dispatched(index, parent_id=arg_cid or live_cid, issue_url=cmd_info.get('issue_url'), subject_kind=kind) if has_idx else []
			if pending:
				r = f"An arch-auditor package ({pending[0].get('package')}) is already DISPATCHED in this scope; record its verdict with arch-record-review or abort it with arch-abort-dispatch before running arch-prepare."
			else:
				r = EpistemicConvergenceGate.__check_ledger_prepare(root, index, cmd_info, payload, live_cid=live_cid, arg_cid=arg_cid)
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
	# 2026-12-08 "Implement TurnCompactionAdapter and DispatchAborter trace-defect duality": https://github.com/dmitry-ai/harness/issues/609
	# @used-by :meth:`EpistemicConvergenceGate.__check_ledger_prepare()`
	@staticmethod
	def __compaction_count(root: Path, payload: dict, *, live_cid: str | None, arg_cid: str | None) -> int:
		tx_path = payload.get('transcriptPath') or payload.get('transcript_path')
		if live_cid:
			r = TurnCompactionAdapter.resolve_compaction_count(root, conversation_id=live_cid, transcript_path=tx_path, allow_native_lookup=False)
			if arg_cid and arg_cid.lower() != live_cid.lower():
				r = max(r, TurnCompactionAdapter.resolve_compaction_count(root, conversation_id=arg_cid, allow_native_lookup=False))
		else:
			r = TurnCompactionAdapter.resolve_compaction_count(root, conversation_id=arg_cid, transcript_path=tx_path, allow_native_lookup=False)
		return r
	# @used-by :meth:`EpistemicConvergenceGate.__check_dispatch()`
	# @used-by :meth:`EpistemicConvergenceGate.__check_prepare_cmd()`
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
	# @used-by :meth:`EpistemicConvergenceGate.__check_dispatch()`
	@staticmethod
	def __resolve_root_from_refs(refs: list[str], payload: dict) -> Path | None:
		r: Path | None = None
		marker = '/\ua616/data/arch-reviews/packages/'
		for ref in refs:
			if marker in ref:
				cand = Path(ref.split(marker, 1)[0]).resolve()
				if ReviewIndexRepository.index_path(cand).is_file():
					r = cand
					break
		if None is r:
			cwd = EpistemicConvergenceGate.__cwd_path(payload)
			if None is not cwd and ReviewIndexRepository.index_path(cwd).is_file():
				r = cwd
		return r
	# @used-by :func:`agent_tools.gates.epistemic_convergence.check()`
	# @used-by :meth:`test_arch_convergence_contracts.ArchConvergenceContractsTests.test_03_epistemic_gate_first_prepare_live_cid_and_transcript_path_parity()`
	# @used-by :meth:`test_arch_epistemic_convergence.EpistemicConvergenceTests.test_06_gate_never_locks_writes_enforces_single_flight_and_zero_lite_ask()`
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
