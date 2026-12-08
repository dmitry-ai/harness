# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Extract zero-dependency leaf review contracts for Upwork and arch validators": https://github.com/dmitry-ai/harness/issues/637
from __future__ import annotations
class ReportContract:
	REVIEW_SCHEMA = 2
	SCOPES = ('identity', 'concerns', 'misconceptions', 'causes', 'methods', 'kb_consistency', 'response')
	TARGET_CLAIM_RULE = 'Copy claims[i].essence verbatim in its original language without translating or paraphrasing (see claim_targets)'
	TASK_FLAGS = frozenset({'admin_configuration', 'architecture_change', 'business_impact', 'material_analysis', 'new_causal_analysis', 'pricing_change'})
	REPORT_CONTRACT = {
		'claim_review_fields': ['claim_id', 'observed', 'inferred', 'method', 'alternatives', 'limits', 'falsification', 'raw_vs_criteria', 'test_alignment', 'outcome'],
		'claim_review_required': {
			'fields': ['claim_id', 'observed', 'inferred', 'method', 'alternatives', 'limits', 'falsification', 'raw_vs_criteria', 'test_alignment', 'outcome'],
			'outcome_options': ['supported', 'qualified', 'unsupported'],
			'test_alignment_required': {
				'fields': ['target_claim', 'tested_claim', 'relationship', 'rationale', 'counterexample'],
				'relationship_options': ['direct', 'proxy', 'irrelevant'],
				'target_claim_rule': TARGET_CLAIM_RULE,
			},
		},
		'disproved_claim_fields': ['claim_id', 'excerpt_from_answer', 'contradicting_tier0_source', 'verbatim_quote_from_source', 'falsification_reason'],
		'falsifier_fields': ['disproved_claims'],
		'falsifier_required_top_level_fields': ['schema_version', 'review_mode', 'package', 'package_sha256', 'result', 'scope', 'summary', 'disproved_claims', 'findings'],
		'finding_fields': ['id', 'claim_ids', 'severity', 'description', 'status'],
		'finding_required': {
			'fields': ['id', 'claim_ids', 'severity', 'description', 'status'],
			'severity_options': ['minor', 'significant', 'critical'],
			'status_options': ['open', 'resolved', 'rejected'],
		},
		'outcome_options': ['supported', 'qualified', 'unsupported'],
		'relationship_options': ['direct', 'proxy', 'irrelevant'],
		'required_scope': list(SCOPES),
		'required_top_level_fields': ['schema_version', 'package', 'package_sha256', 'result', 'scope', 'summary', 'claim_reviews', 'findings'],
		'result_options': ['approved', 'needs_changes'],
		'schema_version': REVIEW_SCHEMA,
		'severity_options': ['minor', 'significant', 'critical'],
		'target_claim_rule': TARGET_CLAIM_RULE,
		'test_alignment_fields': ['target_claim', 'tested_claim', 'relationship', 'rationale', 'counterexample'],
	}
REPORT_CONTRACT = ReportContract.REPORT_CONTRACT
REVIEW_SCHEMA = ReportContract.REVIEW_SCHEMA
SCOPES = ReportContract.SCOPES
TARGET_CLAIM_RULE = ReportContract.TARGET_CLAIM_RULE
TASK_FLAGS = ReportContract.TASK_FLAGS
