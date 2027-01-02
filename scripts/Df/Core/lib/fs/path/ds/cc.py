# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Core.lib.array.clean.main import df_clean
from Df.Core.lib.array.other.flatten import dfa_flatten
from Df.Core.lib.fs.path.ds.const import DF_DS
from Df.Core.lib.fs.path.ds.normalize import df_path_n
from Df.Core.lib.fs.path.ds.trim import df_trim_ds
from Df.Core.lib.text.prepend_append import df_append
from Df.Core.lib.text.starts_ends import df_ends_with, df_starts_with
# 2027-01-02
# "Port mage2pro/core fs/path/ds and url libraries into Df.Core (Slice P1)":
# https://github.com/dmitry-ai/harness/issues/1716
# @used-by :func:`Df.Core.lib.url.parse.df_url_trim_index()`
# @used-by :func:`df_cc_path_p()`
# @used-by :func:`df_cc_path_t()`
# @used-by :meth:`Df.Harness.Path.Urls.Urls.github_api()`
# @used-by :meth:`Df.Harness.Path.Urls.Urls.github_repo()`
# @used-by :meth:`Df.Harness.Path.Urls.Urls.join()`
# @used-by :meth:`Df.Harness.Path.Urls.Urls.loopback()`
# @used-by tests/261–280/261.py::T261::t2
def df_cc_path(*a: Any) -> str:
	parts = [df_path_n(x) for x in df_clean(dfa_flatten(list(a)))]
	joined = ''.join(parts)
	body = DF_DS.join((t for t in (str(df_trim_ds(p)) for p in parts) if t))
	lead = DF_DS if df_starts_with(joined, DF_DS) else ''
	trail = DF_DS if body and df_ends_with(joined, DF_DS) else ''
	return f'{lead}{body}{trail}'
# 2027-01-02
# "Port mage2pro/core fs/path/ds and url libraries into Df.Core (Slice P1)":
# https://github.com/dmitry-ai/harness/issues/1716
# @used-by :meth:`Df.Apps.Magento.Common.MagentoPathLayout.MagentoPathLayout.core_lib_dir()`
# @used-by :meth:`Df.Apps.Magento.Common.MagentoPathLayout.MagentoPathLayout.m_latest_core_dir()`
# @used-by :meth:`Df.Apps.Magento.Common.MagentoPathLayout.MagentoPathLayout.store_app_etc()`
# @used-by :meth:`Df.Apps.Magento.Common.MagentoPathLayout.MagentoPathLayout.store_vendor()`
# @used-by :meth:`Df.Apps.Magento.Common.MagentoPathLayout.MagentoPathLayout.vendor_mage2pro_core()`
# @used-by :meth:`Df.Apps.Magento.Common.MagentoPathLayout.MagentoPathLayout.verify_receipts_candidates()`
# @used-by :meth:`Df.Harness.Path.Layout.Layout.__fast_contour_root()`
# @used-by :meth:`Df.Harness.Path.Layout.Layout.__legacy_agent_dir()`
# @used-by :meth:`Df.Harness.Path.Layout.Layout.app_candidates()`
# @used-by :meth:`Df.Harness.Path.Layout.Layout.data_candidates()`
# @used-by :meth:`Df.Harness.Path.Layout.Layout.environments_candidates()`
# @used-by :meth:`Df.Harness.Path.Layout.Layout.evidence_dir()`
# @used-by :meth:`Df.Harness.Path.Layout.Layout.git_dir()`
# @used-by :meth:`Df.Harness.Path.Layout.Layout.idea_dir()`
# @used-by :meth:`Df.Harness.Path.Layout.Layout.is_v3()`
# @used-by :meth:`Df.Harness.Path.Layout.Layout.kb_dir()`
# @used-by :meth:`Df.Harness.Path.Layout.Layout.local()`
# @used-by :meth:`Df.Harness.Path.Layout.Layout.local_candidates()`
# @used-by :meth:`Df.Harness.Path.Layout.Layout.paths_overlay_candidates()`
# @used-by :meth:`Df.Harness.Path.Layout.Layout.scratch_dir()`
# @used-by :meth:`Df.Harness.Path.Layout.Layout.software_deliverables_dir()`
# @used-by :meth:`Df.Harness.Path.Layout.Layout.temp()`
# @used-by :meth:`Df.Harness.Path.Layout.Layout.temp_candidates()`
# @used-by :meth:`Df.Harness.Path.Layout.Layout.tracked()`
# @used-by :meth:`Df.Harness.Path.Layout.Layout.turns_dir()`
# @used-by :meth:`Df.Harness.Path.Layout.Layout.worktrees_dir()`
# @used-by tests/261–280/261.py::T261::t2
def df_cc_path_p(*a: Any) -> Path:
	return Path(df_cc_path(*a))
# 2027-01-02
# "Port mage2pro/core fs/path/ds and url libraries into Df.Core (Slice P1)":
# https://github.com/dmitry-ai/harness/issues/1716
# @used-by tests/261–280/261.py::T261::t2
def df_cc_path_t(*a: Any) -> str:
	return df_append(df_cc_path(dfa_flatten(list(a))), DF_DS)
