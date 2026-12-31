# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-27
# "Close orphan open issue blind spot in touched repositories":
# https://github.com/dmitry-ai/harness/issues/1081
from collections.abc import Collection, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
class PrimaryDeliverableCheckpoint:
	# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
	# @used-by :meth:`PrimaryDeliverableCheckpoint.__collect_records()`
	@staticmethod
	def __apply_record(merged: dict[str, dict[str, Any]], raw_url: str, item: Mapping[str, Any]) -> None:
		url = str(item.get('url') or item.get('html_url') or raw_url or '').strip()
		if url:
			# 2026-12-27
			# "Close orphan open issue blind spot in touched repositories":
			# https://github.com/dmitry-ai/harness/issues/1081
			slot = merged.setdefault(url.lower(), {'actions': set(), 'mode': '', 'number': None, 'parent_number': None, 'repo': '', 'state': '', 'state_reason': '', 'url': url})
			PrimaryDeliverableCheckpoint.__merge_actions(slot['actions'], item)
			PrimaryDeliverableCheckpoint.__copy_fields(slot, item)
			new_state = str(item.get('state') or '').strip().lower()
			if new_state:
				slot['state'] = new_state
				if 'open' == new_state:
					slot['state_reason'] = ''
			reason = str(item.get('state_reason') or '').strip().lower()
			if reason and 'open' != new_state:
				slot['state_reason'] = reason
	# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
	# @used-by :meth:`PrimaryDeliverableCheckpoint.__collect_records()`
	@staticmethod
	def __belongs_to_turn(raw_url: str, item: Mapping[str, Any], scope: tuple[str, str, set[str]]) -> bool:
		# 2026-12-27
		# "Close orphan open issue blind spot in touched repositories":
		# https://github.com/dmitry-ai/harness/issues/1081
		ts_cid_low, ts_plat, native_urls = scope
		rec_cid = str(item.get('recorded_conversation_id') or '').strip().lower()
		rec_plat = str(item.get('recorded_platform') or '').strip().lower()
		u_low = str(item.get('url') or item.get('html_url') or raw_url or '').strip().lower()
		plat_skip = ('codex' == rec_plat and ts_plat and 'codex' != ts_plat) or ('non_codex' == rec_plat and 'codex' == ts_plat)
		if plat_skip:
			r = False
		elif rec_cid:
			r = (not ts_cid_low) or (rec_cid == ts_cid_low)
		elif u_low and u_low in native_urls:
			r = True
		elif ts_plat in ('antigravity', 'codex') and ('non_codex' == rec_plat or bool(native_urls)):
			r = False
		else:
			r = (not native_urls) or (u_low in native_urls)
		return r
	# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
	# @used-by :meth:`PrimaryDeliverableCheckpoint.partition_issues()`
	@staticmethod
	def __collect_records(turn_state: Mapping[str, Any] | None, turn: Mapping[str, Any] | None) -> dict[str, dict[str, Any]]:
		merged: dict[str, dict[str, Any]] = {}
		actions = [a for a in ((turn or {}).get('issue_actions') or ()) if isinstance(a, Mapping)]
		native_urls = {str(a.get('url') or '').strip().lower() for a in actions if str(a.get('url') or '').strip()}
		ts_cid_low = str((turn_state or {}).get('conversation_id') or (turn or {}).get('conversation_id') or '').strip().lower()
		ts_plat = str((turn_state or {}).get('platform') or (turn or {}).get('platform') or '').strip().lower()
		scope = (ts_cid_low, ts_plat, native_urls)
		for raw_url, info in PrimaryDeliverableCheckpoint.__iter_turn_state_items(turn_state):
			# 2026-12-27
			# "Close orphan open issue blind spot in touched repositories":
			# https://github.com/dmitry-ai/harness/issues/1081
			if PrimaryDeliverableCheckpoint.__belongs_to_turn(raw_url, info, scope):
				PrimaryDeliverableCheckpoint.__apply_record(merged, raw_url, info)
		for act in actions:
			PrimaryDeliverableCheckpoint.__apply_record(merged, str(act.get('url') or ''), act)
		return merged
	# 2026-12-27
	# "Close orphan open issue blind spot in touched repositories":
	# https://github.com/dmitry-ai/harness/issues/1081
	# @used-by :meth:`PrimaryDeliverableCheckpoint.__apply_record()`
	@staticmethod
	def __copy_fields(slot: dict[str, Any], item: Mapping[str, Any]) -> None:
		for key in ('mode', 'repo'):
			if item.get(key):
				slot[key] = str(item[key]).strip()
		for key in ('number', 'parent_number'):
			if int is type(item.get(key)):
				slot[key] = int(item[key])
	# 2026-12-27
	# "Close orphan open issue blind spot in touched repositories":
	# https://github.com/dmitry-ai/harness/issues/1081
	# @used-by :meth:`PrimaryDeliverableCheckpoint.__resolve_open_orphans()`
	@staticmethod
	def __eval_spec_orphans(raw_root: str, targets: tuple[Mapping[str, dict[str, Any]], Mapping[str, dict[str, Any]]], ctx: tuple[Mapping[str, Any] | None, Mapping[str, Any] | None, str | None]) -> set[str]:
		from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
		from Df.Harness.Issue.OrphanTurnIssueSpecification import OrphanTurnIssueSpecification
		open_recs, all_issues = targets
		turn_state, turn, response = ctx
		lc = (turn_state or {}).get('code_lifecycle_check')
		lc_map = lc if isinstance(lc, Mapping) else {}
		cand_repos = tuple((Path(p) for p in (lc_map.get('touched_repos') or ()) if str(p or '').strip()))
		spec = OrphanTurnIssueSpecification(Path(raw_root), EvidenceWorkspace(), cand_repos)
		committed = PrimaryDeliverableCheckpoint.__lifecycle_issue_urls(lc_map, only_committed=True)
		exempt = spec.build_exempt_urls(committed, lc_map.get('deferred_children') or (), {'turn': turn, 'turn_issues': all_issues, 'turn_state': turn_state})
		return {u.rstrip('/').lower() for u in spec.find_orphan_open_urls(open_recs, {'exempt_urls': exempt, 'response': response})}
	# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
	# @used-by :meth:`PrimaryDeliverableCheckpoint.evaluate()`
	# @used-by :meth:`PrimaryDeliverableCheckpoint.seal_turn_state()`
	@staticmethod
	def __existing_deliverables(turn_state: Mapping[str, Any] | None) -> tuple[dict[str, dict[str, Any]], str | None, dict[str, Any] | None]:
		prev = (turn_state or {}).get('primary_deliverables_sealed')
		out: dict[str, dict[str, Any]] = {}
		orig_at: str | None = None
		prev_obj = prev if isinstance(prev, Mapping) else None
		if None is not prev_obj:
			raw_at = str(prev_obj.get('sealed_at') or '').strip()
			orig_at = raw_at or None
			raw_del = prev_obj.get('deliverables')
			if isinstance(raw_del, Mapping):
				for url, rec in raw_del.items():
					if isinstance(rec, Mapping) and str(url).strip():
						out[str(url).strip()] = dict(rec)
		return (out, orig_at, dict(prev_obj) if None is not prev_obj else None)
	# 2026-12-27
	# "Close orphan open issue blind spot in touched repositories":
	# https://github.com/dmitry-ai/harness/issues/1081
	# @used-by :meth:`PrimaryDeliverableCheckpoint.__resolve_open_orphans()`
	@staticmethod
	def __filter_response_fences(orphans: set[str], response: str | None) -> set[str]:
		if orphans and response:
			from Df.Harness.Issue.OrphanTurnIssueSpecification import OrphanTurnIssueSpecification
			r = orphans - OrphanTurnIssueSpecification.metadata_fence_issue_urls(response)
		else:
			r = orphans
		return r
	# 2026-12-27
	# "Close orphan open issue blind spot in touched repositories":
	# https://github.com/dmitry-ai/harness/issues/1081
	# @used-by :meth:`PrimaryDeliverableCheckpoint.__resolve_orphan_urls()`
	@staticmethod
	def __is_open_non_fetch(rec: Mapping[str, Any]) -> bool:
		return 'closed' != rec['state'] and (not (rec['actions'] and rec['actions'] <= {'fetch'}))
	# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
	# @used-by :meth:`PrimaryDeliverableCheckpoint.__collect_records()`
	@staticmethod
	def __iter_turn_state_items(turn_state: Mapping[str, Any] | None) -> list[tuple[str, Mapping[str, Any]]]:
		gh = (turn_state or {}).get('github_issues')
		if isinstance(gh, Mapping):
			r = [(str(raw_url), info) for raw_url, info in gh.items() if isinstance(info, Mapping)]
		elif isinstance(gh, list):
			r = [(str(info.get('url') or info.get('html_url') or ''), info) for info in gh if isinstance(info, Mapping)]
		else:
			r = []
		return r
	# 2026-12-27
	# "Close orphan open issue blind spot in touched repositories":
	# https://github.com/dmitry-ai/harness/issues/1081
	# @used-by :meth:`PrimaryDeliverableCheckpoint.__eval_spec_orphans()`
	# @used-by :meth:`PrimaryDeliverableCheckpoint.__resolve_open_orphans()`
	@staticmethod
	def __lifecycle_issue_urls(lc: Any, *, only_committed: bool=False) -> set[str]:
		items = lc.get('issues') or () if isinstance(lc, Mapping) else ()
		return {raw for it in items if isinstance(it, Mapping) and (raw := str(it.get('url') or '').strip().rstrip('/')) and ((not only_committed) or bool(it.get('commit_and_push_verified')))}
	# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
	# @used-by :meth:`PrimaryDeliverableCheckpoint.__apply_record()`
	@staticmethod
	def __merge_actions(target: set[str], item: Mapping[str, Any]) -> None:
		raw_acts = item.get('actions')
		if isinstance(raw_acts, (list, set, tuple)):
			target.update((str(a).strip().lower() for a in raw_acts if str(a or '').strip()))
		for key in ('action', 'last_action'):
			val = str(item.get(key) or '').strip().lower()
			if val:
				target.add(val)
	# 2026-12-27
	# "Close orphan open issue blind spot in touched repositories":
	# https://github.com/dmitry-ai/harness/issues/1081
	# @used-by :meth:`PrimaryDeliverableCheckpoint.__resolve_open_orphans()`
	# @used-by :meth:`PrimaryDeliverableCheckpoint.__resolve_orphan_urls()`
	@staticmethod
	def __norm_url_set(urls: Collection[str] | None) -> set[str]:
		return {str(u).strip().rstrip('/').lower() for u in (urls or ()) if str(u or '').strip()}
	# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
	# @used-by :meth:`PrimaryDeliverableCheckpoint.seal_turn_state()`
	@staticmethod
	def __now_iso(sealed_at: str | None) -> str:
		raw = str(sealed_at or '').strip()
		return raw if raw else datetime.now(timezone.utc).isoformat()
	# 2026-12-27
	# "Close orphan open issue blind spot in touched repositories":
	# https://github.com/dmitry-ai/harness/issues/1081
	# @used-by :meth:`PrimaryDeliverableCheckpoint.__resolve_orphan_urls()`
	@staticmethod
	def __resolve_open_orphans(turn_state: Mapping[str, Any] | None, rec_pair: tuple[Mapping[str, dict[str, Any]], Mapping[str, dict[str, Any]]], ctx: tuple[Mapping[str, Any] | None, str | None]) -> set[str]:
		open_recs, all_issues = rec_pair
		turn, response = ctx
		lc = (turn_state or {}).get('code_lifecycle_check')
		raw_root = str((turn_state or {}).get('project_root') or '').strip()
		if isinstance(lc, Mapping) and 'orphan_open_urls' in lc:
			lc_orphans = PrimaryDeliverableCheckpoint.__norm_url_set(lc.get('orphan_open_urls'))
			audited = {u.lower() for u in PrimaryDeliverableCheckpoint.__lifecycle_issue_urls(lc)} | lc_orphans
			unaudited = PrimaryDeliverableCheckpoint.__unaudited_open_records(open_recs, audited)
			r = lc_orphans | (PrimaryDeliverableCheckpoint.__eval_spec_orphans(raw_root, (unaudited, all_issues), (turn_state, turn, response)) if raw_root and unaudited else set())
		elif raw_root:
			r = PrimaryDeliverableCheckpoint.__eval_spec_orphans(raw_root, (open_recs, all_issues), (turn_state, turn, response))
		else:
			r = set()
		return PrimaryDeliverableCheckpoint.__filter_response_fences(r, response)
	# 2026-12-27
	# "Close orphan open issue blind spot in touched repositories":
	# https://github.com/dmitry-ai/harness/issues/1081
	# @used-by :meth:`PrimaryDeliverableCheckpoint.partition_issues()`
	@staticmethod
	def __resolve_orphan_urls(turn_state: Mapping[str, Any] | None, records: Mapping[str, dict[str, Any]], opts: tuple[Mapping[str, Any] | None, Collection[str] | None, str | None]) -> set[str]:
		turn, orphan_urls, response = opts
		open_recs = {rec['url']: rec for rec in records.values() if PrimaryDeliverableCheckpoint.__is_open_non_fetch(rec)}
		if None is not orphan_urls:
			r = PrimaryDeliverableCheckpoint.__norm_url_set(orphan_urls)
		elif not open_recs:
			r = set()
		else:
			all_issues = {rec['url']: rec for rec in records.values()}
			r = PrimaryDeliverableCheckpoint.__resolve_open_orphans(turn_state, (open_recs, all_issues), (turn, response))
		return r
	# 2026-12-27
	# "Close orphan open issue blind spot in touched repositories":
	# https://github.com/dmitry-ai/harness/issues/1081
	# @used-by :meth:`PrimaryDeliverableCheckpoint.__resolve_open_orphans()`
	@staticmethod
	def __unaudited_open_records(open_recs: Mapping[str, dict[str, Any]], audited: set[str]) -> dict[str, dict[str, Any]]:
		return {u: rec for u, rec in open_recs.items() if u.rstrip('/').lower() not in audited}
	# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
	# @used-by :meth:`Df.Harness.Completion.BlockedReportScopeSpecification.BlockedReportScopeSpecification.sealed_primary_summary()`
	# @used-by tests/21–40/33.py::T33::t1
	# @used-by tests/21–40/33.py::T33::t7
	# @used-by tests/21–40/33.py::T33::t9
	@staticmethod
	def evaluate(turn_state: Mapping[str, Any] | None, turn: Mapping[str, Any] | None=None, *, response: str | None=None) -> dict[str, Any]:
		existing, orig_at, _ = PrimaryDeliverableCheckpoint.__existing_deliverables(turn_state)
		# 2026-12-27
		# "Close orphan open issue blind spot in touched repositories":
		# https://github.com/dmitry-ai/harness/issues/1081
		part = PrimaryDeliverableCheckpoint.partition_issues(turn_state, turn, response=response)
		by_low = {u.lower(): u for u in existing}
		for u in part['closed_deliverables']:
			by_low.setdefault(u.lower(), u)
		sealed_urls = sorted(by_low.values())
		open_urls = [u for u in part['open_auxiliary_urls'] if u.lower() not in by_low]
		# 2026-12-27
		# "Close orphan open issue blind spot in touched repositories":
		# https://github.com/dmitry-ai/harness/issues/1081
		blocking_urls = [u for u in part['blocking_open_urls'] if u.lower() not in by_low]
		return {'blocking_open_count': len(blocking_urls), 'blocking_open_urls': blocking_urls, 'has_sealed_primary': bool(sealed_urls), 'open_auxiliary_count': len(open_urls), 'open_auxiliary_urls': open_urls, 'sealed_at': orig_at, 'sealed_primary_count': len(sealed_urls), 'sealed_primary_urls': sealed_urls}
	# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
	# @used-by :meth:`PrimaryDeliverableCheckpoint.evaluate()`
	# @used-by :meth:`PrimaryDeliverableCheckpoint.seal_turn_state()`
	# @used-by tests/21–40/33.py::T33::t1
	# @used-by tests/21–40/33.py::T33::t10
	# @used-by tests/21–40/33.py::T33::t7
	# @used-by tests/21–40/33.py::T33::t9
	@staticmethod
	def partition_issues(turn_state: Mapping[str, Any] | None, turn: Mapping[str, Any] | None=None, *, orphan_urls: Collection[str] | None=None, response: str | None=None) -> dict[str, Any]:
		closed: dict[str, dict[str, Any]] = {}
		excluded: list[str] = []
		open_aux: list[str] = []
		# 2026-12-27
		# "Close orphan open issue blind spot in touched repositories":
		# https://github.com/dmitry-ai/harness/issues/1081
		blocking_open: list[str] = []
		records = PrimaryDeliverableCheckpoint.__collect_records(turn_state, turn)
		orphans = PrimaryDeliverableCheckpoint.__resolve_orphan_urls(turn_state, records, (turn, orphan_urls, response))
		for rec in records.values():
			acts, url = (rec['actions'], rec['url'])
			if acts and acts <= {'fetch'}:
				continue
			if 'closed' != rec['state']:
				(blocking_open if url.rstrip('/').lower() in orphans else open_aux).append(url)
			elif 'not_planned' == rec['state_reason']:
				excluded.append(url)
			elif 'close' in acts:
				closed[url] = {'number': rec['number'], 'repo': rec['repo'], 'state': 'closed', 'state_reason': rec['state_reason'] or 'completed', 'url': url}
		return {'blocking_open_urls': sorted(blocking_open), 'closed_deliverables': closed, 'excluded_not_planned_urls': sorted(excluded), 'open_auxiliary_urls': sorted(open_aux)}
	# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
	# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__seal_primary_deliverables()`
	# @used-by tests/21–40/33.py::T33::t2
	# @used-by tests/21–40/33.py::T33::t4
	# @used-by tests/21–40/33.py::T33::t5
	# @used-by tests/21–40/33.py::T33::t6
	# @used-by tests/21–40/33.py::T33::t7
	# @used-by tests/21–40/33.py::T33::t9
	@staticmethod
	def seal_turn_state(turn_state: dict[str, Any], turn: Mapping[str, Any] | None=None, *, sealed_at: str | None=None, response: str | None=None) -> dict[str, Any] | None:
		existing, orig_at, prev_obj = PrimaryDeliverableCheckpoint.__existing_deliverables(turn_state)
		# 2026-12-27
		# "Close orphan open issue blind spot in touched repositories":
		# https://github.com/dmitry-ai/harness/issues/1081
		part = PrimaryDeliverableCheckpoint.partition_issues(turn_state, turn, response=response)
		ts = PrimaryDeliverableCheckpoint.__now_iso(sealed_at)
		deliverables = dict(existing)
		seen_low = {u.lower() for u in deliverables}
		for url, rec in sorted(part['closed_deliverables'].items()):
			if url.lower() not in seen_low:
				seen_low.add(url.lower())
				deliverables[url] = {**rec, 'sealed_at': ts}
		if not deliverables:
			r: dict[str, Any] | None = None
		else:
			open_urls = [u for u in part['open_auxiliary_urls'] if u.lower() not in seen_low]
			# 2026-12-27
			# "Close orphan open issue blind spot in touched repositories":
			# https://github.com/dmitry-ai/harness/issues/1081
			blocking_urls = [u for u in part['blocking_open_urls'] if u.lower() not in seen_low]
			unchanged = None is not prev_obj and deliverables == existing and open_urls == list(prev_obj.get('open_auxiliary_urls') or ()) and blocking_urls == list(prev_obj.get('blocking_open_urls') or ())
			upd_at = str(prev_obj.get('updated_at') or ts) if unchanged and None is not prev_obj else ts
			r = {'blocking_open_count': len(blocking_urls), 'blocking_open_urls': blocking_urls, 'deliverables': deliverables, 'open_auxiliary_count': len(open_urls), 'open_auxiliary_urls': open_urls, 'schema_version': 1, 'sealed_at': orig_at or ts, 'sealed_count': len(deliverables), 'updated_at': upd_at}
			turn_state['primary_deliverables_sealed'] = r
		return r
	# 2026-12-27
	# "Close orphan open issue blind spot in touched repositories":
	# https://github.com/dmitry-ai/harness/issues/1081
	# @used-by :meth:`Df.Harness.Completion.AnswerCheckReceipt.AnswerCheckReceipt.resolve_hygiene_fns()`
	@staticmethod
	def wrap_lifecycle_sealer(lifecycle_fn: Any, turn_state: dict[str, Any], seal_fn: Any) -> Any:
		# @used-by :meth:`PrimaryDeliverableCheckpoint.wrap_lifecycle_sealer()`
		def _run(*args: Any, **kwargs: Any) -> Any:
			res = lifecycle_fn(*args, **kwargs)
			turn_state['code_lifecycle_check'] = res
			seal_fn()
			return res
		return _run
