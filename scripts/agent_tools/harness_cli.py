# 2026-10-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-10-31 "Extract universal harness.py CLI, add CDP browser fallback on port 9222, and harden source/quote/anchor verification in answer-prepare": https://github.com/dmitry-ai/harness/issues/27
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
__all__ = ['ANTIGRAVITY_FOLDERS_JSON', 'ANTIGRAVITY_PROJECTS_DIR', 'DAILY_PROPOSALS_ROOT', 'PRIMARY_AGENTS_DIR', 'WORKSPACE_ROOT', 'check_configuration', 'configure_project', 'default_context_config', 'doctor', 'initialize_upwork_project', 'install_global_customizations', 'main', 'register_project', 'resolve_or_create_project_dir', 'run', 'save_registration', 'validate_label']
_LAZY_EXPORTS = frozenset(__all__) - {'main'}
# @used-by python
def __dir__() -> list[str]:
	return sorted({*globals(), *__all__})
# @used-by :mod:`agent_tools.harness_cli`
def __getattr__(name: str):
	if name not in _LAZY_EXPORTS:
		raise AttributeError(f'module {__name__!r} has no attribute {name!r}')
	from . import upwork_project as _up
	val = getattr(_up, name)
	globals()[name] = val
	return val
# @used-by :mod:`agent_tools.harness_cli`
# @used-by :mod:`harness`
# @used-by :mod:`upwork_project`
def main(argv=None):
	from .upwork_project import main as _main
	return _main(argv)
if '__main__' == __name__:
	raise SystemExit(main())