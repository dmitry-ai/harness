# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.lib import cli_registry_defs
from Df.Harness.lib.native_ag_plan import dfh_skills
import unittest
# 2026-12-27 "Document /df--Ꙩ skill and wire platform adapters": https://github.com/dmitry-ai/harness/issues/1029
# 2026-12-29
# "Remove live-prose and live-config mirror tests from Harness test suite":
# https://github.com/dmitry-ai/harness/issues/1236
class T61(unittest.TestCase):
	_DOCS = ('skills/df--\ua668/SKILL.md', 'skills/df--\ua668/references/layout-v2.md', 'skills/df--\ua668/references/intellij-idea.md', 'skills/df--\ua668/references/profile-contract.md', 'skills/df--\ua668/references/profiles/magento.md', 'skills/df--\ua668/references/profiles/generic.md')
	_REPO = Path(__file__).resolve().parents[2]
	# 2026-12-27 "Document /df--Ꙩ skill and wire platform adapters": https://github.com/dmitry-ai/harness/issues/1029
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		skills = dfh_skills(self._REPO)
		self.assertIn('df--\ua668', skills)
		path, meta = skills['df--\ua668']
		self.assertEqual(self._REPO / 'skills/df--\ua668/SKILL.md', path)
		self.assertEqual('df--\ua668', meta['name'])
		self.assertIn('/df--\ua668', meta['description'])
		for rel in self._DOCS:
			self.assertTrue((self._REPO / rel).is_file(), rel)
	# 2026-12-27 "Document /df--Ꙩ skill and wire platform adapters": https://github.com/dmitry-ai/harness/issues/1029
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		cli_registry_defs.dfh_ensure_builtin_plugins('idea-detect')
		expected = {'idea-apply': ('--title-prefix', '--auto-title-prefix', '--rename-only', '--jvm-check'), 'idea-audit': ('--jvm-check', '--strict-names'), 'idea-detect': ('--profile', '--format')}
		for cmd, flags in expected.items():
			self.assertIn(cmd, cli_registry_defs.REGISTRY)
			arg_names = {a[0] for a in cli_registry_defs.REGISTRY[cmd]['specs']}
			for flag in flags:
				self.assertIn(flag, arg_names, f'{cmd} missing {flag}')
if '__main__' == __name__:
	unittest.main()
