# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Align Harness rules and documentation with R2 bounded architecture workflow": https://github.com/dmitry-ai/harness/issues/618
from __future__ import annotations
from pathlib import Path
import re
import sys
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
class R2HarnessDocsContractTests(unittest.TestCase):
	# @used-by :meth:`R2HarnessDocsContractTests.test_01_architecture_rule_and_skill_reflect_r2_workflow_within_budgets()`
	# @used-by :meth:`R2HarnessDocsContractTests.test_02_analysis_issue_and_performance_skills_document_design_draft_locks()`
	# @used-by :meth:`R2HarnessDocsContractTests.test_03_turn_completion_readme_registries_and_adapters_cover_all_arch_commands()`
	def __assert_clean_doc(self, rel_path: str) -> str:
		from agent_tools import links
		import check_markdown_slop
		doc = WT_ROOT / rel_path
		self.assertTrue(doc.is_file(), f'Missing {rel_path}')
		txt = doc.read_text(encoding='utf-8')
		self.assertEqual([], links.validate_file(doc, local_anchors=True, readable_links=True), f'Link issues in {rel_path}')
		self.assertEqual([], check_markdown_slop.markdown_slop_issues(txt), f'DOC-4 issues in {rel_path}')
		return txt
	# @used-by :mod:`unittest`
	def test_01_architecture_rule_and_skill_reflect_r2_workflow_within_budgets(self) -> None:
		from agent_tools import rules_audit, upwork_project
		rule_txt = self.__assert_clean_doc('rules/12-architecture.md')
		rule_raw = (WT_ROOT / 'rules/12-architecture.md').read_bytes()
		self.assertLessEqual(len(rule_raw), 1200, f'rules/12-architecture.md exceeds 1,200 bytes ({len(rule_raw)})')
		for tok in ('Tier-0', 'design_draft', 'code_diff', 'DELTA_CHECKLIST', 'ADR'):
			self.assertIn(tok, rule_txt, f'Missing R2 token {tok!r} in rules/12-architecture.md')
		skill_txt = self.__assert_clean_doc('skills/df-architecture/SKILL.md')
		# 2026-12-08 "Remove TurnCompactionAdapter and CONTEXT_ROTATION_REQUIRED blocks from convergence gates": https://github.com/dmitry-ai/harness/issues/630
		# 2026-12-14 "Remove HARD_BLOCKED and USER_ADR_REQUIRED round-cap locks from convergence gates": https://github.com/dmitry-ai/harness/issues/726
		for tok in ('ReadOnlyTurnSpecification', 'design_draft', 'WorktreeAuditPolicy', 'unified_design', 'CANONICAL_RULE_IDS', 'DELTA_CHECKLIST', 'remediation_log', 'advisory_backlog', 'MAX_ROUNDS', 'ast_manifest', 'code_size_ops', 'hook_budget_ops', 'arch-verify-factual-claim', 'arch-record-adr-precedent', 'accepted_adr_precedents', 'arch-abort-dispatch'):
			self.assertIn(tok, skill_txt, f'Missing R2 token {tok!r} in skills/df-architecture/SKILL.md')
		skill_body = re.sub(r'<!--.*?-->', '', skill_txt, flags=re.S)
		self.assertNotIn('compactions reach', skill_body)
		self.assertNotIn('TurnCompactionAdapter', skill_body)
		self.assertNotIn('HARD_MAX_ROUNDS', skill_body)
		self.assertNotIn('USER_ADR_REQUIRED', skill_body)
		proto_txt = self.__assert_clean_doc('agents/arch-protocol.md')
		for tok in ('DELTA_CHECKLIST', 'MAX_ROUNDS', 'advisory_backlog', 'accepted_adr_precedents', 'unified_design', 'ast_manifest'):
			self.assertIn(tok, proto_txt, f'Missing R2 token {tok!r} in agents/arch-protocol.md')
		audit = rules_audit.audit_rules(WT_ROOT)
		self.assertTrue(audit['valid'], audit['issues'])
		doc = upwork_project.doctor(primary=WT_ROOT)
		self.assertLessEqual(doc['always_on_rule_bytes'], 21500)
	# @used-by :mod:`unittest`
	def test_02_analysis_issue_and_performance_skills_document_design_draft_locks(self) -> None:
		analysis_txt = self.__assert_clean_doc('skills/df-analysis/SKILL.md')
		for tok in ('design_draft', '--mode', 'Tier-0'):
			self.assertIn(tok, analysis_txt, f'Missing {tok!r} in skills/df-analysis/SKILL.md')
		issue_txt = self.__assert_clean_doc('skills/df-github-issue/SKILL.md')
		for tok in ('design_draft', 'triage_only', 'DESIGN_DRAFT_LOCK'):
			self.assertIn(tok, issue_txt, f'Missing {tok!r} in skills/df-github-issue/SKILL.md')
		perf_txt = self.__assert_clean_doc('skills/df--harness--improvement--performance/SKILL.md')
		self.assertIn('design_draft', perf_txt)
	# @used-by :mod:`unittest`
	def test_03_turn_completion_readme_registries_and_adapters_cover_all_arch_commands(self) -> None:
		from Df.Harness.lib.cli_registry_defs import ARCH_COMMANDS
		turn_txt = self.__assert_clean_doc('references/turn-completion.md')
		self.assertNotIn('requires an approved `arch-auditor` receipt matching exact `response_sha256` on significant architectural proposals', turn_txt)
		# 2026-12-14 "Remove HARD_BLOCKED and USER_ADR_REQUIRED round-cap locks from convergence gates": https://github.com/dmitry-ai/harness/issues/726
		for tok in ('design_draft', 'WorktreeAuditPolicy', 'DELTA_CHECKLIST', 'arch-record-adr-precedent', 'arch-verify-factual-claim', 'arch-abort-dispatch'):
			self.assertIn(tok, turn_txt, f'Missing {tok!r} in references/turn-completion.md')
		readme_txt = self.__assert_clean_doc('scripts/README-agent-tools.md')
		self.assertIn('--mode triage_only|design_draft', readme_txt)
		for cmd in sorted(ARCH_COMMANDS):
			self.assertIn(cmd, readme_txt, f'Registered ARCH command {cmd!r} missing from scripts/README-agent-tools.md')
		reg_txt = self.__assert_clean_doc('scripts/docs/plugin-registries.md')
		# 2026-12-09 "Retire TurnBudgetPreToolGate and record post-allow telemetry via TurnTelemetryRecorder": https://github.com/dmitry-ai/harness/issues/642
		for tok in ('WorktreeAuditPolicy', 'EPISTEMIC-CONVERGENCE-GATE', 'TurnTelemetryRecorder', 'code_size_ops', 'hook_budget_ops'):
			self.assertIn(tok, reg_txt, f'Missing {tok!r} in scripts/docs/plugin-registries.md')
		wt_txt = self.__assert_clean_doc('scripts/docs/worktrees-and-testing.md')
		for tok in ('WorktreeAuditPolicy', 'unified_design', '<= 8'):
			self.assertIn(tok, wt_txt, f'Missing {tok!r} in scripts/docs/worktrees-and-testing.md')
		for plat_rel in ('platforms/antigravity.md', 'platforms/codex.md'):
			plat_txt = self.__assert_clean_doc(plat_rel)
			for tok in ('arch-abort-dispatch', 'arch-verify-factual-claim', 'arch-record-adr-precedent', 'design_draft'):
				self.assertIn(tok, plat_txt, f'Missing {tok!r} in {plat_rel}')
if '__main__' == __name__:
	unittest.main()
