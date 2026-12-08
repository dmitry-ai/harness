# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# 2026-12-08 "Add SingleCodecAstVisitor boundary guard to StagedGates": https://github.com/dmitry-ai/harness/issues/625
# @used-by :func:`_seed_git_repo()`
# @used-by :meth:`SingleCodecBoundaryTests.test_git_index_isolation_and_staged_gates()`
# @used-by :meth:`SingleCodecBoundaryTests.test_negative_staged_fixtures_both_index_modes()`
def _git(repo: Path, *args: str) -> str:
	proc = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=True)
	return (proc.stdout or '').strip()
# @used-by :meth:`SingleCodecBoundaryTests.test_git_index_isolation_and_staged_gates()`
# @used-by :meth:`SingleCodecBoundaryTests.test_negative_staged_fixtures_both_index_modes()`
def _seed_git_repo(base: Path) -> Path:
	repo = base / 'codec_repo'
	repo.mkdir(parents=True)
	_git(repo, 'init', '-b', 'main')
	_git(repo, 'config', 'user.email', 'test@example.com')
	_git(repo, 'config', 'user.name', 'Test')
	clean_src = '# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# @used-by unused\ndef ok(val: str) -> str:\n\treturn val\n'
	target = repo / 'scripts/Df/Harness/SampleGuardTarget.py'
	target.parent.mkdir(parents=True, exist_ok=True)
	target.write_text(clean_src, encoding='utf-8')
	_git(repo, 'add', '.')
	_git(repo, 'commit', '--no-verify', '-m', 'init')
	return repo
