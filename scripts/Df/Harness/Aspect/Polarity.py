# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from enum import Enum
# 2026-12-23 "Implement stdlib AspectCore metadata registry and violation ratchet": https://github.com/dmitry-ai/harness/issues/844
class Polarity(str, Enum):
	DEFAULT_ENFORCED = 'DEFAULT_ENFORCED'
	HARD_INVARIANT = 'HARD_INVARIANT'
	OPT_IN_RESTRICTION = 'OPT_IN_RESTRICTION'