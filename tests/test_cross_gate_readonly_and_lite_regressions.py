# 2026-12-03 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-03 "Fix LocalSourceAuditor numeric grounding and add cross-gate regression tests": https://github.com/dmitry-ai/harness/issues/526
from __future__ import annotations
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import hashlib
import json
import sqlite3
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
CID_A = '11111111-aaaa-4111-8111-111111111111'
CID_B = '22222222-bbbb-4222-8222-222222222222'
CONSENT = {'authorized': True, 'source': 'clarifications', 'answer_id': 'A1', 'ask_step': 2, 'answer_step': 3, 'request_id': None, 'text': 'Yes, enable one-shot lite.'}
# @used-by :func:`_seed_ag_db()`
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
# @used-by :meth:`CrossGateReadOnlyAndLiteRegressionsTests.test_04_lite_isolation_consent_and_post_turn_auto_expiration()`
def _seed_ag_db(backend: Path, proj: Path, cid: str, turns: list[tuple[int, str, str | None]]) -> Path:
	(backend / 'conversations').mkdir(parents=True, exist_ok=True)
	logs = backend / 'brain' / cid / '.system_generated/logs'
	logs.mkdir(parents=True, exist_ok=True)
	tx = logs / 'transcript_full.jsonl'
	rows: list[dict] = []
	steps: list[tuple[int, int, int, int, bytes]] = []
	last_u = 0
	for u_step, req_text, resp_text in turns:
		last_u = u_step
		rows.append({'step_index': u_step, 'type': 'USER_INPUT', 'content': req_text, 'created_at': '2026-12-03T01:00:00Z'})
		steps.append((u_step, 14, 3, 0, _encode_wire(19, _encode_wire(2, req_text.encode('utf-8')))))
		if None is not resp_text:
			rows.append({'step_index': u_step + 1, 'type': 'PLANNER_RESPONSE', 'content': resp_text, 'created_at': '2026-12-03T01:01:00Z'})
			steps.append((u_step + 1, 15, 3, 0, _encode_wire(20, _encode_wire(1, resp_text.encode('utf-8')))))
	tx.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows)), encoding='utf-8')
	idle = None is not turns[-1][2]
	with closing(sqlite3.connect(backend / 'conversation_summaries.db')) as conn:
		conn.execute('CREATE TABLE IF NOT EXISTS conversation_summaries(conversation_id TEXT PRIMARY KEY, parent_conversation_id TEXT, workspace_uris TEXT, status TEXT, not_fully_idle INTEGER, killed INTEGER, last_user_input_step_index INTEGER, agent_name TEXT)')
		conn.execute('INSERT OR REPLACE INTO conversation_summaries VALUES(?,?,?,?,?,?,?,?)', (cid, '', json.dumps([proj.resolve().as_uri()]), 'CASCADE_RUN_STATUS_IDLE' if idle else 'CASCADE_RUN_STATUS_RUNNING', 0 if idle else 1, 0, last_u, 'primary'))
		conn.commit()
	with closing(sqlite3.connect(backend / 'conversations' / f'{cid}.db')) as conn:
		conn.execute('CREATE TABLE IF NOT EXISTS steps(idx INTEGER, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
		conn.execute('DELETE FROM steps')
		conn.executemany('INSERT INTO steps VALUES(?,?,?,?,?)', steps)
		conn.commit()
	return tx
# @used-by :meth:`CrossGateReadOnlyAndLiteRegressionsTests.test_03_cross_turn_problem_issue_provenance_antireuse_and_omitted_disclosure()`
def _write_turn_json(root: Path, filename: str, payload: dict) -> Path:
	target = root / '\ua616/data/turns' / filename
	target.parent.mkdir(parents=True, exist_ok=True)
	target.write_text(json.dumps(payload, ensure_ascii=False, indent='\t') + '\n', encoding='utf-8')
	return target
# @used-by :mod:`unittest`
class CrossGateReadOnlyAndLiteRegressionsTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_local_source_auditor_thousand_grouping_and_bare_issue_refs(self) -> None:
		from Df.Harness.Analysis.Claim.StandaloneNumberExtractor import StandaloneNumberExtractor
		from Df.Harness.Grounding.LocalSourceAuditor import LocalSourceAuditor
		from Df.Harness.lib.grounding import dfh_clean_line_for_number_grounding
		nums = StandaloneNumberExtractor('Observed 1 234 rows, 12\u00a0345,50 items, and 2\u202f500 ms.').extract()
		self.assertEqual({'1234', '12345.50', '2500'}, nums)
		unmerged = StandaloneNumberExtractor('Split 12 34 and 1 2345 and 1 234.56.7 stay separate.').extract()
		self.assertNotIn('1234', unmerged)
		self.assertTrue({'12', '34'}.issubset(unmerged))
		cleaned_prose = dfh_clean_line_for_number_grounding('Updated [TriggerClassifier.py](source.md) per #512 and `#505` with order #31001234.', is_ticket=False)
		self.assertNotIn('512', cleaned_prose)
		self.assertNotIn('505', cleaned_prose)
		self.assertIn('31001234', cleaned_prose)
		cleaned_inv = dfh_clean_line_for_number_grounding('In [source.md](source.md) invoice `#5697111` and invoice `#4901` charged `$425.00`.', is_ticket=False)
		self.assertTrue('5697111' in cleaned_inv and '4901' in cleaned_inv, cleaned_inv)
		cleaned_ticket = dfh_clean_line_for_number_grounding('Ticket #512 references order #31001234.', is_ticket=True)
		self.assertIn('512', cleaned_ticket)
		self.assertIn('31001234', cleaned_ticket)
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			src = proj / 'source.md'
			src.write_text('Metrics snapshot:\ntotal_rows = 1234\nlatency_ms = 2500\norder_id = #31001234\n', encoding='utf-8')
			ok_md = 'See [source.md](source.md) for #512 and `#505`: observed 1 234 rows and 2\u00a0500 ms for order #31001234.  \n'
			self.assertEqual([], LocalSourceAuditor(proj, ok_md).run())
			bad_md = 'See [source.md](source.md) for #512: observed 9 876 rows.  \n'
			bad_errs = LocalSourceAuditor(proj, bad_md).run()
			self.assertTrue(any(('9876' in e for e in bad_errs)), bad_errs)
	# @used-by :mod:`unittest`
	def test_02_readonly_arch_trigger_and_response_unit_digest_caching(self) -> None:
		from Df.Harness.Arch.ResponseUnitDigestSpecification import ResponseUnitDigestSpecification
		from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
		readonly_diag = '## M-1. Inspect existing TriggerClassifier behavior\n\nCheck `scripts/Df/Harness/Arch/TriggerClassifier.py` and confirm current gate status without changing architecture.  \n'
		ro_res = TriggerClassifier.classify_markdown(readonly_diag)
		self.assertFalse(ro_res['significant'], ro_res)
		arch_unit = '## M-1. Add Policy Strategy\n\nImplement `scripts/Df/Harness/Gate/NewPolicy.py` with `class NewPolicy` wired into `PreToolUse`.  \n- **Pattern:** `Strategy`  \n- **Category:** `Behavioral`  \n- **Intent:** Encapsulate gate strictness policies in a new `NewPolicy` class integrated into `PreToolRegistry`.  \n- **Participants:** `NewPolicy`, `PreToolRegistry`.  \n- **Collaboration:** `PreToolRegistry` delegates allow/defer checks to `NewPolicy`.  \n- **Consequences:** Centralizes policy rules in one module.  \n'
		resp_v1 = '# Summary\n\nInitial intro prose.  \n\n' + arch_unit
		resp_v2 = '# Summary\n\nEdited intro prose without changing architecture.  \n\n' + arch_unit
		resp_mut = '# Summary\n\nInitial intro prose.  \n\n' + arch_unit.replace('Strategy', 'Observer')
		self.assertTrue(TriggerClassifier.classify_markdown(resp_v1)['significant'])
		units_v1 = ResponseUnitDigestSpecification.extract_units(resp_v1)['unit_hashes']
		self.assertTrue(units_v1)
		sha_v1 = hashlib.sha256(resp_v1.encode('utf-8')).hexdigest()
		index = {'approved_subjects': {'k1': {'kind': 'response', 'parent_id': CID_A, 'response_sha256': sha_v1, 'arch_unit_hashes': units_v1}}, 'review_owners': {}}
		self.assertTrue(ResponseUnitDigestSpecification(resp_v2).is_satisfied_by(index, CID_A))
		self.assertFalse(ResponseUnitDigestSpecification(resp_mut).is_satisfied_by(index, CID_A))
		self.assertFalse(ResponseUnitDigestSpecification(resp_v2).is_satisfied_by(index, CID_B))
	# @used-by :mod:`unittest`
	def test_03_cross_turn_problem_issue_provenance_antireuse_and_omitted_disclosure(self) -> None:
		from Df.Harness.Grounding.ProblemReportEvaluator import ProblemReportEvaluator
		u701 = 'https://github.com/dmitry-ai/harness/issues/701'
		u702 = 'https://github.com/dmitry-ai/harness/issues/702'
		with tempfile.TemporaryDirectory() as td:
			b = ProblemReportFixtureBuilder(Path(td), cid=CID_A, turn_key='tk-turn-02').with_git_repo().add_issue(701, owner_cid=CID_A, owner_turn_key='tk-turn-01', action=None).add_issue(702, owner_cid=CID_A, owner_turn_key='tk-turn-02', action='create', step=12)
			ctx = b.build_workspace()
			root = ctx['root']
			_write_turn_json(root, 'tk-turn-01.json', {'key': 'tk-turn-01', 'conversation_id': CID_A, 'status': 'open'})
			md_701_only = b.mixed_problem_markdown([{'issue': u701}])
			ev_omit = ProblemReportEvaluator(root, ctx['turn'], ctx['turn_state'], md_701_only, requests=ctx['requests']).evaluate()
			self.assertFalse(ev_omit['verified'])
			self.assertTrue(any(('OMITTED_CREATED_PROBLEM_ISSUE' in v and '/issues/702' in v for v in ev_omit['violations'])), ev_omit['violations'])
			self.assertFalse(any(('FOREIGN_PROBLEM_ISSUE' in v for v in ev_omit['violations'])), ev_omit['violations'])
			md_both = b.mixed_problem_markdown([{'issue': u701}, {'issue': u702}])
			ev_ok = ProblemReportEvaluator(root, ctx['turn'], ctx['turn_state'], md_both, requests=ctx['requests']).evaluate()
			self.assertTrue(ev_ok['verified'], ev_ok['violations'])
			deliv_rf = root / '\ua66e/\u227a/1\u201320/1.md'
			deliv_rf.parent.mkdir(parents=True, exist_ok=True)
			deliv_rf.write_text(f'Delivered Turn 1 report for {u701}.  \n', encoding='utf-8')
			_write_turn_json(root, 'tk-turn-01.json', {'key': 'tk-turn-01', 'conversation_id': CID_A, 'status': 'delivered', 'delivery': {'response_file': str(deliv_rf)}})
			ev_reuse = ProblemReportEvaluator(root, ctx['turn'], ctx['turn_state'], md_both, requests=ctx['requests']).evaluate()
			self.assertFalse(ev_reuse['verified'])
			self.assertTrue(any(('FOREIGN_PROBLEM_ISSUE' in v and '/issues/701' in v for v in ev_reuse['violations'])), ev_reuse['violations'])
	# @used-by :mod:`unittest`
	def test_04_lite_isolation_consent_and_post_turn_auto_expiration(self) -> None:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		from Df.Harness.Gate.LiteOverrideCli import LiteOverrideCli
		from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
		from Df.Harness.Gate.StopChecksGate import StopChecksGate
		from agent_tools import completion
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, backend = (base / 'proj', base / 'ag')
			(proj / '\ua66e/\u227a').mkdir(parents=True)
			(proj / '\ua66e/\u227b').mkdir(parents=True)
			(proj / '\ua616/data/turns').mkdir(parents=True)
			_seed_ag_db(backend, proj, CID_A, [(0, 'Finish task.', None)])
			_seed_ag_db(backend, proj, CID_B, [(0, 'Parallel task.', None)])
			beg_a = completion.begin(proj, CID_A, platform='antigravity', backend=backend)
			beg_b = completion.begin(proj, CID_B, platform='antigravity', backend=backend)
			tk_a, tk_b, t_dir = (beg_a['turn_key'], beg_b['turn_key'], proj / '\ua616/data/turns')
			# 2026-12-24 "Retire legacy regex consent and journal opt-out parsers into AspectCatalog": https://github.com/dmitry-ai/harness/issues/874
			self.assertIsNone(LiteOverrideCli._LiteOverrideCli__compiled_lite_consent({'conversation_id': CID_A, 'key': tk_a, 'status': 'open'}, CID_A, tk_a))
			consented = LiteOverrideCli._LiteOverrideCli__compiled_lite_consent({'aspect_policy': {'effective': {'grants': {}, 'restrictions': {}}, 'policy_sha256': 'pol-874', 'presets': ['lite']}, 'conversation_id': CID_A, 'key': tk_a, 'status': 'open'}, CID_A, tk_a)
			self.assertTrue(bool(consented and consented.get('authorized')))
			LiteOverrideStore.enable(t_dir, CID_A, tk_a, consent=CONSENT, reason='User authorized one-shot lite for Turn 1.')
			self.assertIsNone(GateEnforcementPolicy.load_active_lease(t_dir, CID_B, tk_b))
			fake_tdd = {'scopes': {}, 'verified': False, 'violations': ['EXEC-2 TDD-RED-GATE: demo.py']}
			body1 = 'Completed Turn 1 under one-shot lite.  \n'
			with patch.object(completion, '_tdd_status', return_value=fake_tdd):
				completion.prepare(proj, body1, CID_A, platform='antigravity', backend=backend)
			self.assertEqual('prepared_for_delivery', LiteOverrideStore.load_lease(t_dir, tk_a)['status'])
			self.assertIsNone(StopChecksGate().run(json.loads((t_dir / f'{tk_a}.json').read_text(encoding='utf-8')), turns_dir=t_dir))
			_seed_ag_db(backend, proj, CID_A, [(0, 'Finish task.', body1)])
			self.assertTrue(completion.sync(proj, CID_A, platform='antigravity', backend=backend)['valid'])
			self.assertEqual('consumed', LiteOverrideStore.load_lease(t_dir, tk_a)['status'])
			_seed_ag_db(backend, proj, CID_A, [(0, 'Finish task.', body1), (2, 'Turn two.', None)])
			with patch.object(completion, '_tdd_status', return_value=fake_tdd):
				with self.assertRaisesRegex(ValueError, 'TDD-RED-GATE'):
					completion.prepare(proj, 'Turn two answer.  \n', CID_A, platform='antigravity', backend=backend)
	# @used-by :mod:`unittest`
	def test_05_doc5_requirement_checker_excludes_arch_check_only(self) -> None:
		from Df.Harness.Grounding.Doc5RequirementChecker import Doc5RequirementChecker
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			dctx = ProblemReportFixtureBuilder(base / 'doc5').with_git_repo().add_issue(705, step=15).build_workspace()
			tx_arch = base / 'tx_arch.jsonl'
			rows = ({'step_index': 0, 'type': 'USER_INPUT', 'content': 'Check.'}, {'step_index': 10, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python harness.py arch-check .'}}]}, {'step_index': 11, 'type': 'GENERIC', 'content': 'Command exited with code 1.'})
			tx_arch.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
			self.assertFalse(Doc5RequirementChecker({'root': dctx['root'], 'turn': dctx['turn'], 'turn_state': dctx['turn_state'], 'native': {'platform': 'antigravity', 'conversation_id': dctx['cid'], 'source_file': str(tx_arch), 'primary': True}}).is_required())
			for tracked_cmd in ('answer-check', 'answer-prepare'):
				tx_cmd = base / f'tx_{tracked_cmd}.jsonl'
				tx_cmd.write_text(tx_arch.read_text(encoding='utf-8').replace('arch-check', tracked_cmd), encoding='utf-8')
				self.assertTrue(Doc5RequirementChecker({'root': dctx['root'], 'turn': dctx['turn'], 'turn_state': dctx['turn_state'], 'native': {'platform': 'antigravity', 'conversation_id': dctx['cid'], 'source_file': str(tx_cmd), 'primary': True}}).is_required(), tracked_cmd)
if '__main__' == __name__:
	unittest.main()