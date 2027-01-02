# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2027-01-02
# "Route compaction recovery and arch review lookups to V3 contours (Slice B4)":
# https://github.com/dmitry-ai/harness/issues/1713
from Df.Harness.Completion.CompactionHashVerifier import CompactionHashVerifier
from Df.Harness.lib.cleanup_mutation_ops import dfh_prune_folders
import tempfile
import unittest
# 2027-01-01 "Prune all empty UI folders bottom-up in cleanup_mutation_ops":
# https://github.com/dmitry-ai/harness/issues/1661
class T252(unittest.TestCase):
	# 2027-01-01 "Prune all empty UI folders bottom-up in cleanup_mutation_ops":
	# https://github.com/dmitry-ai/harness/issues/1661
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		value = {'collapsedFolderIds': ['old-leaf', 'keep'], 'collapsedFolders': ['old-root', 'keep'], 'folders': [{'id': 'keep', 'name': 'Keep', 'parentId': None}, {'id': 'old-root', 'name': 'Old', 'parentId': None}, {'id': 'old-leaf', 'name': 'Leaf', 'parentId': 'old-root'}, {'id': 'target', 'name': 'Target', 'parentId': None}], 'projectFolderMap': {'alive': 'keep', 'gone': 'target'}}
		removed = dfh_prune_folders(value, ['gone'])
		self.assertEqual({'old-leaf', 'old-root', 'target'}, set(removed))
		self.assertEqual(['keep'], [f['id'] for f in value['folders']])
		self.assertEqual({'alive': 'keep'}, value['projectFolderMap'])
		self.assertEqual(['keep'], value['collapsedFolders'])
		self.assertEqual(['keep'], value['collapsedFolderIds'])
	# 2027-01-01 "Prune all empty UI folders bottom-up in cleanup_mutation_ops":
	# https://github.com/dmitry-ai/harness/issues/1661
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		value = {'folders': [{'id': 'live-f', 'name': 'Live', 'parentId': None}, {'id': 'ghost-root', 'name': 'GhostRoot', 'parentId': None}, {'id': 'ghost-day', 'name': 'GhostDay', 'parentId': 'ghost-root'}], 'projectFolderMap': {'ghost-1': 'ghost-day', 'live-1': 'live-f'}}
		removed = dfh_prune_folders(value, [], live_project_ids={'live-1'})
		self.assertEqual({'ghost-day', 'ghost-root'}, set(removed))
		self.assertEqual(['live-f'], [f['id'] for f in value['folders']])
		self.assertEqual({'live-1': 'live-f'}, value['projectFolderMap'])
	# 2027-01-02
	# "Route compaction recovery and arch review lookups to V3 contours (Slice B4)":
	# https://github.com/dmitry-ai/harness/issues/1713
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			v3, v2 = (Path(tmp).resolve() / 'v3', Path(tmp).resolve() / 'v2')
			v3_t, v2_t = (v3 / 'ꘖ/Ⰿ/♕/turns', v2 / 'ꘖ/data/turns')
			v3_t.mkdir(parents=True)
			v2_t.mkdir(parents=True)
			(v3 / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			r_dir, r_file = CompactionHashVerifier.recovery_paths(v3_t, 'tk1', ensure_gitignore=True)
			self.assertEqual((v3 / 'ꘖ/♺/turns/tk1/recovery', v3 / 'ꘖ/♺/turns/tk1/checkpoint-recovery.json'), (r_dir, r_file))
			self.assertEqual(b'*\n', (v3 / 'ꘖ/♺/.gitignore').read_bytes())
			self.assertEqual((v2_t / 'tk1-recovery', v2_t / 'tk1-checkpoint-recovery.json'), CompactionHashVerifier.recovery_paths(v2_t, 'tk1'))
