# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-31
# "Route Magento sync store writes through atomic fsync streams":
# https://github.com/dmitry-ai/harness/issues/1460
from collections.abc import Callable
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from Df.Core.lib.state import df_is_windows
from Df.Harness.Config.AtomicWriter import AtomicWriter
import hashlib
import json
import os
import time
# 2027-01-02
# "Implement V3 three-contour path resolution, atomic-tmp/locks routing, and ignore rules (Slice S1)":
# https://github.com/dmitry-ai/harness/issues/1664
_V3_TRACKED_SEGMENTS = ('ꘖ'.casefold(), 'Ⰿ'.casefold(), '♕'.casefold())
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# 2026-12-24 "Use exponential backoff in _acquire_stream_lock to eliminate contention sleep": https://github.com/dmitry-ai/harness/issues/891
# @used-by :func:`dfh_locked()`
# @used-by tests/21–40/27.py::T27::t2
def _acquire_stream_lock(stream, path: Path, timeout: float) -> None:
	deadline = time.monotonic() + timeout
	delay = 0.002
	while True:
		try:
			stream.seek(0)
			if df_is_windows():
				import msvcrt
				msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
			else:
				import fcntl
				fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
			break
		except OSError:
			if time.monotonic() >= deadline:
				raise TimeoutError(f'Lock busy: {path}')
			time.sleep(delay)
			delay = min(0.05, delay * 2.0)
# 2027-01-02
# "Implement V3 three-contour path resolution, atomic-tmp/locks routing, and ignore rules (Slice S1)":
# https://github.com/dmitry-ai/harness/issues/1664
# @used-by :func:`_resolve_lock_path()`
# @used-by :func:`dfh_local_dir_for()`
# @used-by :func:`dfh_temp_dir_for()`
def _ensure_v3_gitignore(contour_dir: Path) -> None:
	gi = contour_dir / '.gitignore'
	if (not gi.is_file()) or b'*\n' != gi.read_bytes():
		# 2027-01-02
		# "Skip mkdir in _ensure_v3_gitignore when contour .gitignore is already valid":
		# https://github.com/dmitry-ai/harness/issues/1694
		contour_dir.mkdir(parents=True, exist_ok=True)
		dfh_replace_bytes(gi, b'*\n')
# @used-by :func:`dfh_iter_embedded_json_objects()`
def _iter_str_json_objects(value: str, *, parse_root: bool, recursive: bool):
	parsed, loaded = (None, False)
	if parse_root:
		try:
			parsed, loaded = (json.loads(value), True)
		except ValueError:
			loaded = False
	if loaded:
		if not isinstance(parsed, str):
			yield from dfh_iter_embedded_json_objects(parsed, parse_root=parse_root, recursive=recursive)
	else:
		decoder, start = (json.JSONDecoder(), 0)
		while 0 <= (start := value.find('{', start)):
			try:
				item, size = decoder.raw_decode(value[start:])
			except ValueError:
				start += 1
			else:
				yield from dfh_iter_embedded_json_objects(item, parse_root=parse_root, recursive=recursive)
				start += size
# @used-by :func:`dfh_locked()`
def _release_stream_lock(stream) -> None:
	stream.seek(0)
	if df_is_windows():
		import msvcrt
		msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
	else:
		import fcntl
		fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
# 2027-01-02
# "Implement V3 three-contour path resolution, atomic-tmp/locks routing, and ignore rules (Slice S1)":
# https://github.com/dmitry-ai/harness/issues/1664
# @used-by :func:`dfh_locked()`
# @used-by tests/241–260/255.py::T255::t4
def _resolve_lock_path(path: Path) -> Path:
	proj = _v3_tracked_project_root(path)
	if None is proj:
		r = path
	else:
		temp_root = proj / 'ꘖ' / '♺'
		_ensure_v3_gitignore(temp_root)
		digest = hashlib.sha256(os.path.abspath(path).casefold().encode('utf-8')).hexdigest()[:16]
		r = temp_root / 'locks' / f'{digest}-{path.name}'
	return r
# 2027-01-02
# "Implement V3 three-contour path resolution, atomic-tmp/locks routing, and ignore rules (Slice S1)":
# https://github.com/dmitry-ai/harness/issues/1664
# @used-by :func:`_resolve_lock_path()`
def _v3_tracked_project_root(path: Path) -> Path | None:
	parts = Path(os.path.abspath(path)).parts
	folded = tuple((p.casefold() for p in parts))
	return next((Path(*parts[:idx]) for idx in range(len(folded) - 2) if _V3_TRACKED_SEGMENTS == folded[idx:idx + 3]), None)
