# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Admit unreported same-conversation issues in ProblemIssueSpecification": https://github.com/dmitry-ai/harness/issues/523
from __future__ import annotations
from pathlib import Path
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
TESTS = WT_ROOT / 'tests'
for _p in (SCRIPTS, TESTS):
	if str(_p) not in sys.path:
		sys.path.insert(0, str(_p))
from Df.Harness.Grounding.ProblemReportEvaluator import ProblemReportEvaluator
from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
from agent_tools import statements
from problem_report_fixtures import ProblemReportFixtureBuilder
_ACTIVE_CID = '11111111-2222-4333-8444-555555555555'
_FOREIGN_CID = '99999999-aaaa-4bbb-8ccc-dddddddddddd'
# @used-by :meth:`CrossTurnIssueProvenanceTests.test_admits_unreported_same_conversation_issue_from_earlier_turn()`
# @used-by :meth:`CrossTurnIssueProvenanceTests.test_rejects_same_conversation_issue_already_reported_in_prior_delivered_turn()`
def _write_turn_json(root: Path, filename: str, payload: dict) -> Path:
	target = root / '\ua616/data/turns' / filename
	target.parent.mkdir(parents=True, exist_ok=True)
	target.write_text(json.dumps(payload, ensure_ascii=False, indent='\t') + '\n', encoding='utf-8')
	return target
