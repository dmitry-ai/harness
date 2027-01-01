# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
import json
import tempfile
import unittest
# 2027-01-02
# "Route ActiveTurnPointer and HookWorkspaceLocator to V3 contours (Slice S2a)":
# https://github.com/dmitry-ai/harness/issues/1665
class T255(unittest.TestCase):
	# 2027-01-02
	# "Route ActiveTurnPointer and HookWorkspaceLocator to V3 contours (Slice S2a)":
	# https://github.com/dmitry-ai/harness/issues/1665
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve() / 'p1'
			tdir = root / 'ꘖ/Ⰿ/♕/turns'
			tdir.mkdir(parents=True)
			(root / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			cid = '11111111-1111-1111-1111-111111111111'
			expected = root / 'ꘖ/♺/active-turns' / f'{cid}.json'
			self.assertEqual(expected, ActiveTurnPointer.pointer_path(tdir, cid))
			written = ActiveTurnPointer.write(tdir, cid, {'role': 'primary', 'turn_key': 'tk1'})
			self.assertEqual(expected, written)
			self.assertEqual(b'*\n', (root / 'ꘖ/♺/.gitignore').read_bytes())
			self.assertFalse((tdir / f'{cid}-active-context.json').exists())
			self.assertEqual('tk1', (ActiveTurnPointer.read(tdir, cid) or {}).get('turn_key'))
			self.assertTrue(ActiveTurnPointer.clear_if_turn_key(tdir, cid, 'tk1'))
			self.assertFalse(expected.exists())
			leg = tdir / f'{cid}-active-context.json'
			leg.write_text(json.dumps({'conversation_id': cid, 'role': 'primary', 'turn_key': 'tk2'}), encoding='utf-8')
			self.assertEqual('tk2', (ActiveTurnPointer.read(tdir, cid) or {}).get('turn_key'))
	# 2027-01-02
	# "Route ActiveTurnPointer and HookWorkspaceLocator to V3 contours (Slice S2a)":
	# https://github.com/dmitry-ai/harness/issues/1665
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve() / 'p2'
			(root / 'ꘖ/data/turns').mkdir(parents=True)
			(root / 'ꘖ/Ⰿ/♕/turns').mkdir(parents=True)
			(root / 'ꘖ/Ⰿ/♕/paths.json').write_text('{"version":1,"fs_version":3,"paths":{"turns_dir":"custom"}}\n', encoding='utf-8')
			self.assertEqual((root, root / 'ꘖ/data/turns'), HookWorkspaceLocator.fast_turns_dir(root))
			(root / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			self.assertIsNone(HookWorkspaceLocator.fast_turns_dir(root))
			(root / 'ꘖ/Ⰿ/♕/paths.json').write_text('{"version":1,"fs_version":3}\n', encoding='utf-8')
			wt = root / 'ꘖ/♺/worktrees/task-1/sub'
			wt.mkdir(parents=True)
			self.assertEqual(root, HookWorkspaceLocator.unwrap_project_root(wt))
			self.assertEqual((root, root / 'ꘖ/Ⰿ/♕/turns'), HookWorkspaceLocator.fast_turns_dir(wt))
	# 2027-01-02
	# "Route ActiveTurnPointer and HookWorkspaceLocator to V3 contours (Slice S2a)":
	# https://github.com/dmitry-ai/harness/issues/1665
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve() / 'p3'
			tdir, sent, cid = (root / 'ꘖ/Ⰿ/♕/turns', root / 'ꘖ/Ⰿ/♕/.v3-layout.json', '22222222-2222-2222-2222-222222222222')
			tdir.mkdir(parents=True)
			(root / 'ꘖ/data/turns').mkdir(parents=True)
			sent.mkdir()
			self.assertIsNone(HookWorkspaceLocator.fast_turns_dir(root))
			self.assertEqual(tdir / f'{cid}-active-context.json', ActiveTurnPointer.pointer_path(tdir, cid))
			sent.rmdir()
			sent.write_text('{"version":3}\n', encoding='utf-8')
			(root / 'ꘖ/Ⰿ/♕/paths.json').write_text('{"version":1,"fs_version":3,"paths":{"tracked_dir":"x"}}\n', encoding='utf-8')
			self.assertIsNone(HookWorkspaceLocator.fast_turns_dir(root))
			(root / 'ꘖ/Ⰿ/♕/paths.json').write_text('{"version":1,"fs_version":3,"variables":{"ARTIFACTS_DIR_NAME":"x"}}\n', encoding='utf-8')
			self.assertIsNone(HookWorkspaceLocator.fast_turns_dir(root))
			(root / 'ꘖ/♺').mkdir(parents=True)
			(root / 'ꘖ/♺/.gitignore').write_bytes(b'*\r\n!keep\n')
			ActiveTurnPointer.write(tdir, cid, {'role': 'primary', 'turn_key': 'tk3'})
			self.assertEqual(b'*\n', (root / 'ꘖ/♺/.gitignore').read_bytes())
