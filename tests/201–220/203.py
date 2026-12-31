# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-31
# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
# https://github.com/dmitry-ai/harness/issues/1456
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Apps.Magento.Aspect.AuthorExemplarGroundingCheck import AuthorExemplarGroundingCheck
from Df.Apps.Magento.Common.AuthorExemplarCatalog import AuthorExemplarCatalog
from Df.Apps.Magento.Common.MagentoWorkspaceRouter import MagentoWorkspaceRouter
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Harness.App.AppManifestCatalog import AppManifestCatalog
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.lib.cli_registry_defs import REGISTRY, dfh_ensure_builtin_plugins
import argparse
import json
import tempfile
import unittest
# 2026-12-31
# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
# https://github.com/dmitry-ai/harness/issues/1456
# @used-by pytest
class T203(unittest.TestCase):
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`T203.t6()`
	# @used-by :meth:`T203.t8()`
	def _mk_core(self, core: Path, *, git: bool=True) -> Path:
		(core / 'Core/lib').mkdir(parents=True, exist_ok=True)
		if git:
			(core / '.git').mkdir(parents=True, exist_ok=True)
		(core / 'composer.json').write_text(json.dumps({'name': 'mage2pro/core', 'type': 'magento2-module'}), encoding='utf-8')
		return core
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`T203.t2()`
	# @used-by :meth:`T203.t3()`
	# @used-by :meth:`T203.t4()`
	# @used-by :meth:`T203.t5()`
	# @used-by :meth:`T203.t6()`
	def _mk_module(self, root: Path, name: str='mage2pro/core', reqs: dict | None=None, *, mk_data: bool=True) -> Path:
		if mk_data:
			(root / 'ꘖ/data').mkdir(parents=True, exist_ok=True)
		pkg = root / 'pkg'
		(pkg / 'Core/lib').mkdir(parents=True, exist_ok=True)
		(pkg / 'composer.json').write_text(json.dumps({'name': name, 'require': reqs or {}, 'type': 'magento2-module'}), encoding='utf-8')
		return pkg
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`T203.t3()`
	# @used-by :meth:`T203.t4()`
	# @used-by :meth:`T203.t5()`
	# @used-by :meth:`T203.t6()`
	def _stage_ctx(self, target: Path, repo: Path, turn_key: str='tk-1', policy: TurnAspectPolicy | None=None) -> StageContext:
		tgt = TargetDescriptor(surface='code_file', path=str(target), tool_name='write_file', file_ext=target.suffix.lower(), repo_root=str(repo))
		return StageContext(stage=Stage.PRE_TOOL, target=tgt, raw_text='<?php\n', payload={'cwd': str(repo), 'turnKey': turn_key}, policy=policy)
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t1(self) -> None:
		mf = AppManifestCatalog.load_manifest(AppRegistry.apps_root(), 'magento')
		self.assertEqual('11.6.6', AuthorExemplarCatalog.author_gold_tag())
		self.assertIn('author_exemplar_catalog', mf['entrypoints'])
		self.assertTrue(any(('magento.exemplar_grounding' == a['id'] for a in mf['aspects'])))
		cases = (('Catalog/Plugin/Model/Image.php', 'plugin'), ('Payment/Block/Info.php', 'block'), ('Checkout/B/Messages.php', 'block'), ('Customer/Observer/Save.php', 'observer'), ('Eav/lib/o.php', 'helper_lib'), ('Catalog/Model/Product.php', 'model'), ('Directory/Model/ResourceModel/Country/Collection.php', 'resource_model'), ('API/Setup/UpgradeSchema.php', 'setup'), ('Catalog/Test/Plugin/Image.php', 'unit_test'), ('Catalog/etc/di.xml', 'di_xml'), ('Checkout/view/frontend/layout/checkout_index_index.xml', 'layout_xml'), ('registration.php', None), ('composer.json', None))
		for rel, want in cases:
			self.assertEqual(want, AuthorExemplarCatalog.classify_archetype(rel), rel)
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			pkg = self._mk_module(Path(td))
			(pkg / 'Catalog/Plugin').mkdir(parents=True, exist_ok=True)
			(pkg / 'Catalog/Plugin/A.php').write_text('DIRTY_HEAD_EDIT', encoding='utf-8')
			tree = [('Catalog/Plugin/A.php', 220), ('Catalog/Plugin/B.php', 260), ('Cron/Plugin/C.php', 300), ('Catalog/Plugin/Tiny.php', 20)]
			blobs = {'11.6.6:Catalog/Plugin/A.php': 'GOLD_A', '11.6.6:Catalog/Plugin/B.php': 'GOLD_B', '11.6.6:Cron/Plugin/C.php': 'GOLD_C'}
			with patch.object(AuthorExemplarCatalog, 'list_tag_tree', return_value=tree) as m_tree, patch.object(GitBatchBlobReader, 'read_batch_text', return_value=blobs):
				res = AuthorExemplarCatalog.exemplars_for('plugin', pkg, domain='Catalog', cache_dir=Path(td) / 'ꘖ/data/magento-exemplar-cache')
				res2 = AuthorExemplarCatalog.exemplars_for('plugin', pkg, domain='Catalog', cache_dir=Path(td) / 'ꘖ/data/magento-exemplar-cache')
			self.assertEqual(1, m_tree.call_count)
			self.assertEqual('11.6.6', res['author_gold_tag'])
			self.assertEqual(3, len(res['exemplars']))
			self.assertEqual('GOLD_A', res['exemplars'][0]['content'])
			self.assertNotIn('DIRTY_HEAD_EDIT', json.dumps(res))
			self.assertEqual([e['path'] for e in res['exemplars']], [e['path'] for e in res2['exemplars']])
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			ws = Path(td)
			pkg = self._mk_module(ws, name='ngp/core', reqs={'mage2pro/core': '^11.0'})
			f_plug = pkg / 'Catalog/Plugin/Model/Image.php'
			chk = AuthorExemplarGroundingCheck()
			v_before = chk.evaluate(self._stage_ctx(f_plug, ws, turn_key='tk-alpha'))
			self.assertEqual(1, len(v_before))
			self.assertIn('magento-context-prime', v_before[0].message)
			tree = [('Catalog/Plugin/A.php', 220), ('Catalog/Plugin/B.php', 240)]
			blobs = {'11.6.6:Catalog/Plugin/A.php': 'GOLD_A', '11.6.6:Catalog/Plugin/B.php': 'GOLD_B'}
			with patch.object(AuthorExemplarCatalog, 'list_tag_tree', return_value=tree), patch.object(GitBatchBlobReader, 'read_batch_text', return_value=blobs):
				primed = AuthorExemplarCatalog.prime(f_plug, core_root=pkg, project_root=ws, turn_key='tk-alpha')
			self.assertTrue(primed['valid'])
			self.assertEqual('plugin', primed['archetype'])
			self.assertEqual((), chk.evaluate(self._stage_ctx(f_plug, ws, turn_key='tk-alpha')))
			self.assertEqual(1, len(chk.evaluate(self._stage_ctx(f_plug, ws, turn_key='tk-beta'))))
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			ws = Path(td)
			pkg = self._mk_module(ws, name='thirdparty/ext')
			chk = AuthorExemplarGroundingCheck()
			self.assertEqual((), chk.evaluate(self._stage_ctx(pkg / 'Catalog/Plugin/X.php', ws, turn_key='tk-1')))
			owned = self._mk_module(ws / 'sub', name='mage2pro/core')
			self.assertEqual((), chk.evaluate(self._stage_ctx(owned / 'registration.php', ws / 'sub', turn_key='tk-1')))
			pol = TurnAspectPolicy(grants={'magento.exemplar_grounding': frozenset({'any'})}, policy_sha256='abc')
			reg = AppRegistry.sub_registry_for_apps(('magento',))
			ctx = self._stage_ctx(owned / 'Catalog/Plugin/Y.php', ws / 'sub', turn_key='tk-1', policy=pol)
			res = GateEngine(reg).evaluate(Stage.PRE_TOOL, ctx.target, ctx)
			self.assertFalse(any(('magento.exemplar_grounding' == v.aspect_id for v in res['violations'])))
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t5(self) -> None:
		dfh_ensure_builtin_plugins('magento-context-prime')
		self.assertIn('magento-context-prime', REGISTRY)
		with tempfile.TemporaryDirectory() as td:
			ws = Path(td)
			pkg = self._mk_module(ws)
			tgt = pkg / 'Catalog/Test/Plugin/Image.php'
			tree = [('Catalog/Test/A.php', 220), ('Core/Test/B.php', 240)]
			blobs = {'11.6.6:Catalog/Test/A.php': 'GOLD_T1', '11.6.6:Core/Test/B.php': 'GOLD_T2'}
			ns = argparse.Namespace(target=tgt, core_root=pkg, m_latest=None, project_root=ws, turn_key='tk-cli', conversation=None, format='text')
			spec = REGISTRY['magento-context-prime']
			with patch.object(AuthorExemplarCatalog, 'list_tag_tree', return_value=tree), patch.object(GitBatchBlobReader, 'read_batch_text', return_value=blobs):
				res = spec['handler'](ns)
			txt = spec['text_fn'](res, ns) or ''
			self.assertTrue(res['valid'])
			self.assertEqual('unit_test', res['archetype'])
			self.assertIn('11.6.6', txt)
			self.assertIn('GOLD_T1', txt)
			self.assertEqual((), AuthorExemplarGroundingCheck().evaluate(self._stage_ctx(tgt, ws, turn_key='tk-cli')))
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t6(self) -> None:
		self.assertEqual(('helper_lib', 'helper_lib', 'unit_test'), tuple((AuthorExemplarCatalog.classify_archetype(p) for p in ('Setup/lib/main.php', 'Core/lib/test.php', 'Core/Test/lib/array.php'))))
		with tempfile.TemporaryDirectory() as td:
			ws = Path(td)
			(ws / '_/ꘖ/data').mkdir(parents=True, exist_ok=True)
			pkg = self._mk_module(ws / 'test/lib', name='ngp/core', reqs={'mage2pro/core': '^11.0'}, mk_data=False)
			self._mk_core(ws / 'test/lib/vendor/mage2pro/core', git=False)
			ml_core = self._mk_core(ws / 'ml/Ⰿ/≻/♕/⛯/𝐖/2/latest/⛯/vendor/mage2pro/core')
			tgt = pkg / 'Catalog/Plugin/Foo.php'
			with patch.object(AuthorExemplarCatalog, 'list_tag_tree', return_value=[('Catalog/Plugin/A.php', 220)]), patch.object(GitBatchBlobReader, 'read_batch_text', return_value={'11.6.6:Catalog/Plugin/A.php': 'GOLD_A'}):
				self.assertEqual(ml_core.resolve(), AuthorExemplarCatalog.resolve_git_core_root(tgt, m_latest_root=ws / 'ml'))
				primed = AuthorExemplarCatalog.prime(tgt, core_root=ml_core, project_root=ws, turn_key='tk-dual')
			self.assertTrue(primed['valid'])
			self.assertEqual('plugin', primed['archetype'])
			self.assertIn('/_/ꘖ/data/', primed['receipts'][0])
			self.assertEqual((), AuthorExemplarGroundingCheck().evaluate(self._stage_ctx(tgt, ws, turn_key='tk-dual')))
			self.assertFalse(AuthorExemplarCatalog.prime(ws / 'empty/Catalog/Plugin/X.php', core_root=ml_core, project_root=ws / 'empty', turn_key='tk-z')['valid'])
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			ws, orphan, cwd_d, fake_tmp = (root / 'ws', root / 'orphan', root / 'cwd', root / 'ftmp')
			for d in (ws / 'ꘖ/data', orphan, cwd_d, fake_tmp):
				d.mkdir(parents=True, exist_ok=True)
			new_in_ws, new_orphan = (ws / 'Catalog/Plugin/Hot.php', orphan / 'Catalog/Plugin/BrandNew.php')
			with patch.object(tempfile, 'gettempdir', return_value=str(fake_tmp)), patch.object(Path, 'cwd', return_value=cwd_d):
				with patch.object(MagentoWorkspaceRouter, 'resolve_targets') as m_rt:
					self.assertEqual([ws / 'ꘖ/data'], AuthorExemplarCatalog.candidate_receipt_roots(new_in_ws, project_root=ws))
					self.assertEqual(0, m_rt.call_count)
				self.assertEqual([], AuthorExemplarCatalog.candidate_receipt_roots(new_orphan))
				with patch.object(MagentoWorkspaceRouter, 'resolve_targets', return_value=({'workspace_root': ws}, [])) as m_rt2:
					self.assertEqual([ws / 'ꘖ/data'], AuthorExemplarCatalog.candidate_receipt_roots(new_orphan))
					self.assertEqual(([orphan],), m_rt2.call_args.args)
					self.assertIs(False, m_rt2.call_args.kwargs['require_idea'])
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			core = self._mk_core(root / 'core')
			cp = SimpleNamespace(returncode=0, stdout='100644 blob aaa 220\tCatalog/Plugin/A.php\n')
			with patch('Df.Apps.Magento.Common.AuthorExemplarCatalog.subprocess.run', return_value=cp):
				self.assertEqual([('Catalog/Plugin/A.php', 220)], AuthorExemplarCatalog.list_tag_tree(core, '11.6.6'))
			d1, d2 = (root / 'p1/ꘖ/data', root / 'p2/ꘖ/data')
			(d1 / 'turns').mkdir(parents=True, exist_ok=True)
			(d2 / 'turns').mkdir(parents=True, exist_ok=True)
			ActiveTurnPointer.pointer_path(d1 / 'turns', 'c1').write_text(json.dumps({'conversation_id': 'c1', 'handoff_target_root': str(root / 'p2'), 'role': 'primary', 'turn_key': 'tk-old'}), encoding='utf-8')
			ActiveTurnPointer.pointer_path(d2 / 'turns', 'c1').write_text(json.dumps({'conversation_id': 'c1', 'role': 'primary', 'turn_key': 'tk-handoff'}), encoding='utf-8')
			self.assertEqual('tk-handoff', AuthorExemplarCatalog.resolve_turn_key([d1], conversation='c1'))
			self.assertEqual('default', AuthorExemplarCatalog.resolve_turn_key([d1], conversation='c-other'))
			(d2 / 'turns/tk-handoff.json').write_text(json.dumps({'status': 'delivered'}), encoding='utf-8')
			self.assertEqual('default', AuthorExemplarCatalog.resolve_turn_key([d1], conversation='c1'))
			rel_ctx = StageContext(stage=Stage.PRE_TOOL, target=TargetDescriptor(surface='code_file', path='Image.php', tool_name='write_file', file_ext='.php', repo_root=str(core / 'Catalog/Plugin/Model')), raw_text='<?php\n', payload={'cwd': str(core / 'Catalog/Plugin/Model'), 'turnKey': 'tk-rel'})
			self.assertEqual(1, len(AuthorExemplarGroundingCheck().evaluate(rel_ctx)))