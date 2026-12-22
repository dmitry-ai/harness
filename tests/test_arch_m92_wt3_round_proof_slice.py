# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Implement round-sliced review proofs and expected_package_sha256 binding": https://github.com/dmitry-ai/harness/issues/817
from __future__ import annotations
from pathlib import Path
from typing import override
from unittest.mock import patch
import hashlib
import json
import os
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from Df.Harness.Arch.ReviewStore import ReviewStore
from Df.Harness.Meta.MetricsSummarizer import MetricsSummarizer
from agent_tools import metrics
from agent_tools.arch import review_store as arch_facade
from agent_tools.platforms import codex as cx_mod, opencode as oc_mod
_PAR_ID = '11111111-1111-4111-8111-111111111111'
_REV_ID = '33333333-3333-4333-8333-333333333333'
_SPEC = '- **Pattern:** Specification\n- **Category:** Behavioral\n- **Intent:** Forward round-sliced proof kwargs cleanly.\n- **Participants:** `ReviewStore`, `MetricsSummarizer`\n- **Collaboration:** ReviewStore delegates to MetricsSummarizer.\n- **Consequences:** All platforms receive package_sha256 and round_start_step.\n'
# @used-by :meth:`ArchM92Wt3RoundProofSliceTests.test_01_review_store_and_facade_forward_expected_package_sha256_and_round_start_step()`
# @used-by :meth:`ArchM92Wt3RoundProofSliceTests.test_02_native_evidence_branch_enforces_package_sha256_and_round_start_step()`
def _verdict_bytes(pkg_rel: str, pkg_sha: str, result: str='approved') -> bytes:
	obj = {'schema_version': 1, 'review_mode': 'falsifier', 'package': pkg_rel, 'package_sha256': pkg_sha, 'result': result, 'summary': 'Verified.', 'pattern_checks': [{'pattern': 'Specification', 'category': 'Behavioral', 'participants_verified': True, 'overengineering_risk': 'low', 'outcome': 'grounded', 'evidence': 'Checked.'}], 'findings': []}
	return json.dumps(obj, ensure_ascii=False).encode('utf-8')
