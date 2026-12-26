# 2026-11-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
from Df.Harness.Gate.StagedGates import StagedGates
# 2026-12-26 "Wire SCOPE-1 policy overrides into Git hook drivers": https://github.com/dmitry-ai/harness/issues/985
# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.verify_agent_staged()`
# @used-by :mod:`agent_tools.staged_gates`
def verify_staged_extra_gates(repo_root: Path, staged_paths: list[str], *, use_index: bool=True, policy=None) -> list[str]:
	return StagedGates(repo_root, staged_paths, use_index=use_index, policy=policy).verify()
__all__ = ['verify_staged_extra_gates']
