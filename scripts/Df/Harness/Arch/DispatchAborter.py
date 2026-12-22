# 2026-12-05 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
from __future__ import annotations
from collections.abc import Callable, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
from Df.Harness.Arch.ReviewStorageRouter import ReviewStorageRouter
from Df.Harness.Arch.ReviewValidator import ReviewValidator
# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
from Df.Harness.Arch.RoundProofSliceSpecification import RoundProofSliceSpecification
# 2026-12-07 "Remove ARCH-THRASH-GATE and ThrashCircuitState circuit breaker": https://github.com/dmitry-ai/harness/issues/569
from Df.Harness.Arch.VerdictDecoder import VerdictDecoder
from Df.Harness.Platform.Antigravity.RetryableProofError import RetryableProofError
# 2026-12-08 "Implement TurnCompactionAdapter and DispatchAborter trace-defect duality": https://github.com/dmitry-ai/harness/issues/609
# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
from Df.Harness.lib.ag_review_wait import _is_reviewer_in_flight, dfh_ag_review_inputs, dfh_reviewer_assigned_package, dfh_reviewer_incoming_prompts
from Df.Harness.lib.codex_metadata import dfh_codex_assigned_package, dfh_codex_spawn
from Df.Harness.lib.codex_trace import dfh_extract_codex_target_subagents
from Df.Harness.lib.runtime_context import dfh_platform_settings
from Df.Harness.lib.trace_common import dfh_open_readonly_sqlite, dfh_parse_tool_args, dfh_read_jsonl_objects
from Df.Harness.lib.trace_review import dfh_review_trace_defects
import json
import re
import sqlite3
class DispatchAborter:
	__LIFECYCLE_EVENTS = frozenset({'task_complete', 'task_started', 'turn_aborted'})
	# 2026-12-12 "Integrate OpenCode into Harness metadata and agent context resolution": https://github.com/dmitry-ai/harness/issues/691
	__SURFACE_PLATFORMS = {'antigravity-ui': 'antigravity', 'codex-ui': 'codex', 'opencode-ui': 'opencode'}
	__UUID_RE = re.compile(r'(?:[a-f0-9-]{36}|ses_[A-Za-z0-9_-]+)')
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.abort_dispatch()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_02a_abort_dispatch_without_and_with_repo_and_opencode_crash()`
	# @used-by :meth:`test_arch_convergence_contracts.ArchConvergenceContractsTests.test_04_dispatch_aborter_antigravity_trace_defect_duality()`
	# @used-by :meth:`test_arch_convergence_contracts.ArchConvergenceContractsTests.test_05_dispatch_aborter_codex_missing_review_input_duality()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_02_review_store_auto_round_start_step_and_warm_abort_pair_scoping()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_05_r1_fixes_warm_abort_slice_compaction_detection_dispatch_gate_and_child_report()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_06_r2_fixes_ag_missing_receipt_abort_and_live_upward_send_message()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_blocks_codex_spoofed_agent_type_on_completed_paths()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_blocks_cross_package_and_unknown_surface_replay()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_blocks_same_package_consumed_reviewer_replay()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_crashed_antigravity_and_codex_fallback_guards()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_refuses_to_discard_valid_needs_changes_verdict()`
	# @used-by :meth:`test_opencode_dispatch_and_git_context.OpenCodeDispatchAndGitContextTests.test_01_dispatch_aborter_opencode_native_proof_and_valid_verdict_guard()`
	# @used-by :meth:`test_opencode_dispatch_and_git_context.OpenCodeDispatchAndGitContextTests.test_02_dispatch_aborter_crashed_opencode_fallback_guards()`
	# @used-by :meth:`test_opencode_dispatch_and_git_context.OpenCodeDispatchAndGitContextTests.test_04_r2_remediations_deadlock_duality_role_spoof_and_hardening()`
	# @used-by :meth:`test_paradigm_invariants_and_contract_locks.ParadigmInvariantsAndContractLocksTests.test_02_review_validator_delta_pinned_audit_and_dispatch_aborter_suboptimal_paradigm()`
	def __init__(self, root: Path, *, proof_fn: Callable[..., dict[str, Any]] | None=None, assign_fn: Callable[..., bool] | None=None, repo: Path | None=None) -> None:
		self.__root, self.__repo, self.__proof_fn, self.__assign_fn = (Path(root), repo, proof_fn, assign_fn)
		self.__session_root = self.__storage_root = self.__root.resolve()
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`DispatchAborter.__verify_crashed_antigravity()`
	def __ag_has_review_input(self, rows: list, parent_id: str, reviewer_id: str, pkg_sha: str) -> bool:
		try:
			r = bool(dfh_ag_review_inputs(self.__storage_root, rows, parent_id, reviewer_id, role='ARCH', expected_package_sha256=pkg_sha))
		except ValueError:
			r = False
		return r
	# @used-by :meth:`DispatchAborter.__verify_crashed_codex()`
	@staticmethod
	def __codex_plaintext_prompts(parent_rows: list, reviewer_id: str, assignment: Any) -> list[str]:
		r = [assignment] if isinstance(assignment, str) and assignment.strip() and (not assignment.startswith('gAAAAA')) else []
		rev_low = reviewer_id.lower()
		for _, p_item in parent_rows:
			p_pay = p_item.get('payload', {}) if isinstance(p_item, dict) else {}
			if 'response_item' == p_item.get('type') and p_pay.get('type') in ('function_call', 'custom_tool_call') and str(p_pay.get('name') or '').endswith(('send_input', 'send_message')):
				p_args = p_pay.get('arguments', p_pay.get('input', {}))
				if rev_low in dfh_extract_codex_target_subagents(p_args):
					parsed = dfh_parse_tool_args(p_args)
					msg = parsed.get('message') or parsed.get('Message') or parsed.get('input')
					if isinstance(msg, str) and msg.strip() and (not msg.startswith('gAAAAA')):
						r.append(msg)
		return r
	# @used-by :meth:`DispatchAborter.__verify_codex_proof_agent_type()`
	@staticmethod
	def __codex_proof_spawn_args(p_log: Path, c_log: Path | None, call_id: Any) -> dict[str, Any]:
		p_rows = [(idx, row) for idx, row in enumerate(dfh_read_jsonl_objects(p_log)) if isinstance(row, dict)]
		r = DispatchAborter.__codex_spawn_by_call_id(p_rows, call_id)
		if not r and None is not c_log and c_log.is_file():
			c_rows = [row for row in dfh_read_jsonl_objects(c_log) if isinstance(row, dict)]
			meta = next((row.get('payload') for row in c_rows if 'session_meta' == row.get('type')), None)
			if isinstance(meta, dict) and isinstance((meta.get('source') or {}).get('subagent', {}).get('thread_spawn'), dict):
				r = dfh_codex_spawn(p_rows, meta)[2] or {}
		return r
	# @used-by :meth:`DispatchAborter.__codex_proof_spawn_args()`
	@staticmethod
	def __codex_spawn_by_call_id(p_rows: list[tuple[int, dict[str, Any]]], call_id: Any) -> dict[str, Any]:
		return next((dfh_parse_tool_args(pay.get('arguments', pay.get('input', '{}'))) for _, item in p_rows if isinstance((pay := item.get('payload')), dict) and pay.get('call_id') == call_id and str(pay.get('name') or '').endswith('spawn_agent')), {}) if call_id else {}
	# @used-by :meth:`DispatchAborter.abort()`
	def __commit_abort(self, pkg_rel: str, pkg_sha: str, parent_id: str, reviewer_id: str, reason: str, evidence_mode: str) -> dict[str, Any]:
		# @used-by :meth:`DispatchAborter.__commit_abort()`
		def _apply(index: dict[str, Any]) -> tuple[dict[str, Any], bool]:
			found = ReviewPackageState.find_package(index, pkg_sha)
			if None is found or ReviewPackageState.DISPATCHED != found[1].get('state'):
				raise ValueError(f'Architecture review package is no longer DISPATCHED: {pkg_rel}')
			entry = found[1]
			if entry.get('parent_id') and str(entry['parent_id']).strip().lower() != parent_id.lower():
				raise ValueError('Dispatched architecture review package belongs to a different parent conversation')
			# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
			if DispatchAborter.__is_reviewer_consumed(index, reviewer_id, package_sha256=pkg_sha, warm_reviewer_id=entry.get('warm_reviewer_id')):
				raise ValueError(f'Reviewer conversation UUID {reviewer_id} was already consumed by an earlier review or abort')
			stamp = datetime.now(timezone.utc).isoformat()
			if not ReviewPackageState.mark_aborted(index, pkg_sha, reason=reason, reviewer_id=reviewer_id, aborted_at=stamp):
				raise ValueError(f'Cannot transition package {pkg_rel} to ABORTED')
			sk = str(entry.get('scope_key') or ReviewPackageState.scope_key(entry.get('parent_id') or parent_id, entry.get('issue_url'), entry.get('subject_kind')))
			# 2026-12-07 "Remove ARCH-THRASH-GATE and ThrashCircuitState circuit breaker": https://github.com/dmitry-ai/harness/issues/569
			index.setdefault('aborted_dispatches', []).append({'package': pkg_rel, 'package_sha256': pkg_sha, 'parent_id': parent_id, 'reviewer_id': reviewer_id, 'reason': reason, 'evidence_mode': evidence_mode, 'scope_key': sk, 'aborted_at': stamp})
			# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
			ConvergenceLedger.clear_active_reviewer(index, reviewer_id=reviewer_id)
			return ({'aborted': True, 'session_root': self.__session_root.as_posix(), 'storage_root': self.__storage_root.as_posix(), 'package': pkg_rel, 'package_sha256': pkg_sha, 'state': ReviewPackageState.ABORTED, 'reviewer_id': reviewer_id, 'reason': reason, 'evidence_mode': evidence_mode, 'scope_key': sk, 'aborted_at': stamp}, True)
		return ReviewIndexRepository.locked_update(self.__storage_root, _apply)
	# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`DispatchAborter.__verify_abort_eligibility()`
	def __fetch_proof(self, parent_id: str, reviewer_id: str, *, wait_timeout: float, platform: str | None, instance: str | None, expected_package_sha256: str | None=None, round_start_step: int | None=None) -> dict[str, Any]:
		s_kw: dict[str, Any] = {**({'storage_root': self.__storage_root} if self.__storage_root != self.__session_root else {}), **({'expected_package_sha256': expected_package_sha256} if expected_package_sha256 else {}), **({'round_start_step': round_start_step} if None is not round_start_step else {})}
		if None is not self.__proof_fn:
			fn = self.__proof_fn
		else:
			from agent_tools import metrics
			fn = metrics.native_review_proof
		return fn(self.__session_root, parent_id, reviewer_id, write=False, platform=platform, instance=instance, wait_timeout=wait_timeout, role='ARCH', **s_kw)
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`DispatchAborter.__commit_abort()`
	@staticmethod
	def __is_reviewer_consumed(index: dict[str, Any], reviewer_id: str, *, package_sha256: str | None=None, warm_reviewer_id: Any=None) -> bool:
		rev_low = reviewer_id.lower()
		pkg_low = str(package_sha256 or '').strip().lower()
		is_warm = bool(pkg_low) and bool(warm_reviewer_id) and str(warm_reviewer_id).strip().lower() == rev_low
		return any((isinstance(it, dict) and str(it.get('reviewer_id') or '').strip().lower() == rev_low and ((not is_warm) or str(it.get('package_sha256') or '').strip().lower() == pkg_low) for slot in ('aborted_dispatches', 'reviews') for it in (index.get(slot) or ())))
	# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
	# @used-by :meth:`DispatchAborter.abort()`
	def __load_dispatched_target(self, package_ref: str, parent_id: str) -> tuple[str, str, dict[str, Any]]:
		self.__storage_root, self.__session_root, pkg_rel, pkg_sha, pkg = ReviewStorageRouter.locate_dispatched_target(self.__root, package_ref, parent_id, repo=self.__repo)
		return (pkg_rel, pkg_sha, pkg)
	# @used-by :meth:`DispatchAborter.__verify_evidence_arch_role()`
	@staticmethod
	def __matches_arch_agent(surface: Any, agent_name: str) -> bool:
		plat = DispatchAborter.__SURFACE_PLATFORMS.get(str(surface or ''))
		exp = str(dfh_platform_settings(plat).get('roles', {}).get('ARCH', {}).get('agent') or 'arch-auditor') if plat and agent_name else ''
		return bool(exp) and (agent_name == exp or ('codex' == plat and agent_name.endswith('/' + exp)))
	# @used-by :meth:`DispatchAborter.__verify_abort_eligibility()`
	# @used-by :meth:`DispatchAborter.__verify_crashed_antigravity()`
	# @used-by :meth:`DispatchAborter.__verify_crashed_codex()`
	# @used-by :meth:`DispatchAborter.__verify_crashed_fallback()`
	# @used-by :meth:`DispatchAborter.__verify_saved_evidence()`
	@staticmethod
	def __reject_any_valid_verdict(texts: Sequence[Any], pkg: dict[str, Any], pkg_rel: str, pkg_sha: str) -> None:
		for raw_text in texts:
			DispatchAborter.__reject_if_valid_verdict(raw_text, pkg, pkg_rel, pkg_sha)
	# @used-by :meth:`DispatchAborter.__reject_any_valid_verdict()`
	@staticmethod
	def __reject_if_valid_verdict(raw_text: Any, pkg: dict[str, Any], pkg_rel: str, pkg_sha: str) -> None:
		if isinstance(raw_text, str) and raw_text.strip():
			try:
				parsed = json.loads(VerdictDecoder.strip_fence_if_present(raw_text))
			except ValueError:
				parsed = None
			if isinstance(parsed, dict) and (not ReviewValidator().validate(parsed, pkg, package_rel=pkg_rel, package_sha256=pkg_sha)):
				raise ValueError('Dispatched arch-auditor already produced a schema-valid verdict; record it via harness.py arch-record-review instead of aborting')
	# @used-by :meth:`DispatchAborter.__verify_crashed_fallback()`
	@staticmethod
	def __resolve_fallback_adapter(res_plat: str | None) -> str:
		from agent_tools.runtime import platform_adapter_name, platform_name
		try:
			r = platform_adapter_name(platform_name(res_plat))
		except (KeyError, ValueError) as exc:
			raise ValueError(f'Unsupported platform for crashed-reviewer abort fallback: {res_plat!r}') from exc
		return r
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`DispatchAborter.__trace_response_texts()`
	@staticmethod
	def __opencode_sliced_texts(db_path: Path, reviewer_id: str | None, round_start_step: int) -> list[str]:
		r, sid = ([], str(reviewer_id or '').strip())
		if sid:
			try:
				with dfh_open_readonly_sqlite(db_path, row_factory=sqlite3.Row) as conn:
					row = conn.execute('SELECT id FROM session_v2 WHERE LOWER(id)=LOWER(?) LIMIT 1', (sid,)).fetchone()
					if None is not row:
						by_msg: dict[str, list[str]] = {}
						for prow in conn.execute("SELECT sp.message_id, sp.data FROM session_part sp JOIN session_message sm ON sm.id=sp.message_id WHERE sm.session_id=? AND sm.type='assistant' AND sm.seq>? AND sp.type='text' ORDER BY sm.seq ASC, sp.ordinal ASC", (str(row['id']), round_start_step)).fetchall():
							parsed = json.loads(prow['data']) if isinstance(prow['data'], str) and prow['data'].strip() else None
							if isinstance(parsed, dict) and isinstance(parsed.get('text'), str):
								by_msg.setdefault(str(prow['message_id']), []).append(parsed['text'])
						r = [joined for chunks in by_msg.values() if (joined := ''.join(chunks)).strip()]
			except (OSError, ValueError, sqlite3.Error):
				r = []
		return r
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`DispatchAborter.__verify_abort_eligibility()`
	# @used-by :meth:`DispatchAborter.__verify_saved_evidence()`
	@staticmethod
	def __trace_response_texts(surface: Any, native_log: Any, *, reviewer_id: str | None=None, round_start_step: int | None=None) -> list[str]:
		r: list[str] = []
		if isinstance(native_log, (str, Path)) and str(native_log).strip() and (log_p := Path(native_log)).is_file():
			if 'opencode-ui' == surface:
				from Df.Harness.Arch.OpenCodeCrashVerifier import OpenCodeCrashVerifier
				r = DispatchAborter.__opencode_sliced_texts(log_p, reviewer_id, round_start_step) if None is not round_start_step else OpenCodeCrashVerifier.extract_response_texts(log_p, reviewer_id)
			elif 'antigravity-ui' == surface:
				r = [str(row.get('content')) for row in RoundProofSliceSpecification.slice_ag_rows(dfh_read_jsonl_objects(log_p), round_start_step=round_start_step) if isinstance(row, dict) and 'PLANNER_RESPONSE' == row.get('type') and str(row.get('content') or '').strip()]
			elif 'codex-ui' == surface:
				r = [str(pay.get('last_agent_message')) for _, row in RoundProofSliceSpecification.slice_codex_rows(list(enumerate(dfh_read_jsonl_objects(log_p))), round_start_step=round_start_step) if isinstance(row, dict) and 'event_msg' == row.get('type') and isinstance(pay := row.get('payload'), dict) and 'task_complete' == pay.get('type') and str(pay.get('last_agent_message') or '').strip()]
		return r
	# @used-by :meth:`DispatchAborter.__verify_crashed_codex()`
	@staticmethod
	def __validate_codex_child_arch(parent_id: str, c_row: dict[str, Any], p_rows: list, c_rows: list) -> tuple:
		exp_agent = str(dfh_platform_settings('codex').get('roles', {}).get('ARCH', {}).get('agent') or 'arch-auditor')
		meta = c_rows[0][1]['payload']
		spawn = (meta.get('source') or {}).get('subagent', {}).get('thread_spawn', {}) if isinstance(meta.get('source'), dict) else {}
		if spawn.get('parent_thread_id') != parent_id or (c_row.get('agent_path') and c_row['agent_path'] != spawn.get('agent_path')):
			raise ValueError('Codex trace does not establish this parent/child relationship')
		inv = dfh_codex_spawn(p_rows, meta)
		a_path, a_type = (str(spawn.get('agent_path') or '').strip(), str((inv[2] or {}).get('agent_type') or '').strip())
		ok_arch = (a_type == exp_agent) if a_type else (a_path == exp_agent or a_path.endswith('/' + exp_agent))
		if not ok_arch:
			raise ValueError('Crashed Codex subagent is not an ARCH role reviewer')
		return inv
	# @used-by :meth:`DispatchAborter.abort()`
	@staticmethod
	def __validate_inputs(package_ref: str, parent_id: str, reviewer_id: str, reason: str) -> tuple[str, str, str, str]:
		n_ref, n_par, n_rev, n_rsn = (str(package_ref or '').strip(), str(parent_id or '').strip(), str(reviewer_id or '').strip(), str(reason or '').strip())
		if not n_ref or not n_par or not n_rev or not n_rsn:
			raise ValueError('arch-abort-dispatch requires non-empty --package, --parent, --reviewer, and --reason')
		if n_par.lower() == n_rev.lower():
			raise ValueError('Reviewer conversation UUID must differ from parent conversation UUID')
		return (n_ref, n_par, n_rev, n_rsn)
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`DispatchAborter.abort()`
	def __verify_abort_eligibility(self, parent_id: str, reviewer_id: str, pkg: dict[str, Any], pkg_rel: str, pkg_sha: str, *, native_evidence: Path | None, wait_timeout: float, platform: str | None, instance: str | None) -> str:
		start_step = ConvergenceLedger.round_start_step_for_reviewer(ReviewIndexRepository.load(self.__storage_root), issue_url=pkg.get('issue_url'), kind=str(pkg.get('subject_kind') or 'design'), target_repo=pkg.get('target_repo'), reviewer_id=reviewer_id)
		if None is not native_evidence:
			self.__verify_saved_evidence(native_evidence, parent_id, reviewer_id, pkg, pkg_rel, pkg_sha)
			r = 'native_evidence'
		else:
			try:
				proof = self.__fetch_proof(parent_id, reviewer_id, wait_timeout=wait_timeout, platform=platform, instance=instance, expected_package_sha256=pkg_sha, round_start_step=start_step)
			except RetryableProofError:
				raise
			except ValueError:
				self.__verify_crashed_fallback(parent_id, reviewer_id, pkg, pkg_rel, pkg_sha, platform=platform, instance=instance, round_start_step=start_step)
				r = 'crashed_trace'
			else:
				self.__verify_proof_assignment(proof, pkg_rel, pkg_sha, parent_id, round_start_step=start_step)
				DispatchAborter.__verify_evidence_arch_role(proof)
				DispatchAborter.__reject_any_valid_verdict([proof.get('final_response'), *DispatchAborter.__trace_response_texts(proof.get('surface'), proof.get('native_log'), reviewer_id=reviewer_id, round_start_step=start_step)], pkg, pkg_rel, pkg_sha)
				r = 'native_proof'
		return r
	# @used-by :meth:`DispatchAborter.__verify_evidence_arch_role()`
	@staticmethod
	def __verify_codex_proof_agent_type(proof: dict[str, Any]) -> None:
		exp_agent = str(dfh_platform_settings('codex').get('roles', {}).get('ARCH', {}).get('agent') or 'arch-auditor')
		direct_type = str(proof.get('agent_type') or '').strip()
		if direct_type and exp_agent != direct_type:
			raise ValueError('Native Codex evidence does not establish an ARCH role reviewer')
		p_log = Path(proof['parent_log']) if isinstance(proof.get('parent_log'), (str, Path)) and str(proof['parent_log']).strip() else None
		c_log = Path(proof['native_log']) if isinstance(proof.get('native_log'), (str, Path)) and str(proof['native_log']).strip() else None
		if None is not p_log and p_log.is_file():
			call_id = proof['model_selection'].get('invocation_call_id') if isinstance(proof.get('model_selection'), dict) else None
			spawn_type = str(DispatchAborter.__codex_proof_spawn_args(p_log, c_log, call_id).get('agent_type') or '').strip()
			if spawn_type and exp_agent != spawn_type:
				raise ValueError('Native Codex spawn_agent does not establish an ARCH role reviewer')
	# 2026-12-08 "Implement TurnCompactionAdapter and DispatchAborter trace-defect duality": https://github.com/dmitry-ai/harness/issues/609
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`DispatchAborter.__verify_crashed_fallback()`
	def __verify_crashed_antigravity(self, parent_id: str, reviewer_id: str, pkg: dict[str, Any], pkg_rel: str, pkg_sha: str, backend: Any, instance: str | None, *, round_start_step: int | None=None) -> None:
		from Df.Harness.lib.ag_inputs import dfh_antigravity_paths, dfh_transcript_path
		exp_agent = str(dfh_platform_settings('antigravity').get('roles', {}).get('ARCH', {}).get('agent') or 'arch-auditor')
		paths = dfh_antigravity_paths(backend=backend, instance=instance, conversation_id=reviewer_id)
		conv_db = Path(paths['conversations_db'])
		with dfh_open_readonly_sqlite(conv_db, row_factory=sqlite3.Row) as conn:
			child = conn.execute('SELECT parent_conversation_id,agent_name FROM conversation_summaries WHERE conversation_id=?', (reviewer_id,)).fetchone()
		if None is child or str(child['parent_conversation_id'] or '').lower() != parent_id.lower() or exp_agent != child['agent_name']:
			raise ValueError('Antigravity trace does not establish an independent ARCH child of this parent')
		if _is_reviewer_in_flight(conv_db, reviewer_id):
			raise RetryableProofError('Antigravity arch-auditor is still running; wait before aborting')
		log = dfh_transcript_path(paths['brain_dir'], reviewer_id)
		rows = RoundProofSliceSpecification.slice_ag_rows(dfh_read_jsonl_objects(log) if log.is_file() else [], round_start_step=round_start_step)
		prompts = dfh_reviewer_incoming_prompts(rows, parent_id=parent_id, parent_log=dfh_transcript_path(paths['brain_dir'], parent_id), reviewer_id=reviewer_id, agent_name=exp_agent)
		if not rows or (not any((Path(pkg_rel).name in txt or pkg_sha in txt for txt in prompts))):
			raise ValueError('Crashed Antigravity reviewer was not assigned this frozen package')
		# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
		# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
		has_in = self.__ag_has_review_input(rows, parent_id, reviewer_id, pkg_sha)
		if has_in and (not any(dfh_review_trace_defects(self.__session_root, prompts, rows, role='ARCH', storage_root=self.__storage_root))):
			resps = [row.get('content') for row in rows if isinstance(row, dict) and 'PLANNER_RESPONSE' == row.get('type') and str(row.get('content') or '').strip()]
			DispatchAborter.__reject_any_valid_verdict(resps, pkg, pkg_rel, pkg_sha)
	# 2026-12-08 "Implement TurnCompactionAdapter and DispatchAborter trace-defect duality": https://github.com/dmitry-ai/harness/issues/609
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`DispatchAborter.__verify_crashed_fallback()`
	def __verify_crashed_codex(self, parent_id: str, reviewer_id: str, pkg: dict[str, Any], pkg_rel: str, pkg_sha: str, backend: Any, instance: str | None, *, round_start_step: int | None=None) -> None:
		from Df.Harness.lib.codex_trace import dfh_codex_paths, dfh_codex_trace
		paths = dfh_codex_paths(backend, profile=instance, conversation_id=reviewer_id)
		_, _, _, p_rows = dfh_codex_trace(paths['home'], parent_id, paths=paths)
		c_row, _, _, c_rows = dfh_codex_trace(paths['home'], reviewer_id, paths=paths)
		inv = DispatchAborter.__validate_codex_child_arch(parent_id, c_row, p_rows, c_rows)
		sl_rows = RoundProofSliceSpecification.slice_codex_rows(c_rows, round_start_step=round_start_step)
		events = [item['payload'] for _, item in sl_rows if 'event_msg' == item.get('type') and isinstance(item.get('payload'), dict)]
		lifecycle = [ev for ev in events if ev.get('type') in DispatchAborter.__LIFECYCLE_EVENTS]
		if lifecycle and 'task_started' == lifecycle[-1].get('type'):
			raise RetryableProofError('Codex arch-auditor is still running; wait before aborting')
		prompts = DispatchAborter.__codex_plaintext_prompts(p_rows, reviewer_id, inv[2].get('message'))
		assigned, eff_prompts, has_in = dfh_codex_assigned_package(self.__storage_root, sl_rows, prompts, parent_id, reviewer_id, pkg_rel, pkg_sha, role='ARCH')
		if not assigned:
			raise ValueError('Crashed Codex reviewer was not assigned this frozen package')
		if has_in and (not any(dfh_review_trace_defects(self.__session_root, eff_prompts, sl_rows, role='ARCH', storage_root=self.__storage_root))):
			done = [ev.get('last_agent_message') for ev in events if 'task_complete' == ev.get('type') and str(ev.get('last_agent_message') or '').strip()]
			DispatchAborter.__reject_any_valid_verdict(done, pkg, pkg_rel, pkg_sha)
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`DispatchAborter.__verify_abort_eligibility()`
	def __verify_crashed_fallback(self, parent_id: str, reviewer_id: str, pkg: dict[str, Any], pkg_rel: str, pkg_sha: str, *, platform: str | None, instance: str | None, round_start_step: int | None=None) -> None:
		if not all((DispatchAborter.__UUID_RE.fullmatch(x.lower()) for x in (parent_id, reviewer_id))):
			raise ValueError('Native parent/reviewer UUIDs required for crashed-reviewer abort')
		from Df.Harness.Meta.MetricsSummarizer import MetricsSummarizer
		res_plat, res_backend, res_inst = MetricsSummarizer.resolve_target(platform, None, instance, conversation_id=reviewer_id)
		plat_adapter = DispatchAborter.__resolve_fallback_adapter('opencode' if None is res_plat and reviewer_id.lower().startswith('ses_') else res_plat)
		if 'antigravity' == plat_adapter:
			self.__verify_crashed_antigravity(parent_id, reviewer_id, pkg, pkg_rel, pkg_sha, res_backend, res_inst, round_start_step=round_start_step)
		elif 'codex' == plat_adapter:
			self.__verify_crashed_codex(parent_id, reviewer_id, pkg, pkg_rel, pkg_sha, res_backend, res_inst, round_start_step=round_start_step)
		elif 'opencode' == plat_adapter:
			from Df.Harness.Arch.OpenCodeCrashVerifier import OpenCodeCrashVerifier
			OpenCodeCrashVerifier.verify_crashed(self.__session_root, parent_id, reviewer_id, pkg, pkg_rel, pkg_sha, res_backend, res_inst, reject_verdict_fn=DispatchAborter.__reject_any_valid_verdict, storage_root=self.__storage_root)
		else:
			raise ValueError(f'Unsupported platform for crashed-reviewer abort fallback: {plat_adapter!r}')
	# @used-by :meth:`DispatchAborter.__verify_abort_eligibility()`
	# @used-by :meth:`DispatchAborter.__verify_saved_evidence()`
	@staticmethod
	def __verify_evidence_arch_role(proof: dict[str, Any]) -> None:
		meta = proof.get('executor_metadata')
		meta_role = meta.get('role') if isinstance(meta, dict) else None
		if None is not meta_role and 'ARCH' != meta_role:
			raise ValueError('Native evidence does not establish an ARCH role reviewer')
		if not DispatchAborter.__matches_arch_agent(proof.get('surface'), str(proof.get('agent_name') or '').strip()):
			raise ValueError('Native evidence does not establish an ARCH role reviewer')
		if 'codex-ui' == proof.get('surface'):
			DispatchAborter.__verify_codex_proof_agent_type(proof)
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`DispatchAborter.__verify_abort_eligibility()`
	def __verify_proof_assignment(self, proof: dict[str, Any], pkg_rel: str, pkg_sha: str, parent_id: str, *, round_start_step: int | None=None) -> None:
		pkg_name = Path(pkg_rel).name
		if None is not self.__assign_fn:
			ok = bool(self.__assign_fn(proof, pkg_rel, pkg_sha, parent_id))
		elif 'antigravity-ui' == proof.get('surface'):
			log = proof.get('native_log')
			step = proof.get('final_step')
			ok = bool(log) and (dfh_reviewer_assigned_package(log, pkg_name, parent_id=parent_id, final_step=step, round_start_step=round_start_step) or dfh_reviewer_assigned_package(log, pkg_sha, parent_id=parent_id, final_step=step, round_start_step=round_start_step))
		elif proof.get('surface') in ('codex-ui', 'opencode-ui'):
			inputs = proof.get('review_inputs') if isinstance(proof.get('review_inputs'), list) else []
			ok = any((isinstance(it, dict) and (Path(str(it.get('package') or '')).name == pkg_name or it.get('package_sha256') == pkg_sha) for it in inputs))
		else:
			raise ValueError(f"Unsupported or missing native review proof surface: {proof.get('surface')!r}")
		if not ok:
			raise ValueError('Dispatched arch-auditor was not assigned this frozen package')
	# @used-by :meth:`DispatchAborter.__verify_abort_eligibility()`
	def __verify_saved_evidence(self, native_evidence: Path, parent_id: str, reviewer_id: str, pkg: dict[str, Any], pkg_rel: str, pkg_sha: str) -> None:
		from agent_tools import metrics
		raw_ev = json.loads(Path(native_evidence).read_text(encoding='utf-8'))
		s_kw = {'storage_root': self.__storage_root} if self.__storage_root != self.__session_root else {}
		proof = metrics.verify_native_proof(self.__session_root, raw_ev, package=Path(pkg_rel).name, **s_kw)
		if str(proof.get('parent_id') or '').strip().lower() != parent_id.lower() or str(proof.get('reviewer_id') or '').strip().lower() != reviewer_id.lower():
			raise ValueError('Native evidence parent_id/reviewer_id does not match abort request')
		DispatchAborter.__verify_evidence_arch_role(proof)
		DispatchAborter.__reject_any_valid_verdict([proof.get('final_response'), *DispatchAborter.__trace_response_texts(proof.get('surface'), proof.get('native_log'), reviewer_id=reviewer_id)], pkg, pkg_rel, pkg_sha)
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.abort_dispatch()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_02a_abort_dispatch_without_and_with_repo_and_opencode_crash()`
	# @used-by :meth:`test_arch_convergence_contracts.ArchConvergenceContractsTests.test_04_dispatch_aborter_antigravity_trace_defect_duality()`
	# @used-by :meth:`test_arch_convergence_contracts.ArchConvergenceContractsTests.test_05_dispatch_aborter_codex_missing_review_input_duality()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_02_review_store_auto_round_start_step_and_warm_abort_pair_scoping()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_05_r1_fixes_warm_abort_slice_compaction_detection_dispatch_gate_and_child_report()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_06_r2_fixes_ag_missing_receipt_abort_and_live_upward_send_message()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_blocks_codex_spoofed_agent_type_on_completed_paths()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_blocks_cross_package_and_unknown_surface_replay()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_blocks_same_package_consumed_reviewer_replay()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_crashed_antigravity_and_codex_fallback_guards()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_refuses_to_discard_valid_needs_changes_verdict()`
	# @used-by :meth:`test_opencode_dispatch_and_git_context.OpenCodeDispatchAndGitContextTests.test_01_dispatch_aborter_opencode_native_proof_and_valid_verdict_guard()`
	# @used-by :meth:`test_opencode_dispatch_and_git_context.OpenCodeDispatchAndGitContextTests.test_02_dispatch_aborter_crashed_opencode_fallback_guards()`
	# @used-by :meth:`test_opencode_dispatch_and_git_context.OpenCodeDispatchAndGitContextTests.test_04_r2_remediations_deadlock_duality_role_spoof_and_hardening()`
	# @used-by :meth:`test_paradigm_invariants_and_contract_locks.ParadigmInvariantsAndContractLocksTests.test_02_review_validator_delta_pinned_audit_and_dispatch_aborter_suboptimal_paradigm()`
	def abort(self, package_ref: str, *, parent_id: str, reviewer_id: str, reason: str, native_evidence: Path | None=None, wait_timeout: float=0.0, platform: str | None=None, instance: str | None=None) -> dict[str, Any]:
		n_ref, n_par, n_rev, n_rsn = DispatchAborter.__validate_inputs(package_ref, parent_id, reviewer_id, reason)
		pkg_rel, pkg_sha, pkg = self.__load_dispatched_target(n_ref, n_par)
		ev_mode = self.__verify_abort_eligibility(n_par, n_rev, pkg, pkg_rel, pkg_sha, native_evidence=native_evidence, wait_timeout=wait_timeout, platform=platform, instance=instance)
		return self.__commit_abort(pkg_rel, pkg_sha, n_par, n_rev, n_rsn, ev_mode)
