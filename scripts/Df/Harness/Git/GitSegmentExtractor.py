# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Command.CommandParser import CommandParser
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class GitSegmentExtractor:
	# @used-by :func:`agent_tools.shell_audit._iter_shell_git_segments()`
	# @used-by :meth:`Df.Harness.Git.GitReadAudit.GitReadAudit.__scan_shell_candidates()`
	# @used-by :meth:`Df.Harness.Git.GitWriteAudit.GitWriteAudit.detect()`
	# @used-by :meth:`test_df_harness_s11_wave2c_git.DfHarnessS11Wave2CGitTests.test_shell_audit_single_class_modules_and_facade()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_git_experiment_doc5_timesheet_and_shadow_consumers()`
	def __init__(self, candidate: str) -> None:
		self.__candidate = candidate
	# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
	# @used-by :func:`agent_tools.shell_audit._iter_shell_git_segments()`
	# @used-by :meth:`Df.Harness.Git.GitReadAudit.GitReadAudit.__scan_shell_candidates()`
	# @used-by :meth:`Df.Harness.Git.GitWriteAudit.GitWriteAudit.detect()`
	# @used-by :meth:`test_df_harness_s11_wave2c_git.DfHarnessS11Wave2CGitTests.test_shell_audit_single_class_modules_and_facade()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_git_experiment_doc5_timesheet_and_shadow_consumers()`
	def extract(self) -> list[tuple[str, list[str]]]:
		return [(inv.raw_segment, list(inv.args)) for inv in CommandParser.parse_all(self.__candidate) if 'git' == inv.executable]
