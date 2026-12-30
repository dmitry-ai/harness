# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
import re
# 2026-12-30
# "Validate non-PHP @used-by paths and plugin @see entries in PHP Xref Syncer":
# https://github.com/dmitry-ai/harness/issues/1388
class PhpDocPolicy:
	__DI_XML_RE = re.compile(r'(?:^|/)etc/(?:[^/\s]+/)?di\.xml(?:[#?:]|$)', re.I)
	__GH_BLOB_LINE_RE = re.compile(r'^https?://github\.com/[^/\s]+/[^/\s]+/blob/[^#\s]+#L\d+', re.I)
	__NON_PHP_EXT_RE = re.compile(r'\.(?:css|csv|html|js|less|phtml|xml)(?:[#?:]|$)', re.I)
	__TAG_PATH_RE = re.compile(r'(?:^|\s)@(see|used-by)\s+([^\n@]+?)(?=\s+@[A-Za-z_-]+|\s*$)')
	__VALID_MAGENTO_ROOT_RE = re.compile(r'^(?:[a-z0-9.-]+\.[a-z]{2,}:\s*)?(?:app/code/|app/design/|vendor/)', re.I)
	# 2026-12-30
	# "Validate non-PHP @used-by paths and plugin @see entries in PHP Xref Syncer":
	# https://github.com/dmitry-ai/harness/issues/1388
	# @used-by :meth:`PhpDocPolicy.__collect_bad_non_php()`
	@classmethod
	def is_bad_non_php_ref(cls, tag: str, val: str, is_plugin: bool) -> bool:
		s = val.strip()
		toks = s.split()
		if not toks or (not any((None is not cls.__NON_PHP_EXT_RE.search(t) for t in toks))):
			r = False
		elif 'see' == tag and cls.__is_allowed_see_ref(s, toks):
			r = False
		elif is_plugin and 'used-by' == tag and any((None is not cls.__DI_XML_RE.search(t) for t in toks)):
			r = True
		else:
			r = None is cls.__GH_BLOB_LINE_RE.match(s) and None is cls.__VALID_MAGENTO_ROOT_RE.match(s)
		return r
	# 2026-12-30
	# "Validate non-PHP @used-by paths and plugin @see entries in PHP Xref Syncer":
	# https://github.com/dmitry-ai/harness/issues/1388
	# @used-by :meth:`Df.Harness.Xref.Php.Syncer.Syncer.check_file_local()`
	@staticmethod
	def is_plugin_see_method(rel_posix: str, qn: str, hdr: dict) -> bool:
		r = False
		if hdr['see'] and '.' in qn and '/plugin/' in f"/{rel_posix.replace(chr(92), '/').lower()}":
			m_name = qn.rsplit('.', 1)[-1]
			for pfx in ('after', 'around', 'before'):
				if m_name.startswith(pfx) and len(m_name) > len(pfx) and m_name[len(pfx)].isupper():
					r = True
					break
		return r
	# 2026-12-30
	# "Validate non-PHP @used-by paths and plugin @see entries in PHP Xref Syncer":
	# https://github.com/dmitry-ai/harness/issues/1388
	# @used-by :meth:`Df.Harness.Xref.Php.Syncer.Syncer.check_file_local()`
	@classmethod
	def ratchet_non_php_used_by(cls, rel_posix: str, lines: list[str], baseline_source: str | None, strict_existing: bool) -> list[str]:
		is_plugin = '/plugin/' in f"/{rel_posix.replace(chr(92), '/').lower()}"
		base_counts: dict[str, int] = {}
		if (not strict_existing) and None is not baseline_source:
			for _, key in cls.__collect_bad_non_php(baseline_source.splitlines(), is_plugin):
				base_counts[key] = base_counts.get(key, 0) + 1
		seen: dict[str, int] = {}
		errs: list[str] = []
		for ln, key in cls.__collect_bad_non_php(lines, is_plugin):
			seen[key] = seen.get(key, 0) + 1
			if seen[key] > base_counts.get(key, 0):
				errs.append(f'XREF: {rel_posix}:{ln} invalid non-PHP PHPDoc ref {key!r}; use GitHub blob URL with #L<n> or Magento-root path (vendor/..., app/code/..., app/design/...), and use @see (not @used-by ...di.xml) on Magento plugins')
		return errs
	# 2026-12-30
	# "Validate non-PHP @used-by paths and plugin @see entries in PHP Xref Syncer":
	# https://github.com/dmitry-ai/harness/issues/1388
	# @used-by :meth:`PhpDocPolicy.ratchet_non_php_used_by()`
	@classmethod
	def __collect_bad_non_php(cls, lines: list[str], is_plugin: bool) -> list[tuple[int, str]]:
		out: list[tuple[int, str]] = []
		in_doc = False
		for idx, raw in enumerate(lines):
			seg, in_doc = cls.__docblock_slice(raw.strip(), in_doc)
			if None is not seg:
				for m in cls.__TAG_PATH_RE.finditer(seg):
					tag, val = (m.group(1).lower(), m.group(2).strip())
					if cls.is_bad_non_php_ref(tag, val, is_plugin):
						out.append((idx + 1, f'@{tag} {val}'))
		return out
	# 2026-12-30
	# "Validate non-PHP @used-by paths and plugin @see entries in PHP Xref Syncer":
	# https://github.com/dmitry-ai/harness/issues/1388
	# @used-by :meth:`PhpDocPolicy.__collect_bad_non_php()`
	@staticmethod
	def __docblock_slice(st: str, in_doc: bool) -> tuple[str | None, bool]:
		seg: str | None = None
		nxt = in_doc
		if not in_doc:
			if st.startswith('/**') and (not st.startswith('/***')) and (not st.startswith('/**/')):
				body = st[3:]
				if '*/' in body:
					seg = body.split('*/', 1)[0].strip().lstrip('*').strip()
				else:
					seg, nxt = (body.strip().lstrip('*').strip(), True)
		else:
			if '*/' in st:
				seg, nxt = (st.split('*/', 1)[0].strip().lstrip('*').strip(), False)
			else:
				seg = st.lstrip('*').strip()
		return (seg, nxt)
	# 2026-12-30
	# "Validate non-PHP @used-by paths and plugin @see entries in PHP Xref Syncer":
	# https://github.com/dmitry-ai/harness/issues/1388
	# @used-by :meth:`PhpDocPolicy.is_bad_non_php_ref()`
	@classmethod
	def __is_allowed_see_ref(cls, s: str, toks: list[str]) -> bool:
		low = s.lower()
		first = toks[0]
		is_ext_url = low.startswith(('http://', 'https://')) and 'github.com/' not in low
		is_php_sym = first.startswith('\\') or '::' in first
		is_non_path_prose = None is cls.__NON_PHP_EXT_RE.search(first) and (not cls.__VALID_MAGENTO_ROOT_RE.match(s)) and (not first.endswith(':'))
		return is_ext_url or is_php_sym or is_non_path_prose