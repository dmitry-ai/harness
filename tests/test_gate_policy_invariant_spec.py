# 2026-12-09 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-09 "Implement GatePolicyInvariantSpecification and wire into StagedGates": https://github.com/dmitry-ai/harness/issues/644
from __future__ import annotations
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :func:`_seed_policy_repo()`
# @used-by :meth:`GatePolicyInvariantSpecTests.test_04_git_index_isolation_and_staged_gates_integration()`
def _git(repo: Path, *args: str) -> str:
	proc = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=True)
	return (proc.stdout or '').strip()
# @used-by :meth:`GatePolicyInvariantSpecTests.test_04_git_index_isolation_and_staged_gates_integration()`
def _seed_policy_repo(base: Path) -> Path:
	repo = base / 'policy_repo'
	repo.mkdir(parents=True)
	_git(repo, 'init', '-b', 'main')
	_git(repo, 'config', 'user.email', 'test@example.com')
	_git(repo, 'config', 'user.name', 'Test')
	files = {
		'scripts/Df/Harness/Completion/BudgetEvaluator.py': "# 2026-12-09 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nclass BudgetEvaluator:\n\t# @used-by unused\n\tdef run(self) -> dict:\n\t\treturn {'max_tool_steps': None, 'max_checkpoints': None, 'max_window_5h_tool_steps': None, 'graceful_checkpoint_required': False}\n",
		'scripts/Df/Harness/Gate/StallCircuitState.py': "# 2026-12-09 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nclass StallCircuitState:\n\t# @used-by unused\n\tdef check_allowed(self) -> str:\n\t\treturn 'Persist state to continuation.md and exit via answer-prepare --blocked-report.'\n",
		'skills/upwork-init/references/review.example.json': json.dumps({'schema_version': 2, 'review_mode': 'falsifier', 'package': 'p', 'package_sha256': 's', 'scope': ['response'], 'result': 'approved | needs_changes', 'summary': '<summary>', 'disproved_claims': [], 'findings': [{'id': 'F-1', 'claim_ids': ['C-1'], 'severity': 'minor | significant | critical', 'description': '<desc>', 'status': 'open | resolved | rejected'}]}, indent='\t'),
	}
	for rel, content in files.items():
		p = repo / rel
		p.parent.mkdir(parents=True, exist_ok=True)
		p.write_text(content, encoding='utf-8')
	_git(repo, 'add', '.')
	_git(repo, 'commit', '--no-verify', '-m', 'init')
	return repo
