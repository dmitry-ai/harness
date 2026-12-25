# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-11-26 "Cache template Git repositories and in-process CLI helpers in slow test fixtures": https://github.com/dmitry-ai/harness/issues/355
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import hashlib
import json
import os
import struct
import sys
import tempfile
import unittest
import zlib
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
TESTS = WT_ROOT / 'tests'
for _p in (SCRIPTS, TESTS):
	if str(_p) not in sys.path:
		sys.path.insert(0, str(_p))
from agent_tools import configuration as _warm_cfg, operations as _warm_operations, path_cache, path_registry as _warm_path_registry, upwork_project as _warm_upwork_project
import check_markdown_slop as _warm_markdown_slop
import git_fixture_cache
# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
# @used-by :meth:`GitFixtureCacheTests.test_clone_template_committed_pair_caches_commit_and_push_and_isolates()`
# @used-by :meth:`GitFixtureCacheTests.test_fast_git_commit_and_worktree_build_valid_objects_and_index()`
def _read_loose_object(git_dir: Path, oid: str) -> tuple[str, bytes]:
	raw = zlib.decompress((git_dir / 'objects' / oid[:2] / oid[2:]).read_bytes())
	hdr, body = raw.split(b'\x00', 1)
	kind, size_s = hdr.decode('ascii').split(' ', 1)
	assert int(size_s) == len(body)
	return (kind, body)
