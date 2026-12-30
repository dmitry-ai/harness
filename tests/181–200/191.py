# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import json
import sys
import tempfile
import unittest
_ROOT = Path(__file__).resolve().parents[2]
_SCRIPTS = _ROOT / 'scripts'
if str(_SCRIPTS) not in sys.path:
	sys.path.insert(0, str(_SCRIPTS))
from Df.Harness.lib.proof_metadata import (
	dfh_executor_metadata_equivalent,
	dfh_proof_semantically_equivalent,
	dfh_reuse_equivalent_proof,
)
# 2026-12-30 "Tolerate post-compaction inherited requested degradation in proof_metadata":
# https://github.com/dmitry-ai/harness/issues/1414
class T191(unittest.TestCase):
	# 2026-12-30 "Tolerate post-compaction inherited requested degradation in proof_metadata":
	# https://github.com/dmitry-ai/harness/issues/1414
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		src = {'kind': 'invoke_subagent', 'native_file': 'p.jsonl', 'step': 601}
		saved = self.__sample_meta(
			{'effort': 'high', 'executor_model': 'gemini-4-neon', 'generation_model': 'gemini-4-neon', 'model': 'gemini-4-neon', 'selection': 'inherit', 'source': src},
			verification={'detail': 'd', 'effort': 'verified', 'model': 'verified', 'status': 'verified'},
		)
		live = self.__sample_meta(
			{'effort': None, 'executor_model': None, 'generation_model': None, 'model': None, 'selection': 'inherit', 'source': dict(src)},
			verification={'detail': 'd', 'effort': 'unverified', 'model': 'unverified', 'status': 'unverified'},
		)
		self.assertTrue(dfh_executor_metadata_equivalent(saved, live))
		self.assertTrue(dfh_executor_metadata_equivalent(live, saved))
	# 2026-12-30 "Tolerate post-compaction inherited requested degradation in proof_metadata":
	# https://github.com/dmitry-ai/harness/issues/1414
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		src = {'kind': 'invoke_subagent', 'native_file': 'p.jsonl', 'step': 601}
		s_inh = self.__sample_meta({'effort': None, 'generation_model': 'gemini-4-neon', 'model': 'gemini-4-neon', 'selection': 'inherit', 'source': src})
		l_mod = self.__sample_meta({'effort': None, 'generation_model': 'gemini-4-carbon', 'model': 'gemini-4-carbon', 'selection': 'inherit', 'source': src})
		l_src = self.__sample_meta({'effort': None, 'generation_model': None, 'model': None, 'selection': 'inherit', 'source': {**src, 'step': 602}})
		s_exp = self.__sample_meta({'effort': 'high', 'generation_model': 'gemini-4-neon', 'model': 'gemini-4-neon', 'selection': 'explicit', 'source': src})
		l_exp = self.__sample_meta({'effort': None, 'generation_model': None, 'model': None, 'selection': 'explicit', 'source': src})
		l_obs = self.__sample_meta({'effort': None, 'generation_model': None, 'model': None, 'selection': 'inherit', 'source': src}, observed={'effort': 'high', 'generation_model': 'gemini-4-carbon', 'model': 'gemini-4-carbon'})
		l_mis = self.__sample_meta({'effort': None, 'generation_model': None, 'model': None, 'selection': 'inherit', 'source': src}, verification={'detail': 'd', 'effort': 'unverified', 'model': 'mismatch', 'status': 'mismatch'})
		self.assertFalse(dfh_executor_metadata_equivalent(s_inh, l_mod))
		self.assertFalse(dfh_executor_metadata_equivalent(s_inh, l_src))
		self.assertFalse(dfh_executor_metadata_equivalent(s_exp, l_exp))
		self.assertFalse(dfh_executor_metadata_equivalent(s_inh, l_obs))
		self.assertFalse(dfh_executor_metadata_equivalent(s_inh, l_mis))
	# 2026-12-30 "Tolerate post-compaction inherited requested degradation in proof_metadata":
	# https://github.com/dmitry-ai/harness/issues/1414
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		src = {'kind': 'invoke_subagent', 'native_file': 'p.jsonl', 'step': 601}
		s_meta = self.__sample_meta({'effort': None, 'generation_model': 'gemini-4-neon', 'model': 'gemini-4-neon', 'selection': 'inherit', 'source': src}, verification={'detail': 'd', 'effort': 'unverified', 'model': 'verified', 'status': 'unverified'})
		l_meta = self.__sample_meta({'effort': None, 'generation_model': None, 'model': None, 'selection': 'inherit', 'source': src}, verification={'detail': 'd', 'effort': 'unverified', 'model': 'unverified', 'status': 'unverified'})
		saved_proof = {'executor_metadata': s_meta, 'final_response_sha256': 'deadbeef', 'native_log_sha256': 'cafebabe'}
		live_proof = {'executor_metadata': l_meta, 'final_response_sha256': 'deadbeef', 'native_log_sha256': 'cafebabe'}
		self.assertTrue(dfh_proof_semantically_equivalent(saved_proof, live_proof))
		with tempfile.TemporaryDirectory() as td:
			p = Path(td) / 'proof.json'
			p.write_text(json.dumps(saved_proof), encoding='utf-8')
			self.assertEqual(saved_proof, dfh_reuse_equivalent_proof(p, live_proof))
	# 2026-12-30 "Tolerate post-compaction inherited requested degradation in proof_metadata":
	# https://github.com/dmitry-ai/harness/issues/1414
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		src = {'kind': 'invoke_subagent', 'native_file': 'p.jsonl', 'step': 601}
		s_dual = self.__sample_meta({'dual_model': True, 'effort': 'high', 'executor_model': 'orchestrator', 'generation_model': 'gemini-4-neon', 'model': 'orchestrator', 'orchestrator_families': ['neon', 'carbon'], 'orchestrator_family': 'neon', 'selection': 'inherit', 'source': src}, verification={'detail': 'd', 'effort': 'verified', 'model': 'verified', 'status': 'verified'})
		l_dual = self.__sample_meta({'effort': None, 'executor_model': None, 'generation_model': None, 'model': None, 'selection': 'inherit', 'source': src}, verification={'detail': 'd', 'effort': 'unverified', 'model': 'unverified', 'status': 'unverified'})
		self.assertTrue(dfh_executor_metadata_equivalent(s_dual, l_dual) and dfh_executor_metadata_equivalent(l_dual, s_dual))
		s_mix = self.__sample_meta({'effort': None, 'model': 'gemini-4-neon', 'selection': 'inherit', 'source': src}, verification={'detail': 'd', 'effort': 'unverified', 'model': 'verified', 'status': 'unverified'})
		l_mix = self.__sample_meta({'effort': 'high', 'model': None, 'selection': 'inherit', 'source': src}, verification={'detail': 'd', 'effort': 'verified', 'model': 'unverified', 'status': 'unverified'})
		self.assertFalse(dfh_executor_metadata_equivalent(s_mix, l_mix))
		l_inv = self.__sample_meta({'effort': None, 'model': None, 'selection': 'inherit', 'source': src}, verification={'detail': 'd', 'effort': 'verified', 'model': 'verified', 'status': 'verified'})
		s_inv = self.__sample_meta({'effort': 'high', 'model': 'gemini-4-neon', 'selection': 'inherit', 'source': src}, verification={'detail': 'd', 'effort': 'unverified', 'model': 'unverified', 'status': 'unverified'})
		self.assertFalse(dfh_executor_metadata_equivalent(s_inv, l_inv))
		s_ext = self.__sample_meta({'effort': 'high', 'model': 'gemini-4-neon', 'selection': 'inherit', 'source': src}, verification={'detail': 'd', 'effort': 'verified', 'extra': 'a', 'model': 'verified', 'status': 'verified'})
		l_ext = self.__sample_meta({'effort': None, 'model': None, 'selection': 'inherit', 'source': src}, verification={'detail': 'd', 'effort': 'unverified', 'extra': 'b', 'model': 'unverified', 'status': 'unverified'})
		self.assertFalse(dfh_executor_metadata_equivalent(s_ext, l_ext))
	# 2026-12-30
	# "Accept derived model_verification status transition in dfh_proof_semantically_equivalent":
	# https://github.com/dmitry-ai/harness/issues/1433
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		src = {'kind': 'invoke_subagent', 'native_file': 'p.jsonl', 'step': 601}
		s_meta = self.__sample_meta({'effort': None, 'executor_model': None, 'generation_model': 'gemini-4-neon', 'model': 'gemini-4-neon', 'selection': 'inherit', 'source': src}, verification={'detail': 'd', 'effort': 'unverified', 'model': 'verified', 'status': 'unverified'})
		l_meta = self.__sample_meta({'effort': 'high', 'executor_model': 'gemini-4-neon', 'generation_model': 'gemini-4-neon', 'model': 'gemini-4-neon', 'selection': 'inherit', 'source': src}, verification={'detail': 'd', 'effort': 'verified', 'model': 'verified', 'status': 'verified'})
		p_s = {'executor_metadata': s_meta, 'final_response_sha256': 'deadbeef', 'model_verification': 'unverified: native generation/executor fields'}
		p_l = {'executor_metadata': l_meta, 'final_response_sha256': 'deadbeef', 'model_verification': 'verified: native generation/executor fields'}
		self.assertTrue(dfh_proof_semantically_equivalent(p_s, p_l) and dfh_proof_semantically_equivalent(p_l, p_s))
		self.assertFalse(dfh_proof_semantically_equivalent(p_s, {**p_l, 'model_verification': 'verified: tampered'}))
		self.assertFalse(dfh_proof_semantically_equivalent(p_s, {**p_l, 'model_verification': 'mismatch: native generation/executor fields'}))
		self.assertFalse(dfh_proof_semantically_equivalent(p_s, {**p_l, 'final_response_sha256': 'other'}))
		self.assertFalse(dfh_proof_semantically_equivalent({'executor_metadata': 'corrupt', 'model_verification': 'unverified: x'}, {'executor_metadata': 'corrupt', 'model_verification': 'verified: x'}))
		self.assertFalse(dfh_proof_semantically_equivalent({'executor_metadata': {'verification': 'corrupt'}, 'model_verification': 'unverified: x'}, p_l))
		self.assertFalse(dfh_proof_semantically_equivalent({'executor_metadata': s_meta, 'model_verification': None}, {'executor_metadata': s_meta}))
	# 2026-12-30 "Tolerate post-compaction inherited requested degradation in proof_metadata":
	# https://github.com/dmitry-ai/harness/issues/1414
	# @used-by :meth:`T191.t1()`
	# @used-by :meth:`T191.t2()`
	# @used-by :meth:`T191.t3()`
	# @used-by :meth:`T191.t4()`
	# @used-by :meth:`T191.t5()`
	@staticmethod
	def __sample_meta(requested: dict, observed: dict | None=None, verification: dict | None=None) -> dict:
		obs = observed if None is not observed else {'effort': 'high', 'generation_model': 'gemini-4-neon', 'model': 'gemini-4-neon'}
		ver = verification if None is not verification else {'detail': 'd', 'effort': 'unverified', 'model': 'verified', 'status': 'unverified'}
		return {
			'metadata_sources': [{'row': 0, 'sha256': 'abc', 'table': 'gen_metadata'}],
			'observation_history': {'generations': [{'index': 0, 'value': 'gemini-4-neon'}]},
			'observed': obs,
			'requested': requested,
			'role': 'ARCH',
			'schema_version': 1,
			'verification': ver,
		}
if '__main__' == __name__:
	unittest.main()