# @used-by :func:`Df.Harness.lib.admission_ops.dfh_capture_admission()`
# @used-by :func:`Df.Harness.lib.cleanup_audit_ops.dfh_create_unique_log_file()`
# @used-by :func:`Df.Harness.lib.cleanup_mutation_ops.dfh_restore_antigravity()`
# @used-by :func:`Df.Harness.lib.config_blocks.dfh_store_content_backup()`
# @used-by :func:`Df.Harness.lib.journal_records.dfh_publish_step()`
# @used-by :func:`Df.Harness.lib.journal_records.dfh_record_step()`
# @used-by :func:`agent_tools.storage.create_bytes()`
# @used-by :func:`dfh_write_immutable_bytes()`
# @used-by :meth:`Df.Harness.Config.NativeProfile.Applier.Applier.__handle_failure()`
# @used-by :meth:`Df.Harness.Journal.Publisher.Publisher.__create_new_group()`
# @used-by :meth:`Df.Harness.Journal.Publisher.Publisher.__write_pending_step()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ProjectRegistrar.ProjectRegistrar.__upsert_project_file()`
# @used-by :meth:`Df.Harness.Text.DraftSnapshotter.DraftSnapshotter.__capture_new()`
def dfh_create_bytes(path: Path, data: bytes) -> None:
	AtomicWriter(path, data, mode='create').run()
# @used-by :func:`Df.Harness.lib.admission_ops.dfh_capture_admission()`
# @used-by :func:`Df.Harness.lib.admission_ops.dfh_resolve_admission_proof_file()`
# @used-by :func:`Df.Harness.lib.cli_input._check_parallel_answer_md_guard()`
# @used-by :func:`Df.Harness.lib.cli_input.dfh_verify_scratch_input_path()`
# @used-by :func:`Df.Harness.lib.config_blocks.dfh_load_project_receipt()`
# @used-by :func:`Df.Harness.lib.journal_upgrade._init_empty_journal_dirs()`
# @used-by :func:`Df.Harness.lib.journal_upgrade.dfh_upgrade_journal()`
# @used-by :func:`Df.Harness.lib.native_codex_plan.dfh_build_shared_native()`
# @used-by :func:`Df.Harness.lib.native_codex_plan.dfh_install_native_profiles()`
# @used-by :func:`Df.Harness.lib.native_codex_plan.dfh_retire_owned_project_projections()`
# @used-by :func:`Df.Harness.lib.native_codex_roles._collect_role_backup_originals()`
# @used-by :func:`Df.Harness.lib.native_links.dfh_backup()`
# @used-by :func:`Df.Harness.lib.native_links.dfh_state_path()`
# @used-by :func:`agent_tools.storage.data_dir_for()`
# @used-by :meth:`Df.Harness.Config.NativeProfile.Applier.Applier.__handle_failure()`
# @used-by :meth:`Df.Harness.Config.ProjectionPublisher.ProjectionPublisher.__write_backups_and_planned()`
# @used-by :meth:`Df.Harness.Config.ProjectionPublisher.ProjectionPublisher.run()`
# @used-by :meth:`Df.Harness.Grounding.MarkdownBaselineResolver.MarkdownBaselineResolver.__snapshot_baseline()`
# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__publish_group_backfill()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__publish_group()`
# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__capture_admission()`
# @used-by :meth:`Df.Harness.Text.DraftSnapshotter.DraftSnapshotter.snapshot()`
def dfh_data_dir_for(path: Path, *, exact_root: bool=False) -> Path:
	from Df.Harness.lib.path_resolve import dfh_project_paths
	return dfh_project_paths(Path(path), exact_root=exact_root).data_dir
# @used-by :func:`Df.Harness.lib.ag_review_wait._match_ag_output()`
# @used-by :func:`Df.Harness.lib.codex_metadata._collect_output_receipts()`
# @used-by :func:`_iter_str_json_objects()`
# @used-by :func:`agent_tools.platforms.codex._json_objects()`
# @used-by :func:`agent_tools.storage.iter_embedded_json_objects()`
# @used-by :meth:`Df.Harness.Experiment.ConditionAuditor.ConditionAuditor.__matches_session_mode()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.ReviewProver.ReviewProver.__match_part_receipts()`
def dfh_iter_embedded_json_objects(value: Any, *, parse_root: bool=True, recursive: bool=True):
	if isinstance(value, dict):
		yield value
		if recursive:
			for child in value.values():
				yield from dfh_iter_embedded_json_objects(child, parse_root=parse_root, recursive=recursive)
	elif isinstance(value, list):
		for child in value:
			yield from dfh_iter_embedded_json_objects(child, parse_root=parse_root, recursive=recursive)
	elif isinstance(value, str):
		yield from _iter_str_json_objects(value, parse_root=parse_root, recursive=recursive)
