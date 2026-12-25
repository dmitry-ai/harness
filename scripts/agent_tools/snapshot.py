# 2026-10-11 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from pathlib import Path
from Df.Harness.Text.DraftSnapshotter import DraftSnapshotter
# 2026-10-11
# "Extract self-contained .agents toolkit, deterministic validation CLI, and rule architecture from wayse.pt":
# https://github.com/dmitry-ai/harness/issues/2
# 2026-10-31
# "Reorganize AI into universal harness repository, translate rules and documentation to English, format per P.md, and enforce issue-driven Git workflow":
# https://github.com/dmitry-ai/harness/issues/26
# 2026-11-27 "Reorganize Harness scripts into single-class Mage2Pro modules": https://github.com/dmitry-ai/harness/issues/338
# @used-by :meth:`Df.Harness.Cli.Dispatcher.Dispatcher.__dispatch()`
# @used-by :meth:`Df.Harness.Text.Workspace.Workspace.__snapshot_draft_if_needed()`
def snapshot_draft(source: Path, turn: str) -> Path:
	return DraftSnapshotter(source, turn).snapshot()
