# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
import re
_GD2_RE = re.compile(r"(!in_array\(\$url\['scheme'\],\s*\$allowed_schemes\))(\s*&&\s*!file_exists\(\$filename\))?")
_IMAGE_INFO_RE = re.compile(r"\$path\s*=\s*\$this->getModule\(\)\s*\.\s*DIRECTORY_SEPARATOR\s*\.\s*\$this->getMiscPath\(\)\s*\.\s*DIRECTORY_SEPARATOR\s*\.\s*\$this->getFilePath\(\);\s*return\s+preg_replace\([^;]+,\s*\$path\);")
_VALIDATOR_FOREACH_RE = re.compile(r"(?P<findent>[ \t]*)foreach\s*\(\s*\$directories\s+as\s+\$directory\s*\)\s*\{(?P<body>[\s\S]*?)(?P<indent>[ \t]*)if\s*\((?P<head>[^\n)]*?)strpos\(\$realPath,\s*\$directory\)(?P<tail>[^\n)]*?)\)")
_VALIDATOR_RE = re.compile(r"(?P<indent>[ \t]*)if \((?P<head>[^\n)]*?)strpos\(\$realPath, \$directory\)(?P<tail>[^\n)]*?)\)")
# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
class WinAdaptationCatalog:
	CANONICAL_PATHS = ('pub/get.php', 'setup/src/Magento/Setup/Module/Di/Code/Reader/ClassesScanner.php', 'vendor/magento/framework/Image/Adapter/Gd2.php', 'vendor/magento/framework/Interception/PluginListGenerator.php', 'vendor/magento/framework/View/Element/Template/File/Validator.php', 'vendor/magento/module-catalog/Model/View/Asset/Image.php')
	__CANONICAL_BY_LOWER = {p.lower(): p for p in CANONICAL_PATHS}
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`WinAdaptationCatalog.__canonical_php_code()`
	@classmethod
	def __append_php_token(cls, out: list[str], tok: str) -> None:
		if out and tok and cls.__is_ident_char(out[-1][-1]) and cls.__is_ident_char(tok[0]):
			out.append(' ')
		if tok:
			out.append(tok)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`WinAdaptationCatalog.apply_to_text()`
	@staticmethod
	def __apply_gd2(text: str) -> str:
		# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
		m = _GD2_RE.search(text)
		if None is m or None is not m.group(2):
			r = text
		else:
			r = f'{text[:m.start()]}{m.group(1)} && !file_exists($filename){text[m.end():]}'
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`WinAdaptationCatalog.apply_to_text()`
	@staticmethod
	def __apply_get_php(text: str) -> str:
		old = "$fileAbsolutePath = __DIR__ . '/' . $relativePath;"
		new = "$fileAbsolutePath = str_replace('\\\\', '/', __DIR__) . '/' . $relativePath;"
		return text if "str_replace('\\\\', '/', __DIR__)" in text else text.replace(old, new, 1)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`WinAdaptationCatalog.apply_to_text()`
	@staticmethod
	def __apply_image_asset(text: str) -> str:
		old_url = 'return $this->context->getBaseUrl() . DIRECTORY_SEPARATOR . $this->getImageInfo();'
		# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
		new_url = "return $this->context->getBaseUrl() . '/' . $this->getImageInfo();"
		r = text if new_url in text else text.replace(old_url, new_url, 1)
		new_info = 'return "{$this->getModule()}/{$this->getMiscPath()}" . $this->getFilePath();'
		if new_info not in r:
			r = _IMAGE_INFO_RE.sub(lambda _m: new_info, r, count=1)
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`WinAdaptationCatalog.apply_to_text()`
	@staticmethod
	def __apply_plugin_list(text: str) -> str:
		if "implode('-', $this->scopePriorityScheme)" in text:
			r = text
		else:
			r = text.replace('implode(\'|\', $this->scopePriorityScheme) . "|" . $this->cacheId', 'implode(\'-\', $this->scopePriorityScheme) . "-" . $this->cacheId', 1)
			r = r.replace("implode('|', $this->scopePriorityScheme) . '|' . $this->cacheId", "implode('-', $this->scopePriorityScheme) . '-' . $this->cacheId", 1)
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`WinAdaptationCatalog.apply_to_text()`
	@staticmethod
	def __apply_scanner(text: str) -> str:
		old = '$realPath = realpath($path);'
		new = "$realPath = str_replace(DIRECTORY_SEPARATOR, '/', realpath($path));"
		return text if new in text else text.replace(old, new, 1)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`WinAdaptationCatalog.apply_to_text()`
	@classmethod
	def __apply_validator(cls, text: str) -> str:
		if 'PHP_OS' in text and "str_replace('/', DIRECTORY_SEPARATOR, $directory)" in text:
			r = text
		# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
		elif None is not _VALIDATOR_FOREACH_RE.search(text):
			r = _VALIDATOR_FOREACH_RE.sub(cls.__replace_validator_foreach, text, count=1)
		else:
			r = _VALIDATOR_RE.sub(cls.__replace_validator_match, text, count=1)
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`WinAdaptationCatalog.matches_canonical_adaptation()`
	@classmethod
	def __canonical_php_code(cls, text: str) -> str:
		src = str(text or '').replace('\r\n', '\n').replace('\r', '\n')
		out: list[str] = []
		i, n = (0, len(src))
		while i < n:
			tok, i = cls.__next_php_token(src, i)
			if tok:
				cls.__append_php_token(out, tok)
		return ''.join(out)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`WinAdaptationCatalog.__append_php_token()`
	# @used-by :meth:`WinAdaptationCatalog.__next_php_token()`
	# @used-by :meth:`WinAdaptationCatalog.__scan_php_ident()`
	@staticmethod
	def __is_ident_char(ch: str) -> bool:
		return ch.isalnum() or ch in ('_', '$')
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`WinAdaptationCatalog.__canonical_php_code()`
	@classmethod
	def __next_php_token(cls, src: str, pos: int) -> tuple[str, int]:
		ch = src[pos]
		if ch.isspace():
			r = ('', pos + 1)
		elif ch in ("'", '"'):
			r = cls.__scan_php_string(src, pos)
		elif cls.__is_ident_char(ch):
			r = cls.__scan_php_ident(src, pos)
		else:
			nxt = cls.__skip_php_comment(src, pos)
			r = ('', nxt) if nxt > pos else (ch, pos + 1)
		return r
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :meth:`WinAdaptationCatalog.__apply_validator()`
	@staticmethod
	def __replace_validator_foreach(match: re.Match[str]) -> str:
		fi, body, ind, head, tail = (match.group('findent'), match.group('body'), match.group('indent'), match.group('head'), match.group('tail'))
		expr = "!$isWin ? $directory : str_replace('/', DIRECTORY_SEPARATOR, $directory)"
		return f"{fi}$isWin = 'WIN' === strtoupper(substr(PHP_OS, 0, 3));\n{fi}foreach ($directories as $directory) {{{body}{ind}if ({head}strpos($realPath, {expr}){tail})"
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`WinAdaptationCatalog.__apply_validator()`
	@staticmethod
	def __replace_validator_match(match: re.Match[str]) -> str:
		indent, head, tail = (match.group('indent'), match.group('head'), match.group('tail'))
		expr = "!$isWin ? $directory : str_replace('/', DIRECTORY_SEPARATOR, $directory)"
		return f"{indent}$isWin = 'WIN' === strtoupper(substr(PHP_OS, 0, 3));\n{indent}if ({head}strpos($realPath, {expr}){tail})"
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`WinAdaptationCatalog.__next_php_token()`
	@classmethod
	def __scan_php_ident(cls, src: str, pos: int) -> tuple[str, int]:
		i, n = (pos + 1, len(src))
		while i < n and cls.__is_ident_char(src[i]):
			i += 1
		return (src[pos:i], i)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`WinAdaptationCatalog.__next_php_token()`
	@staticmethod
	def __scan_php_string(src: str, pos: int) -> tuple[str, int]:
		quote, i, n = (src[pos], pos + 1, len(src))
		while i < n:
			if '\\' == src[i] and i + 1 < n:
				i += 2
			elif quote == src[i]:
				i += 1
				break
			else:
				i += 1
		return (src[pos:i], i)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`WinAdaptationCatalog.__next_php_token()`
	@staticmethod
	def __skip_php_comment(src: str, pos: int) -> int:
		if ('#' == src[pos] and '#[' != src[pos:pos + 2]) or '//' == src[pos:pos + 2]:
			nl, close = (src.find('\n', pos), src.find('?>', pos))
			if -1 != close and (-1 == nl or close < nl):
				r = close
			else:
				r = len(src) if -1 == nl else nl + 1
		elif '/*' == src[pos:pos + 2]:
			end = src.find('*/', pos + 2)
			r = len(src) if -1 == end else end + 2
		else:
			r = pos
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__apply_adaptations()`
	# @used-by tests/1–20/12.py::T12::t8
	# @used-by tests/21–40/39.py::T39::t1
	@classmethod
	def apply_to_store(cls, store_root: Path | str, clean_provider: Any) -> dict[str, Any]:
		root = Path(store_root).resolve()
		# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
		applied, missing, unmatched = ([], [], [])
		for rel in cls.CANONICAL_PATHS:
			clean = clean_provider.read_clean_text(rel)
			if None is clean:
				missing.append(rel)
			else:
				adapted = cls.apply_to_text(rel, clean)
				if not cls.matches_canonical_adaptation(rel, adapted, clean_text=clean):
					unmatched.append(rel)
				else:
					target = (root / rel).resolve()
					if target.is_relative_to(root):
						target.parent.mkdir(parents=True, exist_ok=True)
						target.write_text(adapted, encoding='utf-8', newline='\n')
						applied.append(rel)
		return {'applied': applied, 'missing': missing, 'store_root': root.as_posix(), 'unmatched': unmatched}
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__apply_adaptations()`
	# @used-by :meth:`WinAdaptationCatalog.apply_to_store()`
	# @used-by :meth:`WinAdaptationCatalog.matches_canonical_adaptation()`
	# @used-by tests/1–20/12.py::T12::t12
	# @used-by tests/1–20/12.py::T12::t16
	# @used-by tests/1–20/12.py::T12::t3
	# @used-by tests/1–20/12.py::T12::t6
	# @used-by tests/1–20/14.py::T14::t6
	# @used-by tests/1–20/16.py::T16::t1
	@classmethod
	def apply_to_text(cls, rel_path: str, clean_text: str) -> str:
		canon = cls.canonical_path(rel_path)
		norm = str(clean_text or '').replace('\r\n', '\n').replace('\r', '\n')
		handlers = {'pub/get.php': cls.__apply_get_php, 'setup/src/Magento/Setup/Module/Di/Code/Reader/ClassesScanner.php': cls.__apply_scanner, 'vendor/magento/framework/Image/Adapter/Gd2.php': cls.__apply_gd2, 'vendor/magento/framework/Interception/PluginListGenerator.php': cls.__apply_plugin_list, 'vendor/magento/framework/View/Element/Template/File/Validator.php': cls.__apply_validator, 'vendor/magento/module-catalog/Model/View/Asset/Image.php': cls.__apply_image_asset}
		fn = handlers.get(canon or '')
		if None is fn:
			raise ValueError(f'Path is not a canonical Windows adaptation target: {rel_path!r}')
		return fn(norm)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Common.VendorPathClassifier.VendorPathClassifier.classify()`
	# @used-by :meth:`WinAdaptationCatalog.apply_to_text()`
	# @used-by :meth:`WinAdaptationCatalog.is_canonical_path()`
	# @used-by :meth:`WinAdaptationCatalog.matches_canonical_adaptation()`
	@classmethod
	def canonical_path(cls, rel_path: str) -> str | None:
		return cls.__CANONICAL_BY_LOWER.get(cls.normalize_path(rel_path).lower())
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by tests/1–20/12.py::T12::t3
	@classmethod
	def is_canonical_path(cls, rel_path: str) -> bool:
		return None is not cls.canonical_path(rel_path)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Common.VendorPathClassifier.VendorPathClassifier.__verify_win_adaptation()`
	# @used-by :meth:`WinAdaptationCatalog.apply_to_store()`
	# @used-by tests/1–20/12.py::T12::t12
	# @used-by tests/1–20/12.py::T12::t16
	# @used-by tests/1–20/12.py::T12::t3
	# @used-by tests/21–40/39.py::T39::t1
	@classmethod
	def matches_canonical_adaptation(cls, rel_path: str, candidate_text: str, *, clean_text: str) -> bool:
		canon = cls.canonical_path(rel_path)
		if None is canon:
			r = False
		else:
			expected = cls.apply_to_text(canon, clean_text)
			cand_c, exp_c, clean_c = (cls.__canonical_php_code(candidate_text), cls.__canonical_php_code(expected), cls.__canonical_php_code(clean_text))
			r = bool(exp_c) and exp_c != clean_c and cand_c == exp_c
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__evaluate_staged()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.Common.VendorPathClassifier.VendorPathClassifier.classify()`
	# @used-by :meth:`Df.Apps.Magento.Common.XmlDomClassifier.XmlDomClassifier.analyze_change()`
	# @used-by :meth:`Df.Apps.Magento.Common.XmlDomClassifier.XmlDomClassifier.classify_path()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreModificationAuditor.CoreModificationAuditor.__push_candidate()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreModificationAuditor.CoreModificationAuditor.read_gitignore_whitelist()`
	# @used-by :meth:`Df.Apps.Magento.Sync.GitignoreRegistrySynchronizer.GitignoreRegistrySynchronizer.__apply_sync()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__local_confined_hashes()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__safe_prune_root()`
	# @used-by :meth:`Df.Apps.Magento.Sync.SnapshotPolicySpecification.SnapshotPolicySpecification.__init__()`
	# @used-by :meth:`Df.Apps.Magento.Sync.SnapshotPolicySpecification.SnapshotPolicySpecification.is_path_allowed()`
	# @used-by :meth:`WinAdaptationCatalog.canonical_path()`
	@staticmethod
	def normalize_path(raw: str) -> str:
		norm = str(raw or '').strip().replace('\\', '/')
		while norm.startswith('./'):
			norm = norm[2:]
		norm = norm.lstrip('/')
		parts = norm.split('/') if norm else []
		if '\x00' in norm or '..' in parts or '.' in parts or '' in parts:
			raise ValueError(f'Unsafe relative path: {raw!r}')
		return norm