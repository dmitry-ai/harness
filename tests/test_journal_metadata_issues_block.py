# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Project turn-mutated GitHub issues into journal response metadata headers": https://github.com/dmitry-ai/harness/issues/516
from __future__ import annotations
from pathlib import Path
import hashlib
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
class JournalMetadataIssuesBlockTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_blocks_build_issues_groups_mutating_actions_excludes_fetch_and_isolates_foreign_turns(self) -> None:
		from Df.Harness.Meta.Blocks import Blocks
		cid, foreign_cid = ('11111111-2222-4333-8444-555555555555', '99999999-aaaa-4bbb-8ccc-dddddddddddd')
		u10, u11, u12, u13, u14, u99, u98 = (f'https://github.com/dmitry-ai/harness/issues/{n}' for n in (10, 11, 12, 13, 14, 99, 98))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td)
			turns_dir = root / '\ua616/data/turns'
			turns_dir.mkdir(parents=True)
			(turns_dir / 'other.json').write_text(json.dumps({'status': 'open', 'conversation_id': foreign_cid}), encoding='utf-8')
			state_p = turns_dir / 'active.json'
			state_p.write_text(json.dumps({'conversation_id': cid, 'platform': 'antigravity', 'status': 'open', 'github_issues': {u12: {'url': u12, 'repo': 'dmitry-ai/harness', 'number': 12, 'state': 'open', 'last_action': 'comment', 'actions': ['comment'], 'recorded_conversation_id': cid}, u14: {'url': u14, 'repo': 'dmitry-ai/harness', 'number': 14, 'state': 'open', 'last_action': 'fetch', 'actions': ['fetch'], 'recorded_conversation_id': cid}, u99: {'url': u99, 'repo': 'dmitry-ai/harness', 'number': 99, 'state': 'open', 'last_action': 'create', 'actions': ['create'], 'recorded_conversation_id': foreign_cid}, u98: {'url': u98, 'repo': 'dmitry-ai/harness', 'number': 98, 'state': 'open', 'last_action': 'create', 'actions': ['create']}}}), encoding='utf-8')
			turn = {'issue_actions': [{'action': 'create', 'url': u11, 'repo': 'dmitry-ai/harness', 'number': 11, 'state': 'open'}, {'action': 'create', 'url': u10, 'repo': 'dmitry-ai/harness', 'number': 10, 'state': 'open'}, {'action': 'close', 'url': u10, 'repo': 'dmitry-ai/harness', 'number': 10, 'state': 'closed'}, {'action': 'edit', 'url': u13, 'repo': 'dmitry-ai/harness', 'number': 13, 'state': 'open'}]}
			built = Blocks.build_issues(turn, state_p, root=root)
			self.assertEqual({'Created': [u10, u11], 'Edited': [u13], 'Commented': [u12], 'Closed': [u10]}, built)
			self.assertIsNone(Blocks.build_issues({'issue_actions': [{'action': 'fetch', 'url': u14, 'repo': 'dmitry-ai/harness', 'number': 14, 'state': 'open'}]}, None))
			self.assertIsNone(Blocks.build_issues({}, root / 'missing.json'))
	# @used-by :mod:`unittest`
	def test_builders_build_journal_emits_optional_issues_block_and_preserves_body_sha256(self) -> None:
		from Df.Harness.Meta.Builders import Builders
		from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
		from Df.Harness.lib.completion_record import dfh_record
		from agent_tools.meta import headers as meta_headers
		self.assertIn('Issues', HeaderRenderer.HARNESS_TOP_KEYS)
		self.assertIn('Issues', meta_headers._HARNESS_TOP_KEYS)
		cid = '22222222-3333-4444-8555-666666666666'
		u419 = 'https://github.com/dmitry-ai/harness/issues/419'
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			jdir = root / '\ua66e'
			turns_dir = root / '\ua616/data/turns'
			turns_dir.mkdir(parents=True)
			(root / '\ua616/paths.json').write_text('{"version": 1}\n', encoding='utf-8')
			state_p = turns_dir / 'tk-516.json'
			state_p.write_text(json.dumps({'conversation_id': cid, 'platform': 'antigravity', 'status': 'open', 'github_issues': {u419: {'url': u419, 'repo': 'dmitry-ai/harness', 'number': 419, 'state': 'open', 'last_action': 'create', 'actions': ['create'], 'recorded_conversation_id': cid}}}), encoding='utf-8')
			native = {'platform': 'antigravity', 'native_backend': str(root / 'ag'), 'conversation_id': cid, 'source_file': str(root / 'tx.jsonl'), 'turns': [{'turn_id': 't1'}]}
			turn = {'turn_id': 't1', 'turn_index': 1, 'start_step': 0, 'final_step': 5, 'requests': [{'id': 'r1', 'text': 'Audit step 295.'}], 'issue_actions': []}
			meta = Builders.build_journal(root, native, turn, journal_dir=jdir, steps=[1], turn_key='tk-516', turn_state_path=state_p, conversation_steps=[1], request_at='2026-12-02T01:00:00Z', response_at='2026-12-02T01:01:00Z')
			self.assertEqual({'Created': [u419]}, meta.get('Issues'))
			self.assertTrue(HeaderRenderer.is_harness_metadata_obj(meta))
			meta_empty = Builders.build_journal(root, native, turn, journal_dir=jdir, steps=[1], turn_key='tk-empty', turn_state_path=turns_dir / 'missing.json', conversation_steps=[1], request_at='2026-12-02T01:00:00Z', response_at='2026-12-02T01:01:00Z')
			self.assertNotIn('Issues', meta_empty)
			clean_body = f'Completed audit and created {u419}.  \n'
			expected_body_sha = hashlib.sha256(clean_body.encode('utf-8')).hexdigest()
			prep = HeaderRenderer.prepend(clean_body, meta)
			parsed_hdr, stripped = HeaderRenderer.extract_leading(prep)
			self.assertEqual(meta['Issues'], (parsed_hdr or {}).get('Issues'))
			self.assertEqual(clean_body, stripped)
			self.assertEqual(expected_body_sha, hashlib.sha256(HeaderRenderer.strip_leading(prep).encode('utf-8')).hexdigest())
			turn_rec = {**turn, 'issue_actions': [{'action': 'create', 'url': u419, 'repo': 'dmitry-ai/harness', 'number': 419, 'state': 'open'}]}
			receipt, _ = dfh_record(root, native, turn_rec, clean_body, jdir, ops={'lang_issues': lambda _reqs, _resp: []})
			self.assertEqual(expected_body_sha, receipt['body_sha256'])
			disk_hdr, disk_body = HeaderRenderer.extract_leading(Path(receipt['response_file']).read_text(encoding='utf-8'))
			self.assertEqual({'Created': [u419]}, (disk_hdr or {}).get('Issues'))
			self.assertEqual(clean_body, disk_body)
if '__main__' == __name__:
	unittest.main()
