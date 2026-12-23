# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from enum import Enum
# 2026-12-23 "Implement stdlib AspectCore metadata registry and violation ratchet": https://github.com/dmitry-ai/harness/issues/844
class Stage(str, Enum):
	ANSWER_PREPARE = 'ANSWER_PREPARE'
	GIT_STAGED = 'GIT_STAGED'
	PRE_TOOL = 'PRE_TOOL'
	TURN_STOP = 'TURN_STOP'