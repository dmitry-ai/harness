# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Review.ClaimTargetBuilder import ClaimTargetBuilder
from Df.Harness.Review.ContractBinder import ContractBinder
from Df.Harness.Review.PackageReader import PackageReader
# 2026-12-08 "Extract zero-dependency leaf review contracts for Upwork and arch validators": https://github.com/dmitry-ai/harness/issues/637
from Df.Harness.Review.ReportContract import REPORT_CONTRACT, REVIEW_SCHEMA
from agent_tools.research import inside
import os
# 2026-12-08 "Implement layer-neutral EvidenceExcerptHydrator and multi-anchor quote Memento": https://github.com/dmitry-ai/harness/issues/636
_OPT_KEYS = ('kind', 'goal', 'diff', 'operation', 'check', 'manifest', 'source_checks', 'auto_tier0_evidence', 'evidence_memento', 'merkle_delta', 'blind_verification_predicates', 'review_mode')
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
class InputReceiptBuilder:
	# @used-by :func:`agent_tools.review.input_receipt()`
	# @used-by :meth:`test_df_harness_s11_wave2a_review.DfHarnessS11Wave2aReviewTests.test_z_review_lifecycle_and_validators_extra()`
	# @used-by :meth:`test_evidence_excerpt_hydrator.EvidenceExcerptHydratorTests.test_04_package_preparer_and_input_receipt_expose_evidence_memento()`
	# @used-by :meth:`test_opencode_dispatch_and_git_context.OpenCodeDispatchAndGitContextTests.test_03_agent_context_detector_landing_lease_enforcement_and_review_input_env()`
	# @used-by :meth:`test_reviewer_prompt_builder.ReviewerPromptBuilderTests.test_03_package_preparer_emits_prompt_and_input_receipt_exposes_it()`
	def __init__(self, root, package: str, *, package_reader=None, inside_fn=None) -> None:
		self.__root = root
		self.__package = package
		self.__package_reader = package_reader
		self.__inside = inside if None is inside_fn else inside_fn
	# 2026-12-09 "Implement ReviewerPromptBuilder and verified probe_error evidence_memento hydration in PackagePreparer": https://github.com/dmitry-ai/harness/issues/643
	# @used-by :meth:`InputReceiptBuilder.build()`
	def __companion_prompt(self, pkg_path: Path, pkg_sha: str, root_p: Path) -> dict[str, str]:
		prompt_p = pkg_path.parent / f'{pkg_sha}-prompt.md'
		is_link = prompt_p.is_symlink() or (hasattr(prompt_p, 'is_junction') and prompt_p.is_junction())
		r: dict[str, str] = {}
		if prompt_p.is_file() and (not is_link):
			resolved = prompt_p.resolve()
			if resolved.is_relative_to(root_p):
				r = {'reviewer_prompt': resolved.relative_to(root_p).as_posix()}
		return r
	# 2026-12-09 "Implement ReviewerPromptBuilder and verified probe_error evidence_memento hydration in PackagePreparer": https://github.com/dmitry-ai/harness/issues/643
	# @used-by :func:`agent_tools.review.input_receipt()`
	# @used-by :meth:`test_df_harness_s11_wave2a_review.DfHarnessS11Wave2aReviewTests.test_z_review_lifecycle_and_validators_extra()`
	# @used-by :meth:`test_evidence_excerpt_hydrator.EvidenceExcerptHydratorTests.test_04_package_preparer_and_input_receipt_expose_evidence_memento()`
	# @used-by :meth:`test_opencode_dispatch_and_git_context.OpenCodeDispatchAndGitContextTests.test_03_agent_context_detector_landing_lease_enforcement_and_review_input_env()`
	# @used-by :meth:`test_reviewer_prompt_builder.ReviewerPromptBuilderTests.test_03_package_preparer_emits_prompt_and_input_receipt_exposes_it()`
	def build(self) -> dict:
		from Df.Harness.Workflow.HashCollector import HashCollector
		from agent_tools.runtime import platform_name
		data = PackageReader(self.__root, self.__package, inside_fn=self.__inside).read_package() if None is self.__package_reader else self.__package_reader(self.__root, self.__package)
		# 2026-12-12 "Integrate OpenCode into Harness metadata and agent context resolution": https://github.com/dmitry-ai/harness/issues/691
		reviewer = os.environ.get('CODEX_THREAD_ID') or os.environ.get('ANTIGRAVITY_CONVERSATION_ID') or os.environ.get('OPENCODE_SESSION_ID')
		if not reviewer and 'codex' == platform_name() and os.environ.get('CODEX_HOME'):
			raise ValueError('Native Codex reviewer thread ID is unavailable')
		handler = PackageReader.package_handler(data.get('kind'))
		root_p = Path(self.__root).resolve()
		pkg_path = self.__inside(self.__root, self.__package)
		pkg_sha = HashCollector.file_hash(pkg_path)
		base_contract = handler['contract_factory']() if None is not handler and None is not handler.get('contract_factory') else dict(REPORT_CONTRACT)
		contract = ContractBinder(base_contract, self.__package, pkg_sha, data.get('review_mode')).bind()
		return {'upwork_review_input': 1, 'review_schema_version': REVIEW_SCHEMA, 'verified': True, 'project_root': str(root_p), 'job_id': data['job_id'], **{k: data[k] for k in ('project_id', 'project_kind') if k in data}, 'parent_id': data['parent_id'], 'reviewer_id': reviewer, 'package': self.__package, 'package_sha256': pkg_sha, 'kb_inputs': data['kb_inputs'], 'evidence_inputs': data['evidence_inputs'], 'requests': data['requests'], 'response': data['response'], 'claims': data['claims'], 'claim_targets': ClaimTargetBuilder(data.get('claims')).build(), 'risk': data['risk'], 'report_contract': contract, **self.__companion_prompt(pkg_path, pkg_sha, root_p), **{k: data[k] for k in _OPT_KEYS if k in data}}
