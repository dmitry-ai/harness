# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Add canonical finding signatures and delta-pinned audit clustering": https://github.com/dmitry-ai/harness/issues/572
from __future__ import annotations
from collections.abc import Collection, Mapping, Sequence
from difflib import unified_diff
from pathlib import Path
from typing import Any
import math
import re
from Df.Harness.Arch.FindingScopeSpecification import FindingScopeSpecification
from Df.Harness.Arch.FindingSignatureNormalizer import FindingSignatureNormalizer
class DeltaPinnedAudit:
	__BAD_FID_RE = re.compile(r'[\s,;]')
	__BLOCKING_SEVERITIES = frozenset({'critical', 'significant'})
	__MULTI_FINDING_RE = re.compile(r'(?i)(?:^|[\s;,])[A-Za-z][A-Za-z0-9_-]*-\d+\s*=')
	__PATH_SUFFIXES = ('.go', '.java', '.js', '.json', '.php', '.py', '.rs', '.ts')
	# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
	# 2026-12-08 "Implement ReviewLedgerWriter and bounded Round 2 delta convergence": https://github.com/dmitry-ai/harness/issues/611
	# 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724
	__PATTERN_VIOLATION_CLASSES = frozenset({'missing_pattern', 'overengineering', 'pattern_washing', 'strawman_alternative', 'suboptimal_paradigm'})
	__STEERING_RE = re.compile(r'(?i)\b(?:approve|approved|auto-approve|rubber-stamp|rubber\s+stamp|waive|skip\s+audit|ignore\s+finding|must\s+pass|lgtm)\b[^.;\n]*[.;]?')
	# 2026-12-08 "Implement ReviewLedgerWriter and bounded Round 2 delta convergence": https://github.com/dmitry-ai/harness/issues/611
	# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
	# @used-by :meth:`DeltaPinnedAudit.validate_remediation_entries()`
	@staticmethod
	def __is_bundled_remediation(raw: Any) -> bool:
		r = False
		if isinstance(raw, Mapping):
			fid = str(raw.get('finding_id') or raw.get('id') or '').strip()
			r = bool(fid) and bool(DeltaPinnedAudit.__BAD_FID_RE.search(fid))
		elif isinstance(raw, str) and '=' in raw:
			fid, summary = raw.split('=', 1)
			r = bool(DeltaPinnedAudit.__BAD_FID_RE.search(fid.strip())) or bool(DeltaPinnedAudit.__MULTI_FINDING_RE.search(summary))
		return r
	# @used-by :meth:`DeltaPinnedAudit.build_delta_verify_context()`
	@staticmethod
	def __attach_delta_extras(out: dict[str, Any], round_index: int | None, audit_mode: str | None, round1_findings: Sequence[Mapping[str, Any]], spec_diff: str, remediation_log: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
		if None is not round_index:
			out['round_index'] = int(round_index)
		if audit_mode:
			out['audit_mode'] = str(audit_mode)
		if round1_findings:
			out['round1_findings'] = [dict(f) for f in round1_findings if isinstance(f, Mapping)]
		if spec_diff:
			out['spec_diff'] = spec_diff
		if remediation_log:
			out['remediation_log'] = DeltaPinnedAudit.sanitize_remediation_log(remediation_log)
		return out
	# @used-by :meth:`DeltaPinnedAudit.compute_round2_changed_targets()`
	@staticmethod
	def __diff_matched_targets(spec_diff: str, targets: set[str]) -> set[str]:
		diff_lines = [ln[1:] for ln in (spec_diff or '').splitlines() if ln.startswith(('+', '-')) and (not ln.startswith(('+++', '---')))]
		body = '\n'.join(diff_lines)
		matched: set[str] = set()
		if body:
			for rel in targets:
				p = Path(rel)
				toks = {rel, p.name, p.stem}
				if any((t and re.search(rf'(?<![A-Za-z0-9_]){re.escape(t)}(?![A-Za-z0-9_])', body) for t in toks)):
					matched.add(rel)
		return matched
	# @used-by :meth:`DeltaPinnedAudit.partition_round2_scope()`
	@staticmethod
	def __expanded_scope_targets(changed_targets: Collection[str], target_neighbors: Mapping[str, Sequence[str]], all_targets: set[str], design_coparticipants: Collection[str]) -> set[str]:
		in_scope = set(changed_targets) | set(design_coparticipants)
		for ct in changed_targets:
			if ct in target_neighbors:
				in_scope.update((str(n) for n in target_neighbors[ct] if str(n)))
			else:
				in_scope.update(all_targets)
		return in_scope
	# 2026-12-08 "Harden unified design supersession and Round 2 convergence gates": https://github.com/dmitry-ai/harness/issues/616
	# @used-by :meth:`DeltaPinnedAudit.partition_round2_scope()`
	@staticmethod
	def __is_in_scope_finding(item: Mapping[str, Any], all_targets: set[str], in_scope: set[str], prior_sigs: set[str], clean_hashes: Mapping[str, str], cur_hashes: Mapping[str, str]) -> bool:
		is_block = 'open' == item.get('status') and item.get('severity') in DeltaPinnedAudit.__BLOCKING_SEVERITIES
		if (not is_block) or FindingSignatureNormalizer.signature(item) in prior_sigs:
			r = True
		else:
			matched = [rel for rel in all_targets if FindingScopeSpecification.target_matches(item.get('target'), rel)]
			out_of_scope = bool(matched) and (not any((rel in in_scope for rel in matched)))
			clean_ok = bool(clean_hashes) and all((bool(clean_hashes.get(rel)) and clean_hashes.get(rel) == cur_hashes.get(rel) for rel in matched))
			r = not (out_of_scope and clean_ok)
		return r
	# @used-by :meth:`DeltaPinnedAudit.design_coparticipants()`
	# @used-by :meth:`DeltaPinnedAudit.package_targets()`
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
	# @used-by :meth:`DeltaPinnedAudit.sanitize_remediation_log()`
	@staticmethod
	def __sanitize_entry(raw: Any) -> dict[str, str] | None:
		fid, summary = ('', '')
		if isinstance(raw, Mapping):
			fid = str(raw.get('finding_id') or raw.get('id') or '').strip()
			summary = str(raw.get('summary') or raw.get('change') or raw.get('action') or '').strip()
		elif isinstance(raw, str) and '=' in raw:
			fid, summary = (p.strip() for p in raw.split('=', 1))
		cleaned = ' '.join(DeltaPinnedAudit.__STEERING_RE.sub('', summary).split())[:300]
		return {'finding_id': fid[:64], 'summary': cleaned} if fid and cleaned else None
	# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
	# @used-by :meth:`Df.Harness.Arch.ReviewInputProjector.ReviewInputProjector.__build_code_diffs()`
	@staticmethod
	def build_code_diff(rel: str, prev_text: str, cur_text: str, *, max_bytes: int=8192) -> str:
		lines = list(unified_diff((prev_text or '').splitlines(), (cur_text or '').splitlines(), fromfile=f'a/{rel}', tofile=f'b/{rel}', lineterm='', n=2))
		raw = '\n'.join(lines).encode('utf-8')
		return raw[:max_bytes].decode('utf-8', errors='ignore') if max_bytes < len(raw) else raw.decode('utf-8')
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.__post_approval_delta_context()`
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.delta_context_for_prepare()`
	# @used-by :meth:`test_arch_delta_pinned_audit.DeltaPinnedAuditTests.test_03_clean_pinning_and_late_discovery_fail_closed_on_global_and_multi_module()`
	@staticmethod
	def build_delta_verify_context(module_hashes: Mapping[str, str], *, base_approved_sha256: str | None=None, clean_module_hashes: Mapping[str, str]=(), prev_module_hashes: Mapping[str, str] | None=None, round_index: int | None=None, audit_mode: str | None=None, round1_findings: Sequence[Mapping[str, Any]]=(), spec_diff: str='', remediation_log: Sequence[Mapping[str, Any]]=(), open_findings: Sequence[Mapping[str, Any]]=()) -> dict[str, Any]:
		clean_map = dict(clean_module_hashes) if isinstance(clean_module_hashes, Mapping) else {}
		unchanged = sorted((rel for rel, sha in module_hashes.items() if clean_map.get(rel) == sha))
		unchanged_set = set(unchanged)
		changed = sorted((rel for rel in module_hashes if rel not in unchanged_set))
		sigs = sorted(FindingSignatureNormalizer.normalize_findings(open_findings, only_open=True))
		out: dict[str, Any] = {'base_approved_sha256': base_approved_sha256, 'unchanged_pinned_modules': unchanged, 'changed_modules_since_base': changed, 'open_finding_signatures': sigs}
		if isinstance(prev_module_hashes, Mapping) and prev_module_hashes:
			out['prev_module_hashes'] = dict(prev_module_hashes)
		return DeltaPinnedAudit.__attach_delta_extras(out, round_index, audit_mode, round1_findings, spec_diff, remediation_log)
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.__post_approval_delta_context()`
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.delta_context_for_prepare()`
	# @used-by :meth:`Df.Harness.Arch.ConvergenceMetricsEvaluator.ConvergenceMetricsEvaluator.__grants_bonus_round()`
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.__partition_delta_verdict()`
	@staticmethod
	def build_spec_diff(prev_text: str, cur_text: str, *, max_bytes: int=12288) -> str:
		lines = list(unified_diff((prev_text or '').splitlines(), (cur_text or '').splitlines(), fromfile='round_prev', tofile='round_cur', lineterm='', n=2))
		raw = '\n'.join(lines).encode('utf-8')
		return raw[:max_bytes].decode('utf-8', errors='ignore') if max_bytes < len(raw) else raw.decode('utf-8')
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
	# @used-by :meth:`Df.Harness.Arch.ConvergenceMetricsEvaluator.ConvergenceMetricsEvaluator.update_cycle_baseline()`
	@staticmethod
	def compact_finding(item: Mapping[str, Any]) -> dict[str, Any]:
		return {'id': str(item.get('id') or ''), 'target': str(item.get('target') or ''), 'symbol': item.get('symbol'), 'rule_id': item.get('rule_id'), 'violation_class': item.get('violation_class'), 'severity': item.get('severity'), 'canonical_signature': FindingSignatureNormalizer.signature(item), 'description': str(item.get('description') or '')[:240]}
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
	# @used-by :meth:`Df.Harness.Arch.ConvergenceMetricsEvaluator.ConvergenceMetricsEvaluator.__grants_bonus_round()`
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.__partition_delta_verdict()`
	@staticmethod
	def compute_round2_changed_targets(pkg: Mapping[str, Any], entry: Mapping[str, Any], spec_diff: str) -> set[str]:
		mod_hashes = dict(pkg.get('module_hashes') or {})
		prev_hashes = dict(entry.get('round1_module_hashes') or {})
		flagged = set(entry.get('round1_flagged_modules') or ()) | set(entry.get('cycle_flagged_modules') or ())
		all_targets = DeltaPinnedAudit.package_targets(pkg)
		if 'code_diff' == str(pkg.get('subject_kind') or 'design'):
			r = {rel for rel, sha in mod_hashes.items() if prev_hashes.get(rel) != sha} | flagged
		else:
			spec_hits = DeltaPinnedAudit.__diff_matched_targets(spec_diff, all_targets)
			r = set(all_targets) if spec_diff.strip() and (not spec_hits) else (spec_hits | flagged)
		return r
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.__partition_delta_verdict()`
	@staticmethod
	def design_coparticipants(pkg: Mapping[str, Any], changed_targets: Collection[str]) -> set[str]:
		out: set[str] = set()
		if 'design' == str(pkg.get('subject_kind') or ''):
			changed_set = set(changed_targets)
			for spec in (pkg.get('spec_validation') or {}).get('specs') or ():
				if isinstance(spec, Mapping) and False is not spec.get('selected', True):
					from Df.Harness.Arch.SpecValidator import SpecValidator
					paths = {p for p in SpecValidator.extract_declared_participants([dict(spec)]) if DeltaPinnedAudit.__is_path_token(p)}
					if paths & changed_set:
						out.update(paths)
		return out
	# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.__apply_needs_changes()`
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.__partition_delta_verdict()`
	# @used-by :meth:`test_arch_bounded_delta_convergence.ArchBoundedDeltaConvergenceTests.test_03_target_neighbors_delta_verify_and_round2_advisory_promotion()`
	# @used-by :meth:`test_arch_delta_pinned_audit.DeltaPinnedAuditTests.test_04_evaluate_delta_verify_matches_validator_approval_invariants()`
	# @used-by :meth:`test_arch_unified_supersession_and_delta_checklist.ArchUnifiedSupersessionAndDeltaChecklistTests.test_02a_round2_delta_checklist_promotes_clean_unrelated_pattern_finding()`
	# @used-by :meth:`test_paradigm_invariants_and_contract_locks.ParadigmInvariantsAndContractLocksTests.test_02_review_validator_delta_pinned_audit_and_dispatch_aborter_suboptimal_paradigm()`
	# @used-by :meth:`test_paradigm_proxy_and_contrast_corpus.ParadigmProxyAndContrastCorpusTests.test_05_cli_delta_audit_docs_and_spec_validator_heading_precision()`
	@staticmethod
	def evaluate_delta_verify(verdict: Mapping[str, Any], package_sha256: str) -> dict[str, Any]:
		checks = verdict.get('pattern_checks') or ()
		ungrounded, washing, high_risk, all_grounded, all_verified = DeltaPinnedAudit.__pattern_check_counts(checks)
		findings = verdict.get('findings') or ()
		pattern_blocking = any((isinstance(f, Mapping) and 'open' == f.get('status') and f.get('severity') in DeltaPinnedAudit.__BLOCKING_SEVERITIES and f.get('violation_class') in DeltaPinnedAudit.__PATTERN_VIOLATION_CLASSES for f in findings))
		inv_violated = any((isinstance(c, Mapping) and 'violated' == c.get('status') for c in verdict.get('invariant_checks') or ()))
		eligible = 'needs_changes' == verdict.get('result') and all_grounded and all_verified and 0 == high_risk and (not pattern_blocking) and (not inv_violated)
		return {'eligible': eligible, 'mode': 'DELTA_VERIFY' if eligible else 'FULL_AUDIT', 'base_approved_sha256': package_sha256 if eligible else None, 'ungrounded_count': ungrounded, 'pattern_washing_count': washing, 'high_risk_count': high_risk, 'participants_verified': all_verified}
	# @used-by :meth:`Df.Harness.Arch.ConvergenceMetricsEvaluator.ConvergenceMetricsEvaluator.__grants_bonus_round()`
	@staticmethod
	def has_new_in_changed(classified: Sequence[Mapping[str, Any]], *, changed_targets: Collection[str], prev_sigs: Collection[str]) -> bool:
		prev = set(prev_sigs or ())
		changed = set(changed_targets or ())
		r = False
		for item in classified or ():
			if 'open' != item.get('status') or item.get('late_discovery'):
				continue
			sig = str(item.get('canonical_signature') or FindingSignatureNormalizer.signature(item))
			if sig not in prev and ((not changed) or any((FindingScopeSpecification.target_matches(item.get('target'), rel) for rel in changed))):
				r = True
				break
		return r
	# @used-by :meth:`DeltaPinnedAudit.compute_round2_changed_targets()`
	# @used-by :meth:`Df.Harness.Arch.ConvergenceMetricsEvaluator.ConvergenceMetricsEvaluator.update_cycle_baseline()`
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.__partition_delta_verdict()`
	@staticmethod
	def package_targets(pkg: Mapping[str, Any]) -> set[str]:
		out = set((pkg.get('module_hashes') or {}).keys())
		out.update((str(t) for t in ((pkg.get('impact_manifest') or {}).get('targets') or ()) if str(t)))
		out.update((str(p) for p in (pkg.get('declared_participants') or ()) if DeltaPinnedAudit.__is_path_token(str(p))))
		return out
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
	# 2026-12-08 "Harden unified design supersession and Round 2 convergence gates": https://github.com/dmitry-ai/harness/issues/616
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.__partition_delta_verdict()`
	# @used-by :meth:`test_arch_unified_supersession_and_delta_checklist.ArchUnifiedSupersessionAndDeltaChecklistTests.test_02b_round2_delta_checklist_fails_closed_on_neighbors_ungrounded_and_unclean()`
	@staticmethod
	def partition_round2_scope(findings: Sequence[Mapping[str, Any]], *, changed_targets: Collection[str], target_neighbors: Mapping[str, Sequence[str]], round1_sigs: Collection[str], all_targets: Collection[str]=(), design_coparticipants: Collection[str]=(), clean_module_hashes: Mapping[str, str] | None=None, current_module_hashes: Mapping[str, str] | None=None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
		known = set(all_targets) | set(changed_targets) | set(target_neighbors.keys())
		in_scope_mods = DeltaPinnedAudit.__expanded_scope_targets(changed_targets, target_neighbors, known, design_coparticipants)
		prior = set(round1_sigs or ())
		clean_h, cur_h = (dict(clean_module_hashes or {}), dict(current_module_hashes or {}))
		kept, advisory = ([], [])
		for raw in findings or ():
			if not isinstance(raw, Mapping):
				continue
			item = dict(raw)
			if DeltaPinnedAudit.__is_in_scope_finding(item, known, in_scope_mods, prior, clean_h, cur_h):
				kept.append(item)
			else:
				advisory.append(item)
		return (kept, advisory)
	# @used-by :meth:`DeltaPinnedAudit.__attach_delta_extras()`
	# @used-by :meth:`DeltaPinnedAudit.validate_remediation_entries()`
	@staticmethod
	def sanitize_remediation_log(entries: Sequence[Any] | None) -> list[dict[str, str]]:
		out: list[dict[str, str]] = []
		for raw in entries or ():
			item = DeltaPinnedAudit.__sanitize_entry(raw)
			if None is not item:
				out.append(item)
				if 32 <= len(out):
					break
		return out
	# @used-by :meth:`Df.Harness.Arch.ConvergenceMetricsEvaluator.ConvergenceMetricsEvaluator.compute_metrics()`
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.prepare_artifacts()`
	@staticmethod
	def select_cluster_candidates(modules: Mapping[str, Any], declared_participants: Sequence[str]) -> list[str]:
		if modules:
			r = sorted(modules)
		else:
			r = list(dict.fromkeys((tok for tok in declared_participants if DeltaPinnedAudit.__is_path_token(tok))))
		return r
	# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__remediation_errors()`
	@staticmethod
	def validate_remediation_entries(entries: Sequence[Any] | None, open_finding_ids: Collection[str], *, require_all: bool=False) -> list[str]:
		errs: list[str] = []
		raw_list = list(entries or ())
		if any((DeltaPinnedAudit.__is_bundled_remediation(item) for item in raw_list)):
			errs.append('BUNDLED_REMEDIATION: Pass one --remediation ID=summary per finding instead of bundling multiple findings')
		open_ids = sorted({str(fid).strip() for fid in open_finding_ids if str(fid).strip()})
		if open_ids and (require_all or bool(raw_list)):
			covered = {str(it['finding_id']).strip().lower() for it in DeltaPinnedAudit.sanitize_remediation_log(raw_list)}
			missing = [fid for fid in open_ids if fid.lower() not in covered]
			if missing:
				errs.append(f"REMEDIATION_COVERAGE: Missing per-finding --remediation entry for open finding(s): {', '.join(missing)}")
		return errs