# @used-by :func:`Df.Harness.lib.journal_core.dfh_raw_state_dir()`
# @used-by :func:`agent_tools.storage.journal_data_dir_for()`
def dfh_journal_data_dir_for(eff: Path) -> Path:
	from Df.Harness.lib.path_resolve import dfh_resolve_journal_data_dir
	return dfh_resolve_journal_data_dir(Path(eff))
# 2027-01-02
# "Implement V3 three-contour path resolution, atomic-tmp/locks routing, and ignore rules (Slice S1)":
# https://github.com/dmitry-ai/harness/issues/1664
# @used-by :func:`Df.Harness.lib.runtime_snapshot_ops.dfh_runtime_store_dir()`
# @used-by :meth:`Df.Harness.Gc.RecyclableGcService.RecyclableGcService.__write_worktree_backup()`
# @used-by :meth:`Df.Harness.Perf.HookTimingLogRepository.HookTimingLogRepository.__resolve_store()`
# @used-by :meth:`Df.Harness.Runtime.LauncherRenderer.LauncherRenderer.__resolve_store()`
# @used-by :meth:`Df.Harness.Upwork.ProjectInitializer.ProjectInitializer.__prepare_v3_contours()`
# @used-by tests/241–260/254.py::T254::t2
# @used-by tests/241–260/254.py::T254::t6
def dfh_local_dir_for(path: Path, *, exact_root: bool=False) -> Path:
	from Df.Harness.lib.path_resolve import dfh_project_paths
	pp = dfh_project_paths(Path(path), exact_root=exact_root)
	if pp.is_v3:
		_ensure_v3_gitignore(pp.local_dir)
	return pp.local_dir
