# 2026-12-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-10 "Fix IntakeIndexer DOC-4 formatting and add audited QuestionRefresher lifecycle recovery": https://github.com/dmitry-ai/harness/issues/654
from __future__ import annotations
from pathlib import Path
from typing import override
import hashlib
import json
import sys
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
TESTS = WT_ROOT / 'tests'
for p in (SCRIPTS, TESTS):
	if str(p) not in sys.path:
		sys.path.insert(0, str(p))
from Df.Harness.Project.Intake.IntakeIndexer import IntakeIndexer
from Df.Harness.Project.Intake.IntakePathGuard import IntakePathGuard
from Df.Harness.Workflow.KbAuditor import KbAuditor
from Df.Harness.Workflow.QuestionRegistry import QuestionRegistry
from Df.Harness.lib.hook_runtime_ops import dfh_scan_doc4_sentence_issues
from agent_tools import upwork_project as up, workflow as flow
from test_analysis_workflow import ProjectCase
from test_intake import IntakeTests
class IntakeDoc4MigrationTests(IntakeTests):
	# @used-by :mod:`unittest`
	def test_01_intake_indexer_emits_dual_mode_doc4_compliant_markdown(self) -> None:
		self.initialize(attachment=True)
		self.capture_file('home.html', b'<html>Observed</html>')
		self.assertEqual('drained', self.commit()['status'])
		index_p = self.project / '\ua616/KB/Intake.md'
		text = index_p.read_text(encoding='utf-8')
		self.assertIn('Previous paths in receipts record provenance only.  \nWorking links point to permanent evidence.\n', text)
		self.assertEqual([], KbAuditor(self.project).issues())
		self.assertEqual([], dfh_scan_doc4_sentence_issues(text, mode='hook'))
	# @used-by :mod:`unittest`
	def test_02_owned_publisher_migrates_legacy_line4_and_preserves_manual_notes(self) -> None:
		self.initialize()
		self.assertEqual('drained', self.commit()['status'])
		index_p = self.project / '\ua616/KB/Intake.md'
		rendered_p = self.project / '\ua616/data/rendered.json'
		canonical = index_p.read_bytes()
		old_l4 = b'Previous paths in receipts record provenance only. Working links point to permanent evidence.'
		new_l4 = b'Previous paths in receipts record provenance only.  \nWorking links point to permanent evidence.'
		legacy_bytes = canonical.replace(new_l4, old_l4)
		self.assertNotEqual(canonical, legacy_bytes)
		legacy_sha = hashlib.sha256(legacy_bytes).hexdigest()
		rendered = json.loads(rendered_p.read_text(encoding='utf-8'))
		rendered[str(index_p.resolve())]['sha256'] = legacy_sha
		rendered_p.write_text(json.dumps(rendered, indent=2) + '\n', encoding='utf-8')
		for split_variant in (b'Previous paths in receipts record provenance only.\nWorking links point to permanent evidence.', b'Previous paths in receipts record provenance only.\n\nWorking links point to permanent evidence.', new_l4):
			index_p.write_bytes(legacy_bytes.replace(old_l4, split_variant))
			IntakeIndexer(self.project).rebuild()
			self.assertEqual(canonical, index_p.read_bytes())
			self.assertEqual(hashlib.sha256(canonical).hexdigest(), json.loads(rendered_p.read_text(encoding='utf-8'))[str(index_p.resolve())]['sha256'])
			rendered[str(index_p.resolve())]['sha256'] = legacy_sha
			rendered_p.write_text(json.dumps(rendered, indent=2) + '\n', encoding='utf-8')
		index_p.write_bytes(legacy_bytes + b'\nUSER MANUAL NOTE\n')
		with self.assertRaisesRegex(ValueError, 'manually changed'):
			IntakeIndexer(self.project).rebuild()
		self.assertIn(b'USER MANUAL NOTE', index_p.read_bytes())