class GitFixtureCacheTests(unittest.TestCase):
	# 2026-11-26 "Cache template Git repositories and in-process CLI helpers in slow test fixtures": https://github.com/dmitry-ai/harness/issues/355
	# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
	# @used-by :mod:`unittest`
	def test_clone_template_bare_repo_caches_init_and_supports_push(self) -> None:
		branch = 'bare-cache-test'
		with tempfile.TemporaryDirectory() as tmp:
			base = Path(tmp).resolve()
			bare_a = git_fixture_cache.clone_template_bare_repo(base / 'bare_a.git', initial_branch=branch)
			bare_b = git_fixture_cache.clone_template_bare_repo(base / 'bare_b.git', initial_branch=branch)
			self.assertFalse(hasattr(git_fixture_cache, 'subprocess'))
			self.assertEqual(f'ref: refs/heads/{branch}\n', (bare_a / 'HEAD').read_text(encoding='utf-8'))
			self.assertIn('bare = true', (bare_a / 'config').read_text(encoding='utf-8'))
			work = git_fixture_cache.clone_template_git_repo(base / 'work', initial_branch=branch, remote_url='https://github.com/acme/demo.git', push_url=bare_a.as_posix())
			oid = git_fixture_cache.fast_git_commit(work, {'hello.txt': 'hi\n'}, message='init', push_bare=bare_a)
			self.assertEqual(oid, (bare_a / f'refs/heads/{branch}').read_text(encoding='utf-8').strip())
			self.assertFalse((bare_b / f'refs/heads/{branch}').exists())
	# 2026-12-21 "Extend git_fixture_cache and migrate WT-5.1 slow test fixtures": https://github.com/dmitry-ai/harness/issues/804
	# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
	# @used-by :mod:`unittest`
	def test_clone_template_committed_pair_caches_commit_and_push_and_isolates(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			base = Path(tmp).resolve()
			files = {'dir/sub.txt': 'SUB = 1\n', 'sample.txt': 'VAL = 1\n'}
			w1, b1 = git_fixture_cache.clone_template_committed_pair(base / 'w1', base / 'b1.git', key='pair-iso-test', files=files, commit_message='seed')
			w2, b2 = git_fixture_cache.clone_template_committed_pair(base / 'w2', base / 'b2.git', key='pair-iso-test', files=files, commit_message='seed', remote_url='https://github.com/acme/demo.git', use_instead_of=True)
			self.assertEqual('VAL = 1\n', (w1 / 'sample.txt').read_text(encoding='utf-8'))
			cfg2 = (w2 / '.git/config').read_text(encoding='utf-8')
			self.assertIn('url = https://github.com/acme/demo.git', cfg2)
			self.assertIn(f'pushurl = {b2.as_posix()}', cfg2)
			self.assertIn(f'[url "{b2.as_posix()}"]\n\tinsteadOf = https://github.com/acme/demo.git', cfg2)
			oid1 = (b1 / 'refs/heads/main').read_text(encoding='utf-8').strip()
			kind, cbody = _read_loose_object(b1, oid1)
			self.assertEqual('commit', kind)
			self.assertIn(b'seed\n', cbody)
			oid_next = git_fixture_cache.fast_git_commit(w1, {'sample.txt': 'VAL = 2\n'}, message='second', push_bare=b1)
			self.assertEqual(oid_next, (b1 / 'refs/heads/main').read_text(encoding='utf-8').strip())
			self.assertEqual(oid1, (b2 / 'refs/heads/main').read_text(encoding='utf-8').strip())
	# 2026-11-26 "Cache template Git repositories and in-process CLI helpers in slow test fixtures": https://github.com/dmitry-ai/harness/issues/355
	# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
	# @used-by :mod:`unittest`
	def test_clone_template_git_repo_caches_init_and_isolates_clones(self) -> None:
		branch = 'work-cache-test'
		with tempfile.TemporaryDirectory() as tmp:
			base = Path(tmp).resolve()
			push_pos = (base / 'push.git').as_posix()
			out_a = git_fixture_cache.clone_template_git_repo(base / 'repo_a', initial_branch=branch)
			out_b = git_fixture_cache.clone_template_git_repo(base / 'repo_b', initial_branch=branch, remote_url='https://github.com/owner/demo.git', push_url=push_pos, instead_of='https://github.com/owner/demo.git')
			cfg_a = (out_a / '.git/config').read_text(encoding='utf-8')
			cfg_b = (out_b / '.git/config').read_text(encoding='utf-8')
			self.assertIn('email = test@example.com', cfg_a)
			self.assertIn('name = Test User', cfg_a)
			self.assertIn('url = https://github.com/owner/demo.git', cfg_b)
			self.assertIn(f'pushurl = {push_pos}', cfg_b)
			git_fixture_cache.fast_git_commit(out_a, {'only_a.txt': 'a\n'}, message='only a')
			self.assertFalse((out_b / 'only_a.txt').exists())
	# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
	# @used-by :mod:`unittest`
	def test_fake_clock_and_run_hook_inprocess_isolate_state(self) -> None:
		self.assertIsNotNone((_warm_cfg, _warm_markdown_slop, _warm_operations, _warm_path_registry, _warm_upwork_project))
		clk = git_fixture_cache.FakeClock(100.0)
		self.assertEqual(100.0, clk.time())
		clk.sleep(0.25)
		self.assertEqual(100.25, clk.monotonic())
		self.assertEqual([0.25], clk.sleeps)
		self.assertEqual(102.25, clk.advance(2.0))
		orig_cwd = os.getcwd()
		with tempfile.TemporaryDirectory() as tmp:
			sub = Path(tmp).resolve()
			res = git_fixture_cache.run_hook_inprocess('markdown_slop', {'tool_name': 'read_file', 'tool_input': {}}, cwd=sub, env={**os.environ, 'HARNESS_HOOK_INPROC_FLAG': '1'})
			self.assertEqual('allow', res.get('decision'))
			self.assertEqual(orig_cwd, os.getcwd())
			self.assertIsNone(os.environ.get('HARNESS_HOOK_INPROC_FLAG'))
			with self.assertRaisesRegex(ValueError, 'Unknown hook'):
				git_fixture_cache.run_hook_inprocess('no_such_hook', {})
	# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
	# @used-by :mod:`unittest`
	def test_fast_git_commit_and_worktree_build_valid_objects_and_index(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			base = Path(tmp).resolve()
			repo, bare = git_fixture_cache.clone_template_committed_pair(base / 'main_repo', base / 'origin.git', key='wt-fast-test', files={'a.txt': 'one\n', 'b/c.txt': 'two\n'}, commit_message='c1')
			idx_bytes = (repo / '.git/index').read_bytes()
			self.assertEqual(b'DIRC', idx_bytes[:4])
			self.assertEqual((2, 2), struct.unpack('>II', idx_bytes[4:12]))
			self.assertEqual(hashlib.sha1(idx_bytes[:-20]).digest(), idx_bytes[-20:])
			wt = git_fixture_cache.fast_git_worktree(repo, base / 'wt-feat', branch='task/feat')
			self.assertTrue((wt / '.git').is_file())
			self.assertEqual('two\n', (wt / 'b/c.txt').read_text(encoding='utf-8'))
			wt_oid = git_fixture_cache.fast_git_commit(wt, {'a.txt': None, 'd.txt': 'four\n'}, message='wt commit', push_bare=bare)
			self.assertFalse((wt / 'a.txt').exists())
			self.assertTrue((repo / 'a.txt').exists())
			kind, body = _read_loose_object(repo / '.git', wt_oid)
			self.assertEqual('commit', kind)
			self.assertIn(b'parent ', body)
			self.assertEqual(wt_oid, (bare / 'refs/heads/task/feat').read_text(encoding='utf-8').strip())
	# 2026-11-26 "Cache template Git repositories and in-process CLI helpers in slow test fixtures": https://github.com/dmitry-ai/harness/issues/355
	# @used-by :mod:`unittest`
	def test_run_harness_inprocess_executes_cli_isolates_env_cwd_and_clears_caches(self) -> None:
		orig_cwd = os.getcwd()
		orig_sentinel = os.environ.get('HARNESS_INPROC_TEST_SENTINEL')
		with tempfile.TemporaryDirectory() as tmp:
			sub_dir = Path(tmp).resolve() / 'workdir'
			sub_dir.mkdir()
			iso_env = {**os.environ, 'HARNESS_INPROC_TEST_SENTINEL': 'inside'}
			observed: dict[str, str | None] = {}
			orig_main = getattr(_warm_upwork_project, 'main')
			spy_fn = lambda argv=None: (observed.update({'cwd': os.getcwd(), 'sentinel': os.environ.get('HARNESS_INPROC_TEST_SENTINEL')}), orig_main(argv))[1]
			with patch('agent_tools.path_cache.clear_path_cache', wraps=path_cache.clear_path_cache) as clear_spy, patch('agent_tools.upwork_project.main', side_effect=spy_fn):
				proc = git_fixture_cache.run_harness_inprocess(['policy-instructions', '--platform', 'codex'], cwd=sub_dir, env=iso_env)
			self.assertEqual(0, proc.returncode, proc.stderr)
			self.assertEqual(['harness.py', 'policy-instructions', '--platform', 'codex'], proc.args)
			payload = json.loads(proc.stdout)
			self.assertIn('developer_instructions', payload)
			self.assertEqual(str(sub_dir), observed.get('cwd'))
			self.assertEqual('inside', observed.get('sentinel'))
			self.assertGreaterEqual(clear_spy.call_count, 2)
			self.assertEqual(orig_cwd, os.getcwd())
			self.assertEqual(orig_sentinel, os.environ.get('HARNESS_INPROC_TEST_SENTINEL'))
	# 2026-11-26 "Cache template Git repositories and in-process CLI helpers in slow test fixtures": https://github.com/dmitry-ai/harness/issues/355
	# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
	# @used-by :mod:`unittest`
	def test_run_harness_inprocess_restores_env_and_cwd_on_system_exit_and_exception(self) -> None:
		orig_cwd = os.getcwd()
		orig_sentinel = os.environ.get('HARNESS_INPROC_ERR_SENTINEL')
		with tempfile.TemporaryDirectory() as tmp:
			sub_dir = Path(tmp).resolve()
			iso_env = {**os.environ, 'HARNESS_INPROC_ERR_SENTINEL': 'temporary'}
			help_proc = git_fixture_cache.run_harness_inprocess(['paths', '--help'], cwd=sub_dir, env=iso_env)
			self.assertEqual(0, help_proc.returncode)
			self.assertIn('usage:', help_proc.stdout.lower())
			self.assertEqual(orig_cwd, os.getcwd())
			self.assertEqual(orig_sentinel, os.environ.get('HARNESS_INPROC_ERR_SENTINEL'))
			bad_proc = git_fixture_cache.run_harness_inprocess(['paths', '--no-such-flag'], cwd=sub_dir, env=iso_env)
			self.assertEqual(2, bad_proc.returncode)
			self.assertNotEqual('', bad_proc.stderr)
			self.assertEqual(orig_cwd, os.getcwd())
			self.assertEqual(orig_sentinel, os.environ.get('HARNESS_INPROC_ERR_SENTINEL'))
			with patch('agent_tools.path_cache.clear_path_cache', wraps=path_cache.clear_path_cache) as clear_spy:
				with patch('agent_tools.upwork_project.main', side_effect=RuntimeError('boom')):
					with self.assertRaisesRegex(RuntimeError, 'boom'):
						git_fixture_cache.run_harness_inprocess(['doctor'], cwd=sub_dir, env=iso_env)
			self.assertGreaterEqual(clear_spy.call_count, 2)
			self.assertEqual(orig_cwd, os.getcwd())
			self.assertEqual(orig_sentinel, os.environ.get('HARNESS_INPROC_ERR_SENTINEL'))
if '__main__' == __name__:
	unittest.main()
