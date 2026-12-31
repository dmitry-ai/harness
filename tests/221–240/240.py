# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Grounding.ResponseAuditor import ResponseAuditor
import atexit
import importlib
import json
import tempfile
import unittest
for _mod in ('Df.Harness.Aspect.AspectCatalog', 'Df.Harness.Aspect.GateEngine', 'Df.Harness.Gate.PlanDeliverableSpecification', 'Df.Harness.Grounding.CliCommandAuditor'):
	importlib.import_module(_mod)
_TD = tempfile.TemporaryDirectory()
atexit.register(_TD.cleanup)
_TD_ROOT = Path(_TD.name).resolve()
ResponseAuditor(_TD_ROOT, '# 1. W\n\nOk.\n', []).validate()
# 2026-12-31
# "Hydrate owned GitHub release receipts in ResponseAuditor":
# https://github.com/dmitry-ai/harness/issues/1594
# @used-by pytest
class T240(unittest.TestCase):
	# 2026-12-31
	# "Hydrate owned GitHub release receipts in ResponseAuditor":
	# https://github.com/dmitry-ai/harness/issues/1594
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t1(self) -> None:
		root = _TD_ROOT / 't1'
		gh_dir, rel_dir = (root / 'ꘖ/KB/Evidence/GitHub/dmitry-ai__demo', root / 'ꘖ/data/releases')
		gh_dir.mkdir(parents=True, exist_ok=True)
		rel_dir.mkdir(parents=True, exist_ok=True)
		u1 = 'https://github.com/dmitry-ai/demo/releases/tag/v1.2.3'
		u2 = 'https://github.com/dmitry-ai/demo/releases/tag/v1.2.4'
		(gh_dir / 'release-v1.2.3.json').write_text(json.dumps({'body': 'Release notes v1.2.3', 'html_url': u1, 'name': 'v1.2.3', 'url': 'https://api.github.com/repos/dmitry-ai/demo/releases/10'}), encoding='utf-8')
		(rel_dir / 'release-v1.2.4.json').write_text(json.dumps({'release': {'body': 'Release notes v1.2.4', 'html_url': u2, 'tag_name': 'v1.2.4'}}), encoding='utf-8')
		resp = f'# 1. Releases\n\nPublished [v1.2.3]({u1}) and [v1.2.4]({u2}).\n'
		errs = ResponseAuditor(root, resp, []).validate()
		self.assertEqual([], errs)
	# 2026-12-31
	# "Hydrate owned GitHub release receipts in ResponseAuditor":
	# https://github.com/dmitry-ai/harness/issues/1594
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t2(self) -> None:
		root = _TD_ROOT / 't2'
		(root / 'ꘖ/KB/Evidence/GitHub/dmitry-ai__demo').mkdir(parents=True, exist_ok=True)
		u_bad = 'https://github.com/other-org/external/releases/tag/v9.9.9'
		resp = f'# 1. Release\n\nSee [v9.9.9]({u_bad}).\n'
		errs = ResponseAuditor(root, resp, []).validate()
		self.assertTrue(any(('VERIFY-1' in e and u_bad in e for e in errs)), errs)