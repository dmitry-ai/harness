# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Completion.JournalReconciler import JournalReconciler
from Df.Harness.Config.AtomicWriter import AtomicWriter
from Df.Harness.Git.GlobalIgnoreSyncer import GlobalIgnoreSyncer, HARNESS_GLOBAL_IGNORE_PATTERNS
from Df.Harness.Idea.ProjectContext import ProjectContext
from Df.Harness.Idea.V2LayoutAuditor import V2LayoutAuditor
from Df.Harness.Migrate.V3ProjectAuditor import V3ProjectAuditor
from Df.Harness.Upwork.ProjectInitializer import ProjectInitializer
from Df.Harness.Workflow.AnswerRecorder import AnswerRecorder
from Df.Harness.Workflow.RequestAdopter import RequestAdopter
from Df.Harness.Workflow.WorkflowResumer import WorkflowResumer
from Df.Harness.lib.hook_stop_ops import dfh_record_emergency_locked
from Df.Harness.lib.path_resolve import dfh_load_registry, dfh_project_paths
from Df.Harness.lib.path_schema import dfh_has_v3_sentinel, dfh_v3_contour_paths, dfh_v3_sentinel_path, dfh_v3_sentinel_sig, dfh_validate_overlay
from Df.Harness.lib.storage import dfh_local_dir_for, dfh_locked, dfh_replace_bytes, dfh_temp_dir_for, dfh_tracked_dir_for
import json
import os
import tempfile
import unittest
dfh_load_registry()
# 2027-01-02
# "Implement V3 three-contour path resolution, atomic-tmp/locks routing, and ignore rules (Slice S1)":
# https://github.com/dmitry-ai/harness/issues/1664
class T254(unittest.TestCase):
	# 2027-01-02
	# "Implement V3 three-contour path resolution, atomic-tmp/locks routing, and ignore rules (Slice S1)":
	# https://github.com/dmitry-ai/harness/issues/1664
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t1(self) -> None:
		# 2027-01-02
		# "Delete journal_upgrade module, CLI subcommand, and legacy-v1-compatibility doc (Slice A3)":
		# https://github.com/dmitry-ai/harness/issues/1705
		with patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '1'}), tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp) / 'proj'
			(root / '🕮').mkdir(parents=True)
			(root / 'ꘖ/Ⰿ/♕').mkdir(parents=True)
			pp_before = dfh_project_paths(root, exact_root=True)
			self.assertFalse(dfh_has_v3_sentinel(root))
			self.assertFalse(pp_before.is_v3)
			self.assertEqual(2, pp_before.fs_version)
			self.assertEqual(root / 'ꘖ/data', pp_before.data_dir)
			self.assertEqual(root / 'ꘖ/data', pp_before.temp_dir)
			dfh_v3_sentinel_path(root).write_text('{"version":3}\n', encoding='utf-8')
			pp_after = dfh_project_paths(root, exact_root=True)
			self.assertTrue(pp_after.is_v3)
			self.assertEqual(3, pp_after.fs_version)
			self.assertEqual(root / 'ꘖ/Ⰿ/♕', pp_after.tracked_dir)
			self.assertEqual(root / 'ꘖ/Ⰿ/♙', pp_after.local_dir)
			self.assertEqual(root / 'ꘖ/♺', pp_after.temp_dir)
			self.assertEqual(root / 'ꘖ/Ⰿ/♕/KB', pp_after.kb_dir)
			self.assertEqual(root / 'ꘖ/♺/worktrees', pp_after.worktrees_dir)
	# 2027-01-02
	# "Implement V3 three-contour path resolution, atomic-tmp/locks routing, and ignore rules (Slice S1)":
	# https://github.com/dmitry-ai/harness/issues/1664
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t2(self) -> None:
		# 2027-01-02
		# "Delete journal_upgrade module, CLI subcommand, and legacy-v1-compatibility doc (Slice A3)":
		# https://github.com/dmitry-ai/harness/issues/1705
		with patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '1'}), tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp) / 'proj'
			sentinel = dfh_v3_sentinel_path(root)
			sentinel.parent.mkdir(parents=True)
			sentinel.write_text('{"version":3}\n', encoding='utf-8')
			ov = root / 'ꘖ/Ⰿ/♕/paths.json'
			ov.write_text('{"version":1,"fs_version":3,"profile":"v2"}\n', encoding='utf-8')
			reg = dfh_load_registry()
			parsed = dfh_validate_overlay({'version': 1, 'fs_version': 3, 'profile': 'v2'}, ov, reg)
			self.assertEqual(3, parsed['fs_version'])
			self.assertEqual(root / 'ꘖ/Ⰿ/♕', dfh_tracked_dir_for(root, exact_root=True))
			loc = dfh_local_dir_for(root, exact_root=True)
			tmp_d = dfh_temp_dir_for(root, exact_root=True)
			self.assertEqual(b'*\n', (loc / '.gitignore').read_bytes())
			self.assertEqual(b'*\n', (tmp_d / '.gitignore').read_bytes())
			self.assertFalse((root / 'ꘖ/Ⰿ/♕/.gitignore').exists())
	# 2027-01-02
	# "Implement V3 three-contour path resolution, atomic-tmp/locks routing, and ignore rules (Slice S1)":
	# https://github.com/dmitry-ai/harness/issues/1664
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t3(self) -> None:
		# 2027-01-02
		# "Delete journal_upgrade module, CLI subcommand, and legacy-v1-compatibility doc (Slice A3)":
		# https://github.com/dmitry-ai/harness/issues/1705
		with patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '1'}), tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp) / 'proj'
			tracked = root / 'ꘖ/Ⰿ/♕'
			tracked.mkdir(parents=True)
			target = tracked / 'state.json'
			seen_dirs: list[Path] = []
			orig_mkstemp = tempfile.mkstemp
			with patch('Df.Harness.Config.AtomicWriter.tempfile.mkstemp', side_effect=lambda *a, **kw: (seen_dirs.append(Path(kw['dir'])), orig_mkstemp(*a, **kw))[1]):
				dfh_replace_bytes(target, b'{"ok":true}\n')
			self.assertEqual(b'{"ok":true}\n', target.read_bytes())
			self.assertEqual([root / 'ꘖ/♺', root / 'ꘖ/♺/atomic-tmp'], seen_dirs)
			self.assertNotIn(tracked, seen_dirs)
			self.assertEqual(b'*\n', (root / 'ꘖ/♺/.gitignore').read_bytes())
			lock_in_tracked = tracked / 'turns/state.lock'
			with dfh_locked(lock_in_tracked):
				locks = list((root / 'ꘖ/♺/locks').glob('*-state.lock'))
			self.assertEqual(1, len(locks))
			self.assertFalse(lock_in_tracked.exists())
	# 2027-01-02
	# "Implement V3 three-contour path resolution, atomic-tmp/locks routing, and ignore rules (Slice S1)":
	# https://github.com/dmitry-ai/harness/issues/1664
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t4(self) -> None:
		# 2027-01-02
		# "Trim GlobalIgnoreSyncer to V3 contours and drop legacy dual-prefix paths (Slice A4)":
		# https://github.com/dmitry-ai/harness/issues/1706
		self.assertEqual(('ꘖ/♺/', 'ꘖ/Ⰿ/♙/'), HARNESS_GLOBAL_IGNORE_PATTERNS)
		self.assertFalse(any((p.startswith('!') or 'ꘖ/data' in p or '*.lock' in p for p in HARNESS_GLOBAL_IGNORE_PATTERNS)))
		# 2027-01-02
		# "Delete journal_upgrade module, CLI subcommand, and legacy-v1-compatibility doc (Slice A3)":
		# https://github.com/dmitry-ai/harness/issues/1705
		with patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '1'}), tempfile.TemporaryDirectory() as tmp:
			repo = Path(tmp) / 'meta'
			(repo / '.git').mkdir(parents=True)
			res = GlobalIgnoreSyncer.sync_project_gitignore(repo)
			self.assertTrue(res['valid'])
			txt = (repo / '.gitignore').read_text(encoding='utf-8')
			self.assertIn('ꘖ/Ⰿ/♙/', txt)
			self.assertIn('ꘖ/♺/', txt)
			self.assertNotIn('ꘖ/data', txt)
	# 2027-01-02
	# "Implement V3 three-contour path resolution, atomic-tmp/locks routing, and ignore rules (Slice S1)":
	# https://github.com/dmitry-ai/harness/issues/1664
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t5(self) -> None:
		# 2027-01-02
		# "Delete journal_upgrade module, CLI subcommand, and legacy-v1-compatibility doc (Slice A3)":
		# https://github.com/dmitry-ai/harness/issues/1705
		with patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '1'}), tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp) / 'upw'
			(root / 'ꘖ/Ⰿ/♕').mkdir(parents=True)
			(root / 'ꘖ/paths.json').write_text('{"version":1,"fs_version":2,"profile":"v2"}\n', encoding='utf-8')
			(root / 'ꘖ/Ⰿ/♕/paths.json').write_text('{"version":1,"fs_version":3}\n', encoding='utf-8')
			(root / 'ꘖ/Ⰿ/♕/project.json').write_text('{"fs_version":3,"job_id":"~022"}\n', encoding='utf-8')
			dir_sentinel = dfh_v3_sentinel_path(root)
			dir_sentinel.mkdir()
			self.assertEqual((False, 0, 0), dfh_v3_sentinel_sig(root))
			pp_pre = dfh_project_paths(root, exact_root=True)
			self.assertEqual((False, 2, root / 'ꘖ/paths.json'), (pp_pre.is_v3, pp_pre.fs_version, pp_pre.overlay_file))
			dir_sentinel.rmdir()
			dir_sentinel.write_text('{"version":3}\n', encoding='utf-8')
			pp_v3 = dfh_project_paths(root, exact_root=True)
			# 2027-01-02
			# "Unify V3 path profiles, ProjectInitializer provisioning, and IDEA V3 metadata loading (Slice A1)":
			# https://github.com/dmitry-ai/harness/issues/1703
			# RATCHET-OK: Issue #1703 switches inferred V3 Upwork profile from transitional v2_upwork to canonical v3_upwork
			self.assertEqual((True, 3, 'v3_upwork', root / 'ꘖ/Ⰿ/♕/paths.json'), (pp_v3.is_v3, pp_v3.fs_version, pp_v3.profile, pp_v3.overlay_file))
	# 2027-01-02
	# "Skip mkdir in _ensure_v3_gitignore when contour .gitignore is already valid":
	# https://github.com/dmitry-ai/harness/issues/1694
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t6(self) -> None:
		# 2027-01-02
		# "Delete journal_upgrade module, CLI subcommand, and legacy-v1-compatibility doc (Slice A3)":
		# https://github.com/dmitry-ai/harness/issues/1705
		with patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '1'}), tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve() / 'ro'
			for d in (root / 'ꘖ/Ⰿ/♕', root / 'ꘖ/Ⰿ/♙', root / 'ꘖ/♺'):
				d.mkdir(parents=True)
			(root / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			(root / 'ꘖ/Ⰿ/♙/.gitignore').write_bytes(b'*\n')
			(root / 'ꘖ/♺/.gitignore').write_bytes(b'*\n')
			with patch.object(Path, 'mkdir', side_effect=AssertionError('unexpected mkdir')):
				self.assertEqual((root / 'ꘖ/Ⰿ/♙', root / 'ꘖ/♺'), (dfh_local_dir_for(root), dfh_temp_dir_for(root)))
	# 2027-01-02
	# "Unify V3 path profiles, ProjectInitializer provisioning, and IDEA V3 metadata loading (Slice A1)":
	# https://github.com/dmitry-ai/harness/issues/1703
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t7(self) -> None:
		reg = dfh_load_registry()
		self.assertTrue({'v3', 'v3_software', 'v3_upwork'}.issubset(reg.resolved_profiles))
		self.assertEqual(3, reg.resolved_profiles['v3']['fs_version'])
		self.assertEqual(reg.resolved_profiles['v3']['paths']['tracked_dir'], dfh_v3_contour_paths(reg)['tracked_dir'])
		# 2027-01-02
		# "Delete journal_upgrade module, CLI subcommand, and legacy-v1-compatibility doc (Slice A3)":
		# https://github.com/dmitry-ai/harness/issues/1705
		with patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '1'}), tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve() / 'v3prof'
			(root / 'ꘖ/Ⰿ/♕').mkdir(parents=True)
			(root / 'ꘖ/Ⰿ/♕/paths.json').write_text('{"version":1,"fs_version":3}\n', encoding='utf-8')
			pp = dfh_project_paths(root, exact_root=True)
			self.assertEqual((True, 3, 'v3'), (pp.is_v3, pp.fs_version, pp.profile))
	# 2027-01-02
	# "Unify V3 path profiles, ProjectInitializer provisioning, and IDEA V3 metadata loading (Slice A1)":
	# https://github.com/dmitry-ai/harness/issues/1703
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t8(self) -> None:
		# 2027-01-02
		# "Delete journal_upgrade module, CLI subcommand, and legacy-v1-compatibility doc (Slice A3)":
		# https://github.com/dmitry-ai/harness/issues/1705
		with patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '1'}), tempfile.TemporaryDirectory() as tmp:
			daily = Path(tmp).resolve() / 'daily'
			proj_dir = daily / '2027/01/02/1 - demo.test'
			proj_dir.mkdir(parents=True)
			cap = {'description': 'Fix bug', 'job_id': '~019999999999999999', 'title': 'Demo Job'}
			res = ProjectInitializer('~019999999999999999', domain_or_topic='demo.test', date_str='2027-01-02', daily_root=daily, default_daily_root=daily.parent / 'other', extracted_data=cap, platform='antigravity', register_native=False, configure_fn=lambda *a, **kw: None, resolve_dir_fn=lambda *_a: proj_dir, extra_sources_fn=lambda *a, **kw: []).initialize()
			proj = Path(res['project_dir'])
			self.assertEqual({'schema_version': 1, 'version': 3}, json.loads((proj / 'ꘖ/Ⰿ/♕/.v3-layout.json').read_text(encoding='utf-8')))
			self.assertEqual(3, json.loads((proj / 'ꘖ/Ⰿ/♕/project.json').read_text(encoding='utf-8'))['fs_version'])
			self.assertEqual((b'*\n', b'*\n', False), ((proj / 'ꘖ/Ⰿ/♙/.gitignore').read_bytes(), (proj / 'ꘖ/♺/.gitignore').read_bytes(), (proj / 'ꘖ/data').exists()))
			self.assertFalse((proj / 'ꘖ/♺/init.lock').exists())
			self.assertTrue(bool(list((proj / 'ꘖ/♺/locks').glob('*-init.lock'))))
			self.assertTrue(V3ProjectAuditor(proj).audit()['valid'])
	# 2027-01-02
	# "Unify V3 path profiles, ProjectInitializer provisioning, and IDEA V3 metadata loading (Slice A1)":
	# https://github.com/dmitry-ai/harness/issues/1703
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t9(self) -> None:
		# 2027-01-02
		# "Delete journal_upgrade module, CLI subcommand, and legacy-v1-compatibility doc (Slice A3)":
		# https://github.com/dmitry-ai/harness/issues/1705
		with patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '1'}), tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve() / 'idea-v3'
			for rel in ('ꙮ/≻', 'ꙮ/≺', '🕮', 'Ⰿ', '.git', '.agents/rules', 'ꘖ/Ⰿ/♕/apps/magento'):
				(root / rel).mkdir(parents=True, exist_ok=True)
			(root / '.agents/context.json').write_text('{}', encoding='utf-8')
			(root / '.agents/rules/90-project.md').write_text('# P\n', encoding='utf-8')
			(root / '.gitignore').write_text('ꘖ/Ⰿ/♙/\nꘖ/♺/\n', encoding='utf-8')
			(root / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"schema_version":1,"version":3}\n', encoding='utf-8')
			(root / 'ꘖ/Ⰿ/♕/paths.json').write_text('{"version":1,"fs_version":3,"journal_version":3,"profile":"v3"}\n', encoding='utf-8')
			(root / 'ꘖ/Ⰿ/♕/environments.json').write_text('{"environments":{"local":{"url":"https://a.test/"}}}', encoding='utf-8')
			(root / 'ꘖ/Ⰿ/♕/project.json').write_text('{"fs_version":3,"apps":["magento"]}', encoding='utf-8')
			(root / 'ꘖ/Ⰿ/♕/apps/magento/config.json').write_text('{"owned_modules":{}}', encoding='utf-8')
			ctx = ProjectContext.scan(root)
			self.assertEqual((3, {'local': {'url': 'https://a.test/'}}, {'owned_modules': {}}), (ctx.paths_overlay.get('fs_version'), ctx.environments.get('environments'), ctx.app_config('magento')))
			self.assertEqual(([], []), V2LayoutAuditor.audit(ctx, ()))
			(root / '.gitignore').write_text('ꘖ/data/\n', encoding='utf-8')
			self.assertTrue(V2LayoutAuditor.audit(ctx, ())[1])
	# 2027-01-02
	# "Remove dfh_ensure_project_journal_upgraded call sites across completion and workflow modules (Slice A2)":
	# https://github.com/dmitry-ai/harness/issues/1704
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t10(self) -> None:
		# 2027-01-02
		# "Delete journal_upgrade module, CLI subcommand, and legacy-v1-compatibility doc (Slice A3)":
		# https://github.com/dmitry-ai/harness/issues/1705
		with patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '1'}), tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve() / 'v3-no-upg'
			for rel in ('ꙮ/≻', 'ꙮ/≺', 'ꘖ/Ⰿ/♕'):
				(root / rel).mkdir(parents=True)
			(root / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"schema_version":1,"version":3}\n', encoding='utf-8')
			nat = {'active_turn_id': None, 'conversation_id': '11111111-1111-1111-1111-111111111111', 'native_backend': str(root), 'platform': 'antigravity', 'primary': True, 'source_file': str(root / 'tx.jsonl'), 'turns': [{'aborted': False, 'completed': False, 'owned': True, 'requests': [], 'start_step': 0, 'turn_id': 'ag-t0'}]}
			# 2027-01-02
			# "Delete journal_upgrade module, CLI subcommand, and legacy-v1-compatibility doc (Slice A3)":
			# https://github.com/dmitry-ai/harness/issues/1705
			with patch('agent_tools.metrics.native_requests', return_value=[]):
				rec = JournalReconciler(root, nat['conversation_id'], journal_directory=root / 'ꙮ', preloaded_native=nat, _ops={'folder': lambda _r: root / 'ꘖ/Ⰿ/♕/turns'}).run()
				with self.assertRaises(ValueError):
					AnswerRecorder(root, 'See [bad](file:///C:/a%20b.md)', journal_directory=root / 'ꙮ').record()
				adp = RequestAdopter(root, nat['conversation_id'], engine=type('E', (), {'load': lambda _s: {'requests': [], 'stages': {}}})(), update_fn=lambda _r, _ev, _fn: {'adopted': True}).adopt()
				res = WorkflowResumer(root, reason='continue', update_fn=lambda _r, _ev, _fn: {'resumed': True}).resume()
			self.assertEqual((True, True, True), (rec['valid'], adp['adopted'], res['resumed']))
	# 2027-01-02
	# "Delete journal_upgrade module, CLI subcommand, and legacy-v1-compatibility doc (Slice A3)":
	# https://github.com/dmitry-ai/harness/issues/1705
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t11(self) -> None:
		# 2027-01-02
		# "Delete journal_upgrade module, CLI subcommand, and legacy-v1-compatibility doc (Slice A3)":
		# https://github.com/dmitry-ai/harness/issues/1705
		with patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '1'}), tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve() / 'v3-stop-upg'
			for rel in ('ꙮ/≻', 'ꙮ/≺', 'ꘖ/Ⰿ/♕'):
				(root / rel).mkdir(parents=True)
			(root / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"schema_version":1,"version":3}\n', encoding='utf-8')
			st = {'journal': str(root / 'ꙮ'), 'key': 'k1', 'status': 'open'}
			with patch('Df.Harness.lib.completion_state.dfh_load_turn_state', return_value=(root / 's.json', st)), patch('Df.Harness.lib.hook_stop_ops._record_emergency_files', return_value=None):
				out = dfh_record_emergency_locked(root, {'conversation_id': 'c1', 'platform': 'antigravity'}, {'turn_id': 't1'}, 'body', 'outage')
			self.assertIsNone(out)
