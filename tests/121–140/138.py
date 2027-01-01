# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
from Df.Harness.Issue.IssueFirstEvaluator import IssueFirstEvaluator
from Df.Harness.Issue.IssueFirstPostToolReceipt import IssueFirstPostToolReceipt
from Df.Harness.Issue.Linter import Linter
from Df.Harness.lib import path_resolve as _pres
from Df.Harness.lib.hook_addon_ops import dfh_is_live_runtime_data_file
from agent_tools import path_registry as _pr
import atexit
import hashlib
import json
import os
import shutil
import tempfile
import unittest
# 2026-12-29
# "Exclude Magento app/etc/env.php live runtime mutations in Issue-First checks":
# https://github.com/dmitry-ai/harness/issues/1268
class T138(unittest.TestCase):
	_TMP_ROOT = Path(tempfile.mkdtemp(prefix='df_t138_')).resolve()
	# 2026-12-31
	# "Warm IssueFirstEvaluator project_root path in T138 to eliminate duration breach":
	# https://github.com/dmitry-ai/harness/issues/1538
	_WARM = (EvidenceWorkspace.evidence_issue_files(_TMP_ROOT, 'acme/w', 'issue-1.json'), IssueFirstEvaluator([{'action': 'create', 'kind': 'issue_action', 'number': 1, 'parent_number': 2, 'repo': 'acme/w', 'step': 1}], project_root=_TMP_ROOT).evaluate(), IssueFirstPostToolReceipt.merge_targets((), ()), Linter(), _pr.store_path('github_evidence_dir'), _pres.dfh_load_registry())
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
	# 2026-12-31
	# "Clear reopened parent from closed_parents in IssueFirstEvaluator":
	# https://github.com/dmitry-ai/harness/issues/1522
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		proj = self._TMP_ROOT / 'reopen_parent'
		ev_dir = proj / 'ꘖ/KB/Evidence/GitHub/acme__reopen-demo'
		ev_dir.mkdir(parents=True, exist_ok=True)
		(ev_dir / 'issue-1497.json').write_text(json.dumps({'issue': {'number': 1497, 'state': 'closed'}}), encoding='utf-8')
		(ev_dir / 'issue-1508.json').write_text(json.dumps({'issue': {'number': 1508, 'parent_number': 1497, 'state': 'closed'}}), encoding='utf-8')
		base = [self._issue_ev(1, 'create', 1497), self._issue_ev(2, 'create', 1508, 1497), self._issue_ev(3, 'create', 1514, 1508), self._issue_ev(4, 'close', 1508, 1497)]
		reopen = {'action': 'edit', 'kind': 'issue_action', 'number': 1508, 'parent_number': 1497, 'repo': 'acme/reopen-demo', 'state': 'open', 'step': 5}
		tail = [self._issue_ev(6, 'create', 1518, 1508), self._issue_ev(7, 'close', 1508, 1497)]
		ok_fast = SimpleNamespace(agent_dir=proj / 'ꘖ', code_repos=(), evidence_dir=proj / 'ꘖ/KB/Evidence', fs_version=2, has_overlay=False, root=proj, similar_projects=(), turns_dir=proj / 'ꘖ/data/turns')
		with mock.patch('agent_tools.path_registry.project_paths', return_value=ok_fast), mock.patch('agent_tools.path_registry.store_path', return_value=proj / 'ꘖ/KB/Evidence/GitHub'), mock.patch('agent_tools.path_registry.workspace_override', return_value=None):
			ok = IssueFirstEvaluator([*base, reopen, *tail], project_root=proj).evaluate()
			self.assertTrue(ok['verified'], ok['violations'])
			ok_no_trail = IssueFirstEvaluator([*base, reopen, tail[0]], project_root=proj).evaluate()
			self.assertTrue(ok_no_trail['verified'], ok_no_trail['violations'])
			bad = IssueFirstEvaluator([*base, *tail], project_root=proj).evaluate()
		self.assertFalse(bad['verified'])
		self.assertIn('closed parent issue #1508', bad['violations'][0])
	# 2026-12-31
	# "Clear reopened parent from closed_parents in IssueFirstEvaluator":
	# https://github.com/dmitry-ai/harness/issues/1522
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		proj = self._TMP_ROOT / 'reopen_mem'
		proj.mkdir(parents=True, exist_ok=True)
		base = [self._issue_ev(1, 'create', 1497), self._issue_ev(2, 'create', 1508, 1497), self._issue_ev(3, 'create', 1514, 1508), self._issue_ev(4, 'close', 1508, 1497)]
		reopen = {'action': 'edit', 'kind': 'issue_action', 'number': 1508, 'parent_number': 1497, 'repo': 'acme/reopen-demo', 'state': 'open', 'step': 5}
		edit_close = {'action': 'edit', 'kind': 'issue_action', 'number': 1508, 'parent_number': 1497, 'repo': 'acme/reopen-demo', 'state': 'closed', 'step': 6}
		reopen2 = {'action': 'edit', 'kind': 'issue_action', 'number': 1508, 'parent_number': 1497, 'repo': 'acme/reopen-demo', 'state': 'open', 'step': 7}
		res = IssueFirstEvaluator([*base, reopen, edit_close, self._issue_ev(7, 'create', 1519, 1508)], project_root=proj).evaluate()
		self.assertFalse(res['verified'])
		self.assertIn('closed parent issue #1508', res['violations'][0])
		ok_reopen = IssueFirstEvaluator([*base, reopen, edit_close, reopen2, self._issue_ev(8, 'create', 1519, 1508)], project_root=proj).evaluate()
		self.assertTrue(ok_reopen['verified'], ok_reopen['violations'])
	# 2027-01-01 "Fix IssueFirstEvaluator skipping parent_number index on closed-issue edit":
	# https://github.com/dmitry-ai/harness/issues/1650
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		proj = self._TMP_ROOT / 'closed_edit_parent'
		ev_dir = proj / 'ꘖ/KB/Evidence/GitHub/acme__reopen-demo'
		ev_dir.mkdir(parents=True, exist_ok=True)
		(ev_dir / 'issue-1614.json').write_text(json.dumps({'issue': {'number': 1614, 'state': 'closed'}}), encoding='utf-8')
		(ev_dir / 'issue-1645.json').write_text(json.dumps({'issue': {'number': 1645, 'parent_number': 1614, 'state': 'closed'}}), encoding='utf-8')
		evs = [self._issue_ev(1, 'create', 1614), self._issue_ev(2, 'close', 1614), self._issue_ev(3, 'create', 1645), self._issue_ev(4, 'close', 1645), {'action': 'edit', 'kind': 'issue_action', 'number': 1645, 'parent_number': 1614, 'repo': 'acme/reopen-demo', 'state': 'closed', 'step': 5}]
		ok_fast = SimpleNamespace(agent_dir=proj / 'ꘖ', code_repos=(), evidence_dir=proj / 'ꘖ/KB/Evidence', fs_version=2, has_overlay=False, root=proj, similar_projects=(), turns_dir=proj / 'ꘖ/data/turns')
		with mock.patch('agent_tools.path_registry.project_paths', return_value=ok_fast), mock.patch('agent_tools.path_registry.store_path', return_value=proj / 'ꘖ/KB/Evidence/GitHub'), mock.patch('agent_tools.path_registry.workspace_override', return_value=None):
			res = IssueFirstEvaluator(evs, project_root=proj).evaluate()
			bad = IssueFirstEvaluator([self._issue_ev(1, 'create', 1614), self._issue_ev(2, 'close', 1614), self._issue_ev(3, 'create', 1646, 1614)], project_root=proj).evaluate()
		self.assertTrue(res['verified'], res['violations'])
		self.assertFalse(bad['verified'])
		self.assertIn('closed parent issue #1614', bad['violations'][0])
	# 2026-12-31
	# "Clear reopened parent from closed_parents in IssueFirstEvaluator":
	# https://github.com/dmitry-ai/harness/issues/1522
	# @used-by :meth:`T138.t4()`
	# @used-by :meth:`T138.t5()`
	# @used-by :meth:`T138.t6()`
	@staticmethod
	def _issue_ev(step: int, action: str, num: int, parent_num: int | None=None) -> dict:
		r: dict = {'action': action, 'kind': 'issue_action', 'number': num, 'repo': 'acme/reopen-demo', 'step': step}
		if None is not parent_num:
			r['parent_number'] = parent_num
		return r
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