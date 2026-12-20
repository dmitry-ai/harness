# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-20 "Implement composite deliverable envelope codec and journal artifact header metadata": https://github.com/dmitry-ai/harness/issues/788
from __future__ import annotations
from pathlib import Path
import sys
import tempfile
import unittest
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
class DeliverableEnvelopeCodecTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_arabic_topology_shifts_headings_and_rewrites_root_and_sub_anchors(self) -> None:
		from Df.Harness.Artifact.DeliverableEnvelopeCodec import DeliverableEnvelopeCodec
		from Df.Harness.Artifact.TurnArtifactDescriptor import TurnArtifactDescriptor
		from Df.Harness.Grounding.HeadingNumberingEvaluator import HeadingNumberingEvaluator
		from Df.Harness.Research.MarkdownHeadingParser import MarkdownHeadingParser
		src_uri = 'file:///C:/Users/dfedi/.gemini/antigravity/brain/76d18c47-51d1-4f0b-8ccf-7b72f760814c/implementation_plan.md'
		chat = f'# 1. План реализации подготовлен\n\nПодробности в [implementation_plan.md]({src_uri}).  \nСм. также [архитектуру]({src_uri}#2-архитектура).\n\n# 2. Критические находки\n\nТекст.\n\n# 3. Решения для согласования\n\nТекст.'
		plan = '# 1. Цель\n\nОписание.\n\n```markdown\n# Not a heading\n## Still fenced\n```\n\n# 2. Архитектура\n\n## 2.1. Модули\n\nДетали [цели](#1-цель).\n\n~~~md\n# Tilde fenced\n~~~\n\n# 3. Проверка\n\nТесты.'
		desc = TurnArtifactDescriptor(artifact_id='implementation_plan.md', content=plan, source_path='C:/Users/dfedi/.gemini/antigravity/brain/76d18c47-51d1-4f0b-8ccf-7b72f760814c/implementation_plan.md', source_uri=src_uri, title='Implementation Plan')
		comp = DeliverableEnvelopeCodec.build(chat, [desc])['composite_text']
		for expected in ('# 4. Implementation Plan', '## 4.1. Цель', '## 4.2. Архитектура', '### 4.2.1. Модули', '## 4.3. Проверка', '# Not a heading', '# Tilde fenced', '[implementation_plan.md](#4-implementation-plan)', '[архитектуру](#42-архитектура)', '[цели](#41-цель)'):
			self.assertIn(expected, comp)
		self.assertNotIn(src_uri, DeliverableEnvelopeCodec.strip_markers_only(comp))
		self.assertTrue(HeadingNumberingEvaluator(comp).evaluate()['verified'])
		anchors = MarkdownHeadingParser(comp).parse()[1]
		self.assertTrue({'4-implementation-plan', '42-архитектура', '41-цель'}.issubset(anchors))
		self.assertEqual(chat, DeliverableEnvelopeCodec.extract_comparable_chat_body(comp))
	# @used-by :mod:`unittest`
	def test_02_roman_part_and_zero_heading_topologies_preserve_numbering(self) -> None:
		from Df.Harness.Artifact.DeliverableEnvelopeCodec import DeliverableEnvelopeCodec
		from Df.Harness.Artifact.TurnArtifactDescriptor import TurnArtifactDescriptor
		from Df.Harness.Grounding.HeadingNumberingEvaluator import HeadingNumberingEvaluator
		roman_chat = '# 𝙸. Что сделано\n\nСделано.\n\n# 𝙸𝙸. Новые проблемы\n\nСм. [план](file:///C:/b/implementation_plan.md).'
		desc = TurnArtifactDescriptor(artifact_id='implementation_plan.md', content='# 1. Раздел\n\n## 1.1. Подраздел\n\nТекст.', source_path='C:/b/implementation_plan.md', source_uri='file:///C:/b/implementation_plan.md', title='Implementation Plan')
		comp_r = DeliverableEnvelopeCodec.build(roman_chat, [desc])['composite_text']
		for expected in ('# 𝙸𝙸𝙸. Implementation Plan', '## 1. Раздел', '### 1.1. Подраздел'):
			self.assertIn(expected, comp_r)
		self.assertTrue(HeadingNumberingEvaluator(comp_r).evaluate()['verified'])
		self.assertEqual(roman_chat, DeliverableEnvelopeCodec.extract_comparable_chat_body(comp_r))
		plain_chat = 'План и обзор готовы: [plan](file:///C:/b/implementation_plan.md) и [walkthrough](file:///C:/b/walkthrough.md).\n'
		desc2 = TurnArtifactDescriptor(artifact_id='walkthrough.md', content='# Обзор\n\n###### Глубокий\n\nТекст.', source_path='C:/b/walkthrough.md', source_uri='file:///C:/b/walkthrough.md', title='Walkthrough')
		comp_z = DeliverableEnvelopeCodec.build(plain_chat, [desc, desc2])['composite_text']
		for expected in ('# 1. Implementation Plan', '# 2. Walkthrough', '[plan](#1-implementation-plan)', '[walkthrough](#2-walkthrough)'):
			self.assertIn(expected, comp_z)
		self.assertTrue(HeadingNumberingEvaluator(comp_z).evaluate()['verified'])
		self.assertEqual(plain_chat, DeliverableEnvelopeCodec.extract_comparable_chat_body(comp_z))
	# @used-by :mod:`unittest`
	def test_03_inline_dedup_header_artifacts_block_and_stdlib_ops_isolation(self) -> None:
		from Df.Harness.Artifact.DeliverableEnvelopeCodec import DeliverableEnvelopeCodec
		from Df.Harness.Artifact.TurnArtifactDescriptor import TurnArtifactDescriptor
		from Df.Harness.Meta.Blocks import Blocks
		from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
		from Df.Harness.lib import artifact_envelope_ops
		inline_desc = TurnArtifactDescriptor(already_inline=True, artifact_id='proposed_plan', content='# 1. Plan', source_path='', source_uri='', title='Implementation Plan')
		built_inline = DeliverableEnvelopeCodec.build('# 1. Reply\n\nBody.', [inline_desc])
		self.assertEqual(0, built_inline['embedded_count'])
		self.assertEqual('# 1. Reply\n\nBody.', built_inline['composite_text'])
		self.assertFalse(artifact_envelope_ops.dfh_has_artifact_envelope(built_inline['composite_text']))
		src_uri = 'file:///C:/b/implementation_plan.md'
		desc = TurnArtifactDescriptor(artifact_id='implementation_plan.md', content='# 1. Step\n\nDone.', source_path='C:/b/implementation_plan.md', source_uri=src_uri, title='Implementation Plan')
		self.assertEqual(desc.artifact_id, TurnArtifactDescriptor.from_dict(desc.to_dict()).artifact_id)
		built = DeliverableEnvelopeCodec.build(f'See [plan]({src_uri}).', [desc], backfilled=True)
		self.assertTrue(DeliverableEnvelopeCodec.has_envelope(built['composite_text']))
		self.assertEqual(1, len(DeliverableEnvelopeCodec.parse_descriptors(built['composite_text'])))
		art_block = Blocks.build_artifacts({'embedded_artifacts': built['artifacts_meta']})
		self.assertIsNotNone(art_block)
		self.assertTrue(art_block[0]['Backfilled'])
		self.assertEqual('#1-implementation-plan', art_block[0]['Anchor'])
		hdr = {'Time': {'Response': '2026-12-20 18:00:00 UTC+3'}, 'Project': {'Name': 'P', 'Path': 'C:/p'}, 'Artifacts': art_block}
		self.assertTrue(HeaderRenderer.is_harness_metadata_obj(hdr))
		parsed_hdr, stripped = HeaderRenderer.extract_leading(HeaderRenderer.prepend(built['composite_text'], hdr))
		self.assertEqual(art_block, parsed_hdr['Artifacts'])
		self.assertEqual(f'See [plan]({src_uri}).', artifact_envelope_ops.dfh_extract_comparable_chat_body(stripped, header_artifacts=parsed_hdr['Artifacts']))
	# @used-by :mod:`unittest`
	def test_04_builders_build_journal_emits_artifacts_block_only_when_present(self) -> None:
		from Df.Harness.Meta.Builders import Builders
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp)
			jdir = root / '\ua66e'
			jdir.mkdir(parents=True, exist_ok=True)
			native = {'conversation_id': '11111111-2222-3333-4444-555555555555', 'platform': 'antigravity', 'source_file': str(root / 't.jsonl')}
			turn = {'requests': [{'id': 'r1', 'text': 'hi'}], 'start_step': 1, 'turn_id': 't1'}
			meta_plain = Builders.build_journal(root, native, turn, journal_dir=jdir, steps=[1], turn_key='tk1', conversation_steps=[1])
			self.assertNotIn('Artifacts', meta_plain)
			art_items = [{'anchor': '#1-implementation-plan', 'artifact_id': 'implementation_plan.md', 'backfilled': False, 'rewritten_uris': [{'anchor': '#1-implementation-plan', 'source_raw': '(file:///C:/b/implementation_plan.md)', 'source_uri': 'file:///C:/b/implementation_plan.md', 'target_raw': '(#1-implementation-plan)'}], 'sha256': 'a' * 64, 'source_uri': 'file:///C:/b/implementation_plan.md', 'title': 'Implementation Plan'}]
			meta_art = Builders.build_journal(root, native, turn, artifacts=art_items, journal_dir=jdir, steps=[1], turn_key='tk1', conversation_steps=[1])
			self.assertIn('Artifacts', meta_art)
			self.assertEqual('implementation_plan.md', meta_art['Artifacts'][0]['ID'])
			self.assertEqual('#1-implementation-plan', meta_art['Artifacts'][0]['Anchor'])
	# @used-by :mod:`unittest`
	def test_05_fenced_markers_and_prose_marker_mentions_preserve_roundtrip(self) -> None:
		from Df.Harness.Artifact.DeliverableEnvelopeCodec import DeliverableEnvelopeCodec
		from Df.Harness.Artifact.TurnArtifactDescriptor import TurnArtifactDescriptor
		from Df.Harness.lib import artifact_envelope_ops
		prose = 'Mention `<!-- df-artifact:begin {"a":1} -->` and `<!-- df-artifact:end -->`.\r\n'
		self.assertFalse(artifact_envelope_ops.dfh_has_artifact_envelope(prose))
		self.assertEqual(prose, artifact_envelope_ops.dfh_strip_artifact_blocks(prose))
		self.assertEqual(prose, artifact_envelope_ops.dfh_extract_comparable_chat_body(prose))
		src = 'file:///C:/b/implementation_plan.md'
		chat = f'# 1. Summary\n\nSee [plan]({src}).\n'
		plan = '# 1. Format\n\n```markdown\n<!-- df-artifact:begin {"id":"x"} -->\nBody\n<!-- df-artifact:end -->\n```\n\n# 2. Tail\n\nAfter fence.'
		desc = TurnArtifactDescriptor('implementation_plan.md', plan, source_path='C:/b/implementation_plan.md', source_uri=src)
		comp = DeliverableEnvelopeCodec.build(chat, [desc])['composite_text']
		self.assertEqual(1, len(DeliverableEnvelopeCodec.parse_descriptors(comp)))
		self.assertEqual(chat, DeliverableEnvelopeCodec.extract_comparable_chat_body(comp))
	# @used-by :mod:`unittest`
	def test_06_span_safe_crlf_inline_code_frontmatter_and_explicit_heading_ids(self) -> None:
		from Df.Harness.Artifact.DeliverableEnvelopeCodec import DeliverableEnvelopeCodec
		from Df.Harness.Artifact.TurnArtifactDescriptor import TurnArtifactDescriptor
		from Df.Harness.Research.MarkdownHeadingParser import MarkdownHeadingParser
		src = 'file:///C:/b/implementation_plan.md'
		chat = (
			f'# 1. Done\r\n\r\n'
			f'Link [implementation_plan.md]({src}) and bare {src} and [miss]({src}#nope).\r\n'
			f'Sub [s]({src}#1-scope) and [c]({src}#custom-scope).\r\n'
			f'Code `[implementation_plan.md]({src})` and `{src}`.\r\n\r\n'
			f'```md\r\n[keep](#2-implementation-plan)\r\n```\r\n'
		)
		plan = '---\ntitle: Plan\n# yaml comment\n---\n# 1. _Scope_ {#custom-scope}\n\nLink [s](#1-scope) and `(#1-scope)`.\n'
		desc = TurnArtifactDescriptor('implementation_plan.md', plan, source_path='C:/b/implementation_plan.md', source_uri=src)
		built = DeliverableEnvelopeCodec.build(chat, [desc])
		comp = built['composite_text']
		self.assertIn('# yaml comment', comp)
		self.assertIn('## 2.1. _Scope_ {#custom-scope}', comp)
		self.assertIn(f'Code `[implementation_plan.md]({src})` and `{src}`.', comp)
		self.assertIn('Link [s](#21-scope) and `(#1-scope)`.', comp)
		self.assertIn('Sub [s](#21-scope) and [c](#custom-scope).', comp)
		anchors = MarkdownHeadingParser(comp).parse()[1]
		self.assertTrue({'2-implementation-plan', '21-scope', 'custom-scope'}.issubset(anchors))
		self.assertEqual(chat, DeliverableEnvelopeCodec.extract_comparable_chat_body(comp))
	# @used-by :mod:`unittest`
	def test_07_multiline_yaml_frontmatter_and_commonmark_backtick_spans(self) -> None:
		from Df.Harness.Artifact.DeliverableEnvelopeCodec import DeliverableEnvelopeCodec
		from Df.Harness.Artifact.TurnArtifactDescriptor import TurnArtifactDescriptor
		from Df.Harness.Grounding.HeadingNumberingEvaluator import HeadingNumberingEvaluator
		from Df.Harness.Research.MarkdownHeadingParser import MarkdownHeadingParser
		src = 'file:///C:/b/implementation_plan.md'
		chat = f'# 1. Done\n\nCode ``a ``` b`` then [p]({src}) and `{src}`.\n'
		plan = '---\ntitle: Plan\nowner: core\n# yaml comment\nstatus: draft\n---\n# 1. Scope\n\nBody.\n'
		desc = TurnArtifactDescriptor('implementation_plan.md', plan, source_path='C:/b/implementation_plan.md', source_uri=src)
		comp = DeliverableEnvelopeCodec.build(chat, [desc])['composite_text']
		self.assertIn('```yaml\ntitle: Plan\nowner: core\n# yaml comment\nstatus: draft\n```', comp)
		self.assertIn(f'Code ``a ``` b`` then [p](#2-implementation-plan) and `{src}`.', comp)
		self.assertTrue(HeadingNumberingEvaluator(comp).evaluate()['verified'])
		anchors = MarkdownHeadingParser(comp).parse()[1]
		self.assertNotIn('yaml-comment', anchors)
		self.assertNotIn('title-plan', anchors)
		self.assertEqual(chat, DeliverableEnvelopeCodec.extract_comparable_chat_body(comp))
	# @used-by :mod:`unittest`
	def test_08_unmatched_multi_backtick_run_follows_commonmark_6_1(self) -> None:
		from Df.Harness.Artifact.DeliverableEnvelopeCodec import DeliverableEnvelopeCodec
		from Df.Harness.Artifact.TurnArtifactDescriptor import TurnArtifactDescriptor
		src = 'file:///C:/b/implementation_plan.md'
		chat = f'# 1. Done\n\nSee ``note [plan]({src}) and `[keep]({src})`.\n'
		desc = TurnArtifactDescriptor('implementation_plan.md', '# 1. Scope\n\nBody.\n', source_path='C:/b/implementation_plan.md', source_uri=src)
		comp = DeliverableEnvelopeCodec.build(chat, [desc])['composite_text']
		self.assertIn(f'See ``note [plan](#2-implementation-plan) and `[keep]({src})`.', comp)
		self.assertEqual(chat, DeliverableEnvelopeCodec.extract_comparable_chat_body(comp))
if '__main__' == __name__:
	unittest.main()
