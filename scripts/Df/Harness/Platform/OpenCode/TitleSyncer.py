# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from Df.Harness.lib.oc_db import dfh_oc_paths
from Df.Harness.lib.runtime_conversations import OPENCODE_SESSION_RE
from Df.Harness.lib.shadow_hooks import SHADOW_TITLE_HOOK
from Df.Harness.lib.trace_common import dfh_open_readonly_sqlite
import base64
import json
import sqlite3
import urllib.error
import urllib.request
# 2026-12-12 "Implement OpenCode review provenance and platform adapter modules": https://github.com/dmitry-ai/harness/issues/689
_LOOPBACK_HOSTS = frozenset({'127.0.0.1', '::1', 'localhost'})
class TitleSyncer:
	# @used-by :func:`Df.Harness.lib.completion_core._run_ag_title_sync()`
	# @used-by :func:`agent_tools.platforms.opencode.update_conversation_title()`
	def __init__(self, conversation_id: str, title: str, *, backend=None, instance=None, paths=None, timeout: float=2.0, _ops: dict[str, Any] | None=None) -> None:
		self.__conversation_id = conversation_id
		self.__title = title
		self.__backend = backend
		self.__instance = instance
		self.__paths = paths
		self.__timeout = timeout
		self.__ops = _ops or {}
	# @used-by :meth:`TitleSyncer.__sync_live()`
	def __patch_service(self, svc: dict[str, Any], cid: str, clean_title: str, db_title: str | None) -> dict[str, Any]:
		base_url = str(svc.get('url') or '').strip().rstrip('/')
		parsed = urlparse(base_url)
		if parsed.scheme not in ('http', 'https') or (parsed.hostname or '').lower() not in _LOOPBACK_HOSTS:
			r: dict[str, Any] = {'changed': False, 'conversation_id': cid, 'reason': 'non_loopback_url', 'synced': False, 'title': clean_title}
		else:
			ok, err = self.__send_patch(f'{base_url}/api/session/{cid}', clean_title, str(svc.get('password') or ''))
			if ok:
				r = {'changed': True, 'conversation_id': cid, 'previous_title': db_title or '', 'service_pid': svc.get('pid'), 'synced': True, 'title': clean_title}
			else:
				r = {'changed': False, 'conversation_id': cid, 'error': err, 'reason': 'http_error', 'synced': False, 'title': clean_title}
		return r
	# @used-by :meth:`TitleSyncer.__sync_live()`
	@staticmethod
	def __read_db_title(db_path: Path | None, cid: str) -> str | None:
		r: str | None = None
		if None is not db_path and db_path.is_file():
			try:
				with dfh_open_readonly_sqlite(db_path) as conn:
					row = conn.execute('SELECT title FROM session_v2 WHERE id=?', (cid,)).fetchone()
					r = str(row[0]) if row and None is not row[0] else None
			except sqlite3.Error:
				r = None
		return r
	# @used-by :meth:`TitleSyncer.__sync_live()`
	@staticmethod
	def __read_service_json(service_path: Path | None) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if None is not service_path and service_path.is_file():
			try:
				parsed = json.loads(service_path.read_text(encoding='utf-8-sig'))
				if isinstance(parsed, dict) and parsed.get('url'):
					r = parsed
			except (OSError, ValueError):
				r = None
		return r
	# @used-by :meth:`TitleSyncer.__patch_service()`
	def __send_patch(self, url: str, clean_title: str, password: str) -> tuple[bool, str]:
		payload = json.dumps({'title': clean_title}, ensure_ascii=False).encode('utf-8')
		headers = {'content-type': 'application/json'}
		if password:
			token = base64.b64encode(f'opencode:{password}'.encode('utf-8')).decode('ascii')
			headers['authorization'] = f'Basic {token}'
		req = urllib.request.Request(url, data=payload, method='PATCH', headers=headers)
		opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
		try:
			with opener.open(req, timeout=self.__timeout) as resp:
				status = getattr(resp, 'status', 200)
			r = (True, '') if status in (200, 204) else (False, f'HTTP {status}')
		except (OSError, ValueError, urllib.error.URLError) as exc:
			r = (False, str(exc))
		return r
	# @used-by :meth:`TitleSyncer.run()`
	def __sync_live(self, cid: str, clean_title: str) -> dict[str, Any]:
		resolved = self.__paths or dfh_oc_paths(backend=self.__backend, instance=self.__instance, conversation_id=cid, settings_fn=self.__ops.get('settings'))
		db_p = Path(resolved['db_path']) if resolved.get('db_path') else None
		db_title = self.__read_db_title(db_p, cid)
		if db_title == clean_title:
			r: dict[str, Any] = {'changed': False, 'conversation_id': cid, 'reason': 'already_up_to_date', 'synced': True, 'title': clean_title}
		else:
			svc_p = Path(resolved['service_json']) if resolved.get('service_json') else None
			svc = self.__read_service_json(svc_p)
			r = {'changed': False, 'conversation_id': cid, 'reason': 'service_unavailable', 'synced': False, 'title': clean_title} if None is svc else self.__patch_service(svc, cid, clean_title, db_title)
		return r
	# @used-by :func:`Df.Harness.lib.completion_core._run_ag_title_sync()`
	# @used-by :func:`agent_tools.platforms.opencode.update_conversation_title()`
	def run(self) -> dict[str, Any]:
		hook = SHADOW_TITLE_HOOK[0]
		if None is not hook:
			r = hook(self.__conversation_id, self.__title, backend=self.__backend, instance=self.__instance, paths=self.__paths, timeout=self.__timeout)
		else:
			cid = str(self.__conversation_id or '').strip()
			clean_title = str(self.__title or '').strip()
			if not OPENCODE_SESSION_RE.fullmatch(cid):
				raise ValueError('Exact native OpenCode session ID (ses_*) required')
			if not clean_title:
				raise ValueError('Nonempty conversation title required')
			r = self.__sync_live(cid, clean_title)
		return r
