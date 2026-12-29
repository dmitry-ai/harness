# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest import mock
from Df.Harness.Issue.IssueFirstEvaluator import IssueFirstEvaluator
from Df.Harness.Issue.IssueFirstPostToolReceipt import IssueFirstPostToolReceipt
from Df.Harness.lib.hook_addon_ops import dfh_is_live_runtime_data_file
import atexit
import hashlib
import os
import shutil
import tempfile
import unittest
# 2026-12-29
# "Exclude Magento app/etc/env.php live runtime mutations in Issue-First checks":
# https://github.com/dmitry-ai/harness/issues/1268
class T138(unittest.TestCase):
	_TMP_ROOT = Path(tempfile.mkdtemp(prefix='df_t138_')).resolve()
	_WARM = (IssueFirstEvaluator([]).evaluate(), IssueFirstPostToolReceipt.merge_targets((), ()))
	atexit.register(shutil.rmtree, _TMP_ROOT, True)
	# 2026-12-29
	# "Exclude Magento app/etc/env.php live runtime mutations in Issue-First checks":
	# https://github.com/dmitry-ai/harness/issues/1268
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		m2, plain = (self._TMP_ROOT / 'm2_pred', self._TMP_ROOT / 'plain_pred')
		(m2 / 'bin').mkdir(parents=True, exist_ok=True)
		(m2 / 'bin/magento').write_text('#!/usr/bin/env php\n', encoding='utf-8')
		plain.mkdir(parents=True, exist_ok=True)
		self.assertTrue(dfh_is_live_runtime_data_file(m2, 'app/etc/env.php', slug='acme/store'))
		self.assertFalse(dfh_is_live_runtime_data_file(m2, 'app/etc/config.php', slug='acme/store'))
		self.assertFalse(dfh_is_live_runtime_data_file(m2, 'app/code/Acme/A.php', slug='acme/store'))
		self.assertFalse(dfh_is_live_runtime_data_file(plain, 'app/etc/env.php', slug='acme/plain'))
	# 2026-12-29
	# "Exclude Magento app/etc/env.php live runtime mutations in Issue-First checks":
	# https://github.com/dmitry-ai/harness/issues/1268
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		root = self._TMP_ROOT / 'posttool_env'
		turns, repo = (root / 'ꘖ/data/turns', root / 'store')
		turns.mkdir(parents=True, exist_ok=True)
		self._seed_magento(repo, 'acme/store')
		cid = '11111111-1111-1111-1111-111111111372'
		pay = {'conversationId': cid, 'cwd': str(repo), 'stepIdx': 4, 'toolCall': {'id': 'tc-env', 'name': 'run_command'}, 'workspacePaths': [str(root)]}
		ctx = {'actor_cid': cid, 'cmd_sha': hashlib.sha256(b'verify').hexdigest(), 'exec_cwd': repo, 'platform': 'antigravity', 'primary_cid': cid, 'tool': 'run_command', 'turn_key': 'tk-env', 'turns_dir': turns}
		with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}):
			IssueFirstPostToolReceipt.capture_pre_call_snapshot({'CommandLine': 'verify'}, pay, ctx, status_fn=lambda _: (True, b''))
			(repo / 'app/etc/env.php').write_text("<?php return ['graphql' => ['id_salt' => 'x']];\n", encoding='utf-8')
			(repo / 'app/code/Acme').mkdir(parents=True, exist_ok=True)
			(repo / 'app/code/Acme/A.php').write_text('<?php\n', encoding='utf-8')
			rec = IssueFirstPostToolReceipt.record_post_tool_delta({'CommandLine': 'verify'}, pay, ctx, status_fn=lambda _: (True, b' M app/etc/env.php\x00?? app/code/Acme/A.php\x00'))
		self.assertTrue(rec['delta_captured'])
		self.assertEqual(['app/code/Acme/A.php'], [t['rel_path'] for t in rec['resolved_targets']])
	# 2026-12-29
	# "Exclude Magento app/etc/env.php live runtime mutations in Issue-First checks":
	# https://github.com/dmitry-ai/harness/issues/1268
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		repo = self._TMP_ROOT / 'eval_env'
		self._seed_magento(repo, 'acme/store')
		env_ev = {'classification': 'production', 'from_receipt': True, 'kind': 'code_write', 'path': str(repo / 'app/etc/env.php'), 'rel_path': 'app/etc/env.php', 'repo_root': str(repo), 'repo_slug': 'acme/store', 'step': 10}
		cfg_ev = {'classification': 'production', 'from_receipt': True, 'kind': 'code_write', 'path': str(repo / 'app/etc/config.php'), 'rel_path': 'app/etc/config.php', 'repo_root': str(repo), 'repo_slug': 'acme/store', 'step': 11}
		self.assertTrue(IssueFirstEvaluator([env_ev]).evaluate()['verified'])
		res = IssueFirstEvaluator([env_ev, cfg_ev]).evaluate()
		self.assertFalse(res['verified'])
		self.assertEqual(1, len(res['violations']))
		self.assertIn('app/etc/config.php', res['violations'][0])
	# 2026-12-29
	# "Exclude Magento app/etc/env.php live runtime mutations in Issue-First checks":
	# https://github.com/dmitry-ai/harness/issues/1268
	# @used-by :meth:`T138.t2()`
	# @used-by :meth:`T138.t3()`
	@staticmethod
	def _seed_magento(repo: Path, slug: str) -> None:
		(repo / '.git/refs/heads').mkdir(parents=True, exist_ok=True)
		(repo / '.git/HEAD').write_text('ref: refs/heads/main\n', encoding='utf-8')
		(repo / '.git/refs/heads/main').write_text('a' * 40 + '\n', encoding='utf-8')
		(repo / '.git/config').write_text(f'[core]\n\trepositoryformatversion = 0\n[remote "origin"]\n\turl = https://github.com/{slug}.git\n', encoding='utf-8')
		(repo / 'bin').mkdir(parents=True, exist_ok=True)
		(repo / 'bin/magento').write_text('#!/usr/bin/env php\n', encoding='utf-8')
		(repo / 'app/etc').mkdir(parents=True, exist_ok=True)
		(repo / 'app/etc/env.php').write_text('<?php return [];\n', encoding='utf-8')