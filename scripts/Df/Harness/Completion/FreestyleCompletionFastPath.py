# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from typing import Any
from Df.Harness.Aspect.AnswerPrepareReceipt import AnswerPrepareReceipt
from Df.Harness.Gate.FreestyleCompletionSpecification import FreestyleCompletionSpecification
from Df.Harness.Perf.TelemetryDigestWriter import TelemetryDigestWriter
from Df.Harness.lib.completion_compaction import dfh_compact_compaction_check
from Df.Harness.lib.completion_core import dfh_now, dfh_persist, dfh_recorded, dfh_sync_antigravity_conversation_title, dfh_turns_folder
from Df.Harness.lib.completion_record import dfh_matches_recorded_response, dfh_record
from Df.Harness.lib.completion_state import dfh_unchanged
# 2026-12-30
# "Implement FreestyleCompletionFastPath and revoked-step immunity":
# https://github.com/dmitry-ai/harness/issues/1309
class FreestyleCompletionFastPath:
	# 2026-12-30
	# "Implement FreestyleCompletionFastPath and revoked-step immunity":
	# https://github.com/dmitry-ai/harness/issues/1309
	# @used-by :meth:`FreestyleCompletionFastPath.__finalize()`
	@staticmethod
	def __build_result(preparer: Any, title_sync: Any, provenance: str) -> dict[str, Any]:
		# 2026-12-30
		# "Wire analytical_mode charter and journal provenance into turn lifecycle":
		# https://github.com/dmitry-ai/harness/issues/1342
		r: dict[str, Any] = {**preparer.result, **(preparer.value.get('prepared') or {}), 'admission_verification': preparer.admission_check, 'completion_provenance': provenance, 'delivery_verified': False, 'ready': True, 'status': 'prepared'}
		if isinstance(preparer.value.get('compaction_check'), dict):
			r['compaction_check'] = dfh_compact_compaction_check(preparer.value['compaction_check'])
		if None is not title_sync:
			r['conversation_title_sync'] = title_sync
		return r
	# 2026-12-30
	# "Implement FreestyleCompletionFastPath and revoked-step immunity":
	# https://github.com/dmitry-ai/harness/issues/1309
	# @used-by :meth:`FreestyleCompletionFastPath.try_run()`
	@classmethod
	def __finalize(cls, preparer: Any, eff_ops: Mapping[str, Any], provenance: str) -> dict[str, Any]:
		now_fn = eff_ops.get('now') or dfh_now
		persist_fn = eff_ops.get('persist') or (lambda p, v: dfh_persist(p, v, ops=dict(eff_ops)))
		# 2026-12-30
		# "Wire analytical_mode charter and journal provenance into turn lifecycle":
		# https://github.com/dmitry-ai/harness/issues/1342
		preparer.value['completion_provenance'] = provenance
		preparer.value['status'] = 'prepared'
		preparer.value.pop('reserved_journal_steps', None)
		preparer.value.pop('admission_failure', None)
		preparer.value['readiness_check'] = {'checked_at': now_fn(), 'mode': provenance, 'verified': True}
		AnswerPrepareReceipt.stamp_prepared(preparer.value)
		persist_fn(preparer.path, preparer.value)
		title_sync = dfh_sync_antigravity_conversation_title(preparer.root, preparer.native, preparer.value['journal'], ops=dict(eff_ops))
		TelemetryDigestWriter.record_prepared(preparer.root, preparer.native, preparer.turn, preparer.value, ops=dict(eff_ops))
		return cls.__build_result(preparer, title_sync, provenance)
	# 2026-12-30
	# "Implement FreestyleCompletionFastPath and revoked-step immunity":
	# https://github.com/dmitry-ai/harness/issues/1309
	# @used-by :meth:`FreestyleCompletionFastPath.try_run()`
	@staticmethod
	def __prepare_conflict_and_reprepare(preparer: Any, eff_ops: Mapping[str, Any]) -> None:
		if preparer.value.get('prepared') and (not dfh_matches_recorded_response(preparer.value['prepared'], preparer.response, preparer.sha, ops=dict(eff_ops))):
			if None is not preparer.value.get('delivery') or 'delivered' == preparer.value.get('status') or preparer.turn.get('completed'):
				raise ValueError('Prepared response bytes are immutable after delivery; preserve the earlier version and reconcile before a corrective turn')
			preparer.allow_reprepare = True
		if 'conflict' == preparer.value.get('status'):
			raise ValueError('Resolve the native delivery conflict without overwriting journal history')
	# 2026-12-30
	# "Implement FreestyleCompletionFastPath and revoked-step immunity":
	# https://github.com/dmitry-ai/harness/issues/1309
	# @used-by :meth:`FreestyleCompletionFastPath.try_run()`
	@staticmethod
	def __record_entry(preparer: Any, eff_ops: Mapping[str, Any]) -> None:
		existing = None if preparer.allow_reprepare else dfh_recorded(preparer.value)
		record_fn = eff_ops.get('record')
		if None is not record_fn:
			preparer.value['prepared'], preparer.admission_check = record_fn(preparer.root, preparer.native, preparer.turn, preparer.response, preparer.value['journal'], existing=existing, allow_reprepare=preparer.allow_reprepare)
		else:
			rec_ops = {**eff_ops, 'lang_issues': lambda _reqs, _resp: []}
			preparer.value['prepared'], preparer.admission_check = dfh_record(preparer.root, preparer.native, preparer.turn, preparer.response, preparer.value['journal'], existing=existing, allow_reprepare=preparer.allow_reprepare, ops=rec_ops)
	# 2026-12-30
	# "Wire analytical_mode charter and journal provenance into turn lifecycle":
	# https://github.com/dmitry-ai/harness/issues/1342
	# @used-by :meth:`FreestyleCompletionFastPath.try_run()`
	@staticmethod
	def __resolve_provenance(preparer: Any, eff_ops: Mapping[str, Any]) -> str | None:
		turns_dir = (eff_ops.get('folder') or dfh_turns_folder)(preparer.root)
		cid = str(preparer.native.get('conversation_id') or preparer.value.get('conversation_id') or '').strip()
		turn_step = FreestyleCompletionSpecification.resolve_turn_step(preparer.turn, preparer.value)
		return FreestyleCompletionSpecification.completion_provenance_for(turns_dir, cid, turn_step, preparer.value)
	# 2026-12-30
	# "Implement FreestyleCompletionFastPath and revoked-step immunity":
	# https://github.com/dmitry-ai/harness/issues/1309
	# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.run()`
	# @used-by tests/141–160/156.py::T156::t2
	# @used-by tests/141–160/156.py::T156::t3
	@classmethod
	def try_run(cls, preparer: Any, *, ops: Mapping[str, Any] | None=None) -> dict[str, Any] | None:
		eff_ops = dict(ops) if isinstance(ops, Mapping) else {}
		# 2026-12-30
		# "Wire analytical_mode charter and journal provenance into turn lifecycle":
		# https://github.com/dmitry-ai/harness/issues/1342
		prov = cls.__resolve_provenance(preparer, eff_ops)
		if None is prov:
			r: dict[str, Any] | None = None
		else:
			cls.__prepare_conflict_and_reprepare(preparer, eff_ops)
			dfh_unchanged(preparer.root, preparer.native, preparer.turn, ops=eff_ops)
			cls.__record_entry(preparer, eff_ops)
			r = cls.__finalize(preparer, eff_ops, prov)
		return r
