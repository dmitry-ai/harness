# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Register cross-platform arch-strategist role and PivotPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/823
from __future__ import annotations
from pathlib import Path
import re
class PivotPromptEnvelopeSpecification:
	MAX_PROMPT_CHARS = 320
	__ENVELOPE_RE = re.compile(r'^\s*Run\s+arch-pivot-input\s+on\s+(?P<proj>"[^"\r\n]+"|\'[^\'\r\n]+\'|[^\s"\']+)\s+--package\s+(?P<pkg>"[^"\r\n]+"|\'[^\'\r\n]+\'|[^\s"\']+)\s+and\s+return\s+bare\s+JSON\s+StrategicPivotReport\.?\s*$')
	__FORBIDDEN_PATH_CHARS_RE = re.compile(r'[;|&`?!=\r\n]|(?:^|\s)--')
	__PIVOT_PKG_PATH_RE = re.compile(r'^(?:[A-Za-z]:[/\\]|/)?(?:[^\s"\';|&`?!]+[/\\])?\ua616[/\\]data[/\\]arch-reviews[/\\]packages[/\\]pivot-[A-Za-z0-9._-]+\.json$', re.I)
	__PIVOT_PKG_RE = re.compile(r'arch-reviews[/\\]packages[/\\]pivot-[A-Za-z0-9._-]+\.json', re.I)
	# @used-by :meth:`PivotPromptEnvelopeSpecification.build_prompt()`
	@staticmethod
	def __quote_if_needed(raw: str) -> str:
		val = raw.strip().replace('\\', '/')
		return f'"{val}"' if any((ch.isspace() for ch in val)) else val
	# @used-by :meth:`PivotPromptEnvelopeSpecification.issues()`
	@staticmethod
	def __validate_envelope_args(proj_raw: str, pkg_raw: str) -> list[str]:
		proj = proj_raw.strip('"\'')
		pkg = pkg_raw.strip('"\'')
		errs: list[str] = []
		if (not proj) or None is not PivotPromptEnvelopeSpecification.__FORBIDDEN_PATH_CHARS_RE.search(proj) or 2 < len(proj.split()):
			errs.append('strategist prompt project_root argument contains forbidden narrative or shell metacharacters')
		if None is PivotPromptEnvelopeSpecification.__PIVOT_PKG_PATH_RE.fullmatch(pkg):
			errs.append('strategist prompt --package must be a clean pivot package path (ꘖ/data/arch-reviews/packages/pivot-*.json)')
		return errs
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.prepare_pivot()`
	# @used-by :meth:`test_arch_clean_slate_cegar_pivot.ArchCleanSlateCegarPivotReplayTests.test_05_negative_security_matrix_envelope_spoof_builder_and_invariant_waiver_blocks()`
	# @used-by :meth:`test_arch_strategist_provenance.ArchStrategistProvenanceTests.test_02_trace_review_enforces_envelope_and_grants_pivot_target_repo_access()`
	# @used-by :meth:`test_arch_strategist_provenance.ArchStrategistProvenanceTests.test_06_antigravity_system_message_unwrap_and_live_pretool_isolation_parity()`
	# @used-by :meth:`test_arch_strategist_role_and_envelope.ArchStrategistRoleAndEnvelopeTests.test_03_pivot_prompt_envelope_specification_enforces_strict_template_and_320_char_cap()`
	# @used-by :meth:`test_arch_strategist_role_and_envelope.ArchStrategistRoleAndEnvelopeTests.test_04_review_prompt_pre_tool_gate_enforces_strategist_envelope_across_surfaces_and_hook_budget()`
	@staticmethod
	def build_prompt(project_root: str | Path, package_rel: str) -> str:
		proj = PivotPromptEnvelopeSpecification.__quote_if_needed(str(project_root))
		pkg = PivotPromptEnvelopeSpecification.__quote_if_needed(str(package_rel))
		prompt = f'Run arch-pivot-input on {proj} --package {pkg} and return bare JSON StrategicPivotReport.'
		errs = PivotPromptEnvelopeSpecification.issues(prompt)
		if errs:
			raise ValueError('; '.join(errs))
		return prompt
	# @used-by :meth:`Df.Harness.Gate.ReviewPromptPreToolGate.ReviewPromptPreToolGate.__check_send_message()`
	@staticmethod
	def is_pivot_package_text(text: str) -> bool:
		return None is not PivotPromptEnvelopeSpecification.__PIVOT_PKG_RE.search(str(text or ''))
	# @used-by :meth:`Df.Harness.Arch.StrategistTracePolicy.StrategistTracePolicy.__strategist_prompt_defects()`
	# @used-by :meth:`Df.Harness.Gate.ReviewPromptPreToolGate.ReviewPromptPreToolGate.__check_strategist_text()`
	# @used-by :meth:`PivotPromptEnvelopeSpecification.build_prompt()`
	# @used-by :meth:`test_arch_strategic_pivot_store_and_reset.ArchStrategicPivotStoreAndResetTests.test_01_sterile_packager_builds_blob_diffs_and_verified_pivot_input()`
	# @used-by :meth:`test_arch_strategist_role_and_envelope.ArchStrategistRoleAndEnvelopeTests.test_03_pivot_prompt_envelope_specification_enforces_strict_template_and_320_char_cap()`
	@staticmethod
	def issues(prompt_text: str) -> list[str]:
		errs: list[str] = []
		if not isinstance(prompt_text, str) or (not prompt_text.strip()):
			errs.append('strategist prompt must be a non-empty canonical envelope')
		else:
			if '\n' in prompt_text or '\r' in prompt_text:
				errs.append('strategist prompt must be a single line without parent narrative')
			if PivotPromptEnvelopeSpecification.MAX_PROMPT_CHARS < len(prompt_text):
				errs.append(f'strategist prompt exceeds {PivotPromptEnvelopeSpecification.MAX_PROMPT_CHARS} chars ({len(prompt_text)})')
			m = PivotPromptEnvelopeSpecification.__ENVELOPE_RE.fullmatch(prompt_text)
			if None is m:
				errs.append('strategist prompt must strictly match "Run arch-pivot-input on <project> --package <pivot-pkg> and return bare JSON StrategicPivotReport." without extra prose')
			else:
				errs.extend(PivotPromptEnvelopeSpecification.__validate_envelope_args(m.group('proj'), m.group('pkg')))
		return errs
