# 2026-10-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
import os
import sys
# 2026-10-31
# "Extract universal harness.py CLI, add CDP browser fallback on port 9222, and harden source/quote/anchor verification in answer-prepare":
# https://github.com/dmitry-ai/harness/issues/27
# 2026-12-07 "Encapsulate CLI lazy_imports and add CommandRegexBanSpecification": https://github.com/dmitry-ai/harness/issues/567
_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
	sys.path.insert(0, _SCRIPTS_DIR)
from _cli_lazy_imports import enable_cli_lazy_imports
enable_cli_lazy_imports()
from agent_tools.harness_cli import main
if '__main__' == __name__:
	raise SystemExit(main())
