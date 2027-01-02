# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest import mock
from Df.Harness.Upwork.CliRunner import CliRunner
from Df.Harness.lib import journal_upgrade, path_resolve
import atexit
import io
import json
import shutil
import tempfile
import unittest
# 2026-12-30 "Add link-safe --init option to harness.py journal-upgrade":
# https://github.com/dmitry-ai/harness/issues/1434
class T194(unittest.TestCase):
	_TMP = Path(tempfile.mkdtemp(prefix='df_t194_')).resolve()
	_REG = path_resolve.dfh_load_registry()
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-30 "Add link-safe --init option to harness.py journal-upgrade":
	# https://github.com/dmitry-ai/harness/issues/1434
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		proj = self._seed_proj('init_lib')
		jdir = proj / '🕮/ꙮM'
		dry = journal_upgrade.dfh_upgrade_journal(jdir, project_root=proj, dry_run=True, init=True)
		self.assertEqual((True, False, True, False, True, False), (dry['valid'], dry['exists'], dry['dry_run'], dry['initialized'], dry['would_initialize'], dry['upgraded']))
		self.assertFalse(jdir.exists())
		live = journal_upgrade.dfh_upgrade_journal(jdir, project_root=proj, init=True)
		self.assertEqual((True, True, True, True), (live['valid'], live['exists'], live['initialized'], live['upgraded']))
		self.assertEqual(['≺', '≻'], sorted((p.name for p in jdir.iterdir())))
		self.assertEqual([], [p for p in jdir.rglob('*') if p.is_file()])
		again = journal_upgrade.dfh_upgrade_journal(jdir, project_root=proj, init=True)
		self.assertEqual((True, True, False), (again['valid'], again['exists'], again['upgraded']))
	# 2026-12-30 "Add link-safe --init option to harness.py journal-upgrade":
	# https://github.com/dmitry-ai/harness/issues/1434
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		# 2027-01-02
		# "Delete journal_upgrade module, CLI subcommand, and legacy-v1-compatibility doc (Slice A3)":
		# https://github.com/dmitry-ai/harness/issues/1705
		p1 = self._seed_proj('cli_retired')
		cfg = {'daily_root': 'proposals', 'platforms': {'antigravity': {}}, 'workspace_root': '.'}
		err = io.StringIO()
		with mock.patch('sys.stderr', err), self.assertRaises(SystemExit) as cm:
			CliRunner.main(['journal-upgrade', str(p1)], settings_fn=lambda: cfg)
		self.assertEqual(2, cm.exception.code)
		self.assertIn('invalid choice', err.getvalue())
	# 2026-12-30 "Add link-safe --init option to harness.py journal-upgrade":
	# https://github.com/dmitry-ai/harness/issues/1434
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		proj = self._seed_proj('link_guard')
		link_dir = proj / '🕮'
		link_dir.mkdir(parents=True, exist_ok=True)
		target = link_dir / 'ꙮM'
		real_dir = self._TMP / 'real_target'
		real_dir.mkdir(parents=True, exist_ok=True)
		orig_resolve = Path.resolve
		with mock.patch.object(Path, 'is_junction', autospec=True, side_effect=lambda s: s == link_dir), mock.patch.object(Path, 'resolve', autospec=True, side_effect=lambda s: (real_dir / 'ꙮM') if s == target else orig_resolve(s)):
			with self.assertRaisesRegex(ValueError, 'Linked journal path refused'):
				journal_upgrade.dfh_upgrade_journal(target, project_root=proj, init=True)
			with self.assertRaisesRegex(ValueError, 'Linked journal path refused'):
				journal_upgrade.dfh_upgrade_journal(target, project_root=proj, dry_run=True, init=True)
			with self.assertRaisesRegex(ValueError, 'Linked journal path refused'):
				journal_upgrade.dfh_upgrade_journal(target, project_root=proj, init=False)
		self.assertFalse((real_dir / 'ꙮM').exists())
	# 2026-12-30 "Add link-safe --init option to harness.py journal-upgrade":
	# https://github.com/dmitry-ai/harness/issues/1434
	# @used-by :meth:`T194.t1()`
	# @used-by :meth:`T194.t2()`
	# @used-by :meth:`T194.t3()`
	@classmethod
	def _seed_proj(cls, name: str) -> Path:
		proj = cls._TMP / name
		(proj / 'ꘖ/data').mkdir(parents=True, exist_ok=True)
		(proj / 'ꘖ/project.json').write_text(json.dumps({'fs_version': 2, 'name': name}), encoding='utf-8')
		return proj
if '__main__' == __name__:
	unittest.main()