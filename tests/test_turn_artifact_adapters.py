# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-20 "Implement platform turn artifact replay adapters across Antigravity Codex and OpenCode": https://github.com/dmitry-ai/harness/issues/790
from __future__ import annotations
from pathlib import Path
import json
import sys
import tempfile
import unittest
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_CID = '76d18c47-51d1-4f0b-8ccf-7b72f760814c'
class TurnArtifactAdapterTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_antigravity_replay_write_append_single_edit_atomic_batch_and_denied_skip(self) -> None:
		from Df.Harness.Platform.Antigravity.TurnArtifactAdapter import TurnArtifactAdapter
		plan_p = f'C:/Users/dfedi/.gemini/antigravity/brain/{_CID}/implementation_plan.md'
		rows = [
			{'step_index': 0, 'type': 'USER_INPUT', 'content': '/plan build'},
			{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'ArtifactMetadata': {'RequestFeedback': True, 'Summary': 'Plan v1', 'UserFacing': True}, 'Content': '# 1. Alpha\n\nFoo Bar.\n', 'Path': plan_p}}]},
			{'step_index': 2, 'type': 'GENERIC', 'content': 'Created file.'},
			{'step_index': 3, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Append': True, 'Content': 'Tail.\n', 'Path': plan_p}}]},
			{'step_index': 4, 'type': 'GENERIC', 'content': 'Appended.'},
			{'step_index': 5, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'edit_file', 'args': {'Edits': [{'Replacement': 'Bar', 'Target': 'Foo'}, {'Replacement': 'Baz', 'Target': 'Bar'}], 'Path': plan_p}}]},
			{'step_index': 6, 'type': 'GENERIC', 'content': 'Applied 2 edits.'},
			{'step_index': 7, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'edit_file', 'args': {'Path': plan_p, 'Replacement': 'CORRUPT', 'Target': 'Tail.'}}]},
			{'step_index': 8, 'type': 'GENERIC', 'content': 'Encountered error in tool execution: tool call denied by pre-tool hook'},
			{'step_index': 9, 'type': 'PLANNER_RESPONSE', 'content': 'Summary ready.'},
		]
		arts = TurnArtifactAdapter.extract_turn_artifacts(rows, conversation_id=_CID, start_step=0, end_step=9, chat_body='Summary ready.')
		self.assertEqual(1, len(arts))
		self.assertEqual('implementation_plan.md', arts[0]['artifact_id'])
		self.assertEqual('# 1. Alpha\n\nBar Baz.\nTail.\n', arts[0]['content'])
		self.assertTrue(arts[0]['user_facing'])
		self.assertTrue(arts[0]['request_feedback'])
		self.assertEqual('Plan v1', arts[0]['summary'])
	# @used-by :mod:`unittest`
	def test_02_antigravity_multi_turn_prevents_time_travel_and_replays_turn2_from_step_zero(self) -> None:
		from Df.Harness.Platform.Antigravity.TurnArtifactAdapter import TurnArtifactAdapter
		with tempfile.TemporaryDirectory() as tmp:
			brain = Path(tmp) / 'brain'
			conv_dir = brain / _CID
			conv_dir.mkdir(parents=True, exist_ok=True)
			plan_p = (conv_dir / 'implementation_plan.md').as_posix()
			(conv_dir / 'implementation_plan.md').write_text('# 1. V2\n\nUpdated.\n', encoding='utf-8')
			rows = [
				{'step_index': 0, 'type': 'USER_INPUT', 'content': '/plan v1'},
				{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'ArtifactMetadata': {'UserFacing': True}, 'Content': '# 1. V1\n\nInitial.\n', 'Path': plan_p}}]},
				{'step_index': 2, 'type': 'GENERIC', 'content': 'Created file.'},
				{'step_index': 3, 'type': 'PLANNER_RESPONSE', 'content': 'V1 ready.'},
				{'step_index': 4, 'type': 'USER_INPUT', 'content': 'Update plan to V2'},
				{'step_index': 5, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'edit_file', 'args': {'Path': plan_p, 'Replacement': '# 1. V2\n\nUpdated.', 'Target': '# 1. V1\n\nInitial.'}}]},
				{'step_index': 6, 'type': 'GENERIC', 'content': 'Made 1 replacement.'},
				{'step_index': 7, 'type': 'PLANNER_RESPONSE', 'content': 'V2 ready.'},
				{'step_index': 8, 'type': 'USER_INPUT', 'content': 'Thanks'},
				{'step_index': 9, 'type': 'PLANNER_RESPONSE', 'content': 'Welcome.'},
			]
			t1 = TurnArtifactAdapter.extract_turn_artifacts(rows, brain_dir=brain, chat_body='V1 ready.', conversation_id=_CID, end_step=3, start_step=0)
			t2 = TurnArtifactAdapter.extract_turn_artifacts(rows, brain_dir=brain, chat_body='V2 ready.', conversation_id=_CID, end_step=7, start_step=4)
			t3 = TurnArtifactAdapter.extract_turn_artifacts(rows, brain_dir=brain, chat_body='Welcome.', conversation_id=_CID, end_step=9, start_step=8)
			self.assertEqual(1, len(t1))
			self.assertEqual('# 1. V1\n\nInitial.\n', t1[0]['content'])
			self.assertEqual(1, len(t2))
			self.assertEqual('# 1. V2\n\nUpdated.\n', t2[0]['content'])
			self.assertEqual([], t3)
	# @used-by :mod:`unittest`
	def test_03_antigravity_filters_service_files_and_reads_metadata_sidecar(self) -> None:
		from Df.Harness.Platform.Antigravity.TurnArtifactAdapter import TurnArtifactAdapter
		with tempfile.TemporaryDirectory() as tmp:
			brain = Path(tmp) / 'brain'
			conv_dir = brain / _CID
			conv_dir.mkdir(parents=True, exist_ok=True)
			(conv_dir / 'custom_plan.md.metadata.json').write_text(json.dumps({'summary': 'Custom summary', 'userFacing': True}), encoding='utf-8')
			ignored = ('task.md', 'implementation_plan.md.resolved.0', 'scratch/tmp.md', 'browser_sandbox/a.md', '.system_generated/log.md', '.user_uploaded/u.md')
			calls = [{'name': 'write_file', 'args': {'ArtifactMetadata': {'UserFacing': True}, 'Content': '# 1. Noise\n', 'Path': (conv_dir / rel).as_posix()}} for rel in ignored]
			calls.append({'name': 'write_file', 'args': {'ArtifactMetadata': {'UserFacing': False}, 'Content': '# 1. Private\n', 'Path': (conv_dir / 'internal.md').as_posix()}})
			calls.append({'name': 'write_file', 'args': {'Content': '# 1. Custom\n\nBody.\n', 'Path': (conv_dir / 'custom_plan.md').as_posix()}})
			rows = [{'step_index': 0, 'type': 'USER_INPUT', 'content': '/plan'}, {'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': calls}, {'step_index': 2, 'type': 'PLANNER_RESPONSE', 'content': 'Done.'}]
			arts = TurnArtifactAdapter.extract_turn_artifacts(rows, brain_dir=brain, chat_body='Done.', conversation_id=_CID, end_step=2, start_step=0)
			self.assertEqual(['custom_plan.md'], [a['artifact_id'] for a in arts])
			self.assertEqual('Custom summary', arts[0]['summary'])
	# @used-by :mod:`unittest`
	def test_04_codex_inline_dedup_and_opencode_step_bounded_replay(self) -> None:
		from Df.Harness.Artifact.DeliverableEnvelopeCodec import DeliverableEnvelopeCodec
		from Df.Harness.Platform.Codex.TurnArtifactAdapter import TurnArtifactAdapter as CodexAdapter
		from Df.Harness.Platform.OpenCode.TurnArtifactAdapter import TurnArtifactAdapter as OpenCodeAdapter
		cx_resp = 'Intro.\n\n<proposed_plan>\n# 1. Design\n\nSteps.\n</proposed_plan>'
		cx_inline = CodexAdapter.extract_turn_artifacts(cx_resp, chat_body=cx_resp)
		self.assertEqual(1, len(cx_inline))
		self.assertTrue(cx_inline[0]['already_inline'])
		self.assertEqual(0, DeliverableEnvelopeCodec.build(cx_resp, cx_inline)['embedded_count'])
		cx_summary = CodexAdapter.extract_turn_artifacts(cx_resp, chat_body='Short summary only.')
		self.assertFalse(cx_summary[0]['already_inline'])
		self.assertEqual(1, DeliverableEnvelopeCodec.build('Short summary only.', cx_summary)['embedded_count'])
		msgs = [{'id': 'm1', 'seq': 1, 'type': 'user'}, {'id': 'm2', 'seq': 2, 'type': 'assistant'}, {'id': 'm3', 'seq': 3, 'type': 'user'}, {'id': 'm4', 'seq': 4, 'type': 'assistant'}, {'id': 'm5', 'seq': 5, 'type': 'user'}, {'id': 'm6', 'seq': 6, 'type': 'assistant'}]
		parts = {
			'm2': [{'data': {'name': 'write', 'state': {'input': {'content': '# 1. OC V1\n', 'path': 'C:/proj/.opencode/plans/feature.md'}, 'status': 'completed'}}, 'type': 'tool'}],
			'm4': [{'data': {'name': 'edit', 'state': {'input': {'newString': '# 1. OC V2\n', 'oldString': '# 1. OC V1\n', 'path': 'C:/proj/.opencode/plans/feature.md'}, 'status': 'completed'}}, 'type': 'tool'}],
			'm6': [],
		}
		oc1 = OpenCodeAdapter.extract_turn_artifacts(msgs, parts, chat_body='Done.', end_step=2, start_step=1)
		oc2 = OpenCodeAdapter.extract_turn_artifacts(msgs, parts, chat_body='Updated.', end_step=4, start_step=3)
		oc3 = OpenCodeAdapter.extract_turn_artifacts(msgs, parts, chat_body='Thanks.', end_step=6, start_step=5)
		self.assertEqual('# 1. OC V1\n', oc1[0]['content'])
		self.assertEqual('# 1. OC V2\n', oc2[0]['content'])
		self.assertEqual([], oc3)
	# @used-by :mod:`unittest`
	def test_05_attach_turns_active_turn_codex_row_fallback_and_opencode_scope(self) -> None:
		from Df.Harness.Platform.Antigravity.TurnArtifactAdapter import TurnArtifactAdapter as AgAdapter
		from Df.Harness.Platform.Codex.TurnArtifactAdapter import TurnArtifactAdapter as CxAdapter
		from Df.Harness.Platform.OpenCode.TurnArtifactAdapter import TurnArtifactAdapter as OcAdapter
		plan_p = f'C:/Users/dfedi/.gemini/antigravity/brain/{_CID}/implementation_plan.md'
		ag_rows = [
			{'step_index': 0, 'type': 'USER_INPUT', 'content': '/plan'},
			{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'ArtifactMetadata': {'UserFacing': True}, 'Content': '# 1. Active\n', 'Path': plan_p}}]},
			{'step_index': 2, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Content': '# 1. Clobber\n', 'Path': plan_p}}]},
		]
		ag_turns = AgAdapter.attach_turns([{'final_step': None, 'response': '', 'start_step': 0}], ag_rows, conversation_id=_CID)
		self.assertEqual('# 1. Active\n', ag_turns[0]['turn_artifacts'][0]['content'])
		cx_rows = [(1, {'payload': {'content': [{'text': '<proposed_plan>\n# 1. Row Plan\n</proposed_plan>', 'type': 'output_text'}], 'role': 'assistant', 'type': 'message'}, 'type': 'response_item'})]
		cx_turns = CxAdapter.attach_turns([{'completion_step': 2, 'final_step': 2, 'response': 'Summary only.', 'start_step': 0}], cx_rows)
		self.assertEqual('# 1. Row Plan', cx_turns[0]['turn_artifacts'][0]['content'])
		self.assertFalse(cx_turns[0]['turn_artifacts'][0]['already_inline'])
		oc_msgs = [{'id': 'm1', 'seq': 1, 'type': 'user'}, {'id': 'm2', 'seq': 2, 'type': 'assistant'}]
		oc_parts = {'m2': [
			{'data': {'name': 'write', 'state': {'input': {'content': '# 1. Repo\n', 'path': 'C:/proj/docs/implementation_plan.md'}, 'status': 'completed'}}, 'type': 'tool'},
			{'data': {'name': 'write', 'state': {'input': {'content': '# 1. Bad\n', 'path': 'C:/proj/.opencode/plans/bad.md'}, 'status': 'error'}}, 'type': 'tool'},
		]}
		oc_turns = OcAdapter.attach_turns([{'completion_step': 2, 'final_step': 2, 'response': 'Done.', 'start_step': 1}], oc_msgs, oc_parts)
		self.assertEqual([], oc_turns[0]['turn_artifacts'])
	# @used-by :mod:`unittest`
	def test_06_antigravity_chunk_line_window_allow_multiple_noop_and_mapping_rows(self) -> None:
		from types import MappingProxyType
		from Df.Harness.Platform.Antigravity.TurnArtifactAdapter import TurnArtifactAdapter
		plan_p = f'C:/Users/dfedi/.gemini/antigravity/brain/{_CID}/implementation_plan.md'
		rows = [
			MappingProxyType({'content': '/plan', 'step_index': 0, 'type': 'USER_INPUT'}),
			MappingProxyType({'step_index': 1, 'tool_calls': [{'args': {'ArtifactMetadata': {'Summary': 'V1', 'UserFacing': True}, 'Content': 'dup\ndup\ndup\n', 'Path': plan_p}, 'name': 'write_file'}], 'type': 'PLANNER_RESPONSE'}),
			MappingProxyType({'step_index': 2, 'tool_calls': [{'args': {'AllowMultiple': False, 'EndLine': 2, 'Path': plan_p, 'ReplacementContent': 'mid', 'StartLine': 2, 'TargetContent': 'dup'}, 'name': 'replace_file_content'}], 'type': 'PLANNER_RESPONSE'}),
			MappingProxyType({'step_index': 3, 'tool_calls': [{'args': {'AllowMultiple': False, 'EndLine': 3, 'Path': plan_p, 'ReplacementContent': 'bad', 'StartLine': 1, 'TargetContent': 'dup'}, 'name': 'replace_file_content'}], 'type': 'PLANNER_RESPONSE'}),
			MappingProxyType({'content': 'V1 ready.', 'step_index': 4, 'type': 'PLANNER_RESPONSE'}),
			MappingProxyType({'content': 'Turn 2 no-op', 'step_index': 5, 'type': 'USER_INPUT'}),
			MappingProxyType({'step_index': 6, 'tool_calls': [{'args': {'ArtifactMetadata': {'Summary': 'Corrupt', 'UserFacing': False}, 'Content': 'clobber', 'Path': plan_p}, 'name': 'write_file'}], 'type': 'PLANNER_RESPONSE'}),
			MappingProxyType({'step_index': 7, 'tool_calls': [{'args': {'Path': plan_p, 'Replacement': 'x', 'Target': 'MISSING'}, 'name': 'edit_file'}], 'type': 'PLANNER_RESPONSE'}),
			MappingProxyType({'content': 'No changes.', 'step_index': 8, 'type': 'PLANNER_RESPONSE'}),
		]
		t1 = TurnArtifactAdapter.extract_turn_artifacts(rows, chat_body='V1 ready.', conversation_id=_CID, end_step=4, start_step=0)
		t2 = TurnArtifactAdapter.extract_turn_artifacts(rows, chat_body='No changes.', conversation_id=_CID, end_step=8, start_step=5)
		self.assertEqual('dup\nmid\ndup\n', t1[0]['content'])
		self.assertEqual('V1', t1[0]['summary'])
		self.assertEqual([], t2)
	# @used-by :mod:`unittest`
	def test_07_opencode_relative_paths_nested_artifact_ids_and_noop_edit_guard(self) -> None:
		from Df.Harness.Platform.OpenCode.TurnArtifactAdapter import TurnArtifactAdapter
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp)
			msgs = [{'id': 'm1', 'seq': 1, 'type': 'user'}, {'id': 'm2', 'seq': 2, 'type': 'assistant'}, {'id': 'm3', 'seq': 3, 'type': 'user'}, {'id': 'm4', 'seq': 4, 'type': 'assistant'}]
			parts = {
				'm2': [
					{'data': {'name': 'write', 'state': {'input': {'content': '# 1. A\n', 'path': '.opencode/plans/a/plan.md'}, 'status': 'completed'}}, 'type': 'tool'},
					{'data': {'name': 'write', 'state': {'input': {'content': '# 1. B\n', 'path': (root / '.opencode/plans/b/plan.md').as_posix()}, 'status': 'completed'}}, 'type': 'tool'},
				],
				'm4': [
					{'data': {'name': 'edit', 'state': {'input': {'newString': '# 1. A2\n', 'oldString': 'NONEXISTENT', 'path': (root / '.opencode/plans/a/plan.md').as_posix()}, 'status': 'completed'}}, 'type': 'tool'},
				],
			}
			t1 = TurnArtifactAdapter.extract_turn_artifacts(msgs, parts, chat_body='Done.', end_step=2, session_dir=root, start_step=1)
			t2 = TurnArtifactAdapter.extract_turn_artifacts(msgs, parts, chat_body='Noop.', end_step=4, session_dir=root, start_step=3)
			self.assertEqual(['a/plan.md', 'b/plan.md'], [a['artifact_id'] for a in t1])
			self.assertTrue(t1[0]['source_uri'].startswith('file:///'))
			self.assertEqual([], t2)
	# @used-by :mod:`unittest`
	def test_08_codex_masks_fenced_and_inline_proposed_plan_and_numbers_after_dedup(self) -> None:
		from Df.Harness.Platform.Codex.TurnArtifactAdapter import TurnArtifactAdapter
		fenced_msg = 'Example:\n```xml\n<proposed_plan>\n# 1. Fake\n</proposed_plan>\n```\nInline `<proposed_plan>Fake2</proposed_plan>`.\n'
		self.assertEqual([], TurnArtifactAdapter.extract_turn_artifacts(fenced_msg, chat_body='Summary.'))
		dup_and_real = '<proposed_plan>\n# 1. Alpha\n\n```python\nx = 1\n```\n</proposed_plan>\n<proposed_plan>\n# 1. Alpha\n\n```python\nx = 1\n```\n</proposed_plan>\n<proposed_plan>\n# 1. Beta\n</proposed_plan>'
		arts = TurnArtifactAdapter.extract_turn_artifacts(dup_and_real, chat_body='Short summary.')
		self.assertEqual(['proposed_plan.md', 'proposed_plan_2.md'], [a['artifact_id'] for a in arts])
		self.assertIn('```python\nx = 1\n```', arts[0]['content'])
if '__main__' == __name__:
	unittest.main()
