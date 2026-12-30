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
		p1, p2 = (self._seed_proj('cli_manual'), self._seed_proj('cli_default'))
		cfg = {'daily_root': 'proposals', 'platforms': {'antigravity': {}}, 'workspace_root': '.'}
		buf = io.StringIO()
		with mock.patch('sys.stdout', buf):
			rc1 = CliRunner.main(['journal-upgrade', str(p1), '--journal', '🕮/ꙮM', '--init', '--dry-run'], settings_fn=lambda: cfg)
			rc2 = CliRunner.main(['journal-upgrade', str(p1), '--journal', '🕮/ꙮM', '--init'], settings_fn=lambda: cfg)
			rc3 = CliRunner.main(['journal-upgrade', str(p2), '--init', '--dry-run'], settings_fn=lambda: cfg)
			rc4 = CliRunner.main(['journal-upgrade', str(p2), '--init'], settings_fn=lambda: cfg)
		self.assertEqual((0, 0, 0, 0), (rc1, rc2, rc3, rc4))
		self.assertTrue((p1 / '🕮/ꙮM/≻').is_dir() and (p1 / '🕮/ꙮM/≺').is_dir())
		self.assertTrue((p2 / 'ꙮ/≻').is_dir() and (p2 / 'ꙮ/≺').is_dir())
		self.assertEqual([], [p for p in (p1 / '🕮/ꙮM').rglob('*') if p.is_file()])
		self.assertEqual([], [p for p in (p2 / 'ꙮ').rglob('*') if p.is_file()])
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