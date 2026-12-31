# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Extract zero-dependency leaf review contracts for Upwork and arch validators": https://github.com/dmitry-ai/harness/issues/637
from __future__ import annotations
class ArchReportContract:
	# 2026-12-31
	# "Enforce MutationSurfaceAuditor atomicity_checks in arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1483
	ARCH_ATOMICITY_CHECK_FIELDS = ('file', 'line', 'durability_fsync', 'failure_rollback', 'resource_cleanup', 'evidence')
	# 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724
	# 2026-12-27 "Add bundled_concerns defect class to ArchReportContract and ReviewValidator": https://github.com/dmitry-ai/harness/issues/1048
	# 2026-12-29
	# "Enforce operational atomicity and resource-leak rejection in Tier-0 preflight and arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1232
	# 2026-12-29
	# "Enforce semantic unit-test quality gate and exempt one-shot Magento DataPatches":
	# https://github.com/dmitry-ai/harness/issues/1235
	# 2026-12-31
	# "Add author_style_divergence defect class to arch-auditor contract":
	# https://github.com/dmitry-ai/harness/issues/1465
	ARCH_FINDING_CLASSES = frozenset({'atomicity_or_resource_leak', 'author_style_divergence', 'bundled_concerns', 'meaningless_or_harmful_test', 'missing_pattern', 'other', 'overengineering', 'participant_mismatch', 'pattern_washing', 'strawman_alternative', 'suboptimal_paradigm'})
	ARCH_FINDING_FIELDS = ('id', 'target', 'violation_class', 'severity', 'description', 'status')
	ARCH_FINDING_SEVERITIES = frozenset({'critical', 'minor', 'significant'})
	ARCH_FINDING_STATUSES = frozenset({'open', 'resolved'})
	ARCH_FINDING_TEXT_FIELDS = ('id', 'target', 'description')
	ARCH_RESULT_OPTIONS = ('approved', 'needs_changes')
	ARCH_RESULTS = frozenset(ARCH_RESULT_OPTIONS)
# 2026-12-31
# "Enforce MutationSurfaceAuditor atomicity_checks in arch-auditor":
# https://github.com/dmitry-ai/harness/issues/1483
ARCH_ATOMICITY_CHECK_FIELDS = ArchReportContract.ARCH_ATOMICITY_CHECK_FIELDS
ARCH_FINDING_CLASSES = ArchReportContract.ARCH_FINDING_CLASSES
ARCH_FINDING_FIELDS = ArchReportContract.ARCH_FINDING_FIELDS
ARCH_FINDING_SEVERITIES = ArchReportContract.ARCH_FINDING_SEVERITIES
ARCH_FINDING_STATUSES = ArchReportContract.ARCH_FINDING_STATUSES
ARCH_FINDING_TEXT_FIELDS = ArchReportContract.ARCH_FINDING_TEXT_FIELDS
ARCH_RESULTS = ArchReportContract.ARCH_RESULTS
ARCH_RESULT_OPTIONS = ArchReportContract.ARCH_RESULT_OPTIONS
