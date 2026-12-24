# 2026-12-05 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
from __future__ import annotations
from collections.abc import Callable
from typing import Any
import hashlib
import re
class ProfileTargetResolver:
	# 2026-12-24 "Resolve per-profile Harness extension anchors and enable secondary-profile M-2A tab brokering": https://github.com/dmitry-ai/harness/issues/894
	# @used-by :meth:`ProfileTargetResolver.__resolve_allow_secondary()`
	# @used-by :meth:`ProfileTargetResolver.__resolve_explicit_context()`
	@staticmethod
	def __attach_context_anchor(base: dict[str, Any], ctx: str, ext_anchors: dict[str, Any] | None) -> dict[str, Any]:
		info = (ext_anchors or {}).get('anchors_by_context', {}).get(ctx)
		if isinstance(info, dict) and info.get('target_id'):
			base['anchor_target_id'] = info['target_id']
			base['evidence_method'] = 'M-2A:extension-offscreen-anchor'
			if info.get('profile'):
				base['chrome_profile'] = info['profile']
		return base
	# @used-by :meth:`ProfileTargetResolver.resolve()`
	@staticmethod
	def __resolve_allow_secondary(spec: dict, selectors: dict, prof_cfg: dict, target_infos: list, needs_iso: bool, probe_fn: Callable[[str, str], set[str]], report: dict, ext_anchors: dict[str, Any] | None=None) -> dict[str, Any]:
		default_ctx = report['profile'].get('browser_context_id')
		tid = spec.get('target_id')
		t_info = next((ti for ti in target_infos if (ti.get('targetId') or ti.get('id')) == tid), None) if tid else None
		ctx = (t_info or {}).get('browserContextId')
		if needs_iso and not default_ctx:
			report['issues'].append('allow_secondary_profile requires verified Default context on isolated browser session')
			r: dict[str, Any] = {'chrome_profile': None, 'browser_context_id': None, 'secondary_profile': None, 'selector_source': 'allow_secondary_profile'}
		elif not isinstance(ctx, str) or not ctx:
			report['issues'].append('allow_secondary_profile requires an explicit target_id with a live browserContextId')
			r = {'chrome_profile': None, 'browser_context_id': None, 'secondary_profile': None, 'selector_source': 'allow_secondary_profile'}
		else:
			sec = (ctx != default_ctx) if default_ctx else None
			r = ProfileTargetResolver.__attach_context_anchor({'chrome_profile': 'Default' if False is sec else None, 'browser_context_id': ctx, 'secondary_profile': sec, 'selector_source': 'allow_secondary_profile'}, ctx, ext_anchors)
		return r
	# @used-by :meth:`ProfileTargetResolver.resolve()`
	@staticmethod
	def __resolve_default_unflagged(spec: dict, selectors: dict, prof_cfg: dict, target_infos: list, needs_iso: bool, probe_fn: Callable[[str, str], set[str]], report: dict, ext_anchors: dict[str, Any] | None=None) -> dict[str, Any]:
		default_ctx = report['profile'].get('browser_context_id')
		return {'chrome_profile': 'Default', 'browser_context_id': default_ctx, 'secondary_profile': False if default_ctx else None, 'selector_source': 'default'}
	# @used-by :meth:`ProfileTargetResolver.resolve()`
	@staticmethod
	def __resolve_explicit_context(spec: dict, selectors: dict, prof_cfg: dict, target_infos: list, needs_iso: bool, probe_fn: Callable[[str, str], set[str]], report: dict, ext_anchors: dict[str, Any] | None=None) -> dict[str, Any]:
		default_ctx = report['profile'].get('browser_context_id')
		ctx = selectors['browser_context_id']
		live = {t.get('browserContextId') for t in target_infos if isinstance(t, dict) and isinstance(t.get('browserContextId'), str) and t.get('browserContextId')}
		if needs_iso and not default_ctx:
			report['issues'].append('Explicit browser_context_id requires verified Default context on isolated browser session')
			r: dict[str, Any] = {'chrome_profile': None, 'browser_context_id': None, 'secondary_profile': None, 'selector_source': 'browser_context_id'}
		elif ctx not in live:
			report['issues'].append(f'Explicit browser_context_id {ctx!r} not found among live CDP targets')
			r = {'chrome_profile': None, 'browser_context_id': None, 'secondary_profile': None, 'selector_source': 'browser_context_id'}
		else:
			sec = (ctx != default_ctx) if default_ctx else None
			r = ProfileTargetResolver.__attach_context_anchor({'chrome_profile': 'Default' if False is sec else None, 'browser_context_id': ctx, 'secondary_profile': sec, 'selector_source': 'browser_context_id'}, ctx, ext_anchors)
		return r
	# @used-by :meth:`ProfileTargetResolver.resolve()`
	@staticmethod
	def __resolve_explicit_default(spec: dict, selectors: dict, prof_cfg: dict, target_infos: list, needs_iso: bool, probe_fn: Callable[[str, str], set[str]], report: dict, ext_anchors: dict[str, Any] | None=None) -> dict[str, Any]:
		default_ctx = report['profile'].get('browser_context_id')
		if not default_ctx:
			report['issues'].append('Explicit chrome_profile Default requires verified Default browser_context_id')
			r: dict[str, Any] = {'chrome_profile': 'Default', 'browser_context_id': None, 'secondary_profile': None, 'selector_source': 'chrome_profile'}
		elif selectors['browser_context_id'] and selectors['browser_context_id'] != default_ctx:
			report['issues'].append('Explicit browser_context_id conflicts with verified Default browser_context_id')
			r = {'chrome_profile': 'Default', 'browser_context_id': None, 'secondary_profile': None, 'selector_source': 'chrome_profile'}
		else:
			r = {'chrome_profile': 'Default', 'browser_context_id': default_ctx, 'secondary_profile': False, 'selector_source': 'chrome_profile'}
		return r
	# 2026-12-24 "Resolve per-profile Harness extension anchors and enable secondary-profile M-2A tab brokering": https://github.com/dmitry-ai/harness/issues/894
	# @used-by :meth:`ProfileTargetResolver.resolve()`
	@staticmethod
	def __resolve_explicit_profile(spec: dict, selectors: dict, prof_cfg: dict, target_infos: list, needs_iso: bool, probe_fn: Callable[[str, str], set[str]], report: dict, ext_anchors: dict[str, Any] | None=None) -> dict[str, Any]:
		prof_name = selectors['chrome_profile']
		default_ctx = report['profile'].get('browser_context_id')
		origin, cookie = ProfileTargetResolver.sentinel_coords(prof_name, prof_cfg)
		fail: dict[str, Any] = {'chrome_profile': prof_name, 'browser_context_id': None, 'secondary_profile': None, 'selector_source': 'chrome_profile', 'sentinel_origin': origin, 'sentinel_cookie': cookie}
		if not default_ctx:
			report['issues'].append(f'Explicit chrome_profile {prof_name!r} requires verified Default browser_context_id')
			r = fail
		else:
			m2a = ProfileTargetResolver.__verify_secondary_anchor(prof_name, default_ctx, selectors['browser_context_id'], ext_anchors, fail, report)
			r = m2a if None is not m2a else ProfileTargetResolver.__verify_secondary_match(prof_name, default_ctx, selectors['browser_context_id'], origin, cookie, probe_fn(origin, cookie), fail, report)
		return r
	# @used-by :meth:`ProfileTargetResolver.resolve()`
	@staticmethod
	def __selector_key(selectors: dict) -> str:
		if 'Default' == selectors.get('chrome_profile'):
			r = 'explicit_default'
		elif selectors.get('chrome_profile'):
			r = 'explicit_profile'
		elif selectors.get('browser_context_id'):
			r = 'browser_context_id'
		elif True is selectors.get('allow_secondary_profile'):
			r = 'allow_secondary_profile'
		else:
			r = 'default_unflagged'
		return r
	# 2026-12-24 "Resolve per-profile Harness extension anchors and enable secondary-profile M-2A tab brokering": https://github.com/dmitry-ai/harness/issues/894
	# @used-by :meth:`ProfileTargetResolver.__resolve_explicit_profile()`
	@staticmethod
	def __verify_secondary_anchor(prof_name: str, default_ctx: str, paired_ctx: str | None, ext_anchors: dict[str, Any] | None, fail: dict[str, Any], report: dict) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		dups = (ext_anchors or {}).get('duplicates', {})
		entry = (ext_anchors or {}).get('by_profile', {}).get(prof_name)
		if prof_name in dups:
			report['issues'].append(f'Anchor extension profile {prof_name!r} is loaded in multiple browser contexts')
			r = fail
		elif isinstance(entry, dict):
			ctx = entry['browser_context_id']
			if ctx == default_ctx:
				report['issues'].append(f'Anchor extension for secondary chrome_profile {prof_name!r} collided with Default context')
				r = fail
			elif paired_ctx and paired_ctx != ctx:
				report['issues'].append(f'Explicit browser_context_id conflicts with verified context for chrome_profile {prof_name!r}')
				r = fail
			else:
				r = {'chrome_profile': prof_name, 'browser_context_id': ctx, 'anchor_target_id': entry['anchor_target_id'], 'evidence_method': 'M-2A:extension-offscreen-anchor', 'secondary_profile': True, 'selector_source': 'chrome_profile'}
		return r
	# @used-by :meth:`ProfileTargetResolver.__resolve_explicit_profile()`
	@staticmethod
	def __verify_secondary_match(prof_name: str, default_ctx: str, paired_ctx: str | None, origin: str, cookie: str, matched: set[str], fail: dict[str, Any], report: dict) -> dict[str, Any]:
		r = fail
		if not matched:
			report['issues'].append(f'Sentinel marker for chrome_profile {prof_name!r} ({origin}) not found; initialize via browser-anchor --chrome-profile "{prof_name}" --init-sentinel-tab <tab_id>')
		elif 1 < len(matched):
			report['issues'].append(f'Sentinel marker for chrome_profile {prof_name!r} matched multiple browser contexts')
		else:
			ctx = next(iter(matched))
			if ctx == default_ctx:
				report['issues'].append(f'Sentinel marker for secondary chrome_profile {prof_name!r} collided with Default context')
			elif paired_ctx and paired_ctx != ctx:
				report['issues'].append(f'Explicit browser_context_id conflicts with verified context for chrome_profile {prof_name!r}')
			else:
				r = {'chrome_profile': prof_name, 'browser_context_id': ctx, 'secondary_profile': True, 'selector_source': 'chrome_profile', 'sentinel_origin': origin, 'sentinel_cookie': cookie}
		return r
	# @used-by :meth:`ProfileTargetResolver.resolve()`
	@staticmethod
	def enrich_inventory(inventory: list, target_infos: list, default_ctx: str | None) -> None:
		ctx_by_id = {t.get('targetId') or t.get('id'): t.get('browserContextId') for t in target_infos if isinstance(t, dict) and (t.get('targetId') or t.get('id'))}
		for item in inventory:
			if isinstance(item, dict):
				ctx = ctx_by_id.get(item.get('id'))
				if isinstance(ctx, str) and ctx:
					item['browser_context_id'] = ctx
					item['secondary_profile'] = (ctx != default_ctx) if default_ctx else None
	# 2026-12-24 "Resolve per-profile Harness extension anchors and enable secondary-profile M-2A tab brokering": https://github.com/dmitry-ai/harness/issues/894
	# @used-by :meth:`Df.Harness.Text.Browser.PreflightChecker.PreflightChecker.__check_context_isolation()`
	@classmethod
	def resolve(cls, spec: dict, selectors: dict, prof_cfg: dict, target_infos: list, needs_iso: bool, probe_fn: Callable[[str, str], set[str]], report: dict, *, ext_anchors: dict[str, Any] | None=None) -> dict[str, Any]:
		handlers = {
			'allow_secondary_profile': cls.__resolve_allow_secondary,
			'browser_context_id': cls.__resolve_explicit_context,
			'default_unflagged': cls.__resolve_default_unflagged,
			'explicit_default': cls.__resolve_explicit_default,
			'explicit_profile': cls.__resolve_explicit_profile,
		}
		target_profile = handlers[cls.__selector_key(selectors)](spec, selectors, prof_cfg, target_infos, needs_iso, probe_fn, report, ext_anchors)
		report['target_profile'] = target_profile
		cls.enrich_inventory(report.get('inventory') or [], target_infos, report['profile'].get('browser_context_id'))
		return target_profile
	# @used-by :meth:`Df.Harness.Text.Browser.AnchorStatusChecker.AnchorStatusChecker.check()`
	# @used-by :meth:`ProfileTargetResolver.__resolve_explicit_profile()`
	# @used-by :meth:`test_explicit_chrome_profile.ExplicitChromeProfileTests.test_01_selector_validation_and_collision_resistant_sentinel_coords()`
	@staticmethod
	def sentinel_coords(chrome_profile: str | None, prof_cfg: dict | None=None) -> tuple[str, str]:
		cfg = prof_cfg or {}
		if None is chrome_profile or 'Default' == chrome_profile:
			origin = (cfg.get('sentinel_origin') or 'https://harness-profile.invalid').strip().rstrip('/')
			cookie = cfg.get('sentinel_cookie_name') or '__harness_primary_profile'
			r = (origin, cookie)
		else:
			raw = chrome_profile.strip()
			slug = re.sub(r'[^a-z0-9]+', '-', raw.casefold()).strip('-') or 'profile'
			h8 = hashlib.sha256(raw.encode('utf-8')).hexdigest()[:8]
			r = (f'https://harness-profile-{slug}-{h8}.invalid', f"__harness_profile_{slug.replace('-', '_')}_{h8}")
		return r
