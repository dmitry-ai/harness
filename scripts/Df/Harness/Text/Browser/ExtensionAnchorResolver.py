# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Resolve per-profile Harness extension anchors and enable secondary-profile M-2A tab brokering": https://github.com/dmitry-ai/harness/issues/894
from __future__ import annotations
from pathlib import Path
from typing import Any
import json
class ExtensionAnchorResolver:
	# @used-by :meth:`ExtensionAnchorResolver.resolve()`
	@staticmethod
	def __pick_context_targets(ext_id: str, target_infos: list) -> dict[str, str]:
		prefix = f'chrome-extension://{ext_id.strip()}/'
		offscreen_url = prefix + 'offscreen.html'
		chosen: dict[str, str] = {}
		for info in target_infos:
			url = str(info.get('url') or '')
			ctx = info.get('browserContextId')
			tid = info.get('targetId') or info.get('id')
			if url.startswith(prefix) and isinstance(ctx, str) and ctx and isinstance(tid, str) and tid:
				if ctx not in chosen or offscreen_url == url:
					chosen[ctx] = tid
		return chosen
	# @used-by :meth:`ExtensionAnchorResolver.resolve()`
	@classmethod
	def __probe_anchor(cls, cdp_sess, target_id: str) -> tuple[bool, str | None]:
		sid, r = (None, (False, None))
		if None is not cdp_sess:
			try:
				sid = cdp_sess.attach_target(target_id)
				arg = json.dumps({'action': 'ping'})
				ev = cdp_sess.send('Runtime.evaluate', {'expression': f'globalThis.__harnessBroker({arg})', 'awaitPromise': True, 'returnByValue': True}, session_id=sid)
				val = ev.get('result', {}).get('value') if isinstance(ev, dict) and (not ev.get('exceptionDetails')) else None
				if isinstance(val, dict) and True is val.get('ok'):
					r = (True, cls.normalize_profile(val.get('profileDirectory')))
			except Exception:
				r = (False, None)
			finally:
				if sid:
					cdp_sess.detach_target(sid)
		return r
	# @used-by :meth:`ExtensionAnchorResolver.apply_default_anchor()`
	@staticmethod
	def __record_mismatch(report: dict, message: str) -> bool:
		report['profile']['status'] = 'mismatch'
		report['issues'].append(message)
		return True
	# @used-by :meth:`ExtensionAnchorResolver.apply_default_anchor()`
	@staticmethod
	def __record_verified(report: dict, ctx: str, tid: str, ext_id: str, by_prof: dict[str, Any] | None=None) -> bool:
		extra = {'profile_anchors': dict(by_prof)} if by_prof else {}
		report['profile'].update(status='verified', evidence_method='M-2A:extension-offscreen-anchor', browser_context_id=ctx, anchor_target_id=tid, extension_id=ext_id, **extra)
		return True
	# @used-by :meth:`Df.Harness.Text.Browser.PreflightChecker.PreflightChecker.__check_extension_anchor()`
	@classmethod
	def apply_default_anchor(cls, resolved: dict[str, Any], report: dict) -> bool:
		by_ctx, by_prof = (resolved['anchors_by_context'], resolved['by_profile'])
		if not by_ctx:
			r = False
		elif 'Default' in resolved['duplicates']:
			r = cls.__record_mismatch(report, 'Anchor extension profile Default is loaded in multiple browser contexts')
		elif 'Default' in by_prof:
			e = by_prof['Default']
			r = cls.__record_verified(report, e['browser_context_id'], e['anchor_target_id'], resolved['extension_id'], by_prof)
		elif resolved['legacy_default']:
			ctx, e = next(iter(by_ctx.items()))
			r = cls.__record_verified(report, ctx, e['target_id'], resolved['extension_id'])
		elif 1 < len(by_ctx) and resolved['unbound_contexts']:
			r = cls.__record_mismatch(report, 'Anchor extension is loaded in multiple browser contexts without unique profile bindings; bind each profile via chrome-install-ext or browser-anchor')
		else:
			r = False
		return r
	# @used-by :meth:`Df.Harness.Text.Browser.AnchorStatusChecker.AnchorStatusChecker.__bind_anchor()`
	# @used-by :meth:`test_multiprofile_harness_anchor.MultiProfileHarnessAnchorTests.test_05_bind_profile_persists_canonical_name_and_rejects_invalid_names()`
	@classmethod
	def bind_profile(cls, cdp_sess, target_id: str, profile_name: str) -> dict[str, Any]:
		norm = cls.normalize_profile(profile_name)
		if None is norm:
			raise ValueError(f'Invalid Chrome profile directory name: {profile_name!r}')
		sid = cdp_sess.attach_target(target_id)
		try:
			arg = json.dumps({'action': 'setProfile', 'profileDirectory': norm})
			ev = cdp_sess.send('Runtime.evaluate', {'expression': f'globalThis.__harnessBroker({arg})', 'awaitPromise': True, 'returnByValue': True}, session_id=sid)
			val = ev.get('result', {}).get('value') if isinstance(ev, dict) and (not ev.get('exceptionDetails')) else None
			if not isinstance(val, dict) or True is not val.get('ok') or cls.normalize_profile(val.get('profileDirectory')) != norm:
				raise RuntimeError((val or {}).get('error') or f'Harness anchor failed to bind profileDirectory {norm!r}')
			r = val
		finally:
			cdp_sess.detach_target(sid)
		return r
	# @used-by :meth:`ExtensionAnchorResolver.__probe_anchor()`
	# @used-by :meth:`ExtensionAnchorResolver.bind_profile()`
	@staticmethod
	def normalize_profile(raw) -> str | None:
		r: str | None = None
		if isinstance(raw, str):
			s = raw.strip()
			p = Path(s) if s else None
			valid = bool(s) and None is not p and 1 == len(p.parts) and s not in ('.', '..') and (not any((ch in s for ch in ('/', '\\', ':'))))
			if valid:
				r = 'Default' if 'default' == s.casefold() else s
		return r
	# @used-by :meth:`Df.Harness.Text.Browser.PreflightChecker.PreflightChecker.__check_extension_anchor()`
	@classmethod
	def resolve(cls, ext_id: str, target_infos: list, cdp_sess) -> dict[str, Any]:
		by_ctx = cls.__pick_context_targets(ext_id, target_infos)
		anchors_by_ctx: dict[str, dict[str, Any]] = {}
		hits: dict[str, list[tuple[str, str]]] = {}
		unbound: list[str] = []
		for ctx, tid in sorted(by_ctx.items()):
			ok, prof = cls.__probe_anchor(cdp_sess, tid)
			anchors_by_ctx[ctx] = {'target_id': tid, 'profile': prof, 'ping_ok': ok}
			if None is prof:
				unbound.append(ctx)
			else:
				hits.setdefault(prof, []).append((ctx, tid))
		by_profile = {p: {'browser_context_id': hs[0][0], 'anchor_target_id': hs[0][1]} for p, hs in sorted(hits.items()) if 1 == len(hs)}
		duplicates = {p: [c for c, _ in hs] for p, hs in sorted(hits.items()) if 1 < len(hs)}
		legacy_default = 1 == len(by_ctx) and 1 == len(unbound)
		return {'extension_id': ext_id.strip(), 'anchors_by_context': anchors_by_ctx, 'by_profile': by_profile, 'duplicates': duplicates, 'unbound_contexts': unbound, 'legacy_default': legacy_default}
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.__batch_capture()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.__create_target_id()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.__fallback_create_tab()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.authenticated_batch()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.capture_authenticated_dom()`
	# @used-by :meth:`Df.Harness.Upwork.JobExtractor.JobExtractor.__run_mux()`
	@staticmethod
	def target_anchor(report: dict, target_profile: dict | None=None) -> str | None:
		tp = target_profile if None is not target_profile else (report.get('target_profile') or {})
		return tp.get('anchor_target_id') or (report.get('profile', {}).get('anchor_target_id') if False is tp.get('secondary_profile') else None)