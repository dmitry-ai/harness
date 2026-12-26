# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Harness.Gate.CodeSizeChecker import CodeSizeChecker
from Df.Harness.Gate.CodeSizePreToolGate import CodeSizePreToolGate
from Df.Harness.Gate.CodeSizeStagedGate import CodeSizeStagedGate
from Df.Harness.Gate.CodeStylePreToolGate import CodeStylePreToolGate
from Df.Harness.Gate.IssueCommentPreToolGate import IssueCommentPreToolGate
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Gate.XrefChecker import XrefChecker
from Df.Harness.Gate.XrefPreToolGate import XrefPreToolGate
from Df.Harness.Gate.XrefStagedGate import XrefStagedGate
from Df.Harness.Gate.XrefWorktreeGate import XrefWorktreeGate
from Df.Harness.Tdd.Enforcement import Enforcement
from agent_tools.code_size_gate import analyze_python_source, check_python_size_violations
from agent_tools.xref import run_xref_sync
from git_fixture_cache import clone_template_git_repo, fast_git_commit, fast_git_worktree
import tempfile
import unittest
# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
class T21(unittest.TestCase):
	_A_SYNCED = '# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# @used-by :func:`b.run()`\ndef helper() -> int:\n\treturn 1\n'
	_A_UNUSED = '# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# @used-by unused\ndef helper() -> int:\n\treturn 1\n'
	_B_CALLS = '# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nfrom a import helper\n# @used-by unused\ndef run() -> int:\n\treturn helper()\n'
	_B_DROPPED = '# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# @used-by unused\ndef run() -> int:\n\treturn 2\n'
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :meth:`T21.t1()`
	# @used-by :meth:`T21.t2()`
	# @used-by :meth:`T21.t3()`
	# @used-by :meth:`T21.t9()`
	@staticmethod
	def _make_func(name: str, body_lines: int) -> str:
		lines = [f'def {name}(x):', *(f'\tx = x + {i}' for i in range(max(1, body_lines - 1))), '\treturn x']
		return '\n'.join(lines) + '\n'
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :meth:`T21.t6()`
	# @used-by :meth:`T21.t8()`
	@classmethod
	def _seed_ab_repo(cls, dest: Path, extra: dict[str, str] | None=None) -> Path:
		repo = clone_template_git_repo(dest)
		fast_git_commit(repo, {'scripts/a.py': cls._A_SYNCED, 'scripts/b.py': cls._B_CALLS, **(extra or {})}, message='seed')
		return repo
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		table = '\n'.join((f"\t'k{i}': {i}," for i in range(40)))
		src = '# note\n' * 20 + '"""Doc\n' + 'line\n' * 20 + '"""\nTABLE = {\n' + table + '\n}\ndef helper(x):\n\t"""Fdoc\n\tline\n\t"""\n\treturn TABLE.get(x, 0)\n'
		m = analyze_python_source(src)
		self.assertLessEqual(m['file_sloc'], 15)
		self.assertLessEqual(m['functions']['helper']['sloc'], 5)
		self.assertEqual([], CodeSizeChecker('scripts/mod.py', src).check())
		base_ov = 'class Base:\n\tdef run(self):\n\t\treturn 1\nclass Sub(Base):\n\tdef run(self):\n\t\treturn 2\n'
		with_ov = 'from typing import override\nclass Base:\n\tdef run(self):\n\t\treturn 1\nclass Sub(Base):\n\t# @see :meth:`Base.run()`\n\t@override\n\tdef run(self):\n\t\treturn 2\n'
		bm, om = (analyze_python_source(base_ov), analyze_python_source(with_ov))
		self.assertEqual((bm['file_sloc'], bm['functions']['Sub.run']['sloc']), (om['file_sloc'], om['functions']['Sub.run']['sloc']))
		big = ''.join((T21._make_func(f'fn_{i}', 10) for i in range(32)))
		self.assertEqual([], check_python_size_violations(Path('scripts/leg.py'), 'from typing import override\n' + big + with_ov.removeprefix('from typing import override\n'), baseline_source=big + base_ov))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		base_fn = T21._make_func('legacy_fn', 30)
		self.assertEqual([], CodeSizeChecker('scripts/old.py', base_fn + '# note\n', baseline_source=base_fn).check())
		self.assertEqual([], CodeSizeChecker('scripts/old.py', T21._make_func('legacy_fn', 28), baseline_source=base_fn).check())
		self.assertTrue(any(('ratchet' in e.lower() for e in CodeSizeChecker('scripts/old.py', T21._make_func('legacy_fn', 31), baseline_source=base_fn).check())))
		big_fn = T21._make_func('oversized', 22)
		self.assertTrue(any(('oversized' in e for e in CodeSizeChecker('scripts/m.py', big_fn).check())))
		self.assertTrue(any(('oversized' in e for e in CodeSizeChecker('tests/1\u201320/9.py', big_fn).check())))
		self.assertEqual([], CodeSizeChecker('scripts/ok.py', "def ok():\n\treturn 'a; b; c'\n").check())
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		big_fn, tiny_fn = (T21._make_func('giant', 25), T21._make_func('tiny', 5))
		with tempfile.TemporaryDirectory() as td:
			repo = clone_template_git_repo(Path(td).resolve() / 'r')
			tgt = repo / 'scripts/bad.py'
			tgt.parent.mkdir(parents=True, exist_ok=True)
			with patch.object(Enforcement, 'git_head_text', return_value=None):
				self.assertIn('giant', str(CodeSizePreToolGate().check('write_file', {'Path': str(tgt), 'Content': big_fn}, {'cwd': str(repo)}) or ''))
				self.assertIsNone(CodeSizePreToolGate().check('write_file', {'Path': str(tgt), 'Content': tiny_fn}, {'cwd': str(repo)}))
				tgt.write_text(big_fn, encoding='utf-8')
				self.assertTrue(any(('SLOC' in m for m in CodeSizeStagedGate(repo, ['scripts/bad.py'], use_index=False).verify())))
				with patch.object(Enforcement, 'git_index_text', return_value=tiny_fn):
					self.assertEqual([], CodeSizeStagedGate(repo, ['scripts/bad.py'], use_index=True).verify())
			with patch.object(Enforcement, 'git_head_text', return_value=big_fn):
				self.assertIsNone(CodeSizePreToolGate().check('edit_file', {'Path': str(tgt), 'Target': 'x = x + 0', 'Replacement': 'x = x + 1'}, {'cwd': str(repo)}))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		self.assertIn('xref', PreToolRegistry.BUILTIN_TOOLS_MANIFEST)
		self.assertEqual(127, XrefPreToolGate.PRIORITY)
		self.assertGreater(XrefPreToolGate.PRIORITY, IssueCommentPreToolGate.PRIORITY)
		self.assertGreater(IssueCommentPreToolGate.PRIORITY, CodeStylePreToolGate.PRIORITY)
		self.assertEqual([], XrefChecker('README.md', '# doc\n').check())
		bad_cases = (
			('scripts/no_tag.py', 'def missing_tag() -> int:\n\treturn 1\n'),
			('scripts/ov.py', 'from typing import override\nclass Sub:\n\t# @used-by unused\n\t@override\n\tdef run(self) -> int:\n\t\treturn 1\n'),
			('scripts/self_ref.py', 'class Box:\n\t# @used-by :meth:`self.run()`\n\tdef helper(self) -> int:\n\t\treturn 1\n'),
			('scripts/bare.py', '# @used-by caller_fn\ndef target() -> int:\n\treturn 1\n'),
			('app/no_tag.js', 'function compute(x) {\n\treturn x + 1;\n}\n'),
			('src/NoTag.java', 'public class NoTag {\n\tpublic int run() {\n\t\treturn 1;\n\t}\n}\n'),
			('src/BareTag.java', 'public class BareTag {\n\t/**\n\t * @used-by unused\n\t */\n\tpublic int run() {\n\t\treturn 1;\n\t}\n}\n'),
		)
		gate = XrefPreToolGate()
		with tempfile.TemporaryDirectory() as td:
			repo = clone_template_git_repo(Path(td).resolve() / 'r')
			self.assertFalse(XrefChecker.is_governed_repo(repo))
			fast_git_commit(repo, {'scripts/anchor.py': '# @used-by unused\ndef anchor() -> int:\n\treturn 0\n'})
			self.assertTrue(XrefChecker.is_governed_repo(repo))
			with patch.object(Enforcement, 'git_head_text', return_value=None):
				for rel, src in bad_cases:
					self.assertIn('XREF-GATE', str(gate.check('write_file', {'Path': str(repo / rel), 'Content': src}, {'cwd': str(repo)}) or ''), rel)
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		ok_cases = (
			('scripts/ok.py', '# @used-by unused\ndef ok() -> int:\n\treturn 1\n'),
			('app/ok.js', '/**\n * @used-by unused\n */\nfunction ok() {\n\treturn 1;\n}\n'),
			('src/Ok.java', 'public class Ok {\n\t/**\n\t * - @used-by unused\n\t */\n\tpublic int ok() {\n\t\treturn 1;\n\t}\n}\n'),
		)
		gate = XrefPreToolGate()
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			repo = clone_template_git_repo(root / 'r')
			fast_git_commit(repo, {'scripts/anchor.py': '# @used-by unused\ndef anchor() -> int:\n\treturn 0\n', 'scripts/legacy.py': 'def old_fn() -> int:\n\treturn 1\n'})
			with patch.object(Enforcement, 'git_head_text', side_effect=lambda r, rel: (r / rel).read_text(encoding='utf-8') if (r / rel).is_file() else None):
				for rel, src in ok_cases:
					self.assertIsNone(gate.check('write_file', {'Path': str(repo / rel), 'Content': src}, {'cwd': str(repo)}), rel)
				leg = repo / 'scripts/legacy.py'
				self.assertIsNone(gate.check('edit_file', {'Path': str(leg), 'Target': 'return 1', 'Replacement': 'return 2'}, {'cwd': str(repo)}))
				self.assertIn('XREF-GATE', str(gate.check('edit_file', {'Path': str(leg), 'Target': 'return 1\n', 'Replacement': 'return 1\ndef brand_new() -> int:\n\treturn 3\n'}, {'cwd': str(repo)}) or ''))
				self.assertIn('XREF-GATE', str(gate.check('write_file', {'Path': str(leg), 'Content': '# @used-by :meth:`self.x()`\ndef old_fn() -> int:\n\treturn 1\n'}, {'cwd': str(repo)}) or ''))
			self.assertIsNone(gate.check('write_file', {'Path': str(root / 'solo.py'), 'Content': 'def x():\n\treturn 1\n'}, {}))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = T21._seed_ab_repo(Path(td).resolve() / 'py')
			(repo / 'scripts/b.py').write_text(T21._B_DROPPED, encoding='utf-8')
			self.assertTrue(any(('XREF-GATE' in e for e in XrefStagedGate(repo, ['scripts/b.py'], use_index=False).verify())))
			run_xref_sync(repo, lang='python')
			(repo / 'scripts/a.py').write_text(T21._A_UNUSED, encoding='utf-8')
			self.assertEqual([], XrefStagedGate(repo, ['scripts/a.py', 'scripts/b.py'], use_index=False).verify())
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		good_js = '/**\n * @used-by unused\n */\nfunction a() {\n\treturn 1;\n}\n'
		good_java = 'public class A {\n\t/**\n\t * - @used-by unused\n\t */\n\tpublic int a() {\n\t\treturn 1;\n\t}\n}\n'
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			jj = clone_template_git_repo(root / 'jj')
			fast_git_commit(jj, {'app/a.js': good_js, 'src/A.java': good_java})
			with patch.object(Enforcement, 'git_index_text', side_effect=lambda _r, rel: 'function a() {\n\treturn 2;\n}\n' if 'app/a.js' == rel else 'public class A {\n\tpublic int a() {\n\t\treturn 2;\n\t}\n}\n'):
				viols = XrefStagedGate(jj, ['app/a.js', 'src/A.java'], use_index=True, strict=True).verify()
			self.assertTrue(any(('app/a.js' in v for v in viols)) and any(('src/A.java' in v for v in viols)), viols)
			self.assertEqual([], XrefStagedGate(jj, ['app/a.js', 'src/A.java'], use_index=False, strict=True).verify())
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			extras = {f'scripts/m{i}.py': f'# @used-by unused\ndef f{i}() -> int:\n\treturn {i}\n' for i in range(2)}
			repo = T21._seed_ab_repo(root / 'repo', extra=extras)
			wt = fast_git_worktree(repo, root / 'wt', branch='task/xref')
			(wt / 'scripts/b.py').write_text(T21._B_DROPPED, encoding='utf-8')
			changed = '\n'.join(['scripts/b.py', *sorted(extras)]) + '\n'
			with patch('Df.Harness.Gate.XrefWorktreeGate.df_git_read_text', return_value=changed):
				self.assertTrue(any(('XREF-GATE' in e for e in XrefWorktreeGate(wt, 'main').verify())))
				run_xref_sync(wt, lang='python')
				(wt / 'scripts/a.py').write_text(T21._A_UNUSED, encoding='utf-8')
				self.assertEqual([], XrefWorktreeGate(wt, 'main').verify())
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		huge = ''.join((T21._make_func(f'fn_{i}', 10) for i in range(31)))
		self.assertTrue(any(('300' in e for e in CodeSizeChecker('scripts/big.py', huge).check())))
		self.assertEqual([], CodeSizeChecker('tests/1\u201320/9.py', huge, baseline_source=huge).check())
		self.assertTrue(any(('ratchet' in e.lower() for e in CodeSizeChecker('tests/1\u201320/9.py', huge + T21._make_func('extra', 5), baseline_source=huge).check())))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			leg = clone_template_git_repo(root / 'leg')
			fast_git_commit(leg, {'scripts/an.py': '# @used-by unused\ndef an():\n\treturn 1\n', 'scripts/u1.py': 'def u1():\n\treturn 1\n', 'scripts/u2.py': 'def u2():\n\treturn 2\n'})
			wt2 = fast_git_worktree(leg, root / 'wt2', branch='task/leg')
			(wt2 / 'scripts/u1.py').write_text('def u1():\n\treturn 3\n', encoding='utf-8')
			with patch('Df.Harness.Gate.XrefWorktreeGate.df_git_read_text', return_value='scripts/u1.py\n'), patch.object(GitBatchBlobReader, 'read_batch_text', return_value={'main:scripts/u1.py': 'def u1():\n\treturn 1\n'}):
				self.assertEqual([], XrefWorktreeGate(wt2, 'main').verify())
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			leg = clone_template_git_repo(Path(td).resolve() / 'leg')
			fast_git_commit(leg, {'scripts/an.py': '# @used-by unused\ndef an():\n\treturn 1\n', 'scripts/o1.py': 'def o1():\n\treturn 1\n', 'scripts/o2.py': 'def o2():\n\treturn 2\n'})
			with patch.object(Enforcement, 'git_head_text', return_value='def o1():\n\treturn 1\n'):
				(leg / 'scripts/o1.py').write_text('def o1():\n\treturn 9\n', encoding='utf-8')
				self.assertEqual([], XrefStagedGate(leg, ['scripts/o1.py'], use_index=False).verify())
				(leg / 'scripts/o1.py').write_text('def o1():\n\treturn 9\ndef added_bad():\n\treturn 0\n', encoding='utf-8')
				self.assertTrue(XrefStagedGate(leg, ['scripts/o1.py'], use_index=False).verify())