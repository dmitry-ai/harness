# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Core.Git.SystemGitResolver import SystemGitResolver
# 2026-12-26 "Migrate remaining per-file git show callers to GitBatchBlobReader": https://github.com/dmitry-ai/harness/issues/961
from Df.Harness.Arch.PrePrepareStaticGate import PrePrepareStaticGate
from Df.Harness.Gate.PythonIntegrity import PythonIntegrity
# 2026-12-26 "Migrate remaining per-file git show callers to GitBatchBlobReader": https://github.com/dmitry-ai/harness/issues/961
from Df.Harness.Gate.RepoLinkGate import RepoLinkGate
from Df.Harness.Gate.RepoLinkResolver import RepoLinkResolver
from Df.Harness.Gate.XrefChecker import XrefChecker
from Df.Harness.Gate.XrefWorktreeGate import XrefWorktreeGate
from Df.Harness.Git.BatchWorktreeLander import BatchWorktreeLander
from Df.Harness.Git.WorktreeMerger import WorktreeMerger
from Df.Harness.Runtime.SnapshotPromoter import SnapshotPromoter
# 2026-12-26 "Migrate remaining per-file git show callers to GitBatchBlobReader": https://github.com/dmitry-ai/harness/issues/961
from Df.Harness.Tdd.CommentDiff import CommentDiff
from Df.Harness.Tdd.DiffContract import DiffContract
from Df.Harness.Tdd.DiffCoverage import DiffCoverage
from Df.Harness.Tdd.DiffExecutability import DiffExecutability
from Df.Harness.Tdd.Enforcement import Enforcement
# 2026-12-26 "Migrate remaining per-file git show callers to GitBatchBlobReader": https://github.com/dmitry-ai/harness/issues/961
from Df.Harness.Tdd.MechanicalExemption import MechanicalExemption
import os
import tempfile
import unittest
# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
class T6(unittest.TestCase):
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		oid = b'a' * 40
		specs = [f'HEAD:f{i}.py' for i in range(1000)] + ['HEAD:miss.py', 'HEAD:tree_dir', 'HEAD:bin.dat', 'HEAD:bad\ninj']
		frames = [oid + f' blob {len(f"x={i}\n")}\n'.encode() + f'x={i}\n'.encode() + b'\n' for i in range(1000)] + [b'HEAD:miss.py missing\n', oid + b' tree 3\nabc\n', oid + b' blob 4\na\x00bc\n']
		seen: list[list[str]] = []
		fake_run = lambda cmd, **_kw: (seen.append(list(cmd)) or SimpleNamespace(returncode=0, stdout=b''.join(frames)))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '.git').mkdir()
			with patch('subprocess.run', side_effect=fake_run):
				out_b = GitBatchBlobReader.read_batch_bytes(root, specs)
				out_t = GitBatchBlobReader.read_batch_text(root, specs, strict_utf8=True)
		self.assertEqual(2, len(seen))
		self.assertTrue({'--no-optional-locks', 'cat-file', '--batch'}.issubset(seen[0]))
		self.assertEqual((b'x=999\n', 'x=0\n'), (out_b['HEAD:f999.py'], out_t['HEAD:f0.py']))
		self.assertEqual((None, None, None, None), (out_b['HEAD:miss.py'], out_b['HEAD:tree_dir'], out_t['HEAD:bin.dat'], out_b['HEAD:bad\ninj']))
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		rels = [f'scripts/m{i}.py' for i in range(1000)]
		calls: list[int] = []
		fake_batch = lambda _r, specs, **_kw: (calls.append(len(specs)) or {s: f'v={s}\n' for s in specs})
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			gd = root / '.git'
			gd.mkdir()
			(gd / 'HEAD').write_text('b' * 40 + '\n', encoding='utf-8')
			(gd / 'index').write_bytes(b'DIRC0001')
			with patch.object(GitBatchBlobReader, 'read_batch_text', side_effect=fake_batch), patch('Df.Core.lib.git.df_git_read_text', side_effect=AssertionError('per-file git show called')):
				Enforcement.prewarm_staged(root, rels, use_index=True)
				self.assertEqual('v=HEAD:scripts/m0.py\n', Enforcement.git_head_text(root, 'scripts/m0.py'))
				self.assertEqual('v=HEAD:scripts/m999.py\n', Enforcement.git_head_text(root, 'scripts/m999.py'))
				self.assertEqual('v=:scripts/m500.py\n', Enforcement.git_index_text(root, 'scripts/m500.py'))
		self.assertEqual([2000], calls)
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		entries = [('M', f'scripts/m{i}.py', None) for i in range(500)] + [('D', f'tests/1\u201320/{i}.py', None) for i in range(1, 501)]
		b_calls: list[int] = []
		fake_b = lambda _r, specs: (b_calls.append(len(specs)) or {s: (b'# c\nx = 1\n' if s.startswith('HEAD:') else b'x = 1\n') for s in specs})
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			with patch.object(DiffExecutability, '_DiffExecutability__git_diff_entries', return_value=entries), patch.object(DiffExecutability, '_DiffExecutability__resolve_range_recipes', return_value=[]), patch.object(GitBatchBlobReader, 'read_batch_bytes', side_effect=fake_b):
				res = DiffExecutability.classify_git_range(root, 'main', 'HEAD')
			self.assertEqual([1500], b_calls)
			self.assertEqual(500, res['category_counts'].get('comment_only'))
			(root / 'scripts').mkdir()
			(root / 'scripts/a.py').write_text('def old():\n\treturn 1\ndef added():\n\treturn 2\n', encoding='utf-8')
			t_calls: list[int] = []
			fake_t = lambda _r, specs, **_kw: (t_calls.append(len(specs)) or {s: 'def old():\n\treturn 1\n' for s in specs})
			with patch.object(DiffCoverage, '_DiffCoverage__changed_py_files', return_value=['scripts/a.py']), patch.object(GitBatchBlobReader, 'read_batch_text', side_effect=fake_t):
				added = DiffCoverage.find_added_production_functions(root, base_ref='main')
			self.assertEqual([1], t_calls)
			self.assertEqual(['added'], [f['name'] for f in added['scripts/a.py']])
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'tests/1\u201320').mkdir(parents=True)
			(root / 'tests/1\u201320/1.py').write_text('import unittest\nclass T1(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertTrue(True)\n', encoding='utf-8')
			calls: list[int] = []
			fake_b = lambda _r, specs, **_kw: (calls.append(len(specs)) or {s: None for s in specs})
			with patch('Df.Harness.Gate.PythonIntegrity.df_git_read_text', return_value='tests/1\u201320/1.py\x00'), patch.object(GitBatchBlobReader, 'read_batch_text', side_effect=fake_b):
				self.assertEqual([], PythonIntegrity.verify_worktree(root, 'main'))
			self.assertEqual([1], calls)
			dinfo = {'classification': 'comment_only', 'executable_files': [], 'file_categories': {'scripts/a.py': 'comment_only'}, 'is_executable': False, 'non_executable_files': ['scripts/a.py']}
			merger = WorktreeMerger(root, root, 'task/x', 'main', push=False, remove=False, test_runs=0, test_res=None, post_merge_fn=None, plan={'diff_info': dinfo})
			prom = merger._WorktreeMerger__make_promoter('main')
			self.assertIsInstance(prom, SnapshotPromoter)
			with patch('Df.Harness.Runtime.SnapshotPromoter.dfh_export_git_archive', return_value='c' * 40), patch('Df.Harness.Runtime.SnapshotPromoter.dfh_validate_staged_release', return_value=(True, 'ok')), patch('agent_tools.tdd.diff_executability.classify_git_range', side_effect=AssertionError('redundant classify_git_range')), patch('agent_tools.tdd.diff_executability.should_run_snapshot_canary', return_value=(False, 'non_exec')) as m_can:
				prom._SnapshotPromoter__stage_and_check(root / 'stg', 'task/x')
			self.assertEqual(dinfo, m_can.call_args.kwargs['diff_info'])
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		GitBatchBlobReader.clear_cache()
		oid = b'd' * 40
		cmds: list[list[str]] = []
		resps = [SimpleNamespace(returncode=0, stdout=oid + b' blob 9\nabc'), SimpleNamespace(returncode=0, stdout=oid + b' blob 6\na\r\nb\r\n\n')]
		fake_run = lambda cmd, **_kw: (cmds.append(list(cmd)) or resps.pop(0))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '.git').mkdir()
			(root / '.git/HEAD').write_text('d' * 40 + '\n', encoding='utf-8')
			(root / '.git/index').write_bytes(b'DIRC' + b'0' * 20)
			with patch.object(SystemGitResolver, 'resolve', return_value='/custom/git'), patch('subprocess.run', side_effect=fake_run):
				GitBatchBlobReader.prewarm_staged(root, ['a.py'], use_index=False)
				self.assertEqual('a\nb\n', GitBatchBlobReader.read_cached_head(root, 'a.py'))
				self.assertEqual('a\nb\n', GitBatchBlobReader.read_cached_head(root, 'a.py'))
		self.assertEqual(2, len(cmds))
		self.assertEqual('/custom/git', cmds[0][0])
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		GitBatchBlobReader.clear_cache()
		oid = b'e' * 40
		seq = [oid + b' blob 3\nv1\n\n', oid + b' blob 3\ni1\n\n', oid + b' blob 3\ni2\n\n']
		fake_run = lambda _cmd, **_kw: SimpleNamespace(returncode=0, stdout=seq.pop(0))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			gd = root / '.git'
			gd.mkdir()
			(gd / 'HEAD').write_text('ref: refs/heads/main\n', encoding='utf-8')
			(gd / 'packed-refs').write_text('e' * 40 + ' refs/heads/main\n', encoding='utf-8')
			idx_f = gd / 'index'
			idx_f.write_bytes(b'DIRC' + b'1' * 20)
			st = idx_f.stat()
			with patch('subprocess.run', side_effect=fake_run):
				self.assertEqual(('v1\n', 'v1\n'), (GitBatchBlobReader.read_cached_head(root, 'p.py'), GitBatchBlobReader.read_cached_head(root, 'p.py')))
				self.assertEqual('i1\n', GitBatchBlobReader.read_cached_index(root, 'p.py'))
				idx_f.write_bytes(b'DIRC' + b'2' * 20)
				os.utime(idx_f, ns=(st.st_atime_ns, st.st_mtime_ns))
				self.assertEqual('i2\n', GitBatchBlobReader.read_cached_index(root, 'p.py'))
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			bom_f = root / 'bom.py'
			bom_f.write_bytes(b'\xef\xbb\xbfx = 1\n')
			lat_f = root / 'lat.py'
			lat_f.write_bytes(b'# -*- coding: latin-1 -*-\nx = "\xe9"\n')
			self.assertEqual(([], []), (PythonIntegrity.verify_file(bom_f), PythonIntegrity.verify_file(lat_f)))
			prom = SnapshotPromoter(root, base_ref='main', diff_info={})
			fb = {'classification': 'executable', 'is_executable': True}
			with patch('Df.Harness.Runtime.SnapshotPromoter.dfh_export_git_archive', return_value='f' * 40), patch('Df.Harness.Runtime.SnapshotPromoter.dfh_validate_staged_release', return_value=(True, 'ok')), patch('agent_tools.tdd.diff_executability.classify_git_range', return_value=fb) as m_cls, patch('agent_tools.tdd.diff_executability.should_run_snapshot_canary', return_value=(True, 'exec')):
				prom._SnapshotPromoter__stage_and_check(root / 'stg', 'task/x')
			m_cls.assert_called_once()
			with patch.object(GitBatchBlobReader, 'read_batch_text', return_value={'HEAD:a.py': 'x = 1\n', ':a.py': '# c\nx = 1\n'}) as m_bt:
				DiffContract.check_staged_mixed_commit_warning(root, ['a.py'], threshold=0)
			m_bt.assert_called_once()
	# 2026-12-26 "Migrate remaining per-file git show callers to GitBatchBlobReader": https://github.com/dmitry-ai/harness/issues/961
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		# @used-by :meth:`T6.t8()`
		def _no_show(_r, args):
			if args and 'show' == args[0]:
				raise AssertionError(f'per-file git show called: {args}')
			return 'abc123\x00msg' if args and '--format=%H%x00%B' in args else ('abc123' if args and 'log' == args[0] else None)
		rec = {'ignore_case': False, 'is_regex': False, 'pattern': 'OLD', 'replacement': 'NEW'}
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			with patch.object(MechanicalExemption, 'find_matching_recipes', return_value=[rec]), patch.object(CommentDiff, 'git_read_text', side_effect=_no_show), patch.object(GitBatchBlobReader, 'read_cached_index', return_value='x = NEW\n') as m_ci, patch.object(GitBatchBlobReader, 'read_cached_head', return_value='x = OLD\n') as m_ch:
				self.assertTrue(MechanicalExemption.is_git_file_exempt(root, 'a.py', use_index=True))
				self.assertEqual('mechanical_exempt', DiffExecutability.classify_git_path(root, 'a.py', use_index=True))
			self.assertEqual((2, 2), (m_ci.call_count, m_ch.call_count))
			with patch.object(MechanicalExemption, 'find_matching_recipes', return_value=[rec]), patch.object(CommentDiff, 'git_read_text', side_effect=_no_show), patch.object(GitBatchBlobReader, 'read_cached_head', return_value='x = NEW\n'), patch.object(GitBatchBlobReader, 'read_batch_text', return_value={'abc123^:a.py': 'x = OLD\n', 'abc123:a.py': 'x = NEW\n'}) as m_bt:
				self.assertTrue(MechanicalExemption.is_git_file_exempt(root, 'a.py', disk_text='x = NEW\n'))
				self.assertEqual('mechanical_exempt', DiffExecutability.classify_git_path(root, 'a.py', disk_text='x = NEW\n'))
			self.assertEqual(2, m_bt.call_count)
	# 2026-12-26 "Migrate remaining per-file git show callers to GitBatchBlobReader": https://github.com/dmitry-ai/harness/issues/961
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'scripts').mkdir()
			(root / 'scripts/a.py').write_text('def a():\n\treturn 1\n', encoding='utf-8')
			(root / 'scripts/b.py').write_text('def b():\n\treturn 2\n', encoding='utf-8')
			lander = BatchWorktreeLander([root, root], {'git_exec_fn': lambda *_a: None})
			entries = [('M', 'scripts/a.py', None), ('M', 'scripts/b.py', None)]
			bmap = {'m:scripts/a.py': 'def a():\n\treturn 1\n', 'br:scripts/a.py': '# @used-by :func:`x()`\ndef a():\n\treturn 1\n', 'm:scripts/b.py': 'def b():\n\treturn 1\n', 'br:scripts/b.py': 'def b():\n\treturn 2\n'}
			with patch.object(BatchWorktreeLander, '_BatchWorktreeLander__diff_entries', return_value=entries), patch.object(CommentDiff, 'git_read_text', side_effect=AssertionError('git show')), patch.object(GitBatchBlobReader, 'read_batch_text', return_value=bmap) as m_bl:
				sem, xref = lander._BatchWorktreeLander__classify_files(root, 'm', 'br')
			self.assertEqual(({'scripts/b.py'}, {'scripts/a.py'}, 1), (sem, xref, m_bl.call_count))
			with patch.object(XrefWorktreeGate, '_XrefWorktreeGate__git_changed_paths', return_value=['scripts/a.py', 'scripts/b.py']), patch.object(XrefChecker, 'is_governed_repo', return_value=True), patch.object(XrefChecker, 'is_repo_lang_synced', return_value=False), patch.object(XrefChecker, 'verify_legacy_changed_files', side_effect=lambda _w, _l, fs, _c, g: [g(_w, p) or '' for p in fs]), patch('Df.Harness.Gate.XrefWorktreeGate.df_git_read_text', side_effect=AssertionError('git show')), patch.object(GitBatchBlobReader, 'read_batch_text', return_value={'main:scripts/a.py': 'oa', 'main:scripts/b.py': 'ob'}) as m_xr:
				out = XrefWorktreeGate(root, 'main').verify()
			self.assertEqual((['oa', 'ob'], 1), (out, m_xr.call_count))
	# 2026-12-26 "Migrate remaining per-file git show callers to GitBatchBlobReader": https://github.com/dmitry-ai/harness/issues/961
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '.git').mkdir()
			(root / 'scripts').mkdir()
			(root / 'scripts/a.py').write_text('# @used-by :func:`x()`\nx = 1\n', encoding='utf-8')
			(root / 'scripts/b.py').write_text('x = 2\n', encoding='utf-8')
			with patch.object(RepoLinkGate, 'check_file', return_value=[]), patch.object(GitBatchBlobReader, 'read_batch_text', return_value={':a.md': '# A', ':b.md': '# B'}) as m_rl:
				self.assertEqual([], RepoLinkGate().verify_staged(root, ['a.md', 'b.md'], use_index=True))
			self.assertEqual(1, m_rl.call_count)
			with patch.object(GitBatchBlobReader, 'read_batch_text', return_value={'t1:p.py': 'ok'}) as m_rr:
				self.assertEqual('ok', RepoLinkResolver._RepoLinkResolver__load_blob_text(root, 't1', 'p.py'))
			self.assertEqual(1, m_rr.call_count)
			with patch.object(PrePrepareStaticGate, '_PrePrepareStaticGate__collect_git_candidates', return_value=(['scripts/a.py', 'scripts/b.py'], 'main')), patch.object(GitBatchBlobReader, 'read_batch_text', return_value={'main:scripts/a.py': 'x = 1\n', 'main:scripts/b.py': 'x = 1\n'}) as m_pp, patch('Df.Harness.Xref.Python.Syncer.Syncer.check_repo', return_value={'issues': ['drift'], 'valid': False}):
				dirty = PrePrepareStaticGate.dirty_production_files(root)
				errs = PrePrepareStaticGate.check_code_diff_files(root, ['scripts/b.py'], strict=True)
			self.assertEqual((['scripts/b.py'], 2), (dirty, m_pp.call_count))
			self.assertTrue(any(('UNDECLARED_XREF_COMMENT_DRIFT' in e for e in errs)))