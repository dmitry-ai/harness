# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Apps.Magento.Aspect.CorePatchAnnotationSpecification import CorePatchAnnotationSpecification
from Df.Apps.Magento.Common.CleanCoreReferenceProvider import CleanCoreReferenceProvider
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.VendorPathClassifier import VendorPathClassifier
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
from Df.Harness.Tdd.DiffExecutability import DiffExecutability
from Df.Harness.Tdd.Exemption import Exemption
from Df.Harness.Tdd.MechanicalExemption import MechanicalExemption
import atexit
import json
import tempfile
import unittest
# 2026-12-29
# "Delegate Magento clean-core and upstream-patch TDD exemptions via AppRegistry and index-only staged checks":
# https://github.com/dmitry-ai/harness/issues/1228
class T128(unittest.TestCase):
	_WARM = (AppRegistry.load_symbol('magento', 'core_patch_spec'), AppRegistry.load_symbol('magento', 'vendor_path_classifier'), MechanicalExemption.is_mechanical_diff_exempt('a', 'b', repo_root=Path('.')), NonPyCodeStyleSpecification.is_upstream_magento_core_path(Path('.'), 'a.php'), DiffExecutability.classify_text_diff('a.php', 'a', 'b'))
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-29
	# "Delegate Magento clean-core and upstream-patch TDD exemptions via AppRegistry and index-only staged checks":
	# https://github.com/dmitry-ai/harness/issues/1228
	# @used-by :meth:`T128.t1()`
	# @used-by :meth:`T128.t2()`
	@classmethod
	def _mk_store(cls, name: str) -> tuple[Path, Path, Path]:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		proj, store, m2v = (root / 'proj', root / 'proj/store', root / 'm2v')
		(proj / 'ꘖ/apps/magento').mkdir(parents=True, exist_ok=True)
		(store / 'bin').mkdir(parents=True, exist_ok=True)
		(store / 'bin/magento').write_text('#!/usr/bin/env php\n', encoding='utf-8')
		(proj / 'ꘖ/apps/magento/config.json').write_text(json.dumps({'owned_modules': {'ngp/core': {'scope': 'dedicated'}}, 'reference_policy': {'local_versions_root_var': 'M2_VERSIONS_ROOT'}}), encoding='utf-8')
		(proj / 'ꘖ/paths.json').write_text(json.dumps({'paths': {'client_code_dir': store.as_posix()}, 'variables': {'M2_VERSIONS_ROOT': m2v.as_posix()}}), encoding='utf-8')
		(store / 'composer.lock').write_text(json.dumps({'packages': [{'name': 'magento/product-community-edition', 'version': '2.4.7-p4'}]}), encoding='utf-8')
		(m2v / '2.4.7-p4/pub/errors').mkdir(parents=True, exist_ok=True)
		(m2v / '2.4.7-p4/pub/errors/processor.php').write_text("<?php\n$a = 1;\n", encoding='utf-8')
		return (proj, store, m2v)
	# 2026-12-29
	# "Delegate Magento clean-core and upstream-patch TDD exemptions via AppRegistry and index-only staged checks":
	# https://github.com/dmitry-ai/harness/issues/1228
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		proj, store, _ = self._mk_store('t1')
		clean = "<?php\n$a = 1;\n"
		patched = "<?php\n# 2026-12-29 Dmitrii Fediuk https://github.com/o/r/issues/9\n$a = 2;\n"
		tamper = "<?php\n$a = 999;\n"
		self.assertEqual('clean_core_restore', CorePatchAnnotationSpecification.classify_store_diff(store, 'pub/errors/processor.php', (None, clean), project_root=proj))
		self.assertEqual('clean_core_restore', DiffExecutability.classify_text_diff('pub/errors/processor.php', None, clean, repo_root=store, project_root=proj))
		self.assertEqual('upstream_core_patch', DiffExecutability.classify_text_diff('pub/errors/processor.php', clean, patched, repo_root=store, project_root=proj))
		self.assertEqual('executable', DiffExecutability.classify_text_diff('pub/errors/processor.php', clean, tamper, repo_root=store, project_root=proj))
	# 2026-12-29
	# "Delegate Magento clean-core and upstream-patch TDD exemptions via AppRegistry and index-only staged checks":
	# https://github.com/dmitry-ai/harness/issues/1228
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		proj, store, _ = self._mk_store('t2')
		(store / '.git').mkdir(exist_ok=True)
		rel = 'pub/errors/processor.php'
		(store / rel).parent.mkdir(parents=True, exist_ok=True)
		(store / rel).write_text("<?php\n$dirty_on_disk = 1;\n", encoding='utf-8')
		clean, patched = ("<?php\n$a = 1;\n", "<?php\n# 2026-12-29 Dmitrii Fediuk https://github.com/o/r/issues/9\n$a = 2;\n")
		gate = SimpleNamespace(root=store, _extract_added_diff_urls=lambda _n: ({'https://github.com/o/r/issues/9'}, set()))
		with patch('agent_tools.issue_lifecycle.origin_repo_slug', return_value='o/r'), patch.object(GitBatchBlobReader, 'read_cached_head', return_value=None):
			with patch.object(GitBatchBlobReader, 'read_cached_index', return_value=clean):
				self.assertEqual(set(), Exemption.verify_staged_issue_urls(gate, [rel], 'https://github.com/o/r/issues/9', project_root=proj))
			with patch.object(GitBatchBlobReader, 'read_cached_index', return_value=None):
				self.assertEqual(set(), Exemption.verify_staged_issue_urls(gate, [rel], 'https://github.com/o/r/issues/9', project_root=proj))
			with patch.object(GitBatchBlobReader, 'read_cached_index', return_value=patched):
				self.assertEqual({'https://github.com/o/r/issues/9'}, Exemption.verify_staged_issue_urls(gate, [rel], 'https://github.com/o/r/issues/9', project_root=proj))
if '__main__' == __name__:
	unittest.main()