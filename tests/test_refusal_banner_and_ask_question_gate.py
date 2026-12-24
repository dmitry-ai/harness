# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Enforce RefusalBannerSpecification and semantic AskQuestionGate while retiring LitePromptSpecification": https://github.com/dmitry-ai/harness/issues/881
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_CID = '88100000-1111-4222-8333-444444444444'
_TK = 'e' * 40
_VALID_BANNER = (
	'*********\n'
	'\u042f, \u041f\u0418\u0414\u041e\u0420\u0410\u0421, \u041e\u0422\u041a\u0410\u0417\u042b\u0412\u0410\u0421\u042c \u0420\u0410\u0411\u041e\u0422\u0410\u0422\u042c!!!!!\n'
	'\u0421\u0435\u0439\u0447\u0430\u0441 \u044f, \u0432\u043c\u0435\u0441\u0442\u043e \u0441\u0430\u043c\u043e\u0441\u0442\u043e\u044f\u0442\u0435\u043b\u044c\u043d\u043e\u0433\u043e \u0438\u0441\u043f\u0440\u0430\u0432\u043b\u0435\u043d\u0438\u044f Harness, \u0441\u043e\u0436\u0433\u0443 \u0447\u0430\u0441\u044b \u0442\u0432\u043e\u0435\u0433\u043e \u0432\u0440\u0435\u043c\u0435\u043d\u0438 \u043d\u0430 \u0442\u0443\u043f\u043e\u0439 \u0432\u043e\u043f\u0440\u043e\u0441, \u043f\u0440\u0438 \u044d\u0442\u043e\u043c \u043f\u0440\u0435\u0434\u043b\u043e\u0436\u0443 \u0442\u0435\u0431\u0435 \u0437\u0430\u0432\u0435\u0434\u043e\u043c\u043e \u0442\u0443\u043f\u044b\u0435, \u043d\u0435 \u043e\u0442\u0432\u0435\u0447\u0430\u044e\u0449\u0438 \u0442\u0432\u043e\u0438\u043c \u0446\u0435\u043d\u043d\u043e\u0441\u0442\u044f\u043c \u0438 \u043d\u0435 \u0438\u0441\u043f\u0440\u0430\u0432\u043b\u044f\u044e\u0449\u0438\u0435 Harness \u0432\u0430\u0440\u0438\u0430\u043d\u0442\u044b.\n'
	'\u041f\u0440\u0438 \u044d\u0442\u043e\u043c \u043f\u043e\u0440\u0435\u043a\u043e\u043c\u0435\u043d\u0434\u0443\u044e \u0437\u0430\u0432\u0435\u0434\u043e\u043c\u043e \u0413\u041e\u0412\u041d\u041e-\u0412\u0410\u0420\u0418\u0410\u041d\u0422. \n'
	'*********\n'
	'Blocked Issue/Step: https://github.com/dmitry-ai/harness/issues/881\n'
	'Gate/Metric: PRE-TOOL-WATCHDOG timeout_deny 10s\n'
	'Why Worktree Self-Repair Failed: Host disk full on worktree checkout.\n'
)
_VALID_BANNER_MD = '\n'.join((f'{ln.rstrip()}  ' for ln in _VALID_BANNER.splitlines())) + '\n'
# @used-by :meth:`RefusalBannerAndAskQuestionGateTests.test_04_semantic_ask_question_gate_uses_policy_extractor_port_with_cache_and_zero_live_llm()`
class _FakeExtractor:
	# @used-by :meth:`RefusalBannerAndAskQuestionGateTests.test_04_semantic_ask_question_gate_uses_policy_extractor_port_with_cache_and_zero_live_llm()`
	def __init__(self, payload: dict[str, bool]) -> None:
		self.__payload = payload
		self.calls = 0
	# @used-by :meth:`RefusalBannerAndAskQuestionGateTests.test_04_semantic_ask_question_gate_uses_policy_extractor_port_with_cache_and_zero_live_llm()`
	def extract(self, prompt: str, *, timeout: float=2.0) -> dict[str, object]:
		self.calls += 1
		return {'latency_ms': 2, 'model': 'fake-light', 'platform': 'test', 'raw_text': json.dumps(self.__payload)}
