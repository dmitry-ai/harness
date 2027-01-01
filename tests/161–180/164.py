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
from Df.Harness.Text.ApprovalIntegrityChecker import ApprovalIntegrityChecker
from Df.Harness.Text.ReviewAuthorizer import ReviewAuthorizer as TextReviewAuthorizer
from Df.Harness.Text.ReviewPackageReader import ReviewPackageReader
from Df.Harness.Text.ReviewPreparer import ReviewPreparer
from Df.Harness.Text.ReviewRecorder import ReviewRecorder
from Df.Harness.Text.Workspace import Workspace
from Df.Harness.Workflow.HashCollector import HashCollector
from Df.Harness.Workflow.QuestionRegistry import QuestionRegistry
from Df.Harness.Workflow import StateUpdater as _su
from Df.Harness.lib import text_review as _tr
from Df.Harness.lib.request_binding import dfh_text_project_id
from agent_tools import metrics as _m
from agent_tools.gates import review_prompt as _rp
# 2026-12-31
# "Reuse class-scoped TemporaryDirectory in T164 to eliminate per-test duration spikes":
# https://github.com/dmitry-ai/harness/issues/1488
import atexit
import importlib
import json
import tempfile
import unittest
# 2027-01-01 "Warm dfh_markdown_it_parser at module level in T164":
# https://github.com/dmitry-ai/harness/issues/1627
_WARM = (importlib.import_module('Df.Harness.Workflow.HealthAuditor'), importlib.import_module('Df.Harness.lib.markdown').dfh_markdown_it_parser(), importlib.import_module('Df.Harness.lib.request_binding'), importlib.import_module('agent_tools.links'))
# 2026-12-30 "Enforce single-falsifier scoped tracking in Review verifier":
# https://github.com/dmitry-ai/harness/issues/1317
class T164(unittest.TestCase):
	# 2026-12-31
	# "Reuse class-scoped TemporaryDirectory in T164 to eliminate per-test duration spikes":
	# https://github.com/dmitry-ai/harness/issues/1488
	_TMP: Path | None = None
	# 2026-12-30 "Enforce single-falsifier scoped tracking in Review verifier":
	# https://github.com/dmitry-ai/harness/issues/1317
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		# 2026-12-31
		# "Reuse class-scoped TemporaryDirectory in T164 to eliminate per-test duration spikes":
		# https://github.com/dmitry-ai/harness/issues/1488
		root = self._tmp_root('t1')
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
		# 2026-12-31
		# "Reuse class-scoped TemporaryDirectory in T164 to eliminate per-test duration spikes":
		# https://github.com/dmitry-ai/harness/issues/1488
		root = self._tmp_root('t2')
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
		# 2026-12-31
		# "Reuse class-scoped TemporaryDirectory in T164 to eliminate per-test duration spikes":
		# https://github.com/dmitry-ai/harness/issues/1488
		root, reqs = (self._tmp_root('t3'), [{'id': 'q1', 'text': 'Audit'}])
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
		# 2026-12-31
		# "Reuse class-scoped TemporaryDirectory in T164 to eliminate per-test duration spikes":
		# https://github.com/dmitry-ai/harness/issues/1488
		root = self._tmp_root('t4')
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
		# 2026-12-31
		# "Reuse class-scoped TemporaryDirectory in T164 to eliminate per-test duration spikes":
		# https://github.com/dmitry-ai/harness/issues/1488
		daily = self._tmp_root('t5') / 'daily'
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
	# 2026-12-30
	# "Enforce single-falsifier review and Tier-0 pre-flight in Text review modules":
	# https://github.com/dmitry-ai/harness/issues/1343
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		# 2026-12-31
		# "Reuse class-scoped TemporaryDirectory in T164 to eliminate per-test duration spikes":
		# https://github.com/dmitry-ai/harness/issues/1488
		root, op, checked = T164._seed_text_env(self._tmp_root('t7'), with_prior=True)
		with patch.object(Workspace, 'refresh_check', return_value=(checked, '[bad](https://example.com/a%20b)')), patch.object(Workspace, 'operation', return_value=(op, {})):
			with self.assertRaises(ValueError) as ctx_bad:
				ReviewPreparer(root, 'chk-1', 'p1').prepare()
		self.assertIn('%20', str(ctx_bad.exception))
		with patch.object(Workspace, 'refresh_check', return_value=(checked, '[ok](https://example.com/clean)')), patch.object(Workspace, 'operation', return_value=(op, {})):
			res = ReviewPreparer(root, 'chk-1', 'p1').prepare()
		self.assertEqual(1, res['required_independent_reviewers'])
		self.assertEqual('significant', res['risk'])
		self.assertEqual({'links_checked': True}, res.get('tier0_preflight'))
		self.assertIn('falsifier', _tr.dfh_text_report_contract()['instruction'].lower())
	# 2026-12-30
	# "Enforce single-falsifier review and Tier-0 pre-flight in Text review modules":
	# https://github.com/dmitry-ai/harness/issues/1343
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		# 2026-12-31
		# "Reuse class-scoped TemporaryDirectory in T164 to eliminate per-test duration spikes":
		# https://github.com/dmitry-ai/harness/issues/1488
		root, op, checked = T164._seed_text_env(self._tmp_root('t8'), with_prior=True)
		with patch.object(Workspace, 'refresh_check', return_value=(checked, 'Clean.')), patch.object(Workspace, 'operation', return_value=(op, {})):
			pkg = ReviewPreparer(root, 'chk-1', 'p1').prepare()
			with self.assertRaises(ValueError) as ctx_a:
				TextReviewAuthorizer(root, 'chk-1').authorize()
		self.assertNotIn('need two reviewers', str(ctx_a.exception))
		self.assertIn('falsifier', str(ctx_a.exception))
		prep = {'authored_rel': 'a.txt', 'candidate': 'Clean.', 'data': {'result': 'approved', 'review_mode': 'falsifier'}, 'independent': True, 'native': {'model_verification': 'verified'}, 'package': pkg, 'package_path': pkg['package'], 'package_sha': pkg['package_sha256'], 'proof_paths': [], 'report_rel': 'r.json', 'review_id': 'rev-2'}
		with patch('Df.Harness.Text.ReviewRecorder.prepare_verdict_record', return_value=prep), patch('Df.Harness.Text.ReviewRecorder.resolve_addressed_reviews', return_value=([], [])):
			rec = ReviewRecorder(root, 'r.json', parent_id='p1', reviewer_id='rev-2', native_evidence='n.json').record()
		self.assertEqual((op['id'], op['requests']), (rec.get('operation'), rec.get('requests')))
	# 2026-12-30
	# "Enforce single-falsifier review and Tier-0 pre-flight in Text review modules":
	# https://github.com/dmitry-ai/harness/issues/1343
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		# 2026-12-31
		# "Reuse class-scoped TemporaryDirectory in T164 to eliminate per-test duration spikes":
		# https://github.com/dmitry-ai/harness/issues/1488
		root, op, checked = T164._seed_text_env(self._tmp_root('t9'), with_prior=False)
		with patch.object(Workspace, 'refresh_check', return_value=(checked, 'Clean.')), patch.object(Workspace, 'operation', return_value=(op, {})):
			pkg = ReviewPreparer(root, 'chk-1', 'p1', {'risk': 'significant'}).prepare()
			pkg_r = ReviewPreparer(root, 'chk-1', 'p1').prepare()
		T164._seed_text_approval(root, pkg, ('rev-1', 'rev-2'))
		ap1 = {'package': pkg['package'], 'package_sha256': pkg['package_sha256'], 'review_ids': ['id-rev-1'], 'risk': 'significant', 'subject_sha256': pkg['subject_sha256']}
		ap2 = {**ap1, 'review_ids': ['id-rev-1', 'id-rev-2']}
		self.assertEqual(1, len(ApprovalIntegrityChecker(root, ap1, require_live_proof=False).check()['reviews']))
		self.assertEqual(2, len(ApprovalIntegrityChecker(root, ap2, require_live_proof=False).check()['reviews']))
		with self.assertRaises(ValueError):
			ApprovalIntegrityChecker(root, {**ap1, 'review_ids': []}, require_live_proof=False).check()
		T164._write_prior_finding(root, op)
		with patch.object(Workspace, 'refresh_check', return_value=(checked, 'Clean.')), patch.object(Workspace, 'operation', return_value=(op, {})):
			with self.assertRaises(ValueError) as ctx_r:
				ReviewPackageReader(root, pkg_r['package']).read()
		self.assertIn('falsifier', str(ctx_r.exception))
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
	# 2026-12-30
	# "Enforce single-falsifier review and Tier-0 pre-flight in Text review modules":
	# https://github.com/dmitry-ai/harness/issues/1343
	# @used-by :meth:`T164.t9()`
	@staticmethod
	def _seed_text_approval(root: Path, pkg: dict, rev_ids: tuple[str, ...]) -> None:
		entries = []
		for rid in rev_ids:
			rep = root / f'ꘖ/data/texts/reviews/rep-{rid}.json'
			rep.parent.mkdir(parents=True, exist_ok=True)
			rep.write_text(json.dumps({'package': pkg['package'], 'result': 'approved'}), encoding='utf-8')
			entries.append({'authored_response': '', 'id': f'id-{rid}', 'independent': True, 'native_evidence': '', 'operation': pkg['operation'], 'package': pkg['package'], 'package_sha256': pkg['package_sha256'], 'proof': {}, 'report': rep.relative_to(root).as_posix(), 'requests': pkg['requests'], 'result': 'approved', 'reviewer_id': rid, 'role': 'AA', 'schema_version': 2, 'subject_sha256': pkg['subject_sha256']})
		(root / 'ꘖ/data/texts/reviews.json').write_text(json.dumps({'reviews': entries, 'schema_version': 1}), encoding='utf-8')
	# 2026-12-30
	# "Enforce single-falsifier review and Tier-0 pre-flight in Text review modules":
	# https://github.com/dmitry-ai/harness/issues/1343
	# @used-by :meth:`T164.t7()`
	# @used-by :meth:`T164.t8()`
	# @used-by :meth:`T164.t9()`
	@staticmethod
	def _seed_text_env(root: Path, *, with_prior: bool) -> tuple[Path, dict, dict]:
		tdir = root / 'ꘖ/data/texts'
		base = tdir / 'operations/op-1/base.bin'
		cand = tdir / 'cand.md'
		base.parent.mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/data/text-project.json').write_text(json.dumps({'id': dfh_text_project_id(root), 'kind': 'client_text_workspace', 'project_root': root.as_posix(), 'schema_version': 1}), encoding='utf-8')
		base.write_bytes(b'Base.')
		cand.write_bytes(b'Clean.')
		op = {'goal': 'Edit', 'id': 'op-1', 'requests': [{'id': 'r1', 'text': 'Fix'}], 'target': 'draft.md'}
		checked = {'candidate': cand.relative_to(root).as_posix(), 'candidate_sha256': df_sha256(b'Clean.'), 'claim_versions': {}, 'claims': [], 'coverage': 'semantic', 'diff': 'diff', 'inputs': {}, 'manifest': {}, 'operation': 'op-1', 'source_checks': []}
		if with_prior:
			T164._write_prior_finding(root, op)
		return (root, op, checked)
	# 2026-12-31
	# "Reuse class-scoped TemporaryDirectory in T164 to eliminate per-test duration spikes":
	# https://github.com/dmitry-ai/harness/issues/1488
	# @used-by :meth:`T164.t1()`
	# @used-by :meth:`T164.t2()`
	# @used-by :meth:`T164.t3()`
	# @used-by :meth:`T164.t4()`
	# @used-by :meth:`T164.t5()`
	# @used-by :meth:`T164.t7()`
	# @used-by :meth:`T164.t8()`
	# @used-by :meth:`T164.t9()`
	@classmethod
	def _tmp_root(cls, name: str) -> Path:
		if None is cls._TMP:
			td = tempfile.TemporaryDirectory()
			atexit.register(td.cleanup)
			cls._TMP = Path(td.name).resolve()
		r = cls._TMP / name
		r.mkdir(parents=True, exist_ok=True)
		return r
	# 2026-12-30
	# "Enforce single-falsifier review and Tier-0 pre-flight in Text review modules":
	# https://github.com/dmitry-ai/harness/issues/1343
	# @used-by :meth:`T164._seed_text_env()`
	# @used-by :meth:`T164.t9()`
	@staticmethod
	def _write_prior_finding(root: Path, op: dict) -> None:
		rep = root / 'ꘖ/data/texts/reviews/prior.json'
		rep.parent.mkdir(parents=True, exist_ok=True)
		rep.write_text(json.dumps({'findings': [{'id': 'F1', 'severity': 'significant', 'status': 'open'}]}), encoding='utf-8')
		state = {'reviews': [{'id': 'p-1', 'operation': op['id'], 'proof': {}, 'report': rep.relative_to(root).as_posix(), 'requests': op['requests'], 'result': 'needs_changes', 'reviewer_id': 'rev-0', 'schema_version': 2, 'subject_sha256': 'other-subj'}], 'schema_version': 1}
		(root / 'ꘖ/data/texts/reviews.json').write_text(json.dumps(state), encoding='utf-8')
if '__main__' == __name__:
	unittest.main()