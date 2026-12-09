# 2026-12-09 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-09 "Add Upwork workflow E2E and contract regression tests": https://github.com/dmitry-ai/harness/issues/645
from __future__ import annotations
from contextlib import closing
from pathlib import Path
import hashlib
import json
import os
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import time
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
TESTS = WT_ROOT / 'tests'
for p in (SCRIPTS, TESTS):
	if str(p) not in sys.path:
		sys.path.insert(0, str(p))
# @used-by :meth:`UpworkWorkflowRoundtripAndColdBudgetTests.test_01_producer_consumer_roundtrip_review_contracts_and_validator()`
# @used-by :meth:`UpworkWorkflowRoundtripAndColdBudgetTests.test_03_upwork_150_plus_calls_rework_round_and_probe_error_hydration_e2e()`
def _build_falsifier_verdict(pkg_doc: dict, *, result: str) -> dict:
	findings = [] if 'approved' == result else [{'claim_ids': ['F-PROBE'], 'description': 'Timeout scope limitation must state single endpoint.', 'id': 'F-1', 'severity': 'minor', 'status': 'open'}]
	summary = 'All probe claims verified.' if 'approved' == result else 'Clarify endpoint scope before approval.'
	return {'disproved_claims': [], 'findings': findings, 'package': pkg_doc['package'], 'package_sha256': pkg_doc['package_sha256'], 'result': result, 'review_mode': 'falsifier', 'schema_version': 2, 'scope': list(pkg_doc['scope']), 'summary': summary}
# @used-by :meth:`UpworkWorkflowRoundtripAndColdBudgetTests.test_02_recovery_exemptions_cygwin_pwsh_utf8_and_stall_circuit_denial_isolation()`
# @used-by :meth:`UpworkWorkflowRoundtripAndColdBudgetTests.test_03_upwork_150_plus_calls_rework_round_and_probe_error_hydration_e2e()`
# @used-by :meth:`UpworkWorkflowRoundtripAndColdBudgetTests.test_04_cold_subprocess_pre_tool_use_module_count_and_latency_on_handoff()`
def _seed_handoff_client_turn(base: Path, cid: str, tk: str) -> dict[str, Path | str | dict]:
	from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
	launcher, target = ((base / 'init').resolve(), (base / 'daily/2026/12/09/1 - upwork').resolve())
	l_turns, t_turns = (launcher / '\ua616/data/turns', target / '\ua616/data/turns')
	for d in (l_turns, t_turns, target / '\ua616/KB'):
		d.mkdir(parents=True, exist_ok=True)
	(target / '\ua616/project.json').write_text(json.dumps({'job_id': '~022129973205170743564'}), encoding='utf-8')
	state = {'conversation_id': cid, 'key': tk, 'native_start_step': 0, 'native_turn_id': f'ag-{cid}-0', 'status': 'open'}
	(t_turns / f'{tk}.json').write_text(json.dumps(state), encoding='utf-8')
	t_path = base / 'ag_be/brain' / cid / '.system_generated/logs/transcript_full.jsonl'
	t_path.parent.mkdir(parents=True, exist_ok=True)
	t_path.write_text(json.dumps({'content': '/upwork-init', 'step_index': 0, 'type': 'USER_INPUT'}) + '\n', encoding='utf-8')
	conv_db = base / 'ag_be/conversations' / f'{cid}.db'
	conv_db.parent.mkdir(parents=True, exist_ok=True)
	with closing(sqlite3.connect(conv_db)) as conn:
		conn.execute('CREATE TABLE steps(idx INTEGER, step_type INTEGER, status INTEGER)')
		conn.execute('INSERT INTO steps VALUES(0, 14, 3)')
		conn.commit()
	st = (t_turns / f'{tk}.json').stat()
	ptr = {'backend': str((base / 'ag_be').resolve()), 'canon_root': str(target), 'conversation_id': cid, 'handoff_target_root': str(target), 'launcher_turns_dir': str(l_turns), 'native_start_step': 0, 'role': 'primary', 'schema_version': 1, 'state_sig': [st.st_mtime_ns, st.st_size], 't_path': str(t_path.resolve()), 'turn_id': f'ag-{cid}-0', 'turn_key': tk, 'turns_dir': str(t_turns)}
	ActiveTurnPointer.write(t_turns, cid, ptr)
	ActiveTurnPointer.write(l_turns, cid, ptr)
	payload = {'conversationId': cid, 'cwd': str(launcher), 'transcriptPath': str(t_path.resolve())}
	return {'l_turns': l_turns, 'launcher': launcher, 'payload': payload, 't_turns': t_turns, 'target': target}
