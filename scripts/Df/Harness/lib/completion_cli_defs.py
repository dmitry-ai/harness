# 2026-12-06 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.lib.cli_input import dfh_add_arg_specs
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
COMMAND_ARG_SPECS: dict[str, tuple[tuple[str, dict[str, Any]], ...]] = {
	'answer-check': (('--response-file', {'type': Path, 'required': True, 'help': 'Candidate UTF-8 response file to validate, or - for stdin'}), ('--expected-sha256', {'help': 'Optional expected SHA-256 hex digest of response file'}), ('--blocked-report', {'action': 'store_true', 'help': 'Validate as a pre-finalize blocker report requiring continuation.md and forbidding H-*/M-* claims'}), ('--turn-key', {'help': 'Optional 40-char turn_key from PreInvocation to resolve conversation_id 1:1 from saved turn receipt'})),
	'answer-prepare': (('--no-watch', {'action': 'store_true', 'help': 'Compatibility option; all completion operations are foreground-only'}), ('--response-file', {'type': Path, 'required': True, 'help': 'Exact UTF-8 final response, or - for stdin'}), ('--consume-input', {'action': 'store_true'}), ('--expected-sha256', {'help': 'Optional expected SHA-256 hex digest of response file'}), ('--wait-timeout', {'type': float, 'default': 180.0, 'help': 'Seconds to wait reactively on transient repo/journal contention (default: 180)'}), ('--blocked-report', {'action': 'store_true', 'help': 'Record a pre-finalize blocker report in the journal without closing workflow review/finalize gates'}), ('--turn-key', {'help': 'Optional 40-char turn_key from PreInvocation to resolve conversation_id 1:1 from saved turn receipt'})),
	'journal-sync': (('--from-step', {'type': int, 'default': 0}), ('--adopt-conflict', {'action': 'store_true', 'help': 'Adopt turns that experienced preparation or admission failures into the journal as recovered deliveries'}), ('--all-open', {'action': 'store_true', 'help': 'Reconcile all eligible idle open turn reservations across conversations in this project'})),
	'ratchet-ok': (('--file', {'required': True, 'help': 'Relative path or filename of the tracked test file whose expectation is intentionally changing'}), ('--reason', {'required': True, 'help': 'Audited justification (>= 30 chars) citing the requirement/user decision behind the test change'})),
	'reconcile-unprepared-delivery': (('--from-step', {'type': int, 'default': 0}),),
	'recover-checkpoint': (('--dry-run', {'action': 'store_true', 'help': 'Inspect read-only pre-checkpoint file SHA-256/line index and step summary without writing receipts or bypassing COMPACT-1'}),),
	'recover-turn-violation': (('--reason', {'help': 'Audit note for retrospective turn violation recovery'}),),
	'similar-project-exempt': (('--peer', {'required': True, 'help': 'Declared similar project root or GitHub owner/repo slug'}), ('--reason', {'required': True, 'help': 'Technical justification (>= 30 chars) why peer changes do not apply'})),
	'sync-conversation-title': (('--dry-run', {'action': 'store_true', 'help': 'Compute target journal-numbered conversation title without calling Antigravity UpdateConversationAnnotations'}),),
	'turn-begin': (('--no-watch', {'action': 'store_true', 'help': 'Compatibility option; all completion operations are foreground-only'}), ('--dry-run', {'action': 'store_true', 'help': 'Validate native turn ownership and hygiene checks without writing receipts or upgrading journals'})),
}
COMPLETION_COMMANDS = ('turn-begin', 'answer-check', 'answer-prepare', 'recover-checkpoint', 'recover-turn-violation', 'similar-project-exempt', 'ratchet-ok', 'tdd-check', 'issue-first-check', 'journal-sync', 'reconcile-unprepared-delivery', 'sync-conversation-title')
NO_JOURNAL_COMMANDS = frozenset({'issue-first-check', 'ratchet-ok', 'recover-checkpoint', 'recover-turn-violation', 'similar-project-exempt', 'tdd-check'})
# @used-by :func:`Df.Harness.lib.cli_operation_defs._add_single_operation_parser()`
# @used-by :func:`agent_tools.operations.add_parsers()`
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__add_targeted_subparser()`
# @used-by :meth:`test_df_harness_s11_wave2d_completion.DfHarnessS11Wave2DCompletionTests.test_completion_commands_parser_and_dispatch()`
# @used-by :meth:`test_service_finalization_exempt_and_sync_all_open.ServiceFinalizationAndSyncAllOpenTests.test_journal_sync_all_open_reconciles_idle_turns_and_honors_adopt_conflict()`
def dfh_add_completion_parser_arguments(parser: Any, command: str) -> None:
	specs: list[tuple[str, dict[str, Any]]] = [('project', {'type': Path}), ('--conversation', {'help': 'Actual current native conversation UUID; Codex can use CODEX_THREAD_ID'})]
	if command not in NO_JOURNAL_COMMANDS:
		specs.append(('--journal', {'type': Path, 'help': 'User-selected journal; otherwise preserve the turn binding or use \ua66e/1 - Analysis'}))
	specs.extend(COMMAND_ARG_SPECS.get(command, ()))
	dfh_add_arg_specs(parser, specs)