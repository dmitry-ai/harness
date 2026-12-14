# 2026-12-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-10 "Close Upwork intake and blocked-report E2E verification blind spots": https://github.com/dmitry-ai/harness/issues/648
from __future__ import annotations
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
TESTS = WT_ROOT / 'tests'
for p in (SCRIPTS, TESTS):
	if str(p) not in sys.path:
		sys.path.insert(0, str(p))
from Df.Harness.Arch.Evaluator import Evaluator
from Df.Harness.Arch.ReadOnlyTurnSpecification import ReadOnlyTurnSpecification
from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
from Df.Harness.Project.Intake.CaptureCommitter import CaptureCommitter
from Df.Harness.Upwork.CliRunner import CliRunner
from Df.Harness.Workflow.KbAuditor import KbAuditor
from Df.Harness.Workflow.QuestionRegistry import QuestionRegistry
from Df.Harness.lib import blocked_report_ops as bops
from Df.Harness.lib.hook_runtime_ops import dfh_scan_doc4_sentence_issues
from agent_tools import metadata, upwork_project as up, workflow as flow
from agent_tools.experiments import prepare_experiment, record_experiment
from agent_tools.path_registry import project_paths
from test_blocked_report_policy_and_review3_guard import MIXED_DOC5_PART2
from test_cross_repo_null_issue_and_problem_metadata_cli import _init_gh_repo
from test_readonly_triage_and_blocked_tier0_arch import _MIXED_TRIAGE_BASE, _MIXED_TRIAGE_SOL
from test_upwork_init_e2e import CHILD_CID, JOB_ID, JOB_NUM, PARENT_CID, _iso_env, _run_cli, _significant_analysis, _upsert_summary, _wire, _write_falsifier_auditor, _write_steps_db, _write_transcript
# @used-by :meth:`UpworkIntakeAndBlockedReportE2ETests.test_01_full_e2e_real_incoming_capture_intake_doc4_questions_and_finalize()`
def _build_incoming_capture(base: Path) -> tuple[Path, Path]:
	from test_onboarding import source
	incoming = base / 'incoming'
	cap = incoming / f'{JOB_NUM}-abcdef12'
	(cap / 'attachments').mkdir(parents=True, exist_ok=True)
	pdf_bytes = b'%PDF-1.4\nclient-brief\n'
	(cap / 'attachments/brief.pdf').write_bytes(pdf_bytes)
	(cap / 'home.html').write_text('<html><body>Observed client page</body></html>', encoding='utf-8')
	src = dict(source())
	src['job_id'] = JOB_ID
	src['url'] = f'https://upwork.com/jobs/{JOB_ID}'
	src['saved_attachments'] = [{'name': 'brief.pdf', 'path': str(cap / 'attachments/brief.pdf'), 'size': len(pdf_bytes), 'sha256': hashlib.sha256(pdf_bytes).hexdigest()}]
	src_file = cap / 'source.json'
	src_file.write_text(json.dumps(src, ensure_ascii=False), encoding='utf-8')
	return (incoming, src_file)
# @used-by :meth:`UpworkIntakeAndBlockedReportE2ETests.test_01_full_e2e_real_incoming_capture_intake_doc4_questions_and_finalize()`
def _assert_all_kb_dual_mode_doc4(case: unittest.TestCase, project: Path) -> None:
	case.assertEqual([], KbAuditor(project).issues())
	for name in ('Intake.md', 'Progress.md', 'Analysis.md'):
		md_path = project / '\ua616/KB' / name
		if md_path.is_file():
			txt = md_path.read_text(encoding='utf-8')
			case.assertEqual([], dfh_scan_doc4_sentence_issues(txt, mode='workflow'), f'{name}: DOC-4 workflow issues')
			# 2026-12-14 "Add CommonMark hard breaks in ProgressPublisher and Renderer for DOC-4 hook parity": https://github.com/dmitry-ai/harness/issues/743
			case.assertEqual([], dfh_scan_doc4_sentence_issues(txt, mode='hook'), f'{name}: DOC-4 hook issues')
