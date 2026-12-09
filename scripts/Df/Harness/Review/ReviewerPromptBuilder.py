# 2026-12-09 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-09 "Implement ReviewerPromptBuilder and verified probe_error evidence_memento hydration in PackagePreparer": https://github.com/dmitry-ai/harness/issues/643
from __future__ import annotations
from Df.Harness.Review.ReportContract import REPORT_CONTRACT, REVIEW_SCHEMA, SCOPES, TARGET_CLAIM_RULE
import json
class ReviewerPromptBuilder:
	__VALID_MODES = frozenset({'falsifier', 'standard'})
	# @used-by :meth:`Df.Harness.Review.PackagePreparer.PackagePreparer.__write_reviewer_prompt()`
	# @used-by :meth:`test_reviewer_prompt_builder.ReviewerPromptBuilderTests.test_01_builder_leaf_import_isolation_and_neutral_falsifier_and_standard_prompts()`
	# @used-by :meth:`test_reviewer_prompt_builder.ReviewerPromptBuilderTests.test_02_builder_rejects_empty_package_or_sha_and_omits_ps51_workarounds()`
	# @used-by :meth:`test_upwork_workflow_roundtrip_and_cold_budget.UpworkWorkflowRoundtripAndColdBudgetTests.test_01_producer_consumer_roundtrip_review_contracts_and_validator()`
	def __init__(self, package_rel: str, package_sha256: str, *, review_mode: str | None=None, response_rel: str | None=None, project_root: str | None=None, evidence_memento_count: int=0) -> None:
		pkg = str(package_rel or '').strip().replace('\\', '/')
		sha = str(package_sha256 or '').strip()
		if not pkg or (not sha):
			raise ValueError('ReviewerPromptBuilder requires non-empty package_rel and package_sha256')
		mode = 'standard' if None is review_mode or (not str(review_mode).strip()) else str(review_mode).strip().lower()
		if mode not in self.__VALID_MODES:
			raise ValueError(f'Unsupported review_mode: {review_mode!r}')
		self.__package_rel = pkg
		self.__package_sha256 = sha
		self.__review_mode = mode
		self.__response_rel = str(response_rel or '').strip().replace('\\', '/')
		self.__project_root = str(project_root or '<project_root>').strip().replace('\\', '/') or '<project_root>'
		self.__memento_count = max(0, int(evidence_memento_count or 0))
	# @used-by :meth:`ReviewerPromptBuilder.__render_contract_example()`
	def __contract_example(self) -> dict:
		finding_ex = dict(zip(REPORT_CONTRACT['finding_fields'], ('<unique-finding-id>', ['<claim-id>'], ' | '.join(REPORT_CONTRACT['severity_options']), '<concrete falsification or defect description>', ' | '.join(REPORT_CONTRACT['finding_required']['status_options']))))
		base: dict = {'schema_version': REVIEW_SCHEMA, 'package': self.__package_rel, 'package_sha256': self.__package_sha256, 'scope': list(SCOPES), 'result': ' | '.join(REPORT_CONTRACT['result_options']), 'summary': '<concise factual verdict summary>'}
		if 'falsifier' == self.__review_mode:
			disproved_ex = dict(zip(REPORT_CONTRACT['disproved_claim_fields'], ('<claim-id>', '<verbatim excerpt from candidate response>', '<Tier-0 project-relative source path>', '<verbatim contradicting quote from Tier-0 source>', '<why the Tier-0 source disproves the claim>')))
			r = {'schema_version': REVIEW_SCHEMA, 'review_mode': 'falsifier', **{k: base[k] for k in ('package', 'package_sha256', 'scope', 'result', 'summary')}, 'disproved_claims': [disproved_ex], 'findings': [finding_ex]}
		else:
			align_ex = dict(zip(REPORT_CONTRACT['test_alignment_fields'], ('<copy claims[i].essence verbatim from claim_targets>', '<what the evidence actually tests>', ' | '.join(REPORT_CONTRACT['relationship_options']), '<why the test aligns or diverges>', '<concrete falsifying counterexample or none>')))
			claim_ex = dict(zip(REPORT_CONTRACT['claim_review_fields'], ('<claim-id>', '<direct Tier-0 observation>', '<inferred conclusion>', '<verification method used>', '<competing alternatives checked>', '<scope limitations>', '<falsification condition>', '<raw evidence versus criteria>', align_ex, ' | '.join(REPORT_CONTRACT['outcome_options']))))
			r = {**base, 'claim_reviews': [claim_ex], 'findings': [finding_ex]}
		return r
	# @used-by :meth:`ReviewerPromptBuilder.build()`
	def __render_contract_example(self) -> list[str]:
		req_key = 'falsifier_required_top_level_fields' if 'falsifier' == self.__review_mode else 'required_top_level_fields'
		top_fields = ', '.join((f'`{f}`' for f in REPORT_CONTRACT[req_key]))
		finding_fields = ', '.join((f'`{f}`' for f in REPORT_CONTRACT['finding_fields']))
		lines = [
			'## 1.2. Verdict Schema Contract',
			'',
			f'Required top-level fields: {top_fields}.  ',
			f"Finding object fields: {finding_fields} (`severity`: `{' | '.join(REPORT_CONTRACT['severity_options'])}`; `status`: `{' | '.join(REPORT_CONTRACT['finding_required']['status_options'])}`).  ",
		]
		if 'standard' == self.__review_mode:
			lines.append(f'Target-claim rule: {TARGET_CLAIM_RULE}.  ')
		lines.extend(['', '```json', json.dumps(self.__contract_example(), ensure_ascii=False, indent='\t'), '```', ''])
		return lines
	# @used-by :meth:`ReviewerPromptBuilder.build()`
	def __render_header_and_steps(self) -> list[str]:
		resp_line = f'Read the entire candidate response file `{self.__response_rel}` via `read_file` without truncation before evaluating claims.  ' if self.__response_rel else 'Read the entire candidate response referenced by `review-input` via `read_file` without truncation before evaluating claims.  '
		memento_note = f'Inspect the `{self.__memento_count}` frozen `evidence_memento` excerpts inside `review-input` first instead of reading raw `extracted-html.json` payloads.  ' if 0 < self.__memento_count else 'Inspect `evidence_memento` inside `review-input` first instead of reading raw `extracted-html.json` payloads.  '
		return [
			f'# 1. Independent Upwork Review Task (`{self.__review_mode}`)',
			'',
			'## 1.1. Frozen Inputs and Bounded Inspection',
			'',
			f'Audit frozen package `{self.__package_rel}` (`package_sha256`: `{self.__package_sha256}`) as an independent adversarial reviewer.  ',
			f'Run `harness.py review-input "{self.__project_root}" --package "{self.__package_rel}"` to load the exact `report_contract`, `claims`, `claim_targets`, and `evidence_memento`.  ',
			resp_line,
			memento_note,
			f'When additional source quotes or anchors are needed, query bounded excerpts with `harness.py evidence-query "{self.__project_root}" --grep "<term>"` rather than dumping full HTML caches.  ',
			'',
		]
	# @used-by :meth:`Df.Harness.Review.PackagePreparer.PackagePreparer.__write_reviewer_prompt()`
	# @used-by :meth:`test_reviewer_prompt_builder.ReviewerPromptBuilderTests.test_01_builder_leaf_import_isolation_and_neutral_falsifier_and_standard_prompts()`
	# @used-by :meth:`test_reviewer_prompt_builder.ReviewerPromptBuilderTests.test_02_builder_rejects_empty_package_or_sha_and_omits_ps51_workarounds()`
	# @used-by :meth:`test_upwork_workflow_roundtrip_and_cold_budget.UpworkWorkflowRoundtripAndColdBudgetTests.test_01_producer_consumer_roundtrip_review_contracts_and_validator()`
	def build(self) -> str:
		lines = self.__render_header_and_steps()
		lines.extend(self.__render_contract_example())
		lines.extend([
			'## 1.3. Neutral Verdict Output Rules',
			'',
			f"Set `result` to `{'` or `'.join(REPORT_CONTRACT['result_options'])}` strictly according to verified Tier-0 evidence and record every defect in `findings` (and `disproved_claims` in `falsifier` mode) with a concise factual `summary`.  ",
			'Return the single raw JSON verdict once in your final response without duplicating JSON via `send_message`.  ',
		])
		return '\n'.join(lines) + '\n'
