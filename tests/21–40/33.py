# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
# 2026-12-27
# "Close orphan open issue blind spot in touched repositories":
# https://github.com/dmitry-ai/harness/issues/1081
from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy as _warm_tip
from Df.Harness.Completion.AnswerPreparer import AnswerPreparer
from Df.Harness.Completion.BlockedReportInputSpecification import BlockedReportInputSpecification
from Df.Harness.Completion.BlockedReportScopeSpecification import BlockedReportScopeSpecification
from Df.Harness.Completion.PrimaryDeliverableCheckpoint import PrimaryDeliverableCheckpoint
# 2026-12-27
# "Close orphan open issue blind spot in touched repositories":
# https://github.com/dmitry-ai/harness/issues/1081
from Df.Harness.Gate.RepoOwnershipSpecification import RepoOwnershipSpecification
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace as _warm_ew
from Df.Harness.Issue.OrphanTurnIssueSpecification import OrphanTurnIssueSpecification as _warm_otis
from Df.Harness.lib.completion_commands import _build_check_result
from Df.Harness.lib.issue import dfh_extract_actions_from_decoded_obj
from Df.Harness.lib.problem_issue_urls import dfh_extract_metadata_issue_urls
from agent_tools import scope_deferral
import json
import tempfile
import unittest
# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
class T33(unittest.TestCase):
	_U949 = 'https://github.com/dmitry-ai/harness/issues/949'
	_U960 = 'https://github.com/dmitry-ai/harness/issues/960'
	_U97 = 'https://github.com/dmitry-ai/antigravity-addons/issues/97'
	_UNP = 'https://github.com/dmitry-ai/harness/issues/950'
	_WARM = (BlockedReportInputSpecification, _warm_ew, _warm_otis, _warm_tip, dfh_extract_metadata_issue_urls, scope_deferral)
	# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		ts = {'conversation_id': 'cid1', 'github_issues': {self._U949: {'actions': ['create', 'close'], 'number': 949, 'recorded_conversation_id': 'cid1', 'repo': 'dmitry-ai/harness', 'state': 'closed', 'state_reason': 'completed', 'url': self._U949}, self._UNP: {'actions': ['create', 'close'], 'number': 950, 'recorded_conversation_id': 'cid1', 'repo': 'dmitry-ai/harness', 'state': 'closed', 'state_reason': 'not_planned', 'url': self._UNP}, self._U960: {'actions': ['create'], 'number': 960, 'recorded_conversation_id': 'cid1', 'repo': 'dmitry-ai/harness', 'state': 'open', 'state_reason': None, 'url': self._U960}}}
		turn = {'issue_actions': [{'action': 'create', 'number': 97, 'repo': 'dmitry-ai/antigravity-addons', 'state': 'open', 'url': self._U97}, {'action': 'close', 'number': 97, 'repo': 'dmitry-ai/antigravity-addons', 'state': 'closed', 'state_reason': 'completed', 'url': self._U97}, {'action': 'close', 'number': 99, 'repo': 'dmitry-ai/harness', 'state': '', 'url': 'https://github.com/dmitry-ai/harness/issues/99'}]}
		part = PrimaryDeliverableCheckpoint.partition_issues(ts, turn)
		self.assertEqual([self._U97, self._U949], sorted(part['closed_deliverables']))
		self.assertEqual([self._U960, 'https://github.com/dmitry-ai/harness/issues/99'], part['open_auxiliary_urls'])
		self.assertEqual([self._UNP], part['excluded_not_planned_urls'])
		ev = PrimaryDeliverableCheckpoint.evaluate(ts, turn)
		self.assertEqual((True, 2, 2), (ev['has_sealed_primary'], ev['sealed_primary_count'], ev['open_auxiliary_count']))
	# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		empty_ts: dict = {'github_issues': {self._U960: {'actions': ['create'], 'number': 960, 'repo': 'dmitry-ai/harness', 'state': 'open', 'url': self._U960}}}
		self.assertIsNone(PrimaryDeliverableCheckpoint.seal_turn_state(empty_ts, {}, sealed_at='2026-12-26T00:31:00+00:00'))
		self.assertNotIn('primary_deliverables_sealed', empty_ts)
		ts: dict = {'github_issues': {self._U949: {'actions': ['create', 'close'], 'number': 949, 'repo': 'dmitry-ai/harness', 'state': 'closed', 'state_reason': 'completed', 'url': self._U949}}}
		first = PrimaryDeliverableCheckpoint.seal_turn_state(ts, {}, sealed_at='2026-12-26T00:31:00+00:00')
		self.assertEqual([self._U949], list(first['deliverables']))
		ts['github_issues'] = {self._U960: {'actions': ['create'], 'number': 960, 'repo': 'dmitry-ai/harness', 'state': 'open', 'url': self._U960}}
		second = PrimaryDeliverableCheckpoint.seal_turn_state(ts, {}, sealed_at='2026-12-26T00:50:00+00:00')
		self.assertEqual([self._U949], sorted(second['deliverables']))
		self.assertEqual('2026-12-26T00:31:00+00:00', second['deliverables'][self._U949]['sealed_at'])
		self.assertEqual([self._U960], second['open_auxiliary_urls'])
		ts['github_issues'][self._U97] = {'actions': ['create', 'close'], 'number': 97, 'repo': 'dmitry-ai/antigravity-addons', 'state': 'closed', 'state_reason': 'completed', 'url': self._U97}
		third = PrimaryDeliverableCheckpoint.seal_turn_state(ts, {}, sealed_at='2026-12-26T00:55:00+00:00')
		self.assertEqual([self._U97, self._U949], sorted(third['deliverables']))
		self.assertEqual('2026-12-26T00:55:00+00:00', third['deliverables'][self._U97]['sealed_at'])
	# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			saved: list[dict] = []
			state = self._turn_state(root, {self._U949: {'actions': ['create', 'close'], 'number': 949, 'repo': 'dmitry-ai/harness', 'state': 'closed', 'state_reason': 'completed', 'url': self._U949}, self._U960: {'actions': ['create'], 'number': 960, 'repo': 'dmitry-ai/harness', 'state': 'open', 'url': self._U960}})
			ops = {'code_lifecycle_status': lambda *_a, **_k: {'verified': False, 'violations': [f'{self._U960} remains open']}, 'folder': lambda r: Path(r) / '\ua616/data/turns', 'issue_first_status': lambda *_a, **_k: {'verified': True, 'violations': []}, 'lang_issues': lambda *_a, **_k: [], 'now': lambda: '2026-12-26T01:00:00+00:00', 'persist': lambda _p, v: saved.append(dict(v)), 'state': lambda _r, _n, _t: (root / 'state.json', state), 'tdd_status': lambda *_a, **_k: {'verified': True, 'violations': []}}
			runner = AnswerPreparer(root, 'Done.', {'turn_key': 'tk978'}, {'conversation_id': '11111111-1111-4111-8111-111111111111'}, {'requests': [{'id': 'r1', 'text': 'go'}]}, _ops=ops)
			with patch('Df.Harness.lib.blocked_report_ops._run_runner_audits'), patch('agent_tools.scope_deferral.check_runner_scope_deferral'):
				with self.assertRaises(ValueError):
					runner._AnswerPreparer__check_turn_hygiene()
			self.assertTrue(bool(saved) and self._U949 in saved[-1]['primary_deliverables_sealed']['deliverables'])
			self.assertEqual([self._U960], saved[-1]['primary_deliverables_sealed']['open_auxiliary_urls'])
	# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			state = self._turn_state(root, {self._U949: {'actions': ['create', 'close'], 'number': 949, 'repo': 'dmitry-ai/harness', 'state': 'closed', 'state_reason': 'completed', 'url': self._U949}})
			PrimaryDeliverableCheckpoint.seal_turn_state(state, {}, sealed_at='2026-12-26T01:00:00+00:00')
			ops = {'folder': lambda r: Path(r) / '\ua616/data/turns', 'now': lambda: '2026-12-26T01:01:00+00:00', 'persist': lambda _p, _v: None, 'state': lambda _r, _n, _t: (root / 'state.json', state)}
			runner = AnswerPreparer(root, 'Done.', {'turn_key': 'tk978'}, {'conversation_id': '11111111-1111-4111-8111-111111111111'}, {'requests': [{'id': 'r1', 'text': 'go'}]}, _ops=ops)
			with patch('Df.Harness.Completion.AnswerPreparer.dfh_sync_antigravity_conversation_title', return_value=None), patch.object(AnswerPreparer, '_AnswerPreparer__record_prepared_telemetry'):
				out = runner._AnswerPreparer__finalize_prepared_state()
			self.assertIn(self._U949, out['primary_deliverables_sealed']['deliverables'])
			state.pop('primary_deliverables_sealed', None)
			with patch('Df.Harness.Completion.AnswerPreparer.dfh_sync_antigravity_conversation_title', return_value=None), patch.object(AnswerPreparer, '_AnswerPreparer__record_prepared_telemetry'):
				out_empty = runner._AnswerPreparer__finalize_prepared_state()
			self.assertNotIn('primary_deliverables_sealed', out_empty)
	# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		ts: dict = {'github_issues': {self._U949: {'actions': ['create', 'close'], 'number': 949, 'repo': 'dmitry-ai/harness', 'state': 'closed', 'state_reason': 'completed', 'url': self._U949}, self._U960: {'actions': ['create'], 'number': 960, 'repo': 'dmitry-ai/harness', 'state': 'open', 'url': self._U960}}}
		PrimaryDeliverableCheckpoint.seal_turn_state(ts, {}, sealed_at='2026-12-26T00:31:00+00:00')
		summary = BlockedReportScopeSpecification.sealed_primary_summary(ts)
		self.assertEqual((True, [self._U949], 1, [self._U960], 1, '2026-12-26T00:31:00+00:00'), (summary['has_sealed_primary'], summary['sealed_primary_urls'], summary['sealed_primary_count'], summary['open_auxiliary_urls'], summary['open_auxiliary_count'], summary['sealed_at']))
		err = BlockedReportScopeSpecification.pivot_escalation_issue(None, 'Blocked by STRATEGIC_PIVOT_REQUIRED', '')
		self.assertIn('STRATEGIC_PIVOT_REQUIRED', str(err or ''))
	# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			saved: list[dict] = []
			state = self._turn_state(root, {self._U949: {'actions': ['create', 'close'], 'number': 949, 'repo': 'dmitry-ai/harness', 'state': 'closed', 'state_reason': 'completed', 'url': self._U949}, self._U960: {'actions': ['create'], 'number': 960, 'repo': 'dmitry-ai/harness', 'state': 'open', 'url': self._U960}})
			c1 = PrimaryDeliverableCheckpoint.seal_turn_state(state, {}, sealed_at='2026-12-26T00:31:00+00:00')
			c2 = PrimaryDeliverableCheckpoint.seal_turn_state(state, {}, sealed_at='2026-12-26T00:45:00+00:00')
			self.assertEqual(c1['updated_at'], c2['updated_at'])
			ops = {'folder': lambda r: Path(r) / '\ua616/data/turns', 'now': lambda: '2026-12-26T01:02:00+00:00', 'persist': lambda _p, v: saved.append(dict(v)), 'state': lambda _r, _n, _t: (root / 'state.json', state)}
			runner = AnswerPreparer(root, 'Done.', {'turn_key': 'tk978'}, {'conversation_id': '11111111-1111-4111-8111-111111111111'}, {'requests': [{'id': 'r1', 'text': 'go'}]}, _ops=ops)
			with self.assertRaises(ValueError):
				runner._fail_gate('code_lifecycle', 'auxiliary #960 open')
			rc_sum = saved[-1]['readiness_check']['sealed_primary_summary']
			self.assertEqual(([self._U949], [self._U960]), (rc_sum['sealed_primary_urls'], rc_sum['open_auxiliary_urls']))
	# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		acts = dfh_extract_actions_from_decoded_obj({'action': 'close', 'number': 950, 'ok': True, 'repo': 'dmitry-ai/harness', 'state': 'closed', 'state_reason': 'not_planned'})
		self.assertEqual('not_planned', acts[0].get('state_reason'))
		u_for, u_fet = ('https://github.com/dmitry-ai/harness/issues/1', 'https://github.com/dmitry-ai/harness/issues/2')
		ts = {'conversation_id': 'cid-a', 'github_issues': [{'actions': ['create'], 'number': 949, 'recorded_conversation_id': 'cid-a', 'repo': 'dmitry-ai/harness', 'state': 'open', 'url': self._U949}, {'actions': ['create', 'close'], 'number': 1, 'recorded_conversation_id': 'cid-b', 'repo': 'dmitry-ai/harness', 'state': 'closed', 'state_reason': 'completed', 'url': u_for}, {'actions': ['fetch'], 'number': 2, 'recorded_conversation_id': 'cid-a', 'repo': 'dmitry-ai/harness', 'state': 'closed', 'state_reason': 'completed', 'url': u_fet}], 'platform': 'antigravity'}
		turn = {'issue_actions': [{'action': 'close', 'number': 949, 'repo': 'dmitry-ai/harness', 'state': 'closed', 'state_reason': 'completed', 'url': self._U949}, acts[0]]}
		part = PrimaryDeliverableCheckpoint.partition_issues(ts, turn)
		self.assertEqual(([self._U949], [self._UNP], []), (sorted(part['closed_deliverables']), part['excluded_not_planned_urls'], part['open_auxiliary_urls']))
		sealed = PrimaryDeliverableCheckpoint.seal_turn_state(ts, turn, sealed_at='2026-12-26T00:31:00+00:00')
		ts['github_issues'] = {self._U949: {'actions': ['create'], 'number': 949, 'recorded_conversation_id': 'cid-a', 'repo': 'dmitry-ai/harness', 'state': 'open', 'url': self._U949}, self._U960: {'actions': ['create'], 'number': 960, 'recorded_conversation_id': 'cid-a', 'repo': 'dmitry-ai/harness', 'state': 'open', 'url': self._U960}}
		ev = PrimaryDeliverableCheckpoint.evaluate(ts, {})
		self.assertEqual(([self._U949], [self._U960]), (ev['sealed_primary_urls'], ev['open_auxiliary_urls']))
		self.assertEqual([self._U960], PrimaryDeliverableCheckpoint.seal_turn_state(ts, {}, sealed_at='2026-12-26T00:40:00+00:00')['open_auxiliary_urls'])
		self.assertEqual([self._U949], sorted(sealed['deliverables']))
	# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			saved: list[dict] = []
			state = self._turn_state(root, {self._U949: {'actions': ['create', 'close'], 'number': 949, 'repo': 'dmitry-ai/harness', 'state': 'closed', 'state_reason': 'completed', 'url': self._U949}, self._U960: {'actions': ['create'], 'number': 960, 'repo': 'dmitry-ai/harness', 'state': 'open', 'url': self._U960}})
			state['prepared'] = None
			ops = {'folder': lambda r: Path(r) / '\ua616/data/turns', 'now': lambda: '2026-12-26T01:05:00+00:00', 'persist': lambda _p, v: saved.append(dict(v)), 'state': lambda _r, _n, _t: (root / 'state.json', state)}
			resp = f'```json\n{{"Issue": "{self._U960}"}}\n```\n'
			runner = AnswerPreparer(root, resp, {'turn_key': 'tk978'}, {'conversation_id': '11111111-1111-4111-8111-111111111111'}, {'requests': [{'id': 'r1', 'text': 'go'}]}, blocked_report=True, response_path=root / 'bad.md', _ops=ops)
			with patch.object(BlockedReportInputSpecification, 'issue', return_value='early blocked input failure'):
				with self.assertRaises(ValueError):
					runner.run()
			self.assertIn(self._U949, saved[-1]['primary_deliverables_sealed']['deliverables'])
			rc_sum = saved[-1]['readiness_check']['sealed_primary_summary']
			self.assertEqual(([self._U960], []), (rc_sum['documented_open_auxiliary_urls'], rc_sum['undocumented_open_auxiliary_urls']))
			chk_res = _build_check_result('primary', 'tk978', 'sha', [], {}, {'turn': {}, 'value': state}, resp)
			self.assertEqual(([self._U949], [self._U960]), (chk_res['sealed_primary_summary']['sealed_primary_urls'], chk_res['sealed_primary_summary']['documented_open_auxiliary_urls']))
	# 2026-12-27
	# "Close orphan open issue blind spot in touched repositories":
	# https://github.com/dmitry-ai/harness/issues/1081
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			ev_dir = root / '\ua616/KB/Evidence/GitHub/dmitry-ai__alpha'
			ev_dir.mkdir(parents=True, exist_ok=True)
			u1, u2, u3 = ('https://github.com/dmitry-ai/alpha/issues/1', 'https://github.com/dmitry-ai/alpha/issues/2', 'https://github.com/dmitry-ai/alpha/issues/3')
			(ev_dir / 'issue-2.json').write_text(json.dumps({'body': '# Problem\n\nOrphan.\n', 'number': 2, 'repo': 'dmitry-ai/alpha', 'state': 'open'}), encoding='utf-8')
			(ev_dir / 'issue-3.json').write_text(json.dumps({'body': 'Status: design_draft\n\n# Problem\n\nDraft.\n', 'number': 3, 'repo': 'dmitry-ai/alpha', 'state': 'open'}), encoding='utf-8')
			ts = {'github_issues': {u1: {'actions': ['create', 'close'], 'number': 1, 'repo': 'dmitry-ai/alpha', 'state': 'closed', 'state_reason': 'completed', 'url': u1}, u2: {'actions': ['create'], 'number': 2, 'repo': 'dmitry-ai/alpha', 'state': 'open', 'url': u2}, u3: {'actions': ['create'], 'number': 3, 'repo': 'dmitry-ai/alpha', 'state': 'open', 'url': u3}}, 'project_root': str(root)}
			with patch.object(RepoOwnershipSpecification, 'is_owned_repo', return_value=True):
				part = PrimaryDeliverableCheckpoint.partition_issues(ts, {})
				ev = PrimaryDeliverableCheckpoint.evaluate(ts, {})
				sealed = PrimaryDeliverableCheckpoint.seal_turn_state(dict(ts), {}, sealed_at='2026-12-27T12:00:00+00:00')
			self.assertEqual(([u2], [u3]), (part['blocking_open_urls'], part['open_auxiliary_urls']))
			self.assertEqual(([u2], 1, [u3], [u2], 1), (ev['blocking_open_urls'], ev['blocking_open_count'], ev['open_auxiliary_urls'], sealed['blocking_open_urls'], sealed['blocking_open_count']))
			p_lc = PrimaryDeliverableCheckpoint.partition_issues({'code_lifecycle_check': {'orphan_open_urls': [self._U960]}, 'github_issues': {self._U960: {'actions': ['create'], 'number': 960, 'repo': 'dmitry-ai/harness', 'state': 'open', 'url': self._U960}}}, {})
			self.assertEqual(([self._U960], []), (p_lc['blocking_open_urls'], p_lc['open_auxiliary_urls']))
	# 2026-12-27
	# "Close orphan open issue blind spot in touched repositories":
	# https://github.com/dmitry-ai/harness/issues/1081
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			u1, u2, u3 = ('https://github.com/dmitry-ai/alpha/issues/1', 'https://github.com/dmitry-ai/alpha/issues/2', 'https://github.com/dmitry-ai/alpha/issues/3')
			u4, u5, u6, u7 = ('https://github.com/dmitry-ai/alpha/issues/4', 'https://github.com/dmitry-ai/alpha/issues/5', 'https://github.com/dmitry-ai/alpha/issues/6', 'https://github.com/dmitry-ai/alpha/issues/7')
			ts1 = {'code_lifecycle_check': {'issues': [{'commit_and_push_verified': True, 'url': u1}], 'orphan_open_urls': [u2]}, 'github_issues': {u1: {'actions': ['create', 'close'], 'number': 1, 'repo': 'dmitry-ai/alpha', 'state': 'closed', 'state_reason': 'completed', 'url': u1}, u2: {'actions': ['create'], 'number': 2, 'repo': 'dmitry-ai/alpha', 'state': 'open', 'url': u2}, u3: {'actions': ['create'], 'number': 3, 'repo': 'dmitry-ai/alpha', 'state': 'open', 'url': u3}}, 'project_root': str(root)}
			ts2 = {'code_lifecycle_check': {'deferred_children': [{'children': [u7], 'parent_url': u5}], 'issues': [{'commit_and_push_verified': True, 'url': u6}]}, 'github_issues': {u4: {'actions': ['create'], 'mode': 'design_draft', 'number': 4, 'repo': 'dmitry-ai/alpha', 'state': 'open', 'url': u4}, u5: {'actions': ['create'], 'number': 5, 'repo': 'dmitry-ai/alpha', 'state': 'open', 'url': u5}, u6: {'actions': ['create', 'close'], 'number': 6, 'parent_number': 5, 'repo': 'dmitry-ai/alpha', 'state': 'closed', 'state_reason': 'completed', 'url': u6}, u7: {'actions': ['create'], 'number': 7, 'parent_number': 5, 'repo': 'dmitry-ai/alpha', 'state': 'open', 'url': u7}}, 'project_root': str(root)}
			with patch.object(RepoOwnershipSpecification, 'is_owned_repo', return_value=True):
				p1 = PrimaryDeliverableCheckpoint.partition_issues(ts1, {})
				p2 = PrimaryDeliverableCheckpoint.partition_issues(ts2, {})
			self.assertEqual(([u2, u3], []), (p1['blocking_open_urls'], p1['open_auxiliary_urls']))
			self.assertEqual(([], [u4, u5, u7]), (p2['blocking_open_urls'], p2['open_auxiliary_urls']))
	# 2026-12-27
	# "Close orphan open issue blind spot in touched repositories":
	# https://github.com/dmitry-ai/harness/issues/1081
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			state = self._turn_state(root, {self._U949: {'actions': ['create', 'close'], 'number': 949, 'repo': 'dmitry-ai/harness', 'state': 'closed', 'state_reason': 'completed', 'url': self._U949}, self._U960: {'actions': ['create'], 'number': 960, 'repo': 'dmitry-ai/harness', 'state': 'open', 'url': self._U960}})
			state['project_root'] = str(root)
			state['code_lifecycle_check'] = {'issues': [], 'orphan_open_urls': [self._U960]}
			resp = f'```json\n{{"Issue": "{self._U960}"}}\n```\n'
			with patch.object(RepoOwnershipSpecification, 'is_owned_repo', return_value=True):
				s1 = BlockedReportScopeSpecification.sealed_primary_summary(state, {}, response=resp)
				fresh_lc = {'issues': [{'commit_and_push_verified': True, 'url': self._U960}], 'orphan_open_urls': [], 'verified': True, 'violations': []}
				chk = _build_check_result('primary', 'tk978', 'sha', [], {}, {'lifecycle_chk': fresh_lc, 'turn': {}, 'value': state}, 'Done.')
				ops = {'code_lifecycle_status': lambda *_a, **_k: dict(fresh_lc), 'folder': lambda r: Path(r) / '\ua616/data/turns', 'issue_first_status': lambda *_a, **_k: {'verified': True, 'violations': []}, 'lang_issues': lambda *_a, **_k: [], 'now': lambda: '2026-12-27T12:00:00+00:00', 'persist': lambda _p, _v: None, 'state': lambda _r, _n, _t: (root / 'state.json', state), 'tdd_status': lambda *_a, **_k: {'verified': True, 'violations': []}}
				runner = AnswerPreparer(root, 'Done.', {'turn_key': 'tk978'}, {'conversation_id': '11111111-1111-4111-8111-111111111111'}, {'requests': [{'id': 'r1', 'text': 'go'}]}, _ops=ops)
				with patch('Df.Harness.lib.blocked_report_ops._run_runner_audits'), patch('agent_tools.scope_deferral.check_runner_scope_deferral'), patch.object(AnswerPreparer, '_AnswerPreparer__check_unfinished_work_banner'):
					runner._AnswerPreparer__check_turn_hygiene()
			self.assertEqual(([], [self._U960]), (s1['blocking_open_urls'], s1['documented_open_auxiliary_urls']))
			self.assertEqual(([], [self._U960]), (chk['sealed_primary_summary']['blocking_open_urls'], chk['sealed_primary_summary']['open_auxiliary_urls']))
			self.assertEqual(([], [self._U960]), (state['primary_deliverables_sealed']['blocking_open_urls'], state['primary_deliverables_sealed']['open_auxiliary_urls']))
	# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
	# @used-by :meth:`T33.t11()`
	# @used-by :meth:`T33.t3()`
	# @used-by :meth:`T33.t4()`
	# @used-by :meth:`T33.t6()`
	# @used-by :meth:`T33.t8()`
	@staticmethod
	def _turn_state(root: Path, issues: dict) -> dict:
		return {'compaction_check': {'occurred': False, 'verified': True}, 'conversation_id': '11111111-1111-4111-8111-111111111111', 'delegation_check': {'aa_partial_read_violations': [], 'verified': True}, 'exec5_check': {'verified': True, 'violations': []}, 'github_issues': issues, 'http_fetch_check': {'verified': True, 'violations': []}, 'journal': str(root / '\ua66e'), 'key': 'tk978', 'prepared': {'body_sha256': 'b', 'journal_steps': [1], 'response_file': 'r.md', 'response_sha256': 's'}, 'readiness_check': {'verified': True}, 'status': 'open'}