# @used-by :meth:`UpworkIntakeAndBlockedReportE2ETests.test_01_full_e2e_real_incoming_capture_intake_doc4_questions_and_finalize()`
def _complete_research_question(project: Path, qid: str, owner: str) -> str:
	out_rel = '\ua616/KB/Evidence/q-e2e-1.json'
	req = {'id': 'REQ-E2E-1', 'claim': 'Inspect client site baseline content.', 'property': 'content', 'alternatives': ['The requested site content may be unavailable.'], 'method': 'http', 'conditions': {}, 'scope': {'objects': ['https://e2e-intake.example/']}, 'falsification': 'The returned content contradicts the proposed text.', 'discriminating_test': 'Compare literal returned content to expected text.', 'expected': 'Saved observation or explicit gap.', 'completion_criterion': 'Hash-checked observation or unavailable result.'}
	QuestionRegistry(project, update_fn=flow.update).add(qid, 'Verify client site baseline', 'Grounds identity', 'Saved observation', ['\ua616/project.json'], [out_rel], requirements=[req])
	QuestionRegistry(project, update_fn=flow.update).claim(qid, owner)
	plan = prepare_experiment(project, req)
	exp = record_experiment(project, {'plan': plan['plan'], 'plan_sha256': plan['plan_sha256'], 'status': 'unavailable', 'conditions': {}, 'artifacts': [], 'actual_steps': [], 'actual_result': 'Private admin unavailable in offline test.', 'limitation': 'Source unavailable in offline test.'})
	out_p = project / out_rel
	out_p.parent.mkdir(parents=True, exist_ok=True)
	out_p.write_text('{"status": "observed"}\n', encoding='utf-8')
	res_item = {'requirement_id': req['id'], 'experiment': exp['experiment'], 'experiment_sha256': exp['experiment_sha256'], 'status': 'unavailable', 'limitation': 'Private admin unavailable in offline test.'}
	QuestionRegistry(project, update_fn=flow.update).finish(qid, owner, [out_rel], gap='Private admin unavailable', results=[res_item])
	return out_rel
# @used-by :meth:`UpworkIntakeAndBlockedReportE2ETests.test_01_full_e2e_real_incoming_capture_intake_doc4_questions_and_finalize()`
def _run_init_with_real_incoming(incoming: Path, src_file: Path, daily_root: Path, launcher: Path) -> dict:
	buf = io.StringIO()
	argv = ['init', f'https://upwork.com/jobs/{JOB_ID}', '--from-json', str(src_file), '--domain', 'e2e-intake.example', '--date', '2026-12-10', '--daily-root', str(daily_root), '--no-register', '--launcher-root', str(launcher), '--conversation', PARENT_CID]
	with redirect_stdout(buf):
		rc = CliRunner.main(argv, daily_root=daily_root, run_fn=lambda args: CliRunner(args, incoming_fn=lambda: incoming).run())
	if 0 != rc:
		raise AssertionError(f'init failed ({rc}): {buf.getvalue()}')
	return json.loads(buf.getvalue())
