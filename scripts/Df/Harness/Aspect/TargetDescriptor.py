# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from dataclasses import dataclass
# 2026-12-23 "Implement stdlib AspectCore metadata registry and violation ratchet": https://github.com/dmitry-ai/harness/issues/844
@dataclass(frozen=True)
class TargetDescriptor:
	surface: str
	path: str = ''
	tool_name: str | None = None
	file_ext: str = ''
	repo_root: str = ''
	segment_id: str | None = None