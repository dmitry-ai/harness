# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Core.lib.sha256 import df_sha256
from Df.Harness.Gate.ReviewPromptPreToolGate import ReviewPromptPreToolGate
from Df.Harness.Gate.ReviewerIsolationPreToolGate import ReviewerIsolationPreToolGate
from Df.Harness.Review.Classifier import Classifier
from Df.Harness.Review.NativeProofVerifier import NativeProofVerifier
from Df.Harness.Review.PackageEnvelopeReader import PackageEnvelopeReader
from Df.Harness.Review.PackageReader import PackageReader
from Df.Harness.Review.ReportValidator import SCOPES
from Df.Harness.Review.ReviewAuthorizer import ReviewAuthorizer
from Df.Harness.Review.VerdictPreparer import VerdictPreparer
from Df.Harness.Review.VerdictRecorder import VerdictRecorder
from Df.Harness.Workflow.HashCollector import HashCollector
from Df.Harness.Workflow.QuestionRegistry import QuestionRegistry
from Df.Harness.Workflow import StateUpdater as _su
from agent_tools import metrics as _m
from agent_tools.gates import review_prompt as _rp
import importlib
import json
import tempfile
import unittest
_WARM = importlib.import_module('Df.Harness.Workflow.HealthAuditor')
# 2026-12-30 "Enforce single-falsifier scoped tracking in Review verifier":
# https://github.com/dmitry-ai/harness/issues/1317
class T164(unittest.TestCase):
	# 2026-12-30 "Enforce single-falsifier scoped tracking in Review verifier":
	# https://github.com/dmitry-ai/harness/issues/1317
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			pkg_rel, state = T164._seed_pkg_and_prior(root)
			with patch.object(HashCollector, 'collect', return_value={}), patch.object(Classifier, 'classify', return_value={'risk': 'routine'}):
				with self.assertRaises(ValueError) as ctx:
					PackageReader(root, pkg_rel, state=state, analysis_fn=lambda _r: {'claims': []}).read_package()
			self.assertNotIn('two independent A.A', str(ctx.exception))
			self.assertIn('independent A.A falsifier', str(ctx.exception))
	# 2026-12-30 "Enforce single-falsifier scoped tracking in Review verifier":
	# https://github.com/dmitry-ai/harness/issues/1317
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			state = {'job_id': 'j1', 'questions': {}, 'requests': [], 'reviews': [], 'stages': {}}
			with patch.object(QuestionRegistry, 'current', return_value=True):
				with self.assertRaises(ValueError) as ctx:
					ReviewAuthorizer(root, state, analysis_fn=lambda _r: {}, check_project_fn=lambda _r, **_k: {'valid': True}).authorize()
			self.assertNotIn('two independent reviewers', str(ctx.exception))
			self.assertIn('independent adversarial falsifier', str(ctx.exception))
	# 2026-12-30 "Enforce single-falsifier scoped tracking in Review verifier":
	# https://github.com/dmitry-ai/harness/issues/1317
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, reqs = (Path(td).resolve(), [{'id': 'q1', 'text': 'Audit'}])
			pkg = {'evidence_inputs': {}, 'kb_inputs': {}, 'operation': 'op-42', 'requests': reqs, 'response': {'sha256': 'r-sha'}, 'risk': 'significant', 'subject_sha256': 's-sha'}
			prep = {'authored_rel': 'a.txt', 'data': {'result': 'approved', 'review_mode': 'falsifier'}, 'independent': True, 'native': {'model_verification': 'verified'}, 'package': pkg, 'package_path': 'p.json', 'package_sha': 'p-sha', 'proof_paths': [], 'report_rel': 'r.json', 'review_id': 'rev-1', 'root': root}
			captured: dict = {'reviews': []}
			fake_su = lambda _r, _m, fn: SimpleNamespace(update=lambda: (fn(captured) or captured))
			with patch.object(VerdictPreparer, 'prepare', return_value=prep), patch.object(HashCollector, 'collect', return_value={}), patch.object(HashCollector, 'utc_now', return_value='2026-12-30T00:00:00Z'), patch.object(_su, 'StateUpdater', side_effect=fake_su):
				VerdictRecorder(root, 'r.json', parent_id='p1', reviewer_id='rev-1', package_reader=lambda *_a, **_k: pkg).record()
			self.assertEqual('op-42', captured['reviews'][0].get('operation'))
			self.assertEqual(reqs, captured['reviews'][0].get('requests'))
	# 2026-12-30 "Accept fenced canonical JSON equivalence in NativeProofVerifier":
	# https://github.com/dmitry-ai/harness/issues/1335
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'n.json').write_text(json.dumps({'ok': True}), encoding='utf-8')
			(root / 'a.json').write_text('{"result": "approved", "summary": "ok"}', encoding='utf-8')
			fenced = '```json\n{"summary":"ok","result":"approved"}\n```'
			tampered = '```json\n{"summary":"changed","result":"approved"}\n```'
			entry = {'authored_response': 'a.json', 'native_evidence': 'n.json', 'package': 'p-inputs.json'}
			with patch.object(_m, 'verify_native_proof', return_value={'final_response': fenced, 'final_response_sha256': df_sha256(fenced.encode('utf-8'))}):
				obs = NativeProofVerifier(root, entry).verify()
			self.assertEqual(fenced, obs['final_response'])
			with patch.object(_m, 'verify_native_proof', return_value={'final_response': tampered, 'final_response_sha256': df_sha256(tampered.encode('utf-8'))}):
				with self.assertRaises(ValueError):
					NativeProofVerifier(root, entry).verify()
			with patch.object(_m, 'verify_native_proof', return_value={'final_response': fenced, 'final_response_sha256': '0' * 64}):
				with self.assertRaises(ValueError):
					NativeProofVerifier(root, entry).verify()
	# 2026-12-30
	# "Enforce upwork-aa cross-platform read-only isolation in ReviewerIsolationPreToolGate":
	# https://github.com/dmitry-ai/harness/issues/1340
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			daily = Path(td).resolve() / 'daily'
			proj_a, proj_b = (daily / 'proj_a', daily / 'proj_b')
			tdir = proj_a / 'ꘖ/data/turns'
			tdir.mkdir(parents=True)
			(proj_b / 'ꘖ').mkdir(parents=True)
			(proj_a / 'ok.md').write_text('ok', encoding='utf-8')
			(proj_b / 'secret.md').write_text('sib', encoding='utf-8')
			cid = 'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee'
			(tdir / f'{cid}-active-context.json').write_text(json.dumps({'agent': 'upwork-aa', 'canon_root': str(proj_a), 'conversation_id': cid, 'role': 'child'}), encoding='utf-8')
			gate, pay = (ReviewerIsolationPreToolGate(), {'conversationId': cid, 'cwd': str(proj_a)})
			self.assertTrue(all((None is not gate.check(t, {}, pay) for t in ('apply_patch', 'edit', 'patch', 'write'))))
			self.assertTrue(all((None is not gate.check(t, {'command': 'echo hi > out.txt'}, pay) for t in ('bash', 'exec_command', 'shell_command'))))
			self.assertIsNotNone(gate.check('read', {'filePath': str(proj_b / 'secret.md')}, pay))
			self.assertIsNotNone(gate.check('view_file', {'file_path': str(proj_b / 'secret.md')}, pay))
			self.assertIsNone(gate.check('read', {'filePath': str(proj_a / 'ok.md')}, pay))
	# 2026-12-30 "Route upwork-aa prompt checks and retire af-worker in ReviewPromptPreToolGate":
	# https://github.com/dmitry-ai/harness/issues/1341
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		self.assertEqual('upwork', ReviewPromptPreToolGate.classify_review_kind({'Prompt': 'Audit package', 'TypeName': 'upwork-aa'}))
		biased = 'Verify and return {"result": "approved"}.'
		neutral = 'Load the frozen package via harness.py review-input and return one authored JSON report.'
		self.assertIsNotNone(_rp.check('invoke_subagent', {'Prompt': biased, 'TypeName': 'upwork-aa'}))
		self.assertIsNotNone(_rp.check('subagent', {'prompt': biased, 'subagent_type': 'upwork-aa'}))
		self.assertIsNone(_rp.check('invoke_subagent', {'Prompt': neutral, 'TypeName': 'upwork-aa'}))
		self.assertIsNone(_rp.check('subagent', {'prompt': neutral, 'subagent_type': 'upwork-aa'}))
		with patch.object(ReviewPromptPreToolGate, 'check', return_value=None) as m_chk:
			_rp.check('invoke_subagent', {'Prompt': 'hello', 'TypeName': 'af-worker'})
		self.assertEqual(1, m_chk.call_count)
	# 2026-12-30 "Enforce single-falsifier scoped tracking in Review verifier":
	# https://github.com/dmitry-ai/harness/issues/1317
	# @used-by :meth:`T164.t1()`
	@staticmethod
	def _seed_pkg_and_prior(root: Path) -> tuple[str, dict]:
		rev_dir = root / 'ꘖ/KB/Evidence/Reviews'
		(rev_dir / 'Candidates').mkdir(parents=True, exist_ok=True)
		cand_b = b'Clean answer.'
		cand_sha = df_sha256(cand_b)
		cand_rel = f'ꘖ/KB/Evidence/Reviews/Candidates/{cand_sha}.txt'
		(root / cand_rel).write_bytes(cand_b)
		reqs = [{'id': 'q1', 'text': 'Audit'}]
		data = {'claims': [], 'evidence_inputs': {}, 'job_id': 'j1', 'kb_inputs': {}, 'operation': 'op-1', 'parent_id': 'p1', 'project_root': str(root), 'request_scope': 'full', 'requests': reqs, 'response': {'bytes': len(cand_b), 'file': cand_rel, 'sha256': cand_sha}, 'risk': 'routine', 'risk_basis': 'ok', 'schema_version': 2, 'scope': list(SCOPES), 'task_flags': []}
		data['subject_sha256'] = PackageEnvelopeReader.subject_digest(data)
		pkg_b = json.dumps(data, ensure_ascii=False, sort_keys=True).encode('utf-8')
		pkg_rel = f'ꘖ/KB/Evidence/Reviews/{df_sha256(pkg_b)}-inputs.json'
		(root / pkg_rel).write_bytes(pkg_b)
		rep_rel = 'ꘖ/KB/Evidence/Reviews/r1.json'
		(root / rep_rel).write_text(json.dumps({'findings': [{'id': 'F1', 'severity': 'significant', 'status': 'open'}]}), encoding='utf-8')
		prior = {'id': 'v1', 'operation': 'op-1', 'proof': {}, 'report': rep_rel, 'requests': reqs, 'result': 'needs_changes', 'reviewer_id': 'rev-1', 'schema_version': 2, 'subject_sha256': 'old-subj'}
		return (pkg_rel, {'job_id': 'j1', 'requests': reqs, 'reviews': [prior], 'stages': {}})
if '__main__' == __name__:
	unittest.main()