# @used-by :mod:`unittest`
class GatePolicyInvariantSpecTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_target_filtering_and_sanctioned_lite_preservation(self) -> None:
		from Df.Harness.Gate.GatePolicyInvariantSpecification import GatePolicyInvariantSpecification
		for tgt in ('scripts/Df/Harness/Gate/StallCircuitState.py', 'scripts/agent_tools/gates/ask_question_gate.py', 'scripts/Df/Harness/Completion/BudgetEvaluator.py', 'scripts/Df/Harness/lib/hook_markdown_ops.py', 'scripts/Df/Harness/Analysis/SchemaHelp.py', 'skills/upwork-init/references/review.example.json', 'scripts/Df/Harness/lib/trace_review.py', 'scripts/Df/Harness/Review/ReviewerPromptBuilder.py'):
			self.assertTrue(GatePolicyInvariantSpecification.is_target(tgt), tgt)
		for skip in ('scripts/Df/Harness/Gate/GatePolicyInvariantSpecification.py', 'tests/test_gate_policy_invariant_spec.py', 'rules/00-scope.md', 'scripts/Df/Harness/Journal/Publisher.py'):
			self.assertFalse(GatePolicyInvariantSpecification.is_target(skip), skip)
		lite_msg = "def msg() -> str:\n\treturn 'Ask user for one-shot lite permission or stay in strict mode.'\n"
		# 2026-12-24 "Retire legacy regex consent and journal opt-out parsers into AspectCatalog": https://github.com/dmitry-ai/harness/issues/874
		# 2026-12-24 "Enforce RefusalBannerSpecification and semantic AskQuestionGate while retiring LitePromptSpecification": https://github.com/dmitry-ai/harness/issues/881
		for sanctioned in ('scripts/Df/Harness/Gate/AskQuestionGate.py', 'scripts/Df/Harness/Gate/LiteOverrideCli.py', 'scripts/Df/Harness/Gate/LiteOverrideStore.py', 'scripts/Df/Harness/Gate/GateEnforcementPolicy.py', 'scripts/agent_tools/gates/ask_question_gate.py'):
			self.assertEqual([], GatePolicyInvariantSpecification.evaluate_source(lite_msg, rel_path=sanctioned), sanctioned)
	# @used-by :mod:`unittest`
	def test_02_rejects_client_volume_ceilings_and_unsolicited_lite_prompts(self) -> None:
		from Df.Harness.Gate.GatePolicyInvariantSpecification import GatePolicyInvariantSpecification
		bad_cases = (
			('scripts/Df/Harness/Completion/BudgetEvaluator.py', "class BudgetEvaluator:\n\tdef run(self):\n\t\treturn {'max_tool_steps': 120, 'graceful_checkpoint_required': False}\n"),
			('scripts/Df/Harness/Completion/BudgetEvaluator.py', "DEFAULT_MAX_TOOL_STEPS = 120\nclass BudgetEvaluator:\n\tpass\n"),
			('scripts/Df/Harness/Completion/BudgetEvaluator.py', "class BudgetEvaluator:\n\tdef run(self):\n\t\treturn {'max_checkpoints': None, 'graceful_checkpoint_required': True}\n"),
			('scripts/Df/Harness/lib/hook_markdown_ops.py', "def dfh_check_turn_budget_gate(root):\n\treturn None\n"),
			('scripts/Df/Harness/Gate/PreToolRegistry.py', "BUILTIN_TOOLS_MANIFEST = {'turn_budget': frozenset({'run_command'})}\n"),
			('scripts/Df/Harness/Gate/GateEnforcementPolicy.py', "DEFERRABLE_PRE_TOOL_MODULES = frozenset({'turn_budget'})\n"),
			('scripts/Df/Harness/Gate/TurnBudgetPreToolGate.py', "class TurnBudgetPreToolGate:\n\tpass\n"),
			('scripts/Df/Harness/Gate/StallCircuitState.py', "def check(k):\n\treturn f'Stalled ({k}); ask the user for one-shot lite permission to bypass.'\n"),
			('scripts/Df/Harness/Gate/WorktreeIsolationGate.py', "MSG = 'Request ' + 'one-shot lite permission' + ' now.'\n"),
			('scripts/Df/Harness/Completion/BudgetEvaluator.py', 'DEFAULT_MAX_TOOL_STEPS: int = 120\n'),
			('scripts/Df/Harness/Gate/PreToolRegistry.py', 'from Df.Harness.Gate.TurnBudgetPreToolGate import TurnBudgetPreToolGate\n'),
			('scripts/Df/Harness/Gate/PreToolRegistry.py', "KEY = 'turn_' + 'budget'\n"),
			('scripts/Df/Harness/Gate/StallCircuitState.py', 'def broken(:\n'),
			('scripts/Df/Harness/Completion/BudgetEvaluator.py', "def f(lim):\n\treturn {'max_tool_steps': lim, 'graceful_checkpoint_required': bool(lim)}\n"),
		)
		for rel, src in bad_cases:
			errs = GatePolicyInvariantSpecification.evaluate_source(src, rel_path=rel)
			self.assertTrue(errs, f'Expected violation for {rel}:\n{src}')
		clean_budget = "class BudgetEvaluator:\n\tdef run(self):\n\t\treturn {'max_tool_steps': None, 'max_checkpoints': None, 'max_window_5h_tool_steps': None, 'graceful_checkpoint_required': False}\n"
		self.assertEqual([], GatePolicyInvariantSpecification.evaluate_source(clean_budget, rel_path='scripts/Df/Harness/Completion/BudgetEvaluator.py'))
		clean_stall = "def check(k):\n\treturn f'Stalled ({k}); write recovery draft to scratch/answer-{k}.md.'\n"
		self.assertEqual([], GatePolicyInvariantSpecification.evaluate_source(clean_stall, rel_path='scripts/Df/Harness/Gate/StallCircuitState.py'))
	# @used-by :mod:`unittest`
	def test_03_rejects_review_template_schema_and_bias_drift(self) -> None:
		from Df.Harness.Gate.GatePolicyInvariantSpecification import GatePolicyInvariantSpecification
		rev_json_rel = 'skills/upwork-init/references/review.example.json'
		bad_jsons = (
			'{invalid json',
			json.dumps({'schema_version': 2, 'review_mode': 'falsifier', 'package': 'p', 'package_sha256': 's', 'scope': ['response'], 'result': 'approved | needs_changes', 'disproved_claims': [], 'findings': [{'id': '1', 'claim_ids': [], 'severity': 'minor', 'description': 'd', 'status': 'open'}]}),
			json.dumps({'schema_version': 2, 'review_mode': 'falsifier', 'package': 'p', 'package_sha256': 's', 'scope': ['response'], 'result': 'approved', 'summary': 'ok', 'disproved_claims': [], 'findings': []}),
			'[]',
			json.dumps({'schema_version': 99, 'review_mode': 'falsifier', 'package': 'p', 'package_sha256': 's', 'scope': ['response'], 'result': 'approved | needs_changes', 'summary': 'ok', 'disproved_claims': [], 'findings': []}),
			json.dumps({'schema_version': 2, 'review_mode': 'falsifier', 'package': 'p', 'package_sha256': 's', 'scope': ['response'], 'result': 'approved | needs_changes', 'summary': 'ok', 'disproved_claims': [], 'findings': [{'id': 'F-1'}]}),
		)
		for raw in bad_jsons:
			self.assertTrue(GatePolicyInvariantSpecification.evaluate_source(raw, rel_path=rev_json_rel), raw)
		bad_schema_help = (
			"class SchemaHelp:\n\tdef __review(self):\n\t\treturn {'minimal_example': {'schema_version': 2, 'result': 'approved', 'findings': []}}\n",
			"class SchemaHelp:\n\tdef __review(self):\n\t\treturn {'minimal_example': {'schema_version': 2, 'result': 'approved | needs_changes', 'findings': [{'id': '1'}]}}\n",
		)
		for src in bad_schema_help:
			self.assertTrue(GatePolicyInvariantSpecification.evaluate_source(src, rel_path='scripts/Df/Harness/Analysis/SchemaHelp.py'), src)
		bad_builder = "class ReviewerPromptBuilder:\n\tdef build(self):\n\t\treturn 'Return result=\"approved\" with findings=[]'\n"
		self.assertTrue(GatePolicyInvariantSpecification.evaluate_source(bad_builder, rel_path='scripts/Df/Harness/Review/ReviewerPromptBuilder.py'))
		bad_trace = "def dfh_prompt_bias_issues(txt):\n\treturn ['missing remediation'] if 'remediation' not in txt else []\n"
		self.assertTrue(GatePolicyInvariantSpecification.evaluate_source(bad_trace, rel_path='scripts/Df/Harness/lib/trace_review.py'))
		bad_trace_collect = "def dfh_collect_prompt_bias_issues(ps):\n\treturn []\n"
		self.assertTrue(GatePolicyInvariantSpecification.evaluate_source(bad_trace_collect, rel_path='scripts/Df/Harness/lib/trace_review.py'))
	# @used-by :mod:`unittest`
	def test_04_git_index_isolation_and_staged_gates_integration(self) -> None:
		from Df.Harness.Gate.GatePolicyInvariantSpecification import GatePolicyInvariantSpecification
		from Df.Harness.Gate.StagedGates import StagedGates
		with tempfile.TemporaryDirectory() as td:
			repo = _seed_policy_repo(Path(td).resolve())
			rel = 'scripts/Df/Harness/Completion/BudgetEvaluator.py'
			target = repo / rel
			clean_src = target.read_text(encoding='utf-8')
			bad_src = "# 2026-12-09 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nclass BudgetEvaluator:\n\t# @used-by unused\n\tdef run(self) -> dict:\n\t\treturn {'max_tool_steps': 120, 'graceful_checkpoint_required': True}\n"
			target.write_text(bad_src, encoding='utf-8')
			_git(repo, 'add', rel)
			target.write_text(clean_src, encoding='utf-8')
			self.assertTrue(any(('GatePolicyInvariantSpecification' in e for e in GatePolicyInvariantSpecification.verify_staged(repo, [rel], use_index=True))))
			self.assertEqual([], GatePolicyInvariantSpecification.verify_staged(repo, [rel], use_index=False))
			self.assertTrue(any(('GatePolicyInvariantSpecification' in e for e in StagedGates(repo, [rel], use_index=True).verify())))
			_git(repo, 'add', rel)
			target.write_text(bad_src, encoding='utf-8')
			self.assertEqual([], GatePolicyInvariantSpecification.verify_staged(repo, [rel], use_index=True))
			self.assertEqual([], [e for e in StagedGates(repo, [rel], use_index=True).verify() if 'GatePolicyInvariantSpecification' in e])
			self.assertTrue(any(('GatePolicyInvariantSpecification' in e for e in GatePolicyInvariantSpecification.verify_staged(repo, [rel], use_index=False))))
	# @used-by :mod:`unittest`
	def test_05_whole_repository_tree_has_zero_gate_policy_invariant_violations(self) -> None:
		from Df.Harness.Gate.GatePolicyInvariantSpecification import GatePolicyInvariantSpecification
		self.assertEqual([], GatePolicyInvariantSpecification.scan_tree(WT_ROOT))
	# @used-by :mod:`unittest`
	def test_06_compound_string_neutrality_and_fail_closed_schema_checks(self) -> None:
		from Df.Harness.Gate.GatePolicyInvariantSpecification import GatePolicyInvariantSpecification
		neutral_builder = "class ReviewerPromptBuilder:\n\tdef build(self, pkg):\n\t\ta = f'Set \"result\": \"approved\" for {pkg} or \"needs_changes\" otherwise.'\n\t\tb = '\"result\": \"approved\" ' + 'or \"needs_changes\"'\n\t\treturn a + b\n"
		self.assertEqual([], GatePolicyInvariantSpecification.evaluate_source(neutral_builder, rel_path='scripts/Df/Harness/Review/ReviewerPromptBuilder.py'))
		no_fusion = "def f(kind, prefix):\n\treturn (f'turn_{kind}budget', prefix + 'turn_budget')\n"
		self.assertEqual([], GatePolicyInvariantSpecification.evaluate_source(no_fusion, rel_path='scripts/Df/Harness/Gate/StallCircuitState.py'))
		for rel, src in (
			('scripts/Df/Harness/Gate/PreToolRegistry.py', 'from agent_tools.gates import turn_budget\n'),
			('scripts/Df/Harness/Completion/BudgetEvaluator.py', 'class BudgetEvaluator:\n\t__DEFAULT_MAX_TOOL_STEPS = 120\n'),
			('scripts/Df/Harness/Completion/BudgetEvaluator.py', 'def f(o):\n\to.MAX_TOOL_STEPS = 120\n'),
			('scripts/Df/Harness/lib/trace_review.py', 'from Df.Harness.Review.PromptBiasSpecification import PromptBiasSpecification\n'),
			('scripts/Df/Harness/Analysis/SchemaHelp.py', 'class SchemaHelp:\n\tpass\n'),
			('scripts/Df/Harness/Analysis/SchemaHelp.py', "class SchemaHelp:\n\tdef __review(self):\n\t\treturn {'minimal_example': {'schema_version': 99, 'review_mode': 'falsifier', 'package': 'p', 'package_sha256': 's', 'result': 'approved | needs_changes', 'scope': [], 'summary': 'x', 'disproved_claims': [{'claim_id': 'C-1'}], 'findings': None}}\n"),
			('skills/upwork-init/references/review.example.json', json.dumps({'schema_version': 2, 'review_mode': 'falsifier', 'package': 'p', 'package_sha256': 's', 'scope': ['response'], 'result': 'approved | needs_changes', 'summary': 'ok', 'disproved_claims': 'bad', 'findings': ['bad']})),
		):
			self.assertTrue(GatePolicyInvariantSpecification.evaluate_source(src, rel_path=rel), f'{rel}:\n{src}')
	# @used-by :mod:`unittest`
	def test_07_recursive_binop_children_and_fail_closed_non_dict_or_non_string_schema_entries(self) -> None:
		from Df.Harness.Gate.GatePolicyInvariantSpecification import GatePolicyInvariantSpecification
		for rel, src in (
			('scripts/Df/Harness/Gate/StallCircuitState.py', "def f(h):\n\treturn f\"prefix {h('turn_budget')}\" + ' suffix'\n"),
			('scripts/Df/Harness/Gate/StallCircuitState.py', "def f(h):\n\treturn h('one-shot lite permission') + ' a' + ' b'\n"),
			('scripts/Df/Harness/Review/ReviewerPromptBuilder.py', "class ReviewerPromptBuilder:\n\tdef build(self, h):\n\t\treturn f\"{h('result=\\\"approved\\\"')}\" + '\\n'\n"),
			('scripts/Df/Harness/Analysis/SchemaHelp.py', "class SchemaHelp:\n\tdef __review(self):\n\t\treturn {'minimal_example': {'schema_version': 2, 'review_mode': 'falsifier', 'package': 'p', 'package_sha256': 's', 'result': 'approved | needs_changes', 'scope': [], 'summary': 'x', 'disproved_claims': [None], 'findings': ['bad']}}\n"),
			('scripts/Df/Harness/Analysis/SchemaHelp.py', "class SchemaHelp:\n\tdef __review(self):\n\t\treturn {'minimal_example': {'schema_version': 2, 'review_mode': 'falsifier', 'package': 'p', 'package_sha256': 's', 'result': DEFAULT_RESULT, 'scope': [], 'summary': 'x', 'disproved_claims': [], 'findings': [{'id': '1', 'claim_ids': [], 'severity': 'minor', 'description': 'd', 'status': 'open'}]}}\n"),
		):
			self.assertTrue(GatePolicyInvariantSpecification.evaluate_source(src, rel_path=rel), f'{rel}:\n{src}')
if '__main__' == __name__:
	unittest.main()