# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Add canonical finding signatures and delta-pinned audit clustering": https://github.com/dmitry-ai/harness/issues/572
from __future__ import annotations
from collections.abc import Mapping, Sequence
from typing import Any
import keyword
import re
from Df.Harness.Issue.RepoLocator import V2_CODE_RELS
class FindingSignatureNormalizer:
	__CODE_PREFIXES = tuple((f'{p}/' for p in (*V2_CODE_RELS, 'code')))
	__NON_CODE_EXTS = frozenset({'html', 'json', 'md', 'rst', 'toml', 'txt', 'xml', 'yaml', 'yml'})
	__WS_RE = re.compile(r'\s+')
	__WT_PREFIX_RE = re.compile(r'^(?:_/)?\ua616/data/worktrees/[^/]+/')
	# @used-by :meth:`FindingSignatureNormalizer.__parse_target()`
	@staticmethod
	def __is_dotted_python(tok: str) -> bool:
		if '/' in tok:
			r = False
		else:
			parts = tok.split('.')
			r = 3 <= len(parts) and parts[-1].lower() not in FindingSignatureNormalizer.__NON_CODE_EXTS and all((p.isidentifier() and (not keyword.iskeyword(p)) for p in parts))
		return r
	# @used-by :meth:`FindingSignatureNormalizer.__parse_target()`
	@staticmethod
	def __parse_dotted(tok: str) -> tuple[str, str]:
		parts = tok.split('.')
		if 4 <= len(parts) and parts[-2] == parts[-3]:
			mod_parts, sym = (parts[:-2], parts[-1])
		elif 3 <= len(parts) and parts[-2][:1].isupper() and (not parts[-1][:1].isupper()):
			mod_parts, sym = (parts[:-1], parts[-1])
		elif 3 <= len(parts) and parts[-1] == parts[-2]:
			mod_parts, sym = (parts[:-1], parts[-1])
		else:
			mod_parts, sym = (parts, '')
		norm_p = FindingSignatureNormalizer.__strip_prefixes('/'.join(mod_parts) + '.py')
		return (norm_p.casefold(), sym.strip().casefold())
	# @used-by :meth:`FindingSignatureNormalizer.normalize_target_symbol()`
	# @used-by :meth:`FindingSignatureNormalizer.signature()`
	@staticmethod
	def __parse_target(raw_target: Any) -> tuple[str, str]:
		cleaned = FindingSignatureNormalizer.__WS_RE.sub(' ', str(raw_target or '').strip()).strip('`"\'')
		if not cleaned:
			r = ('*', '')
		elif FindingSignatureNormalizer.__is_dotted_python(cleaned):
			r = FindingSignatureNormalizer.__parse_dotted(cleaned)
		else:
			r = FindingSignatureNormalizer.__split_path_and_suffix(cleaned)
		return r
	# @used-by :meth:`FindingSignatureNormalizer.__parse_target()`
	@staticmethod
	def __split_path_and_suffix(cleaned: str) -> tuple[str, str]:
		sym = ''
		base = cleaned
		if '#' in base:
			base, sym = base.split('#', 1)
		elif ':' in base and (2 > len(base) or ':' != base[1]):
			head, tail = base.rsplit(':', 1)
			base = head
			sym = '' if tail.isdigit() else tail
		norm_p = FindingSignatureNormalizer.__strip_prefixes(base)
		return ((norm_p or '*').casefold(), sym.strip().casefold())
	# @used-by :meth:`FindingSignatureNormalizer.__parse_dotted()`
	# @used-by :meth:`FindingSignatureNormalizer.__split_path_and_suffix()`
	@staticmethod
	def __strip_prefixes(raw: str) -> str:
		r = raw.strip().replace('\\', '/')
		while r.startswith('./') or r.startswith('/'):
			r = r[2:] if r.startswith('./') else r[1:]
		m_wt = FindingSignatureNormalizer.__WT_PREFIX_RE.match(r)
		if None is not m_wt:
			r = r[m_wt.end():]
		for pfx in FindingSignatureNormalizer.__CODE_PREFIXES:
			if r.startswith(pfx):
				r = r[len(pfx):]
				break
		if r.startswith('scripts/') and '/' in r[len('scripts/'):]:
			r = r[len('scripts/'):]
		return r
	# @used-by :meth:`Df.Harness.Arch.DeltaPinnedAudit.DeltaPinnedAudit.classify_late_discoveries()`
	# @used-by :meth:`test_arch_delta_pinned_audit.DeltaPinnedAuditTests.test_01_finding_signature_normalizer_and_validator_symbol_rule_id()`
	@staticmethod
	def annotate_finding(finding: Mapping[str, Any]) -> dict[str, Any]:
		return {**dict(finding), 'canonical_signature': FindingSignatureNormalizer.signature(finding)}
	# @used-by :meth:`Df.Harness.Arch.ConvergenceMetricsEvaluator.ConvergenceMetricsEvaluator.update_cycle_baseline()`
	# @used-by :meth:`Df.Harness.Arch.DeltaPinnedAudit.DeltaPinnedAudit.build_delta_verify_context()`
	# @used-by :meth:`test_arch_delta_pinned_audit.DeltaPinnedAuditTests.test_01_finding_signature_normalizer_and_validator_symbol_rule_id()`
	@staticmethod
	def normalize_findings(findings: Sequence[Mapping[str, Any]], *, only_open: bool=True) -> set[str]:
		return {FindingSignatureNormalizer.signature(f) for f in findings or () if isinstance(f, Mapping) and ((not only_open) or 'open' == f.get('status'))}
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# @used-by :meth:`Df.Harness.Arch.AdrPrecedentStore.AdrPrecedentStore.build_precedent_key()`
	# @used-by :meth:`Df.Harness.Arch.AdrPrecedentStore.AdrPrecedentStore.record_precedent()`
	# @used-by :meth:`Df.Harness.Arch.AdrPrecedentStore.AdrPrecedentStore.scoped_precedents()`
	# @used-by :meth:`FindingSignatureNormalizer.precedent_key()`
	@staticmethod
	def normalize_target_symbol(target: Any, symbol: Any=None) -> tuple[str, str]:
		norm_path, extracted_sym = FindingSignatureNormalizer.__parse_target(target)
		explicit_sym = str(symbol or '').strip().casefold()
		sym = explicit_sym or extracted_sym
		if '*' != norm_path and (not sym):
			sym = '__module__'
		return (norm_path, sym or '*')
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# @used-by :meth:`Df.Harness.Arch.AdrPrecedentStore.AdrPrecedentStore.is_covered_by_precedent()`
	# @used-by :meth:`Df.Harness.Arch.RemediationPolicy.RemediationPolicy.__build_adr_card()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_04a_precedent_keys_and_user_consent_verification()`
	@staticmethod
	def precedent_key(finding: Mapping[str, Any]) -> str:
		norm_path, sym = FindingSignatureNormalizer.normalize_target_symbol(finding.get('target'), finding.get('symbol'))
		vcls = str(finding.get('violation_class') or 'other').strip().casefold() or 'other'
		return f'{norm_path}|{sym}|{vcls}'
	# @used-by :func:`Df.Core.lib.lang.call._invoke_named()`
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.__open_artifact_sigs()`
	# @used-by :meth:`Df.Harness.Arch.ConvergenceMetricsEvaluator.ConvergenceMetricsEvaluator.split_signatures()`
	# @used-by :meth:`Df.Harness.Arch.DeltaPinnedAudit.DeltaPinnedAudit.__is_in_scope_finding()`
	# @used-by :meth:`Df.Harness.Arch.DeltaPinnedAudit.DeltaPinnedAudit.compact_finding()`
	# @used-by :meth:`Df.Harness.Arch.DeltaPinnedAudit.DeltaPinnedAudit.has_new_in_changed()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__invoke_anchor()`
	# @used-by :meth:`Df.Qa.Trace.Frame.Frame.__resolveSig()`
	# @used-by :meth:`FindingSignatureNormalizer.annotate_finding()`
	# @used-by :meth:`FindingSignatureNormalizer.normalize_findings()`
	# @used-by :meth:`test_arch_delta_pinned_audit.DeltaPinnedAuditTests.test_01_finding_signature_normalizer_and_validator_symbol_rule_id()`
	# @used-by :meth:`test_df_core_text_misc.DfCoreTextMiscTests.test_caller_and_reflection_param()`
	# @used-by :meth:`test_policy_timeout_and_pretool_retry.PolicyTimeoutAndPretoolRetryTests.test_04_r1_fixes_shared_ask_question_deadline_fail_closed_retry_cas_and_port_default()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_budget_evaluator_disables_code_workspace_ceilings_while_preserving_client_scoping()`
	# @used-by :meth:`test_worker_semaphore_and_xdist.WorkerSemaphoreAndXdistTests.test_pytest_worksteal_runner_and_cli_runner_option()`
	@staticmethod
	def signature(finding: Mapping[str, Any]) -> str:
		norm_path, extracted_sym = FindingSignatureNormalizer.__parse_target(finding.get('target'))
		explicit_sym = str(finding.get('symbol') or '').strip().casefold()
		symbol_part = explicit_sym or extracted_sym or '*'
		explicit_rule = str(finding.get('rule_id') or '').strip().casefold()
		rule_part = explicit_rule or str(finding.get('violation_class') or 'other').strip().casefold() or 'other'
		return f'{norm_path}|{symbol_part}|{rule_part}'
