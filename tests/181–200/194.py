# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest import mock
# 2027-01-02
# "Delete journal_upgrade module, CLI subcommand, and legacy-v1-compatibility doc (Slice A3)":
# https://github.com/dmitry-ai/harness/issues/1705
from Df.Harness.Journal.JournalCoordinate import JournalCoordinate
from Df.Harness.Journal.JournalCoordinateResolver import JournalCoordinateResolver
from Df.Harness.Upwork.CliRunner import CliRunner
from Df.Harness.lib import path_resolve
from agent_tools import journal as at_journal
import atexit
import importlib.util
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
		# 2027-01-02
		# "Delete journal_upgrade module, CLI subcommand, and legacy-v1-compatibility doc (Slice A3)":
		# https://github.com/dmitry-ai/harness/issues/1705
		# RATCHET-OK: Issue #1705 retires Df.Harness.lib.journal_upgrade and agent_tools.journal upgrade aliases
		self.assertIsNone(importlib.util.find_spec('Df.Harness.lib.journal_upgrade'))
		self.assertFalse(hasattr(at_journal, 'ensure_project_journal_upgraded'))
		self.assertFalse(hasattr(at_journal, 'upgrade_journal'))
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
		# 2027-01-02
		# "Delete journal_upgrade module, CLI subcommand, and legacy-v1-compatibility doc (Slice A3)":
		# https://github.com/dmitry-ai/harness/issues/1705
		# RATCHET-OK: Issue #1705 verifies link confinement via JournalCoordinateResolver after deleting journal_upgrade
		proj = self._seed_proj('link_guard')
		link_dir = proj / '🕮'
		entry = link_dir / 'ꙮM/≺/1–20/1.md'
		entry.parent.mkdir(parents=True, exist_ok=True)
		entry.write_text('# 1. Ok\n', encoding='utf-8')
		coord = JournalCoordinate(is_manual=True, project=None, raw='ꙮM.1', side='≺', step=1)
		self.assertTrue(JournalCoordinateResolver.read_entry(coord, proj)['ok'])
		with mock.patch('Df.Harness.Journal.JournalCoordinateResolver.HookWorkspaceLocator.is_link', side_effect=lambda p: Path(p) == link_dir):
			res = JournalCoordinateResolver.read_entry(coord, proj)
		self.assertFalse(res['ok'])
		self.assertEqual('entry_not_found', res['error'])
	# 2026-12-30 "Add link-safe --init option to harness.py journal-upgrade":
	# https://github.com/dmitry-ai/harness/issues/1434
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