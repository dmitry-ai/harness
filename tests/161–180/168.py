# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Text.Article.Mage2ProArticleLinter import Mage2ProArticleLinter
from Df.Harness.Text.Browser.DiscourseArticleClient import DiscourseArticleClient
from Df.Harness.lib import cli_registry_defs, cli_registry_handlers
import argparse
import tempfile
import unittest
# 2026-12-30
# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
# https://github.com/dmitry-ai/harness/issues/1332
class T168(unittest.TestCase):
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		bad = '\n'.join((
			'Replace',
			'https://github.com/magento/magento2/blob/2.4.8/Image.php#L1',
			'(Composer path: `vendor/magento/module-catalog/Image.php`)',
			'with',
			'```php',
			'    /** Filler comment */',
			'    $x = "%s";',
			'',
			'    return $x;',
			'```',
			'**Why unpatched `2.4.8-p3` returns `404`:** First sentence. Second sentence from `660051604d9` (`AC-12682`: *Detach image cache generation*).',
			'## For other Magento versions:',
			'- https://mage2.pro/t/topic/6412',
		))
		res = Mage2ProArticleLinter.lint(bad, title='How to adapt Image::getImageInfo() to Windows?', post_number=1, genre='issues')
		codes = {v['code'] for v in res['violations']}
		self.assertFalse(res['valid'])
		self.assertTrue({'QNA_SOLUTION_IN_POST1', 'COMPOSER_PATH_ANNOTATION', 'CODE_BLOCK_NON_MAGE2PRO', 'BOLD_LEADIN_COLON', 'BACKTICKED_VERSION_OR_STATUS', 'MULTI_SENTENCE_LINE', 'BACKTICKED_COMMIT_SHA', 'ITALIC_QUOTED_TITLE', 'HEADING_TRAILING_COLON', 'NON_CANONICAL_MAGE2PRO_LINK'}.issubset(codes), codes)
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		p1 = '1. First step via https://github.com/magento/magento2/commit/8dfb43fbbc\n2. See also: [How to adapt `Image::getImageInfo()` to Windows?](https://mage2.pro/t/6572)'
		p2 = '\n'.join((
			'Replace',
			'https://github.com/magento/magento2/blob/2.4.8-beta2/app/code/Magento/Catalog/Model/View/Asset/Image.php#L277-L289',
			'with',
			'```php',
			"$html = '<a class=\"x\">y</a>';",
			'$pathTemplate = $this->getModule()',
			"\t. '/' . '%s' . '/'",
			'\t. $this->getFilePath();',
			'```',
		))
		r1 = Mage2ProArticleLinter.lint(p1, title='How to adapt Image::getImageInfo() to Windows for Magento ≥ 2.4.8?', post_number=1, genre='issues')
		r2 = Mage2ProArticleLinter.lint(p2, title='How to adapt Image::getImageInfo() to Windows for Magento ≥ 2.4.8?', post_number=2, genre='issues')
		self.assertTrue(r1['valid'], r1)
		self.assertTrue(r2['valid'], r2)
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		ok = 'Use Magento **≥ 2.4.8** (e.g. **2.4.9**) via https://mage2.pro/t/6572.'
		noisy = 'Item (one) has (two) and (three) parentheticals.\n```php\n    $bad = "x";'
		self.assertTrue(Mage2ProArticleLinter.lint(ok, post_number=2)['valid'])
		res = Mage2ProArticleLinter.lint(noisy, post_number=2)
		self.assertFalse(res['valid'])
		self.assertIn('EXCESSIVE_PARENTHETICALS', {v['code'] for v in res['violations']})
		self.assertIn('UNCLOSED_CODE_FENCE', {v['code'] for v in res['violations']})
		self.assertIn('CODE_BLOCK_NON_MAGE2PRO', {v['code'] for v in res['violations']})
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		called: list[int] = []
		with tempfile.TemporaryDirectory() as td:
			cli = DiscourseArticleClient(Path(td), guard_factory=lambda: called.append(1))
			r1 = cli.create_topic('How to fix X?', '## The solution\nFix it.')
			r2 = cli.edit_post(13541, '**Bad:** Two. Sentences.', opts={'post_number': 1, 'title': 'How to fix X?'})
			r3 = cli.reply(6571, 'See https://mage2.pro/t/topic/6412')
			r4 = cli.create_topic('', 'https://mage2.pro/t/6572')
			r5 = cli.edit_post(13541, '   ', opts={'post_number': 1, 'title': 'How to fix X?'})
		self.assertFalse(r1['valid'] or r2['valid'] or r3['valid'])
		self.assertEqual(('EMPTY_TOPIC_TITLE', 'EMPTY_ARTICLE_BODY'), (r4['error'], r5['error']))
		self.assertEqual([], called)
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		guard = T168._fake_guard()
		with tempfile.TemporaryDirectory() as td:
			cli = DiscourseArticleClient(Path(td), guard_factory=lambda: guard)
			res = cli.edit_post(13541, 'https://github.com/magento/magento2/commit/8dfb43fbbc', opts={'post_number': 1, 'title': 'How to adapt X?'})
		self.assertTrue(res['valid'], res)
		self.assertEqual([('https://mage2.pro/session/current.json', True)], guard.created)
		self.assertEqual(['fake-tab-1'], guard.selected)
		self.assertEqual(['Runtime.evaluate', 'Target.closeTarget'], [m for m, _ in guard.calls])
		self.assertEqual(('location.origin', True), (guard.evals[0][0], guard.evals[1][1]))
		self.assertTrue('!c.ok' in guard.evals[1][0] and '!cj.csrf' in guard.evals[1][0])
		self.assertNotIn('csrf', str(res).lower())
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		guard = T168._fake_guard(eval_res={'result': {'value': {'ok': True, 'post_id': 13599, 'post_number': 2, 'status': 200, 'topic_id': 6575}}})
		with tempfile.TemporaryDirectory() as td:
			cli = DiscourseArticleClient(Path(td), guard_factory=lambda: guard)
			r_new = cli.create_topic('How to fix hidden images?', '## The solution\nhttps://mage2.pro/t/6572', opts={'category_id': 7, 'genre': 'analytical', 'tags': ('bug',)})
			r_rep = cli.reply(6575, 'https://github.com/mage2pro/core/blob/11.6.19/Catalog/etc/di.xml')
			r_acc = cli.accept_answer(13599)
		self.assertTrue(r_new['valid'] and r_rep['valid'] and r_acc['valid'])
		exprs = [expr for expr, ap in guard.evals if ap]
		self.assertIn('/posts.json', exprs[0])
		self.assertIn('/posts.json', exprs[1])
		self.assertIn('/solution/accept', exprs[2])
		self.assertEqual([True, True, True], guard.closed)
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		guard = T168._fake_guard(eval_err=RuntimeError('network reset'))
		g_exc = T168._fake_guard(eval_res={'exceptionDetails': {'exception': {'description': 'SyntaxError: Unexpected token <'}, 'text': 'Uncaught'}})
		with tempfile.TemporaryDirectory() as td:
			res = DiscourseArticleClient(Path(td), guard_factory=lambda: guard).reply(6571, 'https://mage2.pro/t/6572')
			r_exc = DiscourseArticleClient(Path(td), guard_factory=lambda: g_exc).reply(6571, 'https://mage2.pro/t/6572')
		self.assertFalse(res['valid'])
		self.assertIn('network reset', res['error'])
		self.assertEqual(['Runtime.evaluate', 'Target.closeTarget'], [m for m, _ in guard.calls])
		self.assertFalse(r_exc['valid'])
		self.assertIn('DISCOURSE_JS_EXCEPTION', r_exc['error'])
		self.assertEqual(([True], [True]), (guard.closed, g_exc.closed))
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		parser = argparse.ArgumentParser()
		sub = parser.add_subparsers(dest='cmd')
		self.assertTrue(cli_registry_defs.dfh_add_registered_parsers(sub, target_cmd='discourse-article'))
		with tempfile.TemporaryDirectory() as td:
			bf = Path(td) / 'draft.md'
			bf.write_text('https://mage2.pro/t/6572', encoding='utf-8')
			parsed_reply = parser.parse_args(['discourse-article', 'reply', td, '--topic-id', '6571', '--body-file', str(bf)])
			self.assertIsNone(parsed_reply.post_number)
			args = parser.parse_args(['discourse-article', 'lint', td, '--body-file', str(bf)])
			res = cli_registry_handlers.dfh_exec_discourse_article(args)
		self.assertTrue(res['valid'], res)
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		php_ok = '```php\n# 2026-12-30 "Fix image path": https://mage2.pro/t/6572\n$p = $this->getFilePath(); /** @var string $p */\n```'
		self.assertTrue(Mage2ProArticleLinter.lint(php_ok, post_number=2)['valid'])
		guard = T168._fake_guard(transient_nav=1)
		with tempfile.TemporaryDirectory() as td, patch('Df.Harness.Text.Browser.DiscourseArticleClient.time.sleep'):
			cli = DiscourseArticleClient(Path(td), base_url='https://MAGE2.PRO:443/', guard_factory=lambda: guard)
			self.assertTrue(cli.reply(6571, 'https://mage2.pro/t/6572')['valid'])
			bf = Path(td) / 'bom.md'
			bf.write_bytes('\ufeff## Bad heading:\n'.encode('utf-8'))
			res_bom = DiscourseArticleClient.execute_cli(SimpleNamespace(action='lint', base_url='https://mage2.pro', body_file=bf, genre='issues', post_number=2, project=Path(td), session_id='chrome-default', title=''))
		self.assertFalse(res_bom['valid'])
		self.assertIn('HEADING_TRAILING_COLON', {v['code'] for v in res_bom['violations']})
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :meth:`T168.t5()`
	# @used-by :meth:`T168.t6()`
	# @used-by :meth:`T168.t7()`
	# @used-by :meth:`T168.t9()`
	@staticmethod
	def _fake_guard(*, eval_res: dict | None=None, eval_err: Exception | None=None, transient_nav: int=0) -> SimpleNamespace:
		calls, closed, created, evals, selected, nav_left = ([], [], [], [], [], [int(transient_nav)])
		payload = eval_res or {'result': {'value': {'ok': True, 'post_id': 13541, 'post_number': 1, 'status': 200, 'topic_id': 6571}}}
		# @used-by :meth:`T168._fake_guard()`
		def _eval(expr: str, timeout_ms: int=5000, await_promise: bool=False) -> dict:
			evals.append((expr, bool(await_promise)))
			if 'location.origin' == expr:
				if 0 < nav_left[0]:
					nav_left[0] -= 1
					raise RuntimeError('Execution context was destroyed')
				r = {'result': {'value': 'https://mage2.pro'}}
			else:
				calls.append(('Runtime.evaluate', {'awaitPromise': bool(await_promise), 'expression': expr}))
				if None is not eval_err:
					raise eval_err
				r = payload
			return r
		# @used-by :meth:`T168._fake_guard()`
		@contextmanager
		def _session(url: str):
			created.append((url, True))
			selected.append('fake-tab-1')
			try:
				yield {'eval': _eval, 'target_id': 'fake-tab-1'}
			finally:
				calls.append(('Target.closeTarget', None))
				closed.append(True)
		return SimpleNamespace(authenticated_session=_session, calls=calls, closed=closed, created=created, evals=evals, selected=selected)
if '__main__' == __name__:
	unittest.main()