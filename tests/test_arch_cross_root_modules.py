# 2026-12-13 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
_SCRIPTS_DIR = Path(__file__).resolve().parents[1] / 'scripts'
if str(_SCRIPTS_DIR) not in sys.path:
	sys.path.insert(0, str(_SCRIPTS_DIR))
from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
# 2026-12-13 "Preserve matching-slug bare approved_modules in cross-root RepoReceiptSpecification merges": https://github.com/dmitry-ai/harness/issues/712
class ArchCrossRootModulesTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_cross_root_merge_preserves_matching_slug_bare_module_and_rejects_foreign_or_null(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			ws = Path(td) / 'workspace'
			repo = ws / 'nested-repo'
			(repo / '.git').mkdir(parents=True)
			(repo / '.git/config').write_text('[remote "origin"]\n\turl = https://github.com/dmitrii-fediuk/IntelliJ_IDEA.git\n', encoding='utf-8')
			idx_file = ws / '\ua616/data/arch-reviews/index.json'
			idx_file.parent.mkdir(parents=True)
			idx_file.write_text(json.dumps({
				'approved_modules': {
					'src/Matching.java': {'issue_url': 'https://github.com/dmitrii-fediuk/IntelliJ_IDEA/issues/9', 'recorded_at': '2026-12-13T21:00:00+00:00', 'sha256': 'aaa'},
					'src/Foreign.java': {'issue_url': 'https://github.com/other/repo/issues/1', 'recorded_at': '2026-12-13T21:00:00+00:00', 'sha256': 'bbb'},
					'src/NullIssue.java': {'issue_url': None, 'recorded_at': '2026-12-13T21:00:00+00:00', 'sha256': 'ccc'},
				},
				'approved_subjects': {},
				'open_findings': [],
			}), encoding='utf-8')
			with mock.patch.object(RepoReceiptSpecification, 'harness_arch_root', return_value=ws):
				merged, _ = RepoReceiptSpecification().load_scoped_index(repo, [])
			mods = merged.get('approved_modules') or {}
			self.assertEqual('aaa', (mods.get('src/Matching.java') or {}).get('sha256'))
			self.assertNotIn('src/Foreign.java', mods)
			self.assertNotIn('src/NullIssue.java', mods)
if '__main__' == __name__:
	unittest.main()
