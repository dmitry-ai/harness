# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Config.AtomicWriter import AtomicWriter
from Df.Harness.Git.GlobalIgnoreSyncer import GlobalIgnoreSyncer, HARNESS_GLOBAL_IGNORE_PATTERNS
from Df.Harness.lib.path_resolve import dfh_load_registry, dfh_project_paths
from Df.Harness.lib.path_schema import dfh_has_v3_sentinel, dfh_v3_sentinel_path, dfh_v3_sentinel_sig, dfh_validate_overlay
from Df.Harness.lib.storage import dfh_local_dir_for, dfh_locked, dfh_replace_bytes, dfh_temp_dir_for, dfh_tracked_dir_for
import tempfile
import unittest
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
		with tempfile.TemporaryDirectory() as tmp:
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
		with tempfile.TemporaryDirectory() as tmp:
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
		with tempfile.TemporaryDirectory() as tmp:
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
		self.assertIn('ꘖ/Ⰿ/♙/', HARNESS_GLOBAL_IGNORE_PATTERNS)
		self.assertIn('ꘖ/♺/', HARNESS_GLOBAL_IGNORE_PATTERNS)
		self.assertFalse(any((p.startswith('!') for p in HARNESS_GLOBAL_IGNORE_PATTERNS)))
		with tempfile.TemporaryDirectory() as tmp:
			repo = Path(tmp) / 'meta'
			(repo / '.git').mkdir(parents=True)
			res = GlobalIgnoreSyncer.sync_project_gitignore(repo)
			self.assertTrue(res['valid'])
			txt = (repo / '.gitignore').read_text(encoding='utf-8')
			self.assertIn('ꘖ/Ⰿ/♙/', txt)
			self.assertIn('ꘖ/♺/', txt)
	# 2027-01-02
	# "Implement V3 three-contour path resolution, atomic-tmp/locks routing, and ignore rules (Slice S1)":
	# https://github.com/dmitry-ai/harness/issues/1664
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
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
			self.assertEqual((True, 3, 'v2_upwork', root / 'ꘖ/Ⰿ/♕/paths.json'), (pp_v3.is_v3, pp_v3.fs_version, pp_v3.profile, pp_v3.overlay_file))
	# 2027-01-02
	# "Skip mkdir in _ensure_v3_gitignore when contour .gitignore is already valid":
	# https://github.com/dmitry-ai/harness/issues/1694
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve() / 'ro'
			for d in (root / 'ꘖ/Ⰿ/♕', root / 'ꘖ/Ⰿ/♙', root / 'ꘖ/♺'):
				d.mkdir(parents=True)
			(root / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			(root / 'ꘖ/Ⰿ/♙/.gitignore').write_bytes(b'*\n')
			(root / 'ꘖ/♺/.gitignore').write_bytes(b'*\n')
			with patch.object(Path, 'mkdir', side_effect=AssertionError('unexpected mkdir')):
				self.assertEqual((root / 'ꘖ/Ⰿ/♙', root / 'ꘖ/♺'), (dfh_local_dir_for(root), dfh_temp_dir_for(root)))
