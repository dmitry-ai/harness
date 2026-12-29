# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.AspectRegistry import AspectRegistry
from Df.Harness.Aspect.AspectSpec import AspectSpec
from Df.Harness.Aspect.Polarity import Polarity
from Df.Harness.Policy.PolicyPromptBuilder import PolicyPromptBuilder
import json
import re
import unittest
# 2026-12-29
# "Populate bilingual semantic descriptions for atomic AspectCatalog entries":
# https://github.com/dmitry-ai/harness/issues/1284
class T150(unittest.TestCase):
	# 2026-12-29
	# "Populate bilingual semantic descriptions for atomic AspectCatalog entries":
	# https://github.com/dmitry-ai/harness/issues/1284
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		specs = AspectCatalog.default_registry().waivable_specs()
		missing = [s.id for s in specs if not str(s.description or '').strip()]
		self.assertEqual([], missing)
		atomic = [s for s in specs if not s.id.startswith('gate.')]
		self.assertGreaterEqual(len(atomic), 53)
		non_bilingual = [s.id for s in atomic if (not re.search(r'[A-Za-z]', s.description)) or (not re.search(r'[А-Яа-яЁё]', s.description))]
		self.assertEqual([], non_bilingual)
	# 2026-12-29
	# "Populate bilingual semantic descriptions for atomic AspectCatalog entries":
	# https://github.com/dmitry-ai/harness/issues/1284
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		built = PolicyPromptBuilder.build(AspectCatalog.default_registry(), [{'native_step': 1, 'text': 'hello'}])
		payload = json.loads(built['prompt'].split('INPUT_JSON:\n', 1)[1])
		entries = payload['waivable_aspects']
		self.assertTrue(all((bool(str(e.get('description') or '').strip()) for e in entries)))
		keys = [(e['rule_ref'], e['id']) for e in entries]
		self.assertEqual(sorted(keys), keys)
	# 2026-12-29
	# "Populate bilingual semantic descriptions for atomic AspectCatalog entries":
	# https://github.com/dmitry-ai/harness/issues/1284
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		s1 = AspectSpec(id='z.second', rule_ref='VERIFY-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset(), allowed_surfaces=frozenset({'any'}), module_path='', class_name='', description='Verify second / Проверка 2')
		s2 = AspectSpec(id='b.beta', rule_ref='CODE-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset(), allowed_surfaces=frozenset({'any'}), module_path='', class_name='', description='Code beta / Код бета')
		s3 = AspectSpec(id='a.alpha', rule_ref='CODE-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset(), allowed_surfaces=frozenset({'any'}), module_path='', class_name='', description='Code alpha / Код альфа')
		r1, r2 = (AspectRegistry(), AspectRegistry())
		for s in (s1, s2, s3):
			r1.register(s)
		for s in (s3, s1, s2):
			r2.register(s)
		b1 = PolicyPromptBuilder.build(r1, [{'native_step': 1, 'text': 'x'}])
		b2 = PolicyPromptBuilder.build(r2, [{'native_step': 1, 'text': 'x'}])
		self.assertEqual(b1['package_sha256'], b2['package_sha256'])
		ids = [e['id'] for e in json.loads(b1['prompt'].split('INPUT_JSON:\n', 1)[1])['waivable_aspects']]
		self.assertEqual(['a.alpha', 'b.beta', 'z.second'], ids)
if '__main__' == __name__:
	unittest.main()