# @used-by :func:`Df.Harness.lib.cleanup_mutation_ops.dfh_remove_antigravity()`
# @used-by :func:`Df.Harness.lib.cleanup_mutation_ops.dfh_restore_antigravity()`
# @used-by :func:`Df.Harness.lib.completion_commands._begin_live()`
# @used-by :func:`Df.Harness.lib.completion_commands._prepare_once_full()`
# @used-by :func:`Df.Harness.lib.completion_recovery._execute_checkpoint_recovery()`
# @used-by :func:`Df.Harness.lib.completion_recovery._persist_similar_exemption()`
# @used-by :func:`Df.Harness.lib.completion_recovery.dfh_handoff_launcher_turn()`
# @used-by :func:`Df.Harness.lib.completion_recovery.dfh_ratchet_ok()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_persist_turn_recovery()`
# @used-by :func:`Df.Harness.lib.journal_records.dfh_record_step()`
# @used-by :func:`Df.Harness.lib.journal_records.dfh_recover_step()`
# @used-by :func:`Df.Harness.lib.journal_reservations.dfh_mark_conflict_reservation_released()`
# @used-by :func:`Df.Harness.lib.journal_reservations.dfh_prune_stale_reservations_batch()`
# @used-by :func:`Df.Harness.lib.journal_reservations.dfh_release_turn_steps()`
# @used-by :func:`Df.Harness.lib.journal_reservations.dfh_reserve_turn_steps_with_prior()`
# @used-by :func:`Df.Harness.lib.journal_reservations.dfh_trim_turn_reservation()`
# @used-by :func:`Df.Harness.lib.journal_upgrade._init_empty_journal_dirs()`
# @used-by :func:`Df.Harness.lib.journal_upgrade.dfh_upgrade_journal()`
# @used-by :func:`Df.Harness.lib.native_codex_plan.dfh_build_shared_native()`
# @used-by :func:`Df.Harness.lib.native_codex_plan.dfh_install_native_profiles()`
# @used-by :func:`Df.Harness.lib.native_codex_plan.dfh_retire_owned_project_projections()`
# @used-by :func:`agent_tools.storage.locked()`
# @used-by :meth:`Df.Apps.Magento.Common.AuthorExemplarCatalog.AuthorExemplarCatalog.record_prime()`
# @used-by :meth:`Df.Apps.Magento.Verify.IdeaPhpInspectionRunner.IdeaPhpInspectionRunner.__run_locked()`
# @used-by :meth:`Df.Apps.Magento.Verify.PhpStanRunner.PhpStanRunner.__run_locked()`
# @used-by :meth:`Df.Harness.Cleanup.Scanner.Scanner.__finalize_removal()`
# @used-by :meth:`Df.Harness.Cleanup.Scanner.Scanner.run()`
# @used-by :meth:`Df.Harness.Completion.AnswerCheckReceipt.AnswerCheckReceipt.try_fast_prepare()`
# @used-by :meth:`Df.Harness.Completion.CompactionHashVerifier.CompactionHashVerifier.__persist_read_digest()`
# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__reconcile_eligible()`
# @used-by :meth:`Df.Harness.Completion.TurnTelemetryRepository.TurnTelemetryRepository.__merge_into_target()`
# @used-by :meth:`Df.Harness.Config.ProjectionPublisher.ProjectionPublisher.run()`
# @used-by :meth:`Df.Harness.Gate.AsyncPollingPreToolGate.AsyncPollingPreToolGate.__evaluate_window()`
# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideStore.EmergencyOverrideStore.enable()`
# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideStore.EmergencyOverrideStore.record_bypassed_gate()`
# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideStore.EmergencyOverrideStore.revoke()`
# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideStore.FreestyleOverrideStore.enable()`
# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideStore.FreestyleOverrideStore.revoke()`
# @used-by :meth:`Df.Harness.Gate.LiteOverrideStore.LiteOverrideStore.enable()`
# @used-by :meth:`Df.Harness.Gate.LiteOverrideStore.LiteOverrideStore.mark_consumed()`
# @used-by :meth:`Df.Harness.Gate.LiteOverrideStore.LiteOverrideStore.mark_prepared()`
# @used-by :meth:`Df.Harness.Gate.LiteOverrideStore.LiteOverrideStore.record_deferred_gates()`
# @used-by :meth:`Df.Harness.Gate.LiteOverrideStore.LiteOverrideStore.revoke()`
# @used-by :meth:`Df.Harness.Gate.RepoTouchLedger.RepoTouchLedger.record_allowed_write()`
# @used-by :meth:`Df.Harness.Gate.RuleReadWindowStore.RuleReadWindowStore.__persist_cursor()`
# @used-by :meth:`Df.Harness.Gate.RuleReadWindowStore.RuleReadWindowStore.record_reads()`
# @used-by :meth:`Df.Harness.Gate.StallCircuitState.StallCircuitState.record_denial()`
# @used-by :meth:`Df.Harness.Gate.StallCircuitState.StallCircuitState.record_progress()`
# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__update_ramp_file()`
# @used-by :meth:`Df.Harness.Gate.TurnBudgetCounter.TurnBudgetCounter.__update_sidecar()`
# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.record_outcome()`
# @used-by :meth:`Df.Harness.Git.WorktreeRegistryLock.WorktreeRegistryLock.__init__()`
# @used-by :meth:`Df.Harness.Hook.AdvisoryBus.AdvisoryBus.__record()`
# @used-by :meth:`Df.Harness.Hook.EmergencyCapturer.EmergencyCapturer.run()`
# @used-by :meth:`Df.Harness.Hook.FreestyleCapturer.FreestyleCapturer.run()`
# @used-by :meth:`Df.Harness.Hook.TraceStepJournal.TraceStepJournal.append_delta()`
# @used-by :meth:`Df.Harness.Hook.TraceStepJournal.TraceStepJournal.save_full()`
# @used-by :meth:`Df.Harness.Issue.IssueAtomicityVerifier.IssueAtomicityVerifier.__write_disk_cache()`
# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__commit_step()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__commit_locked()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__rollback_locked()`
# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__commit_locked()`
# @used-by :meth:`Df.Harness.Journal.LivenessProbe.LivenessProbe.__mark_one_turn_abandoned()`
# @used-by :meth:`Df.Harness.Journal.Publisher.Publisher.run()`
# @used-by :meth:`Df.Harness.Journal.ReservationPreservationPolicy.ReservationPreservationPolicy.acknowledge_interior_gaps()`
# @used-by :meth:`Df.Harness.Journal.TurnSanitizer.TurnSanitizer.__abandon_turn()`
# @used-by :meth:`Df.Harness.Model.ModelQuarantineStore.ModelQuarantineStore.record_failure()`
# @used-by :meth:`Df.Harness.Model.ModelQuarantineStore.ModelQuarantineStore.save_candidates()`
# @used-by :meth:`Df.Harness.Perf.TelemetryDigestWriter.TelemetryDigestWriter.write_bundle()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ProjectRegistrar.ProjectRegistrar.__register_single()`
# @used-by :meth:`Df.Harness.Policy.DenialPolicyRefresher.DenialPolicyRefresher.__commit_atomic()`
# @used-by :meth:`Df.Harness.Policy.DenialPolicyRefresher.DenialPolicyRefresher.maybe_recompile()`
# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.maybe_retry_pending()`
# @used-by :meth:`Df.Harness.Policy.TurnPolicyRepository.TurnPolicyRepository.write_policy()`
# @used-by :meth:`Df.Harness.Runtime.SnapshotPromoter.SnapshotPromoter.activate_staged()`
# @used-by :meth:`Df.Harness.Runtime.SnapshotPromoter.SnapshotPromoter.run()`
# @used-by :meth:`Df.Harness.Text.DraftSnapshotter.DraftSnapshotter.snapshot()`
# @used-by tests/121–140/139.py
# @used-by tests/141–160/153.py
# @used-by tests/201–220/217.py::T217::t4
# @used-by tests/241–260/254.py::T254::t3
# @used-by tests/41–60/55.py::T55::t8
@contextmanager
def dfh_locked(path: Path, timeout: float=15, *, create: bool=True):
	# 2027-01-02
	# "Implement V3 three-contour path resolution, atomic-tmp/locks routing, and ignore rules (Slice S1)":
	# https://github.com/dmitry-ai/harness/issues/1664
	eff = _resolve_lock_path(Path(path))
	if create:
		eff.parent.mkdir(parents=True, exist_ok=True)
	with eff.open('a+b' if create else 'r+b') as stream:
		_acquire_stream_lock(stream, eff, timeout)
		try:
			yield
		finally:
			_release_stream_lock(stream)
