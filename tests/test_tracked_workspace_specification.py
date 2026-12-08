# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Extract TrackedWorkspaceSpecification with exact canonical root boundary": https://github.com/dmitry-ai/harness/issues/596
from __future__ import annotations
from copy import deepcopy
from pathlib import Path
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
class TrackedWorkspaceSpecificationTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_nested_registered_workspace_under_marker_bearing_ancestor_is_not_hijacked(self) -> None:
		from Df.Harness.Path.TrackedWorkspaceSpecification import TrackedWorkspaceSpecification
		from Df.Harness.lib.path_resolve import dfh_is_tracked_workspace, dfh_load_registry
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			ancestor = base / 'Software'
			(ancestor / '\ua616/data/turns').mkdir(parents=True)
			(ancestor / '\ua66e').mkdir(parents=True)
			child = ancestor / 'Google/Gemini'
			child.mkdir(parents=True)
			(child / '.md').write_text('', encoding='utf-8')
			unreg = ancestor / 'Google/Unregistered'
			unreg.mkdir(parents=True)
			proj_dir = base / 'ag_projects'
			proj_dir.mkdir(parents=True)
			(proj_dir / '22e33186-e56e-485b-a8db-c5a594b644a3.json').write_text(json.dumps({'id': '22e33186-e56e-485b-a8db-c5a594b644a3', 'name': 'Gemini', 'projectResources': {'resources': [{'folderUri': child.as_uri()}]}}), encoding='utf-8')
			reg = dfh_load_registry()
			self.assertEqual((False, child), TrackedWorkspaceSpecification.resolve(child, registry=reg, projects_dirs=()))
			self.assertEqual((False, child), dfh_is_tracked_workspace(child, registry=reg, projects_dirs=()))
			self.assertEqual((True, child), TrackedWorkspaceSpecification.resolve(child, registry=reg, projects_dirs=(proj_dir,)))
			self.assertEqual((True, child), dfh_is_tracked_workspace(child, registry=reg, projects_dirs=(proj_dir,)))
			self.assertFalse(TrackedWorkspaceSpecification.is_satisfied_by(child, registry=reg, projects_dirs=()))
			self.assertTrue(TrackedWorkspaceSpecification.is_satisfied_by(child, registry=reg, projects_dirs=(proj_dir,)))
			self.assertEqual((False, unreg), dfh_is_tracked_workspace(unreg, registry=reg, projects_dirs=(proj_dir,)))
			self.assertEqual((True, ancestor), dfh_is_tracked_workspace(ancestor, registry=reg, projects_dirs=()))
	# @used-by :mod:`unittest`
	def test_02_opt_outs_direct_artifacts_and_dual_repo_v2_canonicalization_preserved(self) -> None:
		from Df.Harness.Path.TrackedWorkspaceSpecification import TrackedWorkspaceSpecification
		from Df.Harness.lib.path_resolve import dfh_is_tracked_workspace, dfh_load_registry
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			ancestor = base / 'TrackedParent'
			(ancestor / '\ua66e').mkdir(parents=True)
			opt_out = ancestor / 'OptOut'
			(opt_out / '.agents').mkdir(parents=True)
			(opt_out / '.agents/paths.json').write_text(json.dumps({'version': 1, 'tracked': False}), encoding='utf-8')
			untracked = ancestor / 'Untracked'
			(untracked / '\ua66e').mkdir(parents=True)
			override_dir = ancestor / 'Override'
			(override_dir / '\ua66e').mkdir(parents=True)
			dual = base / 'DualRepo'
			(dual / 'code').mkdir(parents=True)
			(dual / '_/\ua616/data/turns').mkdir(parents=True)
			v2 = base / 'V2App'
			(v2 / '\ua616/data/turns').mkdir(parents=True)
			v2_code = v2 / '\u2c0f/\u227b/\u2655/\u26ef'
			(v2_code / '.git').mkdir(parents=True)
			proj_dir = base / 'ag_projects'
			proj_dir.mkdir(parents=True)
			for idx, target in enumerate((opt_out, untracked, override_dir), start=1):
				uid = f'00000000-0000-4000-8000-00000000000{idx}'
				(proj_dir / f'{uid}.json').write_text(json.dumps({'id': uid, 'projectResources': {'resources': [{'folderUri': target.as_uri()}]}}), encoding='utf-8')
			raw_reg = deepcopy(dfh_load_registry().raw)
			raw_reg['untracked_workspaces'] = [untracked.as_posix()]
			raw_reg['workspace_overrides'][override_dir.as_posix()] = {'data_dir': (base / 'ovr_data').as_posix()}
			reg_p = base / 'paths.json'
			reg_p.write_text(json.dumps(raw_reg), encoding='utf-8')
			reg = dfh_load_registry(reg_p)
			self.assertEqual((False, opt_out), TrackedWorkspaceSpecification.resolve(opt_out, registry=reg, projects_dirs=(proj_dir,)))
			self.assertEqual((False, untracked), dfh_is_tracked_workspace(untracked, registry=reg, projects_dirs=(proj_dir,)))
			self.assertEqual((False, override_dir), dfh_is_tracked_workspace(override_dir, registry=reg, projects_dirs=(proj_dir,)))
			self.assertEqual((True, dual), dfh_is_tracked_workspace(dual / 'code', registry=reg, projects_dirs=()))
			self.assertEqual((True, v2), dfh_is_tracked_workspace(v2_code, registry=reg, projects_dirs=()))
if '__main__' == __name__:
	unittest.main()