class ArchM92Wt3RoundProofSliceTests(unittest.TestCase):
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self) -> None:
		self.tmp = tempfile.TemporaryDirectory()
		self.addCleanup(self.tmp.cleanup)
		self.proj = (Path(self.tmp.name) / 'proj').resolve()
		self.proj.mkdir(parents=True)
	# @used-by :mod:`unittest`
	def test_01_review_store_and_facade_forward_expected_package_sha256_and_round_start_step(self) -> None:
		prep = ReviewStore.prepare_package(self.proj, _PAR_ID, kind='design', spec_text=_SPEC)
		v_bytes = _verdict_bytes(prep['package'], prep['package_sha256'])
		captured: list[dict] = []
		# @used-by :meth:`ArchM92Wt3RoundProofSliceTests.test_01_review_store_and_facade_forward_expected_package_sha256_and_round_start_step()`
		def fake_native_proof(root, parent_id, reviewer_id, **kw):
			captured.append(dict(kw))
			return {'final_response_sha256': hashlib.sha256(v_bytes).hexdigest(), 'proof': 'p.json'}
		with patch.object(metrics, 'native_review_proof', side_effect=fake_native_proof):
			rec = ReviewStore(self.proj).record_review(v_bytes, parent_id=_PAR_ID, reviewer_id=_REV_ID, round_start_step=3)
			rec_fac = arch_facade.record_arch_review(self.proj, v_bytes, parent_id=_PAR_ID, reviewer_id=_REV_ID, round_start_step=5)
		self.assertEqual(('approved', 'approved'), (rec['result'], rec_fac['result']))
		self.assertEqual((prep['package_sha256'], 3), (captured[0].get('expected_package_sha256'), captured[0].get('round_start_step')))
		self.assertEqual((prep['package_sha256'], 5), (captured[1].get('expected_package_sha256'), captured[1].get('round_start_step')))
	# @used-by :mod:`unittest`
	def test_02_native_evidence_branch_enforces_package_sha256_and_round_start_step(self) -> None:
		prep = ReviewStore.prepare_package(self.proj, _PAR_ID, kind='design', spec_text=_SPEC)
		v_bytes = _verdict_bytes(prep['package'], prep['package_sha256'])
		v_sha = hashlib.sha256(v_bytes).hexdigest()
		ev_path = self.proj / 'ev.json'
		ev_path.write_text(json.dumps({'surface': 'codex-ui', 'final_response_sha256': v_sha}), encoding='utf-8')
		good_proof = {'surface': 'codex-ui', 'final_response_sha256': v_sha, 'final_step': 7, 'round_start_step': 3, 'expected_package_sha256': prep['package_sha256'], 'review_inputs': [{'package': prep['package'], 'package_sha256': prep['package_sha256']}], 'proof': 'ev.json'}
		with patch.object(metrics, 'verify_native_proof', return_value=good_proof):
			ok = ReviewStore.authenticate_report(self.proj, _PAR_ID, _REV_ID, v_bytes, Path(prep['package']).name, native_evidence=ev_path, wait_timeout=0.0, platform=None, instance=None, expected_package_sha256=prep['package_sha256'], round_start_step=3)
			self.assertEqual(v_sha, ok['final_response_sha256'])
		for mutated in ({**good_proof, 'expected_package_sha256': '0' * 64}, {**good_proof, 'review_inputs': [{'package': prep['package'], 'package_sha256': '0' * 64}]}, {**good_proof, 'round_start_step': 1}, {**good_proof, 'final_step': 3}):
			with patch.object(metrics, 'verify_native_proof', return_value=mutated), self.assertRaises(ValueError):
				ReviewStore.authenticate_report(self.proj, _PAR_ID, _REV_ID, v_bytes, Path(prep['package']).name, native_evidence=ev_path, wait_timeout=0.0, platform=None, instance=None, expected_package_sha256=prep['package_sha256'], round_start_step=3)
	# @used-by :mod:`unittest`
	def test_03_metrics_summarizer_forwards_slice_kwargs_under_upwork_platform_env(self) -> None:
		calls: list[tuple[str, dict]] = []
		# @used-by :meth:`ArchM92Wt3RoundProofSliceTests.test_03_metrics_summarizer_forwards_slice_kwargs_under_upwork_platform_env()`
		def fake_cx(root, pid, rid, **kw):
			calls.append(('codex', dict(kw)))
			return {'ok': 'codex'}
		# @used-by :meth:`ArchM92Wt3RoundProofSliceTests.test_03_metrics_summarizer_forwards_slice_kwargs_under_upwork_platform_env()`
		def fake_oc(root, pid, rid, **kw):
			calls.append(('opencode', dict(kw)))
			return {'ok': 'opencode'}
		with patch.dict(os.environ, {'UPWORK_PLATFORM': 'codex'}), patch.object(cx_mod, 'native_review_proof', side_effect=fake_cx):
			res_cx = metrics.native_review_proof(self.proj, _PAR_ID, _REV_ID, role='ARCH', round_start_step=4, expected_final_step=8, expected_package_sha256='a' * 64)
		with patch.dict(os.environ, {'UPWORK_PLATFORM': 'opencode'}), patch.object(oc_mod, 'native_review_proof', side_effect=fake_oc):
			res_oc = MetricsSummarizer.native_review_proof(self.proj, 'ses_par1', 'ses_rev1', role='ARCH', round_start_step=3, expected_final_step=7, expected_package_sha256='b' * 64)
		self.assertEqual(({'ok': 'codex'}, {'ok': 'opencode'}), (res_cx, res_oc))
		self.assertEqual((4, 8, 'a' * 64), (calls[0][1].get('round_start_step'), calls[0][1].get('expected_final_step'), calls[0][1].get('expected_package_sha256')))
		self.assertEqual((3, 7, 'b' * 64), (calls[1][1].get('round_start_step'), calls[1][1].get('expected_final_step'), calls[1][1].get('expected_package_sha256')))
if '__main__' == __name__:
	unittest.main()