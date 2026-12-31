# 2026-12-05 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
from __future__ import annotations
from typing import Any
import hashlib
import json
import re
class VerdictDecoder:
	__FENCE_RE = re.compile(r'^\s*```[A-Za-z0-9_-]*[ \t]*\r?\n(.*?)\r?\n?```\s*$', re.S)
	__PREFIXES = (b'```json\n', b'```json\r\n', b'```\n', b'```\r\n')
	__SUFFIXES = (b'\n```', b'\r\n```', b'\n```\n', b'\r\n```\r\n')
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.authenticate_report()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.authenticate_strategist_report()`
	@staticmethod
	def diagnose_digest_mismatch(report_bytes: bytes, expected_sha256: str | None) -> str:
		r = 'Arch-auditor verdict bytes differ from the authenticated native final response'
		if isinstance(expected_sha256, str) and expected_sha256:
			cores = (report_bytes, report_bytes.strip())
			matched = any((hashlib.sha256(pref + core + suff).hexdigest() == expected_sha256 for core in cores for pref in VerdictDecoder.__PREFIXES for suff in VerdictDecoder.__SUFFIXES))
			if matched:
				r = 'Arch-auditor native final response wrapped the JSON verdict in a Markdown code fence (```json ... ```); emit bare JSON without code fences and re-run arch-record-review'
		return r
	# 2026-12-31 "Unwrap Markdown-fenced JSON verdicts with SHA-256 verification":
	# https://github.com/dmitry-ai/harness/issues/1580
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.authenticate_report()`
	# @used-by tests/201–220/204.py::T204::t10
	@staticmethod
	def matches_authenticated_digest(report_bytes: bytes, expected_sha256: str | None) -> bool:
		r = False
		if isinstance(expected_sha256, str) and expected_sha256:
			if hashlib.sha256(report_bytes).hexdigest() == expected_sha256:
				r = True
			else:
				unwrapped = VerdictDecoder.strip_fence_if_present(report_bytes.decode('utf-8', errors='replace')).encode('utf-8')
				cores = (report_bytes, report_bytes.strip(), unwrapped)
				r = hashlib.sha256(unwrapped).hexdigest() == expected_sha256 or any((hashlib.sha256(pref + core + suff).hexdigest() == expected_sha256 for core in cores for pref in VerdictDecoder.__PREFIXES for suff in VerdictDecoder.__SUFFIXES))
		return r
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.record_review()`
	# @used-by tests/201–220/204.py::T204::t10
	@staticmethod
	def parse_verdict_bytes(report_bytes: bytes) -> dict[str, Any]:
		# 2026-12-31 "Unwrap Markdown-fenced JSON verdicts with SHA-256 verification":
		# https://github.com/dmitry-ai/harness/issues/1580
		parsed = json.loads(VerdictDecoder.strip_fence_if_present(report_bytes.decode('utf-8')))
		if not isinstance(parsed, dict):
			raise ValueError('Arch-auditor verdict must decode to a JSON object')
		return parsed
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__reject_if_valid_verdict()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.__decode_report_object()`
	# @used-by :meth:`Df.Harness.Review.NativeProofVerifier.NativeProofVerifier.__canonical_json_matches()`
	# @used-by :meth:`VerdictDecoder.matches_authenticated_digest()`
	# @used-by :meth:`VerdictDecoder.parse_verdict_bytes()`
	@staticmethod
	def strip_fence_if_present(text: str) -> str:
		cleaned = text.strip()
		m = VerdictDecoder.__FENCE_RE.match(cleaned)
		return m.group(1).strip() if None is not m else cleaned