# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Core.Git.GitLineAttribution import GitLineAttribution
from Df.Harness.lib import cli_registry_defs
import argparse
import tempfile
import unittest
# 2027-01-01
# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
# https://github.com/dmitry-ai/harness/issues/1623
class T249(unittest.TestCase):
	_POST = 'a' * 40
	_OLD = 'b' * 40
	# 2027-01-01
	# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
	# https://github.com/dmitry-ai/harness/issues/1623
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		diff_out = 'diff --git a/Sentry/Client.php b/Sentry/Client.php\n--- a/Sentry/Client.php\n+++ b/Sentry/Client.php\n@@ -4,0 +5,2 @@\n+use A;\n+use B;\n@@ -10 +12 @@\n-old\n+new\n'
		blame_out = self._blame([(1, self._OLD, 'old1'), (2, self._OLD, 'old2'), (3, self._OLD, 'old3'), (4, self._OLD, 'old4'), (5, self._POST, 'use A;'), (6, self._POST, 'use B;'), (7, self._OLD, 'mid'), (12, self._POST, 'new')])
		seen: list[list[str]] = []
		res = GitLineAttribution.analyze(Path('.'), '11.6.6', opts={'files': ('Sentry/Client.php',)}, runner_fn=self._runner(seen, f'{self._POST}\n', diff_out, blame_out))
		self.assertTrue(res['valid'] and 1 == res['file_count'] and 3 == res['total_attributed_lines'] and 5 == res['total_legacy_lines'])
		f0 = res['files'][0]
		self.assertEqual(('Sentry/Client.php', [5, 6, 12], [[5, 6], [12, 12]], 5), (f0['path'], f0['attributed_lines'], f0['attributed_ranges'], f0['legacy_line_count']))
		self.assertTrue(all(('--no-optional-locks' in c for c in seen)))
	# 2027-01-01
	# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
	# https://github.com/dmitry-ai/harness/issues/1623
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		diff_out = 'diff --git a/A.php b/A.php\n--- a/A.php\n+++ b/A.php\n@@ -1,2 +1,2 @@\n-x\n+y\n'
		blame_out = self._blame([(1, self._OLD, 'reverted'), (2, self._POST, 'kept')])
		res = GitLineAttribution.analyze(Path('.'), '11.6.6', runner_fn=self._runner([], f'{self._POST}\n', diff_out, blame_out))
		self.assertTrue(res['valid'] and [2] == res['files'][0]['attributed_lines'] and [[2, 2]] == res['files'][0]['attributed_ranges'] and 1 == res['files'][0]['legacy_line_count'])
		del_diff = 'diff --git a/Gone.php b/Gone.php\n--- a/Gone.php\n+++ /dev/null\n@@ -1,3 +0,0 @@\n-a\n'
		res_del = GitLineAttribution.analyze(Path('.'), '11.6.6', runner_fn=self._runner([], f'{self._POST}\n', del_diff, ''))
		self.assertTrue(res_del['valid'] and 0 == res_del['file_count'] and 0 == res_del['total_attributed_lines'])
	# 2027-01-01
	# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
	# https://github.com/dmitry-ai/harness/issues/1623
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			missing = Path(td) / 'nope'
			r_dir = GitLineAttribution.analyze(missing, '11.6.6')
			self.assertTrue((not r_dir['valid']) and 'does not exist' in str(r_dir.get('error') or ''))
		r_ref = GitLineAttribution.analyze(Path('.'), 'bad-ref', runner_fn=lambda *_a, **_k: SimpleNamespace(returncode=128, stderr='unknown revision', stdout=''))
		self.assertTrue((not r_ref['valid']) and 'unknown revision' in str(r_ref.get('error') or ''))
	# 2027-01-01
	# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
	# https://github.com/dmitry-ai/harness/issues/1623
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		p = argparse.ArgumentParser(prog='harness')
		sub = p.add_subparsers(dest='cmd')
		self.assertTrue(cli_registry_defs.dfh_add_registered_parsers(sub, target_cmd='git-blame-scope'))
		ns = p.parse_args(['git-blame-scope', '.', '--since', '11.6.6', '--until', 'HEAD', '--file', 'A.php', '--format', 'text'])
		self.assertEqual(('11.6.6', 'HEAD', ['A.php'], 'text'), (ns.since, ns.until, ns.file, ns.format))
		sample = {'file_count': 1, 'files': [{'attributed_line_count': 2, 'attributed_ranges': [[5, 6]], 'commits': [{'author': 'Dmitrii', 'lines': 2, 'sha': self._POST[:12], 'summary': 'Fix'}], 'legacy_line_count': 400, 'path': 'A.php', 'total_lines': 402}], 'post_commit_count': 1, 'repo': '.', 'since': '11.6.6', 'total_attributed_lines': 2, 'total_legacy_lines': 400, 'until': 'HEAD', 'valid': True}
		txt = GitLineAttribution.format_result(sample, ns)
		self.assertTrue(None is not txt and 'A.php' in txt and '5-6' in txt and 'legacy=400' in txt)
		self.assertIsNone(GitLineAttribution.format_result(sample, argparse.Namespace(format='json')))
		self.assertEqual(0, cli_registry_defs.REGISTRY['git-blame-scope']['exit_code_fn']({'valid': True}))
		self.assertEqual(2, cli_registry_defs.REGISTRY['git-blame-scope']['exit_code_fn']({'valid': False}))
		with patch.object(GitLineAttribution, 'DEFAULT_RUNNER', staticmethod(self._runner([], f'{self._POST}\n', '', ''))):
			cli_res = GitLineAttribution.exec_cli(ns)
		self.assertTrue(cli_res['valid'] and 0 == cli_res['file_count'])
	# 2027-01-01
	# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
	# https://github.com/dmitry-ai/harness/issues/1623
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		spoof = 'diff --git a/A.php b/A.php\n--- a/A.php\n+++ b/A.php\n@@ -1,0 +1,1 @@\n+++ /dev/null\n@@ -2,0 +3,1 @@\n+++ $x;\n'
		blame_out = self._blame([(1, self._POST, '++ /dev/null'), (2, self._POST, 'reverted'), (3, self._POST, '++ $x;')])
		seen: list[list[str]] = []
		res = GitLineAttribution.analyze(Path('.'), '11.6.6', runner_fn=self._runner(seen, f'{self._POST}\n', spoof, blame_out))
		diff_cmd = next((c for c in seen if 'diff' in c), [])
		self.assertTrue(res['valid'] and [1, 3] == res['files'][0]['attributed_lines'] and 1 == res['files'][0]['legacy_line_count'] and 3 == res['files'][0]['attributed_line_count'] + res['files'][0]['legacy_line_count'])
		self.assertTrue('core.quotepath=false' in diff_cmd and '--no-ext-diff' in diff_cmd and '--src-prefix=a/' in diff_cmd and '--dst-prefix=b/' in diff_cmd and '--ignore-submodules=all' in diff_cmd)
		for bad_s, bad_u in (('', 'HEAD'), ('   ', 'HEAD'), ('--exec', 'HEAD'), ('11.6.6', '--bad')):
			r_bad = GitLineAttribution.analyze(Path('.'), bad_s, opts={'until': bad_u})
			self.assertFalse(r_bad['valid'])
	# 2027-01-01
	# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
	# https://github.com/dmitry-ai/harness/issues/1623
	# @used-by :meth:`T249.t1()`
	# @used-by :meth:`T249.t2()`
	# @used-by :meth:`T249.t5()`
	@staticmethod
	def _blame(rows: list[tuple[int, str, str]]) -> str:
		lines: list[str] = []
		for ln, sha, txt in rows:
			lines.extend([f'{sha} {ln} {ln} 1', 'author Test', 'author-time 1700000000', 'summary Commit', f'\t{txt}'])
		return '\n'.join(lines) + '\n'
	# 2027-01-01
	# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
	# https://github.com/dmitry-ai/harness/issues/1623
	# @used-by :meth:`T249.t1()`
	# @used-by :meth:`T249.t2()`
	# @used-by :meth:`T249.t4()`
	# @used-by :meth:`T249.t5()`
	@staticmethod
	def _runner(seen: list[list[str]], rev_out: str, diff_out: str, blame_out: str):
		# @used-by :meth:`T249._runner()`
		def _run(cmd: list[str], **_kw):
			seen.append(list(cmd))
			if 'rev-list' in cmd:
				out = rev_out
			elif 'diff' in cmd:
				out = diff_out
			else:
				out = blame_out
			return SimpleNamespace(returncode=0, stderr='', stdout=out)
		return _run
if '__main__' == __name__:
	unittest.main()