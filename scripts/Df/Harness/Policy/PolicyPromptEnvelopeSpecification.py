# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Register cross-platform POLICY role and PolicyPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/848
from __future__ import annotations
from pathlib import Path
import re
class PolicyPromptEnvelopeSpecification:
	MAX_PROMPT_CHARS = 320
	__ENVELOPE_RE = re.compile(r'^\s*Run\s+policy-input\s+on\s+(?P<proj>"[^"\r\n]+"|\'[^\'\r\n]+\'|[^\s"\']+)\s+--package\s+(?P<pkg>"[^"\r\n]+"|\'[^\'\r\n]+\'|[^\s"\']+)\s+and\s+return\s+bare\s+JSON\s+PolicyDeltaReport\.?\s*$')
	__FORBIDDEN_PATH_CHARS_RE = re.compile(r'[;|&`?!=\r\n]|(?:^|\s)--')
	__POLICY_PKG_PATH_RE = re.compile(r'^(?:[A-Za-z]:[/\\]|/)?(?:[^\s"\';|&`?!]+[/\\])?\ua616[/\\]data[/\\]policy-packages[/\\]policy-[A-Za-z0-9._-]+\.json$', re.I)
	__POLICY_PKG_RE = re.compile(r'policy-packages[/\\]policy-[A-Za-z0-9._-]+\.json', re.I)
	# @used-by :meth:`PolicyPromptEnvelopeSpecification.build_prompt()`
	@staticmethod
	def __quote_if_needed(raw: str) -> str:
		val = raw.strip().replace('\\', '/')
		return f'"{val}"' if any((ch.isspace() for ch in val)) else val
	# @used-by :meth:`PolicyPromptEnvelopeSpecification.issues()`
	@staticmethod
	def __validate_envelope_args(proj_raw: str, pkg_raw: str) -> list[str]:
		proj = proj_raw.strip('"\'')
		pkg = pkg_raw.strip('"\'')
		errs: list[str] = []
		if (not proj) or None is not PolicyPromptEnvelopeSpecification.__FORBIDDEN_PATH_CHARS_RE.search(proj) or 2 < len(proj.split()):
			errs.append('policy prompt project_root argument contains forbidden narrative or shell metacharacters')
		if None is PolicyPromptEnvelopeSpecification.__POLICY_PKG_PATH_RE.fullmatch(pkg):
			errs.append('policy prompt --package must be a clean policy package path (\ua616/data/policy-packages/policy-*.json)')
		return errs
	# @used-by :meth:`test_policy_provenance_and_circuit_breaker.PolicyProvenanceAndCircuitBreakerTests.test_01_strategist_trace_policy_supports_policy_role_receipts_and_envelope()`
	# @used-by :meth:`test_policy_verifier_role_and_envelope.PolicyVerifierRoleAndEnvelopeTests.test_03_policy_prompt_envelope_specification_enforces_strict_template_and_320_char_cap()`
	# @used-by :meth:`test_policy_verifier_role_and_envelope.PolicyVerifierRoleAndEnvelopeTests.test_04_review_prompt_and_isolation_gates_enforce_policy_verifier_across_surfaces_and_budget()`
	@staticmethod
	def build_prompt(project_root: str | Path, package_rel: str) -> str:
		proj = PolicyPromptEnvelopeSpecification.__quote_if_needed(str(project_root))
		pkg = PolicyPromptEnvelopeSpecification.__quote_if_needed(str(package_rel))
		prompt = f'Run policy-input on {proj} --package {pkg} and return bare JSON PolicyDeltaReport.'
		errs = PolicyPromptEnvelopeSpecification.issues(prompt)
		if errs:
			raise ValueError('; '.join(errs))
		return prompt
	# @used-by :meth:`test_policy_verifier_role_and_envelope.PolicyVerifierRoleAndEnvelopeTests.test_03_policy_prompt_envelope_specification_enforces_strict_template_and_320_char_cap()`
	@staticmethod
	def is_policy_package_text(text: str) -> bool:
		return None is not PolicyPromptEnvelopeSpecification.__POLICY_PKG_RE.search(str(text or ''))
	# @used-by :meth:`Df.Harness.Arch.StrategistTracePolicy.StrategistTracePolicy.__policy_prompt_defects()`
	# @used-by :meth:`Df.Harness.Gate.ReviewPromptPreToolGate.ReviewPromptPreToolGate.__check_policy_text()`
	# @used-by :meth:`PolicyPromptEnvelopeSpecification.build_prompt()`
	# @used-by :meth:`test_policy_verifier_role_and_envelope.PolicyVerifierRoleAndEnvelopeTests.test_03_policy_prompt_envelope_specification_enforces_strict_template_and_320_char_cap()`
	@staticmethod
	def issues(prompt_text: str) -> list[str]:
		errs: list[str] = []
		if not isinstance(prompt_text, str) or (not prompt_text.strip()):
			errs.append('policy prompt must be a non-empty canonical envelope')
		else:
			if '\n' in prompt_text or '\r' in prompt_text:
				errs.append('policy prompt must be a single line without parent narrative')
			if PolicyPromptEnvelopeSpecification.MAX_PROMPT_CHARS < len(prompt_text):
				errs.append(f'policy prompt exceeds {PolicyPromptEnvelopeSpecification.MAX_PROMPT_CHARS} chars ({len(prompt_text)})')
			m = PolicyPromptEnvelopeSpecification.__ENVELOPE_RE.fullmatch(prompt_text)
			if None is m:
				errs.append('policy prompt must strictly match "Run policy-input on <project> --package <policy-pkg> and return bare JSON PolicyDeltaReport." without extra prose')
			else:
				errs.extend(PolicyPromptEnvelopeSpecification.__validate_envelope_args(m.group('proj'), m.group('pkg')))
		return errs