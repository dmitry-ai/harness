# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Core.lib.sha256 import df_sha256
# 2026-12-30 "Accept fenced canonical JSON equivalence in NativeProofVerifier":
# https://github.com/dmitry-ai/harness/issues/1335
from Df.Harness.Arch.VerdictDecoder import VerdictDecoder
from agent_tools.research import inside
import json
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
class NativeProofVerifier:
	# @used-by :func:`agent_tools.review.verify_entry_native_proof()`
	# @used-by :meth:`Df.Harness.Review.ReviewAuthorizer.ReviewAuthorizer.__validate_entry()`
	# @used-by tests/161–180/164.py::T164::t4
	def __init__(self, root, entry: dict, *, error_msg: str='Saved report differs from the actual native authored final response') -> None:
		self.__root = root
		self.__entry = entry
		self.__error_msg = error_msg
	# @used-by :func:`agent_tools.review.verify_entry_native_proof()`
	# @used-by :meth:`Df.Harness.Review.ReviewAuthorizer.ReviewAuthorizer.__validate_entry()`
	# @used-by tests/161–180/164.py::T164::t4
	def verify(self) -> dict:
		from agent_tools.metrics import verify_native_proof
		native = json.loads(inside(self.__root, self.__entry['native_evidence']).read_text(encoding='utf-8'))
		observed = verify_native_proof(self.__root, native, package=Path(self.__entry['package']).name)
		# 2026-12-30 "Accept fenced canonical JSON equivalence in NativeProofVerifier":
		# https://github.com/dmitry-ai/harness/issues/1335
		authored_bytes = inside(self.__root, self.__entry['authored_response']).read_bytes()
		if df_sha256(authored_bytes) != observed.get('final_response_sha256') and (not NativeProofVerifier.__canonical_json_matches(authored_bytes, observed)):
			raise ValueError(self.__error_msg)
		return observed
	# 2026-12-30 "Accept fenced canonical JSON equivalence in NativeProofVerifier":
	# https://github.com/dmitry-ai/harness/issues/1335
	# @used-by :meth:`NativeProofVerifier.verify()`
	@staticmethod
	def __canonical_json_matches(authored_bytes: bytes, observed: dict) -> bool:
		final_txt = observed.get('final_response')
		expected_sha = observed.get('final_response_sha256')
		r = False
		if isinstance(final_txt, str) and expected_sha and df_sha256(final_txt.encode('utf-8')) == expected_sha:
			try:
				a_obj = json.loads(VerdictDecoder.strip_fence_if_present(authored_bytes.decode('utf-8')))
				f_obj = json.loads(VerdictDecoder.strip_fence_if_present(final_txt))
				r = isinstance(a_obj, dict) and isinstance(f_obj, dict) and a_obj == f_obj
			except (UnicodeDecodeError, ValueError):
				r = False
		return r