# @used-by :meth:`UpworkWorkflowRoundtripAndColdBudgetTests.test_01_producer_consumer_roundtrip_review_contracts_and_validator()`
# @used-by :meth:`UpworkWorkflowRoundtripAndColdBudgetTests.test_03_upwork_150_plus_calls_rework_round_and_probe_error_hydration_e2e()`
def _seed_probe_review_project(base: Path, probe_url: str) -> tuple[Path, dict]:
	from Df.Harness.Research.Collector import Collector
	proj = (base / 'upwork_probe').resolve()
	for rel in ('\ua616/KB/Evidence/Reviews', '\ua616/data'):
		(proj / rel).mkdir(parents=True, exist_ok=True)
	(proj / '\ua616/project.json').write_text(json.dumps({'job_id': '~022129973205170743564'}), encoding='utf-8')
	(proj / '\ua616/data/workflow.json').write_text(json.dumps({'job_id': '~022129973205170743564', 'project_root': str(proj), 'requests': [{'id': 'req-1', 'text': 'Diagnose gateway timeout.'}], 'reviews': [], 'schema_version': 1}), encoding='utf-8')
	# @used-by :func:`_seed_probe_review_project()`
	def _timeout(*_a):
		raise TimeoutError('connect timed out')
	obs = Collector(proj, probe_url, fetcher=_timeout).collect()
	obs_sha = hashlib.sha256((proj / '\ua616/KB' / obs['observation']).read_bytes()).hexdigest()
	claim = {'addresses': [], 'against': [], 'assessment_basis': 'Saved HTTP timeout probe.', 'category': 'descriptive', 'derived_from': [], 'essence': 'Gateway timed out with tcp_timeout.', 'evidence': [{'id': 'E-PROBE', 'kind': 'observation', 'locator': {'type': 'json_pointer', 'value': '/error_kind'}, 'observation': obs['observation'], 'quote': 'tcp_timeout', 'source': probe_url, 'source_sha256': obs_sha}], 'for': [{'argument': 'Saved probe recorded tcp_timeout.', 'evidence_id': 'E-PROBE'}], 'id': 'F-PROBE', 'impact': {'basis': 'Direct endpoint probe.', 'evidence_claim_ids': [], 'severity': 'unknown'}, 'knowledge_type': 'observation', 'materiality': 'significant', 'missing_checks': [], 'novelty': 'new', 'properties': ['probe_error'], 'scope': {'description': 'Gateway endpoint check.', 'limitations': [], 'sample': [probe_url]}, 'verification_status': 'verified'}
	notes = {s: 'No conclusion established.' for s in ('identity', 'concerns', 'misconceptions', 'causes', 'methods')}
	(proj / '\ua616/KB/Analysis.json').write_text(json.dumps({'causes': [], 'concerns': [], 'facts': [claim], 'identity': [], 'methods': [], 'misconceptions': [], 'notes': notes, 'red_flags': [], 'schema_version': 3}, ensure_ascii=False), encoding='utf-8')
	spec = {'basis': 'Significant analysis requiring falsifier audit.', 'claim_ids': ['F-PROBE'], 'claims': [{'claim_id': 'F-PROBE', 'novelty': 'new', 'response_excerpt': 'Gateway timed out'}], 'request_scope': 'Answer initial request.', 'risk': 'significant', 'task_flags': ['material_analysis']}
	return (proj, spec)
