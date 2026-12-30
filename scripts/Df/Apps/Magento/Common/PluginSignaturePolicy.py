# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-30
# "Require typed Sb plugin parameters and constructor-only optional-module guards":
# https://github.com/dmitry-ai/harness/issues/1385
from __future__ import annotations
from collections.abc import Sequence
from Df.Apps.Magento.Common.PhpLexer import PhpLexer
# 2026-12-30
# "Require typed Sb plugin parameters and constructor-only optional-module guards":
# https://github.com/dmitry-ai/harness/issues/1385
class PluginSignaturePolicy:
	__PROMO_MODS = frozenset({'private', 'protected', 'public', 'readonly'})
	# 2026-12-30
	# "Require typed Sb plugin parameters and constructor-only optional-module guards":
	# https://github.com/dmitry-ai/harness/issues/1385
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoModuleMirrorCompatCheck.MagentoModuleMirrorCompatCheck.__scan_func_params()`
	@classmethod
	def check_method(cls, rel: str, m_name: str, param_toks: Sequence[tuple[str, str]], ns_ctx: tuple[str, dict[str, str]]) -> list[tuple[str, str]]:
		groups = PhpLexer.split_comma_groups(param_toks)
		out: list[tuple[str, str]] = []
		if groups:
			sb_type, sb_var = cls.__extract_param(groups[0])
			if None is not sb_var and (not cls.__is_valid_sb(sb_type, sb_var, ns_ctx)):
				out.append((f'plugin_sb:{m_name.lower()}', f"MAGENTO-4 ({rel}): Magento plugin method '{m_name}()' must declare 'use <Target> as Sb;' and type its subject parameter as 'Sb $sb' (per mage2pro/Programming/PHP.md#II/A.1.8)"))
			if m_name.startswith('around') and 2 <= len(groups):
				f_type, f_var = cls.__extract_param(groups[1])
				if None is not f_var and (not cls.__is_valid_closure(f_type, ns_ctx)):
					out.append((f'plugin_around_f:{m_name.lower()}', f"MAGENTO-4 ({rel}): Magento around-plugin '{m_name}()' must type its 2nd parameter as 'F $f' (use Closure as F;) or '\\Closure' (per mage2pro/Programming/PHP.md#II/A.1.8)"))
		return out
	# 2026-12-30
	# "Require typed Sb plugin parameters and constructor-only optional-module guards":
	# https://github.com/dmitry-ai/harness/issues/1385
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoModuleMirrorCompatCheck.MagentoModuleMirrorCompatCheck.__scan_func_params()`
	@classmethod
	def is_plugin_hook(cls, rel: str, m_name: str, toks: Sequence[tuple[str, str]], fn_idx: int) -> bool:
		r = False
		if '/plugin/' in f"/{rel.replace(chr(92), '/').lower()}" and cls.__is_public_instance(toks, fn_idx):
			for pfx in ('after', 'around', 'before'):
				if m_name.startswith(pfx) and len(m_name) > len(pfx) and m_name[len(pfx)].isupper():
					r = True
					break
		return r
	# 2026-12-30
	# "Require typed Sb plugin parameters and constructor-only optional-module guards":
	# https://github.com/dmitry-ai/harness/issues/1385
	# @used-by :meth:`PluginSignaturePolicy.check_method()`
	@classmethod
	def __extract_param(cls, grp: Sequence[tuple[str, str]]) -> tuple[str, str | None]:
		var_idx = next((idx for idx, tk in enumerate(grp) if 'VAR' == tk[0]), -1)
		if -1 == var_idx:
			r: tuple[str, str | None] = ('', None)
		else:
			pre = [tk for tk in PhpLexer.strip_attrs(grp[:var_idx]) if not ('ID' == tk[0] and tk[1].lower() in cls.__PROMO_MODS)]
			raw_type, _, _ = PhpLexer.peel_param_prefix(pre)
			r = (raw_type.strip(), grp[var_idx][1])
		return r
	# 2026-12-30
	# "Require typed Sb plugin parameters and constructor-only optional-module guards":
	# https://github.com/dmitry-ai/harness/issues/1385
	# @used-by :meth:`PluginSignaturePolicy.is_plugin_hook()`
	@staticmethod
	def __is_public_instance(toks: Sequence[tuple[str, str]], fn_idx: int) -> bool:
		r, j = (True, fn_idx - 1)
		while 0 <= j:
			k, v = toks[j]
			if 'DOC' == k:
				j -= 1
			elif 'ID' == k and v.lower() in ('abstract', 'final', 'private', 'protected', 'public', 'static'):
				if v.lower() in ('private', 'protected', 'static'):
					r = False
					break
				j -= 1
			else:
				break
		return r
	# 2026-12-30
	# "Require typed Sb plugin parameters and constructor-only optional-module guards":
	# https://github.com/dmitry-ai/harness/issues/1385
	# @used-by :meth:`PluginSignaturePolicy.check_method()`
	@staticmethod
	def __is_valid_closure(raw_type: str, ns_ctx: tuple[str, dict[str, str]]) -> bool:
		clean = raw_type.strip()
		if not clean or any((ch in clean for ch in ('?', '|', '&'))):
			r = False
		elif '\\closure' == clean.lower():
			r = True
		else:
			mapped = ns_ctx[1].get(clean.lower(), '')
			r = 'closure' == mapped.lstrip('\\').lower() or ('' == ns_ctx[0] and 'closure' == clean.lower())
		return r
	# 2026-12-30
	# "Require typed Sb plugin parameters and constructor-only optional-module guards":
	# https://github.com/dmitry-ai/harness/issues/1385
	# @used-by :meth:`PluginSignaturePolicy.check_method()`
	@staticmethod
	def __is_valid_sb(raw_type: str, var_name: str, ns_ctx: tuple[str, dict[str, str]]) -> bool:
		return '$sb' == var_name and 'Sb' == raw_type.strip() and ('sb' in ns_ctx[1])