# @used-by :meth:`UpworkIntakeAndBlockedReportE2ETests.test_01_full_e2e_real_incoming_capture_intake_doc4_questions_and_finalize()`
def _run_review_and_finalize_e2e(case: unittest.TestCase, env: dict[str, str], backend: Path, daily: Path, beg: dict, req1: str, parent_rows: list[dict]) -> None:
	ev_bin = daily / '\ua616/KB/Evidence/HTTP/e2e/response.bin'
	ev_bin.parent.mkdir(parents=True, exist_ok=True)
	ev_bin.write_bytes(b'ok')
	reply1 = f'\u0417\u0430\u0434\u0430\u0447\u0430 \u043a\u043b\u0438\u0435\u043d\u0442\u0430 Client task \u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\u0435\u043d\u0430 \u043f\u043e [response.bin](<file:///{ev_bin.resolve().as_posix()}>).  \n'
	cand_md = daily / f"\ua616/data/scratch/answer-{beg['turn_key']}.md"
	cand_md.write_text(reply1, encoding='utf-8')
	spec_f = daily / '\ua616/data/scratch/review-spec.json'
	spec_f.write_text(json.dumps({'risk': 'significant', 'basis': 'Significant analysis requiring falsifier audit.', 'request_scope': 'Answer initial request.', 'claim_ids': ['F-TITLE'], 'claims': [{'claim_id': 'F-TITLE', 'response_excerpt': 'Client task', 'novelty': 'new'}], 'task_flags': ['material_analysis', 'new_causal_analysis']}), encoding='utf-8')
	pkg = _run_cli(env, 'prepare-review', str(daily), '--parent', PARENT_CID, '--spec', str(spec_f), '--response-file', str(cand_md), '--consume-input', '--platform', 'antigravity', cwd=daily)
	cand_md.write_text(reply1, encoding='utf-8')
	rep_f = _write_falsifier_auditor(backend, daily, pkg, cand_md, parent_rows)
	_write_steps_db(backend, PARENT_CID, [(0, 14, 3, _wire(19, _wire(2, req1.encode('utf-8')))), (2, 15, 3, None)])
	proof = _run_cli(env, 'native-review-proof', str(daily), '--parent', PARENT_CID, '--reviewer', CHILD_CID, '--platform', 'antigravity', cwd=daily)
	rec = _run_cli(env, 'record-review', str(daily), '--parent', PARENT_CID, '--reviewer', CHILD_CID, '--report', str(rep_f), '--native-evidence', proof['proof'], '--consume-input', '--platform', 'antigravity', cwd=daily)
	review_out = rec['reviews'][-1]['report'] if isinstance(rec.get('reviews'), list) and rec['reviews'] else proof['proof']
	_run_cli(env, 'stage', str(daily), 'review', '--input', '\ua616/KB/Analysis.json', '--output', review_out, cwd=daily)
	kb_args = [tok for p in sorted((daily / '\ua616/KB').glob('*')) if p.is_file() and 'Progress.md' != p.name for tok in ('--input', p.relative_to(daily).as_posix())]
	_run_cli(env, 'stage', str(daily), 'kb_review', *kb_args, '--output', '\ua616/KB/Analysis.md', '--note', 'KB consistent', cwd=daily)
	case.assertTrue(_run_cli(env, 'answer-check', str(daily), '--conversation', PARENT_CID, '--response-file', str(cand_md), '--platform', 'antigravity', cwd=daily)['valid'])
	case.assertTrue(_run_cli(env, 'answer-prepare', str(daily), '--conversation', PARENT_CID, '--response-file', str(cand_md), '--consume-input', '--platform', 'antigravity', cwd=daily)['ready'])
	fin = _run_cli(env, 'stage', str(daily), 'finalize', *kb_args, '--output', '\ua66e/\u227a/1\u201320/1.md', cwd=daily)
	case.assertEqual('complete', fin['stages']['finalize'])
