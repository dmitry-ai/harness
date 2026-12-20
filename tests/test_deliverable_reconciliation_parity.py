# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-20 "Wire composite deliverable envelope parity across delivery reconcilers": https://github.com/dmitry-ai/harness/issues/789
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
# @used-by :meth:`DeliverableReconciliationParityTests.test_01_journal_core_norm_and_stop_gate_prepared_match_on_composite_envelope()`
# @used-by :meth:`DeliverableReconciliationParityTests.test_02_completion_record_and_orphan_matching_preserve_raw_body_sha256()`
# @used-by :meth:`DeliverableReconciliationParityTests.test_03_journal_reconciler_transitions_prepared_composite_to_delivered_and_detects_tamper()`
# @used-by :meth:`DeliverableReconciliationParityTests.test_05_stop_gate_real_body_sha_tamper_and_runtime_eval_import_budget()`
# @used-by :meth:`DeliverableReconciliationParityTests.test_06_reprepare_updates_embedded_artifact_and_matches_headerless_composite()`
def _build_sample_composite() -> tuple[str, dict, str]:
	from Df.Harness.Artifact.DeliverableEnvelopeCodec import DeliverableEnvelopeCodec
	from Df.Harness.Artifact.TurnArtifactDescriptor import TurnArtifactDescriptor
	from Df.Harness.Meta.Blocks import Blocks
	from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
	src = 'file:///C:/Users/dfedi/.gemini/antigravity/brain/76d18c47-51d1-4f0b-8ccf-7b72f760814c/implementation_plan.md'
	chat = f'# 1. План готов\n\nСм. [implementation_plan.md]({src}) и [раздел]({src}#2-архитектура).'
	plan = '# 1. Цель\n\nТекст.\n\n# 2. Архитектура\n\nДетали.'
	desc = TurnArtifactDescriptor('implementation_plan.md', plan, source_path='C:/Users/dfedi/.gemini/antigravity/brain/76d18c47-51d1-4f0b-8ccf-7b72f760814c/implementation_plan.md', source_uri=src)
	built = DeliverableEnvelopeCodec.build(chat, [desc])
	hdr = {'Time': {'Response': '2026-12-20 18:00:00 UTC+3'}, 'Project': {'Name': 'P', 'Path': 'C:/p'}, 'Artifacts': Blocks.build_artifacts({'embedded_artifacts': built['artifacts_meta']})}
	return (chat, built, HeaderRenderer.prepend(built['composite_text'], hdr))
class DeliverableReconciliationParityTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_journal_core_norm_and_stop_gate_prepared_match_on_composite_envelope(self) -> None:
		from Df.Harness.lib.hook_stop_ops import dfh_evaluate_prepared_match
		from Df.Harness.lib.journal_core import dfh_norm_journal_response_text
		chat, built, on_disk = _build_sample_composite()
		self.assertEqual(dfh_norm_journal_response_text(chat), dfh_norm_journal_response_text(on_disk))
		with tempfile.TemporaryDirectory() as tmp:
			step_file = Path(tmp) / '1.md'
			step_file.write_bytes(on_disk.encode('utf-8'))
			state = {'prepared': {'body_sha256': '0' * 64, 'response_file': str(step_file), 'response_sha256': hashlib.sha256(on_disk.encode('utf-8')).hexdigest()}}
			self.assertEqual('allow', dfh_evaluate_prepared_match(state, chat)['decision'])
			self.assertEqual('allow', dfh_evaluate_prepared_match(state, chat.replace('\n', '\r\n'))['decision'])
			self.assertEqual('continue', dfh_evaluate_prepared_match(state, chat + ' tampered')['decision'])
			step_file.write_bytes(on_disk.replace('План готов', 'Искажённый план').encode('utf-8'))
			self.assertEqual('continue', dfh_evaluate_prepared_match(state, chat)['decision'])
	# @used-by :mod:`unittest`
	def test_02_completion_record_and_orphan_matching_preserve_raw_body_sha256(self) -> None:
		from Df.Harness.lib.completion_record import dfh_matches_recorded_response, dfh_record
		from Df.Harness.lib.journal_core import dfh_journal_pair_dirs, dfh_norm_journal_response_text, dfh_norm_journal_text
		from Df.Harness.lib.journal_records import _match_orphan_window, dfh_matching_group_response
		chat, built, _ = _build_sample_composite()
		raw_sha = hashlib.sha256(chat.encode('utf-8')).hexdigest()
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp)
			jdir = root / '\ua66e'
			jdir.mkdir(parents=True, exist_ok=True)
			native = {'conversation_id': '11111111-2222-3333-4444-555555555555', 'native_backend': str(root / 'b'), 'platform': 'antigravity', 'source_file': str(root / 't.jsonl')}
			turn = {'embedded_artifacts': built['artifacts_meta'], 'requests': [{'id': 'r1', 'text': 'Make a plan'}], 'start_step': 1, 'turn_id': 't1'}
			rec, _ = dfh_record(root, native, turn, built['composite_text'], jdir)
			self.assertEqual(raw_sha, rec['body_sha256'])
			self.assertTrue(dfh_matches_recorded_response(rec, chat, raw_sha))
			rec_no_body = {k: v for k, v in rec.items() if 'body_sha256' != k}
			self.assertTrue(dfh_matches_recorded_response(rec_no_body, chat, raw_sha))
			matched_group = dfh_matching_group_response(jdir, ['r1'], chat)
			self.assertIsNotNone(matched_group)
			req_dir, res_dir = dfh_journal_pair_dirs(jdir)
			req_p = next(req_dir.rglob('1.md'))
			res_p = next(res_dir.rglob('1.md'))
			orphan = _match_orphan_window([1], {1: req_p}, {1: res_p}, [dfh_norm_journal_text('Make a plan')], dfh_norm_journal_response_text(chat))
			self.assertIsNotNone(orphan)
	# @used-by :mod:`unittest`
	def test_03_journal_reconciler_transitions_prepared_composite_to_delivered_and_detects_tamper(self) -> None:
		from Df.Harness.Completion.JournalReconciler import JournalReconciler
		from Df.Harness.lib.completion_core import dfh_turn_key, dfh_turns_folder
		from Df.Harness.lib.completion_record import dfh_record
		from Df.Harness.lib.completion_state import dfh_load_turn_state
		chat, built, _ = _build_sample_composite()
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp)
			jdir = root / '\ua66e'
			jdir.mkdir(parents=True, exist_ok=True)
			native = {'active_turn_id': None, 'conversation_id': '22222222-2222-3333-4444-555555555555', 'native_backend': str(root / 'b'), 'platform': 'antigravity', 'primary': True, 'source_file': str(root / 't.jsonl'), 'turns': []}
			turn = {'aborted': False, 'completed': True, 'completion_step': 5, 'embedded_artifacts': built['artifacts_meta'], 'final_step': 5, 'owned': True, 'requests': [{'id': 'r1', 'text': 'Make a plan'}], 'response': chat, 'start_step': 1, 'turn_id': 't1'}
			native['turns'].append(turn)
			st_path, st_val = dfh_load_turn_state(root, native, turn, journal_directory=jdir)
			rec, _ = dfh_record(root, native, turn, built['composite_text'], jdir)
			st_val['prepared'] = rec
			st_val['status'] = 'prepared'
			st_path.parent.mkdir(parents=True, exist_ok=True)
			st_path.write_text(json.dumps(st_val, ensure_ascii=False, indent=2), encoding='utf-8')
			res = JournalReconciler(root, native['conversation_id'], platform='antigravity', preloaded_native=native, journal_directory=jdir).run()
			self.assertTrue(res['valid'])
			self.assertEqual('delivered', res['turns'][0]['status'])
			self.assertTrue(res['turns'][0]['delivery_verified'])
			tampered_path = Path(rec['response_file'])
			tampered_path.write_text(tampered_path.read_text(encoding='utf-8').replace('Детали.', 'Подмена.'), encoding='utf-8')
			st_val['status'] = 'prepared'
			st_val['delivery'] = None
			st_val['journal_record'] = None
			st_path.write_text(json.dumps(st_val, ensure_ascii=False, indent=2), encoding='utf-8')
			res_bad = JournalReconciler(root, native['conversation_id'], platform='antigravity', preloaded_native=native, journal_directory=jdir).run()
			self.assertFalse(res_bad['valid'])
			self.assertEqual('conflict', res_bad['turns'][0]['status'])
			self.assertTrue((dfh_turns_folder(root) / f'{dfh_turn_key(native, turn)}.json').is_file())
	# @used-by :mod:`unittest`
	def test_04_stop_gate_import_budget_remains_within_limits(self) -> None:
		from Df.Harness.Gate.HookStartupBudgetSpecification import HookStartupBudgetSpecification
		import subprocess
		proc = subprocess.run([sys.executable, '-X', 'importtime', '-c', 'import sys; sys.path.insert(0, sys.argv[1]); import Df.Harness.lib.hook_stop_ops, Df.Harness.lib.artifact_envelope_ops', str(SCRIPTS)], capture_output=True, check=True, stdin=subprocess.DEVNULL, text=True, timeout=30)
		mods = HookStartupBudgetSpecification.parse_importtime(proc.stderr)
		viols = HookStartupBudgetSpecification.evaluate_importtime('check_stop_gate.py', mods)
		self.assertEqual([], viols)
	# @used-by :mod:`unittest`
	def test_05_stop_gate_real_body_sha_tamper_and_runtime_eval_import_budget(self) -> None:
		from Df.Harness.Gate.HookStartupBudgetSpecification import HookStartupBudgetSpecification
		from Df.Harness.lib.hook_stop_ops import dfh_evaluate_prepared_match
		import subprocess
		chat, _, on_disk = _build_sample_composite()
		real_body_sha = hashlib.sha256(chat.encode('utf-8')).hexdigest()
		with tempfile.TemporaryDirectory() as tmp:
			step_file = Path(tmp) / '1.md'
			step_file.write_bytes(on_disk.encode('utf-8'))
			state = {'prepared': {'body_sha256': real_body_sha, 'response_file': str(step_file), 'response_sha256': hashlib.sha256(on_disk.encode('utf-8')).hexdigest()}}
			self.assertEqual('allow', dfh_evaluate_prepared_match(state, chat)['decision'])
			step_file.write_bytes(on_disk.replace('Детали.', 'Подмена.').encode('utf-8'))
			self.assertEqual('continue', dfh_evaluate_prepared_match(state, chat)['decision'])
			step_file.unlink()
			self.assertEqual('continue', dfh_evaluate_prepared_match(state, chat)['decision'])
			step_file.write_bytes(on_disk.encode('utf-8'))
			code = 'import hashlib, pathlib, sys; sys.path.insert(0, sys.argv[1]); from Df.Harness.lib.hook_stop_ops import dfh_evaluate_prepared_match; p = pathlib.Path(sys.argv[2]); b = p.read_bytes(); st = {"prepared": {"body_sha256": "0"*64, "response_file": str(p), "response_sha256": hashlib.sha256(b).hexdigest()}}; assert "allow" == dfh_evaluate_prepared_match(st, sys.argv[3])["decision"]'
			proc = subprocess.run([sys.executable, '-X', 'importtime', '-c', code, str(SCRIPTS), str(step_file), chat], capture_output=True, check=True, stdin=subprocess.DEVNULL, text=True, timeout=30)
			viols = HookStartupBudgetSpecification.evaluate_importtime('check_stop_gate.py', HookStartupBudgetSpecification.parse_importtime(proc.stderr))
			self.assertEqual([], viols)
	# @used-by :mod:`unittest`
	def test_06_reprepare_updates_embedded_artifact_and_matches_headerless_composite(self) -> None:
		from Df.Harness.Artifact.DeliverableEnvelopeCodec import DeliverableEnvelopeCodec
		from Df.Harness.Artifact.TurnArtifactDescriptor import TurnArtifactDescriptor
		from Df.Harness.lib.completion_record import dfh_matches_recorded_response, dfh_record
		chat, built1, _ = _build_sample_composite()
		src = 'file:///C:/Users/dfedi/.gemini/antigravity/brain/76d18c47-51d1-4f0b-8ccf-7b72f760814c/implementation_plan.md'
		desc2 = TurnArtifactDescriptor('implementation_plan.md', '# 1. Цель\n\nОбновлено.\n\n# 2. Архитектура\n\nНовые детали.', source_path='C:/Users/dfedi/.gemini/antigravity/brain/76d18c47-51d1-4f0b-8ccf-7b72f760814c/implementation_plan.md', source_uri=src)
		built2 = DeliverableEnvelopeCodec.build(chat, [desc2])
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp)
			jdir = root / '\ua66e'
			jdir.mkdir(parents=True, exist_ok=True)
			native = {'conversation_id': '33333333-2222-3333-4444-555555555555', 'native_backend': str(root / 'b'), 'platform': 'antigravity', 'source_file': str(root / 't.jsonl')}
			turn = {'embedded_artifacts': built1['artifacts_meta'], 'requests': [{'id': 'r1', 'text': 'Make a plan'}], 'start_step': 1, 'turn_id': 't1'}
			rec1, _ = dfh_record(root, native, turn, built1['composite_text'], jdir)
			comp1_sha = hashlib.sha256(built1['composite_text'].encode('utf-8')).hexdigest()
			self.assertTrue(dfh_matches_recorded_response(rec1, built1['composite_text'], comp1_sha))
			with self.assertRaises(ValueError):
				dfh_record(root, native, turn, built2['composite_text'], jdir, allow_reprepare=False)
			turn['embedded_artifacts'] = built2['artifacts_meta']
			rec2, _ = dfh_record(root, native, turn, built2['composite_text'], jdir, allow_reprepare=True)
			self.assertTrue(rec2.get('reprepared_before_delivery'))
			self.assertNotEqual(rec1['response_sha256'], rec2['response_sha256'])
			self.assertIn('Новые детали.', Path(rec2['response_file']).read_text(encoding='utf-8'))
if '__main__' == __name__:
	unittest.main()