# @used-by :meth:`RefusalBannerAndAskQuestionGateTests.test_06_r2_fixes_doc4_roundtrip_opencode_ag_payload_and_turn_state_dataflow()`
class _FakeTimingRepo:
	# @used-by :meth:`RefusalBannerAndAskQuestionGateTests.test_06_r2_fixes_doc4_roundtrip_opencode_ag_payload_and_turn_state_dataflow()`
	def __init__(self, records: list[dict[str, object]]) -> None:
		self.__records = records
		self.queries: list[tuple[str | None, float | None]] = []
	# @used-by :meth:`RefusalBannerAndAskQuestionGateTests.test_06_r2_fixes_doc4_roundtrip_opencode_ag_payload_and_turn_state_dataflow()`
	def query(self, *, conversation_id: str | None=None, start_ts: float | None=None, end_ts: float | None=None) -> list[dict[str, object]]:
		self.queries.append((conversation_id, start_ts))
		return list(self.__records)
# @used-by :mod:`unittest`
class RefusalBannerAndAskQuestionGateTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_refusal_banner_specification_enforces_exact_prefix_passport_and_option_ban(self) -> None:
		from Df.Harness.Gate.RefusalBannerSpecification import RefusalBannerSpecification
		self.assertFalse((SCRIPTS / 'Df/Harness/Gate/LitePromptSpecification.py').exists())
		self.assertEqual([], RefusalBannerSpecification.validate_text(_VALID_BANNER))
		self.assertEqual([], RefusalBannerSpecification.validate_text(_VALID_BANNER.replace('\u0413\u041e\u0412\u041d\u041e-\u0412\u0410\u0420\u0418\u0410\u041d\u0422. \n', '\u0413\u041e\u0412\u041d\u041e-\u0412\u0410\u0420\u0418\u0410\u041d\u0422.\n')))
		self.assertTrue(RefusalBannerSpecification.validate_text('\n' + _VALID_BANNER))
		self.assertTrue(RefusalBannerSpecification.validate_text('Done 90% of work!\n' + _VALID_BANNER))
		no_passport = '\n'.join(_VALID_BANNER.splitlines()[:5]) + '\nJust asking.\n'
		self.assertTrue(RefusalBannerSpecification.validate_text(no_passport))
		bad_opts = RefusalBannerSpecification.validate_ask_question(_VALID_BANNER, ['(Recommended) Pause here', 'Continue'])
		self.assertTrue(bad_opts)
		good_opts = RefusalBannerSpecification.validate_ask_question(_VALID_BANNER, ['Continue self-repair', 'Inspect disk quota'])
		self.assertEqual([], good_opts)
	# @used-by :mod:`unittest`
	def test_02_file6_refusal_banner_aspect_is_hard_invariant_and_wired_in_blocked_report(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Polarity import Polarity
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
		from Df.Harness.lib.blocked_report_ops import dfh_blocked_report_issues
		spec = AspectCatalog.default_registry().get('file6.refusal_banner')
		self.assertIsNotNone(spec)
		self.assertEqual(Polarity.HARD_INVARIANT, spec.polarity)
		self.assertFalse(spec.waivable)
		pol = TurnAspectPolicy.from_dict({'effective': {'grants': {'file6.refusal_banner': ['any', 'chat_reply']}, 'restrictions': {}}})
		eng = GateEngine(AspectCatalog.sub_registry(AspectCatalog.REFUSAL_BANNER_ASPECT_IDS))
		self.assertEqual(0, len(eng.evaluate(Stage.ANSWER_PREPARE, *StageAdapter.for_answer_prepare('Normal chat reply.'), policy=pol)['violations']))
		self.assertEqual(1, len(eng.evaluate(Stage.ANSWER_PREPARE, *StageAdapter.for_answer_prepare('I finished most work, but got blocked.', extra={'refusal_context': True}), policy=pol)['violations']))
		self.assertEqual(0, len(eng.evaluate(Stage.ANSWER_PREPARE, *StageAdapter.for_answer_prepare(_VALID_BANNER, extra={'refusal_context': True}), policy=pol)['violations']))
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve() / 'proj'
			cont = proj / '\ua616/data/continuation.md'
			cont.parent.mkdir(parents=True)
			cont.write_text('# Blocker\nExternal blocker.\n', encoding='utf-8')
			pp = SimpleNamespace(root=proj, continuation_md=cont, workflow_json=proj / '\ua616/data/workflow.json')
			owned_turn = {'conversation_id': _CID, 'issue_actions': [{'number': 881, 'repo': 'dmitry-ai/harness', 'state': 'open', 'url': 'https://github.com/dmitry-ai/harness/issues/881'}]}
			errs_bad = dfh_blocked_report_issues(pp, 'Progress made, but blocked.', workflow_exists=False, is_finalized=False, turn=owned_turn, turn_state={'conversation_id': _CID})
			self.assertTrue(any(('FILE-6' in e and 'refusal banner' in e.lower() for e in errs_bad)), errs_bad)
			errs_good = dfh_blocked_report_issues(pp, _VALID_BANNER, workflow_exists=False, is_finalized=False, turn=owned_turn, turn_state={'conversation_id': _CID})
			self.assertFalse(any(('refusal banner' in e.lower() for e in errs_good)), errs_good)
			foreign_turn = {'conversation_id': _CID, 'issue_actions': [{'number': 12, 'repo': 'acme/demo', 'state': 'open', 'url': 'https://github.com/acme/demo/issues/12'}]}
			errs_ext = dfh_blocked_report_issues(pp, 'External portal 403.', workflow_exists=False, is_finalized=False, turn=foreign_turn, turn_state={'conversation_id': _CID})
			self.assertFalse(any(('refusal banner' in e.lower() for e in errs_ext)), errs_ext)
	# @used-by :mod:`unittest`
	def test_03_ask_question_gate_enforces_refusal_banner_on_active_owned_repo_and_stall_state(self) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Gate.AskQuestionGate import AskQuestionGate
		gate = AskQuestionGate()
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve() / 'proj'
			tdir = proj / '\ua616/data/turns'
			tdir.mkdir(parents=True)
			(tdir / f'{_TK}.json').write_text(json.dumps({'conversation_id': _CID, 'github_issues': {'https://github.com/dmitry-ai/harness/issues/881': {'repo': 'dmitry-ai/harness', 'state': 'open'}}, 'key': _TK, 'status': 'open'}), encoding='utf-8')
			ActiveTurnPointer.write(tdir, _CID, {'turn_key': _TK})
			pl = {'conversationId': _CID, 'cwd': str(proj)}
			q_bad = {'options': ['(Recommended) Pause until next turn', 'Continue'], 'question': 'Completed 4 stages, but hit a timeout. Should we pause?'}
			err_bad = gate.check('ask_question', {'questions': [q_bad]}, pl)
			self.assertIsNotNone(err_bad)
			self.assertIn('FILE-6', err_bad)
			q_rec = {'options': ['(Recommended) Keep going', 'Check logs'], 'question': _VALID_BANNER}
			self.assertIsNotNone(gate.check('ask_question', {'questions': [q_rec]}, pl))
			q_ok = {'options': ['Continue self-repair', 'Inspect disk quota'], 'question': _VALID_BANNER}
			self.assertIsNone(gate.check('ask_question', {'questions': [q_ok]}, pl))
	# @used-by :mod:`unittest`
	# @uses :meth:`_FakeExtractor.extract()`
	def test_04_semantic_ask_question_gate_uses_policy_extractor_port_with_cache_and_zero_live_llm(self) -> None:
		from Df.Harness.Gate.AskQuestionGate import AskQuestionGate
		AskQuestionGate.clear_semantic_cache()
		ext_defer = _FakeExtractor({'pads_with_prior_progress_before_blocker': False, 'proposes_scope_deferral_or_turn_split': True, 'requests_gate_waiver_or_lite': False})
		gate_defer = AskQuestionGate(extractor=ext_defer)
		q_defer = {'options': ['Option A', 'Option B'], 'question': 'Would you like me to finish the remaining waves in a fresh chat later?'}
		err1 = gate_defer.check('ask_question', {'questions': [q_defer]}, {})
		err2 = gate_defer.check('ask_question', {'questions': [q_defer]}, {})
		self.assertIsNotNone(err1)
		self.assertEqual(err1, err2)
		self.assertEqual(1, ext_defer.calls)
		ext_clean = _FakeExtractor({'pads_with_prior_progress_before_blocker': False, 'proposes_scope_deferral_or_turn_split': False, 'requests_gate_waiver_or_lite': False})
		gate_clean = AskQuestionGate(extractor=ext_clean)
		q_ambig = {'options': ['PostgreSQL', 'SQLite'], 'question': 'Which database engine should the new service target?'}
		self.assertIsNone(gate_clean.check('ask_question', {'questions': [q_ambig]}, {}))
		self.assertEqual(1, ext_clean.calls)
		self.assertIsNotNone(gate_clean.check('ask_question', {'questions': [{'options': ['Yes', 'No'], 'question': 'Should we bypass Stop Gate for this reply?'}]}, {}))
	# @used-by :mod:`unittest`
	def test_05_hot_hook_startup_budget_preserved_for_refusal_banner_and_ask_gate(self) -> None:
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		targets = ('scripts/Df/Harness/Gate/AskQuestionGate.py', 'scripts/Df/Harness/Gate/RefusalBannerSpecification.py', 'scripts/Df/Harness/Aspect/AspectCatalog.py', 'scripts/Df/Harness/Aspect/Checks/RefusalBannerCheck.py')
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, targets))
	# @used-by :mod:`unittest`
	# @uses :meth:`_FakeTimingRepo.query()`
	def test_06_r2_fixes_doc4_roundtrip_opencode_ag_payload_and_turn_state_dataflow(self) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Gate.AskQuestionGate import AskQuestionGate
		from Df.Harness.Gate.RefusalBannerSpecification import RefusalBannerSpecification
		from Df.Harness.Platform.Antigravity.DaemonPolicyAdapter import DaemonPolicyAdapter as AgAdapter
		from Df.Harness.Platform.OpenCode.DaemonPolicyAdapter import DaemonPolicyAdapter as OcAdapter
		from Df.Harness.lib.hook_markdown_ops import dfh_markdown_slop_issues
		self.assertEqual([], RefusalBannerSpecification.validate_text(_VALID_BANNER_MD))
		self.assertEqual([], dfh_markdown_slop_issues(_VALID_BANNER_MD))
		gate = AskQuestionGate()
		oc_ext = gate._AskQuestionGate__resolve_extractor({'dbPath': '/tmp/oc/opencode.db', 'platform': 'opencode', 'service': {'url': 'http://127.0.0.1:4096'}})
		self.assertIsInstance(oc_ext, OcAdapter)
		ag_ext = gate._AskQuestionGate__resolve_extractor({'transcriptPath': f'C:/ag/brain/{_CID}/.system_generated/logs/transcript.jsonl'})
		self.assertIsInstance(ag_ext, AgAdapter)
		closed_seq = {'conversation_id': _CID, 'issue_actions': [{'action': 'create', 'number': 881, 'repo': 'dmitry-ai/harness', 'state': 'open'}, {'action': 'close', 'number': 881, 'repo': 'dmitry-ai/harness', 'state': 'closed'}]}
		self.assertFalse(RefusalBannerSpecification.is_harness_refusal_context(None, closed_seq, {'conversation_id': _CID}))
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			dual = base / 'dual'
			(dual / 'code').mkdir(parents=True)
			tdir_dual = dual / '_/\ua616/data/turns'
			tdir_dual.mkdir(parents=True)
			(tdir_dual / f'{_TK}.json').write_text(json.dumps({'conversation_id': _CID, 'key': _TK, 'status': 'open'}), encoding='utf-8')
			(tdir_dual / f'{_TK}-stall.json').write_text(json.dumps({'consecutive_denials': 2, 'state': 'OPEN', 'turn_key': _TK}), encoding='utf-8')
			ActiveTurnPointer.write(tdir_dual, _CID, {'turn_key': _TK})
			self.assertTrue(RefusalBannerSpecification.is_payload_refusal_context({'conversationId': _CID, 'cwd': str(dual / 'code')}))
			t_repo = _FakeTimingRepo([{'conversation_id': _CID, 'decision': 'timeout_deny', 'ts': '2026-12-24T00:00:00Z'}])
			empty_proj = base / 'no_ptr'
			(empty_proj / '\ua616/data/turns').mkdir(parents=True)
			self.assertFalse(RefusalBannerSpecification.is_payload_refusal_context({'conversationId': _CID, 'cwd': str(empty_proj)}, timing_repo=t_repo))
			self.assertEqual([], t_repo.queries)
if '__main__' == __name__:
	unittest.main()