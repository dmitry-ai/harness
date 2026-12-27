# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from Df.Apps.Magento.Common.PhpLexer import PhpLexer
import re
_COMPOUND_OP_MAP = {op: f'__dfop_{i}__' for i, op in enumerate(('?->', '===', '!==', '<=>', '??=', '<<=', '>>=', '**=', '&&', '||', '==', '!=', '<>', '<=', '>=', '**', '<<', '>>', '++', '--', '+=', '-=', '*=', '/=', '.=', '%=', '&=', '|=', '^='))}
_COMPOUND_TOK_MAP = {('ID', v): ('OP', k) for k, v in _COMPOUND_OP_MAP.items()}
_GD2_RE = re.compile(r"(!in_array\(\$url\['scheme'\],\s*\$allowed_schemes\))")
_GET_PHP_RE = re.compile(r"\$fileAbsolutePath\s*=\s*__DIR__\s*\.\s*'/'\s*\.\s*\$relativePath\s*;")
_IMAGE_22_URL_RE = re.compile(r'return\s+\$this->context->getBaseUrl\(\)\s*\.\s*\$this->getRelativePath\(\s*DIRECTORY_SEPARATOR\s*\)\s*;')
_IMAGE_23_INFO_RE = re.compile(r'(\$path\s*=\s*\$this->getModule\(\)\s*\.\s*)DIRECTORY_SEPARATOR(\s*\.\s*\$this->getMiscPath\(\)\s*\.\s*)DIRECTORY_SEPARATOR(\s*\.\s*\$this->getFilePath\(\)\s*;\s*return\s+preg_replace\()[^;]+(,\s*\$path\s*\)\s*;)')
_IMAGE_248_PREG_RE = re.compile(r"(return\s+preg_replace\(\s*)'\|\\Q'\s*\.\s*DIRECTORY_SEPARATOR\s*\.\s*'\\E\+\|'((?:\s*,\s*))DIRECTORY_SEPARATOR(\s*,\s*sprintf\(\s*\$pathTemplate\s*,\s*hash\(\s*self::HASH_ALGORITHM\s*,\s*\$data\s*\)\s*\)\s*\)\s*;)")
_IMAGE_248_TPL_RE = re.compile(r"(\$pathTemplate\s*=\s*\$this->getModule\(\)\s*\.\s*)DIRECTORY_SEPARATOR(\s*\.\s*['\"]%s['\"]\s*\.\s*)DIRECTORY_SEPARATOR(\s*\.\s*\$this->getFilePath\(\)\s*;)")
_IMAGE_PATH_RE = re.compile(r'(return\s+\$this->context->getPath\(\)\s*\.\s*)DIRECTORY_SEPARATOR(\s*\.\s*\$this->getImageInfo\(\)\s*;)')
_IMAGE_URL_RE = re.compile(r'(return\s+\$this->context->getBaseUrl\(\)\s*\.\s*)DIRECTORY_SEPARATOR(\s*\.\s*\$this->getImageInfo\(\)\s*;)')
_OP_MASK = {**{k: k for k in ('//', '/*', '*/', '<?', '?>', '::', '->', '=>', '??', '<<<', '...', '**/')}, **{k: f' {v} ' for k, v in _COMPOUND_OP_MAP.items()}}
_PHP_OPEN_RE = re.compile(r'<\?(?:php(?=$|\s)|=)', re.IGNORECASE)
_SCANNER_RE = re.compile(r'\$realPath\s*=\s*realpath\(\s*\$path\s*\)\s*;')
_VALIDATOR_22_RE = re.compile(r'(?P<findent>[ \t]*)foreach\s*\(\s*\$directories\s+as\s+\$directory\s*\)\s*\{(?P<body>[\s\S]*?)(?P<indent>[ \t]*)if\s*\((?P<head>[^;{}()]*?)strpos\(\s*\$this->fileDriver->getRealPath\(\s*\$path\s*\)\s*,\s*\$directory\s*\)(?P<tail>[^;{}()]*?)\)')
_VALIDATOR_FOREACH_RE = re.compile(r'(?P<findent>[ \t]*)foreach\s*\(\s*\$directories\s+as\s+\$directory\s*\)\s*\{(?P<body>[\s\S]*?)(?P<indent>[ \t]*)if\s*\((?P<head>[^;{}()]*?)strpos\(\s*\$realPath\s*,\s*\$directory\s*\)(?P<tail>[^;{}()]*?)\)')
_VALIDATOR_RE = re.compile(r'(?P<indent>[ \t]*)if\s*\((?P<head>[^;{}()]*?)strpos\(\s*\$realPath\s*,\s*\$directory\s*\)(?P<tail>[^;{}()]*?)\)')
# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
class WinAdaptationRecipes:
	SOURCE_LINKS: dict[str, tuple[str, ...]] = {'pub/get.php': ('https://mage2.pro/t/6415', 'https://mage2.pro/t/6210', 'https://mage2.pro/t/6229'), 'setup/src/Magento/Setup/Module/Di/Code/Reader/ClassesScanner.php': ('https://mage2.pro/t/4702', 'https://mage2.pro/t/6229'), 'vendor/magento/framework/Image/Adapter/Gd2.php': ('https://mage2.pro/t/6177', 'https://mage2.pro/t/6210', 'https://mage2.pro/t/6229'), 'vendor/magento/framework/Interception/PluginListGenerator.php': ('https://mage2.pro/t/6178', 'https://mage2.pro/t/6229'), 'vendor/magento/framework/View/Element/Template/File/Validator.php': ('https://mage2.pro/t/6340', 'https://mage2.pro/t/6339', 'https://mage2.pro/t/5774', 'https://mage2.pro/t/5786', 'https://mage2.pro/t/6229'), 'vendor/magento/module-catalog/Model/View/Asset/Image.php': ('https://mage2.pro/t/6414', 'https://mage2.pro/t/6413', 'https://mage2.pro/t/6408', 'https://mage2.pro/t/6409', 'https://mage2.pro/t/5584', 'https://mage2.pro/t/6410', 'https://mage2.pro/t/6411', 'https://mage2.pro/t/6572', 'https://mage2.pro/t/6412', 'https://mage2.pro/t/6571', 'https://mage2.pro/t/6573', 'https://mage2.pro/t/6210', 'https://mage2.pro/t/6229')}
	SOURCE_OF_TRUTH_URL = 'https://mage2.pro/t/6229'
	__ADAPTED_ANY: dict[str, tuple[str, ...]] = {'pub/get.php': ("$fileAbsolutePath = str_replace('\\\\', '/', __DIR__) . '/' . $relativePath;",), 'setup/src/Magento/Setup/Module/Di/Code/Reader/ClassesScanner.php': ("$realPath = str_replace(DIRECTORY_SEPARATOR, '/', realpath($path));",), 'vendor/magento/framework/Image/Adapter/Gd2.php': ("!in_array($url['scheme'], $allowed_schemes) && !file_exists($filename)",), 'vendor/magento/framework/Interception/PluginListGenerator.php': ('implode(\'-\', $this->scopePriorityScheme) . "-" . $this->cacheId', "implode('-', $this->scopePriorityScheme) . '-' . $this->cacheId", 'implode("-", $this->scopePriorityScheme) . "-" . $this->cacheId', 'implode("-", $this->scopePriorityScheme) . \'-\' . $this->cacheId')}
	__IMAGE_ADAPTED_ANY = ("implode('/', [$this->context->getBaseUrl(), $this->getModule(), $this->getMiscPath()]) . $this->getFilePath()", "$this->context->getBaseUrl() . '/' . $this->getImageInfo()", "$this->context->getPath() . '/' . $this->getImageInfo()", "preg_replace('|\\Q/\\E+|', '/', $path)", 'return "{$this->getModule()}/{$this->getMiscPath()}" . $this->getFilePath();', "preg_replace('|\\Q/\\E+|', '/', sprintf($pathTemplate, hash(self::HASH_ALGORITHM, $data)))")
	__IMAGE_FORBIDDEN = ('$this->context->getBaseUrl() . DIRECTORY_SEPARATOR . $this->getImageInfo()', '$this->context->getBaseUrl() . $this->getRelativePath(DIRECTORY_SEPARATOR)', '$this->context->getPath() . DIRECTORY_SEPARATOR . $this->getImageInfo()', '$this->getModule() . DIRECTORY_SEPARATOR . $this->getMiscPath()', '$pathTemplate = $this->getModule() . DIRECTORY_SEPARATOR', "'|\\Q' . DIRECTORY_SEPARATOR . '\\E+|'")
	__IMAGE_LEGACY_INFO = 'return "{$this->getModule()}/{$this->getMiscPath()}" . $this->getFilePath();'
	__KEY_IMAGE = 'vendor/magento/module-catalog/Model/View/Asset/Image.php'
	__KEY_VALIDATOR = 'vendor/magento/framework/View/Element/Template/File/Validator.php'
	__TOK_CACHE: dict[str, tuple[tuple[str, str], ...]] = {}
	__VALIDATOR_REQUIRED = ("$isWin = 'WIN' === strtoupper(substr(PHP_OS, 0, 3));", "!$isWin ? $directory : str_replace('/', DIRECTORY_SEPARATOR, $directory)")
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`WinAdaptationRecipes.accepted_image_variants()`
	# @used-by :meth:`WinAdaptationRecipes.apply_image_asset()`
	@staticmethod
	def __apply_image_urls(text: str) -> str:
		r = _IMAGE_22_URL_RE.sub(lambda _m: "return implode('/', [$this->context->getBaseUrl(), $this->getModule(), $this->getMiscPath()]) . $this->getFilePath();", text, count=1)
		r = _IMAGE_URL_RE.sub(lambda m: f"{m.group(1)}'/'{m.group(2)}", r, count=1)
		return _IMAGE_PATH_RE.sub(lambda m: f"{m.group(1)}'/'{m.group(2)}", r, count=1)
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`WinAdaptationRecipes.__function_body_tokens()`
	@staticmethod
	def __extract_brace_body(toks: Sequence[tuple[str, str]], i: int) -> tuple[tuple[str, str], ...] | None:
		n, r = (len(toks), None)
		if i < n and ('OP', '(') == toks[i]:
			start = PhpLexer.skip_balanced(toks, i + 1, '(', ')')
			j = next((k for k in range(start, n) if toks[k][1] in ('{', ';')), n)
			if j < n and '{' == toks[j][1]:
				end = PhpLexer.skip_balanced(toks, j + 1, '{', '}')
				r = tuple(toks[j + 1:end - 1]) if end <= n else None
		return r
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`WinAdaptationRecipes.__scan_one_block()`
	@staticmethod
	def __find_php_close(src: str, start: int) -> int:
		r, pos = (-1, src.find('?>', start))
		while -1 != pos:
			ptoks, pbad = PhpLexer.tokenize(f'<?php\n{src[start:pos + 2]}\n$__df_probe__;')
			if (not pbad) and [('VAR', '$__df_probe__'), ('OP', ';')] != ptoks[-2:]:
				r = pos
				break
			pos = src.find('?>', pos + 2)
		return r
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`WinAdaptationRecipes.__is_image_adapted()`
	@classmethod
	def __function_body_tokens(cls, toks: Sequence[tuple[str, str]], name_low: str) -> tuple[bool, tuple[tuple[str, str], ...] | None]:
		r: tuple[bool, tuple[tuple[str, str], ...] | None] = (False, None)
		for i in range(max(0, len(toks) - 2)):
			if 'ID' == toks[i][0] and 'function' == toks[i][1].lower() and 'ID' == toks[i + 1][0] and name_low == toks[i + 1][1].lower():
				r = (True, cls.__extract_brace_body(toks, i + 2))
				break
		return r
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`WinAdaptationRecipes.__is_image_adapted()`
	# @used-by :meth:`WinAdaptationRecipes.is_adapted_text()`
	@classmethod
	def __has_snippet(cls, toks: tuple[tuple[str, str], ...], snippet: str) -> bool:
		seq = cls.__tok_seq(snippet)
		m = len(seq)
		return bool(m) and any((toks[i:i + m] == seq for i in range(len(toks) - m + 1)))
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`WinAdaptationRecipes.is_adapted_text()`
	@classmethod
	def __is_image_adapted(cls, toks: tuple[tuple[str, str], ...]) -> bool:
		has_fn, body = cls.__function_body_tokens(toks, 'getimageinfo')
		bad = (has_fn and (None is body or ('ID', 'DIRECTORY_SEPARATOR') in body)) or any((cls.__has_snippet(toks, s) for s in cls.__IMAGE_FORBIDDEN))
		return (not bad) and any((cls.__has_snippet(toks, ok) for ok in cls.__IMAGE_ADAPTED_ANY))
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`WinAdaptationRecipes.__scan_one_block()`
	# @used-by :meth:`WinAdaptationRecipes.__tok_seq()`
	@classmethod
	def __lex_php_code(cls, seg: str) -> list[tuple[str, str]] | None:
		orig, bad = PhpLexer.tokenize(f'<?php\n{seg}')
		mtoks, mbad = ([], True) if bad or any((tok in _COMPOUND_TOK_MAP for tok in orig)) else PhpLexer.tokenize(f'<?php\n{cls.__mask_compound_ops(seg)}')
		return None if mbad else cls.__restore_compound_toks(orig, mtoks)
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`WinAdaptationRecipes.__lex_php_code()`
	@staticmethod
	def __mask_compound_ops(seg: str) -> str:
		out, i, n = ([], 0, len(seg))
		while i < n:
			w = 3 if seg[i:i + 3] in _OP_MASK else (2 if seg[i:i + 2] in _OP_MASK else 1)
			out.append(_OP_MASK[seg[i:i + w]] if 1 < w else seg[i])
			i += w
		return ''.join(out)
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`WinAdaptationRecipes.apply_validator()`
	@staticmethod
	def __replace_validator(match: re.Match[str], *, hoist_real_path: bool=False) -> str:
		ind, head, tail = (match.group('indent'), match.group('head'), match.group('tail'))
		expr = "!$isWin ? $directory : str_replace('/', DIRECTORY_SEPARATOR, $directory)"
		win_ln = "$isWin = 'WIN' === strtoupper(substr(PHP_OS, 0, 3));"
		if 'findent' not in match.groupdict():
			r = f'{ind}{win_ln}\n{ind}if ({head}strpos($realPath, {expr}){tail})'
		else:
			fi, body = (match.group('findent'), match.group('body'))
			rp_ln = f'\n{fi}$realPath = $this->fileDriver->getRealPath($path);' if hoist_real_path else ''
			r = f'{fi}{win_ln}{rp_ln}\n{fi}foreach ($directories as $directory) {{{body}{ind}if ({head}strpos($realPath, {expr}){tail})'
		return r
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`WinAdaptationRecipes.__lex_php_code()`
	@staticmethod
	def __restore_compound_toks(orig: Sequence[tuple[str, str]], mtoks: Sequence[tuple[str, str]]) -> list[tuple[str, str]] | None:
		ostrs = [v for k, v in orig if 'STR' == k]
		it, out, m_strs = (iter(ostrs), [], 0)
		for tok in mtoks:
			if 'STR' == tok[0]:
				m_strs += 1
				out.append(('STR', next(it, '')))
			elif 'DOC' != tok[0]:
				out.append(_COMPOUND_TOK_MAP.get(tok, tok))
		return out if m_strs == len(ostrs) else None
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`WinAdaptationRecipes.__scan_php_blocks()`
	@classmethod
	def __scan_one_block(cls, src: str, nxt: int, out: list[tuple[str, str]]) -> int:
		m = _PHP_OPEN_RE.match(src, nxt)
		close = cls.__find_php_close(src, m.end()) if None is not m else -1
		seg_toks = cls.__lex_php_code(src[m.end():len(src) if -1 == close else close]) if None is not m else None
		if None is m or None is seg_toks:
			r = -1
		else:
			out.extend((('TAG', m.group(0).lower()), *seg_toks))
			if -1 != close:
				out.append(('TAG', '?>'))
			r = len(src) if -1 == close else close + 2
		return r
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`WinAdaptationRecipes.canonical_php_tokens()`
	@classmethod
	def __scan_php_blocks(cls, src: str) -> list[tuple[str, str]] | None:
		out, pos, n = ([], 0, len(src))
		while 0 <= pos < n:
			nxt = src.find('<?', pos)
			gap = src[pos:n if -1 == nxt else nxt]
			if gap.strip():
				pos = -1
			else:
				if gap:
					out.append(('RAW', gap))
				pos = n if -1 == nxt else cls.__scan_one_block(src, nxt, out)
		return out if -1 != pos else None
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`WinAdaptationRecipes.__has_snippet()`
	@classmethod
	def __tok_seq(cls, snippet: str) -> tuple[tuple[str, str], ...]:
		hit = cls.__TOK_CACHE.get(snippet)
		if None is hit:
			hit = tuple(cls.__lex_php_code(snippet) or ())
			cls.__TOK_CACHE[snippet] = hit
		return hit
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`Df.Apps.Magento.Common.WinAdaptationCatalog.WinAdaptationCatalog.__accepted_token_variants()`
	@classmethod
	def accepted_image_variants(cls, clean_text: str) -> tuple[str, ...]:
		norm = str(clean_text or '').replace('\r\n', '\n').replace('\r', '\n')
		out = [cls.apply_image_asset(norm)]
		if None is not _IMAGE_23_INFO_RE.search(norm):
			legacy = _IMAGE_23_INFO_RE.sub(lambda _m: cls.__IMAGE_LEGACY_INFO, cls.__apply_image_urls(norm), count=1)
			if cls.is_adapted_text(cls.__KEY_IMAGE, legacy) and legacy not in out:
				out.append(legacy)
		return tuple(out)
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :mod:`Df.Apps.Magento.Common.WinAdaptationCatalog`
	@classmethod
	def apply_gd2(cls, text: str) -> str:
		return text if cls.is_adapted_text('vendor/magento/framework/Image/Adapter/Gd2.php', text) else _GD2_RE.sub(lambda m: f'{m.group(1)} && !file_exists($filename)', text, count=1)
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :mod:`Df.Apps.Magento.Common.WinAdaptationCatalog`
	@classmethod
	def apply_get_php(cls, text: str) -> str:
		return text if cls.is_adapted_text('pub/get.php', text) else _GET_PHP_RE.sub(lambda _m: "$fileAbsolutePath = str_replace('\\\\', '/', __DIR__) . '/' . $relativePath;", text, count=1)
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`WinAdaptationRecipes.accepted_image_variants()`
	# @used-by :mod:`Df.Apps.Magento.Common.WinAdaptationCatalog`
	@classmethod
	def apply_image_asset(cls, text: str) -> str:
		if cls.is_adapted_text(cls.__KEY_IMAGE, text):
			r = text
		else:
			out = cls.__apply_image_urls(text)
			out = _IMAGE_23_INFO_RE.sub(lambda m: f"{m.group(1)}'/'{m.group(2)}'/'{m.group(3)}'|\\Q/\\E+|', '/'{m.group(4)}", out, count=1)
			out = _IMAGE_248_TPL_RE.sub(lambda m: f"{m.group(1)}'/'{m.group(2)}'/'{m.group(3)}", out, count=1)
			out = _IMAGE_248_PREG_RE.sub(lambda m: f"{m.group(1)}'|\\Q/\\E+|'{m.group(2)}'/'{m.group(3)}", out, count=1)
			r = out if cls.is_adapted_text(cls.__KEY_IMAGE, out) else text
		return r
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :mod:`Df.Apps.Magento.Common.WinAdaptationCatalog`
	@classmethod
	def apply_plugin_list(cls, text: str) -> str:
		return text if cls.is_adapted_text('vendor/magento/framework/Interception/PluginListGenerator.php', text) else text.replace('implode(\'|\', $this->scopePriorityScheme) . "|" . $this->cacheId', 'implode(\'-\', $this->scopePriorityScheme) . "-" . $this->cacheId', 1).replace("implode('|', $this->scopePriorityScheme) . '|' . $this->cacheId", "implode('-', $this->scopePriorityScheme) . '-' . $this->cacheId", 1)
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :mod:`Df.Apps.Magento.Common.WinAdaptationCatalog`
	@classmethod
	def apply_scanner(cls, text: str) -> str:
		return text if cls.is_adapted_text('setup/src/Magento/Setup/Module/Di/Code/Reader/ClassesScanner.php', text) else _SCANNER_RE.sub(lambda _m: "$realPath = str_replace(DIRECTORY_SEPARATOR, '/', realpath($path));", text, count=1)
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :mod:`Df.Apps.Magento.Common.WinAdaptationCatalog`
	@classmethod
	def apply_validator(cls, text: str) -> str:
		if cls.is_adapted_text(cls.__KEY_VALIDATOR, text):
			r = text
		elif None is not _VALIDATOR_22_RE.search(text):
			r = _VALIDATOR_22_RE.sub(lambda m: cls.__replace_validator(m, hoist_real_path=True), text, count=1)
		elif None is not _VALIDATOR_FOREACH_RE.search(text):
			r = _VALIDATOR_FOREACH_RE.sub(cls.__replace_validator, text, count=1)
		else:
			r = _VALIDATOR_RE.sub(cls.__replace_validator, text, count=1)
		return r
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`Df.Apps.Magento.Common.WinAdaptationCatalog.WinAdaptationCatalog.__accepted_token_variants()`
	# @used-by :meth:`Df.Apps.Magento.Common.WinAdaptationCatalog.WinAdaptationCatalog.matches_canonical_adaptation()`
	# @used-by :meth:`WinAdaptationRecipes.is_adapted_text()`
	# @used-by tests/61–80/69.py::T69::t14
	# @used-by tests/61–80/69.py::T69::t4
	@classmethod
	def canonical_php_tokens(cls, text: str) -> tuple[tuple[str, str], ...] | None:
		src = str(text or '').lstrip('\ufeff').replace('\r\n', '\n').replace('\r', '\n')
		if not src.strip():
			r: tuple[tuple[str, str], ...] | None = ()
		else:
			has_tag = '<?' in src
			toks = cls.__scan_php_blocks(src if has_tag else f'<?php\n{src}')
			r = None if None is toks else (tuple(toks) if has_tag else (('TAG', 'NO_TAG'), *toks[1:]))
		return r
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`Df.Apps.Magento.Common.WinAdaptationCatalog.WinAdaptationCatalog.matches_canonical_adaptation()`
	# @used-by :meth:`WinAdaptationRecipes.accepted_image_variants()`
	# @used-by :meth:`WinAdaptationRecipes.apply_gd2()`
	# @used-by :meth:`WinAdaptationRecipes.apply_get_php()`
	# @used-by :meth:`WinAdaptationRecipes.apply_image_asset()`
	# @used-by :meth:`WinAdaptationRecipes.apply_plugin_list()`
	# @used-by :meth:`WinAdaptationRecipes.apply_scanner()`
	# @used-by :meth:`WinAdaptationRecipes.apply_validator()`
	# @used-by tests/61–80/69.py::T69::t14
	# @used-by tests/61–80/69.py::T69::t6
	# @used-by tests/61–80/69.py::T69::t9
	@classmethod
	def is_adapted_text(cls, recipe_key: str, text: str) -> bool:
		toks = cls.canonical_php_tokens(text)
		if (not toks) or ('TAG', '<?=') in toks:
			r = False
		elif cls.__KEY_IMAGE == recipe_key:
			r = cls.__is_image_adapted(toks)
		elif cls.__KEY_VALIDATOR == recipe_key:
			r = all((cls.__has_snippet(toks, req) for req in cls.__VALIDATOR_REQUIRED))
		else:
			r = any((cls.__has_snippet(toks, ok) for ok in cls.__ADAPTED_ANY.get(recipe_key, ())))
		return r