# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
from Df.Harness.Aspect.Checks.StagedAstGuardsCheck import StagedAstGuardsCheck
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Gate.CodeSizeChecker import CodeSizeChecker
from Df.Harness.Gate.CodeSizePreToolGate import CodeSizePreToolGate
from Df.Harness.Gate.CodeSizeStagedGate import CodeSizeStagedGate
from Df.Harness.Gate.CodeStylePreToolGate import CodeStylePreToolGate
from Df.Harness.Gate.CommandRegexBanPreToolGate import CommandRegexBanPreToolGate
from Df.Harness.Gate.InlinePythonBlobSpecification import InlinePythonBlobSpecification
from Df.Harness.Gate.IssueCommentPreToolGate import IssueCommentPreToolGate
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Gate.PythonIntegrity import PythonIntegrity
from Df.Harness.Gate.XrefChecker import XrefChecker
from Df.Harness.Gate.XrefPreToolGate import XrefPreToolGate
from Df.Harness.Gate.XrefStagedGate import XrefStagedGate
from Df.Harness.Gate.XrefWorktreeGate import XrefWorktreeGate
from Df.Harness.Tdd.Enforcement import Enforcement
from agent_tools.code_size_gate import analyze_python_source, check_python_size_violations
from agent_tools.xref import run_xref_sync
from git_fixture_cache import clone_template_git_repo, fast_git_commit, fast_git_worktree
# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
# https://github.com/dmitry-ai/harness/issues/1294
import atexit
import importlib
import shutil
import tempfile
import unittest
# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
class T21(unittest.TestCase):
	_A_SYNCED = '# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# @used-by :func:`b.run()`\ndef helper() -> int:\n\treturn 1\n'
	_A_UNUSED = '# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# @used-by unused\ndef helper() -> int:\n\treturn 1\n'
	_B_CALLS = '# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nfrom a import helper\n# @used-by unused\ndef run() -> int:\n\treturn helper()\n'
	_B_DROPPED = '# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# @used-by unused\ndef run() -> int:\n\treturn 2\n'
	# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
	# https://github.com/dmitry-ai/harness/issues/1294
	_HUGE = ''.join((f'x_{i} = {i}\n' for i in range(301)))
	_ROOT = Path(tempfile.mkdtemp(prefix='t21_')).resolve()
	_ROOT_CLEAN = atexit.register(shutil.rmtree, _ROOT, True)
	_WARM = (clone_template_git_repo(_ROOT / '_warm'), tuple((importlib.import_module(m) for m in ('Df.Harness.Aspect.TurnAspectPolicy', 'Df.Harness.Gate.CodeSizeAnalyzer', 'Df.Harness.Gate.EmergencyOverrideStore', 'Df.Harness.Gate.FreestyleOverrideStore', 'Df.Harness.Policy.ActivePolicyProjection'))))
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
		# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
		# https://github.com/dmitry-ai/harness/issues/1294
		repo = clone_template_git_repo(T21._dir('t3') / 'r')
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
		# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
		# https://github.com/dmitry-ai/harness/issues/1294
		repo = clone_template_git_repo(T21._dir('t4') / 'r')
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
		# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
		# https://github.com/dmitry-ai/harness/issues/1294
		root = T21._dir('t5')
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
		# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
		# https://github.com/dmitry-ai/harness/issues/1294
		repo = T21._seed_ab_repo(T21._dir('t6') / 'py')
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
		# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
		# https://github.com/dmitry-ai/harness/issues/1294
		jj = clone_template_git_repo(T21._dir('t7') / 'jj')
		fast_git_commit(jj, {'app/a.js': good_js, 'src/A.java': good_java})
		with patch.object(Enforcement, 'git_index_text', side_effect=lambda _r, rel: 'function a() {\n\treturn 2;\n}\n' if 'app/a.js' == rel else 'public class A {\n\tpublic int a() {\n\t\treturn 2;\n\t}\n}\n'):
			viols = XrefStagedGate(jj, ['app/a.js', 'src/A.java'], use_index=True, strict=True).verify()
		self.assertTrue(any(('app/a.js' in v for v in viols)) and any(('src/A.java' in v for v in viols)), viols)
		self.assertEqual([], XrefStagedGate(jj, ['app/a.js', 'src/A.java'], use_index=False, strict=True).verify())
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
		# https://github.com/dmitry-ai/harness/issues/1294
		root = T21._dir('t8')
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
		# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
		# https://github.com/dmitry-ai/harness/issues/1294
		huge = T21._HUGE
		self.assertTrue(any(('300' in e for e in CodeSizeChecker('scripts/big.py', huge).check())))
		self.assertEqual([], CodeSizeChecker('tests/1\u201320/9.py', huge, baseline_source=huge).check())
		self.assertTrue(any(('ratchet' in e.lower() for e in CodeSizeChecker('tests/1\u201320/9.py', huge + T21._make_func('extra', 5), baseline_source=huge).check())))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
		# https://github.com/dmitry-ai/harness/issues/1294
		root = T21._dir('t10')
		leg = clone_template_git_repo(root / 'leg')
		fast_git_commit(leg, {'scripts/an.py': '# @used-by unused\ndef an():\n\treturn 1\n', 'scripts/u1.py': 'def u1():\n\treturn 1\n', 'scripts/u2.py': 'def u2():\n\treturn 2\n'})
		wt2 = fast_git_worktree(leg, root / 'wt2', branch='task/leg')
		(wt2 / 'scripts/u1.py').write_text('def u1():\n\treturn 3\n', encoding='utf-8')
		with patch('Df.Harness.Gate.XrefWorktreeGate.df_git_read_text', return_value='scripts/u1.py\n'), patch.object(GitBatchBlobReader, 'read_batch_text', return_value={'main:scripts/u1.py': 'def u1():\n\treturn 1\n'}):
			self.assertEqual([], XrefWorktreeGate(wt2, 'main').verify())
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
		# https://github.com/dmitry-ai/harness/issues/1294
		leg = clone_template_git_repo(T21._dir('t11') / 'leg')
		fast_git_commit(leg, {'scripts/an.py': '# @used-by unused\ndef an():\n\treturn 1\n', 'scripts/o1.py': 'def o1():\n\treturn 1\n', 'scripts/o2.py': 'def o2():\n\treturn 2\n'})
		with patch.object(Enforcement, 'git_head_text', return_value='def o1():\n\treturn 1\n'):
			(leg / 'scripts/o1.py').write_text('def o1():\n\treturn 9\n', encoding='utf-8')
			self.assertEqual([], XrefStagedGate(leg, ['scripts/o1.py'], use_index=False).verify())
			(leg / 'scripts/o1.py').write_text('def o1():\n\treturn 9\ndef added_bad():\n\treturn 0\n', encoding='utf-8')
			self.assertTrue(XrefStagedGate(leg, ['scripts/o1.py'], use_index=False).verify())
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
		# https://github.com/dmitry-ai/harness/issues/1294
		fp = T21._dir('t12') / 'm.py'
		fp.write_text('a = 1\nb = 2\na = 1\n', encoding='utf-8')
		_, ok_txt, _, _ = Enforcement.compute_edited_content('edit_file', {'Edits': [{'Replacement': 'a = 9', 'Target': 'a = 1'}, {'Replacement': 'b = 8', 'Target': 'b = 2'}], 'Path': str(fp)}, fp)
		self.assertEqual('a = 9\nb = 8\na = 9\n', ok_txt)
		_, fb_txt, _, _ = Enforcement.compute_edited_content('edit_file', {'Edits': [], 'Path': str(fp), 'Replacement': 'b = 7', 'Target': 'b = 2'}, fp)
		self.assertEqual('a = 1\nb = 7\na = 1\n', fb_txt)
		for bad_edits in ([], [{'Replacement': 'x', 'Target': ''}], [{'Replacement': 'x', 'Target': 'missing'}], [{'Replacement': 'X', 'Target': 'a = 1\nb'}, {'Replacement': 'Y', 'Target': 'b = 2'}]):
			self.assertIsNone(Enforcement.compute_edited_content('edit_file', {'Edits': bad_edits, 'Path': str(fp)}, fp)[1])
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		big_fn, legacy_undef, rename_src = (T21._make_func('giant', 25), 'def f():\n\treturn OLD_UNDEF\n', 'def old_fn():\n\treturn 1\ndef caller():\n\treturn old_fn()\n')
		# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
		# https://github.com/dmitry-ai/harness/issues/1294
		repo = T21._dir('t13')
		(repo / '.git').mkdir(exist_ok=True)
		fp, gate = (repo / 'scripts/mod.py', CodeSizePreToolGate())
		fp.parent.mkdir(parents=True, exist_ok=True)
		fp.write_text(big_fn, encoding='utf-8')
		with patch.object(Enforcement, 'git_head_text', return_value=big_fn):
			self.assertIn('ratchet', str(gate.check('edit_file', {'Path': str(fp), 'Replacement': 'x = x + 0\n\tx = x + 99', 'Target': 'x = x + 0'}, {'cwd': str(repo)}) or '').lower())
		fp.write_text(legacy_undef, encoding='utf-8')
		with patch.object(Enforcement, 'git_head_text', return_value=legacy_undef):
			self.assertIsNone(gate.check('edit_file', {'Path': str(fp), 'Replacement': 'return OLD_UNDEF + 0', 'Target': 'return OLD_UNDEF'}, {'cwd': str(repo)}))
			self.assertIn('NEW_UNDEF', str(gate.check('edit_file', {'Path': str(fp), 'Replacement': 'return NEW_UNDEF', 'Target': 'return OLD_UNDEF'}, {'cwd': str(repo)}) or ''))
		fp.write_text(rename_src, encoding='utf-8')
		with patch.object(Enforcement, 'git_head_text', return_value=rename_src):
			self.assertIsNone(gate.check('edit_file', {'Path': str(fp), 'Replacement': 'def new_fn():', 'Target': 'def old_fn():'}, {'cwd': str(repo)}))
			self.assertIn('old_fn', str(gate.check('edit_file', {'Edits': [{'Replacement': 'def new_fn():', 'Target': 'def old_fn():'}], 'Path': str(fp)}, {'cwd': str(repo)}) or ''))
		self.assertEqual([], PythonIntegrity.check('scripts/x.py', 'def c():\n\treturn old_fn()\n', prior_source='def old_fn():\n\treturn 1\n'))
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		rel = 'scripts/Df/Harness/Runtime/Demo.py'
		self.assertTrue(InlinePythonBlobSpecification.is_target(rel))
		self.assertFalse(InlinePythonBlobSpecification.is_target('tests/21\u201340/21.py'))
		self.assertFalse(InlinePythonBlobSpecification.is_target('scripts/Df/Harness/Gate/InlinePythonBlobSpecification.py'))
		bad = ("import subprocess, sys\nsubprocess.run([sys.executable, '-I', '-c', 'import sys\\nprint(1)\\n'])\n", "import subprocess\nsubprocess.run(['python3', '-c', 'import os; print(os.getcwd())'])\n", "import subprocess, sys\nCODE = 'print(1)'\nsubprocess.run([sys.executable, '-c', CODE])\n", "def run(s):\n\texec(s)\n")
		for src in bad:
			self.assertTrue(InlinePythonBlobSpecification.evaluate_source(src, rel_path=rel), src)
		good = ("import subprocess\nsubprocess.run([shell, '-e', '-o', 'pipefail', '-c', cmd])\n", "import subprocess\nsubprocess.run(['git', '-c', 'core.quotepath=false', 'status'])\n", "import subprocess, sys\nsubprocess.run([sys.executable, '-I', 'runner.py'])\n")
		for src in good:
			self.assertEqual([], InlinePythonBlobSpecification.evaluate_source(src, rel_path=rel), src)
		self.assertEqual([], InlinePythonBlobSpecification.evaluate_source(bad[0] + 'X = 1\n', rel_path=rel, baseline_source=bad[0]))
		self.assertTrue(InlinePythonBlobSpecification.evaluate_source(bad[0] + bad[3], rel_path=rel, baseline_source=bad[0]))
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		rel = 'scripts/Df/Harness/Runtime/Demo.py'
		bad = "import subprocess, sys\nsubprocess.run([sys.executable, '-I', '-c', 'import sys\\nprint(1)\\n'])\n"
		clean = 'X = 1\n'
		# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
		# https://github.com/dmitry-ai/harness/issues/1294
		repo = T21._dir('t15')
		(repo / '.git').mkdir(exist_ok=True)
		fp = repo / rel
		fp.parent.mkdir(parents=True, exist_ok=True)
		fp.write_text(clean, encoding='utf-8')
		gate = CommandRegexBanPreToolGate()
		with patch.object(Enforcement, 'git_head_text', return_value=clean):
			self.assertIn('InlinePythonBlobSpecification', str(gate.check('edit_file', {'Edits': [{'Replacement': bad, 'Target': clean}], 'Path': str(fp)}, {'cwd': str(repo)}) or ''))
		with patch.object(Enforcement, 'git_head_text', return_value=bad):
			fp.write_text(bad, encoding='utf-8')
			self.assertIsNone(gate.check('edit_file', {'Path': str(fp), 'Replacement': bad + 'Y = 2\n', 'Target': bad}, {'cwd': str(repo)}))
		_, ctx_bad = StageAdapter.for_git_staged(rel, bad, baseline_text=clean)
		self.assertTrue(any(('InlinePythonBlobSpecification' in v.message for v in StagedAstGuardsCheck().evaluate(ctx_bad))))
		_, ctx_ok = StageAdapter.for_git_staged(rel, bad + 'Y = 2\n', baseline_text=bad)
		self.assertEqual((), StagedAstGuardsCheck().evaluate(ctx_ok))
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		head_src = 'def old_fn(x):\n\treturn x\ndef c1():\n\treturn old_fn(1)\ndef c2():\n\treturn old_fn(2)\n'
		step1_src = head_src.replace('def old_fn(x):', 'def new_fn(x):')
		# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
		# https://github.com/dmitry-ai/harness/issues/1294
		repo = T21._dir('t16')
		(repo / '.git').mkdir(exist_ok=True)
		fp, gate = (repo / 'scripts/mod.py', CodeSizePreToolGate())
		fp.parent.mkdir(parents=True, exist_ok=True)
		fp.write_text(step1_src, encoding='utf-8')
		with patch.object(Enforcement, 'git_head_text', return_value=head_src):
			self.assertIsNone(gate.check('edit_file', {'Path': str(fp), 'Replacement': 'return new_fn(1)', 'Target': 'return old_fn(1)'}, {'cwd': str(repo)}))
			self.assertIn('BRAND_NEW', str(gate.check('edit_file', {'Path': str(fp), 'Replacement': 'return BRAND_NEW', 'Target': 'return old_fn(1)'}, {'cwd': str(repo)}) or ''))
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :mod:`unittest`
	def t17(self) -> None:
		rel = 'scripts/Df/Harness/Runtime/Edge.py'
		bad = (
			"import subprocess, sys\nsubprocess.run([sys.executable, '-Ic', 'print(1)'])\n",
			"import subprocess, sys\nsubprocess.run([sys.executable, '-cprint(1)'])\n",
			"import subprocess, sys\nsubprocess.run([sys.executable, '-I', '-cprint(1)'])\n",
			"import subprocess\nsubprocess.run(['pythonw.exe', '-c', 'print(1)'])\n",
			"from sys import executable as py_ex\nimport subprocess\nsubprocess.run([py_ex, '-c', 'print(1)'])\n",
			"from builtins import exec as run_exec\nrun_exec('x = 1')\n",
			"import sys\ndef run(argv=(sys.executable, '-c', 'print(1)')):\n\treturn argv\n",
			"@dec(exec('x = 1'))\ndef fn():\n\treturn 1\n",
			"class Box(metaclass=exec('x = 1')):\n\tpass\n",
		)
		for src in bad:
			self.assertTrue(InlinePythonBlobSpecification.evaluate_source(src, rel_path=rel), src)
	# 2026-12-30 "Pre-warm CodeSizeChecker with shared temp root in T21":
	# https://github.com/dmitry-ai/harness/issues/1294
	# @used-by :meth:`T21.t10()`
	# @used-by :meth:`T21.t11()`
	# @used-by :meth:`T21.t12()`
	# @used-by :meth:`T21.t13()`
	# @used-by :meth:`T21.t15()`
	# @used-by :meth:`T21.t16()`
	# @used-by :meth:`T21.t3()`
	# @used-by :meth:`T21.t4()`
	# @used-by :meth:`T21.t5()`
	# @used-by :meth:`T21.t6()`
	# @used-by :meth:`T21.t7()`
	# @used-by :meth:`T21.t8()`
	@classmethod
	def _dir(cls, name: str) -> Path:
		p = cls._ROOT / name
		p.mkdir(parents=True, exist_ok=True)
		return p
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :meth:`T21.t1()`
	# @used-by :meth:`T21.t13()`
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