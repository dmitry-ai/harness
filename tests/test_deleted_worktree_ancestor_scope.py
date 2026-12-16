# 2026-12-16 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import json
import sys
import tempfile
import unittest
_SCRIPTS_DIR = Path(__file__).resolve().parents[1] / 'scripts'
if str(_SCRIPTS_DIR) not in sys.path:
	sys.path.insert(0, str(_SCRIPTS_DIR))
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
# 2026-12-16 "Resolve deleted worktree files via unique surviving ancestor in CodeClassifier": https://github.com/dmitry-ai/harness/issues/757
class DeletedWorktreeAncestorScopeTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_deleted_worktree_file_resolves_to_unique_owning_repo_via_ancestor(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			proj = Path(tmp).resolve()
			repo_a = proj / 'repos/repo_a'
			repo_b = proj / 'repos/repo_b'
			(repo_a / '.git').mkdir(parents=True)
			(repo_b / '.git').mkdir(parents=True)
			(repo_a / 'app/design/frontend/Porto/web/css/source').mkdir(parents=True)
			(repo_a / 'app/design/frontend/Porto/web/css/source/base.less').write_text('body {}\n', encoding='utf-8')
			(repo_b / 'app').write_text('marker\n', encoding='utf-8')
			(repo_b / 'vendor/core/etc').mkdir(parents=True)
			(repo_b / 'vendor/core/etc/module.xml').write_text('<config/>\n', encoding='utf-8')
			agent_dir = proj / 'ꘖ'
			agent_dir.mkdir(parents=True)
			(agent_dir / 'paths.json').write_text(json.dumps({
				'code_repos': [repo_a.as_posix(), repo_b.as_posix()],
				'fs_version': 2,
			}), encoding='utf-8')
			deleted_test = proj / 'ꘖ/data/worktrees/wt1/app/design/frontend/Porto/Test/Unit/RemovedTest.php'
			shallow_deleted = proj / 'ꘖ/data/worktrees/wt1/app/NewOnlyFile.php'
			ambiguous_file = proj / 'ꘖ/data/worktrees/wt1/DeletedRootFile.php'
			with CodeClassifier.scoped_scope_cache():
				self.assertEqual(repo_a, CodeClassifier.resolve_code_scope(deleted_test))
				self.assertEqual(repo_a, CodeClassifier.resolve_code_scope(shallow_deleted))
				self.assertEqual(agent_dir, CodeClassifier.resolve_code_scope(ambiguous_file))
if '__main__' == __name__:
	unittest.main()
