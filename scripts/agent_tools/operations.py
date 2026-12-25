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
def add_parsers(sub, *, target_cmd: str | None=None):
	return dfh_add_operation_parsers(sub, add_completion_fn=dfh_add_completion_parser_arguments, settings_fn=_runtime_mod.settings, target_cmd=target_cmd)
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.run()`
def execute(args):
	from Df.Harness.Cli.DomainExecutor import DomainExecutor
	if getattr(args, 'command', None) in COMPLETION_COMMANDS:
		from . import completion as _completion_mod
		r = DomainExecutor(args, completion_execute_fn=_completion_mod.execute).run()
	else:
		r = DomainExecutor(args).run()
	return r