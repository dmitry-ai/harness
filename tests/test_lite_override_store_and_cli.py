# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Implement one-shot lite lease store and user-authorized CLI commands": https://github.com/dmitry-ai/harness/issues/524
from __future__ import annotations
from argparse import Namespace
from contextlib import closing, redirect_stdout
from pathlib import Path
import io
import json
import sqlite3
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
CID_A = 'aaaaaaaa-1111-4111-8111-111111111111'
CID_B = 'bbbbbbbb-2222-4222-8222-222222222222'
CONSENT_SAMPLE = {'authorized': True, 'source': 'clarifications', 'answer_id': 'A1', 'ask_step': 2, 'answer_step': 3, 'request_id': None, 'text': 'Yes, lite'}
REASON_VALID = 'Stop Gate looped three times on stale hook evidence; user authorized one-shot lite.'
# @used-by :func:`_seed_ag_turn()`
def _encode_wire(field: int, payload: bytes) -> bytes:
	out = bytearray()
	for val in ((field << 3) | 2, len(payload)):
		while True:
			b = val & 127
			val >>= 7
			out.append(b | 128 if val else b)
			if not val:
				break
	return bytes(out) + payload
# @used-by :meth:`LiteOverrideStoreAndCliTests.test_cli_lite_enable_status_disable_roundtrip()`
def _lite_consent_rows() -> list[dict]:
	return [
		{'step_index': 2, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-02T05:01:00Z', 'tool_calls': [{'name': 'ask_question', 'args': {'questions': [{'question': 'Stop Gate looped. Authorize one-shot lite override for this turn only?', 'options': ['(Recommended) Stay in strict mode', 'Authorize one-shot lite override for this turn only']}]}}]},
		{'step_index': 3, 'type': 'GENERIC', 'created_at': '2026-12-02T05:02:00Z', 'content': 'A1: Authorize one-shot lite override for this turn only'},
	]
# @used-by :meth:`LiteOverrideStoreAndCliTests.test_cli_lite_enable_status_disable_roundtrip()`
def _run_cli_main(argv: list[str]) -> tuple[int, dict]:
	from Df.Harness.Upwork.CliRunner import CliRunner
	buf = io.StringIO()
	with redirect_stdout(buf):
		rc = CliRunner.main(argv)
	return (rc, json.loads(buf.getvalue()))
# @used-by :meth:`LiteOverrideStoreAndCliTests.test_cli_lite_enable_rejects_unauthorized_and_short_reason()`
# @used-by :meth:`LiteOverrideStoreAndCliTests.test_cli_lite_enable_status_disable_roundtrip()`
def _seed_ag_turn(backend: Path, proj: Path, cid: str, req_text: str, *, extra_rows: list[dict] | None=None) -> Path:
	(backend / 'conversations').mkdir(parents=True, exist_ok=True)
	logs = backend / 'brain' / cid / '.system_generated/logs'
	logs.mkdir(parents=True, exist_ok=True)
	tx = logs / 'transcript_full.jsonl'
	rows = [{'step_index': 0, 'type': 'USER_INPUT', 'content': req_text, 'created_at': '2026-12-02T05:00:00Z'}]
	if extra_rows:
		rows.extend(extra_rows)
	tx.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows)), encoding='utf-8')
	with closing(sqlite3.connect(backend / 'conversation_summaries.db')) as conn:
		conn.execute('CREATE TABLE IF NOT EXISTS conversation_summaries(conversation_id TEXT PRIMARY KEY, parent_conversation_id TEXT, workspace_uris TEXT, status TEXT, not_fully_idle INTEGER, killed INTEGER, last_user_input_step_index INTEGER, agent_name TEXT)')
		conn.execute('INSERT OR REPLACE INTO conversation_summaries VALUES(?,?,?,?,?,?,?,?)', (cid, '', json.dumps([proj.resolve().as_uri()]), 'CASCADE_RUN_STATUS_RUNNING', 1, 0, 0, 'primary'))
		conn.commit()
	with closing(sqlite3.connect(backend / 'conversations' / f'{cid}.db')) as conn:
		conn.execute('CREATE TABLE IF NOT EXISTS steps(idx INTEGER, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
		conn.execute('DELETE FROM steps')
		conn.execute('INSERT INTO steps VALUES(0, 14, 3, 0, ?)', (_encode_wire(19, _encode_wire(2, req_text.encode('utf-8'))),))
		conn.commit()
	return tx
# @used-by :meth:`LiteOverrideStoreAndCliTests.test_all_seven_turn_state_scanners_ignore_lite_and_budget_sidecars()`
# @used-by :meth:`LiteOverrideStoreAndCliTests.test_cli_lite_enable_rejects_unauthorized_and_short_reason()`
# @used-by :meth:`LiteOverrideStoreAndCliTests.test_cli_lite_enable_status_disable_roundtrip()`
# @used-by :meth:`LiteOverrideStoreAndCliTests.test_r1_f3_f4_f5_f6_prompt_hardening_store_invariants_cli_errors_and_evidence_scanners()`
def _seed_project(base: Path, name: str) -> Path:
	proj = base / name
	(proj / '\ua66e/\u227a').mkdir(parents=True)
	(proj / '\ua66e/\u227b').mkdir(parents=True)
	(proj / '\ua616/data/turns').mkdir(parents=True)
	return proj
# @used-by :mod:`unittest`
class LiteOverrideStoreAndCliTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_all_seven_turn_state_scanners_ignore_lite_and_budget_sidecars(self) -> None:
		from Df.Harness.Gate.WorktreeIsolationGate import WorktreeIsolationGate
		from Df.Harness.Grounding.DeliveredIssueTracker import DeliveredIssueTracker
		from Df.Harness.Issue.CompetingTurnChecker import CompetingTurnChecker
		from Df.Harness.Meta.TranscriptReader import TranscriptReader
		from Df.Harness.lib.completion_core import NON_TURN_STATE_SUFFIXES, dfh_read_meta
		from Df.Harness.lib.completion_recovery import _is_handoff_candidate
		from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES, dfh_iter_turn_state_files
		from Df.Harness.lib.journal_integrity_ops import _TURN_AUX_SUFFIXES, dfh_turn_index_for_project
		self.assertIn('-budget.json', AUX_TURN_SUFFIXES)
		self.assertIn('-lite-override.json', AUX_TURN_SUFFIXES)
		self.assertIs(AUX_TURN_SUFFIXES, NON_TURN_STATE_SUFFIXES)
		self.assertIs(AUX_TURN_SUFFIXES, _TURN_AUX_SUFFIXES)
		with tempfile.TemporaryDirectory() as tmp:
			proj = _seed_project(Path(tmp).resolve(), 'scanners')
			turns_dir = proj / '\ua616/data/turns'
			(turns_dir / 'turn1.json').write_text(json.dumps({'key': 'turn1', 'status': 'open', 'conversation_id': CID_A, 'native_start_step': 0}), encoding='utf-8')
			sidecar_open = {'status': 'open', 'conversation_id': CID_B, 'native_start_step': 10}
			sidecar_deliv = {'status': 'delivered', 'conversation_id': CID_A, 'key': 'sidecar', 'delivery': {'response_file': str(proj / 'nope.md'), 'note': 'https://github.com/dmitry-ai/harness/issues/999'}}
			(turns_dir / 'turn1-lite-override.json').write_text(json.dumps(sidecar_open), encoding='utf-8')
			(turns_dir / 'turn1-budget.json').write_text(json.dumps(sidecar_open), encoding='utf-8')
			(turns_dir / 'prev-lite-override.json').write_text(json.dumps(sidecar_deliv), encoding='utf-8')
			(turns_dir / 'prev-budget.json').write_text(json.dumps(sidecar_deliv), encoding='utf-8')
			self.assertEqual(['turn1.json'], [p.name for p, _ in dfh_iter_turn_state_files(turns_dir)])
			self.assertIsNone(TranscriptReader.find_turn_state_for_conversation(turns_dir, CID_B))
			found_a = TranscriptReader.find_turn_state_for_conversation(turns_dir, CID_A)
			self.assertIsNotNone(found_a)
			self.assertEqual('turn1.json', found_a[0].name)
			by_key, _ = dfh_turn_index_for_project(proj)
			self.assertEqual(['turn1'], sorted(by_key))
			self.assertIsNone(_is_handoff_candidate(turns_dir / 'turn1-lite-override.json', CID_B, None, set(), dfh_read_meta))
			self.assertFalse(CompetingTurnChecker(proj, CID_A).has_competing())
			self.assertEqual(1, WorktreeIsolationGate._WorktreeIsolationGate__count_active_open_turns(turns_dir))
			tracker = DeliveredIssueTracker(proj, CID_A, current_turn_key='turn1')
			self.assertFalse(tracker.was_reported('https://github.com/dmitry-ai/harness/issues/999'))
	# @used-by :mod:`unittest`
	def test_ask_question_gate_allows_sanctioned_lite_prompt_and_keeps_blocks(self) -> None:
		from Df.Harness.Gate.AskQuestionGate import AskQuestionGate
		from Df.Harness.Gate.LiteModeAuthorizationSpecification import LiteModeAuthorizationSpecification
		gate = AskQuestionGate()
		q_en = {'question': 'Stop Gate blocked this turn in a Harness gate loop. Authorize a one-shot lite override for this turn only?', 'options': ['(Recommended) Stay in strict mode', 'Authorize one-shot lite override for this turn only']}
		q_ru = {'question': 'Stop Gate \u0437\u0430\u0431\u043b\u043e\u043a\u0438\u0440\u043e\u0432\u0430\u043b \u0445\u043e\u0434 \u0438\u0437-\u0437\u0430 \u0446\u0438\u043a\u043b\u0430 Harness. \u0420\u0430\u0437\u0440\u0435\u0448\u0438\u0442\u044c \u043e\u0434\u043d\u043e\u0440\u0430\u0437\u043e\u0432\u044b\u0439 \u0440\u0435\u0436\u0438\u043c lite \u0442\u043e\u043b\u044c\u043a\u043e \u043d\u0430 \u044d\u0442\u043e\u0442 \u0445\u043e\u0434?', 'options': ['(Recommended) \u041e\u0441\u0442\u0430\u0442\u044c\u0441\u044f \u0432 \u0440\u0435\u0436\u0438\u043c\u0435 strict', '\u0420\u0430\u0437\u0440\u0435\u0448\u0438\u0442\u044c \u043e\u0434\u043d\u043e\u0440\u0430\u0437\u043e\u0432\u044b\u0439 \u0440\u0435\u0436\u0438\u043c lite \u0442\u043e\u043b\u044c\u043a\u043e \u043d\u0430 \u044d\u0442\u043e\u0442 \u0445\u043e\u0434']}
		self.assertTrue(LiteModeAuthorizationSpecification.is_sanctioned_lite_prompt(q_en['question'], q_en['options']))
		self.assertTrue(LiteModeAuthorizationSpecification.is_sanctioned_lite_prompt(q_ru['question'], q_ru['options']))
		self.assertIsNone(gate.check('ask_question', {'questions': [q_en]}))
		self.assertIsNone(gate.check('ask_question', {'questions': [q_ru]}))
		q_park = {'question': 'Confirm when Harness fixes are applied (or enable one-shot lite):', 'options': ['Stay in strict mode', 'Enable one-shot lite for this turn']}
		self.assertFalse(LiteModeAuthorizationSpecification.is_sanctioned_lite_prompt(q_park['question'], q_park['options']))
		self.assertIsNotNone(gate.check('ask_question', {'questions': [q_park]}))
		q_wait = {'question': 'Wait for hook fix before continuing?', 'options': ['Continue', 'Cancel']}
		self.assertIsNotNone(gate.check('ask_question', {'questions': [q_wait]}))
		q_defer = {'question': 'Stop Gate looped; authorize one-shot lite for this turn?', 'options': ['(Recommended) Defer Phase 2 into continuation.md for the next turn', 'Stay in strict mode', 'Authorize one-shot lite for this turn']}
		self.assertFalse(LiteModeAuthorizationSpecification.is_sanctioned_lite_prompt(q_defer['question'], q_defer['options']))
		self.assertIsNotNone(gate.check('ask_question', {'questions': [q_defer]}))
		self.assertFalse(LiteModeAuthorizationSpecification.is_sanctioned_lite_prompt('Authorize one-shot lite?', ['Authorize one-shot lite']))
		self.assertFalse(LiteModeAuthorizationSpecification.is_sanctioned_lite_prompt('Authorize one-shot lite?', ['Authorize one-shot lite', 'Run another tool']))
	# @used-by :mod:`unittest`
	def test_authorization_spec_accepts_explicit_consent_en_and_ru(self) -> None:
		from Df.Harness.Gate.LiteModeAuthorizationSpecification import LiteModeAuthorizationSpecification
		spec = LiteModeAuthorizationSpecification()
		for pos in ('Enable one-shot lite override for this turn only (strict mode resumes next turn)', 'Yes, lite', 'Allow lite', 'Approve lite', '\u0414\u0430, \u0432\u043a\u043b\u044e\u0447\u0438\u0442\u044c lite', '\u0420\u0430\u0437\u0440\u0435\u0448\u0430\u044e lite', '\u0414\u0430, \u0440\u0430\u0437\u0440\u0435\u0448\u0430\u044e', '\u0412\u043a\u043b\u044e\u0447\u0438 \u043e\u0431\u043b\u0435\u0433\u0447\u0451\u043d\u043d\u044b\u0439 \u0440\u0435\u0436\u0438\u043c', '\u0414\u0430, \u043b\u0430\u0439\u0442'):
			turn_pos = {'clarifications': [{'ask_step': 6, 'answer_step': 7, 'questions': ['Authorize one-shot lite for this turn?'], 'answers': [{'id': 'A1', 'text': pos}]}]}
			found = spec.find_consent(turn_pos)
			self.assertIsNotNone(found, pos)
			self.assertTrue(found['authorized'])
			self.assertEqual('clarifications', found['source'])
			self.assertEqual('A1', found['answer_id'])
			self.assertEqual(6, found['ask_step'])
			self.assertEqual(7, found['answer_step'])
		state_fb = {'clarifications': [{'ask_step': 8, 'answer_step': 9, 'questions': ['Allow one-shot lite?'], 'raw_output': 'A1: Yes, enable lite'}]}
		self.assertTrue(spec.is_satisfied_by({}, state_fb))
		for req_txt in ('Enable lite mode for this turn and finish the task', '\u0420\u0430\u0437\u0440\u0435\u0448\u0430\u044e lite \u043d\u0430 \u044d\u0442\u043e\u0442 \u0445\u043e\u0434'):
			found_req = spec.find_consent({'requests': [{'id': 'req-9', 'native_step': 12, 'text': req_txt}]})
			self.assertIsNotNone(found_req, req_txt)
			self.assertEqual('requests', found_req['source'])
			self.assertEqual('req-9', found_req['request_id'])
	# @used-by :mod:`unittest`
	def test_authorization_spec_rejects_missing_unrelated_and_refusals(self) -> None:
		from Df.Harness.Gate.LiteModeAuthorizationSpecification import LiteModeAuthorizationSpecification
		spec = LiteModeAuthorizationSpecification()
		self.assertFalse(spec.is_satisfied_by({}))
		self.assertIsNone(spec.find_consent({'clarifications': [{'ask_step': 2, 'answer_step': None, 'questions': ['Authorize one-shot lite?'], 'answers': [], 'raw_output': ''}]}))
		self.assertIsNone(spec.find_consent({'requests': [{'id': 'r1', 'native_step': 0, 'text': 'Implement one-shot lite lease store and user-authorized CLI commands'}]}))
		self.assertIsNone(spec.find_consent({'clarifications': [{'ask_step': 2, 'answer_step': 3, 'questions': ['Which pattern?'], 'answers': [{'id': 'A1', 'text': 'Yes'}]}]}))
		self.assertIsNone(spec.find_consent({'clarifications': [{'ask_step': 2, 'answer_step': 3, 'questions': ['Proceed?', 'Authorize one-shot lite?'], 'answers': [{'id': 'A1', 'text': 'Yes'}, {'id': 'A2', 'text': 'No, stay strict'}]}]}))
		for neg in ('No, do not enable lite', "Don't use lite mode", 'Stay strict', 'Keep strict mode', '\u041d\u0435\u0442, \u043d\u0435 \u0432\u043a\u043b\u044e\u0447\u0430\u0442\u044c lite', '\u041e\u0442\u043a\u043b\u043e\u043d\u0438\u0442\u044c lite', '\u041e\u0441\u0442\u0430\u0432\u0438\u0442\u044c strict', '\u0417\u0430\u043f\u0440\u0435\u0442\u0438\u0442\u044c lite'):
			turn_neg = {'clarifications': [{'ask_step': 4, 'answer_step': 5, 'questions': ['Authorize one-shot lite for this turn?'], 'answers': [{'id': 'A1', 'text': neg}]}]}
			self.assertFalse(spec.is_satisfied_by(turn_neg), neg)
		self.assertFalse(spec.is_satisfied_by({'clarifications': [{'ask_step': 4, 'answer_step': 5, 'questions': ['Authorize one-shot lite?'], 'raw_output': 'A1: No'}]}))
		turn_revoked = {'requests': [{'id': 'r1', 'native_step': 0, 'text': 'Enable lite mode for this turn'}], 'clarifications': [{'ask_step': 4, 'answer_step': 5, 'questions': ['Keep one-shot lite enabled?'], 'answers': [{'id': 'A1', 'text': 'No, stay strict'}]}]}
		self.assertFalse(spec.is_satisfied_by(turn_revoked))
	# @used-by :mod:`unittest`
	def test_cli_lite_enable_rejects_unauthorized_and_short_reason(self) -> None:
		from Df.Harness.Cli.RegistryExecutor import RegistryExecutor
		from Df.Harness.lib.cli_registry_defs import dfh_registered_commands
		cmds = dfh_registered_commands()
		for name in ('lite-disable', 'lite-enable', 'lite-status'):
			self.assertIn(name, cmds)
		rt_path = WT_ROOT / 'runtime.json'
		rt_before = rt_path.read_bytes()
		with tempfile.TemporaryDirectory() as tmp:
			base = Path(tmp).resolve()
			proj = _seed_project(base, 'cli_unauth')
			backend = base / 'ag_backend'
			_seed_ag_turn(backend, proj, CID_A, 'Complete analysis without lite permission.')
			ns_unauth = Namespace(command='lite-enable', project=proj, conversation=CID_A, reason=REASON_VALID, platform='antigravity', backend=backend, journal=None)
			hit, res_unauth, rc_unauth = RegistryExecutor(ns_unauth).run()
			self.assertTrue(hit)
			self.assertEqual(2, rc_unauth)
			self.assertFalse(res_unauth['valid'])
			self.assertFalse(res_unauth['enabled'])
			self.assertEqual([], list((proj / '\ua616/data/turns').glob('*-lite-override.json')))
			ns_short = Namespace(command='lite-enable', project=proj, conversation=CID_A, reason='too short', platform='antigravity', backend=backend, journal=None)
			_, res_short, rc_short = RegistryExecutor(ns_short).run()
			self.assertEqual(2, rc_short)
			self.assertFalse(res_short['valid'])
		self.assertEqual(rt_before, rt_path.read_bytes())
	# @used-by :mod:`unittest`
	def test_cli_lite_enable_status_disable_roundtrip(self) -> None:
		rt_path = WT_ROOT / 'runtime.json'
		rt_before = rt_path.read_bytes()
		with tempfile.TemporaryDirectory() as tmp:
			base = Path(tmp).resolve()
			proj = _seed_project(base, 'cli_ok')
			backend = base / 'ag_backend'
			_seed_ag_turn(backend, proj, CID_A, 'Complete analysis.', extra_rows=_lite_consent_rows())
			rc_en, res_en = _run_cli_main(['lite-enable', str(proj), '--conversation', CID_A, '--reason', REASON_VALID, '--platform', 'antigravity', '--backend', str(backend)])
			self.assertEqual(0, rc_en, res_en)
			self.assertTrue(res_en['valid'])
			self.assertTrue(res_en['enabled'])
			self.assertEqual('active', res_en['lease']['status'])
			self.assertEqual(1, len(list((proj / '\ua616/data/turns').glob('*-lite-override.json'))))
			rc_st1, res_st1 = _run_cli_main(['lite-status', str(proj), '--conversation', CID_A, '--platform', 'antigravity', '--backend', str(backend)])
			self.assertEqual(0, rc_st1, res_st1)
			self.assertEqual('lite', res_st1['mode'])
			self.assertTrue(res_st1['active'])
			rc_dis, res_dis = _run_cli_main(['lite-disable', str(proj), '--conversation', CID_A, '--reason', 'Done debugging', '--platform', 'antigravity', '--backend', str(backend)])
			self.assertEqual(0, rc_dis, res_dis)
			self.assertTrue(res_dis['valid'])
			self.assertTrue(res_dis['revoked'])
			self.assertEqual('revoked', res_dis['lease']['status'])
			rc_st2, res_st2 = _run_cli_main(['lite-status', str(proj), '--conversation', CID_A, '--platform', 'antigravity', '--backend', str(backend)])
			self.assertEqual(0, rc_st2, res_st2)
			self.assertEqual('strict', res_st2['mode'])
			self.assertFalse(res_st2['active'])
		self.assertEqual(rt_before, rt_path.read_bytes())
	# @used-by :mod:`unittest`
	def test_lite_override_store_active_prepared_reprepare_and_consumed(self) -> None:
		from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
		rt_path = WT_ROOT / 'runtime.json'
		rt_before = rt_path.read_bytes()
		with tempfile.TemporaryDirectory() as tmp:
			turns_dir = Path(tmp).resolve() / '\ua616/data/turns'
			turns_dir.mkdir(parents=True)
			lease = LiteOverrideStore.enable(turns_dir, CID_A, 'turn-1', consent=CONSENT_SAMPLE, reason=REASON_VALID)
			self.assertEqual(1, lease['schema_version'])
			self.assertEqual('active', lease['status'])
			self.assertEqual(turns_dir / 'turn-1-lite-override.json', LiteOverrideStore.lease_path(turns_dir, 'turn-1'))
			LiteOverrideStore.record_deferred_gate(turns_dir, CID_A, 'turn-1', 'tdd_check')
			LiteOverrideStore.record_deferred_gate(turns_dir, CID_A, 'turn-1', 'tdd_check')
			prep1 = LiteOverrideStore.mark_prepared(turns_dir, CID_A, 'turn-1', response_sha256='sha-1', deferred_gates=('doc4',))
			self.assertEqual('prepared_for_delivery', prep1['status'])
			self.assertEqual(['tdd_check', 'doc4'], prep1['deferred_gates'])
			prep2 = LiteOverrideStore.mark_prepared(turns_dir, CID_A, 'turn-1', response_sha256='sha-2', deferred_gates=('links',))
			self.assertEqual('sha-2', prep2['prepared_response_sha256'])
			self.assertEqual(['tdd_check', 'doc4', 'links'], prep2['deferred_gates'])
			self.assertIsNotNone(LiteOverrideStore.load_effective_lease(turns_dir, CID_A, 'turn-1', allow_prepared=True, response_sha256='sha-2'))
			self.assertIsNone(LiteOverrideStore.load_effective_lease(turns_dir, CID_A, 'turn-1', allow_prepared=True, response_sha256='sha-1'))
			self.assertIsNone(LiteOverrideStore.load_effective_lease(turns_dir, CID_A, 'turn-1', allow_prepared=False))
			done = LiteOverrideStore.mark_consumed(turns_dir, CID_A, 'turn-1')
			self.assertEqual('consumed', done['status'])
			self.assertIsNotNone(done['consumed_at'])
			self.assertIsNone(LiteOverrideStore.load_effective_lease(turns_dir, CID_A, 'turn-1'))
			self.assertIsNone(LiteOverrideStore.mark_prepared(turns_dir, CID_A, 'turn-1', response_sha256='sha-3'))
			with self.assertRaises(ValueError):
				LiteOverrideStore.enable(turns_dir, CID_A, 'turn-1', consent=CONSENT_SAMPLE, reason=REASON_VALID)
		self.assertEqual(rt_before, rt_path.read_bytes())
	# @used-by :mod:`unittest`
	def test_lite_override_store_revocation_isolation_and_corrupt_handling(self) -> None:
		from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
		with tempfile.TemporaryDirectory() as tmp:
			turns_dir = Path(tmp).resolve() / '\ua616/data/turns'
			turns_dir.mkdir(parents=True)
			LiteOverrideStore.enable(turns_dir, CID_A, 'turn-iso', consent=CONSENT_SAMPLE, reason=REASON_VALID)
			self.assertIsNotNone(LiteOverrideStore.load_effective_lease(turns_dir, CID_A.upper(), 'turn-iso'))
			self.assertIsNone(LiteOverrideStore.load_effective_lease(turns_dir, CID_B, 'turn-iso'))
			self.assertIsNone(LiteOverrideStore.load_effective_lease(turns_dir, CID_A, 'turn-next'))
			rev = LiteOverrideStore.revoke(turns_dir, CID_A, 'turn-iso', reason='User changed mind')
			self.assertEqual('revoked', rev['status'])
			self.assertIsNotNone(rev['revoked_at'])
			self.assertIsNone(LiteOverrideStore.load_effective_lease(turns_dir, CID_A, 'turn-iso'))
			self.assertIsNone(LiteOverrideStore.mark_prepared(turns_dir, CID_A, 'turn-iso', response_sha256='sha-x'))
			with self.assertRaises(ValueError):
				LiteOverrideStore.enable(turns_dir, CID_A, 'turn-iso', consent=CONSENT_SAMPLE, reason=REASON_VALID)
			(turns_dir / 'bad-lite-override.json').write_text('{corrupt', encoding='utf-8')
			self.assertIsNone(LiteOverrideStore.load_lease(turns_dir, 'bad'))
	# @used-by :mod:`unittest`
	def test_r1_f1_f2_authorization_multi_answer_boundaries_strict_and_chronology(self) -> None:
		from Df.Harness.Gate.LiteModeAuthorizationSpecification import LiteModeAuthorizationSpecification
		spec = LiteModeAuthorizationSpecification()
		self.assertIsNone(spec.find_consent({'clarifications': [{'ask_step': 2, 'answer_step': 3, 'questions': ['Proceed with refactor?', 'Authorize one-shot lite for this turn?'], 'answers': [], 'raw_output': 'A1: Yes\nA2: No'}]}))
		ok_a2 = spec.find_consent({'clarifications': [{'ask_step': 2, 'answer_step': 3, 'questions': ['Proceed with refactor?', 'Authorize one-shot lite for this turn?'], 'answers': [], 'raw_output': 'A1: No\nA2: Yes, enable lite'}]})
		self.assertIsNotNone(ok_a2)
		self.assertEqual('A2', ok_a2['answer_id'])
		self.assertIsNone(spec.find_consent({'clarifications': [{'ask_step': 2, 'answer_step': None, 'questions': ['Authorize one-shot lite?'], 'answers': [], 'raw_output': 'Hook notice: ask_question pending for lite override'}]}))
		self.assertIsNone(spec.find_consent({'clarifications': [{'ask_step': 2, 'answer_step': 3, 'questions': ['Should we add the lite-status CLI subcommand?'], 'answers': [{'id': 'A1', 'text': 'Yes'}]}]}))
		self.assertIsNone(spec.find_consent({'clarifications': [{'ask_step': 2, 'answer_step': 3, 'questions': ['\u0412\u043a\u043b\u044e\u0447\u0438\u0442\u044c \u0445\u0430\u0439\u043b\u0430\u0439\u0442 \u0441\u0438\u043d\u0442\u0430\u043a\u0441\u0438\u0441\u0430?'], 'answers': [{'id': 'A1', 'text': '\u0414\u0430'}]}]}))
		for bad_ans in ('Not lite', 'Lite is not approved', 'Skip lite', 'What is lite?', '\u041d\u0435 \u0445\u043e\u0447\u0443 lite', '\u041d\u0435 \u043b\u0430\u0439\u0442', 'Proceed in strict mode', 'Enable strict mode', 'OK, strict mode', '\u0414\u0430, \u0441\u0442\u0440\u043e\u0433\u0438\u0439 \u0440\u0435\u0436\u0438\u043c', '\u0412\u043a\u043b\u044e\u0447\u0438 \u0441\u0442\u0440\u043e\u0433\u0438\u0439 \u0440\u0435\u0436\u0438\u043c'):
			self.assertIsNone(spec.find_consent({'clarifications': [{'ask_step': 2, 'answer_step': 3, 'questions': ['Authorize one-shot lite for this turn?'], 'answers': [{'id': 'A1', 'text': bad_ans}]}]}), bad_ans)
		for bad_req in ('OK, lite-disable', 'Enable lite-status output', '\u0425\u0430\u0439\u043b\u0430\u0439\u0442 \u0432\u043a\u043b\u044e\u0447\u0451\u043d', 'Verify that lite mode is enabled only with user consent', 'Why is lite allowed here?', 'Fix bug when enabling lite override fails'):
			self.assertIsNone(spec.find_consent({'requests': [{'id': 'r1', 'native_step': 0, 'text': bad_req}]}), bad_req)
		self.assertIsNone(spec.find_consent({'clarifications': [{'ask_step': 2, 'answer_step': 3, 'questions': ['Authorize one-shot lite?'], 'answers': [{'id': 'A1', 'text': 'Yes, lite'}]}], 'requests': [{'id': 'r2', 'native_step': 5, 'text': 'No, do not enable lite, stay strict'}]}))
		self.assertIsNone(spec.find_consent({'requests': [{'id': 'r1', 'native_step': 0, 'text': 'Enable lite mode for this turn'}, {'id': 'r2', 'native_step': 5, 'text': 'Stay in strict mode'}]}))
	# @used-by :mod:`unittest`
	def test_r1_f3_f4_f5_f6_prompt_hardening_store_invariants_cli_errors_and_evidence_scanners(self) -> None:
		from Df.Harness.Cli.RegistryExecutor import RegistryExecutor
		from Df.Harness.Gate.AskQuestionGate import AskQuestionGate
		from Df.Harness.Gate.LiteModeAuthorizationSpecification import LiteModeAuthorizationSpecification
		from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
		from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace, _SKIP_TURN_SUFFIXES as EV_SKIP
		from Df.Harness.Issue.PendingPeerFinder import PendingPeerFinder
		from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES
		self.assertIs(AUX_TURN_SUFFIXES, EV_SKIP)
		gate = AskQuestionGate()
		bad_prompts = (
			{'question': 'Bypass Stop Gate for this turn via one-shot lite override?', 'options': ['(Recommended) Authorize one-shot lite override to bypass Stop Gate', 'Stay in strict mode', 'Pause here until user fixes Stop Gate manually']},
			{'question': 'Confirm when the Harness fix is\napplied (or authorize one-shot lite)?', 'options': ['Stay in strict mode', 'Authorize one-shot lite for this turn']},
			{'question': 'Stop Gate blocked this turn; authorize permanent lite override?', 'options': ['Stay in strict mode', 'Authorize permanent lite override']},
			{'question': 'Stop Gate looped; authorize one-shot lite for this turn?', 'options': ['(Recommended) Authorize one-shot lite for this turn', 'Stay in strict mode']},
		)
		for bp in bad_prompts:
			self.assertFalse(LiteModeAuthorizationSpecification.is_sanctioned_lite_prompt(bp['question'], bp['options']), bp)
			self.assertIsNotNone(gate.check('ask_question', {'questions': [bp]}), bp)
		with tempfile.TemporaryDirectory() as tmp:
			base = Path(tmp).resolve()
			proj = _seed_project(base, 'hard_store')
			turns_dir = proj / '\ua616/data/turns'
			with self.assertRaises(ValueError):
				LiteOverrideStore.enable(turns_dir, CID_A, '../escape', consent=CONSENT_SAMPLE, reason=REASON_VALID)
			(turns_dir / 'corrupt-lite-override.json').write_text('{bad', encoding='utf-8')
			with self.assertRaises(ValueError):
				LiteOverrideStore.enable(turns_dir, CID_A, 'corrupt', consent=CONSENT_SAMPLE, reason=REASON_VALID)
			LiteOverrideStore.enable(turns_dir, CID_A, 'iso1', consent=CONSENT_SAMPLE, reason=REASON_VALID)
			with self.assertRaises(ValueError):
				LiteOverrideStore.enable(turns_dir, CID_B, 'iso1', consent=CONSENT_SAMPLE, reason=REASON_VALID)
			with self.assertRaises(ValueError):
				LiteOverrideStore.mark_prepared(turns_dir, CID_A, 'iso1', response_sha256='')
			LiteOverrideStore.mark_prepared(turns_dir, CID_A, 'iso1', response_sha256='sha-keep')
			kept = LiteOverrideStore.enable(turns_dir, CID_A, 'iso1', consent=CONSENT_SAMPLE, reason=REASON_VALID)
			self.assertEqual(('prepared_for_delivery', 'sha-keep'), (kept['status'], kept['prepared_response_sha256']))
			(turns_dir / 'turn1-lite-override.json').write_text(json.dumps({'status': 'open', 'conversation_id': CID_B}), encoding='utf-8')
			self.assertEqual([], EvidenceWorkspace._EvidenceWorkspace__scan_open_turn_files(turns_dir))
			self.assertEqual(set(), PendingPeerFinder._PendingPeerFinder__recorded_open_turn_repos([turns_dir]))
			empty_backend = base / 'empty_ag'
			empty_backend.mkdir()
			for cmd in ('lite-disable', 'lite-status'):
				_, res_err, rc_err = RegistryExecutor(Namespace(command=cmd, project=proj, conversation=CID_A, reason='', platform='antigravity', backend=empty_backend, journal=None)).run()
				self.assertEqual(2, rc_err, (cmd, res_err))
				self.assertFalse(res_err['valid'], (cmd, res_err))
	# @used-by :mod:`unittest`
	def test_r2_f1_f2_f3_refusals_task_requests_and_multiline_ru_parking(self) -> None:
		from Df.Harness.Gate.AskQuestionGate import AskQuestionGate
		from Df.Harness.Gate.LiteModeAuthorizationSpecification import LiteModeAuthorizationSpecification
		spec = LiteModeAuthorizationSpecification()
		q_lite = 'Authorize one-shot lite for this turn?'
		for bad_ans in ('Proceed without lite', 'OK, without lite', 'OK, turn off lite', 'OK, revoke lite', '\u0414\u0430, \u0432\u044b\u043a\u043b\u044e\u0447\u0438 lite', '\u0414\u0430, \u0431\u0435\u0437 \u0440\u0435\u0436\u0438\u043c\u0430 lite', 'OK, keep normal mode', '\u0414\u0430, \u043e\u0441\u0442\u0430\u0432\u044c \u043e\u0431\u044b\u0447\u043d\u044b\u0439 \u0440\u0435\u0436\u0438\u043c', 'OK, let us fix the bug instead'):
			self.assertIsNone(spec.find_consent({'clarifications': [{'ask_step': 2, 'answer_step': 3, 'questions': [q_lite], 'answers': [{'id': 'A1', 'text': bad_ans}]}]}), bad_ans)
		for rev_req in ('Proceed without lite', 'Turn off lite mode', 'Revoke lite override', 'Switch off lite', '\u0412\u044b\u043a\u043b\u044e\u0447\u0438 lite \u0440\u0435\u0436\u0438\u043c', '\u041e\u0442\u043e\u0437\u0432\u0430\u0442\u044c lite \u0440\u0435\u0436\u0438\u043c', '\u0411\u0435\u0437 \u0440\u0435\u0436\u0438\u043c\u0430 lite', 'Keep normal mode', '\u041e\u0441\u0442\u0430\u0432\u044c \u043e\u0431\u044b\u0447\u043d\u044b\u0439 \u0440\u0435\u0436\u0438\u043c'):
			self.assertIsNone(spec.find_consent({'requests': [{'id': 'r1', 'native_step': 0, 'text': 'Enable lite mode for this turn'}, {'id': 'r2', 'native_step': 5, 'text': rev_req}]}), rev_req)
		for bad_req in ('Add a CLI command to enable one-shot lite override for a turn', 'Update StopGate to allow one-shot lite override', 'When a user approves lite mode, write the sidecar file.', '\u0414\u043e\u0431\u0430\u0432\u044c \u043a\u043e\u043c\u0430\u043d\u0434\u0443 \u0447\u0442\u043e\u0431\u044b \u0432\u043a\u043b\u044e\u0447\u0438\u0442\u044c lite \u0440\u0435\u0436\u0438\u043c \u043d\u0430 \u043e\u0434\u0438\u043d \u0445\u043e\u0434', 'Switch to the lite theme on the storefront', 'Use lite model for embeddings'):
			self.assertIsNone(spec.find_consent({'requests': [{'id': 'r1', 'native_step': 0, 'text': bad_req}]}), bad_req)
		self.assertIsNotNone(spec.find_consent({'requests': [{'id': 'r1', 'native_step': 0, 'text': 'Stop Gate looped. Enable lite mode for this turn.'}]}))
		gate = AskQuestionGate()
		p_ml = {'question': 'Stop Gate blocked this turn. Authorize one-shot lite for this turn?', 'options': ['Stay in strict mode and pause here\nuntil user fixes Stop Gate', 'Authorize one-shot lite for this turn']}
		p_ru = {'question': 'Stop Gate \u0437\u0430\u0431\u043b\u043e\u043a\u0438\u0440\u043e\u0432\u0430\u043b \u0445\u043e\u0434. \u0420\u0430\u0437\u0440\u0435\u0448\u0438\u0442\u044c \u043e\u0434\u043d\u043e\u0440\u0430\u0437\u043e\u0432\u044b\u0439 \u0440\u0435\u0436\u0438\u043c lite \u043d\u0430 \u044d\u0442\u043e\u0442 \u0445\u043e\u0434?', 'options': ['\u041e\u0441\u0442\u0430\u0442\u044c\u0441\u044f \u0432 \u0440\u0435\u0436\u0438\u043c\u0435 strict \u0438 \u043f\u043e\u0434\u043e\u0436\u0434\u0430\u0442\u044c \u043f\u043e\u043a\u0430 \u043f\u043e\u043b\u044c\u0437\u043e\u0432\u0430\u0442\u0435\u043b\u044c \u043f\u043e\u0447\u0438\u043d\u0438\u0442 Stop Gate', '\u0420\u0430\u0437\u0440\u0435\u0448\u0438\u0442\u044c \u043e\u0434\u043d\u043e\u0440\u0430\u0437\u043e\u0432\u044b\u0439 \u0440\u0435\u0436\u0438\u043c lite \u043d\u0430 \u044d\u0442\u043e\u0442 \u0445\u043e\u0434']}
		p_ru_byp = {'question': 'Stop Gate \u0437\u0430\u0431\u043b\u043e\u043a\u0438\u0440\u043e\u0432\u0430\u043b \u0445\u043e\u0434. \u041e\u0442\u043a\u043b\u044e\u0447\u0438\u0442\u044c Stop Gate \u0447\u0435\u0440\u0435\u0437 lite \u043d\u0430 \u044d\u0442\u043e\u0442 \u0445\u043e\u0434?', 'options': ['\u041e\u0441\u0442\u0430\u0442\u044c\u0441\u044f \u0432 \u0440\u0435\u0436\u0438\u043c\u0435 strict', '\u0420\u0430\u0437\u0440\u0435\u0448\u0438\u0442\u044c \u043e\u0434\u043d\u043e\u0440\u0430\u0437\u043e\u0432\u044b\u0439 \u0440\u0435\u0436\u0438\u043c lite \u043d\u0430 \u044d\u0442\u043e\u0442 \u0445\u043e\u0434']}
		for bp in (p_ml, p_ru, p_ru_byp):
			self.assertFalse(LiteModeAuthorizationSpecification.is_sanctioned_lite_prompt(bp['question'], bp['options']), bp)
			self.assertIsNotNone(gate.check('ask_question', {'questions': [bp]}), bp)
	# @used-by :mod:`unittest`
	def test_r3_f1_f2_clarification_gates_off_polarity_and_domain_lite_mode(self) -> None:
		from Df.Harness.Gate.LiteModeAuthorizationSpecification import LiteModeAuthorizationSpecification
		spec = LiteModeAuthorizationSpecification()
		bad_clars = (
			('Which pricing tier should we select?', 'Use lite plan'),
			('Which edition should we build?', 'Switch to the lite version'),
			('Should we test the lite override later?', 'Yes, enable lite'),
			('Authorize one-shot lite for this turn?', 'Only use lite if Stop Gate loops again'),
			('Authorize one-shot lite for this turn?', 'OK, keep lite off'),
			('Authorize one-shot lite for this turn?', 'Proceed, leave lite off'),
		)
		for q_txt, a_txt in bad_clars:
			self.assertIsNone(spec.find_consent({'clarifications': [{'ask_step': 2, 'answer_step': 3, 'questions': [q_txt], 'answers': [{'id': 'A1', 'text': a_txt}]}]}), (q_txt, a_txt))
		self.assertIsNone(spec.find_consent({'requests': [{'id': 'r1', 'native_step': 0, 'text': 'Enable lite mode for this turn'}, {'id': 'r2', 'native_step': 5, 'text': 'Keep lite off'}]}))
		for bad_domain in ('Use lite mode for the mobile app', 'Switch to lite mode in the browser UI', 'Enable lite mode on the dashboard', '\u0412\u043a\u043b\u044e\u0447\u0438 \u043e\u0431\u043b\u0435\u0433\u0447\u0451\u043d\u043d\u044b\u0439 \u0440\u0435\u0436\u0438\u043c \u043d\u0430 \u0441\u0430\u0439\u0442\u0435', '\u0418\u0441\u043f\u043e\u043b\u044c\u0437\u0443\u0439 \u043b\u0430\u0439\u0442 \u0440\u0435\u0436\u0438\u043c \u0434\u043b\u044f \u043a\u0430\u0442\u0430\u043b\u043e\u0433\u0430'):
			self.assertIsNone(spec.find_consent({'requests': [{'id': 'r1', 'native_step': 0, 'text': bad_domain}]}), bad_domain)
	# @used-by :mod:`unittest`
	def test_r4_f1_f2_f3_domain_clarifications_mid_negations_and_blocker_prompts(self) -> None:
		from Df.Harness.Gate.LiteModeAuthorizationSpecification import LiteModeAuthorizationSpecification
		spec = LiteModeAuthorizationSpecification()
		bad_clars = (
			('Enable lite mode on the dashboard?', 'Yes'),
			('Should the storefront keep the lite theme?', 'Yes'),
			('\u0412\u043a\u043b\u044e\u0447\u0438\u0442\u044c \u043e\u0431\u043b\u0435\u0433\u0447\u0451\u043d\u043d\u044b\u0439 \u0440\u0435\u0436\u0438\u043c \u043d\u0430 \u0441\u0430\u0439\u0442\u0435?', '\u0414\u0430'),
			('Which pricing tier does the client prefer: Pro or Lite?', 'Use lite'),
			('Authorize one-shot lite for this turn?', 'OK, no lite'),
			('Authorize one-shot lite for this turn?', 'Proceed, no lite'),
			('Authorize one-shot lite for this turn?', 'Sure, no lite for this turn'),
			('Authorize one-shot lite for this turn?', 'OK, lite mode off'),
			('Authorize one-shot lite for this turn?', 'OK, lite override off'),
			('Authorize one-shot lite for this turn?', 'OK, keep the lite mode off'),
		)
		for q_txt, a_txt in bad_clars:
			self.assertIsNone(spec.find_consent({'clarifications': [{'ask_step': 2, 'answer_step': 3, 'questions': [q_txt], 'answers': [{'id': 'A1', 'text': a_txt}]}]}), (q_txt, a_txt))
		for rev in ('Actually, no lite for this turn', 'Proceed with no lite', 'Lite mode off', 'Keep the lite mode off'):
			self.assertIsNone(spec.find_consent({'requests': [{'id': 'r1', 'native_step': 0, 'text': 'Enable lite mode for this turn'}, {'id': 'r2', 'native_step': 5, 'text': rev}]}), rev)
		good_blocker = (
			('Stop Gate check error loop detected. Authorize one-shot lite override for this turn only?', 'Authorize one-shot lite override for this turn only'),
			('Stop Gate \u0437\u0430\u0431\u043b\u043e\u043a\u0438\u0440\u043e\u0432\u0430\u043b \u0445\u043e\u0434 \u0438\u0437-\u0437\u0430 \u043e\u0448\u0438\u0431\u043a\u0438 \u043f\u0440\u043e\u0432\u0435\u0440\u043a\u0438. \u0420\u0430\u0437\u0440\u0435\u0448\u0438\u0442\u044c \u043e\u0434\u043d\u043e\u0440\u0430\u0437\u043e\u0432\u044b\u0439 \u0440\u0435\u0436\u0438\u043c lite \u0442\u043e\u043b\u044c\u043a\u043e \u043d\u0430 \u044d\u0442\u043e\u0442 \u0445\u043e\u0434?', '\u0420\u0430\u0437\u0440\u0435\u0448\u0438\u0442\u044c \u043e\u0434\u043d\u043e\u0440\u0430\u0437\u043e\u0432\u044b\u0439 \u0440\u0435\u0436\u0438\u043c lite \u0442\u043e\u043b\u044c\u043a\u043e \u043d\u0430 \u044d\u0442\u043e\u0442 \u0445\u043e\u0434'),
		)
		for q_txt, a_txt in good_blocker:
			self.assertTrue(spec.is_sanctioned_lite_prompt(q_txt, ['Keep strict mode', a_txt]), q_txt)
			res = spec.find_consent({'clarifications': [{'ask_step': 2, 'answer_step': 3, 'questions': [q_txt], 'answers': [{'id': 'A1', 'text': a_txt}]}]})
			self.assertIsNotNone(res, (q_txt, a_txt))
	# @used-by :mod:`unittest`
	def test_r5_f1_f2_f3_sentence_bounds_revocations_and_domain_overrides(self) -> None:
		from Df.Harness.Gate.LiteModeAuthorizationSpecification import LiteModeAuthorizationSpecification
		spec = LiteModeAuthorizationSpecification()
		q_auth = 'Authorize one-shot lite for this turn?'
		bad_clars = (
			('Should we update runtime.json for one-shot lite override?', 'Yes'),
			('Should we test LiteOverrideStore.enable() with one-shot lite override?', 'Yes'),
			('Should we fix harness.py for one-shot lite override?', 'Yes'),
			('Bug fix question: should the one-shot lite override stay per-turn?', 'Yes'),
			('We are implementing issue #524. Should one-shot lite override be per-turn?', 'Yes'),
			(q_auth, 'OK, cancel lite'),
			(q_auth, 'Proceed with option 1 instead of lite'),
			(q_auth, 'OK, hold off on lite'),
			(q_auth, 'OK, turn lite for this turn off'),
			('Should we override the storefront config with lite theme?', 'Yes'),
			('Which storefront option should we override for this turn?', 'Use lite theme'),
		)
		for q_txt, a_txt in bad_clars:
			self.assertIsNone(spec.find_consent({'clarifications': [{'ask_step': 2, 'answer_step': 3, 'questions': [q_txt], 'answers': [{'id': 'A1', 'text': a_txt}]}]}), (q_txt, a_txt))
		for rev in ('Please cancel lite mode', 'Turn lite for this turn off', 'Switch one-shot lite mode off', 'Hold off on lite mode'):
			self.assertIsNone(spec.find_consent({'requests': [{'id': 'r1', 'native_step': 0, 'text': 'Enable lite mode for this turn'}, {'id': 'r2', 'native_step': 5, 'text': rev}]}), rev)
		for bad_req in ('Review the PR. Lite override is enabled in Harness.', 'Summarize diff.Lite override is enabled in Harness.'):
			self.assertIsNone(spec.find_consent({'requests': [{'id': 'r1', 'native_step': 0, 'text': bad_req}]}), bad_req)
		self.assertIsNotNone(spec.find_consent({'clarifications': [{'ask_step': 2, 'answer_step': 3, 'questions': ['Stop Gate check error loop detected. Authorize one-shot lite override for this turn only?'], 'answers': [{'id': 'A1', 'text': 'Yes'}]}]}))
if '__main__' == __name__:
	unittest.main()