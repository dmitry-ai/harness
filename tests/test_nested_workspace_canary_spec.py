# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Add hermetic NestedWorkspaceCanarySpecification to snapshot promotion canary": https://github.com/dmitry-ai/harness/issues/599
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import os
import shutil
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :meth:`NestedWorkspaceCanarySpecTests.test_02_canary_probe_passes_live_checkout_and_rejects_hijacking_snapshot()`
def _copy_staging_tree(dst: Path) -> Path:
	shutil.copytree(WT_ROOT / 'scripts', dst / 'scripts', ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
	shutil.copy2(WT_ROOT / 'paths.json', dst / 'paths.json')
	shutil.copy2(WT_ROOT / 'runtime.json', dst / 'runtime.json')
	return dst
class NestedWorkspaceCanarySpecTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_specification_evaluate_result_valid_and_failure_modes(self) -> None:
		from Df.Harness.Gate.NestedWorkspaceCanarySpecification import NestedWorkspaceCanarySpecification
		ok_res = {'ancestor_new_files': [], 'payload': {'injectSteps': [{'systemMessage': {'systemMessage': 'Harness PreInvocation: turn-begin initialized (turn_key=abc).'}}]}, 'returncode': 0, 'stderr': '', 'stdout': ''}
		self.assertEqual([], NestedWorkspaceCanarySpecification.evaluate_result(ok_res))
		self.assertTrue(NestedWorkspaceCanarySpecification.is_satisfied_by(ok_res))
		term_res = {'ancestor_new_files': [], 'payload': {'injectSteps': [{'errorMessage': {'userMessage': 'blocked'}}], 'terminationBehavior': 'terminate'}, 'returncode': 0, 'stderr': '', 'stdout': ''}
		self.assertFalse(NestedWorkspaceCanarySpecification.is_satisfied_by(term_res))
		self.assertTrue(any(('terminate' in e for e in NestedWorkspaceCanarySpecification.evaluate_result(term_res))))
		empty_res = {'ancestor_new_files': [], 'payload': {}, 'returncode': 0, 'stderr': '', 'stdout': ''}
		self.assertTrue(any(('turn-begin initialized' in e for e in NestedWorkspaceCanarySpecification.evaluate_result(empty_res))))
		dirty_res = {**ok_res, 'ancestor_new_files': ['\ua616/data/turns/leak.json']}
		self.assertTrue(any(('ancestor' in e.lower() for e in NestedWorkspaceCanarySpecification.evaluate_result(dirty_res))))
		rc_res = {**ok_res, 'returncode': 1, 'stderr': 'boom'}
		self.assertTrue(any(('exited with code 1' in e for e in NestedWorkspaceCanarySpecification.evaluate_result(rc_res))))
	# @used-by :mod:`unittest`
	def test_02_canary_probe_passes_live_checkout_and_rejects_hijacking_snapshot(self) -> None:
		from Df.Harness.Gate.NestedWorkspaceCanarySpecification import NestedWorkspaceCanarySpecification
		from Df.Harness.lib.snapshot_canary_ops import dfh_run_hook_spec_canary
		ok_live, detail_live = dfh_run_hook_spec_canary(WT_ROOT)
		self.assertTrue(ok_live, detail_live)
		self.assertTrue(json.loads(detail_live).get('nested_workspace_checked'), detail_live)
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			with patch.dict(os.environ, {'APPDATA': str(base / 'missing_appdata'), 'HARNESS_COMPANION_RUNTIME_JSON': str(base / 'missing_rt.json')}):
				hermetic = NestedWorkspaceCanarySpecification.run_probe(WT_ROOT)
			self.assertEqual([], NestedWorkspaceCanarySpecification.evaluate_result(hermetic), hermetic)
			broken = _copy_staging_tree(base / 'broken_staging')
			bad_spec = broken / 'scripts/Df/Harness/Path/TrackedWorkspaceSpecification.py'
			bad_spec.write_text('# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nfrom pathlib import Path\nclass TrackedWorkspaceSpecification:\n\t@classmethod\n\tdef is_satisfied_by(cls, root, *, registry=None, projects_dirs=None):\n\t\treturn cls.resolve(root, registry=registry, projects_dirs=projects_dirs)[0]\n\t@classmethod\n\tdef resolve(cls, root, *, registry=None, projects_dirs=None):\n\t\tp = Path(root).resolve()\n\t\treturn (True, p.parents[1]) if "app" == p.name and 2 <= len(p.parents) else (False, p)\n', encoding='utf-8')
			ok_bad, detail_bad = dfh_run_hook_spec_canary(broken)
			self.assertFalse(ok_bad, detail_bad)
			self.assertIn('NestedWorkspaceCanarySpecification', detail_bad)
if '__main__' == __name__:
	unittest.main()
