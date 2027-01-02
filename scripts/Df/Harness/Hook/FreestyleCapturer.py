# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Core.lib.sha256 import df_sha256_text
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
# 2026-12-31
# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
# https://github.com/dmitry-ai/harness/issues/1586
from Df.Harness.Journal.ReservationPreservationPolicy import ReservationPreservationPolicy
from Df.Harness.Meta.Builders import Builders
from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
from Df.Harness.Perf.TelemetryDigestWriter import TelemetryDigestWriter
# 2027-01-01
# "Accelerate TurnScanner delivery scans via runtime memoization":
# https://github.com/dmitry-ai/harness/issues/1635
from Df.Harness.Platform.Antigravity.IncrementalScanPolicy import IncrementalScanPolicy
from Df.Harness.lib import completion_core, completion_record, completion_state
from Df.Harness.lib.hook_stop_ops import dfh_find_target_turn
from Df.Harness.lib.journal_core import dfh_state_dir
from Df.Harness.lib.journal_reservations import dfh_release_turn_steps
from Df.Harness.lib.journal_sync_ops import dfh_resolve_sync_provenance
from Df.Harness.lib.storage import dfh_locked
import sqlite3
# 2026-12-30
# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
# https://github.com/dmitry-ai/harness/issues/1307
class FreestyleCapturer:
	# 2026-12-30
	# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
	# https://github.com/dmitry-ai/harness/issues/1307
	# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__capture_unprepared_freestyle()`
	# @used-by tests/141–160/155.py::T155::_run_capturer
	# @used-by tests/141–160/156.py::T156::t10
	# @used-by tests/241–260/247.py::T247::t3
	def __init__(self, root: Path, session_id: str, last_user_step: int, ctx: Mapping[str, Any]) -> None:
		self.__root = Path(root).resolve()
		self.__session_id = str(session_id or '').strip()
		self.__last_user_step = last_user_step
		self.__ctx = dict(ctx)
		# 2026-12-30
		# "Wire analytical_mode charter and journal provenance into turn lifecycle":
		# https://github.com/dmitry-ai/harness/issues/1342
		raw_prov = str(self.__ctx.get('completion_provenance') or '').strip()
		self.__provenance = raw_prov if raw_prov in ('analytical_mode', 'freestyle_mode') else 'freestyle_mode'
	# 2026-12-30
	# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
	# https://github.com/dmitry-ai/harness/issues/1307
	# @used-by :meth:`FreestyleCapturer.__publish_files()`
	def __build_response(self, native: dict[str, Any], turn: dict[str, Any], raw_text: str, meta_ctx: Mapping[str, Any]) -> str:
		body_text, embedded = PlanDeliverableSpecification.assemble_for_turn(raw_text, turn)
		eff_turn = {**turn, 'embedded_artifacts': embedded} if embedded else turn
		meta = Builders.build_journal(self.__root, native, eff_turn, journal_dir=meta_ctx['jdir'], steps=meta_ctx['steps'], turn_key=meta_ctx['turn_key'], turn_state_path=meta_ctx['state_path'], group_file=meta_ctx['group_file'], conversation_steps=meta_ctx['conv_steps'])
		j_sec = meta.setdefault('Journal', {})
		# 2026-12-30
		# "Wire analytical_mode charter and journal provenance into turn lifecycle":
		# https://github.com/dmitry-ai/harness/issues/1342
		j_sec['Provenance'] = self.__provenance
		j_sec['Preparation Verified'] = True
		return HeaderRenderer.prepend(body_text, meta)
	# 2026-12-30
	# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
	# https://github.com/dmitry-ai/harness/issues/1307
	# @used-by :meth:`FreestyleCapturer.run()`
	def __capture_locked(self, native: dict[str, Any], turn: dict[str, Any], raw_text: str) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		path, value = completion_state.dfh_load_turn_state(self.__root, native, turn, recovered=True, allow_extended=True)
		if None is completion_core.dfh_recorded(value) and 'handed_off' != value.get('status'):
			# 2027-01-02
			# "Remove dfh_ensure_project_journal_upgraded call sites across completion and workflow modules (Slice A2)":
			# https://github.com/dmitry-ai/harness/issues/1704
			jdir = completion_core.dfh_journal_dir(self.__root, value['journal'])
			written = self.__publish_files(native, turn, raw_text, {'jdir': jdir, 'state_path': path, 'turn_key': value['key']})
			if None is not written:
				r = self.__complete_delivered({'jdir': jdir, 'native': native, 'path': path, 'raw_text': raw_text, 'recorded': written[0], 'request_ids': written[1], 'turn': turn, 'value': value})
		return r
	# 2026-12-30
	# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
	# https://github.com/dmitry-ai/harness/issues/1307
	# @used-by :meth:`FreestyleCapturer.__capture_locked()`
	def __complete_delivered(self, bundle: Mapping[str, Any]) -> dict[str, Any]:
		path, value, native, turn = (bundle['path'], bundle['value'], bundle['native'], bundle['turn'])
		recorded, req_ids, raw_text, jdir = (bundle['recorded'], bundle['request_ids'], bundle['raw_text'], bundle['jdir'])
		value['prepared'] = dict(recorded)
		# 2026-12-30
		# "Wire analytical_mode charter and journal provenance into turn lifecycle":
		# https://github.com/dmitry-ai/harness/issues/1342
		value['completion_provenance'] = self.__provenance
		provenance = dfh_resolve_sync_provenance(value, adopt_conflict=False)
		value['journal_record'] = recorded
		value['delivery'] = {**recorded, 'completion_provenance': provenance, 'completion_step': turn.get('completion_step'), 'exec5_check': value.get('exec5_check'), 'final_step': turn.get('final_step'), 'native_response_sha256': df_sha256_text(raw_text), 'preparation_verified': True, 'source_file': native.get('source_file'), 'verified': True, 'verified_at': completion_core.dfh_now()}
		value['preparation_verified'] = True
		value['recovered_after_delivery'] = False
		value['status'] = 'delivered'
		value.pop('reserved_journal_steps', None)
		completion_core.dfh_persist(path, value)
		dfh_release_turn_steps(jdir, value['key'], request_ids=req_ids)
		cid = str(native.get('conversation_id') or value.get('conversation_id') or '').strip()
		ActiveTurnPointer.clear_if_turn_key(path.parent, cid, str(value.get('key') or '').strip())
		completion_core.dfh_sync_antigravity_conversation_title(self.__root, native, value['journal'])
		TelemetryDigestWriter.record_delivered(self.__root, native, turn, value)
		return {'captured': True, 'completion_provenance': provenance, 'journal_steps': list(recorded['journal_steps']), 'status': 'delivered', 'turn_key': value['key']}
	# 2026-12-30
	# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
	# https://github.com/dmitry-ai/harness/issues/1307
	# @used-by :meth:`FreestyleCapturer.__capture_locked()`
	def __publish_files(self, native: dict[str, Any], turn: dict[str, Any], raw_text: str, meta_ctx: Mapping[str, Any]) -> tuple[dict[str, Any], list[str]] | None:
		r: tuple[dict[str, Any], list[str]] | None = None
		jdir, turn_key, state_path = (meta_ctx['jdir'], meta_ctx['turn_key'], meta_ctx['state_path'])
		token, req_ids = completion_record.dfh_group(self.__root, native, turn, raw_text, jdir)
		group_file = dfh_state_dir(jdir) / 'answer-groups' / (token + '.json')
		if not (group_file.exists() and 'complete' == completion_core.dfh_read_meta(group_file).get('status')):
			# 2026-12-31
			# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
			# https://github.com/dmitry-ai/harness/issues/1586
			steps_res = ReservationPreservationPolicy.reserve_for_state_path(jdir, turn_key, state_path, {'cid': native['conversation_id'], 'req_ids': req_ids})
			try:
				conv_steps = completion_core.dfh_conversation_journal_steps(self.__root, jdir, native['conversation_id'])
				eff_resp = self.__build_response(native, turn, raw_text, {'conv_steps': conv_steps, 'group_file': group_file, 'jdir': jdir, 'state_path': state_path, 'steps': steps_res, 'turn_key': turn_key})
				rec, _ = completion_record.dfh_record(self.__root, native, turn, eff_resp, jdir, purpose='publication', ops={'lang_issues': lambda _reqs, _resp: []})
			except BaseException:
				dfh_release_turn_steps(jdir, turn_key, request_ids=req_ids)
				raise
			r = (rec, list(req_ids or ()))
		return r
	# 2026-12-30
	# "Wire analytical_mode charter and journal provenance into turn lifecycle":
	# https://github.com/dmitry-ai/harness/issues/1342
	# @used-by tests/141–160/156.py::T156::t10
	@property
	def provenance(self) -> str:
		return self.__provenance
	# 2026-12-30
	# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
	# https://github.com/dmitry-ai/harness/issues/1307
	# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__capture_unprepared_freestyle()`
	# @used-by tests/141–160/155.py::T155::_run_capturer
	# @used-by tests/241–260/247.py::T247::t3
	def run(self) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		raw_text = str(self.__ctx.get('last_planner_text') or '')
		if raw_text.strip() and self.__session_id:
			try:
				plat = str(self.__ctx.get('platform') or 'antigravity')
				# 2027-01-01
				# "Accelerate TurnScanner delivery scans via runtime memoization":
				# https://github.com/dmitry-ai/harness/issues/1635
				native = completion_core.dfh_native_scan(self.__root, self.__session_id, platform=plat, backend=self.__ctx.get('backend'), ops={'scan_options': IncrementalScanPolicy.FREESTYLE_SCAN_OPTIONS})
				turn = dfh_find_target_turn(native, self.__last_user_step)
				if None is not turn and turn.get('requests'):
					key = completion_core.dfh_turn_key(native, turn)
					with dfh_locked(completion_core.dfh_turn_lock(self.__root, key)):
						r = self.__capture_locked(native, turn, raw_text)
			except (OSError, ValueError, sqlite3.Error):
				r = None
		return r