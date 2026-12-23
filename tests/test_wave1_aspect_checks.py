# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Implement Wave 1 DOC-4/LINK-6/VERIFY-1 atomic checks and AspectCatalog":
# https://github.com/dmitry-ai/harness/issues/854
from __future__ import annotations
from pathlib import Path
from typing import Any
from unittest.mock import patch
import json
import re
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :mod:`unittest`
class Wave1AspectChecksTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_aspect_catalog_registers_wave1_specs_with_zero_check_imports(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.Polarity import Polarity
		for mod in list(sys.modules):
			if mod.startswith('Df.Harness.Aspect.Checks.Doc4') or mod.startswith('Df.Harness.Aspect.Checks.Link6') or mod.startswith('Df.Harness.Aspect.Checks.Verify1'):
				sys.modules.pop(mod, None)
		reg = AspectCatalog.build_registry()
		for mod in ('Df.Harness.Aspect.Checks.Doc4MarkdownTableCheck', 'Df.Harness.Aspect.Checks.Doc4SingleSentenceCheck', 'Df.Harness.Aspect.Checks.Doc4HardBreakCheck', 'Df.Harness.Aspect.Checks.Link6RepoBlobCheck', 'Df.Harness.Aspect.Checks.Verify1LocalNumbersCheck'):
			self.assertNotIn(mod, sys.modules)
		self.assertEqual(Polarity.HARD_INVARIANT, reg.get('file3.turn_state_perimeter').polarity)
		self.assertNotIn('file3.turn_state_perimeter', reg.waivable_ids())
		tbl = reg.get('doc4.markdown_table')
		# 2026-12-23 "Unify composite answer envelopes and completion checks on GateEngine": https://github.com/dmitry-ai/harness/issues/860
		self.assertEqual(frozenset({'chat_reply', 'markdown_file', 'plan_artifact'}), tbl.allowed_surfaces)
		self.assertEqual('conversation', tbl.default_lifetime)
		self.assertTrue(tbl.ratchet_legacy)
		for aid in ('doc4.markdown_table', 'doc4.single_sentence', 'doc4.hard_break', 'link6.repo_blob', 'verify1.local_numbers'):
			self.assertIn(aid, reg.waivable_ids())
		self.assertIs(AspectCatalog.default_registry(), AspectCatalog.default_registry())
	# @used-by :mod:`unittest`
	def test_02_doc4_atomic_checks_evaluate_ratchet_and_respect_surface_waivers(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.Checks.Doc4HardBreakCheck import Doc4HardBreakCheck
		from Df.Harness.Aspect.Checks.Doc4MarkdownTableCheck import Doc4MarkdownTableCheck
		from Df.Harness.Aspect.Checks.Doc4SingleSentenceCheck import Doc4SingleSentenceCheck
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
		reg = AspectCatalog.build_registry()
		eng = GateEngine(reg)
		tbl_text = 'Header.  \n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n'
		tgt_chat, ctx_chat = StageAdapter.for_answer_prepare(tbl_text, surface='chat_reply')
		dec_def = eng.evaluate(Stage.ANSWER_PREPARE, tgt_chat, ctx_chat)
		self.assertEqual('deny', dec_def['decision'])
		self.assertEqual(['doc4.markdown_table'], [v.aspect_id for v in dec_def['violations']])
		self.assertEqual(1, len(Doc4MarkdownTableCheck().evaluate(ctx_chat)))
		pol_chat = TurnAspectPolicy.from_dict({'effective': {'grants': {'doc4.markdown_table': ['chat_reply']}}, 'policy_sha256': 's1'})
		dec_ok = eng.evaluate(Stage.ANSWER_PREPARE, tgt_chat, ctx_chat, policy=pol_chat)
		self.assertEqual('allow', dec_ok['decision'])
		multi_and_break = 'First sentence here. Second sentence here.\nNext line without break.\n'
		tgt_m, ctx_m = StageAdapter.for_answer_prepare(multi_and_break, surface='chat_reply', policy=pol_chat)
		dec_m = eng.evaluate(Stage.ANSWER_PREPARE, tgt_m, ctx_m)
		self.assertEqual({'doc4.hard_break', 'doc4.single_sentence'}, {v.aspect_id for v in dec_m['violations']})
		self.assertEqual(1, len(Doc4SingleSentenceCheck().evaluate(ctx_m)))
		self.assertEqual(1, len(Doc4HardBreakCheck().evaluate(ctx_m)))
		base_tbl = '| A | B |\n| --- | --- |\n| 1 | 2 |\n'
		edited_tbl = 'Intro line.  \n\n' + base_tbl
		tgt_md, ctx_md = StageAdapter.for_pre_tool({'toolCall': {'args': {'Content': edited_tbl, 'Path': 'C:/proj/docs/report.md'}, 'name': 'write_file'}}, baseline_text=base_tbl)
		dec_ratchet = eng.evaluate(Stage.PRE_TOOL, tgt_md, ctx_md)
		self.assertEqual('allow', dec_ratchet['decision'])
		fenced = '```md\n| A | B |\n| --- | --- |\n| 1 | 2 |\n```\n'
		tgt_f, ctx_f = StageAdapter.for_answer_prepare(fenced, surface='chat_reply')
		self.assertEqual('allow', eng.evaluate(Stage.ANSWER_PREPARE, tgt_f, ctx_f)['decision'])
		pol_any = TurnAspectPolicy.from_dict({'effective': {'grants': {'doc4.markdown_table': ['any'], 'doc4.markdown_table.rule_file': ['any']}}, 'policy_sha256': 's-any'})
		tgt_rule, ctx_rule = StageAdapter.for_pre_tool({'toolCall': {'args': {'Content': tbl_text, 'Path': 'C:/proj/rules/04-test.md'}, 'name': 'write_file'}}, policy=pol_any)
		dec_rule = eng.evaluate(Stage.PRE_TOOL, tgt_rule, ctx_rule)
		self.assertEqual('deny', dec_rule['decision'])
		self.assertEqual(['doc4.markdown_table.rule_file'], [v.aspect_id for v in dec_rule['violations']])
	# @used-by :mod:`unittest`
	def test_03_link6_and_verify1_atomic_checks_honor_surface_and_scratch_exclusions(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.Checks.Link6RepoBlobCheck import Link6RepoBlobCheck
		from Df.Harness.Aspect.Checks.Verify1LocalNumbersCheck import Verify1LocalNumbersCheck
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
		reg = AspectCatalog.build_registry()
		eng = GateEngine(reg)
		bad_link = f'See [readme](file:///{WT_ROOT.as_posix()}/README.md).  \n'
		tgt_c, ctx_c = StageAdapter.for_answer_prepare(bad_link, surface='chat_reply', extra={'project_root': WT_ROOT})
		dec_c = eng.evaluate(Stage.ANSWER_PREPARE, tgt_c, ctx_c)
		self.assertIn('link6.repo_blob', {v.aspect_id for v in dec_c['violations']})
		self.assertTrue(bool(Link6RepoBlobCheck().evaluate(ctx_c)))
		pol_l6 = TurnAspectPolicy.from_dict({'effective': {'grants': {'link6.repo_blob': ['chat_reply']}}, 'policy_sha256': 's2'})
		self.assertNotIn('link6.repo_blob', {v.aspect_id for v in eng.evaluate(Stage.ANSWER_PREPARE, tgt_c, ctx_c, policy=pol_l6)['violations']})
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '\ua616/data/scratch').mkdir(parents=True)
			(root / 'docs').mkdir(parents=True)
			(root / 'docs/source.md').write_text('Total revenue was 12345 USD.\n', encoding='utf-8')
			scr = root / '\ua616/data/scratch/draft.md'
			ungrounded = 'Total revenue reached 987654 USD in Q4.  \n'
			tgt_s, ctx_s = StageAdapter.for_pre_tool({'toolCall': {'args': {'Content': ungrounded, 'Path': str(scr)}, 'name': 'write_file'}})
			self.assertEqual('allow', eng.evaluate(Stage.PRE_TOOL, tgt_s, ctx_s)['decision'])
			doc = root / 'docs/notes.md'
			tgt_d, ctx_d = StageAdapter.for_pre_tool({'toolCall': {'args': {'Content': ungrounded, 'Path': str(doc)}, 'name': 'write_file'}})
			dec_d = eng.evaluate(Stage.PRE_TOOL, tgt_d, ctx_d)
			self.assertIn('verify1.local_numbers', {v.aspect_id for v in dec_d['violations']})
			self.assertTrue(bool(Verify1LocalNumbersCheck().evaluate(ctx_d)))
			pol_v1 = TurnAspectPolicy.from_dict({'effective': {'grants': {'verify1.local_numbers': ['markdown_file']}}, 'policy_sha256': 's3'})
			self.assertEqual('allow', eng.evaluate(Stage.PRE_TOOL, tgt_d, ctx_d, policy=pol_v1)['decision'])
	# @used-by :mod:`unittest`
	def test_04_stage_adapter_rule_file_surface_allows_aspect_and_compiler_default_catalog(self) -> None:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
		from Df.Harness.Policy.TurnPolicyRepository import TurnPolicyRepository
		for path_str, expected in (
			('C:/proj/rules/04-statement-structure.md', 'rule_file'),
			('C:/proj/skills/df-analysis/SKILL.md', 'rule_file'),
			('C:/proj/references/turn-completion.md', 'rule_file'),
			('C:/proj/platforms/antigravity.md', 'rule_file'),
			('C:/proj/\ua616/KB/note.md', 'rule_file'),
			('C:/proj/\ua616/data/scratch/answer-abc.md', 'chat_reply'),
			('C:/proj/docs/guide.md', 'markdown_file'),
		):
			tgt, _ = StageAdapter.for_pre_tool({'toolCall': {'args': {'Content': 'ok', 'Path': path_str}, 'name': 'write_file'}})
			self.assertEqual(expected, tgt.surface, path_str)
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			turns = root / '\ua616/data/turns'
			turns.mkdir(parents=True)
			cid = '11111111-1111-1111-1111-111111111111'
			(turns / 'tk-w1.json').write_text(json.dumps({'conversation_id': cid, 'key': 'tk-w1', 'status': 'open'}), encoding='utf-8')
			ActiveTurnPointer.write(turns, cid, {'canon_root': str(root), 'conversation_id': cid, 'native_start_step': 0, 'role': 'primary', 'turn_key': 'tk-w1', 'turns_dir': str(turns)})
			pol_doc = {'effective': {'grants': {'doc4.markdown_table': ['chat_reply', 'markdown_file']}}, 'policy_sha256': 'sha-w1', 'schema_version': 1}
			TurnPolicyRepository.write_policy(turns, 'tk-w1', pol_doc, conversation_id=cid)
			self.assertTrue(StageAdapter.allows_aspect_for_turn('doc4.markdown_table', 'chat_reply', root=root, conversation_id=cid, turn_key='tk-w1'))
			with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value={'session_id': cid, 'turn_key': 'tk-w1', 'turns_dir': turns}):
				self.assertTrue(StageAdapter.allows_aspect_for_turn('doc4.markdown_table', 'chat_reply', payload={'cwd': str(root), 'trajectory_id': cid}))
			self.assertTrue(StageAdapter.allows_aspect_for_turn('doc4.markdown_table', 'markdown_file', turn_state={'aspect_policy': pol_doc}))
			self.assertFalse(StageAdapter.allows_aspect_for_turn('doc4.markdown_table', 'rule_file', turns_dir=turns, conversation_id=cid, turn_key='tk-w1'))
			self.assertFalse(StageAdapter.allows_aspect_for_turn('doc4.markdown_table', 'chat_reply'))
			prompts: list[str] = []
			class _Capture:
				# @used-by :meth:`Wave1AspectChecksTests.test_04_stage_adapter_rule_file_surface_allows_aspect_and_compiler_default_catalog()`
				def extract(self, prompt: str, *, timeout: float=2.0) -> dict[str, Any]:
					prompts.append(prompt)
					m = re.search(r'^package_sha256:\s*([0-9a-f]{64})$', prompt, re.M)
					return {'latency_ms': 1, 'model': 'm', 'platform': 'antigravity', 'raw_text': json.dumps({'deltas': [], 'package_sha256': m.group(1), 'presets': [], 'schema_version': 1})}
			(turns / 'tk-def.json').write_text(json.dumps({'conversation_id': 'cid-def', 'key': 'tk-def', 'status': 'open'}), encoding='utf-8')
			PolicyCompilerService.compile_turn_policy(turns, 'tk-def', conversation_id='cid-def', platform='antigravity', requests=[{'native_step': 0, 'text': 'hi'}], extractor=_Capture())
			self.assertIn('doc4.markdown_table', prompts[0])
			(turns / 'tk-nobe.json').write_text(json.dumps({'conversation_id': 'cid-nobe', 'key': 'tk-nobe', 'status': 'open'}), encoding='utf-8')
			p_nobe = PolicyCompilerService.compile_turn_policy(turns, 'tk-nobe', conversation_id='cid-nobe', platform='antigravity', requests=[{'native_step': 0, 'text': 'hi'}])
			self.assertTrue(p_nobe['pending_retry'])
			self.assertIn('backend or instance', p_nobe.get('last_error', ''))
	# @used-by :mod:`unittest`
	def test_05_hot_hook_transitive_budgets_remain_clean(self) -> None:
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		rels = [
			'scripts/Df/Harness/Aspect/AspectCatalog.py',
			'scripts/Df/Harness/Aspect/Checks/Doc4HardBreakCheck.py',
			'scripts/Df/Harness/Aspect/Checks/Doc4MarkdownTableCheck.py',
			'scripts/Df/Harness/Aspect/Checks/Doc4SingleSentenceCheck.py',
			'scripts/Df/Harness/Aspect/Checks/Link6RepoBlobCheck.py',
			'scripts/Df/Harness/Aspect/Checks/Verify1LocalNumbersCheck.py',
			'scripts/Df/Harness/Aspect/StageAdapter.py',
			'scripts/Df/Harness/Policy/PolicyCompilerService.py',
		]
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, rels))
	# @used-by :mod:`unittest`
	def test_06_r1_fixes_tool_selector_relative_rule_file_ratchet_multiplicity_and_project_root(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		reg = AspectCatalog.build_registry()
		eng = GateEngine(reg)
		for rel_p in ('rules/04-statement-structure.md', 'skills/df-analysis/SKILL.md', 'references/turn-completion.md', 'platforms/antigravity.md', '\ua616/KB/note.md'):
			tgt_st, _ = StageAdapter.for_git_staged(rel_p, 'ok')
			self.assertEqual('rule_file', tgt_st.surface, rel_p)
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj_a, proj_b = (base / 'proj_a', base / 'proj_b')
			(proj_a / '\ua616').mkdir(parents=True)
			(proj_b / '\ua616').mkdir(parents=True)
			(proj_b / 'docs').mkdir(parents=True)
			(proj_b / 'docs/source.md').write_text('Revenue was 12345 USD.\n', encoding='utf-8')
			dup_doc = 'Total revenue was 987654 USD.  \nTotal revenue was 987654 USD.  \n'
			doc_p = proj_b / 'docs/notes.md'
			doc_p.write_text(dup_doc, encoding='utf-8')
			tgt_read, ctx_read = StageAdapter.for_pre_tool({'cwd': str(proj_a), 'toolCall': {'args': {'Path': str(doc_p)}, 'name': 'read_file'}})
			self.assertEqual('allow', eng.evaluate(Stage.PRE_TOOL, tgt_read, ctx_read)['decision'])
			tgt_same, ctx_same = StageAdapter.for_pre_tool({'cwd': str(proj_a), 'toolCall': {'args': {'Content': dup_doc, 'Path': str(doc_p)}, 'name': 'write_file'}}, baseline_text=dup_doc)
			self.assertEqual('allow', eng.evaluate(Stage.PRE_TOOL, tgt_same, ctx_same)['decision'])
			tgt_new, ctx_new = StageAdapter.for_pre_tool({'cwd': str(proj_a), 'toolCall': {'args': {'Content': dup_doc, 'Path': str(doc_p)}, 'name': 'write_file'}}, baseline_text='')
			self.assertIn('verify1.local_numbers', {v.aspect_id for v in eng.evaluate(Stage.PRE_TOOL, tgt_new, ctx_new)['violations']})
if '__main__' == __name__:
	unittest.main()