class UpworkIntakeAndBlockedReportE2ETests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_full_e2e_real_incoming_capture_intake_doc4_questions_and_finalize(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			base = Path(tmp).resolve()
			home, launcher = (base / 'home', base / 'proposals/init')
			backend = home / '.gemini/antigravity'
			env = _iso_env(home)
			(launcher / '\ua66e/\u227a').mkdir(parents=True)
			(launcher / '\ua66e/\u227b').mkdir(parents=True)
			req1 = f'/upwork-init https://upwork.com/jobs/{JOB_ID}'
			parent_rows = [{'step_index': 0, 'type': 'USER_INPUT', 'content': req1, 'created_at': '2026-12-10T01:00:00Z'}]
			_write_transcript(backend, PARENT_CID, parent_rows)
			_upsert_summary(backend, PARENT_CID, '', [launcher.as_uri()], 'CASCADE_RUN_STATUS_RUNNING', 0, 'primary')
			_write_steps_db(backend, PARENT_CID, [(0, 14, 3, _wire(19, _wire(2, req1.encode('utf-8'))))])
			incoming, src_file = _build_incoming_capture(base)
			with patch.dict(os.environ, env, clear=True):
				init_out = _run_init_with_real_incoming(incoming, src_file, base / 'proposals/daily', launcher)
			self.assertEqual('drained', (init_out.get('intake') or {}).get('status'), init_out)
			self.assertFalse(src_file.parent.exists())
			daily = Path(init_out['project_dir']).resolve()
			self.assertTrue((daily / '\ua616/KB/Intake.md').is_file())
			_assert_all_kb_dual_mode_doc4(self, daily)
			beg = _run_cli(env, 'turn-begin', str(daily), '--conversation', PARENT_CID, '--platform', 'antigravity', cwd=daily)
			_run_cli(env, 'adopt-requests', str(daily), '--conversation', PARENT_CID, '--platform', 'antigravity', cwd=daily)
			_run_cli(env, 'resume', str(daily), '--reason', 'verify_e2e_intake', cwd=daily)
			(daily / '\ua616/KB/Evidence/init-check.json').write_text('{}', encoding='utf-8')
			_run_cli(env, 'stage', str(daily), 'identity_init', '--input', '\ua616/project.json', '--output', '\ua616/KB/Evidence/init-check.json', cwd=daily)
			q_out = _complete_research_question(daily, 'Q-E2E-1', 'worker-e2e-1')
			self.assertIn('Q-E2E-1', flow.load(daily)['questions'])
			_run_cli(env, 'stage', str(daily), 'research', '--input', '\ua616/project.json', '--output', q_out, cwd=daily)
			cand = daily / '\ua616/data/scratch/analysis-cand.json'
			cand.parent.mkdir(parents=True, exist_ok=True)
			cand.write_text(json.dumps(_significant_analysis(daily), ensure_ascii=False), encoding='utf-8')
			_run_cli(env, 'save-analysis', str(daily), '--candidate', str(cand), '--consume-input', cwd=daily)
			_run_cli(env, 'render-analysis', str(daily / '\ua616/KB/Analysis.json'), '--output', str(daily / '\ua616/KB/Analysis.md'), cwd=daily)
			_assert_all_kb_dual_mode_doc4(self, daily)
			_run_cli(env, 'stage', str(daily), 'analysis', '--input', '\ua616/project.json', '--output', '\ua616/KB/Analysis.json', '--output', '\ua616/KB/Analysis.md', cwd=daily)
			_run_review_and_finalize_e2e(self, env, backend, daily, beg, req1, parent_rows)
	# @used-by :mod:`unittest`
	def test_02_intake_indexer_dual_mode_doc4_and_cli_recovery_roundtrip(self) -> None:
		from test_intake import IntakeTests
		t = IntakeTests('runTest')
		t.setUp()
		try:
			t.initialize(attachment=True)
			t.capture_file('page.html', b'<html>client</html>')
			res = CaptureCommitter(t.capture, incoming_root=t.incoming, daily_root=t.daily, apply=True).commit()
			self.assertEqual('drained', res['status'])
			intake_p = t.project / '\ua616/KB/Intake.md'
			self.assertEqual([], KbAuditor(t.project).issues())
			self.assertEqual([], dfh_scan_doc4_sentence_issues(intake_p.read_text(encoding='utf-8'), mode='hook'))
			canonical = intake_p.read_bytes()
			legacy = canonical.replace(b'Previous paths in receipts record provenance only.  \nWorking links point to permanent evidence.', b'Previous paths in receipts record provenance only. Working links point to permanent evidence.')
			rendered_p = t.project / '\ua616/data/rendered.json'
			rendered = json.loads(rendered_p.read_text(encoding='utf-8'))
			rendered[str(intake_p.resolve())]['sha256'] = hashlib.sha256(legacy).hexdigest()
			rendered_p.write_text(json.dumps(rendered, indent=2) + '\n', encoding='utf-8')
			intake_p.write_bytes(legacy)
			self.assertTrue(KbAuditor(t.project).issues())
			self.assertEqual(0, up.main(['intake-rebuild', str(t.project)]))
			self.assertEqual(canonical, intake_p.read_bytes())
			self.assertEqual([], KbAuditor(t.project).issues())
			self.assertEqual([], dfh_scan_doc4_sentence_issues(intake_p.read_text(encoding='utf-8'), mode='hook'))
		finally:
			t.tearDown()
	# @used-by :mod:`unittest`
	def test_03_adversarial_monorepo_null_issue_readonly_cid_and_triage_conflicts(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			base = Path(tmp).resolve()
			repo = _init_gh_repo(base / 'mono', 'dmitry-ai/demo-mono')
			sub = repo / 'nested/subproject'
			sub.mkdir(parents=True)
			meta_err_md = _MIXED_TRIAGE_BASE.replace('"Mode": "triage_only",\n\t', '').replace('"Path": "C:/tmp/demo"', f'"Path": "{sub.as_posix()}"') + _MIXED_TRIAGE_SOL
			errs = DfAnalysisValidator(meta_err_md, mode='auto', turn_context={'root': sub}).validate(include_scatter_banner=False)
			self.assertTrue(any(('NULL_PROBLEM_ISSUE' in e for e in errs)), errs)
			with patch('agent_tools.metadata._resolve_ag_paths_safe', return_value=None):
				with self.assertRaisesRegex(ValueError, 'NULL_PROBLEM_ISSUE'):
					metadata.build_problem_metadata(project_root=sub, source_project_root=repo, allow_no_issue=True, env={})
			cid_ro, cid_rw = ('44444444-5555-4666-8777-888888888881', '44444444-5555-4666-8777-888888888882')
			tdir = sub / '\ua616/data/turns'
			tdir.mkdir(parents=True)
			(tdir / 't-ro.json').write_text(json.dumps({'key': 't-ro', 'status': 'open', 'platform': 'antigravity', 'conversation_id': cid_ro, 'native_turn_id': f'ag-{cid_ro}-0'}), encoding='utf-8')
			(tdir / 't-rw.json').write_text(json.dumps({'key': 't-rw', 'status': 'open', 'platform': 'antigravity', 'conversation_id': cid_rw, 'native_turn_id': f'ag-{cid_rw}-0', 'issue_first_check': {'repos': {'r': {'production_write_count': 1, 'code_write_count': 1}}}}), encoding='utf-8')
			self.assertTrue(ReadOnlyTurnSpecification.is_zero_code_writes_for_workspace(sub, conversation_id=cid_ro, env={}))
			self.assertFalse(ReadOnlyTurnSpecification.is_zero_code_writes_for_workspace(sub, conversation_id=cid_rw, env={}))
		for bad_triage in (_MIXED_TRIAGE_BASE + _MIXED_TRIAGE_SOL, _MIXED_TRIAGE_BASE.replace('### 1.4. \u0412\u0438\u043d\u043e\u0432\u043d\u0438\u043a \u0438 \u043f\u0440\u043e\u043f\u0443\u0441\u043a \u0442\u0435\u0441\u0442\u043e\u0432', '### 1.4. Culprit and Target Architecture'), _MIXED_TRIAGE_BASE + '\n- **\u0421\u043f\u043e\u0441\u043e\u0431 M-BLOCK-1:** Implement `scripts/Df/Harness/Demo.py` with `class DemoEngine` in `PreToolUse` registry.  \n'):
			t_errs = DfAnalysisValidator(bad_triage, mode='auto', turn_context={'allow_triage_only': True}).validate(include_scatter_banner=False)
			self.assertTrue(any(('TRIAGE_ONLY_CONFLICT' in e for e in t_errs)), t_errs)
	# @used-by :mod:`unittest`
	def test_04_adversarial_silent_blocked_report_client_prose_and_tier0_arch(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			proj = Path(tmp).resolve()
			pp = project_paths(proj, exact_root=True)
			pp.data_dir.mkdir(parents=True, exist_ok=True)
			pp.continuation_md.write_text('# Active Blocker\n\n\u0411\u043b\u043e\u043a\u0435\u0440: \u0441\u0431\u043e\u0439 \u044d\u0442\u0430\u043f\u0430 research.\n\u0421\u043b\u0435\u0434\u0443\u044e\u0449\u0438\u0439 \u0448\u0430\u0433: \u0438\u0441\u043f\u0440\u0430\u0432\u0438\u0442\u044c \u0431\u043b\u043e\u043a\u0435\u0440.\n', encoding='utf-8')
			silent_step5 = '# 1. \u041e\u0442\u0432\u0435\u0442 \u043f\u043e \u0441\u0430\u0439\u0442\u0443\n\n\u0421\u0430\u0439\u0442 \u0438\u0441\u043f\u043e\u043b\u044c\u0437\u0443\u0435\u0442 WordPress \u0438 WooCommerce.  \n'
			silent_errs = bops.dfh_blocked_report_issues(pp, silent_step5, workflow_exists=True, is_finalized=False)
			self.assertTrue(any(('DOC-5' in e for e in silent_errs)), silent_errs)
			smuggled_step6 = (
				'# \U0001d678. \u0427\u0442\u043e \u0441\u0434\u0435\u043b\u0430\u043d\u043e\n\n'
				'## 1. \u0413\u0438\u043f\u043e\u0442\u0435\u0437\u0430 1 \u2014 \u041a\u043e\u043d\u0444\u043b\u0438\u043a\u0442 \u043f\u043b\u0430\u0433\u0438\u043d\u043e\u0432\n\n'
				'\u042d\u043a\u0441\u043f\u0435\u0440\u0442\u043d\u0430\u044f \u0432\u0435\u0440\u043e\u044f\u0442\u043d\u043e\u0441\u0442\u044c \u043a\u043e\u043d\u0444\u043b\u0438\u043a\u0442\u0430 \u043f\u043b\u0430\u0433\u0438\u043d\u043e\u0432 \u043a\u043b\u0438\u0435\u043d\u0442\u0430 \u0441\u043e\u0441\u0442\u0430\u0432\u043b\u044f\u0435\u0442 65%.  \n\n'
				+ MIXED_DOC5_PART2
			)
			smug_errs = bops.dfh_blocked_report_issues(pp, smuggled_step6, workflow_exists=True, is_finalized=False)
			self.assertTrue(any(('REVIEW-3' in e for e in smug_errs)), smug_errs)
			arch_bad = '### 1.5.1. \u0421\u043f\u043e\u0441\u043e\u0431 M-BLOCK-1: \u041f\u0430\u0442\u0447\n\nImplement `scripts/Df/Harness/Demo.py` with `class DemoEngine` in `PreToolUse` registry.  \n'
			ev_bad = Evaluator().evaluate_response(proj, {}, arch_bad, blocked_report=True, conversation_id='cid-b')
			self.assertFalse(ev_bad['verified'], ev_bad)
			self.assertTrue(any(('MISSING_ARCH_PATTERN_SPEC' in v for v in ev_bad['violations'])), ev_bad)
			ev_good = Evaluator().evaluate_response(proj, {}, arch_bad + '- **Pattern:** Strategy  \n- **Category:** Behavioral  \n', blocked_report=True, conversation_id='cid-b')
			self.assertTrue(ev_good['verified'], ev_good)
			self.assertFalse(ev_good['significant'], ev_good)
	# 2026-12-14 "Add CommonMark hard breaks in ProgressPublisher and Renderer for DOC-4 hook parity": https://github.com/dmitry-ai/harness/issues/743
	# @used-by :mod:`unittest`
	def test_05_progress_publisher_and_renderer_pass_doc4_hook_mode_across_all_blocks(self) -> None:
		from Df.Harness.Analysis.Renderer import Renderer
		from Df.Harness.Workflow.ProgressPublisher import ProgressPublisher
		from Df.Harness.Workflow.StageStatusEvaluator import STAGES
		with tempfile.TemporaryDirectory() as tmp:
			proj = Path(tmp).resolve()
			pp = project_paths(proj, exact_root=True)
			(pp.kb_dir / 'Evidence').mkdir(parents=True, exist_ok=True)
			pp.data_dir.mkdir(parents=True, exist_ok=True)
			pp.continuation_md.write_text('# Continuation\n\nResume stage.\n', encoding='utf-8')
			(pp.kb_dir / 'Evidence/res.json').write_text('{}\n', encoding='utf-8')
			st = {'job_id': 'job-743', 'questions': {'Q-1': {'id': 'Q-1', 'question': 'Verify headers', 'status': 'done', 'owner': 'af-1', 'done_when': 'Headers captured', 'gap': 'Admin private', 'results': {'\ua616/KB/Evidence/res.json': {}}}}}
			ProgressPublisher(proj, st, statuses={s: 'done' for s in STAGES}).publish()
			prog_txt = (pp.kb_dir / 'Progress.md').read_text(encoding='utf-8')
			self.assertEqual([], dfh_scan_doc4_sentence_issues(prog_txt, mode='workflow'), prog_txt)
			self.assertEqual([], dfh_scan_doc4_sentence_issues(prog_txt, mode='hook'), prog_txt)
			ev_ref = {'id': 'E-1', 'quote': 'Exact response', 'source': 'https://example.com/#sec', 'locator': {'type': 'html', 'value': 'body'}, 'source_sha256': 'a' * 64, 'anchor_exception': {'section': 'Headers', 'observation': 'Evidence/res.json'}}
			fact = {'id': 'F-1', 'essence': 'Observed fact.', 'knowledge_type': 'observation', 'verification_status': 'verified', 'scope': {'description': 'Home page.', 'sample': ['https://example.com/'], 'limitations': ['Public only.']}, 'derived_from': [], 'evidence': [ev_ref], 'missing_checks': [], 'impact': {'severity': 'high', 'basis': 'Visible defect.'}, 'calculation': {'formula': 'new/old', 'operands': {'old': {'value': 10, 'unit': 'ms'}, 'new': {'value': 20, 'unit': 'ms'}}, 'result': 100, 'rounding': 'half_up', 'rounding_places': 0}}
			cause = {'id': 'C-1', 'essence': 'Primary cause.', 'knowledge_type': 'hypothesis', 'verification_status': 'unverified', 'scope': {'description': 'API.', 'sample': [], 'limitations': []}, 'derived_from': [{'claim_id': 'F-1', 'sha256': 'b' * 64}], 'evidence': [ev_ref], 'missing_checks': ['Check logs.'], 'alternative_explanations': ['Cache stale'], 'discriminating_check': 'Inspect cache header.', 'impact': {'severity': 'high', 'basis': 'Blocks checkout.'}, 'for': [{'argument': 'Matches F-1.', 'claim_id': 'F-1'}], 'against': [], 'counterevidence': {'status': 'none_found', 'limitations': 'No admin access.', 'reviewed_sources': ['https://example.com/#a', 'https://example.com/#b']}, 'probability_percent': 80, 'assessment_basis': 'Strong evidence.'}
			method = {'id': 'M-1', 'essence': 'Fix header.', 'knowledge_type': 'hypothesis', 'verification_status': 'unverified', 'scope': {'description': 'Config.', 'sample': [], 'limitations': []}, 'derived_from': [], 'evidence': [ev_ref], 'missing_checks': [], 'applicability': ['Nginx active'], 'validation': 'Re-test endpoint.', 'impact': {'severity': 'high', 'basis': 'Restores flow.'}, 'addresses': ['C-1'], 'for': [{'argument': 'Direct fix.', 'claim_id': 'F-1'}], 'against': [], 'counterevidence': {'status': 'none_found', 'limitations': 'None.', 'reviewed_sources': ['https://example.com/#c']}, 'score_percent': 90, 'criterion': 'Minimal risk', 'assessment_basis': 'Proven config.'}
			doc = {'schema_version': 3, 'facts': [fact], 'identity': [], 'concerns': [], 'misconceptions': [], 'causes': [cause], 'methods': [method], 'notes': {'identity': 'Identified.', 'concerns': 'Recorded.', 'misconceptions': 'None established.'}}
			with patch('Df.Harness.Analysis.Renderer.Validator.issues', return_value=[]):
				rendered = Renderer(doc).render()
			self.assertEqual([], dfh_scan_doc4_sentence_issues(rendered, mode='workflow'), rendered)
			self.assertEqual([], dfh_scan_doc4_sentence_issues(rendered, mode='hook'), rendered)
if '__main__' == __name__:
	unittest.main()
