# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Completion.AnswerPreparer import AnswerPreparer
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.AnswerChecksGate import AnswerChecksGate
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
from Df.Harness.Grounding.ResponseAuditor import ResponseAuditor
from Df.Harness.Hook.MarkdownSlopGate import MarkdownSlopGate
from Df.Harness.Hook.PreInvocationGate import PreInvocationGate
from Df.Harness.Hook.RulesServerGate import RulesServerGate
from Df.Harness.Hook.StopGate import StopGate
from Df.Harness.Journal.ArtifactBackfillReconciler import ArtifactBackfillReconciler
from Df.Harness.Workflow.HealthAuditor import HealthAuditor
from Df.Harness.lib import completion_commands, hook_trace_cache as htc
from Df.Harness.lib.ag_review_wait import dfh_wait_for_reviewer_final_step
from Df.Harness.lib.hook_pre_invocation_ops import dfh_terminate_error
from agent_tools import hook_runtime, response_grounding, workflow
import atexit
import check_markdown_slop
import io
import json
import sqlite3
import tempfile
import unittest
# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
class T26(unittest.TestCase):
	_PRE_INV_IN = frozenset({'conversationId', 'cwd', 'sessionId', 'transcriptPath', 'workspacePaths'})
	_PRE_INV_OUT = frozenset({'injectSteps', 'terminationBehavior'})
	_PRE_TOOL_IN = frozenset({'conversationId', 'cwd', 'sessionId', 'toolCall', 'transcriptPath'})
	_PRE_TOOL_OUT = frozenset({'decision', 'overwrite', 'reason'})
	_STOP_IN = frozenset({'continuationActive', 'conversationId', 'cwd', 'error', 'executionNum', 'fullyIdle', 'hookEventName', 'lastUserInput', 'sessionId', 'terminationReason', 'transcriptPath', 'workspacePaths'})
	_STOP_OUT = frozenset({'decision', 'reason'})
	_SYNTH_KEYS = frozenset({'compaction_count', 'turnKey', 'turn_key'})
	_TEST_KEYS = frozenset({'enforce_arch_audit'})
	_WARM = (ActiveTurnPointer, AspectCatalog.sub_registry(AspectCatalog.MARKDOWN_ASPECT_IDS), AspectCatalog.sub_registry(AspectCatalog.ANSWER_DOC4_ASPECT_IDS), AspectCatalog.sub_registry(AspectCatalog.RESPONSE_AUDITOR_ASPECT_IDS), AspectCatalog.sub_registry(AspectCatalog.DF_ANALYSIS_ASPECT_IDS), AspectCatalog.sub_registry(AspectCatalog.REFUSAL_BANNER_ASPECT_IDS), GateEnforcementPolicy, HookWorkspaceLocator, LiteOverrideStore, completion_commands.dfh_check_answer(Path('.'), '# 1. W\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n'), MarkdownSlopGate({'conversationId': '00000000-0000-4000-8000-000000000000', 'cwd': str(Path('.')), 'toolCall': {'args': {'Content': '# H\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n', 'Path': 'a.md'}, 'name': 'write_file'}}).run())
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-27 "Defer PreTool policy loading and inject AnswerAuditContext across completion": https://github.com/dmitry-ai/harness/issues/1038
	# @used-by :meth:`T26.t11()`
	# @used-by :meth:`T26.t9()`
	@staticmethod
	def _answer_ops(root: Path, cid: str, resp: str) -> tuple[dict, dict]:
		tdir = root / '\ua616/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		rf = root / 'prepared.md'
		rf.write_text(resp, encoding='utf-8')
		val = {'aspect_policy': {'effective': {'grants': {'doc4.markdown_table': ['chat_reply']}, 'restrictions': {}}, 'policy_sha256': 'wt1'}, 'compaction_check': {'occurred': False, 'verified': True}, 'conversation_id': cid, 'delegation_check': {'aa_partial_read_violations': [], 'verified': True}, 'exec5_check': {'verified': True, 'violations': []}, 'http_fetch_check': {'verified': True, 'violations': []}, 'journal': str(root / '\ua66e'), 'key': 'tk26', 'prepared': None, 'readiness_check': {'verified': True}, 'status': 'open'}
		turn = {'aborted': False, 'completed': False, 'owned': True, 'requests': [{'id': 'r1', 'native_step': 1, 'text': 'Show summary table'}], 'start_step': 1, 'turn_id': 't1'}
		ops = {'code_lifecycle_status': lambda *_a, **_k: {'verified': True, 'violations': []}, 'folder': lambda _r: tdir, 'issue_first_status': lambda *_a, **_k: {'verified': True, 'violations': []}, 'lang_issues': lambda *_a, **_k: [], 'native': lambda *_a, **_k: {'active_turn_id': 't1', 'conversation_id': cid, 'platform': 'antigravity', 'primary': True, 'turns': [turn]}, 'now': lambda: '2026-12-27T00:00:00Z', 'persist': lambda _p, _v: None, 'record': lambda *_a, **_k: ({'body_sha256': 'a' * 64, 'group_file': str(root / 'g.json'), 'journal_steps': [1], 'response_file': str(rf), 'response_sha256': 'a' * 64}, {'verified': True}), 'state': lambda *_a, **_k: (tdir / 'tk26.json', val), 'tdd_status': lambda *_a, **_k: {'verified': True, 'violations': []}}
		return (ops, {'turn': turn, 'val': val})
	# 2026-12-27 "Defer PreTool policy loading and inject AnswerAuditContext across completion": https://github.com/dmitry-ai/harness/issues/1038
	# @used-by :meth:`T26.t10()`
	# @used-by :meth:`T26.t11()`
	# @used-by :meth:`T26.t12()`
	# @used-by :meth:`T26.t8()`
	# @used-by :meth:`T26.t9()`
	@classmethod
	def _tmp_root(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		(root / '\ua616/data/turns').mkdir(parents=True, exist_ok=True)
		return root
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :meth:`T26._planner_payload()`
	@staticmethod
	def _pb_field(number: int, wire_type: int, raw: bytes) -> bytes:
		return T26._varint_bytes((number << 3) | wire_type) + raw
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :meth:`T26.t5()`
	# @used-by :meth:`T26.t6()`
	@staticmethod
	def _planner_payload(text: str, *, with_tool_call: bool=False) -> bytes:
		inner = bytearray()
		if with_tool_call:
			inner.extend(T26._pb_field(7, 2, T26._varint_bytes(4) + b'call'))
		if text:
			enc = text.encode('utf-8')
			inner.extend(T26._pb_field(1, 2, T26._varint_bytes(len(enc)) + enc))
			inner.extend(T26._pb_field(8, 2, T26._varint_bytes(len(enc)) + enc))
		body = bytes(inner)
		return T26._pb_field(1, 0, T26._varint_bytes(15)) + T26._pb_field(4, 0, T26._varint_bytes(3)) + T26._pb_field(20, 2, T26._varint_bytes(len(body)) + body)
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :meth:`T26.t5()`
	# @used-by :meth:`T26.t6()`
	@staticmethod
	def _setup_trace(tmp: Path, rows_db: list[tuple[int, int, int, int, bytes | None]]) -> tuple[dict, Path, str]:
		tmp.mkdir(parents=True, exist_ok=True)
		cid, brain, conv_db = ('11111111-1111-1111-1111-111111111111', tmp / 'brain', tmp / 'conversations.db')
		sqlite3.connect(conv_db).close()
		t_path = brain / cid / '.system_generated' / 'logs' / 'transcript.jsonl'
		t_path.parent.mkdir(parents=True, exist_ok=True)
		t_path.write_text('{"step_index":0,"type":"USER_INPUT","content":"audit"}\n{"step_index":1,"type":"GENERIC","status":"DONE","content":"ok"}\n', encoding='utf-8')
		conn = sqlite3.connect(tmp / f'{cid}.db')
		conn.execute('CREATE TABLE steps (idx INTEGER PRIMARY KEY, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
		conn.executemany('INSERT INTO steps VALUES (?,?,?,?,?)', rows_db)
		conn.commit()
		conn.close()
		return ({'brain_dir': brain, 'conversations_db': conv_db}, tmp, cid)
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :meth:`T26._pb_field()`
	# @used-by :meth:`T26._planner_payload()`
	@staticmethod
	def _varint_bytes(value: int) -> bytes:
		out, cur = (bytearray(), value)
		while True:
			part, cur = (cur & 127, cur >> 7)
			if cur:
				out.append(part | 128)
			else:
				out.append(part)
				break
		return bytes(out)
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			hooks_fp = root / 'hooks.json'
			hooks_fp.write_text(json.dumps({'hooks': {'PreInvocation': [], 'PreToolUse': [], 'Stop': []}}), encoding='utf-8')
			cfg = json.loads(hooks_fp.read_text(encoding='utf-8'))
			events = {ev for grp in cfg.values() if isinstance(grp, dict) for ev in grp}
			self.assertEqual({'PreInvocation', 'PreToolUse', 'Stop'}, events)
			self.assertTrue('PostToolUse' not in events and 'SubagentStop' not in events)
			payload = {'conversationId': '11111111-1111-4111-8111-111111111111', 'cwd': str(root), 'workspacePaths': [str(root)]}
			self.assertTrue(set(payload).issubset(T26._PRE_INV_IN) and (not (set(payload) & T26._SYNTH_KEYS)))
			self.assertEqual({}, PreInvocationGate({}).run())
			out_term = dfh_terminate_error('Contract violation')
			self.assertTrue(set(out_term).issubset(T26._PRE_INV_OUT) and 'terminationReason' not in out_term)
			self.assertEqual('terminate', out_term['terminationBehavior'])
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			pt_in = {'conversationId': '11111111-1111-4111-8111-111111111111', 'cwd': td, 'toolCall': {'args': {'Path': str(Path(td) / 'a.txt')}, 'name': 'read_file'}}
			self.assertTrue(set(pt_in).issubset(T26._PRE_TOOL_IN) and (not (set(pt_in) & (T26._SYNTH_KEYS | T26._TEST_KEYS))))
			dec_r = RulesServerGate(pt_in).run()
			self.assertTrue(dec_r.get('decision') in ('allow', 'deny') and set(dec_r).issubset(T26._PRE_TOOL_OUT))
			dec_m = MarkdownSlopGate(pt_in).run()
			self.assertTrue(dec_m.get('decision') in ('allow', 'deny') and set(dec_m).issubset(T26._PRE_TOOL_OUT))
			st_in = {'continuationActive': False, 'conversationId': '11111111-1111-4111-8111-111111111111', 'cwd': td, 'error': False, 'executionNum': 0, 'fullyIdle': True, 'hookEventName': 'Stop', 'lastUserInput': 'hi', 'terminationReason': 'NO_TOOL_CALL'}
			self.assertTrue(set(st_in).issubset(T26._STOP_IN) and (not (set(st_in) & T26._SYNTH_KEYS)))
			dec_s = StopGate(st_in, backend_override=Path(td) / 'ag', settings_fn=lambda: {}).run()
			self.assertTrue(dec_s.get('decision') in ('allow', 'continue') and set(dec_s).issubset(T26._STOP_OUT))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		hook_doc = '---\ntitle: Demo\n---\nFirst sentence here. Second sentence on same line.\nNext run-on line\n'
		hook_issues = hook_runtime.scan_doc4_sentence_issues(hook_doc, mode='hook')
		self.assertEqual(hook_issues, check_markdown_slop.markdown_slop_issues(hook_doc))
		self.assertTrue(any(('multiple sentences' in item for item in hook_issues)) and any(('hard line break' in item for item in hook_issues)))
		wf_doc = '- **Item**: First sentence here. Second sentence ends here.\nAlpha beta gamma delta. Epsilon zeta eta theta.\n'
		wf_issues = hook_runtime.scan_doc4_sentence_issues(wf_doc, mode='workflow')
		self.assertEqual(wf_issues, workflow.doc4_sentence_issues(wf_doc))
		self.assertEqual(2, len(wf_issues))
		with tempfile.TemporaryDirectory() as td:
			tdir = Path(td)
			(tdir / 'turn1.json').write_text(json.dumps({'id': 1, 'status': 'open'}), encoding='utf-8')
			(tdir / 'turn1-checkpoint-recovery.json').write_text(json.dumps({'status': 'open'}), encoding='utf-8')
			(tdir / 'turn1-similar-exemptions.json').write_text(json.dumps({'status': 'open'}), encoding='utf-8')
			(tdir / 'broken.json').write_text('{bad', encoding='utf-8')
			self.assertEqual([('turn1.json', 1)], [(p.name, d['id']) for p, d in hook_runtime.iter_turn_state_files(tdir)])
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			tfile = Path(td) / 'transcript_full.jsonl'
			rows = (
				{'content': 'old', 'step_index': 1, 'type': 'USER_INPUT'},
				{'content': 'old reply', 'step_index': 2, 'type': 'PLANNER_RESPONSE'},
				{'content': 'new', 'step_index': 3, 'type': 'USER_INPUT'},
				{'content': 'new reply', 'step_index': 4, 'type': 'PLANNER_RESPONSE'},
			)
			tfile.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
			_, last_idx, seg_pos = hook_runtime.read_last_user_segment(tfile)
			self.assertEqual((2, [4]), (last_idx, [r['step_index'] for r in seg_pos]))
			_, last_step, seg_step = hook_runtime.read_last_user_segment(tfile, by_step_index=True)
			self.assertEqual((3, [4]), (last_step, [r['step_index'] for r in seg_step]))
		out_ok, out_err = (io.StringIO(), io.StringIO())
		res_ok = hook_runtime.run_json_hook(lambda p: {'decision': 'deny', 'reason': p['k']}, stdin=io.StringIO('{"k":"blocked"}'), stdout=out_ok)
		self.assertEqual({'decision': 'deny', 'reason': 'blocked'}, res_ok)
		self.assertEqual(res_ok, json.loads(out_ok.getvalue()))
		res_err = hook_runtime.run_json_hook(lambda _p: (_ for _ in ()).throw(RuntimeError('transient')), stdin=io.StringIO('{"k":"x"}'), stdout=out_err)
		self.assertEqual({'decision': 'allow'}, res_err)
		self.assertEqual({'decision': 'allow'}, json.loads(out_err.getvalue()))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			expected = '{"schema_version": 2, "result": "approved"}'
			paths, backend, cid = T26._setup_trace(Path(td), [(2, 15, 3, 0, T26._planner_payload(expected))])
			raw_disk = (paths['brain_dir'] / cid / '.system_generated' / 'logs' / 'transcript.jsonl').read_bytes()
			_, raw, rows, last = dfh_wait_for_reviewer_final_step(paths, backend, cid, transcript_path_fn=lambda b, c: Path(b) / c / '.system_generated' / 'logs' / 'transcript.jsonl', db_path_fn=lambda b, c, paths=None: Path(b) / f'{c}.db', completed_statuses=(3,))
			self.assertEqual((raw_disk, 2, 'PLANNER_RESPONSE', expected, 3), (raw, last['step_index'], last['type'], last['content'], len(rows)))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td)
			p1, b1, c1 = T26._setup_trace(root / 'one', [(2, 15, 3, 0, T26._planner_payload('text', with_tool_call=True))])
			with self.assertRaises(ValueError) as ctx:
				dfh_wait_for_reviewer_final_step(p1, b1, c1, transcript_path_fn=lambda b, c: Path(b) / c / '.system_generated' / 'logs' / 'transcript.jsonl', db_path_fn=lambda b, c, paths=None: Path(b) / f'{c}.db', completed_statuses=(3,))
			self.assertIn('no successful final response', str(ctx.exception))
			p2, b2, c2 = T26._setup_trace(root / 'two', [(2, 15, 3, 0, T26._planner_payload('done')), (3, 132, 3, 0, b'')])
			with self.assertRaises(ValueError):
				dfh_wait_for_reviewer_final_step(p2, b2, c2, transcript_path_fn=lambda b, c: Path(b) / c / '.system_generated' / 'logs' / 'transcript.jsonl', db_path_fn=lambda b, c, paths=None: Path(b) / f'{c}.db', completed_statuses=(3,))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve() / 'proj'
			turns_dir = proj / '\ua616/data/turns'
			turns_dir.mkdir(parents=True)
			cid = '11111111-2222-4333-8444-555555555555'
			(turns_dir / f'{cid}-trace-index.json').write_text(json.dumps({'offset': 10, 'rows': [{'step_index': 0, 'type': 'USER_INPUT'}]}), encoding='utf-8')
			combined = {'offset': 20, 'rows': [{'step_index': 0, 'type': 'USER_INPUT'}, {'step_index': 1, 'type': 'PLANNER_RESPONSE'}]}
			rec = ArtifactBackfillReconciler(proj)
			with patch.object(htc, 'dfh_load_disk_index', return_value=combined) as spy_load:
				rows = rec._ArtifactBackfillReconciler__load_ag_rows(cid, None, None)
			self.assertEqual((1, [0, 1]), (spy_load.call_count, [int(r['step_index']) for r in rows]))
	# 2026-12-27 "Defer PreTool policy loading and inject AnswerAuditContext across completion": https://github.com/dmitry-ai/harness/issues/1038
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		root = self._tmp_root('t8')
		doc, cid = (root / 'notes.md', '11111111-1111-4111-8111-111111111111')
		doc.write_text('# Title\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n\nOld line.  \n', encoding='utf-8')
		clean_pay = {'conversationId': cid, 'cwd': str(root), 'toolCall': {'args': {'Content': '# Title\n\nClean line.  \n', 'Path': str(root / 'clean.md')}, 'name': 'write_file'}}
		legacy_pay = {'conversationId': cid, 'cwd': str(root), 'toolCall': {'args': {'Path': str(doc), 'Replacement': 'New line.  \n', 'Target': 'Old line.  \n'}, 'name': 'edit_file'}}
		new_tbl_pay = {'conversationId': cid, 'cwd': str(root), 'toolCall': {'args': {'Content': '# Title\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n', 'Path': str(root / 'tbl.md')}, 'name': 'write_file'}}
		with patch.object(GateEnforcementPolicy, 'resolve_pre_tool_lease', return_value=None):
			with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy.empty()) as spy:
				self.assertEqual('allow', MarkdownSlopGate(clean_pay).run()['decision'])
				self.assertEqual('allow', MarkdownSlopGate(legacy_pay).run()['decision'])
				self.assertEqual(0, spy.call_count)
				self.assertEqual('deny', MarkdownSlopGate(new_tbl_pay).run()['decision'])
				self.assertEqual(1, spy.call_count)
			for pol_allow in (TurnAspectPolicy(grants={'doc4.markdown_table': frozenset({'markdown_file'})}, policy_sha256='tbl1'), TurnAspectPolicy(presets=frozenset({'unrestricted'}), policy_sha256='unr1')):
				with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=pol_allow) as spy_allow:
					self.assertEqual('allow', MarkdownSlopGate(new_tbl_pay).run()['decision'])
					self.assertEqual(1, spy_allow.call_count)
	# 2026-12-27 "Defer PreTool policy loading and inject AnswerAuditContext across completion": https://github.com/dmitry-ai/harness/issues/1038
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		root, cid = (self._tmp_root('t9'), '11111111-1111-4111-8111-111111111111')
		resp = '# 1. Summary\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n'
		ops, _ = self._answer_ops(root, cid, resp)
		self.assertFalse(hasattr(PlanDeliverableSpecification, 'markdown_slop_issues'))
		with patch.object(PlanDeliverableSpecification, 'resolve_answer_policy', wraps=PlanDeliverableSpecification.resolve_answer_policy) as spy_chk:
			res = completion_commands.dfh_check_answer(root, resp, cid, ops=ops)
		self.assertEqual((True, 1), (res['valid'], spy_chk.call_count))
	# 2026-12-27 "Defer PreTool policy loading and inject AnswerAuditContext across completion": https://github.com/dmitry-ai/harness/issues/1038
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		root, cid = (self._tmp_root('t10'), '11111111-1111-4111-8111-111111111111')
		resp = '# 1. Summary\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n'
		rf = root / '1.md'
		rf.write_text(resp, encoding='utf-8')
		st = {'aspect_policy': {'effective': {'grants': {'doc4.markdown_table': ['chat_reply']}, 'restrictions': {}}, 'policy_sha256': 'bf1'}, 'conversation_id': cid, 'key': 'tk26', 'requests': []}
		ctx = {'conversation_id': cid, 'platform': 'antigravity', 'res_file': rf, 'start_step': 1, 'state': st, 'transcript_path': None, 'turn_key': 'tk26'}
		with patch.object(PlanDeliverableSpecification, 'resolve_answer_policy', wraps=PlanDeliverableSpecification.resolve_answer_policy) as spy_bf, patch('agent_tools.arch.evaluator.evaluate_response_architecture', return_value={'verified': True}):
			errs, _ = ArtifactBackfillReconciler(root)._ArtifactBackfillReconciler__audit_composite(resp, ctx)
		self.assertEqual(([], 1), (errs, spy_bf.call_count))
		self.assertTrue(any(('table' in e.lower() for e in ResponseAuditor(root, resp, []).validate())))
		self.assertTrue(any(('table' in e.lower() for e in response_grounding.response_source_and_kb_issues(root, resp, []))))
		pol_g = TurnAspectPolicy(grants={'doc4.markdown_table': frozenset({'chat_reply'})}, policy_sha256='ag1')
		ok = {'verified': True}
		gate_ctx = {'addon_obs_chk': ok, 'arch_chk': ok, 'aspect_policy': pol_g, 'comp_chk': ok, 'del_chk': ok, 'doc4_errs': [], 'ephemeral_artifact_link_chk': ok, 'evicted_cited': [], 'exec5_chk': ok, 'heading_numbering_chk': ok, 'hook_crash_chk': ok, 'http_chk': ok, 'issue_first_chk': ok, 'lang_errs': [], 'lifecycle_chk': ok, 'link_errs': [], 'native': {'conversation_id': cid}, 'plan_deliverable_chk': ok, 'prob_errs': [], 'response': resp, 'role': 'primary', 'root': root, 'scatter_banner_chk': {'issues': [], 'valid': True}, 'scope_deferral_chk': ok, 'source_errs': [], 'tdd_chk': ok, 'turn': {'requests': []}, 'turn_key': 'tk26', 'unfinished_work_banner_chk': ok, 'value': st, 'verification_observability_chk': ok, 'wf_errs': []}
		with patch.object(PlanDeliverableSpecification, 'resolve_answer_policy', wraps=PlanDeliverableSpecification.resolve_answer_policy) as spy_ag:
			AnswerChecksGate().run(gate_ctx)
		self.assertEqual(0, spy_ag.call_count)
	# 2026-12-27 "Defer PreTool policy loading and inject AnswerAuditContext across completion": https://github.com/dmitry-ai/harness/issues/1038
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		root, cid = (self._tmp_root('t11'), '11111111-1111-4111-8111-111111111111')
		resp = '# 1. Summary\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n'
		ops, st = self._answer_ops(root, cid, resp)
		prep = AnswerPreparer(root, resp, {'turn_key': 'tk26'}, {'conversation_id': cid, 'platform': 'antigravity'}, st['turn'], _ops=ops)
		with patch.object(PlanDeliverableSpecification, 'resolve_answer_policy', wraps=PlanDeliverableSpecification.resolve_answer_policy) as spy_prep, patch('Df.Harness.Completion.AnswerPreparer.dfh_unchanged'), patch('agent_tools.scope_deferral.check_runner_scope_deferral'), patch('Df.Harness.Completion.AnswerPreparer.dfh_sync_antigravity_conversation_title', return_value=None), patch.object(AnswerPreparer, '_AnswerPreparer__record_prepared_telemetry'), patch('agent_tools.arch.evaluator.check_runner_architecture'), patch('Df.Harness.lib.blocked_report_ops.dfh_check_runner_hook_crashes'), patch('Df.Harness.lib.blocked_report_ops.dfh_check_runner_addon_observability'), patch('Df.Harness.lib.blocked_report_ops.dfh_check_runner_verification_observability'):
			out = prep.run()
		self.assertEqual((True, 1), (out['ready'], spy_prep.call_count))
	# 2026-12-27
	# "Exclude linked worktrees from HealthAuditor one-off script scan":
	# https://github.com/dmitry-ai/harness/issues/1125
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		root = self._tmp_root('t12')
		for fp in (root / '\ua616/data/worktrees/wt1/scripts/tracked.py', root / '\ua616/data/scratch/oneoff.py', root / '.agents/bad.sh'):
			fp.parent.mkdir(parents=True, exist_ok=True)
			fp.write_text('x = 1\n', encoding='utf-8')
		issues: list[dict] = []
		HealthAuditor(root)._HealthAuditor__check_one_off_scripts(issues)
		self.assertEqual(['project.one_off_script', 'project.one_off_script'], [i['code'] for i in issues])
		self.assertEqual(['bad.sh', 'oneoff.py'], sorted((Path(i['file']).name for i in issues)))