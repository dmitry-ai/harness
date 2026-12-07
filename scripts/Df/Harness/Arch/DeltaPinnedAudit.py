# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Add canonical finding signatures and delta-pinned audit clustering": https://github.com/dmitry-ai/harness/issues/572
from __future__ import annotations
from collections.abc import Collection, Mapping, Sequence
from typing import Any
import math
from Df.Harness.Arch.FindingScopeSpecification import FindingScopeSpecification
from Df.Harness.Arch.FindingSignatureNormalizer import FindingSignatureNormalizer
class DeltaPinnedAudit:
	__BLOCKING_SEVERITIES = frozenset({'critical', 'significant'})
	__PATH_SUFFIXES = ('.go', '.java', '.js', '.json', '.php', '.py', '.rs', '.ts')
	# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
	__PATTERN_VIOLATION_CLASSES = frozenset({'missing_pattern', 'overengineering', 'participant_mismatch', 'pattern_washing', 'suboptimal_paradigm'})
	# @used-by :meth:`DeltaPinnedAudit.select_cluster_candidates()`
	@staticmethod
	def __is_path_token(token: str) -> bool:
		return '/' in token or token.endswith(DeltaPinnedAudit.__PATH_SUFFIXES)
	# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
	# @used-by :meth:`DeltaPinnedAudit.evaluate_delta_verify()`
	@staticmethod
	def __pattern_check_counts(checks: Sequence[Any]) -> tuple[int, int, int, bool, bool]:
		valid_checks = [c for c in checks if isinstance(c, Mapping)]
		ungrounded = sum((1 for c in valid_checks if c.get('outcome') in ('missing_pattern', 'overengineered', 'suboptimal_paradigm')))
		washing = sum((1 for c in valid_checks if 'pattern_washing' == c.get('outcome')))
		high_risk = sum((1 for c in valid_checks if 'high' == c.get('overengineering_risk')))
		all_grounded = bool(valid_checks) and all(('grounded' == c.get('outcome') for c in valid_checks))
		all_verified = bool(valid_checks) and all((True is c.get('participants_verified') for c in valid_checks))
		return (ungrounded, washing, high_risk, all_grounded, all_verified)
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.delta_context_for_prepare()`
	# @used-by :meth:`test_arch_delta_pinned_audit.DeltaPinnedAuditTests.test_03_clean_pinning_and_late_discovery_fail_closed_on_global_and_multi_module()`
	@staticmethod
	def build_delta_verify_context(module_hashes: Mapping[str, str], *, base_approved_sha256: str, clean_module_hashes: Mapping[str, str], open_findings: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
		unchanged = sorted((rel for rel, sha in module_hashes.items() if clean_module_hashes.get(rel) == sha))
		unchanged_set = set(unchanged)
		changed = sorted((rel for rel in module_hashes if rel not in unchanged_set))
		sigs = sorted(FindingSignatureNormalizer.normalize_findings(open_findings, only_open=True))
		return {'base_approved_sha256': base_approved_sha256, 'unchanged_pinned_modules': unchanged, 'changed_modules_since_base': changed, 'open_finding_signatures': sigs}
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.__apply_needs_changes()`
	# @used-by :meth:`test_arch_delta_pinned_audit.DeltaPinnedAuditTests.test_03_clean_pinning_and_late_discovery_fail_closed_on_global_and_multi_module()`
	@staticmethod
	def classify_late_discoveries(findings: Sequence[Mapping[str, Any]], *, round_index: int, round1_module_hashes: Mapping[str, str], current_module_hashes: Mapping[str, str], round1_flagged_modules: Collection[str]) -> list[dict[str, Any]]:
		flagged_r1 = set(round1_flagged_modules or ())
		out: list[dict[str, Any]] = []
		for item in findings or ():
			if not isinstance(item, Mapping):
				continue
			ann = FindingSignatureNormalizer.annotate_finding(item)
			matched = [rel for rel in current_module_hashes if FindingScopeSpecification.target_matches(item.get('target'), rel)]
			ann['late_discovery'] = 2 <= round_index and bool(matched) and all((rel in round1_module_hashes and current_module_hashes[rel] == round1_module_hashes[rel] and rel not in flagged_r1 for rel in matched))
			out.append(ann)
		return out
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.__apply_needs_changes()`
	# @used-by :meth:`test_arch_delta_pinned_audit.DeltaPinnedAuditTests.test_03_clean_pinning_and_late_discovery_fail_closed_on_global_and_multi_module()`
	@staticmethod
	def compute_clean_module_hashes(module_hashes: Mapping[str, str], open_findings: Sequence[Mapping[str, Any]]) -> dict[str, str]:
		flagged: set[str] = set()
		global_block = False
		for f in open_findings or ():
			if (not isinstance(f, Mapping)) or 'open' != f.get('status') or f.get('severity') not in DeltaPinnedAudit.__BLOCKING_SEVERITIES:
				continue
			matched = {rel for rel in module_hashes if FindingScopeSpecification.target_matches(f.get('target'), rel)}
			if not matched:
				global_block = True
				break
			flagged.update(matched)
		return {} if global_block else {rel: sha for rel, sha in module_hashes.items() if rel not in flagged}
	# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.__apply_needs_changes()`
	# @used-by :meth:`test_arch_delta_pinned_audit.DeltaPinnedAuditTests.test_04_evaluate_delta_verify_matches_validator_approval_invariants()`
	# @used-by :meth:`test_paradigm_invariants_and_contract_locks.ParadigmInvariantsAndContractLocksTests.test_02_review_validator_delta_pinned_audit_and_dispatch_aborter_suboptimal_paradigm()`
	@staticmethod
	def evaluate_delta_verify(verdict: Mapping[str, Any], package_sha256: str) -> dict[str, Any]:
		checks = verdict.get('pattern_checks') or ()
		ungrounded, washing, high_risk, all_grounded, all_verified = DeltaPinnedAudit.__pattern_check_counts(checks)
		findings = verdict.get('findings') or ()
		pattern_blocking = any((isinstance(f, Mapping) and 'open' == f.get('status') and f.get('severity') in DeltaPinnedAudit.__BLOCKING_SEVERITIES and f.get('violation_class') in DeltaPinnedAudit.__PATTERN_VIOLATION_CLASSES for f in findings))
		inv_violated = any((isinstance(c, Mapping) and 'violated' == c.get('status') for c in verdict.get('invariant_checks') or ()))
		eligible = 'needs_changes' == verdict.get('result') and all_grounded and all_verified and 0 == high_risk and (not pattern_blocking) and (not inv_violated)
		return {'eligible': eligible, 'mode': 'DELTA_VERIFY' if eligible else 'FULL_AUDIT', 'base_approved_sha256': package_sha256 if eligible else None, 'ungrounded_count': ungrounded, 'pattern_washing_count': washing, 'high_risk_count': high_risk, 'participants_verified': all_verified}
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.prepare_artifacts()`
	# @used-by :meth:`test_arch_delta_pinned_audit.DeltaPinnedAuditTests.test_02_partition_clusters_filters_non_paths_and_balances_boundaries()`
	@staticmethod
	def partition_clusters(items: Sequence[str], dependency_order: Sequence[str]=(), *, max_direct: int=8, max_cluster: int=6) -> list[list[str]]:
		uniq = list(dict.fromkeys((str(x).strip() for x in items if str(x).strip())))
		item_set = set(uniq)
		ordered = [m for m in dependency_order if m in item_set]
		ordered_set = set(ordered)
		ordered.extend((m for m in uniq if m not in ordered_set))
		if not ordered:
			r: list[list[str]] = []
		elif max_direct >= len(ordered):
			r = [ordered]
		else:
			k = math.ceil(len(ordered) / max(1, max_cluster))
			base, rem = divmod(len(ordered), k)
			r = []
			pos = 0
			for idx in range(k):
				size = base + (1 if idx < rem else 0)
				r.append(ordered[pos:pos + size])
				pos += size
		return r
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.__compute_convergence_metrics()`
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.prepare_artifacts()`
	@staticmethod
	def select_cluster_candidates(modules: Mapping[str, Any], declared_participants: Sequence[str]) -> list[str]:
		if modules:
			r = sorted(modules)
		else:
			r = list(dict.fromkeys((tok for tok in declared_participants if DeltaPinnedAudit.__is_path_token(tok))))
		return r
