# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Add software design pattern specification validator and trigger checks":
# https://github.com/dmitry-ai/harness/issues/349
from __future__ import annotations
# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
from pathlib import Path
# 2026-11-27 "Reorganize Harness scripts into single-class Mage2Pro modules": https://github.com/dmitry-ai/harness/issues/338
from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
REGISTRY_PATH_HINTS = TriggerClassifier.REGISTRY_PATH_HINTS
# @used-by :mod:`agent_tools.arch.triggers`
# @used-by :mod:`agent_tools.arch`
# @used-by tests/21–40/24.py::T24::t7
def classify_code_change_trigger(rel_path: str, old_text: str | None, new_text: str | None, *, changed_prod_files: list[str] | tuple[str, ...]=()) -> dict:
	return TriggerClassifier().classify_code_change(rel_path, old_text, new_text, changed_prod_files=changed_prod_files)
# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
# @used-by :mod:`agent_tools.arch.triggers`
# @used-by :mod:`agent_tools.arch`
# @used-by tests/21–40/29.py::T29::t10
def classify_markdown_arch_trigger(text: str, *, is_issue: bool=False, is_parent_issue: bool=False, repo: str | None=None, workspace_root: Path | None=None) -> dict:
	return TriggerClassifier.classify_markdown(text, is_issue=is_issue, is_parent_issue=is_parent_issue, repo=repo, workspace_root=workspace_root)
# @used-by :mod:`agent_tools.arch.triggers`
# @used-by :mod:`agent_tools.arch`
# @used-by tests/21–40/24.py::T24::t7
def extract_code_symbols(source: str, *, rel_path: str='') -> dict:
	return TriggerClassifier.extract_symbols(source, rel_path=rel_path)
__all__ = ['REGISTRY_PATH_HINTS', 'classify_code_change_trigger', 'classify_markdown_arch_trigger', 'extract_code_symbols']
