# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Review.Classifier import Classifier
from Df.Harness.Review.PackagePreparer import PackagePreparer
from Df.Harness.Workflow.KbAuditor import KbAuditor
from Df.Harness.Workflow.StateLoader import StateLoader
from agent_tools import links as _links, source_grounding as _sg
import json
import tempfile
import unittest
_ = KbAuditor.doc4_sentence_issues('')
# 2026-12-30
# "Enforce Tier-0 link preflight and scoped findings in PackagePreparer":
# https://github.com/dmitry-ai/harness/issues/1315
class T162(unittest.TestCase):
	# 2026-12-30
	# "Enforce Tier-0 link preflight and scoped findings in PackagePreparer":
	# https://github.com/dmitry-ai/harness/issues/1315
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, state = T162._seed_workspace(Path(td).resolve(), reviews=[])
			bad_resp = '# 1. Summary\nSee [guide](docs/my%20file.md).  \n'
			spec = {'basis': 'ok', 'claims': [], 'request_scope': 'full', 'risk': 'routine', 'task_flags': []}
			cls_ok = {'claims': [], 'request_scope': 'full', 'risk': 'routine', 'risk_basis': 'ok', 'task_flags': []}
			with patch.object(StateLoader, 'load', return_value=state), patch.object(_sg, 'sync_fact_ledger'), patch.object(_sg, 'local_source_grounding_issues', return_value=[]), patch.object(Classifier, 'classify', return_value=cls_ok):
				with self.assertRaises(ValueError) as ctx:
					PackagePreparer(root, 'p1', spec, bad_resp, analysis_fn=lambda _r: {'red_flags': []}).prepare()
			self.assertIn('LINK-5', str(ctx.exception))
			self.assertFalse(list((root / 'ꘖ/KB/Evidence/Reviews').glob('*-inputs.json')))
	# 2026-12-30
	# "Enforce Tier-0 link preflight and scoped findings in PackagePreparer":
	# https://github.com/dmitry-ai/harness/issues/1315
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			rep_p = root / 'ꘖ/KB/Evidence/Reviews/r1.json'
			rep_p.parent.mkdir(parents=True, exist_ok=True)
			rep_p.write_text(json.dumps({'findings': [{'id': 'F1', 'severity': 'significant', 'status': 'open'}]}), encoding='utf-8')
			reqs = [{'id': 'q1', 'text': 'Audit site'}]
			prior = {'id': 'v1', 'proof': {}, 'report': 'ꘖ/KB/Evidence/Reviews/r1.json', 'requests': reqs, 'result': 'needs_changes', 'reviewer_id': 'rev-1', 'schema_version': 2, 'subject_sha256': 'old-draft-sha'}
			_, state_clean = T162._seed_workspace(root, reviews=[])
			_, state_sig = T162._seed_workspace(root, reviews=[prior])
			ok_resp = '# 1. Summary\nAll checks passed.  \n'
			spec = {'basis': 'Unchanged', 'claims': [], 'request_scope': 'full', 'risk': 'routine', 'task_flags': []}
			cls_ok = {'claims': [], 'request_scope': 'full', 'risk': 'routine', 'risk_basis': 'Unchanged', 'task_flags': []}
			with patch.object(StateLoader, 'load', return_value=state_clean), patch.object(_sg, 'sync_fact_ledger'), patch.object(_sg, 'local_source_grounding_issues', return_value=[]), patch.object(Classifier, 'classify', return_value=cls_ok):
				pkg = PackagePreparer(root, 'p1', spec, ok_resp, analysis_fn=lambda _r: {'red_flags': []}).prepare()
			self.assertTrue(pkg.get('tier0_preflight', {}).get('links_checked'))
			with patch.object(StateLoader, 'load', return_value=state_sig), patch.object(_sg, 'sync_fact_ledger'), patch.object(_sg, 'local_source_grounding_issues', return_value=[]), patch.object(Classifier, 'classify', return_value=cls_ok), self.assertRaises(ValueError):
				PackagePreparer(root, 'p1', spec, ok_resp, analysis_fn=lambda _r: {'red_flags': []}).prepare()
	# 2026-12-30
	# "Enforce Tier-0 link preflight and scoped findings in PackagePreparer":
	# https://github.com/dmitry-ai/harness/issues/1315
	# @used-by :meth:`T162.t1()`
	# @used-by :meth:`T162.t2()`
	@staticmethod
	def _seed_workspace(root: Path, *, reviews: list[dict]) -> tuple[Path, dict]:
		_ = (KbAuditor, _links)
		(root / 'ꘖ/KB/Evidence/Reviews').mkdir(parents=True, exist_ok=True)
		return (root, {'job_id': 'job-1', 'requests': [{'id': 'q1', 'text': 'Audit site'}], 'reviews': reviews})
if '__main__' == __name__:
	unittest.main()