# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from Df.Harness.Text.Article.Mage2ProArticleLinter import Mage2ProArticleLinter
from Df.Harness.Text.Browser.GuardedCdp import GuardedCdp
from Df.Harness.lib.cli_input import dfh_consume_scratch_input, dfh_load_operation_input
import json
import time
# 2026-12-30
# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
# https://github.com/dmitry-ai/harness/issues/1332
class DiscourseArticleClient:
	CLI_ACTIONS = ('accept-answer', 'create-topic', 'edit-post', 'lint', 'reply')
	__TRANSIENT_NAV_ERRORS = ('cannot find context', 'context with specified id', 'execution context was destroyed', 'inspected target navigated')
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :meth:`DiscourseArticleClient.execute_cli()`
	# @used-by tests/161–180/168.py::T168::t4
	# @used-by tests/161–180/168.py::T168::t5
	# @used-by tests/161–180/168.py::T168::t6
	# @used-by tests/161–180/168.py::T168::t7
	# @used-by tests/161–180/168.py::T168::t9
	def __init__(self, project_root: Path | str, *, base_url: str='https://mage2.pro', session_id: str='chrome-default', guard_factory: Callable[[], Any] | None=None) -> None:
		self.__base_url = str(base_url or 'https://mage2.pro').rstrip('/')
		self.__guard_factory = guard_factory
		self.__project_root = Path(project_root).resolve()
		self.__session_id = str(session_id or 'chrome-default').strip()
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :meth:`DiscourseArticleClient.__request()`
	def __build_guard(self) -> Any:
		return self.__guard_factory() if None is not self.__guard_factory else GuardedCdp(self.__project_root, {'session_id': self.__session_id})
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :meth:`DiscourseArticleClient.create_topic()`
	# @used-by :meth:`DiscourseArticleClient.edit_post()`
	# @used-by :meth:`DiscourseArticleClient.reply()`
	def __lint_or_fail(self, action: str, raw: str, *, opts: Mapping[str, Any] | None=None) -> dict[str, Any] | None:
		if not str(raw or '').strip():
			r: dict[str, Any] | None = {'action': action, 'error': 'EMPTY_ARTICLE_BODY', 'valid': False}
		else:
			cfg = opts or {}
			res = Mage2ProArticleLinter.lint(raw, title=str(cfg.get('title') or ''), post_number=int(cfg.get('post_number') or 1), genre=str(cfg.get('genre') or 'issues'))
			r = None if res['valid'] else {'action': action, 'error': 'ARTICLE_LINT_FAILED', 'lint': res, 'valid': False}
		return r
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :meth:`DiscourseArticleClient.accept_answer()`
	# @used-by :meth:`DiscourseArticleClient.create_topic()`
	# @used-by :meth:`DiscourseArticleClient.edit_post()`
	# @used-by :meth:`DiscourseArticleClient.reply()`
	def __request(self, action: str, method: str, path: str, payload: Mapping[str, Any]) -> dict[str, Any]:
		guard = self.__build_guard()
		try:
			with guard.authenticated_session(f'{self.__base_url}/session/current.json') as sess:
				self.__wait_origin(sess)
				expr = self.__build_fetch_expr(method, path, payload)
				raw_res = sess['eval'](expr, timeout_ms=15000, await_promise=True)
				r = self.__parse_eval_result(action, raw_res)
		except Exception as exc:
			r = {'action': action, 'error': str(exc), 'valid': False}
		return r
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :meth:`DiscourseArticleClient.__request()`
	def __wait_origin(self, sess: Mapping[str, Any], *, timeout_s: float=10.0) -> None:
		want = self.__expected_origin(self.__base_url)
		deadline, matched = (time.monotonic() + float(timeout_s), False)
		while not matched and time.monotonic() < deadline:
			try:
				res = sess['eval']('location.origin', timeout_ms=3000)
			except RuntimeError as exc:
				if not any((tok in str(exc).lower() for tok in self.__TRANSIENT_NAV_ERRORS)):
					raise
				res = None
			if isinstance(res, Mapping) and (not res.get('exceptionDetails')):
				matched = want == str(((res.get('result') or {}).get('value')) or '').rstrip('/').lower()
			if not matched:
				time.sleep(0.05)
		if not matched:
			raise RuntimeError(f'DISCOURSE_ORIGIN_TIMEOUT: expected {want}')
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :meth:`DiscourseArticleClient.__dispatch_cli()`
	# @used-by tests/161–180/168.py::T168::t6
	def accept_answer(self, post_id: int) -> dict[str, Any]:
		pid = int(post_id)
		return {'action': 'accept-answer', 'error': 'INVALID_POST_ID', 'valid': False} if 0 >= pid else self.__request('accept-answer', 'POST', '/solution/accept', {'id': pid})
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :meth:`DiscourseArticleClient.__dispatch_cli()`
	# @used-by tests/161–180/168.py::T168::t4
	# @used-by tests/161–180/168.py::T168::t6
	def create_topic(self, title: str, raw: str, *, opts: Mapping[str, Any] | None=None) -> dict[str, Any]:
		cfg = opts or {}
		clean_title = str(title or '').strip()
		if not clean_title:
			r: dict[str, Any] = {'action': 'create-topic', 'error': 'EMPTY_TOPIC_TITLE', 'valid': False}
		else:
			failed = self.__lint_or_fail('create-topic', raw, opts={'genre': cfg.get('genre', 'issues'), 'post_number': 1, 'title': clean_title})
			if None is not failed:
				r = failed
			else:
				payload: dict[str, Any] = {'category': int(cfg.get('category_id') or 7), 'raw': raw, 'title': clean_title}
				clean_tags = [str(t).strip() for t in (cfg.get('tags') or ()) if str(t).strip()]
				if clean_tags:
					payload['tags'] = clean_tags
				r = self.__request('create-topic', 'POST', '/posts.json', payload)
		return r
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :meth:`DiscourseArticleClient.__dispatch_cli()`
	# @used-by tests/161–180/168.py::T168::t4
	# @used-by tests/161–180/168.py::T168::t5
	def edit_post(self, post_id: int, raw: str, *, opts: Mapping[str, Any] | None=None) -> dict[str, Any]:
		cfg = opts or {}
		pn = cfg.get('post_number')
		failed = self.__lint_or_fail('edit-post', raw, opts={'genre': cfg.get('genre', 'issues'), 'post_number': 1 if None is pn else int(pn), 'title': cfg.get('title', '')})
		if None is not failed:
			r = failed
		else:
			pid = int(post_id)
			r = {'action': 'edit-post', 'error': 'INVALID_POST_ID', 'valid': False} if 0 >= pid else self.__request('edit-post', 'PUT', f'/posts/{pid}.json', {'post': {'raw': raw}})
		return r
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :meth:`DiscourseArticleClient.__dispatch_cli()`
	def lint(self, raw: str, *, title: str='', post_number: int=1, genre: str='issues') -> dict[str, Any]:
		return Mage2ProArticleLinter.lint(raw, title=title, post_number=post_number, genre=genre)
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :meth:`DiscourseArticleClient.__dispatch_cli()`
	# @used-by tests/161–180/168.py::T168::t4
	# @used-by tests/161–180/168.py::T168::t6
	# @used-by tests/161–180/168.py::T168::t7
	# @used-by tests/161–180/168.py::T168::t9
	def reply(self, topic_id: int, raw: str, *, opts: Mapping[str, Any] | None=None) -> dict[str, Any]:
		cfg = opts or {}
		pn = cfg.get('post_number')
		failed = self.__lint_or_fail('reply', raw, opts={'genre': cfg.get('genre', 'issues'), 'post_number': 2 if None is pn else int(pn)})
		if None is not failed:
			r = failed
		else:
			tid = int(topic_id)
			r = {'action': 'reply', 'error': 'INVALID_TOPIC_ID', 'valid': False} if 0 >= tid else self.__request('reply', 'POST', '/posts.json', {'raw': raw, 'topic_id': tid})
		return r
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :meth:`DiscourseArticleClient.__request()`
	@staticmethod
	def __build_fetch_expr(method: str, path: str, payload: Mapping[str, Any]) -> str:
		m_js, p_js, b_js = (json.dumps(method), json.dumps(path), json.dumps(dict(payload), ensure_ascii=False))
		return f"(async()=>{{const c=await fetch('/session/csrf.json',{{credentials:'same-origin',headers:{{'Accept':'application/json','X-Requested-With':'XMLHttpRequest'}}}});if(!c.ok)return {{errors:['CSRF HTTP '+c.status],ok:false,post_id:0,post_number:0,status:c.status,topic_id:0}};let cj={{}};try{{cj=await c.json();}}catch(_){{}}if(!cj||!cj.csrf)return {{errors:['Missing Discourse CSRF token'],ok:false,post_id:0,post_number:0,status:c.status,topic_id:0}};const res=await fetch({p_js},{{method:{m_js},credentials:'same-origin',headers:{{'Accept':'application/json','Content-Type':'application/json','X-CSRF-Token':cj.csrf,'X-Requested-With':'XMLHttpRequest'}},body:JSON.stringify({b_js})}});let d={{}};try{{d=await res.json();}}catch(_){{}}const p=d.post||d;return {{errors:Array.isArray(d.errors)?d.errors:[],ok:res.ok,post_id:p.id||0,post_number:p.post_number||0,status:res.status,topic_id:p.topic_id||d.topic_id||0}};}})()"
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :meth:`DiscourseArticleClient.execute_cli()`
	@staticmethod
	def __dispatch_cli(cli: DiscourseArticleClient, args: Any, raw: str) -> dict[str, Any]:
		act, pn = (str(getattr(args, 'action', '') or '').strip(), getattr(args, 'post_number', None))
		genre, title = (str(getattr(args, 'genre', 'issues') or 'issues'), str(getattr(args, 'title', '') or ''))
		table = {
			'accept-answer': lambda: cli.accept_answer(int(getattr(args, 'post_id', 0) or 0)),
			'create-topic': lambda: cli.create_topic(title, raw, opts={'category_id': int(getattr(args, 'category_id', 7) or 7), 'genre': genre, 'tags': tuple(getattr(args, 'tag', None) or ())}),
			'edit-post': lambda: cli.edit_post(int(getattr(args, 'post_id', 0) or 0), raw, opts={'genre': genre, 'post_number': pn, 'title': title}),
			'lint': lambda: cli.lint(raw, title=title, post_number=1 if None is pn else int(pn), genre=genre),
			'reply': lambda: cli.reply(int(getattr(args, 'topic_id', 0) or 0), raw, opts={'genre': genre, 'post_number': pn}),
		}
		fn = table.get(act)
		return fn() if None is not fn else {'action': act, 'error': f'UNSUPPORTED_DISCOURSE_ACTION: {act!r}', 'valid': False}
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :meth:`DiscourseArticleClient.__wait_origin()`
	@staticmethod
	def __expected_origin(base_url: str) -> str:
		parsed = urlsplit(base_url)
		scheme, host, port = (parsed.scheme.lower(), (parsed.hostname or '').lower(), parsed.port)
		omit_port = None is port or ('https' == scheme and 443 == port) or ('http' == scheme and 80 == port)
		return f'{scheme}://{host}' if omit_port else f'{scheme}://{host}:{port}'
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :meth:`DiscourseArticleClient.__parse_eval_result()`
	@staticmethod
	def __format_exception(exc_details: Mapping[str, Any]) -> str:
		exc_obj = exc_details.get('exception') if isinstance(exc_details.get('exception'), Mapping) else {}
		desc = str(exc_obj.get('description') or exc_details.get('text') or 'Runtime.evaluate exception').strip()
		return f'DISCOURSE_JS_EXCEPTION: {desc[:300]}'
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :meth:`DiscourseArticleClient.__request()`
	@classmethod
	def __parse_eval_result(cls, action: str, raw_res: Any) -> dict[str, Any]:
		exc = raw_res.get('exceptionDetails') if isinstance(raw_res, Mapping) else None
		val = ((raw_res or {}).get('result') or {}).get('value') if isinstance(raw_res, Mapping) else None
		if isinstance(exc, Mapping):
			r: dict[str, Any] = {'action': action, 'error': cls.__format_exception(exc), 'valid': False}
		elif not isinstance(val, Mapping):
			r = {'action': action, 'error': 'DISCOURSE_EMPTY_EVAL_RESULT', 'valid': False}
		else:
			ok = bool(val.get('ok'))
			r = {'action': action, 'errors': list(val.get('errors') or []), 'ok': ok, 'post_id': int(val.get('post_id') or 0), 'post_number': int(val.get('post_number') or 0), 'status': int(val.get('status') or 0), 'topic_id': int(val.get('topic_id') or 0), 'valid': ok}
		return r
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_discourse_article()`
	# @used-by tests/161–180/168.py::T168::t9
	@classmethod
	def execute_cli(cls, args: Any) -> dict[str, Any]:
		bf = getattr(args, 'body_file', None)
		raw_bytes = dfh_load_operation_input(args, bf) if None is not bf else b''
		cli = cls(getattr(args, 'project', None) or Path('.'), base_url=str(getattr(args, 'base_url', 'https://mage2.pro') or 'https://mage2.pro'), session_id=str(getattr(args, 'session_id', 'chrome-default') or 'chrome-default'))
		res = cls.__dispatch_cli(cli, args, raw_bytes.decode('utf-8-sig'))
		return dfh_consume_scratch_input(args, bf, raw_bytes, res) if None is not bf and res.get('valid') else res