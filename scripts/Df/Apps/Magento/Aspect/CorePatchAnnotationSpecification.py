# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Aspect.GitignoreHygieneSpecification import GitignoreHygieneSpecification
from Df.Apps.Magento.Aspect.LayeredCommentProjector import LayeredCommentProjector
from Df.Apps.Magento.Aspect.MagentoCommentDiffSpecification import MagentoCommentDiffSpecification
from Df.Apps.Magento.Common.CleanCoreReferenceProvider import CleanCoreReferenceProvider
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.VendorPathClassifier import VendorPathClassifier
from Df.Apps.Magento.Common.WinAdaptationCatalog import WinAdaptationCatalog
import difflib
import re
# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
class CorePatchAnnotationSpecification:
	BINARY_SUFFIXES = frozenset({'.avif', '.bmp', '.eot', '.gif', '.gz', '.ico', '.jpeg', '.jpg', '.otf', '.pdf', '.png', '.tar', '.ttf', '.webp', '.woff', '.woff2', '.zip'})
	__BARE_PHP_OPEN_RE = re.compile(r'^<\?(?:php)?$', re.IGNORECASE)
	__CMT_PREFIX_RE = re.compile(r'^(?:/\*+|<!--|//|\*+|#|;)\s*')
	__CMT_SUFFIX_RE = re.compile(r'\s*(?:\*/|-->)$')
	__DATE_RE = re.compile(r'\b20\d{2}-\d{2}-\d{2}\b')
	__DECL_OR_CLOSE_RE = re.compile(r'^(?:[}\])]|</|(?:abstract\s+|final\s+)?(?:class|interface|trait|enum)\b|(?:public|protected|private|static)\s+function\b|function\b)')
	__LETTER_RE = re.compile(r'[^\W\d_]')
	# 2026-12-29
	# "Align LayeredCommentProjector and CorePatchAnnotationSpecification precision with MagentoCommentDiffSpecification":
	# https://github.com/dmitry-ai/harness/issues/1227
	__PREAMBLE_RE = re.compile(r'^(?:<\?php\b|<\?xml\b|#!|declare\s*\(|namespace\b|use\b|[\'"]use strict[\'"]\s*;?)', re.IGNORECASE)
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`CorePatchAnnotationSpecification.classify_store_diff()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.__validate_code_file()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.audit_repository()`
	# @used-by tests/101–120/104.py::T104::t7
	# @used-by tests/121–140/127.py::T127::t2
	# @used-by tests/121–140/127.py::T127::t3
	# @used-by tests/121–140/127.py::T127::t4
	# @used-by tests/81–100/100.py::T100::t16
	# @used-by tests/81–100/100.py::T100::t18
	# @used-by tests/81–100/100.py::T100::t3
	# @used-by tests/81–100/100.py::T100::t4
	# @used-by tests/81–100/100.py::T100::t5
	# @used-by tests/81–100/100.py::T100::t6
	# @used-by tests/81–100/100.py::T100::t8
	def __init__(self, reference_provider: CleanCoreReferenceProvider | None=None) -> None:
		self.__ref = reference_provider
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`CorePatchAnnotationSpecification.audit_repository()`
	def __audit_file(self, store: Path, rel: str, errs: list[str]) -> bool:
		ref_ok, clean_b, ver = self.__resolve_clean(rel)
		if not ref_ok:
			errs.append(f"MAGENTO-2: CLEAN_REFERENCE_MISSING ({ver}) — cannot verify clean baseline for '{rel}'")
			r = False
		else:
			raw = (store / rel).read_bytes()
			if None is clean_b:
				errs.extend(self.__audit_unmatched_or_added(rel, raw))
			elif not self.__bytes_match(rel, raw, clean_b):
				errs.extend(self.__validate_modified(rel, raw, clean_b))
			r = True
		return r
	# 2026-12-29
	# "Align LayeredCommentProjector and CorePatchAnnotationSpecification precision with MagentoCommentDiffSpecification":
	# https://github.com/dmitry-ai/harness/issues/1227
	# @used-by :meth:`CorePatchAnnotationSpecification.__audit_file()`
	def __audit_unmatched_or_added(self, rel: str, raw: bytes) -> tuple[str, ...]:
		parts = rel.lower().split('/')
		pkg = f'{parts[1]}/{parts[2]}' if 3 <= len(parts) and 'vendor' == parts[0] else ''
		unmatched_3p = bool(pkg) and None is not self.__ref and hasattr(self.__ref, 'is_package_version_matched') and (not self.__ref.is_package_version_matched(pkg))
		if unmatched_3p:
			if self.__is_comment_incapable(rel, raw):
				r: tuple[str, ...] = ()
			else:
				_, cur_cmt = LayeredCommentProjector.build_line_maps(rel, raw.decode('utf-8'))
				err = self.__check_provenance(rel, 1, [c for c in cur_cmt if c])
				r = (err,) if None is not err else ()
		else:
			r = self.__check_new_patch_bytes(rel, raw)
		return r
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`CorePatchAnnotationSpecification.__audit_file()`
	# @used-by :meth:`CorePatchAnnotationSpecification.__validate_added()`
	# @used-by :meth:`CorePatchAnnotationSpecification.__validate_modified()`
	# @used-by :meth:`CorePatchAnnotationSpecification.classify_store_diff()`
	def __resolve_clean(self, rel: str) -> tuple[bool, bytes | None, str]:
		ver = str(getattr(self.__ref, 'core_version', '') or 'unknown')
		has_ref = None is not self.__ref and (self.__ref.has_reference_source() if hasattr(self.__ref, 'has_reference_source') else True)
		if not has_ref or None is self.__ref:
			r: tuple[bool, bytes | None, str] = (False, None, ver)
		else:
			try:
				res = self.__ref.resolve(rel)
				raw = res.get('bytes') if res.get('found') and isinstance(res.get('bytes'), bytes) else None
				r = (True, raw, ver)
			except (OSError, ValueError):
				r = (False, None, ver)
		return r
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`CorePatchAnnotationSpecification.validate_staged()`
	def __validate_added(self, rel: str, staged_bytes: bytes) -> tuple[str, ...]:
		ref_ok, clean_b, ver = self.__resolve_clean(rel)
		if not ref_ok:
			r: tuple[str, ...] = (f"MAGENTO-2: CLEAN_REFERENCE_MISSING ({ver}) — cannot verify Commit-1 baseline for '{rel}'",)
		elif None is clean_b:
			r = self.__check_new_patch_bytes(rel, staged_bytes)
		elif self.__bytes_match(rel, staged_bytes, clean_b):
			r = ()
		elif self.__is_utf8_text(rel, staged_bytes) and self.__is_utf8_text(rel, clean_b) and WinAdaptationCatalog.matches_canonical_adaptation(rel, (cand := staged_bytes.decode('utf-8')), clean_text=(clean := clean_b.decode('utf-8'))):
			r = self.__check_hunks(rel, clean, cand)
		else:
			r = (f"MAGENTO-2: Newly added core/vendor file '{rel}' (Commit 1) must match clean Magento reference byte-for-byte before applying modifications in Commit 2",)
		return r
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`CorePatchAnnotationSpecification.__audit_file()`
	# @used-by :meth:`CorePatchAnnotationSpecification.__classify_against_clean()`
	# @used-by :meth:`CorePatchAnnotationSpecification.validate_staged()`
	def __validate_modified(self, rel: str, staged_bytes: bytes, head_bytes: bytes | None) -> tuple[str, ...]:
		ref_ok, clean_b, _ = self.__resolve_clean(rel) if None is not self.__ref else (False, None, '')
		base_b = head_bytes if None is not head_bytes else clean_b
		if (ref_ok and None is not clean_b and self.__bytes_match(rel, staged_bytes, clean_b)) or self.__is_comment_incapable(rel, staged_bytes) or (None is not base_b and (not self.__is_utf8_text(rel, base_b))):
			r: tuple[str, ...] = ()
		else:
			r = self.__check_hunks(rel, '' if None is base_b else base_b.decode('utf-8'), staged_bytes.decode('utf-8'))
		return r
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.audit_repository()`
	# @used-by tests/121–140/127.py::T127::t4
	def audit_repository(self, store_root: Path | str, config: MagentoProjectConfig) -> dict[str, Any]:
		store, clf = (Path(store_root).resolve(), VendorPathClassifier(config))
		gi = store / '.gitignore'
		gi_txt = gi.read_text(encoding='utf-8', errors='replace') if gi.is_file() else ''
		gi_errs = GitignoreHygieneSpecification.validate(gi_txt, clf)
		patch_errs, checked = ([], [])
		for rel in sorted(GitignoreHygieneSpecification.whitelist_paths(gi_txt).values()):
			if GitignoreHygieneSpecification.is_governed_path(rel, clf.classify(rel)['classification']) and (store / rel).is_file():
				checked.append(rel)
				if not self.__audit_file(store, rel, patch_errs):
					break
		p_tup = tuple(patch_errs)
		return {'checked_files': tuple(checked), 'gitignore_violations': gi_errs, 'patch_violations': p_tup, 'store_root': store.as_posix(), 'valid': (not gi_errs) and (not p_tup), 'violations': (*gi_errs, *p_tup)}
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.__validate_code_file()`
	# @used-by tests/101–120/104.py::T104::t7
	# @used-by tests/121–140/127.py::T127::t2
	# @used-by tests/121–140/127.py::T127::t3
	# @used-by tests/81–100/100.py::T100::t16
	# @used-by tests/81–100/100.py::T100::t18
	# @used-by tests/81–100/100.py::T100::t3
	# @used-by tests/81–100/100.py::T100::t4
	# @used-by tests/81–100/100.py::T100::t5
	# @used-by tests/81–100/100.py::T100::t6
	# @used-by tests/81–100/100.py::T100::t8
	def validate_staged(self, rel_path: str, staged_bytes: bytes, *, head_bytes: bytes | None=None, status: str='') -> tuple[str, ...]:
		eff = status.strip().upper() if status else ('A' if None is head_bytes else 'M')
		return self.__validate_added(rel_path, staged_bytes) if 'A' == eff else self.__validate_modified(rel_path, staged_bytes, head_bytes)
	# 2026-12-29
	# "Delegate Magento clean-core and upstream-patch TDD exemptions via AppRegistry and index-only staged checks":
	# https://github.com/dmitry-ai/harness/issues/1228
	# @used-by :meth:`CorePatchAnnotationSpecification.classify_store_diff()`
	def __classify_against_clean(self, rel: str, clean_b: bytes, diff: tuple[str | None, str]) -> str | None:
		old_text, new_text = diff
		raw_b = new_text.encode('utf-8')
		if self.__bytes_match(rel, raw_b, clean_b):
			r: str | None = 'clean_core_restore'
		elif not self.__validate_modified(rel, raw_b, old_text.encode('utf-8') if None is not old_text else clean_b):
			r = 'upstream_core_patch'
		else:
			r = None
		return r
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`CorePatchAnnotationSpecification.__hunk_violation()`
	@classmethod
	def __adjacent_comments(cls, cur_code: list[str], cur_cmt: list[str], s_ln: int) -> list[str]:
		k, cmts = (s_ln - 1, [])
		while 0 <= k and '' == cur_code[k]:
			cmts.append(cur_cmt[k])
			k -= 1
		# 2026-12-29
		# "Align LayeredCommentProjector and CorePatchAnnotationSpecification precision with MagentoCommentDiffSpecification":
		# https://github.com/dmitry-ai/harness/issues/1227
		if (not any(cmts)) and (not cur_cmt[s_ln]):
			cmts = cls.__statement_head_comments(cur_code, cur_cmt, k)
		else:
			cmts.reverse()
		cmts.append(cur_cmt[s_ln])
		if cls.__BARE_PHP_OPEN_RE.match(cur_code[s_ln]):
			f = s_ln + 1
			while f < len(cur_code) and '' == cur_code[f]:
				cmts.append(cur_cmt[f])
				f += 1
		return cmts
	# 2026-12-29
	# "Align LayeredCommentProjector and CorePatchAnnotationSpecification precision with MagentoCommentDiffSpecification":
	# https://github.com/dmitry-ai/harness/issues/1227
	# @used-by :meth:`CorePatchAnnotationSpecification.__adjacent_comments()`
	@staticmethod
	def __statement_head_comments(cur_code: list[str], cur_cmt: list[str], k: int) -> list[str]:
		steps, out = (0, [])
		while 0 <= k and 4 > steps and cur_code[k] and (not cur_code[k].endswith((';', '{', '}', ':', '/>', '>'))):
			if cur_cmt[k]:
				out.append(cur_cmt[k])
			k, steps = (k - 1, steps + 1)
			while 0 <= k and '' == cur_code[k]:
				if cur_cmt[k]:
					out.append(cur_cmt[k])
				k -= 1
		out.reverse()
		return out
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`CorePatchAnnotationSpecification.__audit_file()`
	# @used-by :meth:`CorePatchAnnotationSpecification.__classify_against_clean()`
	# @used-by :meth:`CorePatchAnnotationSpecification.__validate_added()`
	# @used-by :meth:`CorePatchAnnotationSpecification.__validate_modified()`
	@classmethod
	def __bytes_match(cls, rel: str, raw_a: bytes, raw_b: bytes) -> bool:
		return raw_a == raw_b if cls.__is_binary(rel, raw_a) or cls.__is_binary(rel, raw_b) else raw_a.replace(b'\r\n', b'\n').replace(b'\r', b'\n') == raw_b.replace(b'\r\n', b'\n').replace(b'\r', b'\n')
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`CorePatchAnnotationSpecification.__check_new_patch_bytes()`
	# @used-by :meth:`CorePatchAnnotationSpecification.__validate_added()`
	# @used-by :meth:`CorePatchAnnotationSpecification.__validate_modified()`
	@classmethod
	def __check_hunks(cls, rel: str, base_txt: str, cur_txt: str) -> tuple[str, ...]:
		base_ne = [ln for ln in LayeredCommentProjector.build_line_maps(rel, base_txt)[0] if ln]
		cur_code, cur_cmt = LayeredCommentProjector.build_line_maps(rel, cur_txt)
		cur_pairs = [(idx, ln) for idx, ln in enumerate(cur_code) if ln]
		cur_ne = [ln for _, ln in cur_pairs]
		if base_ne == cur_ne:
			# 2026-12-29
			# "Align LayeredCommentProjector and CorePatchAnnotationSpecification precision with MagentoCommentDiffSpecification":
			# https://github.com/dmitry-ai/harness/issues/1227
			same_lf = base_txt.replace('\r\n', '\n').replace('\r', '\n') == cur_txt.replace('\r\n', '\n').replace('\r', '\n')
			r: tuple[str, ...] = () if same_lf or MagentoCommentDiffSpecification.is_comment_only(rel, base_txt, cur_txt) else (f"MAGENTO-2: Comment-only equivalence check rejected diff in '{rel}'",)
		elif not base_ne:
			err = cls.__check_new_file_header(rel, cur_code, cur_cmt)
			r = (err,) if None is not err else ()
		else:
			r = tuple((e for h in cls.__merged_hunks(base_ne, cur_ne) if None is not (e := cls.__hunk_violation(rel, (cur_code, cur_cmt, cur_pairs), h))))
		return r
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`CorePatchAnnotationSpecification.__check_hunks()`
	@classmethod
	def __check_new_file_header(cls, rel: str, cur_code: list[str], cur_cmt: list[str]) -> str | None:
		cmts: list[str] = []
		for code_ln, cmt_ln in zip(cur_code, cur_cmt):
			if cmt_ln:
				cmts.append(cmt_ln)
			if code_ln and (not cls.__PREAMBLE_RE.match(code_ln)):
				break
		return cls.__check_provenance(rel, 1, cmts)
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`CorePatchAnnotationSpecification.__audit_unmatched_or_added()`
	# @used-by :meth:`CorePatchAnnotationSpecification.__validate_added()`
	@classmethod
	def __check_new_patch_bytes(cls, rel: str, raw: bytes) -> tuple[str, ...]:
		return () if cls.__is_comment_incapable(rel, raw) else cls.__check_hunks(rel, '', raw.decode('utf-8'))
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`CorePatchAnnotationSpecification.__audit_unmatched_or_added()`
	# @used-by :meth:`CorePatchAnnotationSpecification.__check_new_file_header()`
	# @used-by :meth:`CorePatchAnnotationSpecification.__hunk_violation()`
	@classmethod
	def __check_provenance(cls, rel: str, lineno: int, cmt_lines: list[str]) -> str | None:
		cleaned = '\n'.join((cls.__CMT_SUFFIX_RE.sub('', cls.__CMT_PREFIX_RE.sub('', ln.strip())).strip() for ln in cmt_lines if ln.strip()))
		rem = cls.__DATE_RE.sub('', GitignoreHygieneSpecification.URL_RE.sub('', cleaned))
		if (None is cls.__DATE_RE.search(cleaned)) or (None is GitignoreHygieneSpecification.URL_RE.search(cleaned)) or (None is cls.__LETTER_RE.search(rem)):
			r: str | None = f"MAGENTO-2: Modified core/vendor hunk at '{rel}':L{lineno} lacks provenance comment (YYYY-MM-DD, author/origin, https:// URL)"
		elif GitignoreHygieneSpecification.SEC_TAG_RE.search(rem) and (None is GitignoreHygieneSpecification.REMOVAL_VER_RE.search(cleaned)):
			r = f"MAGENTO-2: Security-patch hunk at '{rel}':L{lineno} lacks Magento removal version (>= 2.x)"
		else:
			r = None
		return r
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`CorePatchAnnotationSpecification.__check_hunks()`
	@classmethod
	def __hunk_violation(cls, rel: str, cur_view: tuple[list[str], list[str], list[tuple[int, str]]], hunk: tuple[int, int]) -> str | None:
		cur_code, cur_cmt, cur_pairs = cur_view
		j1, j2 = hunk
		if j1 < j2:
			s_ln = cur_pairs[j1][0]
			cmts, lineno = (cls.__adjacent_comments(cur_code, cur_cmt, s_ln), s_ln + 1)
		else:
			prev_ln = cur_pairs[j1 - 1][0] if 0 < j1 else -1
			next_ln = cur_pairs[j1][0] if j1 < len(cur_pairs) else len(cur_code)
			cmts, lineno = ([cur_cmt[k] for k in range(prev_ln + 1, next_ln) if cur_cmt[k]], max(1, prev_ln + 2))
		return cls.__check_provenance(rel, lineno, cmts)
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`CorePatchAnnotationSpecification.__bytes_match()`
	# @used-by :meth:`CorePatchAnnotationSpecification.__is_utf8_text()`
	@classmethod
	def __is_binary(cls, rel: str, raw: bytes) -> bool:
		return Path(rel).suffix.lower() in cls.BINARY_SUFFIXES or b'\x00' in raw[:8192]
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`CorePatchAnnotationSpecification.__audit_unmatched_or_added()`
	# @used-by :meth:`CorePatchAnnotationSpecification.__check_new_patch_bytes()`
	# @used-by :meth:`CorePatchAnnotationSpecification.__validate_modified()`
	@classmethod
	def __is_comment_incapable(cls, rel: str, raw: bytes) -> bool:
		return (not cls.__is_utf8_text(rel, raw)) or (not LayeredCommentProjector.supports_comments(rel, raw.decode('utf-8')))
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`CorePatchAnnotationSpecification.__is_comment_incapable()`
	# @used-by :meth:`CorePatchAnnotationSpecification.__validate_added()`
	# @used-by :meth:`CorePatchAnnotationSpecification.__validate_modified()`
	@classmethod
	def __is_utf8_text(cls, rel: str, raw: bytes) -> bool:
		try:
			r = (not cls.__is_binary(rel, raw)) and None is not raw.decode('utf-8')
		except UnicodeDecodeError:
			r = False
		return r
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`CorePatchAnnotationSpecification.__check_hunks()`
	@classmethod
	def __merged_hunks(cls, base_ne: list[str], cur_ne: list[str]) -> list[tuple[int, int]]:
		hunks: list[tuple[int, int]] = []
		for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, base_ne, cur_ne, autojunk=False).get_opcodes():
			if 'equal' == tag:
				continue
			# 2026-12-29
			# "Align LayeredCommentProjector and CorePatchAnnotationSpecification precision with MagentoCommentDiffSpecification":
			# https://github.com/dmitry-ai/harness/issues/1227
			while i1 == i2 and j2 < len(cur_ne) and cur_ne[j1] == cur_ne[j2]:
				j1, j2 = (j1 + 1, j2 + 1)
			bridge = bool(hunks) and (hunks[-1][1] == j1 or (hunks[-1][1] + 1 == j1 and None is cls.__DECL_OR_CLOSE_RE.match(cur_ne[hunks[-1][1]])))
			if bridge:
				hunks[-1] = (hunks[-1][0], j2)
			else:
				hunks.append((j1, j2))
		return hunks
	# 2026-12-29
	# "Delegate Magento clean-core and upstream-patch TDD exemptions via AppRegistry and index-only staged checks":
	# https://github.com/dmitry-ai/harness/issues/1228
	# @used-by tests/121–140/128.py::T128::t1
	@classmethod
	def classify_store_diff(cls, repo_root: Path | str, rel_path: str, diff: tuple[str | None, str | None], *, project_root: Path | str | None=None) -> str | None:
		old_text, new_text = diff
		r: str | None = None
		store, rel = (Path(repo_root).resolve(), WinAdaptationCatalog.normalize_path(rel_path))
		if None is not new_text and rel and VendorPathClassifier.is_upstream_store_path(store, rel):
			cands = [Path(project_root).resolve()] if None is not project_root else []
			proj = next((p for p in (*cands, store, *store.parents) if (p / 'ꘖ/apps/magento/config.json').is_file()), None)
			if None is not proj:
				spec = cls(VendorPathClassifier.for_store(MagentoProjectConfig.load(proj), store, project_root=proj)._VendorPathClassifier__ref)
				ref_ok, clean_b, _ = spec.__resolve_clean(rel)
				if ref_ok and None is not clean_b:
					r = spec.__classify_against_clean(rel, clean_b, (old_text, new_text))
		return r