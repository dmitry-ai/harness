# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Shadow.ReplayRunner import ReplayRunner
from Df.Harness.Shadow.WorkspaceCloner import WorkspaceCloner
from Df.Harness.lib.project import dfh_is_skipped_rel
from Df.Harness.lib.shadow_clone import _handle_rmtree_readonly, dfh_cleanup_shadow_root
from Df.Harness.lib.shadow_command import dfh_persist_shadow_replay_receipt
import json
import os
import stat
import tempfile
import unittest
# 2026-12-26 "Fix Windows read-only shadow-replay cleanup and self-workspace receipt persistence": https://github.com/dmitry-ai/harness/issues/951
class T9(unittest.TestCase):
	# 2026-12-26 "Fix Windows read-only shadow-replay cleanup and self-workspace receipt persistence": https://github.com/dmitry-ai/harness/issues/951
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		for rel in ('.git/objects/00/abc', 'sub/.git/HEAD', 'pkg/__pycache__/a.pyc', 'ꘖ/data/worktrees/w1/f.py', 'ꘖ/data/runtime-snapshots/s1/a.json', 'ꘖ/data/land-cache/x.json', 'ꘖ/data/test-impact/i.json', 'ꘖ/data/test-worker-slots/s.json'):
			self.assertTrue(dfh_is_skipped_rel(Path(rel)), rel)
		self.assertFalse(dfh_is_skipped_rel(Path('ꘖ/data/turns/turn1.json')))
		with tempfile.TemporaryDirectory() as td:
			src, dst = (Path(td).resolve() / 'src', Path(td).resolve() / 'dst')
			for rel in ('.git/objects/00/obj1', 'ꘖ/data/worktrees/wt1/a.py', 'ꘖ/data/turns/t1.json', 'readme.md'):
				fp = src / rel
				fp.parent.mkdir(parents=True, exist_ok=True)
				fp.write_text('x', encoding='utf-8')
			WorkspaceCloner(src, dst, hardlink_evidence=False).run()
			self.assertTrue((dst / 'ꘖ/data/turns/t1.json').is_file())
			self.assertTrue((dst / 'readme.md').is_file())
			self.assertFalse((dst / '.git').exists())
			self.assertFalse((dst / 'ꘖ/data/worktrees').exists())
	# 2026-12-26 "Fix Windows read-only shadow-replay cleanup and self-workspace receipt persistence": https://github.com/dmitry-ai/harness/issues/951
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			parent = Path(td).resolve() / 'shadow-replay'
			run_dir = parent / 'run-abc123'
			ro_file = run_dir / 'nested/readonly.dat'
			ro_file.parent.mkdir(parents=True, exist_ok=True)
			ro_file.write_text('locked-ro', encoding='utf-8')
			os.chmod(ro_file, stat.S_IREAD)
			self.assertTrue(dfh_cleanup_shadow_root(run_dir))
			self.assertFalse(run_dir.exists())
			self.assertFalse(parent.exists())
	# 2026-12-26 "Fix Windows read-only shadow-replay cleanup and self-workspace receipt persistence": https://github.com/dmitry-ai/harness/issues/951
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve() / 'proj'
			(root / 'ꘖ/data').mkdir(parents=True, exist_ok=True)
			rep = {'errors': [], 'stages_verified': ['turn_begin'], 'valid': True}
			fail_rep = {'errors': ['boom'], 'stages_verified': [], 'valid': False}
			with patch('Df.Harness.lib.shadow_command._harness_repo_head', return_value='a' * 40):
				# 2026-12-31
				# "Persist passing shadow-replay receipt by default in shadow_command":
				# https://github.com/dmitry-ai/harness/issues/1595
				self.assertIsNone(dfh_persist_shadow_replay_receipt(root, root, fail_rep, exec_rename_domain=None, command=None))
				saved_fail = dfh_persist_shadow_replay_receipt(root, root, fail_rep, exec_rename_domain=None, command=None, explicit_workspace=True)
				saved = dfh_persist_shadow_replay_receipt(root, root, rep, exec_rename_domain=None, command=None)
			self.assertTrue(None is not saved_fail and None is not saved)
			doc = json.loads(Path(str(saved)).read_text(encoding='utf-8'))
			self.assertTrue(doc['valid'])
			self.assertEqual('replay', doc['mode'])
			runner = ReplayRunner(root, '11111111-1111-1111-1111-111111111111', workspace=root)
			with patch('Df.Harness.Shadow.ReplayRunner.dfh_persist_shadow_replay_receipt', return_value=str(saved)) as mock_p:
				runner._ReplayRunner__build_report(None, root / 's', True, ['turn_begin'], {}, [])
			self.assertTrue(mock_p.call_args.kwargs.get('explicit_workspace'))
	# 2026-12-26 "Fix Windows read-only shadow-replay cleanup and self-workspace receipt persistence": https://github.com/dmitry-ai/harness/issues/951
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		self.assertTrue(dfh_is_skipped_rel(Path('nested/ꘖ/data/worktrees/w1/a.py')))
		with tempfile.TemporaryDirectory() as td:
			src = Path(td).resolve() / 'src'
			dst, ro = (src / 'inside-dst', src / 'ro.txt')
			src.mkdir(parents=True, exist_ok=True)
			(src / 'ok.txt').write_text('ok', encoding='utf-8')
			WorkspaceCloner(src, dst, hardlink_evidence=False).run()
			self.assertTrue((dst / 'ok.txt').is_file())
			self.assertFalse((dst / 'inside-dst').exists())
			ro.write_text('x', encoding='utf-8')
			os.chmod(ro, stat.S_IREAD)
			with patch('Df.Harness.lib.shadow_clone.os.chmod') as mock_ch:
				with self.assertRaises(FileNotFoundError):
					_handle_rmtree_readonly(os.unlink, str(ro), FileNotFoundError('missing'))
				with self.assertRaises(PermissionError):
					_handle_rmtree_readonly(os.scandir, str(src), PermissionError('denied'))
				mock_ch.assert_not_called()
			_handle_rmtree_readonly(os.unlink, str(ro), (PermissionError, PermissionError('ro'), None))
			self.assertFalse(ro.exists())
