# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Core.Codec.FileUriCodec import FileUriCodec
from Df.Harness.Codec.PathUriCodec import PathUriCodec
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# 2026-12-08 "Introduce PathUriCodec and migrate primary Harness path/URI consumers": https://github.com/dmitry-ai/harness/issues/623
# @used-by unused
def _strip_win_extended_prefix(text: str) -> str:
	return FileUriCodec.strip_win_extended_prefix(text)
# @used-by :func:`Df.Harness.lib.path_discovery._project_file_matches_root()`
def dfh_extract_resource_uri(res: Any) -> str | None:
	r: str | None = None
	if isinstance(res, dict):
		cand = res.get('folderUri') or (res.get('gitFolder') or {}).get('folderUri') or (res.get('folder') or {}).get('folderUri')
		if isinstance(cand, str) and cand.strip():
			r = cand
	return r
# 2026-12-08 "Introduce PathUriCodec and migrate primary Harness path/URI consumers": https://github.com/dmitry-ai/harness/issues/623
# @used-by :func:`Df.Harness.lib.path_discovery._project_file_matches_root()`
# @used-by :meth:`Df.Harness.Migrate.V3ProjectAuditor.V3ProjectAuditor.__extract_project_file_paths()`
def dfh_local_uri_to_path(value: Any, *, require_absolute: bool=False) -> Path:
	return PathUriCodec.local_uri_to_path(value, require_absolute=require_absolute)
