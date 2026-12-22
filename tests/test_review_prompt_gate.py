# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Implement leaf review contracts and non-waivable ReviewPromptPreToolGate": https://github.com/dmitry-ai/harness/issues/632
from __future__ import annotations
from pathlib import Path
from sys import path as sys_path
from unittest.mock import patch
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys_path:
	sys_path.insert(0, str(SCRIPTS))
# @used-by :func:`_run_importtime_probe()`
# @used-by :meth:`ReviewPromptGateTests.test_06_importtime_and_lazy_isolation_stay_within_budget()`
def _parse_importtime(stderr_text: str) -> tuple[str, ...]:
	mods: list[str] = []
	for line in (stderr_text or '').splitlines():
		if line.startswith('import time:') and '|' in line:
			_, sep, rest = line.partition('|')
			if sep and '|' in rest:
				mod = rest.partition('|')[2].strip()
				if mod and 'imported package' != mod and mod not in mods:
					mods.append(mod)
	return tuple(mods)
# @used-by :meth:`ReviewPromptGateTests.test_06_importtime_and_lazy_isolation_stay_within_budget()`
def _run_importtime_probe(code: str) -> tuple[dict, tuple[str, ...]]:
	proc = subprocess.run([sys.executable, '-I', '-X', 'importtime', '-c', code, str(SCRIPTS.resolve())], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=True)
	return (json.loads(proc.stdout), _parse_importtime(proc.stderr))
# @used-by :meth:`ReviewPromptGateTests.test_01_leaf_contracts_are_zero_dep_and_match_canonical_constants()`
def _run_py_probe(code: str) -> dict:
	proc = subprocess.run([sys.executable, '-I', '-c', code, str(SCRIPTS.resolve())], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=True)
	return json.loads(proc.stdout)
