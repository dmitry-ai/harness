# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.lib.cleanup_mutation_ops import dfh_prune_folders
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
