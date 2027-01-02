# 2026-10-11 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
from Df.Harness.Journal.Publisher import Publisher
from Df.Harness.lib.journal_core import JOURNAL_BUCKET_SIZE, JOURNAL_RANGE_SEP, TURN_RESERVATIONS_FILE, V1_PAIR, V2_PAIR, _BUCKET_DIR_RE, _LEGACY_ANALYSIS_NAMES, dfh_canonicalize_journal_dir_identity as canonicalize_journal_dir_identity, dfh_detect_journal_version as detect_journal_version, dfh_digest as digest, dfh_find_step_file as find_step_file, dfh_is_bucket_dir_name as is_bucket_dir_name, dfh_is_step_md as _is_step_md, dfh_iter_side_step_files as iter_side_step_files, dfh_journal_bucket_bounds as journal_bucket_bounds, dfh_journal_bucket_name as journal_bucket_name, dfh_journal_pair_dirs as journal_pair_dirs, dfh_journal_pair_names as journal_pair_names, dfh_norm_journal_response_text as norm_journal_response_text, dfh_norm_journal_text as norm_journal_text, dfh_parse_step_file_path as parse_step_file_path, dfh_raw_state_dir as _raw_state_dir, dfh_resolve_journal_dir as resolve_journal_dir, dfh_resolve_migrated_step_file as resolve_migrated_step_file, dfh_same_journal_identity as same_journal_identity, dfh_state_dir as state_dir, dfh_step_file as step_file, dfh_strip_local_file_scheme as strip_local_file_scheme
from Df.Harness.lib.journal_records import dfh_answer_groups as answer_groups, dfh_completed_request_group_index as completed_request_group_index, dfh_find_orphan_or_overwritten_steps as find_orphan_or_overwritten_steps, dfh_get_existing_step_ids as get_existing_step_ids, dfh_iter_answer_group_records as iter_answer_group_records, dfh_matching_group_response as matching_group_response, dfh_publish_step, dfh_record_step, dfh_recover_step, dfh_step_errors as step_errors, dfh_validate_payload as _payload, dfh_validate_step as validate_step, dfh_verify_answer as verify_answer
# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
# 2027-01-02
# "Delete journal_upgrade module, CLI subcommand, and legacy-v1-compatibility doc (Slice A3)":
# https://github.com/dmitry-ai/harness/issues/1705
from Df.Harness.lib.journal_reservations import RELEASED_CONFLICT_STATUS, dfh_is_released_conflict as is_released_conflict, dfh_iter_turn_reservations as iter_turn_reservations, dfh_mark_conflict_reservation_released as mark_conflict_reservation_released, dfh_read_turn_reservations as _read_turn_reservations, dfh_release_turn_steps as release_turn_steps, dfh_reserve_turn_steps as reserve_turn_steps, dfh_reserved_step_ids as reserved_step_ids, dfh_resolve_turn_step_candidates as resolve_turn_step_candidates, dfh_write_turn_reservations as _write_turn_reservations
from .storage import create_bytes, data_dir_for, journal_data_dir_for, locked, replace_bytes
# @used-by :func:`record_answer()`
# @used-by :func:`record_step()`
# @used-by :func:`recover_step()`
def _publish(directory: Path, step: int, state: dict, *, recovering: bool=False) -> None:
	dfh_publish_step(directory, step, state, recovering=recovering, create_bytes_fn=create_bytes)
# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
# @used-by :func:`Df.Harness.lib.text_workflow.dfh_record_text_answer()`
# @used-by :meth:`Df.Harness.Workflow.AnswerRecorder.AnswerRecorder.__resolve_steps()`
def record_answer(directory, requests, response, turn, request_ids=None, *, adopt_steps=None, admission=None, admission_roots=None, allow_reprepare=False, reserved_turn_key=None, adopt_conflict=False):
	return Publisher(directory, requests, response, turn, request_ids, adopt_steps=adopt_steps, admission=admission, admission_roots=admission_roots, allow_reprepare=allow_reprepare, reserved_turn_key=reserved_turn_key, adopt_conflict=adopt_conflict, ops={'create_bytes': create_bytes, 'publish': _publish}).run()
# @used-by unused
def record_step(journal_dir: Path, req_content: str, res_content: str, target_step: int | None=None, allow_overwrite: bool=False) -> int:
	return dfh_record_step(journal_dir, req_content, res_content, target_step=target_step, allow_overwrite=allow_overwrite, create_bytes_fn=create_bytes, publish_fn=_publish)
# @used-by unused
def recover_step(directory: Path, step: int, token: str):
	dfh_recover_step(directory, step, token, publish_fn=_publish)
