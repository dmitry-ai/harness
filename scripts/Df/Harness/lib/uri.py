# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Core.Codec.FileUriCodec import FileUriCodec
from Df.Harness.Codec.PathUriCodec import PathUriCodec
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# 2026-12-08 "Introduce PathUriCodec and migrate primary Harness path/URI consumers": https://github.com/dmitry-ai/harness/issues/623
# @used-by :meth:`test_df_harness_s11_wave2d_journal_path_cov.DfHarnessS11Wave2dJournalPathCovTests.test_paths_and_uri()`
# @used-by :meth:`test_path_uri_codec.PathUriCodecTests.test_local_uri_to_path_and_uri_lib_delegation()`
def _strip_win_extended_prefix(text: str) -> str:
	return FileUriCodec.strip_win_extended_prefix(text)
# @used-by :func:`Df.Harness.lib.path_discovery._project_file_matches_root()`
# @used-by :meth:`test_df_harness_s11_wave2d_journal_path_cov.DfHarnessS11Wave2dJournalPathCovTests.test_paths_and_uri()`
def dfh_extract_resource_uri(res: Any) -> str | None:
	r: str | None = None
	if isinstance(res, dict):
		cand = res.get('folderUri') or (res.get('gitFolder') or {}).get('folderUri') or (res.get('folder') or {}).get('folderUri')
		if isinstance(cand, str) and cand.strip():
			r = cand
	return r
# 2026-12-08 "Introduce PathUriCodec and migrate primary Harness path/URI consumers": https://github.com/dmitry-ai/harness/issues/623
# @used-by :func:`Df.Harness.lib.path_discovery._project_file_matches_root()`
# @used-by :meth:`test_df_harness_s11_wave2d_journal_path_cov.DfHarnessS11Wave2dJournalPathCovTests.test_paths_and_uri()`
# @used-by :meth:`test_path_uri_codec.PathUriCodecTests.test_local_uri_to_path_and_uri_lib_delegation()`
def dfh_local_uri_to_path(value: Any, *, require_absolute: bool=False) -> Path:
	return PathUriCodec.local_uri_to_path(value, require_absolute=require_absolute)