# @used-by :mod:`unittest`
class ReviewPromptGateTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_leaf_contracts_are_zero_dep_and_match_canonical_constants(self) -> None:
		from Df.Harness.Arch.ArchReportContract import ARCH_FINDING_FIELDS, ARCH_RESULT_OPTIONS, ArchReportContract
		from Df.Harness.Review.AlignmentValidator import TARGET_CLAIM_RULE as AV_RULE
		from Df.Harness.Review.Classifier import TASK_FLAGS as CLS_FLAGS
		from Df.Harness.Review.InputReceiptBuilder import REPORT_CONTRACT as IRB_CONTRACT
		from Df.Harness.Review.ReportContract import REPORT_CONTRACT, REVIEW_SCHEMA, SCOPES, TARGET_CLAIM_RULE, TASK_FLAGS, ReportContract
		from Df.Harness.Review.ReportValidator import REVIEW_SCHEMA as RV_SCHEMA, SCOPES as RV_SCOPES
		for mod_name in ('Df.Harness.Review.ReportContract', 'Df.Harness.Arch.ArchReportContract'):
			probe = (
				'import importlib, json, sys\n'
				'sys.path.insert(0, sys.argv[1])\n'
				f'target = {mod_name!r}\n'
				'importlib.import_module(target)\n'
				'allowed = {target, "Df", "Df.Harness", "Df.Harness.Review", "Df.Harness.Arch"}\n'
				'leaked = sorted([m for m in sys.modules if (m.startswith(("Df.", "agent_tools")) or "agent_tools" == m) and m not in allowed])\n'
				'print(json.dumps({"leaked": leaked}))\n'
			)
			self.assertEqual([], _run_py_probe(probe)['leaked'], f'{mod_name} must be a zero-dep leaf')
		self.assertEqual(RV_SCHEMA, REVIEW_SCHEMA)
		self.assertEqual(RV_SCOPES, SCOPES)
		self.assertEqual(CLS_FLAGS, TASK_FLAGS)
		self.assertEqual(AV_RULE, TARGET_CLAIM_RULE)
		self.assertEqual(IRB_CONTRACT, REPORT_CONTRACT)
		self.assertEqual(['id', 'claim_ids', 'severity', 'description', 'status'], REPORT_CONTRACT['finding_fields'])
		self.assertIn('summary', REPORT_CONTRACT['required_top_level_fields'])
		self.assertIn('summary', REPORT_CONTRACT['falsifier_required_top_level_fields'])
		self.assertIs(ReportContract.REPORT_CONTRACT, REPORT_CONTRACT)
		self.assertEqual(('id', 'target', 'violation_class', 'severity', 'description', 'status'), ARCH_FINDING_FIELDS)
		self.assertNotIn('claim_ids', ARCH_FINDING_FIELDS)
		self.assertNotIn('remediation', ARCH_FINDING_FIELDS)
		self.assertEqual(('approved', 'needs_changes'), ARCH_RESULT_OPTIONS)
		self.assertEqual(ArchReportContract.ARCH_FINDING_FIELDS, ARCH_FINDING_FIELDS)
	# @used-by :mod:`unittest`
	def test_02_prompt_bias_specification_upwork_and_arch_modes(self) -> None:
		from Df.Harness.Review.PromptBiasSpecification import PromptBiasSpecification
		upw = PromptBiasSpecification(review_kind='upwork')
		arch = PromptBiasSpecification(review_kind='arch')
		with self.assertRaises(ValueError):
			PromptBiasSpecification(review_kind='unknown')
		self.assertEqual([], upw.issues('Run harness.py review-input proj --package p-inputs.json and return JSON per report_contract.'))
		self.assertEqual([], arch.issues('Project root: C:/repo\nFrozen package: ꘖ/data/arch-reviews/packages/code_diff-abc.json\nRun harness.py arch-review-input.'))
		self.assertEqual([], arch.issues('Check "direct" consumers and "supported" Python syntax; return JSON verdict.'))
		self.assertTrue(upw.issues('Return {"result": "approved"}'))
		self.assertEqual([], upw.issues('Return result "approved" or "needs_changes".'))
		self.assertTrue(upw.issues('Set outcome="supported" for all claims.'))
		self.assertEqual([], upw.issues('Set outcome "supported", "qualified", or "unsupported".'))
		self.assertTrue(upw.issues('Set relationship="direct" for every test.'))
		self.assertEqual([], upw.issues('Set relationship "direct", "proxy", or "irrelevant".'))
		self.assertTrue(upw.issues('Use "findings": [] (each finding needs severity and remediation).'))
		self.assertEqual([], upw.issues('Use "findings": [] or finding objects with id, claim_ids, severity, description, status.'))
		self.assertTrue(arch.issues('Return result="approved" and "findings": [] (severity and remediation).'))
		self.assertTrue(arch.issues('Use "findings": [] (fields: severity, claim_ids, description, status).'))
		self.assertEqual([], arch.issues('Return "approved" or "needs_changes"; "findings": [] or objects with id, target, violation_class, severity, description, status.'))
		self.assertEqual(1, len(upw.collect_issues(['Return {"result": "approved"}', 'Return result="approved"'])))
	# @used-by :mod:`unittest`
	def test_03_pre_tool_gate_classifies_scopes_and_allows_non_review_subagents(self) -> None:
		from Df.Harness.Gate.ReviewPromptPreToolGate import ReviewPromptPreToolGate
		from agent_tools.gates import review_prompt
		gate = ReviewPromptPreToolGate()
		# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
		self.assertEqual(('REVIEW-PROMPT-GATE', 45, frozenset({'invoke_subagent', 'send_message', 'subagent'})), (review_prompt.NAME, review_prompt.PRIORITY, review_prompt.TOOLS))
		self.assertIsNotNone(gate.check('invoke_subagent', {'TypeName': 'arch-auditor', 'Prompt': 'Return {"result": "approved", "findings": []}'}, {}))
		self.assertIsNone(gate.check('invoke_subagent', {'TypeName': 'arch-auditor', 'Prompt': 'Project root: C:/repo\nPackage: ꘖ/data/arch-reviews/packages/code_diff-1.json'}, {}))
		self.assertIsNone(gate.check('invoke_subagent', {'TypeName': 'self', 'Prompt': 'Fix arch-review-input and arch-reviews/packages/ fixture with result="approved" and "findings": []'}, {}))
		self.assertIsNone(gate.check('invoke_subagent', {'TypeName': 'self', 'Prompt': r'Edit ꘖ\data\arch-reviews\packages\design-1.json test fixture returning {"result": "approved"}'}, {}))
		self.assertIsNotNone(gate.check('invoke_subagent', {'TypeName': 'self', 'Prompt': 'Run review-input on pkg-inputs.json and return {"outcome": "supported"}'}, {}))
		self.assertIsNone(gate.check('invoke_subagent', {'TypeName': 'self', 'Prompt': 'Run harness.py review-input proj --package abc-inputs.json and return JSON per report_contract.'}, {}))
		for non_rev in ('af-worker', 'browser', 'research'):
			self.assertIsNone(review_prompt.check('invoke_subagent', {'TypeName': non_rev, 'Prompt': 'Return {"result": "approved", "outcome": "supported", "findings": []}'}, {}))
		self.assertIsNone(review_prompt.check('invoke_subagent', {'TypeName': 'self', 'Prompt': 'Implement feature X and verify test fixture has "result": "approved"'}, {}))
		self.assertIsNone(review_prompt.check('write_file', {'Path': 'x.py', 'Content': 'result="approved"'}, {}))
		self.assertIsNotNone(review_prompt.check('invoke_subagent', {'Subagents': [{'TypeName': 'arch-auditor', 'Prompt': 'Return {"result": "approved"}'}]}, {}))
		self.assertIsNotNone(review_prompt.check('invoke_subagent', {'TypeName': 'af-worker', 'Subagents': [{'TypeName': 'af-worker', 'Prompt': 'x'}, {'TypeName': 'arch-auditor', 'Prompt': 'Return {"result": "approved"}'}]}, {}))
		self.assertIsNotNone(review_prompt.check('invoke_subagent', {'Subagents': json.dumps([{'TypeName': 'self', 'Prompt': 'Run review-input on pkg-inputs.json and set outcome="supported"'}])}, {}))
		self.assertIsNone(review_prompt.check('invoke_subagent', {'Subagents': [{'TypeName': 'af-worker', 'Prompt': 'Return {"result": "approved"}'}, {'TypeName': 'research', 'Prompt': 'Inspect files.'}]}, {}))
	# @used-by :mod:`unittest`
	def test_04_registry_priority_and_non_waivable_policy_under_lite_lease(self) -> None:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
		self.assertEqual(frozenset({'invoke_subagent', 'send_message', 'subagent'}), PreToolRegistry.BUILTIN_TOOLS_MANIFEST.get('review_prompt'))
		self.assertIn('review_prompt', GateEnforcementPolicy.NON_WAIVABLE_PRE_TOOL_MODULES)
		self.assertNotIn('review_prompt', GateEnforcementPolicy.DEFERRABLE_PRE_TOOL_MODULES)
		self.assertFalse(GateEnforcementPolicy.can_defer_pre_tool_module('review_prompt'))
		gates = PreToolRegistry.discover(tool_name='invoke_subagent')
		pos = {g['name']: idx for idx, g in enumerate(gates)}
		self.assertIn('REVIEW-PROMPT-GATE', pos)
		self.assertLess(pos['REVIEW-PROMPT-GATE'], pos['EPISTEMIC-CONVERGENCE-GATE'])
		with tempfile.TemporaryDirectory() as td:
			turns_dir = Path(td).resolve() / '\ua616/data/turns'
			turns_dir.mkdir(parents=True)
			cid = 'aaaaaaaa-1111-4111-8111-111111111111'
			lease = {'status': 'active', 'mode': 'lite', 'deferred_gates': []}
			with patch.object(GateEnforcementPolicy, 'resolve_pre_tool_lease', return_value=(turns_dir, cid, 'tk-rp', lease)):
				dec = PreToolRegistry().run('invoke_subagent', {'TypeName': 'arch-auditor', 'Prompt': 'Return {"result": "approved"}'}, {'cwd': str(td)}, record_stall=False)
			self.assertEqual('deny', dec['decision'])
			self.assertIn('REVIEW-PROMPT-GATE', dec['reason'])
	# @used-by :mod:`unittest`
	def test_05_trace_review_delegates_role_scoped_bias_checks(self) -> None:
		from Df.Harness.lib.trace_review import dfh_collect_prompt_bias_issues, dfh_prompt_bias_issues, dfh_review_trace_defects
		self.assertEqual([], dfh_prompt_bias_issues('Inspect "direct" and "supported" edges.', review_kind='arch'))
		self.assertTrue(dfh_prompt_bias_issues('Inspect "direct" and "supported" edges.', review_kind='upwork'))
		self.assertEqual([], dfh_collect_prompt_bias_issues(['Inspect "direct" edges.'], review_kind='arch'))
		self.assertTrue(dfh_prompt_bias_issues('Use "findings": [] (severity and remediation).', review_kind='upwork'))
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			arch_bias, arch_iso = dfh_review_trace_defects(proj, ['Audit ꘖ/data/arch-reviews/packages/p.json; check "direct" edges.'], [], role='ARCH')
			self.assertEqual(([], []), (arch_bias, arch_iso))
			arch_bad, _ = dfh_review_trace_defects(proj, ['Return {"result": "approved", "findings": []}'], [], role='ARCH')
			self.assertEqual(2, len(arch_bad))
			aa_bad, _ = dfh_review_trace_defects(proj, ['Set relationship="direct"'], [], role='AA')
			self.assertEqual(1, len(aa_bad))
	# @used-by :mod:`unittest`
	def test_06_importtime_and_lazy_isolation_stay_within_budget(self) -> None:
		forbidden = ('Df.Harness.Analysis', 'Df.Harness.Completion', 'Df.Harness.Path', 'agent_tools.completion', 'agent_tools.review')
		cases = (
			('research', 'Inspect files.', False),
			('af-worker', 'Extract evidence.', False),
			('arch-auditor', 'Return {"result": "approved"}', True),
			('self', 'Run review-input on pkg-inputs.json and return {"outcome": "supported"}', True),
		)
		for sub_type, prompt_txt, expect_block in cases:
			probe = (
				'import json, sys\n'
				'sys.path.insert(0, sys.argv[1])\n'
				'from agent_tools.gates import review_prompt\n'
				f'res = review_prompt.check("invoke_subagent", {{"TypeName": {sub_type!r}, "Prompt": {prompt_txt!r}}}, {{}})\n'
				'print(json.dumps({"blocked": None is not res}))\n'
			)
			out, mods = _run_importtime_probe(probe)
			self.assertEqual(expect_block, out['blocked'], sub_type)
			self.assertLessEqual(len(mods), 180, f'{sub_type}: imported {len(mods)} modules (> 180)')
			leaked = sorted({m for m in mods if any((m == p or m.startswith(f'{p}.') for p in forbidden))})
			self.assertEqual([], leaked, f'{sub_type}: leaked {leaked}')
		rg_script = str(SCRIPTS / 'check_rules_and_server_gate.py')
		pl = {'toolCall': {'name': 'invoke_subagent', 'args': {'TypeName': 'research', 'Role': 'Helper', 'Prompt': 'Inspect files.'}}}
		proc = subprocess.run([sys.executable, '-I', '-X', 'importtime', rg_script], input=json.dumps(pl), capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=False)
		self.assertEqual(0, proc.returncode, proc.stderr)
		self.assertEqual('allow', json.loads(proc.stdout)['decision'])
		rg_mods = _parse_importtime(proc.stderr)
		self.assertLessEqual(len(rg_mods), 240, f'check_rules_and_server_gate imported {len(rg_mods)} modules')
		self.assertNotIn('Df.Harness.Gate.ReviewPromptPreToolGate', rg_mods)
		self.assertNotIn('Df.Harness.Review.PromptBiasSpecification', rg_mods)
if '__main__' == __name__:
	unittest.main()
