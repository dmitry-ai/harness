# 2026-12-09 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-09 "Implement ReviewerPromptBuilder and verified probe_error evidence_memento hydration in PackagePreparer": https://github.com/dmitry-ai/harness/issues/643
from __future__ import annotations
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :meth:`ReviewerPromptBuilderTests.test_03_package_preparer_emits_prompt_and_input_receipt_exposes_it()`
# @used-by :meth:`ReviewerPromptBuilderTests.test_04_package_preparer_hydrates_verified_probe_error_and_blocks_forged_claims()`
# @used-by :meth:`ReviewerPromptBuilderTests.test_05_apex_probe_error_preserves_live_www_sibling_and_ignores_primary_evidence()`
def _seed_review_project(base: Path, *, probe_url: str, probe_verified: bool=True, forge_hash: bool=False) -> tuple[Path, dict, dict]:
	from Df.Harness.Research.Collector import Collector
	proj = (base / 'upwork_proj').resolve()
	for rel in ('\ua616/KB/Evidence/Reviews', '\ua616/data'):
		(proj / rel).mkdir(parents=True, exist_ok=True)
	(proj / '\ua616/project.json').write_text(json.dumps({'job_id': '~022129973205170743564'}), encoding='utf-8')
	(proj / '\ua616/data/workflow.json').write_text(json.dumps({'job_id': '~022129973205170743564', 'project_root': str(proj), 'requests': [{'id': 'req-1', 'text': 'Audit payment gateway timeout.'}], 'reviews': [], 'schema_version': 1}), encoding='utf-8')
	# @used-by :func:`_seed_review_project()`
	def _timeout(*_a):
		raise TimeoutError('connect timed out')
	obs = Collector(proj, probe_url, fetcher=_timeout).collect()
	obs_path = proj / '\ua616/KB' / obs['observation']
	obs_sha = '0' * 64 if forge_hash else hashlib.sha256(obs_path.read_bytes()).hexdigest()
	claim = {'addresses': [], 'against': [], 'assessment_basis': 'Saved HTTP timeout probe.', 'category': 'descriptive', 'derived_from': [], 'evidence': [{'id': 'E-PROBE', 'kind': 'observation', 'locator': {'type': 'json_pointer', 'value': '/error_kind'}, 'observation': obs['observation'], 'quote': 'tcp_timeout', 'source': probe_url, 'source_sha256': obs_sha}], 'for': [{'argument': 'Saved probe recorded tcp_timeout.', 'evidence_id': 'E-PROBE'}], 'id': 'F-PROBE', 'impact': {'basis': 'Direct connectivity check.', 'evidence_claim_ids': [], 'severity': 'unknown'}, 'knowledge_type': 'observation' if probe_verified else 'hypothesis', 'materiality': 'significant', 'missing_checks': [] if probe_verified else ['Retry from alternate network.'], 'novelty': 'new', 'properties': ['probe_error'], 'scope': {'description': 'Gateway endpoint check.', 'limitations': [], 'sample': [probe_url]}, 'verification_status': 'verified' if probe_verified else 'unverified', 'essence': 'Gateway timed out with tcp_timeout.'}
	notes = {s: 'No conclusion established.' for s in ('identity', 'concerns', 'misconceptions', 'causes', 'methods')}
	analysis = {'causes': [], 'concerns': [], 'facts': [claim], 'identity': [], 'methods': [], 'misconceptions': [], 'notes': notes, 'red_flags': [], 'schema_version': 3}
	(proj / '\ua616/KB/Analysis.json').write_text(json.dumps(analysis, ensure_ascii=False), encoding='utf-8')
	spec = {'basis': 'Significant analysis requiring falsifier audit.', 'claim_ids': ['F-PROBE'], 'claims': [{'claim_id': 'F-PROBE', 'novelty': 'new', 'response_excerpt': 'Gateway timed out'}], 'request_scope': 'Answer initial request.', 'risk': 'significant', 'task_flags': ['material_analysis']}
	return (proj, spec, analysis)
