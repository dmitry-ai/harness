# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Bind signed AnswerPrepareReceipt to StopChecksGate verification": https://github.com/dmitry-ai/harness/issues/872
from __future__ import annotations
from collections.abc import Collection, Mapping
from pathlib import Path
from typing import Any
import hashlib
import json
class AnswerPrepareReceipt:
	# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
	# 2026-12-31
	# "Add unconditional SyntheticSystemMessageSpecification across completion and stop gates":
	# https://github.com/dmitry-ai/harness/issues/1539
	CANONICAL_GATES = ('ephemeral_artifact_link', 'heading_numbering', 'plan_deliverable', 'scatter_banner', 'synthetic_system_message', 'unfinished_work_banner')
	SCHEMA_VERSION = 1
	__NON_EMPTY_STR_KEYS = ('body_sha256', 'receipt_sha256', 'response_sha256', 'turn_key')
	__PREFIX = 'df-ap-receipt:v1:'
	__STR_KEYS = ('body_sha256', 'policy_sha256', 'receipt_sha256', 'response_sha256', 'turn_key')
	# @used-by :meth:`AnswerPrepareReceipt.__digest_and_disk_error()`
	# @used-by :meth:`AnswerPrepareReceipt.build()`
	@classmethod
	def __canonical_digest(cls, turn_key: str, response_sha256: str, body_sha256: str, policy_sha256: str, completed_gates: tuple[str, ...]) -> str:
		payload = {'body_sha256': body_sha256, 'completed_gates': list(completed_gates), 'policy_sha256': policy_sha256, 'response_sha256': response_sha256, 'schema_version': cls.SCHEMA_VERSION, 'turn_key': turn_key}
		raw = cls.__PREFIX + json.dumps(payload, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
		return hashlib.sha256(raw.encode('utf-8')).hexdigest()
	# @used-by :meth:`AnswerPrepareReceipt.verify()`
	@classmethod
	def __digest_and_disk_error(cls, prep: Mapping[str, Any], parsed: Mapping[str, Any]) -> str | None:
		exp = cls.__canonical_digest(parsed['turn_key'], parsed['response_sha256'], parsed['body_sha256'], parsed['policy_sha256'], parsed['completed_gates'])
		if parsed['receipt_sha256'] != exp:
			r: str | None = 'answer_prepare_receipt SHA-256 digest mismatch'
		else:
			r = cls.__disk_sha_error(prep, parsed['response_sha256'])
		return r
	# @used-by :meth:`AnswerPrepareReceipt.__digest_and_disk_error()`
	@staticmethod
	def __disk_sha_error(prep: Mapping[str, Any], expected_sha: str) -> str | None:
		raw_file = str(prep.get('response_file') or '').strip()
		if not raw_file:
			r: str | None = 'prepared response_file missing in state'
		else:
			rf = Path(raw_file)
			if not rf.is_file():
				r = 'prepared response_file missing on disk'
			else:
				try:
					actual = hashlib.sha256(rf.read_bytes()).hexdigest()
					r = None if actual == expected_sha else 'prepared response_file SHA-256 mismatch (post-prepare disk tamper)'
				except OSError:
					r = 'prepared response_file unreadable on disk'
		return r
	# @used-by :meth:`AnswerPrepareReceipt.verify()`
	@classmethod
	def __field_mismatch_error(cls, state: Mapping[str, Any], prep: Mapping[str, Any], parsed: Mapping[str, Any]) -> str | None:
		if parsed['turn_key'] != str(state.get('key') or '').strip():
			r: str | None = 'answer_prepare_receipt turn_key mismatch'
		elif parsed['response_sha256'] != str(prep.get('response_sha256') or '').strip():
			r = 'answer_prepare_receipt response_sha256 mismatch'
		elif parsed['body_sha256'] != str(prep.get('body_sha256') or '').strip():
			r = 'answer_prepare_receipt body_sha256 mismatch'
		elif parsed['policy_sha256'] != cls.__state_policy_sha(state):
			r = 'answer_prepare_receipt policy_sha256 drift from active turn aspect_policy'
		else:
			r = None
		return r
	# @used-by :meth:`AnswerPrepareReceipt.build()`
	@staticmethod
	def __is_blocked_report(state: Mapping[str, Any], prep: Mapping[str, Any]) -> bool:
		kind = state.get('completion_kind') or prep.get('completion_kind')
		return 'blocked_report' == kind
	# @used-by :meth:`AnswerPrepareReceipt.verify()`
	@classmethod
	def __parse_receipt(cls, rec: Any) -> tuple[dict[str, Any] | None, str | None]:
		r: tuple[dict[str, Any] | None, str | None] = (None, 'malformed answer_prepare_receipt payload')
		if isinstance(rec, Mapping):
			ver_ok = int is type(rec.get('schema_version')) and cls.SCHEMA_VERSION == rec.get('schema_version')
			raw_gates = rec.get('completed_gates')
			gates_ok = isinstance(raw_gates, list) and all((isinstance(g, str) and bool(g.strip()) for g in raw_gates))
			strs_ok = all((k in rec and isinstance(rec[k], str) for k in cls.__STR_KEYS))
			if not ver_ok:
				r = (None, 'unsupported answer_prepare_receipt schema_version')
			elif gates_ok and strs_ok:
				norm = {k: rec[k].strip() for k in cls.__STR_KEYS}
				if all((bool(norm[k]) for k in cls.__NON_EMPTY_STR_KEYS)):
					r = ({**norm, 'completed_gates': tuple((g.strip() for g in raw_gates))}, None)
				else:
					r = (None, 'empty required digest or turn_key in answer_prepare_receipt')
		return r
	# @used-by :meth:`AnswerPrepareReceipt.__field_mismatch_error()`
	# @used-by :meth:`AnswerPrepareReceipt.build()`
	@staticmethod
	def __state_policy_sha(state: Mapping[str, Any]) -> str:
		pol = state.get('aspect_policy')
		return str(pol.get('policy_sha256') or '').strip() if isinstance(pol, Mapping) else ''
	# @used-by :meth:`AnswerPrepareReceipt.stamp_prepared()`
	@classmethod
	def build(cls, state: Mapping[str, Any], *, deferred_gates: Collection[str]=()) -> dict[str, Any]:
		prep = state.get('prepared') if isinstance(state.get('prepared'), Mapping) else {}
		diag = state.get('lite_deferred_diagnostics')
		skipped = {str(g).strip() for g in deferred_gates if str(g).strip()} | ({str(k).strip() for k in diag if str(k).strip()} if isinstance(diag, Mapping) else set())
		if cls.__is_blocked_report(state, prep):
			skipped.add('plan_deliverable')
		turn_key = str(state.get('key') or '').strip()
		resp_sha = str(prep.get('response_sha256') or '').strip()
		body_sha = str(prep.get('body_sha256') or '').strip()
		pol_sha = cls.__state_policy_sha(state)
		completed = tuple((g for g in cls.CANONICAL_GATES if g not in skipped))
		digest = cls.__canonical_digest(turn_key, resp_sha, body_sha, pol_sha, completed)
		return {'body_sha256': body_sha, 'completed_gates': list(completed), 'policy_sha256': pol_sha, 'receipt_sha256': digest, 'response_sha256': resp_sha, 'schema_version': cls.SCHEMA_VERSION, 'turn_key': turn_key}
	# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__finalize_prepared_state()`
	# @used-by :meth:`Df.Harness.Completion.FreestyleCompletionFastPath.FreestyleCompletionFastPath.__finalize()`
	# @used-by tests/61–80/64.py::T64::t10
	# @used-by tests/61–80/66.py::T66::t6
	@classmethod
	def stamp_prepared(cls, state: dict[str, Any], *, deferred_gates: Collection[str]=()) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		prep = state.get('prepared')
		if isinstance(prep, dict):
			r = cls.build(state, deferred_gates=deferred_gates)
			prep['answer_prepare_receipt'] = r
		return r
	# @used-by :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__verify_receipt()`
	# @used-by tests/141–160/156.py::T156::t1
	# @used-by tests/141–160/156.py::T156::t8
	# @used-by tests/141–160/156.py::T156::t9
	# @used-by tests/61–80/64.py::T64::t10
	@classmethod
	def verify(cls, state: Mapping[str, Any]) -> dict[str, Any]:
		prep = state.get('prepared') if isinstance(state.get('prepared'), Mapping) else None
		if (not isinstance(prep, Mapping)) or ('answer_prepare_receipt' not in prep):
			r: dict[str, Any] = {'completed_gates': frozenset(), 'present': False, 'reason': None, 'valid': False}
		else:
			parsed, parse_err = cls.__parse_receipt(prep.get('answer_prepare_receipt'))
			if None is not parse_err or None is parsed:
				r = {'completed_gates': frozenset(), 'present': True, 'reason': parse_err, 'valid': False}
			else:
				err = cls.__field_mismatch_error(state, prep, parsed) or cls.__digest_and_disk_error(prep, parsed)
				r = {'completed_gates': frozenset(parsed['completed_gates']) if None is err else frozenset(), 'present': True, 'reason': err, 'valid': None is err}
		return r