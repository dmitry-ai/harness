# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement Wave 1 DOC-4/LINK-6/VERIFY-1 atomic checks and AspectCatalog": https://github.com/dmitry-ai/harness/issues/854
from __future__ import annotations
from Df.Harness.Aspect.AspectRegistry import AspectRegistry
from Df.Harness.Aspect.AspectSpec import AspectSpec
from Df.Harness.Aspect.Polarity import Polarity
from Df.Harness.Aspect.Stage import Stage
class AspectCatalog:
	__DEFAULT_REGISTRY: AspectRegistry | None = None
	__MD_MUTATION_TOOLS: frozenset[str] = frozenset({'Edit', 'MultiEdit', 'Write', 'edit_file', 'multi_replace_file_content', 'replace_file_content', 'write_file', 'write_to_file'})
	# @used-by :meth:`AspectCatalog.build_registry()`
	@classmethod
	def __wave1_specs(cls) -> tuple[AspectSpec, ...]:
		md_tools = cls.__MD_MUTATION_TOOLS
		return (
			AspectSpec(id='file3.turn_state_perimeter', rule_ref='FILE-3', polarity=Polarity.HARD_INVARIANT, waivable=False, stages=frozenset({Stage.PRE_TOOL}), allowed_surfaces=frozenset({'any'}), default_lifetime='turn', priority=10, module_path='Df.Harness.Aspect.Checks.TurnStatePerimeterCheck', class_name='TurnStatePerimeterCheck'),
			AspectSpec(id='doc4.markdown_table.rule_file', rule_ref='DOC-4', polarity=Polarity.HARD_INVARIANT, waivable=False, stages=frozenset({Stage.PRE_TOOL}), allowed_surfaces=frozenset({'rule_file'}), default_lifetime='turn', ratchet_legacy=True, priority=95, tool_selector=md_tools, module_path='Df.Harness.Aspect.Checks.Doc4MarkdownTableCheck', class_name='Doc4MarkdownTableCheck'),
			AspectSpec(id='doc4.markdown_table', rule_ref='DOC-4', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.PRE_TOOL, Stage.ANSWER_PREPARE}), allowed_surfaces=frozenset({'chat_reply', 'markdown_file'}), default_lifetime='conversation', ratchet_legacy=True, priority=100, tool_selector=md_tools, module_path='Df.Harness.Aspect.Checks.Doc4MarkdownTableCheck', class_name='Doc4MarkdownTableCheck'),
			AspectSpec(id='doc4.single_sentence', rule_ref='DOC-4', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.PRE_TOOL, Stage.ANSWER_PREPARE}), allowed_surfaces=frozenset({'chat_reply', 'markdown_file', 'rule_file'}), default_lifetime='turn', ratchet_legacy=True, priority=110, tool_selector=md_tools, module_path='Df.Harness.Aspect.Checks.Doc4SingleSentenceCheck', class_name='Doc4SingleSentenceCheck'),
			AspectSpec(id='doc4.hard_break', rule_ref='DOC-4', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.PRE_TOOL, Stage.ANSWER_PREPARE}), allowed_surfaces=frozenset({'chat_reply', 'markdown_file', 'rule_file'}), default_lifetime='turn', ratchet_legacy=True, priority=120, tool_selector=md_tools, module_path='Df.Harness.Aspect.Checks.Doc4HardBreakCheck', class_name='Doc4HardBreakCheck'),
			AspectSpec(id='link6.repo_blob', rule_ref='LINK-6', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.PRE_TOOL, Stage.ANSWER_PREPARE}), allowed_surfaces=frozenset({'chat_reply', 'markdown_file', 'rule_file'}), default_lifetime='turn', ratchet_legacy=True, priority=130, tool_selector=md_tools, module_path='Df.Harness.Aspect.Checks.Link6RepoBlobCheck', class_name='Link6RepoBlobCheck'),
			AspectSpec(id='verify1.local_numbers', rule_ref='VERIFY-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.PRE_TOOL}), allowed_surfaces=frozenset({'markdown_file', 'rule_file'}), default_lifetime='turn', ratchet_legacy=True, priority=140, tool_selector=md_tools, module_path='Df.Harness.Aspect.Checks.Verify1LocalNumbersCheck', class_name='Verify1LocalNumbersCheck'),
		)
	# @used-by :meth:`AspectCatalog.default_registry()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_01_aspect_catalog_registers_wave1_specs_with_zero_check_imports()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_02_doc4_atomic_checks_evaluate_ratchet_and_respect_surface_waivers()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_03_link6_and_verify1_atomic_checks_honor_surface_and_scratch_exclusions()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_06_r1_fixes_tool_selector_relative_rule_file_ratchet_multiplicity_and_project_root()`
	@classmethod
	def build_registry(cls) -> AspectRegistry:
		reg = AspectRegistry()
		for spec in cls.__wave1_specs():
			reg.register(spec)
		return reg
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.allows_aspect_for_turn()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.compile_in_begin()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.compile_turn_policy()`
	# @used-by :meth:`test_aspect_policy_end_to_end.AspectPolicyEndToEndTests.test_02_real_prompts_grants_restrictions_and_non_directive_cases()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_01_aspect_catalog_registers_wave1_specs_with_zero_check_imports()`
	@classmethod
	def default_registry(cls) -> AspectRegistry:
		if None is cls.__DEFAULT_REGISTRY:
			cls.__DEFAULT_REGISTRY = cls.build_registry()
		return cls.__DEFAULT_REGISTRY
