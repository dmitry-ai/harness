# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Add ObservationLoadStrategy for saved error-probe metadata verification": https://github.com/dmitry-ai/harness/issues/634
from __future__ import annotations
from pathlib import Path
from typing import override
from urllib.parse import unquote
from Df.Harness.Analysis.JsonPointer import JsonPointer
from Df.Harness.Analysis.ObservationHtmlResolver import ObservationHtmlResolver
from Df.Harness.Analysis.ObservationLoadStrategy import ObservationLoadStrategy
import json
_HTML_CTYPES = ('text/html', 'application/xhtml+xml')
_MD_CTYPES = ('text/markdown', 'text/x-markdown')
class ContentObservationStrategy(ObservationLoadStrategy):
	# @used-by :meth:`ContentObservationStrategy.load()`
	@staticmethod
	def __load_html(obs_dir: Path, body: bytes, meta: dict, raw_str: str, frag: str, *, need_sections: bool, extract_fn, is_markdown: bool) -> dict:
		data = ObservationHtmlResolver(obs_dir, body, meta, need_sections=bool(need_sections or frag), extract_fn=extract_fn).resolve()
		r: dict = {'kind': 'html', 'data': data, 'raw': raw_str, 'fragment': frag, 'meta': meta, 'challenge_checked': True}
		if is_markdown:
			r['is_markdown'] = True
		return r
	# @used-by :meth:`Df.Harness.Analysis.ObservationContentLoader.ObservationContentLoader.load()`
	# @see :meth:`Df.Harness.Analysis.ObservationLoadStrategy.ObservationLoadStrategy.load()`
	@override
	def load(self, obs_dir: Path, meta: dict, *, fragment: str='', need_sections: bool=True, extract_fn=None) -> dict:
		body = (obs_dir / 'response.bin').read_bytes()
		charset = meta.get('charset') or 'utf-8'
		ct_low = (meta.get('content_type') or '').split(';', 1)[0].strip().lower()
		raw_str, frag = (body.decode(charset, errors='replace'), unquote(fragment))
		if ct_low in _HTML_CTYPES + _MD_CTYPES:
			r = self.__load_html(obs_dir, body, meta, raw_str, frag, need_sections=need_sections, extract_fn=extract_fn, is_markdown=ct_low in _MD_CTYPES)
		elif 'application/json' == ct_low or ct_low.endswith('+json'):
			value = JsonPointer(json.loads(raw_str), fragment).resolve()
			r = {'kind': 'json', 'text': value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2), 'fragment': frag, 'meta': meta}
		elif fragment:
			raise ValueError('This source format does not support a verified fragment locator')
		else:
			r = {'kind': 'text', 'text': raw_str, 'fragment': frag, 'meta': meta}
		return r