# 2026-12-08 "Add SingleCodecAstVisitor boundary guard to StagedGates": https://github.com/dmitry-ai/harness/issues/625
# @used-by :mod:`unittest`
class SingleCodecBoundaryTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_canonical_codec_paths_and_target_filtering(self) -> None:
		from Df.Harness.Gate.SingleCodecAstVisitor import SingleCodecAstVisitor
		for exempted in (
			'scripts/Df/Core/Codec/FileUriCodec.py',
			'scripts/Df/Core/Codec/HtmlCodec.py',
			'scripts/Df/Harness/Codec/MarkdownLinkCodec.py',
			'scripts/Df/Harness/Codec/PathUriCodec.py',
			'scripts/Df/Harness/Codec/ShellArgCodec.py',
			'scripts/Df/Harness/Gate/SingleCodecAstVisitor.py',
			'tests/test_single_codec_boundary.py',
			'rules/00-scope.md',
		):
			self.assertFalse(SingleCodecAstVisitor.is_target(exempted), exempted)
			self.assertEqual([], SingleCodecAstVisitor.evaluate_source('def _unquote(s):\n\treturn s.replace(\'\\\\"\', \'"\')\n', rel_path=exempted))
		for checked in ('scripts/Df/Harness/Gate/Sample.py', './scripts/agent_tools/sample.py', 'scripts\\Df\\Harness\\lib\\sample.py'):
			self.assertTrue(SingleCodecAstVisitor.is_target(checked), checked)
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_evaluate_source_rejects_violations_and_allows_legitimate_patterns(self) -> None:
		from Df.Harness.Gate.SingleCodecAstVisitor import SingleCodecAstVisitor
		bad_cases = (
			'def _unquote(token: str) -> str:\n\treturn token[1:-1]\n',
			'class Bad:\n\t@staticmethod\n\tdef __unquote(token: str) -> str:\n\t\treturn token.strip(\'"\')\n',
			'def unquote_shell(token: str) -> str:\n\treturn token[1:-1]\n',
			'async def _unquote(token: str) -> str:\n\treturn token[1:-1]\n',
			'class ShellArgCodec:\n\t@staticmethod\n\tdef unquote(t: str) -> str:\n\t\treturn t\ndef _unquote(t: str) -> str:\n\treturn ShellArgCodec.unquote(t)\n',
			'from Df.Harness.Codec.ShellArgCodec import ShellArgCodec\nShellArgCodec = object\ndef _unquote(t: str) -> str:\n\treturn ShellArgCodec.unquote(t)\n',
			'import re\ndef f1(p: str):\n\tpat = r\'^/[A-Za-z]:/\'\n\treturn re.match(pat, p)\ndef f2(p: str):\n\tpat = \'safe\'\n\treturn re.match(pat, p)\n',
			'import re\n_P = re.compile(r\'^file:///+(?=[A-Za-z]:/)\')\n',
			'import re\n_P = re.compile(r\'^/+([A-Za-z]:/)\')\n',
			'import re\ndef f(p: str):\n\treturn re.match(r\'^/[A-Za-z]:/\', p)\n',
			'import re\ndef f(t: str):\n\treturn re.sub(r\'file:///\', \'\', t)\n',
			'from re import compile as rc\n_P = rc(pattern=r\'^/(?:cygdrive|mnt)/([a-zA-Z])\')\n',
			'import re\n_PAT = r\'^/[A-Za-z]:/\'\n_R = re.compile(_PAT)\n',
			'def f(s: str) -> str:\n\treturn s.replace(\'\\\\"\', \'"\')\n',
			'def f(s: str) -> str:\n\treturn s.replace("\\\\\'", "\'")\n',
			'def broken(:\n',
		)
		for src in bad_cases:
			errs = SingleCodecAstVisitor.evaluate_source(src, rel_path='scripts/Df/Harness/Sample.py')
			self.assertTrue(errs, f'Expected violation for:\n{src}')
		chained = 'def f(s: str) -> str:\n\treturn s.replace(\'\\\\"\', \'"\').replace("\\\\\'", "\'")\n'
		self.assertEqual(2, len(SingleCodecAstVisitor.evaluate_source(chained, rel_path='scripts/Df/Harness/Sample.py')))
		good_cases = (
			'from Df.Harness.Codec.ShellArgCodec import ShellArgCodec\ndef _unquote(token: str) -> str:\n\treturn ShellArgCodec.unquote(token)\n',
			'class JsLexer:\n\t@staticmethod\n\tdef unquote(s: str) -> str:\n\t\treturn s[1:-1]\n',
			'import re\n_WIN = re.compile(r\'^[A-Za-z]:[/\\\\]\')\n',
			'import re\nFILE_URI_RE = re.compile(r\'<file:///[^>]+>|file:///[^\\s)>`]+\', re.I)\n',
			'def esc(s: str) -> str:\n\treturn s.replace("\'", \'\\\\u0027\')\n',
		)
		for src in good_cases:
			self.assertEqual([], SingleCodecAstVisitor.evaluate_source(src, rel_path='scripts/Df/Harness/Sample.py'), src)
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_git_index_isolation_and_staged_gates(self) -> None:
		from Df.Harness.Gate.SingleCodecAstVisitor import SingleCodecAstVisitor
		from Df.Harness.Gate.StagedGates import StagedGates
		with tempfile.TemporaryDirectory() as td:
			repo = _seed_git_repo(Path(td).resolve())
			rel = 'scripts/Df/Harness/SampleGuardTarget.py'
			target = repo / rel
			clean_src = target.read_text(encoding='utf-8')
			bad_src = '# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# @used-by unused\ndef _unquote(token: str) -> str:\n\treturn token[1:-1]\n'
			target.write_text(bad_src, encoding='utf-8')
			_git(repo, 'add', rel)
			target.write_text(clean_src, encoding='utf-8')
			idx_errs = SingleCodecAstVisitor.verify_staged(repo, [rel], use_index=True)
			self.assertTrue(any(('SingleCodecAstVisitor' in e for e in idx_errs)), idx_errs)
			self.assertEqual([], SingleCodecAstVisitor.verify_staged(repo, [rel], use_index=False))
			gate_errs = StagedGates(repo, [rel], use_index=True).verify()
			self.assertTrue(any(('SingleCodecAstVisitor' in e for e in gate_errs)), gate_errs)
			_git(repo, 'add', rel)
			target.write_text(bad_src, encoding='utf-8')
			self.assertEqual([], SingleCodecAstVisitor.verify_staged(repo, [rel], use_index=True))
			clean_gate_errs = [e for e in StagedGates(repo, [rel], use_index=True).verify() if 'SingleCodecAstVisitor' in e]
			self.assertEqual([], clean_gate_errs)
			wt_errs = SingleCodecAstVisitor.verify_staged(repo, [rel], use_index=False)
			self.assertTrue(any(('SingleCodecAstVisitor' in e for e in wt_errs)), wt_errs)
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_negative_staged_fixtures_both_index_modes(self) -> None:
		from Df.Harness.Gate.SingleCodecAstVisitor import SingleCodecAstVisitor
		fixtures = (
			('dup_unquote', 'def _unquote(s: str) -> str:\n\treturn s[1:-1]\n'),
			('dup_priv_unquote', 'class C:\n\t@staticmethod\n\tdef __unquote(s: str) -> str:\n\t\treturn s[1:-1]\n'),
			('dup_file_uri_re', 'import re\n_R = re.compile(r\'^file:///+(?=[A-Za-z]:/)\')\n'),
			('dup_drive_slash_re', 'import re\ndef f(p: str):\n\treturn re.match(r\'^/[A-Za-z]:/\', p)\n'),
			('adhoc_replace_dq', 'def f(s: str) -> str:\n\treturn s.replace(\'\\\\"\', \'"\')\n'),
		)
		with tempfile.TemporaryDirectory() as td:
			repo = _seed_git_repo(Path(td).resolve())
			rel = 'scripts/Df/Harness/SampleGuardTarget.py'
			target = repo / rel
			hdr = '# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n'
			for label, body in fixtures:
				target.write_text(hdr + body, encoding='utf-8')
				_git(repo, 'add', rel)
				for use_index in (True, False):
					errs = SingleCodecAstVisitor.verify_staged(repo, [rel], use_index=use_index)
					self.assertTrue(any(('SingleCodecAstVisitor' in e for e in errs)), f'{label} use_index={use_index}: {errs}')
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_scope_isolation_self_rebinding_anti_spoofing_and_capture_variants(self) -> None:
		from Df.Harness.Gate.SingleCodecAstVisitor import SingleCodecAstVisitor
		rel = 'scripts/Df/Harness/Sample.py'
		bad_cases = (
			'import re\npat = r\'^/[A-Za-z]:/\'\npat = re.compile(pat)\n',
			'import re\npat = r\'^/[A-Za-z]:/\'\npat: object = re.compile(pat)\n',
			'def f(raw: str) -> str:\n\tq = \'\\\\"\'\n\tq = raw.replace(q, \'"\')\n\treturn q\n',
			'import re\n_PAT = r\'^/[A-Za-z]:/\'\nclass Helper:\n\t_PAT = \'safe\'\n_RE = re.compile(_PAT)\n',
			'from Df.Harness.Codec.ShellArgCodec import ShellArgCodec\nimport fake as ShellArgCodec\ndef _unquote(t: str) -> str:\n\treturn ShellArgCodec.unquote(t)\n',
			'from Df.Harness.Codec.ShellArgCodec import ShellArgCodec\nfrom fake import X as ShellArgCodec\ndef _unquote(t: str) -> str:\n\treturn ShellArgCodec.unquote(t)\n',
			'from Df.Harness.Codec.ShellArgCodec import ShellArgCodec\ndef _unquote(ShellArgCodec, token: str) -> str:\n\treturn ShellArgCodec.unquote(token)\n',
			'from Df.Harness.Codec.ShellArgCodec import ShellArgCodec\nShellArgCodec, _ = (object, 1)\ndef _unquote(token: str) -> str:\n\treturn ShellArgCodec.unquote(token)\n',
			'from Df.Harness.Codec.ShellArgCodec import ShellArgCodec\nfor ShellArgCodec in (object,):\n\tpass\ndef _unquote(token: str) -> str:\n\treturn ShellArgCodec.unquote(token)\n',
			'from Df.Harness.Codec.ShellArgCodec import ShellArgCodec\nwith ctx() as ShellArgCodec:\n\tpass\ndef _unquote(token: str) -> str:\n\treturn ShellArgCodec.unquote(token)\n',
			'from Df.Harness.Codec.ShellArgCodec import ShellArgCodec\ntry:\n\tpass\nexcept Exception as ShellArgCodec:\n\tpass\ndef _unquote(token: str) -> str:\n\treturn ShellArgCodec.unquote(token)\n',
			'from Df.Harness.Codec.ShellArgCodec import ShellArgCodec\nif (ShellArgCodec := object):\n\tpass\ndef _unquote(token: str) -> str:\n\treturn ShellArgCodec.unquote(token)\n',
			'from Df.Harness.Codec.ShellArgCodec import ShellArgCodec\ndef outer(ShellArgCodec):\n\tdef _unquote(token: str) -> str:\n\t\treturn ShellArgCodec.unquote(token)\n\treturn _unquote\n',
			'import re\n_PAT = r\'^/[A-Za-z]:/\'\nclass Helper:\n\t_PAT = \'safe\'\n\tdef m(self, p: str):\n\t\treturn re.match(_PAT, p)\n',
			'def _helper():\n\tfrom Df.Harness.Codec.ShellArgCodec import ShellArgCodec\n\treturn ShellArgCodec\ndef _unquote(token: str) -> str:\n\treturn ShellArgCodec.unquote(token)\n',
			'from .Df.Harness.Codec.ShellArgCodec import ShellArgCodec\ndef _unquote(token: str) -> str:\n\treturn ShellArgCodec.unquote(token)\n',
			'import re\n_P = re.compile(r\'^/(cygdrive|mnt)/([a-zA-Z])\')\n',
			'import re\n_P = re.compile(r\'^/([A-Za-z]):/\')\n',
		)
		for src in bad_cases:
			self.assertTrue(SingleCodecAstVisitor.evaluate_source(src, rel_path=rel), f'Expected violation for:\n{src}')
		good_cases = (
			'import re\nPAT = r\'^/[A-Za-z]:/\'\ndef safe_match(PAT: str, text: str):\n\treturn re.match(PAT, text)\n',
			'import re\nclass Helper:\n\t_PAT = r\'^/[A-Za-z]:/\'\n_RE = re.compile(_PAT)\n',
		)
		for src in good_cases:
			self.assertEqual([], SingleCodecAstVisitor.evaluate_source(src, rel_path=rel), src)
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_whole_scripts_tree_has_zero_codec_boundary_violations(self) -> None:
		from Df.Harness.Gate.SingleCodecAstVisitor import SingleCodecAstVisitor
		self.assertEqual([], SingleCodecAstVisitor.scan_tree(WT_ROOT))
if '__main__' == __name__:
	unittest.main()