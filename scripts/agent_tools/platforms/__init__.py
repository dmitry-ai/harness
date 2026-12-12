# 2026-10-15 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from importlib import import_module
# 2026-11-18
# "Externalize agent environments and per-instance system paths into runtime.json":
# https://github.com/dmitry-ai/harness/issues/86
from ..runtime import platform_adapter_name, platform_name, settings
# 2026-10-15
# "Unify Antigravity and OpenAI Codex adapters with build-native projections, parent-driven model selection, and cross-system continuation":
# https://github.com/dmitry-ai/harness/issues/6
# 2026-10-31
# "Reorganize AI into universal harness repository, translate rules and documentation to English, format per P.md, and enforce issue-driven Git workflow":
# https://github.com/dmitry-ai/harness/issues/26
# 2026-12-12 "Implement OpenCode SQLite TurnScanner and platform adapter core": https://github.com/dmitry-ai/harness/issues/688
# 2026-12-12 "Implement OpenCode review provenance and platform adapter modules": https://github.com/dmitry-ai/harness/issues/689
# @used-by :func:`agent_tools.completion._completion_ops()`
# @used-by :meth:`Df.Harness.Grounding.Doc5ReplayAuditor.Doc5ReplayAuditor.__load_saved_turn_entry()`
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.native_executor_metadata()`
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.native_requests()`
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.native_review_proof()`
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.native_tool_trace()`
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.verify_native_proof()`
# @used-by :meth:`Df.Harness.Project.Registry.Registry.__attempt()`
# @used-by :meth:`Df.Harness.Review.DispositionRecorder.DispositionRecorder.record()`
# @used-by :meth:`Df.Harness.Review.ReportAuthenticator.ReportAuthenticator.__auth_self()`
# @used-by :meth:`test_instances_config.RuntimeInstancesTests.test_future_environment_claude_code_is_supported_without_roles_or_adapters()`
# @used-by :meth:`test_opencode_review_and_title.OpenCodeReviewAndTitleTests.test_01_executor_metadata_primary_and_child_inherit_or_explicit()`
# @used-by :meth:`test_opencode_review_and_title.OpenCodeReviewAndTitleTests.test_02_review_prover_and_proof_verifier_roundtrip_and_isolation()`
# @used-by :meth:`test_opencode_review_and_title.OpenCodeReviewAndTitleTests.test_03_tool_trace_reader_and_token_summarizer()`
# @used-by :meth:`test_opencode_review_and_title.OpenCodeReviewAndTitleTests.test_04_title_syncer_http_patch_basic_auth_idempotent_and_loopback_guard()`
# @used-by :meth:`test_opencode_review_and_title.OpenCodeReviewAndTitleTests.test_05_review_prover_digest_invariance_and_completion_hardening()`
# @used-by :meth:`test_opencode_review_and_title.OpenCodeReviewAndTitleTests.test_05b_review_prover_errored_write_and_nonzero_review_input_fail_closed()`
# @used-by :meth:`test_opencode_review_and_title.OpenCodeReviewAndTitleTests.test_06_tool_trace_tokens_and_title_fail_closed()`
# @used-by :meth:`test_opencode_review_and_title.OpenCodeReviewAndTitleTests.test_07_review_prover_recovers_truncated_shell_receipt_file_and_header_fallback()`
# @used-by :meth:`test_opencode_review_and_title.OpenCodeReviewAndTitleTests.test_08_review_prover_truncated_midline_prefixed_and_correspondence_guards()`
# @used-by :meth:`test_opencode_review_and_title.OpenCodeReviewAndTitleTests.test_09_review_prover_rejects_junction_ancestors_and_dotdot_in_saved_shell_out()`
# @used-by :meth:`test_opencode_turn_scanner.OpenCodeTurnScannerTests.test_01_adapter_native_requests_and_require_current_binding()`
# @used-by :meth:`test_opencode_turn_scanner.OpenCodeTurnScannerTests.test_02_turn_scanner_multi_turn_completion_abort_and_compaction()`
# @used-by :meth:`test_opencode_turn_scanner.OpenCodeTurnScannerTests.test_03_turn_scanner_tool_effects_tdd_issue_first_and_subagent_bfs()`
# @used-by :meth:`test_opencode_turn_scanner.OpenCodeTurnScannerTests.test_04_synthetic_background_result_not_treated_as_user_turn()`
# @used-by :meth:`test_opencode_turn_scanner.OpenCodeTurnScannerTests.test_05_mid_turn_steered_user_message_merges_into_active_turn()`
# @used-by :meth:`test_opencode_turn_scanner.OpenCodeTurnScannerTests.test_06_metadata_exit_and_denied_shell_or_patch_isolation()`
# @used-by :meth:`test_opencode_turn_scanner.OpenCodeTurnScannerTests.test_07_post_idle_resumption_bg_shell_and_top_level_session_isolation()`
# @uses :mod:`agent_tools.platforms.antigravity`
# @uses :mod:`agent_tools.platforms.codex`
# @uses :mod:`agent_tools.platforms.opencode`
# @uses :func:`agent_tools.platforms.opencode.native_answers()`
# @uses :func:`agent_tools.platforms.opencode.native_executor_metadata()`
# @uses :func:`agent_tools.platforms.opencode.native_requests()`
# @uses :func:`agent_tools.platforms.opencode.native_review_proof()`
# @uses :func:`agent_tools.platforms.opencode.native_tool_trace()`
# @uses :func:`agent_tools.platforms.opencode.require_current_binding()`
# @uses :func:`agent_tools.platforms.opencode.summarize()`
# @uses :func:`agent_tools.platforms.opencode.update_conversation_title()`
# @uses :func:`agent_tools.platforms.opencode.verify_native_proof()`
# @uses :func:`agent_tools.platforms.codex.verify_native_proof()`
def adapter(platform=None, surface=None):
	# 2026-11-18
	# "Externalize agent environments and per-instance system paths into runtime.json":
	# https://github.com/dmitry-ai/harness/issues/86
	cfg = settings()
	if surface:
		matches = [name for name, value in cfg['platforms'].items() if value.get('surface') == surface]
		if 1 != len(matches):
			raise ValueError('Unsupported native evidence surface')
		platform = matches[0]
	# 2026-11-18
	# "Externalize agent environments and per-instance system paths into runtime.json":
	# https://github.com/dmitry-ai/harness/issues/86
	plat = platform_name(platform)
	mod_name = platform_adapter_name(plat, config=cfg)
	try:
		r = import_module('.' + mod_name, __name__)
	except ModuleNotFoundError as exc:
		raise ValueError(f'No native adapter implemented for platform {plat!r} (adapter {mod_name!r})') from exc
	return r