# @used-by :mod:`unittest`
class ReviewerPromptBuilderTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_builder_leaf_import_isolation_and_neutral_falsifier_and_standard_prompts(self) -> None:
		from Df.Harness.Gate.ReviewPromptPreToolGate import ReviewPromptPreToolGate
		from Df.Harness.Review.PromptBiasSpecification import PromptBiasSpecification
		from Df.Harness.Review.ReportContract import REPORT_CONTRACT
		from Df.Harness.Review.ReviewerPromptBuilder import ReviewerPromptBuilder
		from Df.Harness.lib.hook_markdown_ops import dfh_markdown_slop_issues
		code = (
			'import json, sys\n'
			f'sys.path.insert(0, {str(SCRIPTS)!r})\n'
			'from Df.Harness.Review.ReviewerPromptBuilder import ReviewerPromptBuilder\n'
			'bad = [m for m in sys.modules if m.startswith(("Df.Harness.Analysis", "Df.Harness.Arch", "Df.Harness.Completion", "Df.Harness.Research", "Df.Harness.Workflow", "Df.Harness.Review.PackageReader", "agent_tools"))]\n'
			'print(json.dumps({"bad": bad}))\n'
		)
		out = json.loads(subprocess.run([sys.executable, '-I', '-c', code], capture_output=True, text=True, check=True, stdin=subprocess.DEVNULL, timeout=30).stdout.strip())
		self.assertEqual([], out['bad'])
		spec = PromptBiasSpecification('upwork')
		gate = ReviewPromptPreToolGate()
		for mode in ('falsifier', 'standard', None):
			prompt = ReviewerPromptBuilder('\ua616/KB/Evidence/Reviews/abc-inputs.json', 'a' * 64, review_mode=mode, response_rel='\ua616/KB/Evidence/Reviews/Candidates/resp.txt', project_root='C:/work/demo', evidence_memento_count=3).build()
			self.assertEqual([], spec.issues(prompt), f'mode={mode}: {prompt}')
			self.assertIsNone(gate.check('invoke_subagent', {'Prompt': prompt, 'TypeName': 'self'}))
			self.assertEqual([], dfh_markdown_slop_issues(prompt), f'doc4 mode={mode}')
			for tok in ('abc-inputs.json', 'a' * 64, 'approved', 'needs_changes', 'summary', 'evidence_memento', 'evidence-query', '--grep', 'send_message', *REPORT_CONTRACT['finding_fields']):
				self.assertIn(tok, prompt)
			if 'falsifier' == mode:
				for field in REPORT_CONTRACT['disproved_claim_fields']:
					self.assertIn(field, prompt)
			else:
				for tok in ('supported', 'qualified', 'unsupported', 'direct', 'proxy', 'irrelevant', *REPORT_CONTRACT['claim_review_fields']):
					self.assertIn(tok, prompt)
	# @used-by :mod:`unittest`
	def test_02_builder_rejects_empty_package_or_sha_and_omits_ps51_workarounds(self) -> None:
		from Df.Harness.Review.ReviewerPromptBuilder import ReviewerPromptBuilder
		with self.assertRaises(ValueError):
			ReviewerPromptBuilder('', 'a' * 64).build()
		with self.assertRaises(ValueError):
			ReviewerPromptBuilder('\ua616/KB/Evidence/Reviews/x-inputs.json', '').build()
		with self.assertRaises(ValueError):
			ReviewerPromptBuilder('\ua616/KB/Evidence/Reviews/x-inputs.json', 'a' * 64, review_mode='bogus').build()
		prompt = ReviewerPromptBuilder('\ua616/KB/Evidence/Reviews/x-inputs.json', 'b' * 64, review_mode='falsifier', project_root='C:/work/proj/\ua616').build()
		self.assertNotIn('[char]0x', prompt)
		self.assertIn('review-input', prompt)
	# @used-by :mod:`unittest`
	def test_03_package_preparer_emits_prompt_and_input_receipt_exposes_it(self) -> None:
		from Df.Harness.Review.InputReceiptBuilder import InputReceiptBuilder
		from Df.Harness.Review.PackagePreparer import PackagePreparer
		from Df.Harness.Review.PromptBiasSpecification import PromptBiasSpecification
		with tempfile.TemporaryDirectory() as td:
			proj, spec, _ = _seed_review_project(Path(td), probe_url='https://bpm.example.test/pay')
			resp = 'Gateway timed out on [bpm.example.test](https://bpm.example.test/pay) with `tcp_timeout`.  \n'
			pkg = PackagePreparer(proj, 'parent-1', spec, resp).prepare()
			prompt_rel = pkg.get('reviewer_prompt')
			self.assertIsInstance(prompt_rel, str)
			self.assertTrue(prompt_rel.endswith(f"{pkg['package_sha256']}-prompt.md"), prompt_rel)
			prompt_path = proj / prompt_rel
			self.assertTrue(prompt_path.is_file())
			prompt_txt = prompt_path.read_text(encoding='utf-8')
			self.assertEqual([], PromptBiasSpecification('upwork').issues(prompt_txt))
			self.assertIn(pkg['package_sha256'], prompt_txt)
			self.assertIn(pkg['response']['file'], prompt_txt)
			receipt = InputReceiptBuilder(proj, pkg['package']).build()
			self.assertEqual(prompt_rel, receipt.get('reviewer_prompt'))
	# @used-by :mod:`unittest`
	def test_04_package_preparer_hydrates_verified_probe_error_and_blocks_forged_claims(self) -> None:
		from Df.Harness.Review.PackagePreparer import PackagePreparer
		url = 'https://bpm.example.test/pay'
		resp = f'Gateway timed out on [bpm.example.test]({url}) with `tcp_timeout`.  \n'
		with tempfile.TemporaryDirectory() as td:
			base = Path(td)
			ok_proj, ok_spec, _ = _seed_review_project(base / 'ok', probe_url=url, probe_verified=True)
			ok_pkg = PackagePreparer(ok_proj, 'parent-ok', ok_spec, resp).prepare()
			ok_urls = [it.get('url') for it in (ok_pkg.get('evidence_memento') or ())]
			self.assertIn(url, ok_urls, ok_pkg.get('evidence_memento'))
			self.assertIn('tcp_timeout', json.dumps(ok_pkg['evidence_memento']))
			hyp_proj, hyp_spec, hyp_ana = _seed_review_project(base / 'hyp', probe_url=url, probe_verified=False)
			hyp_pkg = PackagePreparer(hyp_proj, 'parent-hyp', hyp_spec, resp, analysis_fn=lambda _r: hyp_ana).prepare()
			self.assertEqual([], hyp_pkg.get('evidence_memento'))
			bad_proj, bad_spec, bad_ana = _seed_review_project(base / 'forged', probe_url=url, probe_verified=True, forge_hash=True)
			bad_pkg = PackagePreparer(bad_proj, 'parent-bad', bad_spec, resp, analysis_fn=lambda _r: bad_ana).prepare()
			self.assertEqual([], bad_pkg.get('evidence_memento'))
	# @used-by :mod:`unittest`
	def test_05_apex_probe_error_preserves_live_www_sibling_and_ignores_primary_evidence(self) -> None:
		from Df.Harness.Analysis.Claim.PrimaryCapabilities import PrimaryCapabilities
		from Df.Harness.Research.Collector import Collector
		from Df.Harness.Research.Response import Response
		from Df.Harness.Review.PackagePreparer import PackagePreparer
		apex_url, www_url = ('https://client.example.test', 'https://www.client.example.test')
		with tempfile.TemporaryDirectory() as td:
			proj, spec, ana = _seed_review_project(Path(td), probe_url=apex_url, probe_verified=True)
			Collector(proj, www_url, fetcher=lambda *_a: Response(www_url, 200, 'text/html', b'<html><title>Live WWW</title><body><h1>Live WWW portal active</h1></body></html>')).collect()
			resp = f'Gateway timed out on apex [client.example.test]({apex_url}) while sibling [www.client.example.test]({www_url}) stays live.  \n'
			pkg = PackagePreparer(proj, 'parent-sib', spec, resp).prepare()
			mem_urls = {it.get('url') for it in (pkg.get('evidence_memento') or ())}
			self.assertEqual({apex_url, www_url}, mem_urls, pkg.get('evidence_memento'))
			bad_claim = {**ana['facts'][0], 'evidence': [], 'primary_evidence': ana['facts'][0]['evidence']}
			self.assertEqual(set(), PrimaryCapabilities.verified_probe_error_urls(proj, {'facts': [bad_claim]}))
			non_iter = {**ana['facts'][0], 'evidence': [], 'primary_evidence': 123}
			self.assertEqual(set(), PrimaryCapabilities.verified_probe_error_urls(proj, {'facts': [non_iter]}))
if '__main__' == __name__:
	unittest.main()
