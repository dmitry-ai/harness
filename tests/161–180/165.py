# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Apps.Magento.Aspect.CoreFixModuleScopeCheck import CoreFixModuleScopeCheck
from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
import json
import tempfile
import unittest
# 2026-12-30
# "Enforce shared module scope for Magento core di.xml bindings":
# https://github.com/dmitry-ai/harness/issues/1328
class T165(unittest.TestCase):
	# 2026-12-30
	# "Enforce shared module scope for Magento core di.xml bindings":
	# https://github.com/dmitry-ai/harness/issues/1328
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj, mod = T165._seed_project(Path(td).resolve(), shared=True)
			base = "<config><type name='NGP\\Core\\Foo'/></config>"
			cand = "<config><type name='NGP\\Core\\Foo'/><type name='Magento\\Catalog\\Model\\ResourceModel\\Product\\Image'><plugin name='p' type='NGP\\Core\\P'/></type></config>"
			res = T165._eval(proj, mod / 'etc/di.xml', cand, base)
			self.assertEqual(1, len(res))
			self.assertEqual('magento.core_fix_module_scope', res[0].aspect_id)
			self.assertIn('mage2pro/core', res[0].message)
			self.assertIn('https://mage2.pro/c/issues', res[0].message)
	# 2026-12-30
	# "Enforce shared module scope for Magento core di.xml bindings":
	# https://github.com/dmitry-ai/harness/issues/1328
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj, mod = T165._seed_project(Path(td).resolve(), shared=True)
			cand = "<config><preference for='Magento\\Catalog\\Model\\Product' type='NGP\\Core\\Model\\Product'/></config>"
			res = T165._eval(proj, mod / 'etc/di.xml', cand, '<config/>')
			self.assertEqual(1, len(res))
			self.assertIn('Magento\\Catalog\\Model\\Product', res[0].message)
	# 2026-12-30
	# "Enforce shared module scope for Magento core di.xml bindings":
	# https://github.com/dmitry-ai/harness/issues/1328
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj, mod = T165._seed_project(Path(td).resolve(), shared=True)
			base = "<config><type name='Magento\\Elasticsearch\\SearchAdapter\\Filter\\Builder\\Range'><plugin name='r' type='NGP\\Core\\R'/></type></config>"
			cand = "<config><type name='Magento\\Elasticsearch\\SearchAdapter\\Filter\\Builder\\Range'><plugin name='r' type='NGP\\Core\\R'/></type><type name='Amasty\\Shopby\\Model\\Layer'><plugin name='a' type='NGP\\Core\\A'/></type></config>"
			self.assertEqual((), T165._eval(proj, mod / 'etc/di.xml', cand, base))
	# 2026-12-30
	# "Enforce shared module scope for Magento core di.xml bindings":
	# https://github.com/dmitry-ai/harness/issues/1328
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj, _ = T165._seed_project(Path(td).resolve(), shared=True)
			shared_mod = proj / 'store/vendor/mage2pro/core'
			(shared_mod / 'Catalog/etc').mkdir(parents=True, exist_ok=True)
			(shared_mod / 'composer.json').write_text(json.dumps({'name': 'mage2pro/core', 'type': 'magento2-module'}), encoding='utf-8')
			cand = "<config><type name='Magento\\Catalog\\Model\\ResourceModel\\Product\\Image'><plugin name='p' type='Df\\Catalog\\P'/></type></config>"
			self.assertEqual((), T165._eval(proj, shared_mod / 'Catalog/etc/di.xml', cand, '<config/>'))
	# 2026-12-30
	# "Enforce shared module scope for Magento core di.xml bindings":
	# https://github.com/dmitry-ai/harness/issues/1328
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj, mod = T165._seed_project(Path(td).resolve(), shared=True)
			cand = "<config><type name='Magento\\Theme\\Block\\Html\\Header'><plugin name='h' type='NGP\\Core\\H'/></type></config>"
			ctx = StageContext(stage=Stage.GIT_STAGED, target=TargetDescriptor(path='etc/frontend/di.xml', repo_root=str(mod), surface='code'), baseline_text='<config/>', raw_text=cand)
			res = CoreFixModuleScopeCheck().evaluate(ctx)
			self.assertEqual(1, len(res))
			self.assertEqual('MAGENTO-1', res[0].rule_ref)
	# 2026-12-30
	# "Enforce shared module scope for Magento core di.xml bindings":
	# https://github.com/dmitry-ai/harness/issues/1328
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj, mod = T165._seed_project(Path(td).resolve(), shared=False)
			cand = "<config><type name='Magento\\Catalog\\Model\\ResourceModel\\Product\\Image'><plugin name='p' type='NGP\\Core\\P'/></type></config>"
			self.assertEqual((), T165._eval(proj, mod / 'etc/di.xml', cand, '<config/>'))
	# 2026-12-30
	# "Enforce shared module scope for Magento core di.xml bindings":
	# https://github.com/dmitry-ai/harness/issues/1328
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj, mod = T165._seed_project(Path(td).resolve(), shared=True)
			base = "<config><type name='Magento\\Catalog\\Model\\Product'><plugin name='old' type='NGP\\Core\\Old'/></type></config>"
			cand = "<config><type name='magento\\catalog\\model\\product'><plugin name='old' type='NGP\\Core\\Old'/><plugin name='new' type='NGP\\Core\\New'/></type></config>"
			res = T165._eval(proj, mod / 'etc/di.xml', cand, base)
			self.assertEqual(1, len(res))
			self.assertIn('NGP\\Core\\New', res[0].message)
	# 2026-12-30
	# "Enforce shared module scope for Magento core di.xml bindings":
	# https://github.com/dmitry-ai/harness/issues/1328
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, _ = T165._seed_project(base / 'proj', shared=True)
			wt_mod = base / 'standalone_mod'
			(wt_mod / 'etc').mkdir(parents=True, exist_ok=True)
			(wt_mod / 'composer.json').write_text(json.dumps({'name': 'ngp/core', 'type': 'magento2-module'}), encoding='utf-8')
			cand = "<config><type name='Magento\\Catalog\\Model\\Product'><plugin name='p' type='NGP\\Core\\P'/></type></config>"
			ctx = StageContext(stage=Stage.GIT_STAGED, target=TargetDescriptor(path='etc/di.xml', repo_root=str(wt_mod), surface='code'), baseline_text='<config/>', raw_text=cand)
			with patch.object(RepoOwnerResolver, 'resolve_repo_owner', return_value=proj):
				res = CoreFixModuleScopeCheck().evaluate(ctx)
			self.assertEqual(1, len(res))
			self.assertEqual('magento.core_fix_module_scope', res[0].aspect_id)
	# 2026-12-30
	# "Enforce shared module scope for Magento core di.xml bindings":
	# https://github.com/dmitry-ai/harness/issues/1328
	# @used-by :meth:`T165.t1()`
	# @used-by :meth:`T165.t2()`
	# @used-by :meth:`T165.t3()`
	# @used-by :meth:`T165.t4()`
	# @used-by :meth:`T165.t6()`
	# @used-by :meth:`T165.t7()`
	@staticmethod
	def _eval(proj: Path, xml_p: Path, cand: str, base: str) -> tuple:
		ctx = StageContext(stage=Stage.PRE_TOOL, target=TargetDescriptor(path=str(xml_p), repo_root=str(proj), surface='code', tool_name='edit_file'), baseline_text=base, raw_text=cand)
		return CoreFixModuleScopeCheck().evaluate(ctx)
	# 2026-12-30
	# "Enforce shared module scope for Magento core di.xml bindings":
	# https://github.com/dmitry-ai/harness/issues/1328
	# @used-by :meth:`T165.t1()`
	# @used-by :meth:`T165.t2()`
	# @used-by :meth:`T165.t3()`
	# @used-by :meth:`T165.t4()`
	# @used-by :meth:`T165.t5()`
	# @used-by :meth:`T165.t6()`
	# @used-by :meth:`T165.t7()`
	# @used-by :meth:`T165.t8()`
	@staticmethod
	def _seed_project(root: Path, *, shared: bool) -> tuple[Path, Path]:
		cfg_p = root / 'ꘖ/apps/magento/config.json'
		cfg_p.parent.mkdir(parents=True, exist_ok=True)
		mods = {'ngp/core': {'scope': 'dedicated'}}
		if shared:
			mods['mage2pro/core'] = {'scope': 'shared'}
		cfg_p.write_text(json.dumps({'default_branch': 'main', 'owned_modules': mods, 'schema_version': 1}), encoding='utf-8')
		mod = root / 'store/vendor/ngp/core'
		(mod / 'etc').mkdir(parents=True, exist_ok=True)
		(mod / 'composer.json').write_text(json.dumps({'name': 'ngp/core', 'type': 'magento2-module'}), encoding='utf-8')
		return (root, mod)
if '__main__' == __name__:
	unittest.main()