# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-20 "Implement transactional ArtifactBackfillReconciler and journal-backfill-artifacts CLI": https://github.com/dmitry-ai/harness/issues/792
from __future__ import annotations
from pathlib import Path
import hashlib
import json
import sys
import tempfile
import unittest
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_CID = '00000000-0000-4000-8000-000000000001'
_PLAN_PATH = f'C:/nonexistent-test-host/brain/{_CID}/implementation_plan.md'
_PLAN_URI = f'file:///{_PLAN_PATH}'
# @used-by :meth:`ArtifactBackfillReconcilerTests.test_01_dry_run_and_live_backfill_prepared_turn_then_journal_sync_delivers()`
# @used-by :meth:`ArtifactBackfillReconcilerTests.test_02_backfill_delivered_turn_and_unrecoverable_legacy_step()`
# @used-by :meth:`ArtifactBackfillReconcilerTests.test_04_idempotence_rollback_on_failure_and_cli_handler()`
# @used-by :meth:`ArtifactBackfillReconcilerTests.test_05_rollback_prunes_new_admission_toctou_and_already_inline_idempotence()`
# @used-by :meth:`ArtifactBackfillReconcilerTests.test_07_backend_override_all_plan_scan_codex_opencode_and_masked_metadata_fallback()`
# @used-by :meth:`ArtifactBackfillReconcilerTests.test_08_codex_end_step_and_backend_guard_and_opencode_empty_db_no_disk_fallback()`
# @used-by :meth:`ArtifactBackfillReconcilerTests.test_09_codex_task_started_positive_recovery_with_blank_line_and_backend_precedence()`
def _seed_prepared_journal(root: Path, *, plan_content: str | None, chat_body: str, status: str='prepared') -> dict:
	from Df.Harness.Journal.Publisher import Publisher
	from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
	from Df.Harness.lib.admission_ops import dfh_admission_binding, dfh_capture_admission
	from Df.Harness.lib.journal_core import dfh_journal_pair_dirs, dfh_state_dir, dfh_step_file
	jdir = root / '\ua66e'
	turns_dir = root / '\ua616/data/turns'
	turns_dir.mkdir(parents=True, exist_ok=True)
	tk = 'a' * 40
	req_text = '/plan design feature'
	req_id = f'{_CID}-0'
	header = {'Agent': {'Instance': 'A0', 'Model': 'gemini-4-neon', 'System': 'Antigravity'}, 'Journal': {'Conversation': '1', 'Step': 1}, 'Project': {'Name': 'Demo', 'Path': root.as_posix()}, 'Trace': {'Conversation ID': _CID, 'Turn': {'ID': f'ag-{_CID}-0', 'Key': tk, 'Number': 1, 'Start Step': 0}}}
	full_resp = HeaderRenderer(header).render() + chat_body
	token = f'native-{tk}'
	ident = dfh_admission_binding(jdir, [req_text], full_resp, token, [req_id])
	cap = dfh_capture_admission([root, jdir], [req_text], full_resp, ident)
	steps = Publisher(jdir, [req_text], full_resp, token, [req_id], admission=cap, reserved_turn_key=tk).run()
	_, res_dir = dfh_journal_pair_dirs(jdir)
	res_file = dfh_step_file(res_dir, steps[0], directory=jdir)
	group_file = dfh_state_dir(jdir) / 'answer-groups' / f'{token}.json'
	rec = {'admission': cap.reference, 'body_sha256': hashlib.sha256(chat_body.encode('utf-8')).hexdigest(), 'group_file': str(group_file), 'group_sha256': hashlib.sha256(group_file.read_bytes()).hexdigest(), 'journal_steps': steps, 'recorded_at': '2026-12-20T06:41:49+00:00', 'response_file': str(res_file), 'response_sha256': hashlib.sha256(full_resp.encode('utf-8')).hexdigest(), 'reused_complete_journal_group': False}
	state = {'conversation_id': _CID, 'delivery': {**rec, 'native_response_sha256': hashlib.sha256(chat_body.encode('utf-8')).hexdigest(), 'verified': True} if 'delivered' == status else None, 'exec5_check': {'verified': True, 'violations': []}, 'journal': str(jdir), 'journal_record': rec if 'delivered' == status else None, 'key': tk, 'native_start_step': 0, 'native_turn_id': f'ag-{_CID}-0', 'platform': 'antigravity', 'prepared': rec, 'project_root': str(root), 'readiness_check': {'verified': True}, 'requests': [{'id': req_id, 'native_step': 0, 'text': req_text}], 'status': status}
	state_file = turns_dir / f'{tk}.json'
	state_file.write_text(json.dumps(state, indent=2), encoding='utf-8')
	if None is not plan_content:
		ti_rows = [
			{'step_index': 0, 'type': 'USER_INPUT'},
			{'step_index': 5, 'tool_calls': [{'args': {'ArtifactMetadata': {'RequestFeedback': True, 'Summary': 'Plan', 'UserFacing': True}, 'Content': plan_content, 'Path': _PLAN_PATH}, 'name': 'write_file'}], 'type': 'PLANNER_RESPONSE'},
			{'step_index': 6, 'type': 'GENERIC'},
		]
		(turns_dir / f'{_CID}-trace-index.json').write_text(json.dumps({'rows': ti_rows, 'version': 2}), encoding='utf-8')
	return {'group_file': group_file, 'jdir': jdir, 'old_adm_file': Path(cap.reference['file']), 'old_adm_sha': cap.reference['sha256'], 'req_id': req_id, 'req_text': req_text, 'res_file': res_file, 'state_file': state_file, 'tk': tk}
class ArtifactBackfillReconcilerTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_dry_run_and_live_backfill_prepared_turn_then_journal_sync_delivers(self) -> None:
		from Df.Harness.Completion.JournalReconciler import JournalReconciler
		from Df.Harness.Journal.ArtifactBackfillReconciler import ArtifactBackfillReconciler
		from Df.Harness.lib.admission_ops import dfh_admission_binding, dfh_verify_admission
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp) / 'proj'
			chat = f'# 1. Plan Summary\n\nSee [implementation_plan.md]({_PLAN_URI}).  \n'
			plan = '# 1. Target Architecture\n\n## 1.1. Proposed Architecture and Subsystem Design\n\nIntroduce a new ServiceOrchestrator module and CacheAdapter subsystem for routing.  \n'
			fx = _seed_prepared_journal(root, chat_body=chat, plan_content=plan, status='prepared')
			orig_bytes = fx['res_file'].read_bytes()
			dry = ArtifactBackfillReconciler(root, step=1, platform='antigravity', dry_run=True).run()
			self.assertTrue(dry['valid'])
			self.assertEqual('dry_run_ready', dry['results'][0]['status'])
			self.assertEqual(orig_bytes, fx['res_file'].read_bytes())
			self.assertFalse(dry['results'][0]['arch_telemetry']['verified'])
			live = ArtifactBackfillReconciler(root, step=1, platform='antigravity', dry_run=False).run()
			self.assertTrue(live['valid'], live)
			self.assertEqual('backfilled', live['results'][0]['status'])
			self.assertFalse(fx['old_adm_file'].exists())
			new_text = fx['res_file'].read_text(encoding='utf-8')
			self.assertIn('"Artifacts":', new_text)
			self.assertIn('"Backfilled": true', new_text)
			self.assertIn('# 2. Implementation Plan', new_text)
			self.assertIn('[implementation_plan.md](#2-implementation-plan)', new_text)
			st = json.loads(fx['state_file'].read_text(encoding='utf-8'))
			self.assertEqual(hashlib.sha256(chat.encode('utf-8')).hexdigest(), st['prepared']['body_sha256'])
			new_adm = st['prepared']['admission']
			adm_data = json.loads(Path(new_adm['file']).read_text(encoding='utf-8'))
			self.assertTrue(adm_data['historical_artifact_backfill'])
			self.assertEqual(fx['old_adm_sha'], adm_data['previous_admission_sha256'])
			ident = dfh_admission_binding(fx['jdir'], [fx['req_text']], new_text, f"native-{fx['tk']}", [fx['req_id']])
			self.assertEqual('verified', dfh_verify_admission(new_adm, ident)['status'])
			native = {'active_turn_id': None, 'conversation_id': _CID, 'native_backend': str(root), 'platform': 'antigravity', 'primary': True, 'source_file': str(root / 'tx.jsonl'), 'turns': [{'aborted': False, 'compaction': {}, 'completed': True, 'completion_step': 8, 'conversation_id': _CID, 'delegation': {}, 'exec5_violations': [], 'final_step': 8, 'http_fetch_violations': [], 'issue_actions': [], 'owned': True, 'requests': [{'id': fx['req_id'], 'native_step': 0, 'text': fx['req_text']}], 'response': chat, 'start_step': 0, 'touched_files': [], 'turn_id': f'ag-{_CID}-0', 'turn_index': 1}]}
			sync = JournalReconciler(root, _CID, platform='antigravity', preloaded_native=native).run()
			self.assertTrue(sync['valid'], sync)
			self.assertEqual('delivered', sync['turns'][0]['status'])
			self.assertTrue(sync['turns'][0]['delivery_verified'])
	# @used-by :mod:`unittest`
	def test_02_backfill_delivered_turn_and_unrecoverable_legacy_step(self) -> None:
		from Df.Harness.Journal.ArtifactBackfillReconciler import ArtifactBackfillReconciler
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp) / 'proj'
			chat = f'# 1. Delivered\n\nSee [implementation_plan.md]({_PLAN_URI}).  \n'
			fx = _seed_prepared_journal(root, chat_body=chat, plan_content='# 1. Scope\n\nDelivered plan.  \n', status='delivered')
			res = ArtifactBackfillReconciler(root, step=1, platform='antigravity').run()
			self.assertTrue(res['valid'], res)
			self.assertEqual('backfilled', res['results'][0]['status'])
			st = json.loads(fx['state_file'].read_text(encoding='utf-8'))
			self.assertEqual(st['prepared']['response_sha256'], st['delivery']['response_sha256'])
			self.assertEqual(st['prepared']['admission']['sha256'], st['delivery']['admission']['sha256'])
			root2 = Path(tmp) / 'legacy'
			fx2 = _seed_prepared_journal(root2, chat_body=chat, plan_content=None, status='delivered')
			before = fx2['res_file'].read_bytes()
			res2 = ArtifactBackfillReconciler(root2, all_steps=True, platform='antigravity').run()
			self.assertEqual('unrecoverable_ephemeral_artifact', res2['results'][0]['status'])
			self.assertEqual(before, fx2['res_file'].read_bytes())
	# @used-by :mod:`unittest`
	def test_03_unprepared_journal_reconciler_packages_turn_artifacts_policy_and_cli_registry(self) -> None:
		from Df.Harness.Artifact.TurnArtifactDescriptor import TurnArtifactDescriptor
		from Df.Harness.Completion.JournalReconciler import JournalReconciler
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		from Df.Harness.lib.cli_registry_defs import dfh_registered_commands
		self.assertIn('ephemeral_artifact_link', GateEnforcementPolicy.NON_WAIVABLE_ANSWER_GATES)
		self.assertIn('plan_deliverable', GateEnforcementPolicy.NON_WAIVABLE_ANSWER_GATES)
		self.assertIn('journal-backfill-artifacts', dfh_registered_commands())
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp) / 'proj'
			root.mkdir(parents=True, exist_ok=True)
			chat = f'# 1. Unprepared\n\nSee [implementation_plan.md]({_PLAN_URI}).  \n'
			art = TurnArtifactDescriptor('implementation_plan.md', '# 1. Recovered Plan\n\nBody.  \n', source_path=_PLAN_PATH, source_uri=_PLAN_URI).to_dict()
			native = {'active_turn_id': None, 'conversation_id': _CID, 'native_backend': str(root), 'platform': 'antigravity', 'primary': True, 'source_file': str(root / 'tx.jsonl'), 'turns': [{'aborted': False, 'compaction': {}, 'completed': True, 'completion_step': 8, 'conversation_id': _CID, 'delegation': {}, 'exec5_violations': [], 'final_step': 8, 'http_fetch_violations': [], 'issue_actions': [], 'owned': True, 'requests': [{'id': f'{_CID}-0', 'native_step': 0, 'text': '/plan recover'}], 'response': chat, 'start_step': 0, 'touched_files': [], 'turn_artifacts': [art], 'turn_id': f'ag-{_CID}-0', 'turn_index': 1}]}
			sync = JournalReconciler(root, _CID, platform='antigravity', preloaded_native=native).run()
			self.assertTrue(sync['valid'], sync)
			step_f = root / '\ua66e/\u227a/1\u201320/1.md'
			disk_text = step_f.read_text(encoding='utf-8')
			self.assertIn('"Artifacts":', disk_text)
			self.assertIn('# 2. Implementation Plan', disk_text)
			self.assertIn('#2-implementation-plan', disk_text)
	# @used-by :mod:`unittest`
	def test_04_idempotence_rollback_on_failure_and_cli_handler(self) -> None:
		from argparse import Namespace
		from unittest.mock import patch
		from Df.Harness.Journal.ArtifactBackfillReconciler import ArtifactBackfillReconciler
		from Df.Harness.lib.cli_registry_handlers import dfh_exec_journal_backfill_artifacts
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp) / 'proj'
			chat = f'# 1. Rollback\n\nSee [implementation_plan.md]({_PLAN_URI}).  \n'
			fx = _seed_prepared_journal(root, chat_body=chat, plan_content='# 1. Scope\n\nBody.  \n', status='prepared')
			orig_res = fx['res_file'].read_bytes()
			orig_grp = fx['group_file'].read_bytes()
			orig_st = fx['state_file'].read_bytes()
			with patch.object(ArtifactBackfillReconciler, '_ArtifactBackfillReconciler__update_turn_state', side_effect=RuntimeError('disk full')):
				with self.assertRaises(RuntimeError):
					ArtifactBackfillReconciler(root, step=1, platform='antigravity').run()
			self.assertEqual(orig_res, fx['res_file'].read_bytes())
			self.assertEqual(orig_grp, fx['group_file'].read_bytes())
			self.assertEqual(orig_st, fx['state_file'].read_bytes())
			self.assertTrue(fx['old_adm_file'].exists())
			cli_res = dfh_exec_journal_backfill_artifacts(Namespace(all=False, backend=None, conversation=None, dry_run=False, journal=None, platform='antigravity', project=str(root), step=1))
			self.assertTrue(cli_res['valid'], cli_res)
			self.assertEqual('backfilled', cli_res['results'][0]['status'])
			again = ArtifactBackfillReconciler(root, step=1, platform='antigravity').run()
			self.assertTrue(again['valid'])
			self.assertEqual('already_backfilled', again['results'][0]['status'])
			import subprocess
			proc = subprocess.run([sys.executable, str(SCRIPTS / 'harness.py'), 'journal-backfill-artifacts', str(root), '--step', '1', '--platform', 'antigravity', '--dry-run'], capture_output=True, check=False, stdin=subprocess.DEVNULL, text=True, timeout=30)
			self.assertEqual(0, proc.returncode, proc.stderr)
			self.assertEqual('already_backfilled', json.loads(proc.stdout)['results'][0]['status'])
	# @used-by :mod:`unittest`
	def test_05_rollback_prunes_new_admission_toctou_and_already_inline_idempotence(self) -> None:
		from unittest.mock import patch
		from Df.Harness.Journal.ArtifactBackfillReconciler import ArtifactBackfillReconciler
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp) / 'rb'
			chat = f'# 1. Rollback\n\nSee [implementation_plan.md]({_PLAN_URI}).  \n'
			fx = _seed_prepared_journal(root, chat_body=chat, plan_content='# 1. Scope\n\nBody.  \n', status='prepared')
			adm_dir = fx['old_adm_file'].parent
			with patch.object(ArtifactBackfillReconciler, '_ArtifactBackfillReconciler__update_turn_state', side_effect=RuntimeError('boom')):
				with self.assertRaises(RuntimeError):
					ArtifactBackfillReconciler(root, step=1, platform='antigravity').run()
			self.assertEqual([fx['old_adm_file'].name], [p.name for p in adm_dir.glob('*.json')])
			rec_inst = ArtifactBackfillReconciler(root, step=1, platform='antigravity')
			orig_commit = rec_inst._ArtifactBackfillReconciler__commit_locked
			with patch.object(rec_inst, '_ArtifactBackfillReconciler__commit_locked', side_effect=lambda c, f: (c['res_file'].write_bytes(c['res_file'].read_bytes() + b' '), orig_commit(c, f))[1]):
				with self.assertRaises(RuntimeError):
					rec_inst.run()
			root_in = Path(tmp) / 'inline'
			plan_txt = '# 1. Inline Plan\n\nAlready inside chat body.  \n'
			fx_in = _seed_prepared_journal(root_in, chat_body=plan_txt, plan_content=plan_txt, status='prepared')
			res_in = ArtifactBackfillReconciler(root_in, step=1, platform='antigravity').run()
			self.assertTrue(res_in['valid'])
			self.assertEqual('already_inline', res_in['results'][0]['status'])
			self.assertTrue(fx_in['old_adm_file'].exists())
	# @used-by :mod:`unittest`
	def test_06_multistep_backfill_preserves_canonical_first_step_response_file(self) -> None:
		from Df.Harness.Journal.ArtifactBackfillReconciler import ArtifactBackfillReconciler
		from Df.Harness.Journal.Publisher import Publisher
		from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
		from Df.Harness.lib.admission_ops import dfh_admission_binding, dfh_capture_admission
		from Df.Harness.lib.journal_core import dfh_journal_pair_dirs, dfh_state_dir, dfh_step_file
		with tempfile.TemporaryDirectory() as tmp:
			root_ms = Path(tmp) / 'ms'
			jdir = root_ms / '\ua66e'
			tdir = root_ms / '\ua616/data/turns'
			tdir.mkdir(parents=True, exist_ok=True)
			tk, chat = ('b' * 40, f'# 1. Multi\n\nSee [implementation_plan.md]({_PLAN_URI}).  \n')
			hdr = {'Agent': {'Instance': 'A0', 'Model': 'gemini-4-neon', 'System': 'Antigravity'}, 'Journal': {'Conversation': '1', 'Step': [1, 2]}, 'Project': {'Name': 'Demo', 'Path': root_ms.as_posix()}, 'Trace': {'Conversation ID': _CID, 'Turn': {'ID': f'ag-{_CID}-0', 'Key': tk, 'Number': 1, 'Start Step': 0}}}
			full_r = HeaderRenderer(hdr).render() + chat
			reqs, rids = (['/plan a', '/plan b'], [f'{_CID}-0', f'{_CID}-1'])
			ident = dfh_admission_binding(jdir, reqs, full_r, f'native-{tk}', rids)
			cap = dfh_capture_admission([root_ms, jdir], reqs, full_r, ident)
			steps = Publisher(jdir, reqs, full_r, f'native-{tk}', rids, admission=cap, reserved_turn_key=tk).run()
			res1 = dfh_step_file(dfh_journal_pair_dirs(jdir)[1], steps[0], directory=jdir)
			gf = dfh_state_dir(jdir) / 'answer-groups' / f'native-{tk}.json'
			rec = {'admission': cap.reference, 'body_sha256': hashlib.sha256(chat.encode('utf-8')).hexdigest(), 'group_file': str(gf), 'group_sha256': hashlib.sha256(gf.read_bytes()).hexdigest(), 'journal_steps': steps, 'response_file': str(res1), 'response_sha256': hashlib.sha256(full_r.encode('utf-8')).hexdigest()}
			sf = tdir / f'{tk}.json'
			sf.write_text(json.dumps({'conversation_id': _CID, 'delivery': None, 'journal': str(jdir), 'key': tk, 'native_start_step': 0, 'platform': 'antigravity', 'prepared': rec, 'project_root': str(root_ms), 'requests': [{'id': rids[0], 'text': reqs[0]}], 'status': 'prepared'}), encoding='utf-8')
			(tdir / f'{_CID}-trace-index.json').write_text(json.dumps({'rows': [{'step_index': 0, 'type': 'USER_INPUT'}, {'step_index': 5, 'tool_calls': [{'args': {'ArtifactMetadata': {'UserFacing': True}, 'Content': '# 1. Multi\n\nBody.  \n', 'Path': _PLAN_PATH}, 'name': 'write_file'}], 'type': 'PLANNER_RESPONSE'}], 'version': 2}), encoding='utf-8')
			ms_out = ArtifactBackfillReconciler(root_ms, step=2, platform='antigravity').run()
			self.assertTrue(ms_out['valid'], ms_out)
			self.assertEqual(str(res1), json.loads(sf.read_text(encoding='utf-8'))['prepared']['response_file'])
	# @used-by :mod:`unittest`
	def test_07_backend_override_all_plan_scan_codex_opencode_and_masked_metadata_fallback(self) -> None:
		from Df.Harness.Journal.ArtifactBackfillReconciler import ArtifactBackfillReconciler
		with tempfile.TemporaryDirectory() as tmp:
			root, backend = (Path(tmp) / 'be', Path(tmp) / 'ag_backend')
			tx = backend / 'brain' / _CID / '.system_generated/logs/transcript_full.jsonl'
			tx.parent.mkdir(parents=True, exist_ok=True)
			tx.write_text('\n'.join((json.dumps({'step_index': 0, 'type': 'USER_INPUT'}), json.dumps({'step_index': 4, 'tool_calls': [{'args': {'ArtifactMetadata': {'UserFacing': True}, 'Content': '# 1. Backend Plan\n\nRecovered via backend.  \n', 'Path': f'{backend.as_posix()}/brain/{_CID}/implementation_plan.md'}, 'name': 'write_file'}], 'type': 'PLANNER_RESPONSE'}))) + '\n', encoding='utf-8')
			_seed_prepared_journal(root, chat_body='# 1. Short\n\nShort reply.  \n', plan_content=None, status='prepared')
			out = ArtifactBackfillReconciler(root, all_steps=True, backend=backend, dry_run=True, platform='antigravity').run()
			self.assertEqual([1], out['targets'])
			self.assertEqual('dry_run_ready', out['results'][0]['status'])
			root_cdx = Path(tmp) / 'cdx'
			_seed_prepared_journal(root_cdx, chat_body='# 1. Codex\n\n<proposed_plan>\n# 1. Plan\n\nBody.  \n</proposed_plan>\n', plan_content=None, status='prepared')
			self.assertEqual('already_inline', ArtifactBackfillReconciler(root_cdx, step=1, dry_run=True, platform='codex').run()['results'][0]['status'])
			root_oc = Path(tmp) / 'oc'
			oc_plan = root_oc / '.opencode/plans/implementation_plan.md'
			oc_plan.parent.mkdir(parents=True, exist_ok=True)
			oc_plan.write_text('# 1. OC Plan\n\nBody.  \n', encoding='utf-8')
			_seed_prepared_journal(root_oc, chat_body=f'# 1. OC\n\nSee [plan](file:///{oc_plan.as_posix()}).  \n', plan_content=None, status='prepared')
			self.assertEqual('dry_run_ready', ArtifactBackfillReconciler(root_oc, step=1, dry_run=True, platform='opencode').run()['results'][0]['status'])
			root_mask = Path(tmp) / 'mask'
			priv_p = Path(tmp) / 'x/brain' / _CID / 'private.md'
			priv_p.parent.mkdir(parents=True, exist_ok=True)
			priv_p.write_text('# 1. Private\n\nHidden.  \n', encoding='utf-8')
			Path(f'{priv_p.as_posix()}.metadata.json').write_text(json.dumps({'userFacing': False}), encoding='utf-8')
			code_p = Path(tmp) / 'x/brain' / _CID / 'code_only.md'
			code_p.write_text('# 1. CodeOnly\n\nBody.  \n', encoding='utf-8')
			_seed_prepared_journal(root_mask, chat_body=f'# 1. Masked\n\n`file:///{code_p.as_posix()}` and [priv](file:///{priv_p.as_posix()}).  \n', plan_content=None, status='prepared')
			self.assertEqual('unrecoverable_ephemeral_artifact', ArtifactBackfillReconciler(root_mask, step=1, dry_run=True, platform='antigravity').run()['results'][0]['status'])
	# @used-by :mod:`unittest`
	def test_08_codex_end_step_and_backend_guard_and_opencode_empty_db_no_disk_fallback(self) -> None:
		from unittest.mock import patch
		from Df.Harness.Journal.ArtifactBackfillReconciler import ArtifactBackfillReconciler
		with tempfile.TemporaryDirectory() as tmp:
			root_c, cdx_be = (Path(tmp) / 'cdx2', Path(tmp) / 'cdx_be')
			cdx_be.mkdir(parents=True, exist_ok=True)
			tx = cdx_be / f'rollout-{_CID}.jsonl'
			rows = [
				{'payload': {'content': [{'text': '/plan t1', 'type': 'input_text'}], 'role': 'user', 'type': 'message'}, 'type': 'response_item'},
				{'payload': {'content': [{'text': 'Turn 1 summary.', 'type': 'output_text'}], 'role': 'assistant', 'type': 'message'}, 'type': 'response_item'},
				{'payload': {'content': [{'text': '/plan t2', 'type': 'input_text'}], 'role': 'user', 'type': 'message'}, 'type': 'response_item'},
				{'payload': {'content': [{'text': '<proposed_plan>\n# 1. Turn 2 Only\n\nSecret turn 2 plan.  \n</proposed_plan>', 'type': 'output_text'}], 'role': 'assistant', 'type': 'message'}, 'type': 'response_item'},
			]
			tx.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
			_seed_prepared_journal(root_c, chat_body='# 1. Turn 1\n\nTurn 1 summary.  \n', plan_content=None, status='prepared')
			c_out = ArtifactBackfillReconciler(root_c, step=1, backend=cdx_be, dry_run=True, platform='codex').run()
			self.assertEqual('unrecoverable_ephemeral_artifact', c_out['results'][0]['status'])
			root_o = Path(tmp) / 'oc2'
			oc_plan = root_o / '.opencode/plans/implementation_plan.md'
			oc_plan.parent.mkdir(parents=True, exist_ok=True)
			oc_plan.write_text('# 1. Later Turn Plan\n\nDo not leak.  \n', encoding='utf-8')
			_seed_prepared_journal(root_o, chat_body=f'# 1. OC\n\nSee [plan](file:///{oc_plan.as_posix()}).  \n', plan_content=None, status='prepared')
			with patch('Df.Harness.Journal.ArtifactBackfillReconciler.dfh_native_scan', return_value={'turns': [{'start_step': 0, 'turn_artifacts': []}]}):
				o_out = ArtifactBackfillReconciler(root_o, step=1, dry_run=True, platform='opencode').run()
			self.assertEqual('unrecoverable_ephemeral_artifact', o_out['results'][0]['status'])
	# @used-by :mod:`unittest`
	def test_09_codex_task_started_positive_recovery_with_blank_line_and_backend_precedence(self) -> None:
		from unittest.mock import patch
		from Df.Harness.Journal.ArtifactBackfillReconciler import ArtifactBackfillReconciler
		from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
		with tempfile.TemporaryDirectory() as tmp:
			root_c, cdx_be = (Path(tmp) / 'cdx3', Path(tmp) / 'cdx_be3')
			cdx_be.mkdir(parents=True, exist_ok=True)
			tx = cdx_be / f'rollout-{_CID}.jsonl'
			rows = [
				json.dumps({'payload': {'id': _CID}, 'type': 'session_meta'}),
				'',
				json.dumps({'payload': {'type': 'task_started'}, 'type': 'event_msg'}),
				json.dumps({'payload': {'content': [{'text': '/plan t1', 'type': 'input_text'}], 'role': 'user', 'type': 'message'}, 'type': 'response_item'}),
				json.dumps({'payload': {'type': 'user_message'}, 'type': 'event_msg'}),
				json.dumps({'payload': {'content': [{'text': '<proposed_plan>\n# 1. Turn 1 Plan\n\nTurn 1 detail.  \n</proposed_plan>', 'type': 'output_text'}], 'role': 'assistant', 'type': 'message'}, 'type': 'response_item'}),
				json.dumps({'payload': {'type': 'task_complete'}, 'type': 'event_msg'}),
				json.dumps({'payload': {'type': 'task_started'}, 'type': 'event_msg'}),
				json.dumps({'payload': {'content': [{'text': '/plan t2', 'type': 'input_text'}], 'role': 'user', 'type': 'message'}, 'type': 'response_item'}),
				json.dumps({'payload': {'content': [{'text': '<proposed_plan>\n# 1. Turn 2 Only\n\nSecret turn 2 plan.  \n</proposed_plan>', 'type': 'output_text'}], 'role': 'assistant', 'type': 'message'}, 'type': 'response_item'}),
				json.dumps({'payload': {'type': 'task_complete'}, 'type': 'event_msg'}),
			]
			tx.write_text('\n'.join(rows) + '\n', encoding='utf-8')
			fx = _seed_prepared_journal(root_c, chat_body='# 1. Turn 1\n\nTurn 1 summary.  \n', plan_content=None, status='prepared')
			hdr, body = HeaderRenderer.extract_leading(fx['res_file'].read_text(encoding='utf-8'))
			hdr['Trace']['Transcript'] = str(Path(tmp) / 'stale/missing.jsonl')
			hdr['Trace']['Turn']['Start Step'] = 2
			fx['res_file'].write_text(HeaderRenderer(hdr).render() + body, encoding='utf-8')
			with patch('Df.Harness.Journal.ArtifactBackfillReconciler.dfh_native_scan', side_effect=ValueError('no native codex db')):
				c_out = ArtifactBackfillReconciler(root_c, step=1, backend=cdx_be, dry_run=True, platform='codex').run()
			self.assertEqual('dry_run_ready', c_out['results'][0]['status'])
			self.assertEqual(1, len(c_out['results'][0]['artifacts']))
			self.assertEqual('#2-implementation-plan', c_out['results'][0]['anchors'][0])
if '__main__' == __name__:
	unittest.main()