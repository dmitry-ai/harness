# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Implement StrategistTracePolicy and cross-platform arch-pivot-input provenance": https://github.com/dmitry-ai/harness/issues/824
from __future__ import annotations
from collections.abc import Iterable, Mapping
from typing import Any
import re
from Df.Harness.Arch.PivotPromptEnvelopeSpecification import PivotPromptEnvelopeSpecification
from Df.Harness.Review.PromptBiasSpecification import PromptBiasSpecification
class StrategistTracePolicy:
	ROLE_AA = 'AA'
	ROLE_ARCH = 'ARCH'
	# 2026-12-23 "Implement POLICY provenance verification and circuit breaker": https://github.com/dmitry-ai/harness/issues/849
	ROLE_POLICY = 'POLICY'
	ROLE_STRATEGIST = 'STRATEGIST'
	__BARE_PIVOT_REF_RE = re.compile(r'^(?:\ua616|_/\ua616)[/\\]data[/\\]arch-reviews[/\\]packages[/\\]pivot-[A-Za-z0-9._-]+\.json$', re.I)
	__BARE_POLICY_REF_RE = re.compile(r'^(?:\ua616|_/\ua616)[/\\]data[/\\]policy-packages[/\\]policy-[A-Za-z0-9._-]+\.json$', re.I)
	__PIVOT_RECEIPT_START_RE = re.compile(r'\{\s*"arch_pivot_input"\s*:')
	__POLICY_RECEIPT_START_RE = re.compile(r'\{\s*"policy_input"\s*:')
	__SYS_MSG_RE = re.compile(r'^(?:The following is a <SYSTEM_MESSAGE>[^\r\n]*\r?\n\s*)?<SYSTEM_MESSAGE>\s*\[Message\][^\r\n]*?\bcontent=(.*?)\r?\n?</SYSTEM_MESSAGE>\s*$', re.S)
	__USER_REQ_RE = re.compile(r'^\s*<USER_REQUEST>\r?\n(.*?)\r?\n</USER_REQUEST>\s*$', re.S)
	# 2026-12-23 "Implement POLICY provenance verification and circuit breaker": https://github.com/dmitry-ai/harness/issues/849
	# @used-by :meth:`StrategistTracePolicy.__policy_prompt_defects()`
	# @used-by :meth:`StrategistTracePolicy.__strategist_prompt_defects()`
	@classmethod
	def __envelope_prompt_defects(cls, prompts: Iterable[str] | None, bare_re: re.Pattern[str], issues_fn: Any, empty_msg: str) -> list[str]:
		real, has_cipher = cls.__split_envelope_prompts(prompts, bare_re)
		errs = list(dict.fromkeys((issue for p in real for issue in issues_fn(p))))
		if (not real) and (not has_cipher):
			errs.append(empty_msg)
		return errs
	# 2026-12-23 "Implement POLICY provenance verification and circuit breaker": https://github.com/dmitry-ai/harness/issues/849
	# @used-by :meth:`StrategistTracePolicy.prompt_defects()`
	@classmethod
	def __policy_prompt_defects(cls, prompts: Iterable[str] | None) -> list[str]:
		from Df.Harness.Policy.PolicyPromptEnvelopeSpecification import PolicyPromptEnvelopeSpecification
		return cls.__envelope_prompt_defects(prompts, cls.__BARE_POLICY_REF_RE, PolicyPromptEnvelopeSpecification.issues, 'policy prompt must be a non-empty canonical envelope')
	# @used-by :meth:`StrategistTracePolicy.__envelope_prompt_defects()`
	@classmethod
	def __split_envelope_prompts(cls, prompts: Iterable[str] | None, bare_re: re.Pattern[str]) -> tuple[list[str], bool]:
		real: list[str] = []
		has_cipher = False
		for raw in prompts or ():
			unwrapped = cls.__unwrap_transport_prompt(raw)
			txt = unwrapped.strip()
			if (not txt) or bare_re.fullmatch(txt):
				continue
			if txt.startswith('gAAAAA') and (not any((ch.isspace() for ch in txt))):
				has_cipher = True
			else:
				real.append(unwrapped)
		return (real, has_cipher)
	# @used-by :meth:`StrategistTracePolicy.prompt_defects()`
	@classmethod
	def __strategist_prompt_defects(cls, prompts: Iterable[str] | None) -> list[str]:
		return cls.__envelope_prompt_defects(prompts, cls.__BARE_PIVOT_REF_RE, PivotPromptEnvelopeSpecification.issues, 'strategist prompt must be a non-empty canonical envelope')
	# @used-by :meth:`StrategistTracePolicy.__split_envelope_prompts()`
	@classmethod
	def __unwrap_transport_prompt(cls, raw: Any) -> str:
		if not isinstance(raw, str):
			r = ''
		else:
			m_sys = cls.__SYS_MSG_RE.fullmatch(raw.strip())
			m_usr = cls.__USER_REQ_RE.fullmatch(raw) if None is m_sys else None
			r = m_sys.group(1) if None is not m_sys else (m_usr.group(1) if None is not m_usr else raw)
		return r
	# @used-by :func:`Df.Harness.lib.trace_review.dfh_review_trace_defects()`
	# @used-by :meth:`Df.Harness.Platform.Codex.ReviewProver.ReviewProver.__collect_arch_review_inputs()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.ReviewProver.ReviewProver.run()`
	# @used-by :meth:`test_arch_strategist_provenance.ArchStrategistProvenanceTests.test_01_strategist_trace_policy_contracts_and_bare_workspace_binding()`
	# @used-by :meth:`test_policy_provenance_and_circuit_breaker.PolicyProvenanceAndCircuitBreakerTests.test_01_strategist_trace_policy_supports_policy_role_receipts_and_envelope()`
	@classmethod
	def allows_target_repo_roots(cls, role: str | None) -> bool:
		return str(role or '').strip().upper() in (cls.ROLE_ARCH, cls.ROLE_STRATEGIST)
	# 2026-12-23 "Implement POLICY provenance verification and circuit breaker": https://github.com/dmitry-ai/harness/issues/849
	# @used-by :func:`Df.Harness.lib.ag_review_wait._match_ag_output()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.ReviewProver.ReviewProver.__anchored_header_slices()`
	# @used-by :meth:`test_arch_strategist_provenance.ArchStrategistProvenanceTests.test_01_strategist_trace_policy_contracts_and_bare_workspace_binding()`
	# @used-by :meth:`test_policy_provenance_and_circuit_breaker.PolicyProvenanceAndCircuitBreakerTests.test_01_strategist_trace_policy_supports_policy_role_receipts_and_envelope()`
	@classmethod
	def extract_anchored_receipt_headers(cls, text: str, role: str | None) -> list[str]:
		from Df.Harness.Arch.RoundProofSliceSpecification import RoundProofSliceSpecification
		start_re = cls.__PIVOT_RECEIPT_START_RE if cls.is_strategist(role) else (cls.__POLICY_RECEIPT_START_RE if cls.is_policy(role) else None)
		if None is not start_re:
			r: list[str] = []
			for start_m in start_re.finditer(text):
				cm = RoundProofSliceSpecification.CONTENT_KEY_RE.search(text, start_m.end())
				if None is not cm:
					r.append(text[start_m.start():cm.start()].rstrip() + '\n}')
		else:
			r = RoundProofSliceSpecification.extract_anchored_receipt_headers(text)
		return r
	# @used-by :func:`Df.Harness.lib.trace_review._arch_index_packages()`
	@staticmethod
	def index_package_digests(data: Any) -> tuple[bool, set[str]]:
		if isinstance(data, Mapping):
			r: tuple[bool, set[str]] = (True, set(data.get('packages') or ()))
		else:
			r = (False, set())
		return r
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.authenticate_strategist_report()`
	# @used-by :meth:`Df.Harness.Platform.Antigravity.ProofVerifier.ProofVerifier.run()`
	# @used-by :meth:`Df.Harness.Platform.Codex.ProofVerifier.ProofVerifier.run()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.ProofVerifier.ProofVerifier.run()`
	# @used-by :meth:`Df.Harness.Policy.SubagentPolicyVerifierAdapter.SubagentPolicyVerifierAdapter.verify()`
	# @used-by :meth:`test_arch_clean_slate_cegar_pivot.ArchCleanSlateCegarPivotReplayTests.test_05_negative_security_matrix_envelope_spoof_builder_and_invariant_waiver_blocks()`
	# @used-by :meth:`test_arch_strategist_provenance.ArchStrategistProvenanceTests.test_01_strategist_trace_policy_contracts_and_bare_workspace_binding()`
	# @used-by :meth:`test_policy_provenance_and_circuit_breaker.PolicyProvenanceAndCircuitBreakerTests.test_01_strategist_trace_policy_supports_policy_role_receipts_and_envelope()`
	@classmethod
	def infer_role(cls, native: Mapping[str, Any] | None) -> str:
		meta = native.get('executor_metadata') if isinstance(native, Mapping) else None
		explicit = str(meta.get('role') or '').strip() if isinstance(meta, Mapping) else ''
		if explicit:
			r = explicit
		else:
			agent = str((native or {}).get('agent_name') or '').strip().lower()
			if 'arch-strategist' in agent:
				r = cls.ROLE_STRATEGIST
			# 2026-12-23 "Implement POLICY provenance verification and circuit breaker": https://github.com/dmitry-ai/harness/issues/849
			elif 'policy-verifier' in agent:
				r = cls.ROLE_POLICY
			elif 'arch-auditor' in agent:
				r = cls.ROLE_ARCH
			else:
				r = cls.ROLE_AA
		return r
	# 2026-12-23 "Implement POLICY provenance verification and circuit breaker": https://github.com/dmitry-ai/harness/issues/849
	# @used-by :func:`Df.Harness.lib.ag_review_wait._ag_review_input_cmds()`
	# @used-by :func:`Df.Harness.lib.codex_metadata.dfh_codex_review_inputs()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.ReviewProver.ReviewProver.__extract_part_receipts()`
	# @used-by :meth:`test_arch_strategist_provenance.ArchStrategistProvenanceTests.test_01_strategist_trace_policy_contracts_and_bare_workspace_binding()`
	# @used-by :meth:`test_policy_provenance_and_circuit_breaker.PolicyProvenanceAndCircuitBreakerTests.test_01_strategist_trace_policy_supports_policy_role_receipts_and_envelope()`
	@classmethod
	def is_input_command(cls, cmd_text: str, role: str | None) -> bool:
		txt = str(cmd_text or '')
		if cls.is_strategist(role):
			r = 'arch-pivot-input' in txt
		elif cls.is_policy(role):
			r = 'policy-input' in txt
		else:
			r = 'review-input' in txt
		return r
	# 2026-12-23 "Implement POLICY provenance verification and circuit breaker": https://github.com/dmitry-ai/harness/issues/849
	# @used-by :meth:`Df.Harness.Platform.Antigravity.ReviewProver.ReviewProver.__slice_round()`
	# @used-by :meth:`Df.Harness.Platform.Codex.ReviewProver.ReviewProver.__collect_arch_review_inputs()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.ReviewProver.ReviewProver.run()`
	# @used-by :meth:`Df.Harness.Policy.SubagentPolicyVerifierAdapter.SubagentPolicyVerifierAdapter.verify()`
	# @used-by :meth:`StrategistTracePolicy.extract_anchored_receipt_headers()`
	# @used-by :meth:`StrategistTracePolicy.is_input_command()`
	# @used-by :meth:`StrategistTracePolicy.prompt_defects()`
	# @used-by :meth:`test_policy_provenance_and_circuit_breaker.PolicyProvenanceAndCircuitBreakerTests.test_01_strategist_trace_policy_supports_policy_role_receipts_and_envelope()`
	@classmethod
	def is_policy(cls, role: str | None) -> bool:
		return cls.ROLE_POLICY == str(role or '').strip().upper()
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.authenticate_strategist_report()`
	# @used-by :meth:`Df.Harness.Platform.Antigravity.ReviewProver.ReviewProver.__slice_round()`
	# @used-by :meth:`StrategistTracePolicy.extract_anchored_receipt_headers()`
	# @used-by :meth:`StrategistTracePolicy.is_input_command()`
	# @used-by :meth:`StrategistTracePolicy.prompt_defects()`
	# @used-by :meth:`test_arch_clean_slate_cegar_pivot.ArchCleanSlateCegarPivotReplayTests.test_05_negative_security_matrix_envelope_spoof_builder_and_invariant_waiver_blocks()`
	# @used-by :meth:`test_arch_strategist_provenance.ArchStrategistProvenanceTests.test_01_strategist_trace_policy_contracts_and_bare_workspace_binding()`
	@classmethod
	def is_strategist(cls, role: str | None) -> bool:
		return cls.ROLE_STRATEGIST == str(role or '').strip().upper()
	# 2026-12-23 "Implement POLICY provenance verification and circuit breaker": https://github.com/dmitry-ai/harness/issues/849
	# @used-by :func:`Df.Harness.lib.trace_review._read_verified_package_repo()`
	# @used-by :meth:`test_arch_strategist_provenance.ArchStrategistProvenanceTests.test_01_strategist_trace_policy_contracts_and_bare_workspace_binding()`
	# @used-by :meth:`test_policy_provenance_and_circuit_breaker.PolicyProvenanceAndCircuitBreakerTests.test_01_strategist_trace_policy_supports_policy_role_receipts_and_envelope()`
	@staticmethod
	def package_stem_matches_sha(stem: str, sha: str) -> bool:
		return stem.endswith('-' + sha[:16]) or (stem.startswith(('pivot-', 'policy-')) and stem.endswith('-' + sha[:12]))
	# 2026-12-23 "Implement POLICY provenance verification and circuit breaker": https://github.com/dmitry-ai/harness/issues/849
	# @used-by :func:`Df.Harness.lib.trace_review.dfh_review_trace_defects()`
	# @used-by :meth:`test_policy_provenance_and_circuit_breaker.PolicyProvenanceAndCircuitBreakerTests.test_01_strategist_trace_policy_supports_policy_role_receipts_and_envelope()`
	@classmethod
	def prompt_defects(cls, prompts: Iterable[str] | None, *, role: str | None='AA') -> list[str]:
		if cls.is_strategist(role):
			r = cls.__strategist_prompt_defects(prompts)
		elif cls.is_policy(role):
			r = cls.__policy_prompt_defects(prompts)
		else:
			review_kind = 'arch' if cls.ROLE_ARCH == str(role or '').strip().upper() else 'upwork'
			r = PromptBiasSpecification(review_kind=review_kind).collect_issues(prompts)
		return r
	# 2026-12-23 "Implement POLICY provenance verification and circuit breaker": https://github.com/dmitry-ai/harness/issues/849
	# @used-by :func:`Df.Harness.lib.ag_review_wait._match_ag_receipt()`
	# @used-by :func:`Df.Harness.lib.codex_metadata._match_review_receipt()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.ReviewProver.ReviewProver.__match_part_receipts()`
	# @used-by :meth:`test_arch_strategist_provenance.ArchStrategistProvenanceTests.test_01_strategist_trace_policy_contracts_and_bare_workspace_binding()`
	# @used-by :meth:`test_policy_provenance_and_circuit_breaker.PolicyProvenanceAndCircuitBreakerTests.test_01_strategist_trace_policy_supports_policy_role_receipts_and_envelope()`
	@classmethod
	def receipt_key(cls, role: str | None) -> str:
		return {cls.ROLE_ARCH: 'arch_review_input', cls.ROLE_POLICY: 'policy_input', cls.ROLE_STRATEGIST: 'arch_pivot_input'}.get(str(role or '').strip().upper(), 'upwork_review_input')