# @used-by :func:`agent_tools.storage.read_addressed_json()`
def dfh_read_addressed_json(path: Path, *, suffix: str='', stem_match: bool=False, error_msg: str='Invalid immutable artifact') -> tuple[bytes, dict]:
	target = Path(path)
	raw = target.read_bytes()
	value = json.loads(raw.decode('utf-8-sig'))
	sha = hashlib.sha256(raw).hexdigest()
	expected = sha if stem_match else sha + suffix
	actual = target.stem if stem_match else target.name
	if not isinstance(value, dict) or actual != expected:
		raise ValueError(error_msg)
	return (raw, value)
# @used-by :func:`Df.Harness.lib.cleanup_mutation_ops.dfh_finish_pending()`
# @used-by :func:`Df.Harness.lib.cleanup_mutation_ops.dfh_remove_antigravity()`
# @used-by :func:`Df.Harness.lib.cleanup_mutation_ops.dfh_restore_antigravity()`
# @used-by :func:`Df.Harness.lib.completion_compaction.dfh_write_compaction_index_file()`
# @used-by :func:`Df.Harness.lib.completion_recovery._execute_checkpoint_recovery()`
# @used-by :func:`Df.Harness.lib.completion_recovery._persist_similar_exemption()`
# @used-by :func:`Df.Harness.lib.completion_recovery._write_recovery_records()`
# @used-by :func:`Df.Harness.lib.completion_recovery.dfh_ratchet_ok()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_persist_turn_recovery()`
# @used-by :func:`Df.Harness.lib.hook_stop_ops.dfh_save_guard()`
# @used-by :func:`Df.Harness.lib.hook_trace_cache._read_incremental_tail()`
# @used-by :func:`Df.Harness.lib.hook_trace_cache._save_disk_index()`
# @used-by :func:`Df.Harness.lib.journal_reservations.dfh_write_turn_reservations()`
# @used-by :func:`Df.Harness.lib.journal_sync_ops.dfh_persist_turn_state()`
# @used-by :func:`Df.Harness.lib.journal_sync_ops.dfh_write_index_doc()`
# @used-by :func:`Df.Harness.lib.journal_upgrade._rewrite_journal_readme()`
# @used-by :func:`Df.Harness.lib.journal_upgrade._sync_overlay_journal_slot()`
# @used-by :func:`Df.Harness.lib.project.dfh_rewrite_json_file()`
# @used-by :func:`Df.Harness.lib.rule_splitter._rollback_split()`
# @used-by :func:`Df.Harness.lib.rule_splitter._write_split_modules()`
# @used-by :func:`Df.Harness.lib.rule_splitter._write_updated_project_map()`
# @used-by :func:`Df.Harness.lib.runtime_snapshot_ops.dfh_deploy_git_hooks()`
# @used-by :func:`Df.Harness.lib.shadow_command.dfh_persist_shadow_replay_receipt()`
# @used-by :func:`_ensure_v3_gitignore()`
# @used-by :func:`agent_tools.storage.replace_bytes()`
# @used-by :meth:`Df.Apps.Magento.Common.AuthorExemplarCatalog.AuthorExemplarCatalog.__load_tree_index()`
# @used-by :meth:`Df.Apps.Magento.Common.AuthorExemplarCatalog.AuthorExemplarCatalog.record_prime()`
# @used-by :meth:`Df.Apps.Magento.Common.CoreHelperCatalog.CoreHelperCatalog.load()`
# @used-by :meth:`Df.Apps.Magento.Common.WinAdaptationCatalog.WinAdaptationCatalog.__apply_one()`
# @used-by :meth:`Df.Apps.Magento.Sync.CoreBaselineStager.CoreBaselineStager.__rollback_gitignore()`
# @used-by :meth:`Df.Apps.Magento.Sync.CoreBaselineStager.CoreBaselineStager.__stage_all()`
# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__apply_adaptations()`
# @used-by :meth:`Df.Apps.Magento.Verify.IdeaPluginPruner.IdeaPluginPruner.__write_disabled_file()`
# @used-by :meth:`Df.Apps.Magento.Verify.MagentoWorktreeAnalysisSandbox.MagentoWorktreeAnalysisSandbox.__copy_idea_metadata()`
# @used-by :meth:`Df.Apps.Magento.Verify.MagentoWorktreeAnalysisSandbox.MagentoWorktreeAnalysisSandbox.prepare_idea_sandbox()`
# @used-by :meth:`Df.Apps.Magento.Verify.MagentoWorktreeAnalysisSandbox.MagentoWorktreeAnalysisSandbox.write_file_receipts()`
# @used-by :meth:`Df.Apps.Magento.Verify.MagentoWorktreeAnalysisSandbox.MagentoWorktreeAnalysisSandbox.write_receipt()`
# @used-by :meth:`Df.Apps.Magento.Verify.PhpStanRunner.PhpStanRunner.write_neon_config()`
# @used-by :meth:`Df.Harness.Completion.CompactionHashVerifier.CompactionHashVerifier.__ensure_temp_gitignore()`
# @used-by :meth:`Df.Harness.Completion.CompactionHashVerifier.CompactionHashVerifier.__persist_read_digest()`
# @used-by :meth:`Df.Harness.Completion.TurnTelemetryRepository.TurnTelemetryRepository.__merge_into_target()`
# @used-by :meth:`Df.Harness.Config.NativeProfile.Applier.Applier.__apply_files()`
# @used-by :meth:`Df.Harness.Config.NativeProfile.Applier.Applier.__commit_receipt()`
# @used-by :meth:`Df.Harness.Config.NativeProfile.Applier.Applier.__rollback_files()`
# @used-by :meth:`Df.Harness.Config.ProjectionPublisher.ProjectionPublisher.__finalize_commit()`
# @used-by :meth:`Df.Harness.Config.ProjectionPublisher.ProjectionPublisher.__rollback_commit()`
# @used-by :meth:`Df.Harness.Config.ProjectionPublisher.ProjectionPublisher.__write_backups_and_planned()`
# @used-by :meth:`Df.Harness.Config.SharedNativeWorktreeSyncer.SharedNativeWorktreeSyncer.__apply_sync_writes()`
# @used-by :meth:`Df.Harness.Config.SharedNativeWorktreeSyncer.SharedNativeWorktreeSyncer.__rollback_sync()`
# @used-by :meth:`Df.Harness.Config.WorkspaceManifestSyncer.WorkspaceManifestSyncer.__sync_existing_manifest()`
# @used-by :meth:`Df.Harness.Config.WorkspaceManifestSyncer.WorkspaceManifestSyncer.__sync_kind()`
# @used-by :meth:`Df.Harness.Gate.AsyncPollingPreToolGate.AsyncPollingPreToolGate.__save_cursor()`
# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideStore.EmergencyOverrideStore.__persist()`
# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideStore.FreestyleOverrideStore.__persist()`
# @used-by :meth:`Df.Harness.Gate.LiteOverrideStore.LiteOverrideStore.__persist_lease()`
# @used-by :meth:`Df.Harness.Gate.LiteralUnicodeFixer.LiteralUnicodeFixer.apply_repo()`
# @used-by :meth:`Df.Harness.Gate.PythonMemberOrderFixer.PythonMemberOrderFixer.apply_repo()`
# @used-by :meth:`Df.Harness.Gate.QuotaCachePolicy.QuotaCachePolicy.record_pivot_breach()`
# @used-by :meth:`Df.Harness.Gate.RepoTouchLedger.RepoTouchLedger.__update_locked()`
# @used-by :meth:`Df.Harness.Gate.RuleReadWindowStore.RuleReadWindowStore.__persist_cursor()`
# @used-by :meth:`Df.Harness.Gate.RuleReadWindowStore.RuleReadWindowStore.record_reads()`
# @used-by :meth:`Df.Harness.Gate.StallCircuitState.StallCircuitState.__write_state()`
# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__query_and_cache_quota()`
# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__update_ramp_file()`
# @used-by :meth:`Df.Harness.Gate.TurnBudgetCounter.TurnBudgetCounter.__update_sidecar()`
# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.__update_locked()`
# @used-by :meth:`Df.Harness.Gc.RecyclableGcService.RecyclableGcService.__archive_untracked()`
# @used-by :meth:`Df.Harness.Gc.RecyclableGcService.RecyclableGcService.__stage_backup_files()`
# @used-by :meth:`Df.Harness.Git.BatchReplayEngine.BatchReplayEngine.__write_relocated_test()`
# @used-by :meth:`Df.Harness.Git.StagedGateReceiptCache.StagedGateReceiptCache.record_pass()`
# @used-by :meth:`Df.Harness.Git.TestModuleRelocator.TestModuleRelocator.relocate_in_tree()`
# @used-by :meth:`Df.Harness.Git.WorktreeCreator.WorktreeCreator.__ensure_owner_excluded()`
# @used-by :meth:`Df.Harness.Git.WorktreeCreator.WorktreeCreator.__persist_owner_passport()`
# @used-by :meth:`Df.Harness.Grounding.Tier0Index.Tier0Index.__persist_if_dirty()`
# @used-by :meth:`Df.Harness.Grounding.Tier0Index.Tier0Index.sync_ledger()`
# @used-by :meth:`Df.Harness.Hook.ActiveWaitStopGuard.ActiveWaitStopGuard.__save_state()`
# @used-by :meth:`Df.Harness.Hook.AdvisoryBus.AdvisoryBus.__record()`
# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__rollback_written()`
# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__write_planned()`
# @used-by :meth:`Df.Harness.Issue.IssueAtomicityVerifier.IssueAtomicityVerifier.__write_disk_cache()`
# @used-by :meth:`Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.__save_checkpoint()`
# @used-by :meth:`Df.Harness.Issue.IssueFirstPostToolReceipt.IssueFirstPostToolReceipt.capture_pre_call_snapshot()`
# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__apply_backfill_writes()`
# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__restore_snapshots()`
# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__update_turn_state()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__restore_file_map()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__write_sibling_state()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__write_target_state()`
# @used-by :meth:`Df.Harness.Journal.ForeignSyncQuarantine.ForeignSyncQuarantine.enter()`
# @used-by :meth:`Df.Harness.Journal.IdleProbeCache.IdleProbeCache.flush()`
# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__restore_file_map()`
# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__write_journal_group()`
# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__write_target_state()`
# @used-by :meth:`Df.Harness.Journal.LivenessProbe.LivenessProbe.__mark_one_turn_abandoned()`
# @used-by :meth:`Df.Harness.Journal.Publisher.Publisher.__load_existing_group()`
# @used-by :meth:`Df.Harness.Journal.Publisher.Publisher.run()`
# @used-by :meth:`Df.Harness.Journal.ReservationPreservationPolicy.ReservationPreservationPolicy.__persist_gaps_locked()`
# @used-by :meth:`Df.Harness.Journal.TurnSanitizer.TurnSanitizer.__abandon_turn()`
# @used-by :meth:`Df.Harness.Migrate.V3ProjectMigrator.V3ProjectMigrator.__init__()`
# @used-by :meth:`Df.Harness.Migrate.V3ProjectMigrator.V3ProjectMigrator.__rollback_backups()`
# @used-by :meth:`Df.Harness.Migrate.V3ProjectMigrator.V3ProjectMigrator.__rollback_moves()`
# @used-by :meth:`Df.Harness.Model.ModelQuarantineStore.ModelQuarantineStore.__write_doc()`
# @used-by :meth:`Df.Harness.Perf.SuiteProfiler.SuiteProfiler.run_cli()`
# @used-by :meth:`Df.Harness.Perf.SuiteWorker.SuiteWorker.main()`
# @used-by :meth:`Df.Harness.Perf.TelemetryDigestWriter.TelemetryDigestWriter.__upsert_jsonl()`
# @used-by :meth:`Df.Harness.Perf.TelemetryDigestWriter.TelemetryDigestWriter.write_bundle()`
# @used-by :meth:`Df.Harness.Perf.TimesheetBuilder.TimesheetBuilder.run_cli()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ProjectRegistrar.ProjectRegistrar.__upsert_project_file()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ProjectRegistrar.ProjectRegistrar.__write_folders()`
# @used-by :meth:`Df.Harness.Policy.DenialPolicyRefresher.DenialPolicyRefresher.__commit_atomic()`
# @used-by :meth:`Df.Harness.Policy.TurnPolicyRepository.TurnPolicyRepository.write_policy()`
# @used-by :meth:`Df.Harness.Runtime.SnapshotPromoter.SnapshotPromoter.__activate_release()`
# @used-by :meth:`Df.Harness.Runtime.SnapshotPromoter.SnapshotPromoter.__stage_and_check()`
# @used-by :meth:`Df.Harness.Runtime.SnapshotPromoter.SnapshotPromoter.__sync_legacy_pointer()`
# @used-by :meth:`Df.Harness.Tdd.TddCheckpointProjection.TddCheckpointProjection.__save_checkpoint()`
# @used-by :meth:`Df.Harness.Text.DraftSnapshotter.DraftSnapshotter.__capture_new()`
# @used-by :meth:`Df.Harness.Xref.Java.Syncer.Syncer.sync()`
# @used-by :meth:`Df.Harness.Xref.Js.Syncer.Syncer.sync()`
# @used-by :meth:`Df.Harness.Xref.Php.Syncer.Syncer.sync()`
# @used-by :meth:`Df.Harness.Xref.Python.Syncer.Syncer.sync()`
# @used-by tests/121–140/129.py::T129::t12
# @used-by tests/121–140/129.py::T129::t13
# @used-by tests/121–140/139.py
# @used-by tests/201–220/202.py::T202::t3
# @used-by tests/201–220/202.py::T202::t9
# @used-by tests/241–260/254.py::T254::t3
# @used-by tests/41–60/59.py::T59::t11
def dfh_replace_bytes(path: Path, data: bytes) -> None:
	AtomicWriter(path, data, mode='replace').run()
