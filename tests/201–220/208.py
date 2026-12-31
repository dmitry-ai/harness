# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Config.SharedNativeWorktreeSyncer import SharedNativeWorktreeSyncer
# 2026-12-31
# "Expand local shell variables in MainCheckoutGitMutationGate before Git inspection":
# https://github.com/dmitry-ai/harness/issues/1527
from Df.Harness.Gate.MainCheckoutGitMutationGate import MainCheckoutGitMutationGate
from Df.Harness.Git.BatchWorktreeLander import BatchWorktreeLander
from Df.Harness.Git.DirtyMainChecker import DirtyMainChecker
from Df.Harness.Git.LandTimeoutEscalationSpecification import LandTimeoutEscalationSpecification
from Df.Harness.Git.LandingTicket import LandingTicket
from Df.Harness.Git.MainCheckoutCleanRestoreSpecification import MainCheckoutCleanRestoreSpecification
from Df.Harness.Git.MainCheckoutMutationSpecification import MainCheckoutMutationSpecification
from Df.Harness.Git.MainGeneratedManifestCleaner import MainGeneratedManifestCleaner
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Git.WorktreeFsyncer import WorktreeFsyncer
from Df.Harness.Git.WorktreeLander import WorktreeLander
from Df.Harness.Git.WorktreeMerger import WorktreeMerger
from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
from Df.Harness.Tdd.OutcomeParser import OutcomeParser
# 2026-12-31
# "Expose explicit --batch flag on worktree-land CLI": https://github.com/dmitry-ai/harness/issues/1558
from Df.Harness.lib.cli_registry_defs import dfh_add_registered_parsers
from agent_tools.worktree_flow import dispatch_worktree_land
import argparse
import atexit
# 2026-12-31
# "Attach incremental turn-hygiene preflight summary in WorktreeLander":
# https://github.com/dmitry-ai/harness/issues/1559
import json
import os
import shutil
import tempfile
import unittest
# 2026-12-31
# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
# https://github.com/dmitry-ai/harness/issues/1490
class T208(unittest.TestCase):
	_TMP = Path(tempfile.mkdtemp(prefix='df_t208_')).resolve()
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		repo = self._make_harness_repo('t1')
		gen_agents = b'# Codex: Upwork\n<!-- Generated from x; run harness.py build-native to update. -->\n'
		# @used-by :meth:`T208.t1()`
		def _read(_self, args, check=False):
			return SimpleNamespace(returncode=0, stdout=b'' if 'diff' == args[0] else gen_agents)
		with patch.object(RepoGate, 'run_read', _read):
			self.assertTrue(MainCheckoutCleanRestoreSpecification.is_safe_generated_restore(repo, 'restore', ('--source=HEAD', '--', 'platforms/antigravity/hooks.json')))
			self.assertTrue(MainCheckoutCleanRestoreSpecification.is_safe_generated_restore(repo, 'restore', ('-s', 'HEAD', '-W', '--', 'platforms/codex/AGENTS.md')))
			self.assertTrue(MainCheckoutCleanRestoreSpecification.is_safe_generated_restore(repo, 'checkout', ('HEAD', '--', 'platforms/antigravity/rules.json', 'AGENTS.md')))
			self.assertTrue(MainCheckoutCleanRestoreSpecification.is_safe_generated_restore(repo, 'restore', ('--source', 'HEAD', '--', 'antigravity/hooks.json'), cwd=repo / 'platforms'))
		with patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=b'platforms/antigravity/rules.json\x00')):
			self.assertFalse(MainCheckoutCleanRestoreSpecification.is_safe_generated_restore(repo, 'checkout', ('HEAD', '--', 'platforms/antigravity/rules.json')))
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		repo = self._make_harness_repo('t2')
		cases = (
			('restore', ('--source=HEAD', '--', 'scripts/harness.py')),
			('restore', ('--source=HEAD', '--', 'platforms/antigravity/hooks.json', 'rules/00-scope.md')),
			('restore', ('--source=HEAD', '--', '.')),
			('restore', ('--source=HEAD', '--', 'platforms/*')),
			('restore', ('--source=HEAD', '--', ':(glob)platforms/antigravity/*.json')),
			('restore', ('--staged', '--source=HEAD', '--', 'platforms/antigravity/hooks.json')),
			('restore', ('--source=HEAD~1', '--', 'platforms/antigravity/hooks.json')),
			('restore', ('--', 'platforms/antigravity/hooks.json')),
			('checkout', ('--', 'platforms/antigravity/hooks.json')),
			('checkout', ('main', '--', 'platforms/antigravity/hooks.json')),
			('checkout', ('HEAD', '--', '../outside.json')),
		)
		for sub, rest in cases:
			self.assertFalse(MainCheckoutCleanRestoreSpecification.is_safe_generated_restore(repo, sub, rest), msg=f'{sub} {rest}')
		with patch('Df.Harness.Git.MainCheckoutCleanRestoreSpecification.dfh_is_linked', return_value=True):
			self.assertFalse(MainCheckoutCleanRestoreSpecification.is_safe_generated_restore(repo, 'checkout', ('HEAD', '--', 'platforms/antigravity/hooks.json')))
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		repo = self._make_harness_repo('t3')
		with patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=b'')), patch.dict(os.environ, {'GIT_DIR': '', 'GIT_WORK_TREE': ''}):
			for pretool in (True, False):
				self.assertIsNone(MainCheckoutMutationSpecification.check_argv(repo, ['git', 'restore', '--source=HEAD', '--', 'platforms/antigravity/hooks.json'], is_agent=True, from_pretool=pretool))
				self.assertIsNone(MainCheckoutMutationSpecification.check_argv(repo, ['git', '-C', str(repo / 'platforms'), 'checkout', 'HEAD', '--', 'antigravity/rules.json'], is_agent=True, from_pretool=pretool))
				self.assertIsNotNone(MainCheckoutMutationSpecification.check_argv(repo, ['git', 'checkout', 'HEAD', '--', 'scripts/harness.py'], is_agent=True, from_pretool=pretool))
				self.assertIsNotNone(MainCheckoutMutationSpecification.check_argv(repo, ['git', 'restore', '--source=HEAD', '--', 'rules/00-scope.md'], is_agent=True, from_pretool=pretool))
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		repo = self._make_harness_repo('t4')
		(repo / 'platforms/antigravity/hooks.json').write_bytes(b'{"a":1}\r\n')
		(repo / 'platforms/antigravity/rules.json').write_bytes(b'{"gen":true}\n')
		(repo / 'platforms/antigravity/skills.json').write_bytes(b'{"hand":1}\n')
		porcelain = b' M platforms/antigravity/hooks.json\x00 M platforms/antigravity/rules.json\x00 M platforms/antigravity/skills.json\x00M  platforms/codex/AGENTS.md\x00 M scripts/harness.py\x00'
		calls, synced = ([], [])
		blobs = {'HEAD:platforms/antigravity/hooks.json': b'{"a":1}\n', 'HEAD:platforms/antigravity/rules.json': b'{"old":0}\n', 'HEAD:platforms/antigravity/skills.json': b'{"old":0}\n'}
		# @used-by :meth:`T208.t4()`
		def _read(_self, args, check=False):
			return SimpleNamespace(returncode=0, stdout=porcelain if 'status' == args[0] else blobs.get(args[1], b''))
		with patch.object(RepoGate, 'run_read', _read), patch.object(SharedNativeWorktreeSyncer, 'expected_outputs', return_value={'platforms/antigravity/rules.json': b'{"gen":true}\n'}), patch.object(WorktreeFsyncer, 'fsync_file', side_effect=lambda p: (synced.append(Path(p).name) or True)):
			cleaned = MainGeneratedManifestCleaner(repo, git_exec_fn=lambda _r, *a: (calls.append(a) or SimpleNamespace(returncode=0, stderr='', stdout=''))).clean_dirty_generated()
		self.assertEqual(['platforms/antigravity/hooks.json', 'platforms/antigravity/rules.json'], cleaned)
		self.assertEqual([('checkout', 'HEAD', '--', 'platforms/antigravity/hooks.json', 'platforms/antigravity/rules.json')], calls)
		self.assertEqual(['hooks.json', 'rules.json'], synced)
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		repo = self._make_harness_repo('t5')
		calls = []
		exec_fn = lambda _r, *a: (calls.append(a) or SimpleNamespace(returncode=0, stderr='', stdout=''))
		(repo / '.git/MERGE_HEAD').write_text('1' * 40, encoding='utf-8')
		self.assertEqual([], MainGeneratedManifestCleaner(repo, git_exec_fn=exec_fn).clean_dirty_generated())
		(repo / '.git/MERGE_HEAD').unlink()
		with patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=b'UU platforms/antigravity/hooks.json\x00')):
			self.assertEqual([], MainGeneratedManifestCleaner(repo, git_exec_fn=exec_fn).clean_dirty_generated())
		with patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=b' M platforms/antigravity/hooks.json\x00')), patch('Df.Harness.Git.MainGeneratedManifestCleaner.dfh_is_linked', return_value=True):
			self.assertEqual([], MainGeneratedManifestCleaner(repo, git_exec_fn=exec_fn).clean_dirty_generated())
		self.assertEqual([], calls)
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		repo = self._make_harness_repo('t6')
		wt, order = (self._TMP / 't6_wt', [])
		wt.mkdir(parents=True, exist_ok=True)
		tk = LandingTicket(actor_conversation_id='', branch='task/t6', conversation_id='', created_at='2026-12-31T00:00:00+00:00', head_sha='1' * 40, options={}, owner='t', pid=1, platform='antigravity', repo=str(repo), status='queued', ticket_id='tk-6', turn_key='tk', worktree_path=str(wt))
		cfg = {'cleanup_fn': None, 'git_exec_fn': None, 'health_fn': None, 'no_tests_reason': None, 'polyglot_test_fn': None, 'post_merge_fn': None, 'promote_snapshot': False, 'push': False, 'remove': False, 'run_tests': False, 'snapshot_store': None, 'tag': False, 'target_branch': 'main', 'workers': 1}
		with patch.object(LandTimeoutEscalationSpecification, 'run_guarded', side_effect=lambda *_a, **kw: kw['run_fn']()), patch.object(RepoGate, 'git', return_value=b''), patch.object(MainGeneratedManifestCleaner, 'clean_dirty_generated', side_effect=lambda: (order.append('clean') or ['platforms/antigravity/hooks.json'])), patch.object(DirtyMainChecker, 'find_blocking', side_effect=lambda: (order.append('dirty') or [])), patch.object(WorktreeRebaseVerifier, 'verify', return_value=(None, 0, None, None)), patch.object(WorktreeMerger, 'merge', return_value={'landed': False, 'stage': 'done', 'valid': False}), patch.object(OutcomeParser, 'is_verified_land_result', return_value=False):
			res = WorktreeLander.land_single_under_lease(repo, tk, cfg)
		self.assertEqual(['clean', 'dirty'], order)
		self.assertEqual('done', res['stage'])
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		repo = self._make_harness_repo('t7')
		gen_hdr = '# Codex: Upwork\n<!-- Generated from x; run harness.py build-native to update. -->\n'
		(repo / 'AGENTS.md').write_bytes((gen_hdr + 'human edit\n').encode('utf-8'))
		with patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=b'')), patch.dict(os.environ, {'GIT_DIR': '', 'GIT_WORK_TREE': ''}):
			self.assertIsNone(MainCheckoutMutationSpecification.check_argv(repo, ['git', '--no-optional-locks', '-C', str(repo / 'platforms'), 'restore', '--source=HEAD', '--', 'antigravity/hooks.json'], is_agent=True, from_pretool=True))
			self.assertIsNotNone(MainCheckoutMutationSpecification.check_argv(repo, ['git', '--git-dir', str(repo / '.git'), 'restore', '--source=HEAD', '--', 'platforms/antigravity/hooks.json'], is_agent=True, from_pretool=True))
			self.assertIsNotNone(MainCheckoutMutationSpecification.check_argv(repo, ['git', '--work-tree', str(repo), 'restore', '--source=HEAD', '--', 'platforms/antigravity/hooks.json'], is_agent=True, from_pretool=True))
			self.assertIsNotNone(MainCheckoutMutationSpecification.check_argv(repo, ['git', '-c', 'core.worktree=/tmp', 'restore', '--source=HEAD', '--', 'platforms/antigravity/hooks.json'], is_agent=True, from_pretool=True))
			self.assertIsNotNone(MainCheckoutMutationSpecification.check_argv(repo, ['git', 'restore', '--source=HEAD', '--', 'platforms/antigravity/hooks.json'], is_agent=True, env_map={'GIT_DIR': str(repo / '.git')}, from_pretool=True))
			with patch.dict(os.environ, {'GIT_WORK_TREE': str(repo)}):
				self.assertIsNotNone(MainCheckoutMutationSpecification.check_argv(repo, ['git', 'restore', '--source=HEAD', '--', 'platforms/antigravity/hooks.json'], is_agent=True, from_pretool=True))
		# @used-by :meth:`T208.t7()`
		def _read_ag(_self, args, check=False):
			return SimpleNamespace(returncode=0, stdout=b' M AGENTS.md\x00' if 'status' == args[0] else (gen_hdr + 'orig\n').encode('utf-8'))
		with patch.object(RepoGate, 'run_read', _read_ag), patch.object(SharedNativeWorktreeSyncer, 'expected_outputs', return_value={}):
			self.assertEqual([], MainGeneratedManifestCleaner(repo, git_exec_fn=lambda *_a: SimpleNamespace(returncode=0, stderr='', stdout='')).clean_dirty_generated())
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		from Df.Harness.Git.BatchReplayEngine import BatchReplayEngine
		from Df.Harness.Git.WorktreeCreator import WorktreeCreator
		from Df.Harness.Tdd.Enforcement import Enforcement
		repo, wt1, wt2, order = (self._make_harness_repo('t8'), self._TMP / 't8_w1', self._TMP / 't8_w2', [])
		for w in (wt1, wt2):
			w.mkdir(parents=True, exist_ok=True)
			(repo / f'.git/worktrees/{w.name}').mkdir(parents=True, exist_ok=True)
			(repo / f'.git/worktrees/{w.name}/commondir').write_text('../..\n', encoding='utf-8')
			(w / '.git').write_text(f'gitdir: {repo.as_posix()}/.git/worktrees/{w.name}\n', encoding='utf-8')
		cfg = {'cleanup_fn': None, 'git_exec_fn': lambda *_a: SimpleNamespace(returncode=0, stderr='', stdout=''), 'health_fn': None, 'no_tests_reason': None, 'polyglot_test_fn': None, 'post_merge_fn': None, 'promote_snapshot': False, 'push': False, 'record_ledger': False, 'remove': False, 'run_tests': False, 'snapshot_store': None, 'tag': False, 'target_branch': 'main', 'under_lease': True, 'workers': 1}
		brs = iter(('task/w1', 'task/w2'))
		# @used-by :meth:`T208.t8()`
		def _git(_self, *a):
			return b'' if 'status' == a[0] else (f'{next(brs)}\n'.encode('utf-8') if '--abbrev-ref' in a else (b'1' * 40 + b'\n'))
		with patch.object(RepoGate, 'git', _git), patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=b'1' * 40)), patch.object(Enforcement, 'verify_worktree_land_parity', return_value={'verified': True, 'violations': []}), patch.object(BatchReplayEngine, 'classify_files', side_effect=[({'a.py'}, set()), ({'b.py'}, set())]), patch.object(WorktreeCreator, 'begin', return_value={'branch': 'task/stg', 'worktree': str(self._TMP / 't8_stg')}), patch.object(BatchReplayEngine, 'replay_worktrees', return_value=(None, [1, 1])), patch.object(WorktreeRebaseVerifier, 'verify', return_value=(None, 0, None, None)), patch.object(MainGeneratedManifestCleaner, 'clean_dirty_generated', side_effect=lambda: (order.append('clean') or ['platforms/antigravity/hooks.json'])), patch.object(DirtyMainChecker, 'find_blocking', side_effect=lambda: (order.append('dirty') or ['blocked.py'])):
			res = BatchWorktreeLander((wt1, wt2), cfg).land()
		self.assertEqual('dirty_main', res.get('stage'))
		self.assertEqual(['clean', 'dirty'], order)
	# 2026-12-31
	# "Expand local shell variables in MainCheckoutGitMutationGate before Git inspection":
	# https://github.com/dmitry-ai/harness/issues/1527
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		repo, wt = (self._make_harness_repo('t9'), self._TMP / 't9_wt')
		wt.mkdir(parents=True, exist_ok=True)
		(repo / '.git/worktrees/t9_wt').mkdir(parents=True, exist_ok=True)
		(repo / '.git/worktrees/t9_wt/commondir').write_text('../..\n', encoding='utf-8')
		(wt / '.git').write_text(f'gitdir: {repo.as_posix()}/.git/worktrees/t9_wt\n', encoding='utf-8')
		gate = MainCheckoutGitMutationGate()
		with patch.dict(os.environ, {'GIT_DIR': '', 'GIT_WORK_TREE': ''}):
			blocked = gate.check('run_command', {'CommandLine': f'$repo = "{repo.as_posix()}"; git -C $repo commit -m x'}, {'cwd': str(wt)})
			allowed = gate.check('run_command', {'CommandLine': f'$wt = "{wt.as_posix()}"; git -C $wt add a.py'}, {'cwd': str(repo)})
			blocked_sh = gate.check('run_command', {'CommandLine': f'repo="{repo.as_posix()}"; git -C "$repo" tag -d 1.0.0'}, {'cwd': str(wt)})
		self.assertIsNotNone(blocked)
		self.assertIsNone(allowed)
		self.assertIsNotNone(blocked_sh)
	# 2026-12-31
	# "Expose explicit --batch flag on worktree-land CLI":
	# https://github.com/dmitry-ai/harness/issues/1558
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		root = self._TMP / 't10'
		w1, w2 = (root / 'wt-a', root / 'wt-b')
		p = argparse.ArgumentParser()
		dfh_add_registered_parsers(p.add_subparsers(dest='cmd'), target_cmd='worktree-land')
		ns_b = p.parse_args(['worktree-land', '--batch', str(w1), str(w2)])
		ns_d = p.parse_args(['worktree-land', str(w1)])
		self.assertTrue(ns_b.batch and [w1, w2] == ns_b.worktree and (not ns_d.batch))
		base = {'batch': True, 'keep': False, 'no_tests': False, 'no_tests_reason': None, 'owner': 'o', 'push': False, 'record_impact': False, 'remove': False, 'repo': None, 'shell_wait_budget': None, 'suite_timeout': None, 'tag': False, 'target': 'main', 'timeout': 60.0, 'wait_ticket': None, 'workers': 2, 'worktree': [w1]}
		for bad in (base, {**base, 'worktree': []}, {**base, 'wait_ticket': 'tk1', 'worktree': [w1, w2]}):
			with self.assertRaises(ValueError):
				dispatch_worktree_land(SimpleNamespace(**bad))
		seen: list[list[Path]] = []
		with patch('agent_tools.worktree_flow.worktree_land_batch', side_effect=lambda wts, **_k: (seen.append(list(wts)) or {'batch': True, 'landed': True, 'valid': True})):
			r_exp = dispatch_worktree_land(SimpleNamespace(**{**base, 'worktree': [w1, w2]}))
			r_imp = dispatch_worktree_land(SimpleNamespace(**{**base, 'batch': False, 'worktree': [w1, w2]}))
		self.assertTrue(r_exp['valid'] and r_imp['valid'] and [[w1, w2], [w1, w2]] == seen)
	# 2026-12-31
	# "Attach incremental turn-hygiene preflight summary in WorktreeLander":
	# https://github.com/dmitry-ai/harness/issues/1559
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		repo = self._make_harness_repo('t11')
		wt, tdir = (self._TMP / 't11_wt', repo / 'ꘖ/data/turns')
		wt.mkdir(parents=True, exist_ok=True)
		tdir.mkdir(parents=True, exist_ok=True)
		tk = LandingTicket(actor_conversation_id='', branch='task/t11', conversation_id='c11', created_at='2026-12-31T00:00:00+00:00', head_sha='1' * 40, options={}, owner='t', pid=1, platform='antigravity', repo=str(repo), status='queued', ticket_id='tk-11', turn_key='tk11', worktree_path=str(wt))
		(tdir / 'tk11.json').write_text(json.dumps({'issue_first_check': {'verified': True, 'violations': []}, 'tdd_check': {'verified': True, 'violations': []}}), encoding='utf-8')
		ok_m = {'head': '1' * 40, 'landed': True, 'removed': True, 'test_result': {'ok': True, 'total_tests': 1}, 'valid': True}
		cfg = {'cleanup_fn': None, 'git_exec_fn': None, 'health_fn': None, 'no_tests_reason': None, 'polyglot_test_fn': None, 'post_merge_fn': None, 'promote_snapshot': False, 'push': False, 'remove': True, 'run_tests': False, 'snapshot_store': None, 'tag': False, 'target_branch': 'main', 'workers': 1}
		with patch.object(LandTimeoutEscalationSpecification, 'run_guarded', side_effect=lambda *_a, **kw: kw['run_fn']()), patch.object(RepoGate, 'git', return_value=b''), patch.object(MainGeneratedManifestCleaner, 'clean_dirty_generated', return_value=[]), patch.object(DirtyMainChecker, 'find_blocking', return_value=[]), patch.object(WorktreeRebaseVerifier, 'verify', return_value=(None, 0, None, None)), patch.object(WorktreeMerger, 'merge', side_effect=lambda: dict(ok_m)), patch('Df.Harness.Git.WorktreeLander.ExecutionReceiptRepository.resolve_turns_dir', return_value=tdir), patch('Df.Harness.Git.WorktreeLander.ExecutionReceiptRepository.record', return_value={}), patch('Df.Harness.Gate.LandedRepoResolutionSpecification.LandedRepoResolutionSpecification.mirror_landing'):
			r_ok = WorktreeLander.land_single_under_lease(repo, tk, cfg)
			(tdir / 'tk11.json').write_text(json.dumps({'issue_first_check': {'verified': False, 'violations': ['missing parent']}, 'tdd_check': {'verified': False, 'violations': ['missing red']}}), encoding='utf-8')
			r_warn = WorktreeLander.land_single_under_lease(repo, tk, cfg)
		self.assertTrue(r_ok['turn_hygiene_preflight']['clean'] and r_ok['turn_hygiene_preflight']['worktree_cleaned'])
		self.assertTrue((not r_warn['turn_hygiene_preflight']['clean']) and (not r_warn['turn_hygiene_preflight']['issue_first_ok']) and (not r_warn['turn_hygiene_preflight']['tdd_ok']) and 2 == len(r_warn['turn_hygiene_preflight']['warnings']))
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :meth:`T208.t1()`
	# @used-by :meth:`T208.t11()`
	# @used-by :meth:`T208.t2()`
	# @used-by :meth:`T208.t3()`
	# @used-by :meth:`T208.t4()`
	# @used-by :meth:`T208.t5()`
	# @used-by :meth:`T208.t6()`
	# @used-by :meth:`T208.t7()`
	# @used-by :meth:`T208.t8()`
	# @used-by :meth:`T208.t9()`
	@classmethod
	def _make_harness_repo(cls, name: str) -> Path:
		repo = cls._TMP / name
		for rel in ('.git', 'platforms/antigravity', 'platforms/codex', 'rules', 'scripts'):
			(repo / rel).mkdir(parents=True, exist_ok=True)
		(repo / 'runtime.json').write_text('{}\n', encoding='utf-8')
		(repo / 'paths.json').write_text('{}\n', encoding='utf-8')
		(repo / 'scripts/harness.py').write_text('#!/usr/bin/env python3\n', encoding='utf-8')
		(repo / 'scripts/check_rules_and_server_gate.py').write_text('# hook\n', encoding='utf-8')
		return repo
