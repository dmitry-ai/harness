# 2026-10-11 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
from Df.Harness.Cli.Dispatcher import Dispatcher, _LINK_SPECS
# @used-by :mod:`generate_context`
# @used-by :mod:`safe_commit`
# @used-by :mod:`snapshot_draft`
# @used-by :mod:`validate_anchors`
# @used-by :mod:`validate_links`
# @used-by :mod:`validate_statements`
# @used-by :mod:`validate_step`
def main(command: str, argv=None, *, context_default: Path | None=None, root_default: Path | None=None) -> int:
	return Dispatcher(command, argv, context_default=context_default, root_default=root_default).run()