# 2026-12-31
# "Route Magento sync store writes through atomic fsync streams":
# https://github.com/dmitry-ai/harness/issues/1460
# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__seed_delta_baseline()`
# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__write_bounded_member()`
# @used-by tests/201–220/202.py::T202::t1
# @used-by tests/201–220/202.py::T202::t3
def dfh_replace_stream(path: Path, src: Any, *, on_chunk: Callable[[bytes], Any] | None=None, chunk_size: int=65536) -> None:
	AtomicWriter.replace_stream(path, src, on_chunk=on_chunk, chunk_size=chunk_size)
# 2027-01-02
# "Implement V3 three-contour path resolution, atomic-tmp/locks routing, and ignore rules (Slice S1)":
# https://github.com/dmitry-ai/harness/issues/1664
# @used-by :meth:`Df.Harness.Gc.RecyclableGcService.RecyclableGcService.shadow_replay_base()`
# @used-by :meth:`Df.Harness.Upwork.ProjectInitializer.ProjectInitializer.__prepare_v3_contours()`
# @used-by tests/241–260/254.py::T254::t2
# @used-by tests/241–260/254.py::T254::t6
def dfh_temp_dir_for(path: Path, *, exact_root: bool=False) -> Path:
	from Df.Harness.lib.path_resolve import dfh_project_paths
	pp = dfh_project_paths(Path(path), exact_root=exact_root)
	if pp.is_v3:
		_ensure_v3_gitignore(pp.temp_dir)
	return pp.temp_dir
# 2027-01-02
# "Implement V3 three-contour path resolution, atomic-tmp/locks routing, and ignore rules (Slice S1)":
# https://github.com/dmitry-ai/harness/issues/1664
# @used-by tests/241–260/254.py::T254::t2
def dfh_tracked_dir_for(path: Path, *, exact_root: bool=False) -> Path:
	from Df.Harness.lib.path_resolve import dfh_project_paths
	return dfh_project_paths(Path(path), exact_root=exact_root).tracked_dir
# @used-by :func:`Df.Harness.lib.completion_state.dfh_conflict()`
# @used-by :func:`Df.Harness.lib.trace_review.dfh_persist_review_proof()`
# @used-by :func:`agent_tools.storage.write_immutable_bytes()`
def dfh_write_immutable_bytes(path: Path, payload: bytes, *, diff_error: str='Immutable artifact differs') -> Path:
	target = Path(path)
	target.parent.mkdir(parents=True, exist_ok=True)
	if target.exists():
		if target.read_bytes() != payload:
			raise ValueError(diff_error)
	else:
		try:
			dfh_create_bytes(target, payload)
		except FileExistsError:
			if target.read_bytes() != payload:
				raise ValueError(diff_error)
	return target