class QuestionRecoveryTests(ProjectCase):
	# @used-by :meth:`QuestionRecoveryTests.test_02_question_refresh_recovers_generated_index_and_blocks_substantive_edits()`
	# @used-by :meth:`QuestionRecoveryTests.test_03_question_refresh_rejects_substantive_primary_change_and_supersedes_unblocks_registry()`
	# @used-by :meth:`QuestionRecoveryTests.test_04_f1_to_f6_marker_spoof_crlf_reclaim_cycle_running_supersede_and_cli_parity()`
	def _finish_demo_question(self, qid: str, owner: str, inputs: list[str], out_rel: str) -> None:
		req = self.experiment_requirement('REQ-SITE')
		QuestionRegistry(self.project, update_fn=flow.update).add(qid, 'Check site state', 'Grounds identity', 'Saved observation', inputs, [out_rel], requirements=[req])
		QuestionRegistry(self.project, update_fn=flow.update).claim(qid, owner)
		exp = self.experiment_gap(req)
		res_item = {'requirement_id': req['id'], 'experiment': exp['experiment'], 'experiment_sha256': exp['experiment_sha256'], 'status': 'unavailable', 'limitation': 'Source unavailable in this fixture.'}
		self.put_project(out_rel, '{"ok": true}\n')
		QuestionRegistry(self.project, update_fn=flow.update).finish(qid, owner.strip(), [out_rel], gap='Private admin unavailable', results=[res_item])
	# @used-by :mod:`unittest`
	# @see :meth:`test_analysis_workflow.ProjectCase.setUp()`
	@override
	def setUp(self) -> None:
		super().setUp()
		self.valid_review_analysis()
		flow.resume(self.project, 'seed_workflow')
	# @used-by :mod:`unittest`
	def test_01_question_adder_rejects_generated_intake_index_and_claimer_rejects_role_placeholders(self) -> None:
		intake_rel = '\ua616/KB/Intake.md'
		self.put_project(intake_rel, f'{IntakePathGuard.INDEX_MARKER}# Source Materials\n')
		req = self.experiment_requirement('REQ-GEN')
		with self.assertRaisesRegex(ValueError, 'Generated|Intake|index'):
			QuestionRegistry(self.project, update_fn=flow.update).add('Q-BAD-IN', 'Check intake', 'High', 'Done', [intake_rel], ['\ua616/KB/Evidence/bad-in.json'], requirements=[req])
		with self.assertRaisesRegex(ValueError, 'Generated|workflow'):
			QuestionRegistry(self.project, update_fn=flow.update).add('Q-BAD-WF', 'Check wf', 'High', 'Done', ['\ua616/data/workflow.json'], ['\ua616/KB/Evidence/bad-wf.json'], requirements=[req])
		QuestionRegistry(self.project, update_fn=flow.update).add('Q-OWN', 'Check owner', 'High', 'Done', ['\ua616/project.json'], ['\ua616/KB/Evidence/own.json'], requirements=[req])
		for bad_owner in ('AA', 'AF', 'A.A', 'primary', 'self', 'agent', 'ab', 'bad owner'):
			with self.assertRaisesRegex(ValueError, 'Owner'):
				QuestionRegistry(self.project, update_fn=flow.update).claim('Q-OWN', bad_owner)
		QuestionRegistry(self.project, update_fn=flow.update).claim('Q-OWN', 'da1eca31-a14b-43f9-9be2-9f4955507212')
		self.assertEqual('da1eca31-a14b-43f9-9be2-9f4955507212', flow.load(self.project)['questions']['Q-OWN']['owner'])
	# @used-by :mod:`unittest`
	def test_02_question_refresh_recovers_generated_index_and_blocks_substantive_edits(self) -> None:
		intake_rel = '\ua616/KB/Intake.md'
		old_intake = f'{IntakePathGuard.INDEX_MARKER}# Source Materials\n\nPrevious paths in receipts record provenance only. Working links point to permanent evidence.\n'
		new_intake = f'{IntakePathGuard.INDEX_MARKER}# Source Materials\n\nPrevious paths in receipts record provenance only.  \nWorking links point to permanent evidence.\n'
		self.put_project(intake_rel, old_intake)
		self._finish_demo_question('Q-SITE-1', 'worker-a', ['\ua616/project.json'], '\ua616/KB/Evidence/site-1.json')
		old_sha = hashlib.sha256(old_intake.encode('utf-8')).hexdigest()
		flow.update(self.project, {'action': 'seed_legacy_intake'}, lambda st: st['questions']['Q-SITE-1']['inputs'].__setitem__(intake_rel, old_sha))
		self.put_project('\ua616/KB/Evidence/init-check.json', '{"ok": true}\n')
		flow.complete_stage(self.project, 'identity_init', ['\ua616/project.json'], ['\ua616/KB/Evidence/init-check.json'])
		flow.complete_stage(self.project, 'research', ['\ua616/project.json'], ['\ua616/KB/Evidence/site-1.json'])
		self.put_project(intake_rel, new_intake)
		self.assertFalse(QuestionRegistry(self.project).current(flow.load(self.project)))
		rc = up.main(['question-refresh', str(self.project), 'Q-SITE-1', '--reason', 'Normalized DOC-4 line break in generated Intake.md'])
		self.assertEqual(0, rc)
		st = flow.load(self.project)
		self.assertTrue(QuestionRegistry(self.project).current(st))
		self.assertEqual(hashlib.sha256(new_intake.encode('utf-8')).hexdigest(), st['questions']['Q-SITE-1']['inputs'][intake_rel])
		self.assertEqual(st['questions'], st['stages']['research']['research_questions'])
		self.assertEqual('complete', flow.stage_statuses(self.project, st)['research'])
		self.assertTrue(any(('refresh_question' == ev.get('action') and 'Q-SITE-1' == ev.get('question_id') for ev in st['events'])))
		self.put_project('\ua616/KB/Evidence/site-1.json', '{"tampered": true}\n')
		with self.assertRaisesRegex(ValueError, 'results|outputs'):
			QuestionRegistry(self.project, update_fn=flow.update).refresh('Q-SITE-1', 'Attempt refresh after tampered output')
	# @used-by :mod:`unittest`
	def test_03_question_refresh_rejects_substantive_primary_change_and_supersedes_unblocks_registry(self) -> None:
		note_rel = '\ua616/KB/Website.md'
		self.put_project(note_rel, '# Website\n\nObserved status 503.  \n')
		self._finish_demo_question('Q-WEB-1', 'worker-a', [note_rel], '\ua616/KB/Evidence/web-1.json')
		self.put_project(note_rel, '# Website\n\nCompletely different substantive conclusion.  \n')
		with self.assertRaisesRegex(ValueError, 'supersedes|non-semantic|formatting'):
			QuestionRegistry(self.project, update_fn=flow.update).refresh('Q-WEB-1', 'Tried to refresh substantive KB edit')
		req = self.experiment_requirement('REQ-WEB-2')
		QuestionRegistry(self.project, update_fn=flow.update).add('Q-WEB-2', 'Re-check website', 'Updates identity', 'Saved observation', [note_rel], ['\ua616/KB/Evidence/web-2.json'], requirements=[req], supersedes='Q-WEB-1')
		st_mid = flow.load(self.project)
		self.assertEqual('superseded', st_mid['questions']['Q-WEB-1']['status'])
		self.assertEqual('Q-WEB-2', st_mid['questions']['Q-WEB-1']['superseded_by'])
		self.assertFalse(QuestionRegistry(self.project).current(st_mid))
		QuestionRegistry(self.project, update_fn=flow.update).claim('Q-WEB-2', 'worker-b')
		exp = self.experiment_gap(req)
		res_item = {'requirement_id': req['id'], 'experiment': exp['experiment'], 'experiment_sha256': exp['experiment_sha256'], 'status': 'unavailable', 'limitation': 'Source unavailable in this fixture.'}
		self.put_project('\ua616/KB/Evidence/web-2.json', '{"ok": true}\n')
		QuestionRegistry(self.project, update_fn=flow.update).finish('Q-WEB-2', 'worker-b', ['\ua616/KB/Evidence/web-2.json'], gap='Admin unavailable', results=[res_item])
		self.assertTrue(QuestionRegistry(self.project).current(flow.load(self.project)))
	# @used-by :mod:`unittest`
	def test_04_f1_to_f6_marker_spoof_crlf_reclaim_cycle_running_supersede_and_cli_parity(self) -> None:
		from Df.Harness.Analysis.SchemaHelp import SchemaHelp
		spoof_rel = '\ua616/KB/Spoof.md'
		self.put_project(spoof_rel, '# Spoof\n\nOriginal fact.  \n')
		self._finish_demo_question('Q-SPF-1', '  worker-z  ', [spoof_rel], '\ua616/KB/Evidence/spf-1.json')
		self.assertEqual('worker-z', flow.load(self.project)['questions']['Q-SPF-1']['owner'])
		self.put_project(spoof_rel, f'{IntakePathGuard.INDEX_MARKER}# Spoof\n\nTampered fact.  \n')
		with self.assertRaisesRegex(ValueError, 'supersedes|non-semantic'):
			flow.refresh_question(self.project, 'Q-SPF-1', 'Attempt marker spoof bypass on non-Intake file')
		intake_rel = '\ua616/KB/Intake.md'
		crlf_marker = IntakePathGuard.INDEX_MARKER.replace('\n', '\r\n')
		legacy_lf = f'{IntakePathGuard.INDEX_MARKER}# Source Materials\n\nPrevious paths in receipts record provenance only. Working links point to permanent evidence.\n'
		crlf_intake = f'{crlf_marker}# Source Materials\r\n\r\nPrevious paths in receipts record provenance only.\r\nWorking links point to permanent evidence.\r\n'
		intake_p = self.project / intake_rel
		intake_p.write_bytes(crlf_intake.encode('utf-8'))
		rend_p = self.project / '\ua616/data/rendered.json'
		rend = json.loads(rend_p.read_text(encoding='utf-8')) if rend_p.is_file() else {}
		rend[str(intake_p.resolve())] = {'sha256': hashlib.sha256(legacy_lf.encode('utf-8')).hexdigest(), 'source': None}
		rend_p.write_text(json.dumps(rend, indent=2) + '\n', encoding='utf-8')
		req = self.experiment_requirement('REQ-CRLF')
		with self.assertRaisesRegex(ValueError, 'Generated|Intake|index'):
			flow.add_question(self.project, 'Q-CRLF', 'Check CRLF intake', 'High', 'Done', [intake_rel], ['\ua616/KB/Evidence/crlf.json'], requirements=[req])
		self.assertEqual(0, up.main(['intake-rebuild', str(self.project)]))
		self.assertIn('Previous paths in receipts record provenance only.  \nWorking links point to permanent evidence.\n', (self.project / intake_rel).read_text(encoding='utf-8'))
		flow.add_question(self.project, 'Q-RUN-1', 'Running q', 'High', 'Done', ['\ua616/project.json'], ['\ua616/KB/Evidence/run-1.json'], requirements=[req])
		flow.claim_question(self.project, 'Q-RUN-1', 'worker-r1')
		with self.assertRaisesRegex(ValueError, 'Owner'):
			flow.handoff(self.project, 'Q-RUN-1', 'worker-r1', 'AA', 'Invalid role handoff')
		flow.add_question(self.project, 'Q-RUN-2', 'Supersedes running', 'High', 'Done', ['\ua616/project.json'], ['\ua616/KB/Evidence/run-1.json'], requirements=[req], supersedes='Q-RUN-1')
		with self.assertRaisesRegex(ValueError, 'existing result|reopening'):
			flow.claim_question(self.project, 'Q-RUN-1', 'worker-r1')
		flow.claim_question(self.project, 'Q-RUN-2', 'worker-r2')
		cyc_state = {'questions': {'Q-A': {'id': 'Q-A', 'status': 'superseded', 'superseded_by': 'Q-B', 'supersedes': 'Q-B'}, 'Q-B': {'id': 'Q-B', 'status': 'superseded', 'superseded_by': 'Q-A', 'supersedes': 'Q-A'}}}
		self.assertFalse(QuestionRegistry(self.project).current(cyc_state))
		q_pay = SchemaHelp('question').payload()
		self.assertIn('superseded', q_pay['enums']['lifecycle_statuses'])
		self.assertTrue(any(('question-refresh' in c for c in q_pay['commands'])))
		self.assertTrue(any(('--supersedes' in c for c in q_pay['commands'])))
if '__main__' == __name__:
	unittest.main()