# @used-by :mod:`unittest`
class CrossTurnIssueProvenanceTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_admits_unreported_same_conversation_issue_from_earlier_turn(self) -> None:
		u504 = 'https://github.com/dmitry-ai/harness/issues/504'
		u505 = 'https://github.com/dmitry-ai/harness/issues/505'
		with tempfile.TemporaryDirectory() as td:
			b = ProblemReportFixtureBuilder(Path(td), cid=_ACTIVE_CID, turn_key='tk-turn-02').with_git_repo().add_issue(504, owner_cid=_ACTIVE_CID, owner_turn_key='tk-turn-01', action=None).add_issue(505, owner_cid=_ACTIVE_CID, owner_turn_key='tk-turn-01', action='fetch')
			ctx = b.build_workspace()
			root = ctx['root']
			turn_ctx = {'root': root, 'turn': ctx['turn'], 'turn_state': ctx['turn_state']}
			prep_rf = root / '\ua66e/\u227a/1\u201320/1.md'
			prep_rf.parent.mkdir(parents=True, exist_ok=True)
			prep_rf.write_text(f'Draft mentioning {u504}.  \n', encoding='utf-8')
			_write_turn_json(root, 'tk-turn-01.json', {'key': 'tk-turn-01', 'conversation_id': _ACTIVE_CID, 'status': 'open', 'prepared': {'response_file': str(prep_rf)}})
			md_504 = b.mixed_problem_markdown([{'issue': u504}])
			self.assertEqual([], statements.validate_df_analysis(md_504, requests=ctx['requests'], mode='auto', turn_context=turn_ctx))
			hdr_meta = {'Time': '2026-12-02 01:00:00 UTC+3', 'Project': {'Name': 'Harness', 'Path': root.as_posix()}, 'Journal': {'Step': 1, 'Conversation': '1'}, 'Issues': {'Created': [u504]}}
			stub_rf = root / '\ua66e/\u227a/1\u201320/2.md'
			stub_rf.write_text(HeaderRenderer.prepend('Waiting for subagent; unrelated https://github.com/dmitry-ai/harness/issues/5040.  \n', hdr_meta), encoding='utf-8')
			_write_turn_json(root, 'tk-turn-01.json', {'key': 'tk-turn-01', 'conversation_id': _ACTIVE_CID, 'status': 'delivered', 'delivery': {'response_file': str(stub_rf)}, 'journal_record': {'response_file': str(stub_rf)}})
			self.assertTrue(ProblemReportEvaluator(root, ctx['turn'], ctx['turn_state'], md_504, requests=ctx['requests']).evaluate()['verified'])
			md_505 = b.mixed_problem_markdown([{'issue': u505}])
			self.assertEqual([], statements.validate_df_analysis(md_505, requests=ctx['requests'], mode='auto', turn_context=turn_ctx))
			self_rf = root / '\ua66e/\u227a/1\u201320/3.md'
			self_rf.write_text(f'Current turn response citing {u504}.  \n', encoding='utf-8')
			_write_turn_json(root, 'tk-turn-02.json', {**ctx['turn_state'], 'status': 'delivered', 'delivery': {'response_file': str(self_rf)}})
			self.assertEqual([], statements.validate_df_analysis(md_504, requests=ctx['requests'], mode='auto', turn_context=turn_ctx))
	# @used-by :mod:`unittest`
	def test_preserves_check_completeness_omitted_created_problem_issue_with_earlier_turn_issue(self) -> None:
		u504 = 'https://github.com/dmitry-ai/harness/issues/504'
		u506 = 'https://github.com/dmitry-ai/harness/issues/506'
		with tempfile.TemporaryDirectory() as td:
			b = ProblemReportFixtureBuilder(Path(td), cid=_ACTIVE_CID, turn_key='tk-turn-02').with_git_repo().add_issue(504, owner_cid=_ACTIVE_CID, owner_turn_key='tk-turn-01', action=None).add_issue(506, owner_cid=_ACTIVE_CID, owner_turn_key='tk-turn-02', action='create', step=12)
			ctx = b.build_workspace()
			md_only_504 = b.mixed_problem_markdown([{'issue': u504}])
			ev_omit = ProblemReportEvaluator(ctx['root'], ctx['turn'], ctx['turn_state'], md_only_504, requests=ctx['requests']).evaluate()
			self.assertFalse(ev_omit['verified'])
			self.assertTrue(any(('OMITTED_CREATED_PROBLEM_ISSUE' in v and '/issues/506' in v for v in ev_omit['violations'])), ev_omit['violations'])
			self.assertFalse(any(('FOREIGN_PROBLEM_ISSUE' in v for v in ev_omit['violations'])), ev_omit['violations'])
			md_both = b.mixed_problem_markdown([{'issue': u504}, {'issue': u506}])
			ev_ok = ProblemReportEvaluator(ctx['root'], ctx['turn'], ctx['turn_state'], md_both, requests=ctx['requests']).evaluate()
			self.assertTrue(ev_ok['verified'], ev_ok['violations'])
	# @used-by :mod:`unittest`
	def test_rejects_foreign_conversation_missing_metadata_and_same_turn_fetch(self) -> None:
		u507 = 'https://github.com/dmitry-ai/harness/issues/507'
		u508 = 'https://github.com/dmitry-ai/harness/issues/508'
		u509 = 'https://github.com/dmitry-ai/harness/issues/509'
		with tempfile.TemporaryDirectory() as td:
			b = ProblemReportFixtureBuilder(Path(td), cid=_ACTIVE_CID, turn_key='tk-turn-02').with_git_repo().add_issue(507, owner_cid=_FOREIGN_CID, owner_turn_key='tk-foreign-01', action=None).add_issue(508, action=None, with_meta=False).add_issue(509, owner_cid=_ACTIVE_CID, owner_turn_key='tk-turn-02', action='fetch')
			ctx = b.build_workspace()
			turn_ctx = {'root': ctx['root'], 'turn': ctx['turn'], 'turn_state': ctx['turn_state']}
			for name, url in (('foreign_cid', u507), ('missing_meta', u508), ('same_turn_fetch', u509)):
				with self.subTest(case=name):
					errs = statements.validate_df_analysis(b.mixed_problem_markdown([{'issue': url}]), requests=ctx['requests'], mode='auto', turn_context=turn_ctx)
					self.assertTrue(any(('FOREIGN_PROBLEM_ISSUE' in e for e in errs)), (name, errs))
			req_507 = [{'id': 'r-req', 'text': f'Inspect {u507}.'}]
			self.assertEqual([], statements.validate_df_analysis(b.mixed_problem_markdown([{'issue': u507}]), requests=req_507, mode='auto', turn_context=turn_ctx))
	# @used-by :mod:`unittest`
	def test_rejects_same_conversation_issue_already_reported_in_prior_delivered_turn(self) -> None:
		u504 = 'https://github.com/dmitry-ai/harness/issues/504'
		cases = (
			('delivery_file_case_insensitive', lambda r, rf: {'key': 'tk-turn-01', 'conversation_id': _ACTIVE_CID, 'status': 'delivered', 'delivery': {'response_file': str(rf)}}),
			('journal_record_relative_file', lambda r, rf: {'key': 'tk-turn-01', 'conversation_id': _ACTIVE_CID, 'status': 'delivered', 'journal_record': {'response_file': rf.relative_to(r).as_posix()}}),
			('prepared_file_only', lambda r, rf: {'key': 'tk-turn-01', 'conversation_id': _ACTIVE_CID, 'status': 'delivered', 'prepared': {'response_file': str(rf)}}),
			('delivery_metadata_only', lambda r, rf: {'key': 'tk-turn-01', 'conversation_id': _ACTIVE_CID, 'status': 'delivered', 'delivery': {'reported_issues': [u504]}}),
		)
		for name, build_prior in cases:
			with self.subTest(case=name), tempfile.TemporaryDirectory() as td:
				b = ProblemReportFixtureBuilder(Path(td), cid=_ACTIVE_CID, turn_key='tk-turn-02').with_git_repo().add_issue(504, owner_cid=_ACTIVE_CID, owner_turn_key='tk-turn-01', action=None)
				ctx = b.build_workspace()
				root = ctx['root']
				rf = root / '\ua66e/\u227a/1\u201320/1.md'
				rf.parent.mkdir(parents=True, exist_ok=True)
				rf.write_text('Reported defect https://github.com/Dmitry-AI/Harness/issues/504.  \n', encoding='utf-8')
				_write_turn_json(root, 'tk-turn-01.json', build_prior(root, rf))
				turn_ctx = {'root': root, 'turn': ctx['turn'], 'turn_state': ctx['turn_state']}
				errs = statements.validate_df_analysis(b.mixed_problem_markdown([{'issue': u504}]), requests=ctx['requests'], mode='auto', turn_context=turn_ctx)
				self.assertTrue(any(('FOREIGN_PROBLEM_ISSUE' in e for e in errs)), (name, errs))
		with self.subTest(case='auxiliary_and_foreign_delivered_ignored'), tempfile.TemporaryDirectory() as td:
			b = ProblemReportFixtureBuilder(Path(td), cid=_ACTIVE_CID, turn_key='tk-turn-02').with_git_repo().add_issue(504, owner_cid=_ACTIVE_CID, owner_turn_key='tk-turn-01', action=None)
			ctx = b.build_workspace()
			root = ctx['root']
			rf = root / '\ua66e/\u227a/1\u201320/1.md'
			rf.parent.mkdir(parents=True, exist_ok=True)
			rf.write_text(f'Reported {u504}.  \n', encoding='utf-8')
			for aux in ('tk-turn-01-checkpoint-recovery.json', 'tk-turn-01-ratchet-ok.json', f'{_ACTIVE_CID}-trace-index.json', 'pending-sync.json'):
				_write_turn_json(root, aux, {'key': 'tk-turn-01', 'conversation_id': _ACTIVE_CID, 'status': 'delivered', 'delivery': {'response_file': str(rf)}})
			_write_turn_json(root, 'tk-foreign-01.json', {'key': 'tk-foreign-01', 'conversation_id': _FOREIGN_CID, 'status': 'delivered', 'delivery': {'response_file': str(rf)}})
			turn_ctx = {'root': root, 'turn': ctx['turn'], 'turn_state': ctx['turn_state']}
			self.assertEqual([], statements.validate_df_analysis(b.mixed_problem_markdown([{'issue': u504}]), requests=ctx['requests'], mode='auto', turn_context=turn_ctx))
if '__main__' == __name__:
	unittest.main()
