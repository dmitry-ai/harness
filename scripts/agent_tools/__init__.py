# 2026-10-11 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from importlib import import_module
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# @used-by python
def __dir__() -> list[str]:
	return sorted({*globals(), 'df_analysis'})
# @used-by :mod:`agent_tools`
def __getattr__(name: str):
	if 'df_analysis' != name:
		raise AttributeError(f'module {__name__!r} has no attribute {name!r}')
	mod = import_module('.statements', __name__)
	globals()['df_analysis'] = mod
	return mod