# @used-by :mod:`unittest`
class UpworkWorkflowRoundtripAndColdBudgetTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_producer_consumer_roundtrip_review_contracts_and_validator(self) -> None:
		from Df.Harness.Analysis.SchemaHelp import SchemaHelp
		from Df.Harness.Gate.ReviewPromptPreToolGate import ReviewPromptPreToolGate
		from Df.Harness.Review.PackagePreparer import PackagePreparer
		from Df.Harness.Review.PromptBiasSpecification import PromptBiasSpecification
		from Df.Harness.Review.ReportValidator import ReportValidator
		from Df.Harness.Review.ReviewerPromptBuilder import ReviewerPromptBuilder
		from Df.Harness.lib.trace_review import dfh_prompt_bias_issues
		spec_bias = PromptBiasSpecification('upwork')
		help_doc = SchemaHelp('review').payload()
		help_json = json.dumps(help_doc['minimal_example'], ensure_ascii=False)
		example_raw = (WT_ROOT / 'skills/upwork-init/references/review.example.json').read_text(encoding='utf-8')
		for label, text in (('schema_help', help_json), ('review_example', example_raw)):
			self.assertEqual([], spec_bias.issues(text), label)
			self.assertEqual([], dfh_prompt_bias_issues(text, review_kind='upwork'), label)
		with tempfile.TemporaryDirectory() as td:
			proj, spec = _seed_probe_review_project(Path(td), 'https://pay.example.test/api')
			pkg = PackagePreparer(proj, 'parent-rt', spec, 'Gateway timed out at [pay.example.test](https://pay.example.test/api) (`tcp_timeout`).  \n').prepare()
			prompt_txt = (proj / pkg['reviewer_prompt']).read_text(encoding='utf-8')
			std_txt = ReviewerPromptBuilder(pkg['package'], pkg['package_sha256'], review_mode='standard', response_rel=pkg['response']['file'], project_root=str(proj), evidence_memento_count=len(pkg['evidence_memento'])).build()
			gate = ReviewPromptPreToolGate()
			for mode, txt in (('falsifier', prompt_txt), ('standard', std_txt)):
				self.assertEqual([], spec_bias.issues(txt), mode)
				self.assertEqual([], dfh_prompt_bias_issues(txt, review_kind='upwork'), mode)
				self.assertIsNone(gate.check('invoke_subagent', {'Prompt': txt, 'TypeName': 'self'}), mode)
			pkg_doc = {**json.loads((proj / pkg['package']).read_text(encoding='utf-8')), 'package': pkg['package'], 'package_sha256': pkg['package_sha256']}
			val = ReportValidator(pkg_doc, require_envelope=True)
			self.assertEqual([], val.validate(_build_falsifier_verdict(pkg_doc, result='approved')))
			self.assertEqual([], val.validate(_build_falsifier_verdict(pkg_doc, result='needs_changes')))
			self.assertTrue(val.validate({**_build_falsifier_verdict(pkg_doc, result='needs_changes'), 'findings': []}))
			self.assertTrue(val.validate({**_build_falsifier_verdict(pkg_doc, result='approved'), 'package_sha256': '0' * 64}))
			req_fields = set(help_doc['report_contract']['falsifier_required_top_level_fields'])
			self.assertTrue(req_fields.issubset(help_doc['minimal_example']))
			self.assertTrue(req_fields.issubset(json.loads(example_raw)))
	# @used-by :mod:`unittest`
	def test_02_recovery_exemptions_cygwin_pwsh_utf8_and_stall_circuit_denial_isolation(self) -> None:
		from Df.Harness.Gate.RecoveryExemptionPolicy import RecoveryExemptionPolicy
		from Df.Harness.Gate.StallCircuitGate import StallCircuitGate
		from Df.Harness.Gate.StallCircuitState import StallCircuitState
		from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder
		cid, tk = ('22222222-2222-4222-8222-222222222202', 'b' * 40)
		with tempfile.TemporaryDirectory() as td:
			env = _seed_handoff_client_turn(Path(td), cid, tk)
			target, payload = (env['target'], env['payload'])
			clean_cmds = (
				f'python "C:/work/demo/\u2c0f/\u227b/\u2655/\u26ef/scripts/harness.py" answer-prepare "{target.as_posix()}" --response-file "{(target / "\ua616/data/scratch/blocked-k1.md").as_posix()}" --blocked-report --consume-input',
				f'python "C:/work/demo/\u2c0f/\u227b/\u2655/\u26ef/scripts/harness.py" recover-checkpoint "{target.as_posix()}" --conversation {cid}',
			)
			for cmd in clean_cmds:
				self.assertTrue(RecoveryExemptionPolicy.is_recovery_exempt('run_command', {'CommandLine': cmd}), cmd)
			for rel in ('\ua616/data/scratch/blocked-k1.md', '\ua616/data/continuation.md'):
				self.assertTrue(RecoveryExemptionPolicy.is_recovery_exempt('write_file', {'Path': str(target / rel)}), rel)
			for bad_cmd in (f'{clean_cmds[0]}; echo hi', f'{clean_cmds[0]} && echo hi', f'python "$(echo harness.py)" answer-prepare "{target.as_posix()}"'):
				self.assertFalse(RecoveryExemptionPolicy.is_recovery_exempt('run_command', {'CommandLine': bad_cmd}), bad_cmd)
			gate = StallCircuitGate()
			for _ in range(StallCircuitState.MAX_CONSECUTIVE_IDENTICAL_DENIALS):
				gate.record_outcome('edit_file', {'Path': str(target / '\ua616/KB/note.md')}, payload, {'decision': 'deny', 'reason': 'REJECTED (EXEC-2-TDD-GATE): Missing Red test'})
			self.assertIsNotNone(gate.check('edit_file', {'Path': str(target / '\ua616/KB/note.md')}, payload))
			for rel in ('\ua616/data/scratch/blocked-k1.md', '\ua616/data/continuation.md'):
				self.assertIsNone(gate.check('write_file', {'Path': str(target / rel)}, payload), rel)
			for cmd in clean_cmds:
				self.assertIsNone(gate.check('run_command', {'CommandLine': cmd}, payload), cmd)
			stall_path = StallCircuitState(env['t_turns'], tk, cid).state_path
			self.assertEqual(StallCircuitState.MAX_CONSECUTIVE_IDENTICAL_DENIALS, json.loads(stall_path.read_text(encoding='utf-8'))['consecutive_denials'])
			TurnTelemetryRecorder.record_allowed_step_telemetry('write_file', {'Path': str(target / '\ua616/KB/note.md')}, payload)
			self.assertEqual(StallCircuitState.MAX_CONSECUTIVE_IDENTICAL_DENIALS, json.loads(stall_path.read_text(encoding='utf-8'))['consecutive_denials'])
	# @used-by :mod:`unittest`
	def test_03_upwork_150_plus_calls_rework_round_and_probe_error_hydration_e2e(self) -> None:
		from Df.Harness.Completion.BudgetEvaluator import BudgetEvaluator
		from Df.Harness.Gate.StallCircuitGate import StallCircuitGate
		from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder
		from Df.Harness.Review.PackagePreparer import PackagePreparer
		from Df.Harness.Review.PromptBiasSpecification import PromptBiasSpecification
		from Df.Harness.Review.ReportValidator import ReportValidator
		cid, tk = ('33333333-3333-4333-8333-333333333303', 'c' * 40)
		with tempfile.TemporaryDirectory() as td:
			base = Path(td)
			env = _seed_handoff_client_turn(base, cid, tk)
			target, payload = (env['target'], env['payload'])
			gate = StallCircuitGate()
			for idx in range(155):
				args = {'Path': str(target / f'\ua616/KB/stage_{idx % 7}.md')}
				self.assertIsNone(gate.check('write_file', args, payload))
				gate.record_outcome('write_file', args, payload, {'decision': 'allow'})
				TurnTelemetryRecorder.record_allowed_step_telemetry('write_file', args, payload)
			budget_doc = json.loads((env['t_turns'] / f'{tk}-budget.json').read_text(encoding='utf-8'))
			self.assertEqual(155, budget_doc['tool_step_count'])
			ev = BudgetEvaluator(target, {'compaction': {'checkpoint_steps': [10, 20, 30]}, 'delegation': {'tool_step_count': 155}, 'touched_files': [], 'turn_id': f'ag-{cid}-0'}).run()
			self.assertTrue(ev['client_artifacts_scoped'])
			self.assertFalse(ev['graceful_checkpoint_required'])
			self.assertIsNone(ev['max_tool_steps'])
			self.assertIsNone(ev['max_checkpoints'])
			proj, spec = _seed_probe_review_project(base, 'https://gw.example.test/checkout')
			pkg1 = PackagePreparer(proj, 'parent-e2e', spec, 'Gateway timed out on [gw.example.test](https://gw.example.test/checkout) (`tcp_timeout`).  \n').prepare()
			self.assertEqual([], PromptBiasSpecification('upwork').issues((proj / pkg1['reviewer_prompt']).read_text(encoding='utf-8')))
			self.assertIn('tcp_timeout', json.dumps(pkg1['evidence_memento']))
			doc1 = {**json.loads((proj / pkg1['package']).read_text(encoding='utf-8')), 'package': pkg1['package'], 'package_sha256': pkg1['package_sha256']}
			self.assertEqual([], ReportValidator(doc1, require_envelope=True).validate(_build_falsifier_verdict(doc1, result='needs_changes')))
			pkg2 = PackagePreparer(proj, 'parent-e2e', spec, 'Single checkout endpoint [gw.example.test](https://gw.example.test/checkout): Gateway timed out with `tcp_timeout`.  \n').prepare()
			doc2 = {**json.loads((proj / pkg2['package']).read_text(encoding='utf-8')), 'package': pkg2['package'], 'package_sha256': pkg2['package_sha256']}
			self.assertEqual([], ReportValidator(doc2, require_envelope=True).validate(_build_falsifier_verdict(doc2, result='approved')))
	# @used-by :mod:`unittest`
	def test_04_cold_subprocess_pre_tool_use_module_count_and_latency_on_handoff(self) -> None:
		cid, tk = ('44444444-4444-4444-8444-444444444404', 'd' * 40)
		with tempfile.TemporaryDirectory() as td:
			env = _seed_handoff_client_turn(Path(td), cid, tk)
			target, launcher = (env['target'], env['launcher'])
			hook_payload = {'conversationId': cid, 'cwd': str(launcher), 'toolArgs': {'Content': '# Note\n\nSaved observation.  \n', 'Overwrite': True, 'Path': str(target / '\ua616/KB/note.md')}, 'toolName': 'write_file', 'transcriptPath': str(env['payload']['transcriptPath'])}
			probe_code = (
				'import json, sys\n'
				f'sys.path.insert(0, {str(SCRIPTS)!r})\n'
				'import check_rules_and_server_gate as hook\n'
				f'res = hook._evaluate_payload(json.loads({json.dumps(hook_payload)!r}))\n'
				'heavy = [m for m in sys.modules if m.startswith(("agent_tools.completion", "agent_tools.review", "Df.Harness.Review.PackagePreparer"))]\n'
				'print(json.dumps({"decision": res.get("decision"), "heavy": heavy, "modules": len(sys.modules)}))\n'
			)
			probe = json.loads(subprocess.run([sys.executable, '-I', '-c', probe_code], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30, check=True).stdout.strip())
			self.assertEqual('allow', probe['decision'], probe)
			self.assertEqual([], probe['heavy'], probe)
			self.assertLess(probe['modules'], 175, probe)
			raw_in = json.dumps(hook_payload, ensure_ascii=False)
			run_env = {**os.environ, 'HARNESS_TEST_NO_FSYNC': '1', 'PYTHONIOENCODING': 'utf-8'}
			durations: list[float] = []
			for _ in range(3):
				t0 = time.perf_counter()
				proc = subprocess.run([sys.executable, str(SCRIPTS / 'check_rules_and_server_gate.py')], input=raw_in, cwd=str(launcher), env=run_env, capture_output=True, text=True, encoding='utf-8', timeout=30, check=True)
				durations.append(time.perf_counter() - t0)
				self.assertEqual('allow', json.loads(proc.stdout).get('decision'), proc.stdout)
			self.assertLess(statistics.median(durations), 2.0, durations)
if '__main__' == __name__:
	unittest.main()
