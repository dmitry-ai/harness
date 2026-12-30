# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-30
# "Add bidirectional --related cross-repo issue linking and closure verification":
# https://github.com/dmitry-ai/harness/issues/1403
from __future__ import annotations
from collections.abc import Mapping, Sequence
from typing import Any
from Df.Harness.Issue.CrossRepoIssueLinkageSpecification import CrossRepoIssueLinkageSpecification
from Df.Harness.lib.shell import dfh_parse_issue_url
# 2026-12-30
# "Add bidirectional --related cross-repo issue linking and closure verification":
# https://github.com/dmitry-ai/harness/issues/1403
class CrossRepoLinkSynchronizer:
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__after_create()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__execute_edit()`
	@classmethod
	def after_mutation(cls, svc: Any, fetched: Mapping[str, Any], ctx: Mapping[str, Any]) -> dict[str, Any]:
		rel_urls = ctx.get('related') or ()
		synced = cls.sync_reciprocal_links(svc, str(fetched.get('html_url') or ''), ctx) if rel_urls else []
		return {'related_synced': synced} if synced else {}
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`Df.Harness.Issue.Service.Service.cmd_close()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.cmd_edit()`
	# @used-by tests/181–200/193.py::T193::t6
	# @uses :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.persist_evidence_cache()`
	@classmethod
	def apply_related_only(cls, svc: Any, target: tuple[str, int], ctx: Mapping[str, Any]) -> dict[str, Any]:
		repo, number = (target[0], int(target[1]))
		src_url = f'https://github.com/{repo}/issues/{number}'
		rel_urls = CrossRepoIssueLinkageSpecification.parse_related_args(ctx.get('related'), self_url=src_url)
		all_snaps = list(ctx.get('snaps') or cls.preflight_targets(svc, [src_url, *rel_urls]))
		p_snap, r_snaps = (all_snaps[0], all_snaps[1:])
		patched, synced = ([], [])
		try:
			p_after = cls.__patch_and_verify(svc, p_snap, rel_urls, patched)
			synced = cls.__sync_snaps(svc, src_url, r_snaps, patched)
		except Exception:
			cls.__rollback(svc, patched)
			raise
		proj = ctx.get('project_root')
		svc.workspace.persist_evidence_cache(repo, p_after, project_root=proj)
		for snap, after in synced:
			svc.workspace.persist_evidence_cache(snap['repo'], after, project_root=proj)
		return {'action': 'edit', 'body_chars': len(p_after.get('body') or ''), 'consumed_files': [], 'html_url': p_after.get('html_url') or src_url, 'number': number, 'ok': True, 'related_synced': [s['url'] for s, _ in synced], 'repo': repo, 'verified': True}
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__execute_edit()`
	@classmethod
	def prepare_edit_related(cls, svc: Any, ctx: Mapping[str, Any]) -> dict[str, Any]:
		if ctx.get('related') and None is ctx.get('body'):
			p_snap = cls.preflight_targets(svc, [f"https://github.com/{ctx['repo']}/issues/{ctx['number']}"])[0]
			r = {**ctx, 'body': CrossRepoIssueLinkageSpecification.merge_related_block(p_snap['body'], ctx['related']), 'primary_snap': p_snap, 'related_remote_body': True}
		else:
			r = dict(ctx)
		return r
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`CrossRepoLinkSynchronizer.apply_related_only()`
	# @used-by :meth:`CrossRepoLinkSynchronizer.prepare_edit_related()`
	# @used-by :meth:`CrossRepoLinkSynchronizer.sync_reciprocal_links()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__write_created_issue()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__write_edited_issue()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.cmd_close()`
	# @used-by tests/181–200/193.py::T193::t6
	@classmethod
	def preflight_targets(cls, svc: Any, rel_urls: Sequence[str]) -> list[dict[str, Any]]:
		return [cls.__validate_target_snap(svc, u) for u in rel_urls]
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`CrossRepoLinkSynchronizer.after_mutation()`
	@classmethod
	def sync_reciprocal_links(cls, svc: Any, src_url: str, ctx: Mapping[str, Any]) -> list[str]:
		snaps = list(ctx.get('snaps') or cls.preflight_targets(svc, ctx.get('related') or ()))
		p_snap = ctx.get('primary_snap')
		patched: list[tuple[dict[str, Any], dict[str, Any]]] = [(dict(p_snap), cls.__restore_payload(p_snap, ctx.get('edit_payload_keys')))] if isinstance(p_snap, Mapping) else []
		try:
			synced = cls.__sync_snaps(svc, src_url, snaps, patched)
		except Exception:
			cls.__rollback(svc, patched)
			raise
		proj = ctx.get('project_root')
		for snap, after in synced:
			svc.workspace.persist_evidence_cache(snap['repo'], after, project_root=proj)
		return [snap['url'] for snap, _ in synced]
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`CrossRepoLinkSynchronizer.__sync_snaps()`
	# @used-by :meth:`CrossRepoLinkSynchronizer.apply_related_only()`
	@classmethod
	def __patch_and_verify(cls, svc: Any, snap: Mapping[str, Any], add_urls: Sequence[str], patched: list[tuple[dict[str, Any], dict[str, Any]]]) -> dict[str, Any]:
		cur_body = str(snap['body'])
		new_body = CrossRepoIssueLinkageSpecification.merge_related_block(cur_body, add_urls)
		after = dict(snap['fetched'])
		if new_body != cur_body:
			ep = f"repos/{snap['repo']}/issues/{snap['number']}"
			svc.call_api(ep, method='PATCH', payload={'body': new_body})
			patched.append((dict(snap), {'body': cur_body}))
			after = svc.call_api(ep, method='GET')
			after_body = str((after if isinstance(after, dict) else {}).get('body') or '')
			present = {u.lower() for u in CrossRepoIssueLinkageSpecification.extract_related_urls(after_body)}
			if any((u.lower() not in present for u in add_urls)):
				raise RuntimeError(f"Post-flight --related read-back verification failed for {snap['url']}")
		return after
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`CrossRepoLinkSynchronizer.sync_reciprocal_links()`
	@staticmethod
	def __restore_payload(snap: Mapping[str, Any], keys: Sequence[str] | None) -> dict[str, Any]:
		fetched = snap.get('fetched') if isinstance(snap.get('fetched'), Mapping) else {}
		out: dict[str, Any] = {'body': str(snap.get('body') or '')}
		for k in keys or ():
			if k in ('state', 'title') and None is not fetched.get(k):
				out[k] = fetched[k]
			elif 'labels' == k and isinstance(fetched.get('labels'), list):
				out['labels'] = [lb['name'] if isinstance(lb, Mapping) and 'name' in lb else str(lb) for lb in fetched['labels']]
		return out
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`CrossRepoLinkSynchronizer.apply_related_only()`
	# @used-by :meth:`CrossRepoLinkSynchronizer.sync_reciprocal_links()`
	@staticmethod
	def __rollback(svc: Any, patched: Sequence[tuple[dict[str, Any], dict[str, Any]]]) -> None:
		for snap, orig_payload in reversed(patched):
			try:
				svc.call_api(f"repos/{snap['repo']}/issues/{snap['number']}", method='PATCH', payload=orig_payload)
			except Exception:
				pass
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`CrossRepoLinkSynchronizer.apply_related_only()`
	# @used-by :meth:`CrossRepoLinkSynchronizer.sync_reciprocal_links()`
	@classmethod
	def __sync_snaps(cls, svc: Any, src_url: str, snaps: Sequence[dict[str, Any]], patched: list[tuple[dict[str, Any], dict[str, Any]]]) -> list[tuple[dict[str, Any], dict[str, Any]]]:
		canon_src = src_url.strip().rstrip('/')
		return [(snap, cls.__patch_and_verify(svc, snap, [canon_src], patched)) for snap in snaps]
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`CrossRepoLinkSynchronizer.preflight_targets()`
	@staticmethod
	def __validate_target_snap(svc: Any, url: str) -> dict[str, Any]:
		parsed = dfh_parse_issue_url(url)
		if None is parsed:
			raise ValueError(f'Invalid --related issue URL: {url}')
		repo, num = parsed
		fetched = svc.call_api(f'repos/{repo}/issues/{num}', method='GET')
		if not isinstance(fetched, dict) or None is fetched.get('number'):
			raise ValueError(f'Target --related issue not found: {url}')
		if 'pull_request' in fetched:
			raise ValueError(f'Target --related URL is a Pull Request, not a GitHub Issue: {url}')
		return {'body': str(fetched.get('body') or ''), 'fetched': fetched, 'number': num, 'repo': repo, 'url': f'https://github.com/{repo}/issues/{num}'}