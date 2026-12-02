# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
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
from problem_report_fixtures import ProblemReportFixtureBuilder
# @used-by :meth:`TurnIssueDisclosureTests.test_doc5_requirement_checker_answer_check_prepare_failures_and_corpus_invariants()`
# @used-by :meth:`TurnIssueDisclosureTests.test_mixed_code_turn_causal_ordering_and_timestamp_fallback()`
# @used-by :meth:`TurnIssueDisclosureTests.test_readonly_scratch_paths_foreign_cid_and_precedence_isolation()`
# @used-by :meth:`TurnIssueDisclosureTests.test_step_295_readonly_and_code_editing_mixed_turns_enforce_omitted_created_problem_issue()`
def _write_issue_with_tool_step(root: Path, repo: str, num: int, *, tool_step: int, state: str='open', parent_number: int | None=None, cid: str='11111111-2222-4333-8444-555555555555', created_at: str | None=None, ev_rel: str='\ua616/KB/Evidence/GitHub') -> Path:
	ev_dir = root / ev_rel / repo.replace('/', '__')
	ev_dir.mkdir(parents=True, exist_ok=True)
	url = f'https://github.com/{repo}/issues/{num}'
	meta = {'Time': '2026-12-02 01:00:00 UTC+3', 'Issue': url, 'Project': {'Name': 'Harness', 'Path': root.as_posix()}, 'Trace': {'Conversation ID': cid, 'Turn': {'Key': 'tk-active-01', 'Tool Step': tool_step}}}
	parent_line = f'Parent: [Issue #{parent_number}](https://github.com/{repo}/issues/{parent_number})  \n\n' if None is not parent_number else ''
	body = '```json\n' + json.dumps(meta, ensure_ascii=False, indent='\t') + '\n```\n\n' + parent_line + 'Observed defect.\n'
	rec = {'url': url, 'html_url': url, 'repo': repo, 'kind': 'issue', 'number': num, 'issue_number': num, 'id': 910000 + num, 'title': f'Defect {num}', 'state': state, 'state_reason': 'completed' if 'closed' == state else None, 'body': body, **({'created_at': created_at} if created_at else {}), **({'parent_number': parent_number, 'parent_url': f'https://github.com/{repo}/issues/{parent_number}'} if None is not parent_number else {})}
	target = ev_dir / f'issue-{num}.json'
	target.write_text(json.dumps(rec, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
	return target
# @used-by :meth:`TurnIssueDisclosureTests.test_doc5_requirement_checker_answer_check_prepare_failures_and_corpus_invariants()`
# @used-by :meth:`TurnIssueDisclosureTests.test_mixed_code_turn_causal_ordering_and_timestamp_fallback()`
# @used-by :meth:`TurnIssueDisclosureTests.test_readonly_scratch_paths_foreign_cid_and_precedence_isolation()`
def _write_trace(base: Path, rows: list[dict], cid: str) -> dict:
	tx = base / 'tx.jsonl'
	tx.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows)), encoding='utf-8')
	return {'platform': 'antigravity', 'conversation_id': cid, 'source_file': str(tx), 'primary': True}
class TurnIssueDisclosureTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_doc5_requirement_checker_answer_check_prepare_failures_and_corpus_invariants(self) -> None:
		from Df.Harness.Grounding.Doc5ReplayAuditor import Doc5ReplayAuditor
		from Df.Harness.Grounding.Doc5RequirementChecker import Doc5RequirementChecker
		self.assertIsNone(Doc5RequirementChecker._EXCLUDED_CLI_RE.search('answer-check'))
		corpus = Doc5ReplayAuditor.audit_corpus(WT_ROOT / 'tests/fixtures/feature_turns')
		self.assertTrue(corpus['valid'], corpus)
		self.assertEqual([], corpus['false_positives'])
		self.assertEqual([], corpus['false_negatives'])
		for subcmd in ('answer-check', 'answer-prepare'):
			with self.subTest(subcmd=subcmd), tempfile.TemporaryDirectory() as td:
				b = ProblemReportFixtureBuilder(Path(td)).with_git_repo()
				ctx = b.build_workspace()
				root, cid = (ctx['root'], ctx['cid'])
				_write_issue_with_tool_step(root, 'dmitry-ai/harness', 419, tool_step=15, state='open', cid=cid)
				rows = [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Audit gates.'}, {'step_index': 10, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': f'python harness.py {subcmd} "{root}" --response-file cand.md'}}]}, {'step_index': 11, 'type': 'GENERIC', 'content': 'Command exited with code 2.\n{"valid": false}'}]
				native = _write_trace(Path(td), rows, cid)
				u419 = 'https://github.com/dmitry-ai/harness/issues/419'
				ts_only = {**ctx['turn_state'], 'github_issues': {u419: {'repo': 'dmitry-ai/harness', 'number': 419, 'url': u419, 'state': 'open', 'last_action': 'create', 'actions': ['create'], 'recorded_conversation_id': cid}}}
				turn_no_acts = {**ctx['turn'], 'issue_actions': []}
				self.assertTrue(Doc5RequirementChecker({'root': root, 'turn': turn_no_acts, 'turn_state': ts_only, 'native': native}).is_required())
				_write_issue_with_tool_step(root, 'dmitry-ai/harness', 419, tool_step=4, state='open', cid=cid)
				self.assertFalse(Doc5RequirementChecker({'root': root, 'turn': turn_no_acts, 'turn_state': ts_only, 'native': native}).is_required())
				_write_issue_with_tool_step(root, 'dmitry-ai/harness', 419, tool_step=15, state='closed', cid=cid)
				self.assertFalse(Doc5RequirementChecker({'root': root, 'turn': turn_no_acts, 'turn_state': ts_only, 'native': native}).is_required())
				_write_issue_with_tool_step(root, 'dmitry-ai/harness', 419, tool_step=15, state='open', cid=cid)
				_write_issue_with_tool_step(root, 'dmitry-ai/harness', 420, tool_step=16, state='open', parent_number=419, cid=cid)
				self.assertFalse(Doc5RequirementChecker({'root': root, 'turn': turn_no_acts, 'turn_state': ts_only, 'native': native}).is_required())
	# @used-by :mod:`unittest`
	def test_mixed_code_turn_causal_ordering_and_timestamp_fallback(self) -> None:
		from Df.Harness.Grounding.ProblemReportEvaluator import ProblemReportEvaluator
		with tempfile.TemporaryDirectory() as td:
			b2 = ProblemReportFixtureBuilder(Path(td)).with_git_repo().add_issue(500, step=2).add_issue(501, step=12).add_issue(502, parent_number=501, step=13).add_issue(503, state='closed', step=14).add_issue(504, step=15).add_issue(506, step=16)
			ctx2 = b2.build_workspace(touched_files=['scripts/app.py'])
			_write_issue_with_tool_step(ctx2['root'], 'dmitry-ai/harness', 500, tool_step=2, state='open', cid=ctx2['cid'], created_at='2026-12-02T01:00:02Z')
			_write_issue_with_tool_step(ctx2['root'], 'dmitry-ai/harness', 506, tool_step=16, state='open', cid=ctx2['cid'], created_at='2026-12-02T01:00:16Z')
			rows2 = [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Fix bug.'}, {'step_index': 10, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python harness.py answer-check "C:/p" --response-file x.md'}}]}, {'step_index': 11, 'type': 'GENERIC', 'content': 'Command exited with code 2.\n{"valid": false}'}]
			nat2 = _write_trace(Path(td), rows2, ctx2['cid'])
			md2 = b2.mixed_problem_markdown([{'issue': 'https://github.com/dmitry-ai/harness/issues/504'}])
			ev2 = ProblemReportEvaluator(ctx2['root'], ctx2['turn'], ctx2['turn_state'], md2, requests=ctx2['requests'], native=nat2).evaluate()
			self.assertFalse(ev2['verified'])
			self.assertTrue(any(('OMITTED_CREATED_PROBLEM_ISSUE' in v and '/issues/506' in v for v in ev2['violations'])), ev2['violations'])
			self.assertFalse(any(('/issues/500' in v or '/issues/501' in v or '/issues/503' in v for v in ev2['violations'])), ev2['violations'])
			ts_ts = {**ctx2['turn_state'], 'readiness_check': {'verified': False, 'gate_id': 'architecture', 'checked_at': '2026-12-02T01:00:10+00:00'}}
			ev_ts = ProblemReportEvaluator(ctx2['root'], ctx2['turn'], ts_ts, md2, requests=ctx2['requests'], native=None).evaluate()
			self.assertTrue(any(('OMITTED_CREATED_PROBLEM_ISSUE' in v and '/issues/506' in v for v in ev_ts['violations'])), ev_ts['violations'])
			self.assertFalse(any(('/issues/500' in v for v in ev_ts['violations'])), ev_ts['violations'])
			ts_step = {**ctx2['turn_state'], 'admission_failure': {'detail': 'blocked', 'step': 10}}
			ev_st = ProblemReportEvaluator(ctx2['root'], ctx2['turn'], ts_step, md2, requests=ctx2['requests'], native=None).evaluate()
			self.assertTrue(any(('OMITTED_CREATED_PROBLEM_ISSUE' in v and '/issues/506' in v for v in ev_st['violations'])), ev_st['violations'])
			self.assertFalse(any(('/issues/500' in v for v in ev_st['violations'])), ev_st['violations'])
			ts_no_anchor = {**ctx2['turn_state'], 'readiness_check': {'verified': False, 'gate_id': 'architecture'}}
			self.assertEqual([], ProblemReportEvaluator(ctx2['root'], ctx2['turn'], ts_no_anchor, md2, requests=ctx2['requests'], native=None).evaluate()['violations'])
	# @used-by :mod:`unittest`
	def test_readonly_scratch_paths_foreign_cid_and_precedence_isolation(self) -> None:
		from Df.Harness.Grounding.Doc5RequirementChecker import Doc5RequirementChecker
		from Df.Harness.Grounding.ProblemReportEvaluator import ProblemReportEvaluator
		from Df.Harness.lib.issue_turn import dfh_issue_evidence_files
		foreign_cid = '99999999-aaaa-4bbb-8ccc-dddddddddddd'
		with tempfile.TemporaryDirectory() as td:
			b = ProblemReportFixtureBuilder(Path(td)).with_git_repo().add_issue(410, step=5).add_issue(419, step=20)
			ctx = b.build_workspace(touched_files=[str(Path(td) / 'proj/\ua616/data/scratch/answer-active.md'), str(Path(td) / 'proj/\ua616/data/scratch/issue-419.md')])
			root, cid = (ctx['root'], ctx['cid'])
			_write_issue_with_tool_step(root, 'dmitry-ai/harness', 419, tool_step=20, state='open', cid=cid)
			_write_issue_with_tool_step(root, 'dmitry-ai/harness', 488, tool_step=21, state='open', cid=foreign_cid)
			(root / '\ua616/data/turns/other-turn.json').write_text(json.dumps({'status': 'open', 'conversation_id': foreign_cid}), encoding='utf-8')
			u419, u488, u490 = (f'https://github.com/dmitry-ai/harness/issues/{n}' for n in (419, 488, 490))
			list_ts = {**ctx['turn_state'], 'github_issues': [ctx['turn_state']['github_issues']['https://github.com/dmitry-ai/harness/issues/410'], {'repo': 'dmitry-ai/harness', 'number': 419, 'url': u419, 'state': 'open', 'last_action': 'create', 'actions': ['create'], 'recorded_conversation_id': cid}, {'repo': 'dmitry-ai/harness', 'number': 488, 'url': u488, 'state': 'open', 'last_action': 'create', 'actions': ['create'], 'recorded_conversation_id': cid}, {'repo': 'dmitry-ai/harness', 'number': 490, 'url': u490, 'state': 'open', 'last_action': 'create', 'actions': ['create'], 'parent_number': 419, 'recorded_conversation_id': foreign_cid}]}
			md_omit = b.mixed_problem_markdown([{'issue': 'https://github.com/dmitry-ai/harness/issues/410'}])
			ev = ProblemReportEvaluator(root, ctx['turn'], list_ts, md_omit, requests=ctx['requests']).evaluate()
			self.assertFalse(ev['verified'])
			self.assertTrue(any(('OMITTED_CREATED_PROBLEM_ISSUE' in v and '/issues/419' in v for v in ev['violations'])), ev['violations'])
			self.assertFalse(any(('/issues/488' in v for v in ev['violations'])), ev['violations'])
			rows = [{'step_index': 10, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': f'python harness.py answer-check "{root}"'}}]}, {'step_index': 11, 'type': 'GENERIC', 'content': 'Command exited with code 2.\n{"valid": false}'}]
			nat = _write_trace(Path(td), rows, cid)
			ts_foreign = {**ctx['turn_state'], 'github_issues': [{'repo': 'dmitry-ai/harness', 'number': 488, 'url': u488, 'state': 'open', 'last_action': 'create', 'actions': ['create'], 'recorded_conversation_id': cid}]}
			self.assertFalse(Doc5RequirementChecker({'root': root, 'turn': {**ctx['turn'], 'issue_actions': []}, 'turn_state': ts_foreign, 'native': nat}).is_required())
			p_legacy = _write_issue_with_tool_step(root, 'dmitry-ai/harness', 419, tool_step=20, state='closed', cid=cid, ev_rel='_/\ua616/KB/Evidence/GitHub')
			self.assertEqual(p_legacy.resolve(), dfh_issue_evidence_files(root, 'dmitry-ai/harness', 419)[0])
			code_touch = {**ctx['turn'], 'touched_files': [str(root / '\u2c0f/\u227b/\u2655/\u26ef/scripts/app.py')]}
			self.assertTrue(ProblemReportEvaluator(root, code_touch, ctx['turn_state'], md_omit, requests=ctx['requests']).evaluate()['verified'])
	# @used-by :mod:`unittest`
	def test_step_295_readonly_and_code_editing_mixed_turns_enforce_omitted_created_problem_issue(self) -> None:
		from Df.Harness.Gate.AnswerChecksGate import AnswerChecksGate
		from Df.Harness.Gate.StopChecksGate import StopChecksGate
		from Df.Harness.Grounding.ProblemReportEvaluator import ProblemReportEvaluator
		from Df.Harness.Issue.TurnAuditor import TurnAuditor
		from Df.Harness.Meta.Builders import Builders
		with tempfile.TemporaryDirectory() as td:
			b = ProblemReportFixtureBuilder(Path(td)).with_git_repo().add_issue(410, step=5).add_issue(411, step=6).add_issue(412, step=7).add_issue(419, step=20)
			ctx = b.build_workspace()
			root, cid = (ctx['root'], ctx['cid'])
			_write_issue_with_tool_step(root, 'dmitry-ai/harness', 419, tool_step=20, state='open', cid=cid)
			resp_omit = b.mixed_problem_markdown([{'issue': 'https://github.com/dmitry-ai/harness/issues/410'}, {'issue': 'https://github.com/dmitry-ai/harness/issues/411'}, {'issue': 'https://github.com/dmitry-ai/harness/issues/412'}])
			ev_bad = ProblemReportEvaluator(root, ctx['turn'], ctx['turn_state'], resp_omit, requests=ctx['requests']).evaluate()
			self.assertFalse(ev_bad['verified'])
			self.assertTrue(any(('OMITTED_CREATED_PROBLEM_ISSUE' in v and '/issues/419' in v for v in ev_bad['violations'])), ev_bad['violations'])
			ta_bad = TurnAuditor(root, ctx['turn'], ctx['turn_state'], response=resp_omit).audit()
			self.assertTrue(any(('UNDISCLOSED_TURN_ISSUE' in v and '/issues/419' in v for v in ta_bad['violations'])), ta_bad['violations'])
			gate_ctx = {'role': 'primary', 'root': root, 'turn': ctx['turn'], 'value': ctx['turn_state'], 'native': None, 'response': resp_omit, 'doc4_errs': [], 'link_errs': [], 'prob_errs': [], 'source_errs': [], 'lang_errs': [], 'exec5_chk': {'verified': True}, 'http_chk': {'verified': True}, 'comp_chk': {'verified': True}, 'evicted_cited': [], 'del_chk': {'verified': True}, 'issue_first_chk': {'verified': True}, 'lifecycle_chk': ta_bad, 'tdd_chk': {'verified': True}, 'wf_errs': []}
			_, g_checks = AnswerChecksGate().run(gate_ctx)
			self.assertFalse(g_checks['problem_report'])
			self.assertFalse(g_checks['code_lifecycle'])
			self.assertIsNotNone(StopChecksGate().run({'status': 'prepared', 'prepared': {}, 'readiness_check': {'verified': True}, 'problem_report_check': ev_bad}))
			self.assertEqual('https://github.com/dmitry-ai/harness/issues/410', Builders.build_problem(issue_url='https://github.com/dmitry-ai/harness/issues/410', project_root=root, env={'ANTIGRAVITY_CONVERSATION_ID': cid})['Issue'])
			resp_all = b.mixed_problem_markdown([{'issue': f'https://github.com/dmitry-ai/harness/issues/{n}'} for n in (410, 411, 412, 419)])
			self.assertTrue(ProblemReportEvaluator(root, ctx['turn'], ctx['turn_state'], resp_all, requests=ctx['requests']).evaluate()['verified'])
	# @used-by :mod:`unittest`
	def test_turn_issue_disclosure_specification_rejects_omitted_mutations_and_allows_fetch_or_disclosed(self) -> None:
		from Df.Harness.Issue.TurnIssueDisclosureSpecification import TurnIssueDisclosureSpecification
		from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
		u419, u420, u421, u422, u423 = (f'https://github.com/dmitry-ai/harness/issues/{n}' for n in (419, 420, 421, 422, 423))
		turn_issues = {
			u419: {'url': u419, 'repo': 'dmitry-ai/harness', 'number': 419, 'state': 'open', 'last_action': 'create', 'actions': ['create']},
			u420: {'url': u420, 'repo': 'dmitry-ai/harness', 'number': 420, 'state': 'open', 'last_action': 'edit', 'actions': ['edit']},
			u421: {'url': u421, 'repo': 'dmitry-ai/harness', 'number': 421, 'state': 'closed', 'last_action': 'close', 'actions': ['close']},
			u422: {'url': u422, 'repo': 'dmitry-ai/harness', 'number': 422, 'state': 'open', 'last_action': 'comment', 'actions': ['comment']},
			u423: {'url': u423, 'repo': 'dmitry-ai/harness', 'number': 423, 'state': 'open', 'last_action': 'fetch', 'actions': ['fetch']},
		}
		self.assertEqual([], TurnIssueDisclosureSpecification(turn_issues, None).validate())
		errs = TurnIssueDisclosureSpecification(turn_issues, 'Only mentions #41 and unrelated prose.').validate()
		self.assertEqual(4, len(errs), errs)
		self.assertTrue(all(('UNDISCLOSED_TURN_ISSUE' in e for e in errs)))
		self.assertFalse(any(('/issues/423' in e for e in errs)))
		hdr_only = HeaderRenderer.prepend('Plain prose without links.', {'Time': '2026-12-02 01:00:00 UTC+3', 'Issue': u419, 'Project': {'Name': 'Harness', 'Path': 'C:/work/h'}})
		self.assertTrue(any(('/issues/419' in e for e in TurnIssueDisclosureSpecification({u419: turn_issues[u419]}, hdr_only).validate())))
		ok_prose = f'Disclosed {u419}, dmitry-ai/harness#420, {u421}, and [comment]({u422}).  \n'
		self.assertEqual([], TurnIssueDisclosureSpecification(turn_issues, ok_prose).validate())
if '__main__' == __name__:
	unittest.main()
