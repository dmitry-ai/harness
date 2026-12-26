# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
import os
import sys
# 2026-12-07 "Encapsulate CLI lazy_imports and add CommandRegexBanSpecification": https://github.com/dmitry-ai/harness/issues/567
# @used-by :mod:`df_github_issue`
# @used-by :mod:`harness`
# @used-by :mod:`upwork_project`
# @used-by tests/21–40/22.py::T22::t4
def enable_cli_lazy_imports() -> bool:
	r = False
	setter = getattr(sys, 'set_lazy_imports', None)
	if callable(setter):
		x_opt = str(getattr(sys, '_xoptions', {}).get('lazy_imports') or '').strip().lower()
		env_opt = '' if (sys.flags.ignore_environment or sys.flags.isolated) else str(os.environ.get('PYTHON_LAZY_IMPORTS') or '').strip().lower()
		if (x_opt or env_opt) not in ('none', 'normal'):
			setter('all')
			r = True
	return r
