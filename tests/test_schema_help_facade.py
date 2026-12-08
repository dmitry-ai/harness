# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Expand SchemaHelp facade to eight workflow topics and align review template": https://github.com/dmitry-ai/harness/issues/638
from __future__ import annotations
from argparse import Namespace
from pathlib import Path
from sys import path as _SYS_PATH
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in _SYS_PATH:
	_SYS_PATH.insert(0, str(SCRIPTS))
EXPECTED_TOPICS = ('analysis', 'blocked-report', 'experiment', 'experiment-run', 'question', 'question-finish', 'review', 'stage')
# @used-by :meth:`SchemaHelpFacadeTests.test_01_topics_cli_choices_and_lazy_startup_isolation()`
# @used-by :meth:`SchemaHelpFacadeTests.test_03_review_topic_leaf_import_isolation_and_prompt_bias_zero()`
def _run_probe(code: str) -> dict:
	proc = subprocess.run([sys.executable, '-I', '-c', code, str(SCRIPTS.resolve())], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=True)
	return json.loads(proc.stdout)
class SchemaHelpFacadeTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_topics_cli_choices_and_lazy_startup_isolation(self) -> None:
		from Df.Harness.Analysis.SchemaHelp import SchemaHelp
		from Df.Harness.lib import cli_registry_defs as rdefs
		self.assertEqual(EXPECTED_TOPICS, SchemaHelp.TOPICS)
		rdefs.dfh_ensure_builtin_plugins(target_cmd='schema-help')
		topic_spec = dict(rdefs.REGISTRY['schema-help']['specs'])['topic']
		self.assertEqual(SchemaHelp.TOPICS, tuple(topic_spec['choices']))
		with self.assertRaises(ValueError) as ctx:
			SchemaHelp('unknown-topic').payload()
		for topic in EXPECTED_TOPICS:
			self.assertIn(topic, str(ctx.exception))
		code = (
			'import io, json, sys\n'
			'from contextlib import redirect_stdout\n'
			'sys.path.insert(0, sys.argv[1])\n'
			'from agent_tools.harness_cli import main\n'
			'buf = io.StringIO()\n'
			'rc = -1\n'
			'try:\n'
			'\twith redirect_stdout(buf):\n'
			'\t\tmain(["schema-help", "--help"])\n'
			'except SystemExit as se:\n'
			'\trc = int(se.code or 0)\n'
			'leaked = [m for m in ("Df.Harness.Analysis.SchemaHelp", "Df.Harness.lib.cli_registry_handlers") if m in sys.modules]\n'
			'print(json.dumps({"rc": rc, "leaked": leaked, "help": buf.getvalue()}))\n'
		)
		out = _run_probe(code)
		self.assertEqual(0, out['rc'])
		self.assertEqual([], out['leaked'])
		for topic in EXPECTED_TOPICS:
			self.assertIn(topic, out['help'])
	# @used-by :mod:`unittest`
	def test_02_all_eight_topics_contract_and_text_formatting(self) -> None:
		from Df.Harness.Experiment.RequirementValidator import RequirementValidator
		from agent_tools.cli_registry import execute_registered
		from agent_tools.schema_help import format_schema_help_text
		for topic in EXPECTED_TOPICS:
			handled, res, code = execute_registered(Namespace(command='schema-help', topic=topic, format='json'))
			self.assertTrue(handled, topic)
			self.assertEqual(0, code, topic)
			self.assertTrue(res['valid'], topic)
			self.assertEqual(topic, res['topic'])
			self.assertIsInstance(res['schema_version'], int)
			for key in ('commands', 'required_fields', 'enums', 'common_pitfalls', 'minimal_example'):
				self.assertTrue(res.get(key), f'{topic}: empty {key}')
			rendered = format_schema_help_text(res)
			self.assertIn(f'Schema Help: {topic}', rendered)
		exp_issues = RequirementValidator([{'id': 'R-1'}]).issues()
		self.assertTrue(any(('schema-help experiment' in item for item in exp_issues)))
	# @used-by :mod:`unittest`
	def test_03_review_topic_leaf_import_isolation_and_prompt_bias_zero(self) -> None:
		from Df.Harness.Analysis.SchemaHelp import SchemaHelp
		from Df.Harness.Review.ReportContract import REPORT_CONTRACT, REVIEW_SCHEMA, SCOPES, TASK_FLAGS
		from Df.Harness.lib.trace_review import dfh_prompt_bias_issues
		code = (
			'import json, sys\n'
			'sys.path.insert(0, sys.argv[1])\n'
			'from Df.Harness.Analysis.SchemaHelp import SchemaHelp\n'
			'pay = SchemaHelp("review").payload()\n'
			'loaded = sorted(m for m in sys.modules if m.startswith("Df.Harness.Review."))\n'
			'print(json.dumps({"loaded": loaded, "ver": pay["schema_version"]}))\n'
		)
		out = _run_probe(code)
		self.assertEqual(['Df.Harness.Review.ReportContract'], out['loaded'])
		self.assertEqual(REVIEW_SCHEMA, out['ver'])
		pay = SchemaHelp('review').payload()
		self.assertEqual(REPORT_CONTRACT['falsifier_required_top_level_fields'], pay['required_fields']['falsifier_report'])
		self.assertEqual(REPORT_CONTRACT['required_top_level_fields'], pay['required_fields']['standard_report'])
		self.assertIn('summary', pay['required_fields']['falsifier_report'])
		self.assertIn('summary', pay['required_fields']['standard_report'])
		self.assertEqual(sorted(TASK_FLAGS), pay['enums']['task_flags'])
		self.assertEqual(list(SCOPES), pay['enums']['scope'])
		ex = pay['minimal_example']
		self.assertEqual(set(REPORT_CONTRACT['falsifier_required_top_level_fields']), set(ex.keys()))
		self.assertIn('approved', ex['result'])
		self.assertIn('needs_changes', ex['result'])
		self.assertEqual(REPORT_CONTRACT['disproved_claim_fields'], list(ex['disproved_claims'][0].keys()))
		self.assertEqual(REPORT_CONTRACT['finding_fields'], list(ex['findings'][0].keys()))
		self.assertEqual([], dfh_prompt_bias_issues(json.dumps(ex, ensure_ascii=False)))
		self.assertEqual([], dfh_prompt_bias_issues(json.dumps(pay, ensure_ascii=False)))
		tpl_raw = (WT_ROOT / 'skills/upwork-init/references/review.example.json').read_text(encoding='utf-8')
		self.assertEqual([], dfh_prompt_bias_issues(tpl_raw))
		tpl = json.loads(tpl_raw)
		self.assertEqual(set(REPORT_CONTRACT['falsifier_required_top_level_fields']), set(tpl.keys()))
		self.assertEqual(REVIEW_SCHEMA, tpl['schema_version'])
		self.assertEqual(list(SCOPES), tpl['scope'])
		self.assertIn('approved', tpl['result'])
		self.assertIn('needs_changes', tpl['result'])
		self.assertEqual(REPORT_CONTRACT['disproved_claim_fields'], list(tpl['disproved_claims'][0].keys()))
		self.assertEqual(REPORT_CONTRACT['finding_fields'], list(tpl['findings'][0].keys()))
	# @used-by :mod:`unittest`
	def test_04_blocked_report_topic_matches_owner_and_roundtrips(self) -> None:
		from Df.Harness.Analysis.SchemaHelp import SchemaHelp
		from Df.Harness.lib import blocked_report_ops as bops
		from Df.Harness.lib.path_resolve import dfh_project_paths
		pay = SchemaHelp('blocked-report').payload()
		pats = pay['enums']['forbidden_patterns']
		self.assertEqual(bops._FORBIDDEN_BLOCKED_REPORT_RE.pattern, pats['rotation_or_budget'])
		self.assertEqual(bops._CLIENT_HM_CLAIM_RE.pattern, pats['client_hm_claims'])
		self.assertEqual(bops._HM_CLAIM_RE.pattern, pats['generic_hm_claims'])
		self.assertEqual(bops._STAGE_HEADING_RE.pattern, pats['stage_headings'])
		pitfalls_txt = '\n'.join(pay['common_pitfalls'])
		self.assertIn('REVIEW-3', pitfalls_txt)
		self.assertIn('#629', pitfalls_txt)
		self.assertIn('continuation.md', pitfalls_txt)
		self.assertIn('answer-<turn_key>.md', pitfalls_txt)
		ex = pay['minimal_example']
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			pp = dfh_project_paths(root, exact_root=True)
			pp.continuation_md.parent.mkdir(parents=True, exist_ok=True)
			pp.continuation_md.write_text(ex['continuation_markdown'], encoding='utf-8')
			self.assertEqual([], bops.dfh_blocked_report_issues(pp, ex['response_markdown'], workflow_exists=True, is_finalized=False))
	# @used-by :mod:`unittest`
	def test_05_experiment_run_and_question_topics_match_owners(self) -> None:
		from Df.Harness.Analysis.SchemaHelp import SchemaHelp
		from Df.Harness.Experiment.PlanPreparer import PlanPreparer
		from Df.Harness.Experiment.RequirementValidator import METHODS, RequirementValidator, STATUSES
		from Df.Harness.Experiment.RunRecorder import _OWNED_KEYS
		from Df.Harness.Experiment.RunValidator import RunValidator
		from Df.Harness.lib.research import dfh_request_context
		run_pay = SchemaHelp('experiment-run').payload()
		self.assertTrue(any(('record-experiment' in c for c in run_pay['commands'])))
		self.assertEqual(list(STATUSES), run_pay['enums']['statuses'])
		self.assertEqual(sorted(RunValidator.CONTEXT_FIELDS), run_pay['enums']['context_fields'])
		self.assertEqual(sorted(RunValidator.MODE_PATTERNS), run_pay['enums']['verified_session_modes'])
		self.assertEqual(sorted((*RunValidator.MODE_PATTERNS, 'unknown')), run_pay['enums']['session_modes'])
		run_ex = run_pay['minimal_example']
		self.assertEqual('Evidence/Experiments/Plans/<plan-digest>/plan.json', run_ex['plan'])
		self.assertIn(run_ex['conditions']['session']['mode'], run_pay['enums']['session_modes'])
		self.assertIsInstance(dfh_request_context(run_ex['conditions']), dict)
		for mode in run_pay['enums']['session_modes']:
			self.assertEqual(mode, dfh_request_context({'session': {'mode': mode}})['session']['mode'])
		self.assertEqual(list(_OWNED_KEYS), run_pay['required_fields']['recorder_owned_forbidden_in_spec'])
		for field in ('plan', 'plan_sha256', 'status', 'actual_result', 'actual_steps', 'conditions', 'artifacts', 'limitation'):
			self.assertIn(field, run_ex)
		for owned in _OWNED_KEYS:
			self.assertNotIn(owned, run_ex)
		q_pay = SchemaHelp('question').payload()
		self.assertTrue(any(('question-add' in c for c in q_pay['commands'])))
		self.assertEqual(list(METHODS), q_pay['enums']['requirement_methods'])
		q_ex = q_pay['minimal_example']
		for field in ('id', 'question', 'impact', 'done_when', 'inputs', 'outputs', 'requirements'):
			self.assertIn(field, q_ex)
		self.assertEqual([], RequirementValidator(q_ex['requirements']).issues())
		with tempfile.TemporaryDirectory() as td:
			prepared = PlanPreparer(Path(td).resolve(), q_ex['requirements'][0]).prepare_plan()
			self.assertRegex(prepared['plan'], r'^Evidence/Experiments/Plans/[0-9a-f]{64}/plan\.json$')
	# @used-by :mod:`unittest`
	def test_06_question_finish_and_stage_topics_match_owners(self) -> None:
		from Df.Harness.Analysis.SchemaHelp import SchemaHelp
		from Df.Harness.Experiment.RequirementValidator import STATUSES
		from Df.Harness.Workflow.StageCompleter import STAGES
		qf_pay = SchemaHelp('question-finish').payload()
		self.assertTrue(any(('question-finish' in c for c in qf_pay['commands'])))
		self.assertEqual(list(STATUSES), qf_pay['enums']['result_statuses'])
		self.assertEqual(['requirement_id', 'experiment', 'experiment_sha256', 'status'], qf_pay['required_fields']['result_item'])
		qf_item = qf_pay['minimal_example']['results_payload'][0]
		for field in ('requirement_id', 'experiment', 'experiment_sha256', 'status', 'limitation'):
			self.assertIn(field, qf_item)
		st_pay = SchemaHelp('stage').payload()
		self.assertTrue(any(('harness.py stage ' in c for c in st_pay['commands'])))
		self.assertEqual(list(STAGES), st_pay['enums']['stages'])
		self.assertEqual(['stage', 'inputs', 'outputs', 'note'], st_pay['required_fields']['engine_params'])
		self.assertIn(st_pay['minimal_example']['stage'], STAGES)
		for forbidden in ('\ua616/data/workflow.json', '\ua616/data/rendered.json', '\ua616/KB/Progress.md'):
			self.assertIn(forbidden, st_pay['required_fields']['forbidden_proof_paths'])
if '__main__' == __name__:
	unittest.main()
