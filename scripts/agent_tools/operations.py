# 2026-10-15 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
from Df.Harness.lib.cli_input import dfh_consume_scratch_input as _consumed, dfh_load_operation_input as _operation_input, dfh_read_input_bytes as _read_input
from Df.Harness.lib.cli_operation_defs import COMMANDS, COMMAND_HELP as _COMMAND_HELP, COMPLETION_COMMANDS, CONSUME_COMMANDS as _CONSUME_COMMANDS, PROJECT_SPECS as _PROJECT_SPECS, dfh_add_operation_parsers
from Df.Harness.lib.completion_cli_defs import dfh_add_completion_parser_arguments
from . import runtime as _runtime_mod
# @used-by :mod:`agent_tools.operations`
def __getattr__(name: str):
	if 'analysis_root' == name:
		from Df.Harness.lib.cli_domain_ops import dfh_analysis_root as val
	elif '_load_consumed_json' == name:
		from Df.Harness.lib.cli_domain_ops import _load_consumed as val
	elif '_execute_collect' == name:
		from Df.Harness.lib.cli_domain_ops import dfh_execute_collect as val
	else:
		raise AttributeError(f'module {__name__!r} has no attribute {name!r}')
	globals()[name] = val
	return val
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__add_all_subparsers()`
# @used-by :meth:`test_text_integration.TextBoundaryTests.test_dom_cli_dispatch_keeps_the_explicit_authorized_session()`
def add_parsers(sub, *, target_cmd: str | None=None):
	return dfh_add_operation_parsers(sub, add_completion_fn=dfh_add_completion_parser_arguments, settings_fn=_runtime_mod.settings, target_cmd=target_cmd)
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.run()`
# @used-by :meth:`test_analysis_workflow.NativeReviewTests.test_html_links_json_summary_non_destructive_collect_and_scratch_cleanliness()`
# @used-by :meth:`test_authenticated_batch_capture.AuthenticatedBatchCaptureTests.test_05_auth_settle_is_compact_and_cli_forwards_timeout()`
# @used-by :meth:`test_cli_registry.CliRegistryTests.test_operation_handlers_cover_all_non_completion_commands()`
# @used-by :meth:`test_explicit_profile_collectors_and_upwork.ExplicitProfileCollectorsTests.test_06_cli_facades_and_domain_ops_profile_forwarding()`
# @used-by :meth:`test_publication_lifecycle.PublicationLifecycleTests.test_collect_receipt_preserves_plan_after_input_is_consumed()`
# @used-by :meth:`test_publication_lifecycle.PublicationLifecycleTests.test_invalid_consumption_scope_fails_before_analysis_changes()`
# @used-by :meth:`test_publication_lifecycle.PublicationLifecycleTests.test_stdin_analysis_and_owned_scratch_inputs_leave_no_permanent_candidate()`
# @used-by :meth:`test_text_integration.TextBoundaryTests.test_dom_cli_dispatch_keeps_the_explicit_authorized_session()`
def execute(args):
	from Df.Harness.Cli.DomainExecutor import DomainExecutor
	if getattr(args, 'command', None) in COMPLETION_COMMANDS:
		from . import completion as _completion_mod
		r = DomainExecutor(args, completion_execute_fn=_completion_mod.execute).run()
	else:
		r = DomainExecutor(args).run()
	return r