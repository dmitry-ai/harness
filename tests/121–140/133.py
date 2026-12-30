# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Apps.Magento.Common.MagentoWorkspaceRouter import MagentoWorkspaceRouter
from Df.Apps.Magento.Verify.IdeaPhpInspectionRunner import IdeaPhpInspectionRunner
import atexit
import tempfile
import unittest
# 2026-12-29
# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
# https://github.com/dmitry-ai/harness/issues/1256
class T133(unittest.TestCase):
	_TMP: Path | None = None
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		root = self._base() / 't1'
		ml, ml_core = self._seed_ml(root)
		sa = root / 'sa/core'
		sa.mkdir(parents=True)
		(sa / 'composer.json').write_text('{"name":"mage2pro/core"}', encoding='utf-8')
		(sa / 'A.php').write_text('<?php\n', encoding='utf-8')
		ctx, errs = MagentoWorkspaceRouter.resolve_context(sa / 'A.php', m_latest_root=ml)
		self.assertTrue((not errs) and None is not ctx and 'm-latest--1' == ctx['instance_dir'].name and (ml_core / 'A.php').resolve() == ctx['target_files'][0])
		(sa / 'A.php').write_text('<?php // drift\n', encoding='utf-8')
		# 2026-12-31
		# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
		# https://github.com/dmitry-ai/harness/issues/1442
		ctx_ov, e_ov = MagentoWorkspaceRouter.resolve_context(sa / 'A.php', m_latest_root=ml)
		self.assertTrue((not e_ov) and None is not ctx_ov and (sa / 'A.php').resolve() == ctx_ov['target_files'][0] and sa.resolve() == (ctx_ov.get('worktree_overlay') or {}).get('worktree_root'))
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		root = self._base() / 't2'
		ml, ml_core = self._seed_ml(root)
		ml_moip = ml / 'm/vendor/mage2pro/moip'
		ml_moip.mkdir(parents=True)
		(ml_moip / 'composer.json').write_text('{"name":"mage2pro/moip"}', encoding='utf-8')
		(ml_moip / 'M.php').write_text('<?php\n', encoding='utf-8')
		sa_c, sa_m = (root / 'sa/core', root / 'sa/moip')
		for d, name, fn in ((sa_c, 'mage2pro/core', 'A.php'), (sa_m, 'mage2pro/moip', 'M.php')):
			d.mkdir(parents=True)
			(d / 'composer.json').write_text(f'{{"name":"{name}"}}', encoding='utf-8')
			(d / fn).write_text('<?php\n', encoding='utf-8')
		ctx, errs = MagentoWorkspaceRouter.resolve_targets((sa_c / 'A.php', sa_m / 'M.php'), m_latest_root=ml)
		self.assertTrue((not errs) and None is not ctx and ((ml_core / 'A.php').resolve(), (ml_moip / 'M.php').resolve()) == ctx['target_files'] and (ml / 'm').resolve() == ctx['magento_root'])
		(sa_m / 'M.php').write_text('<?php // changed\n', encoding='utf-8')
		# 2026-12-31
		# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
		# https://github.com/dmitry-ai/harness/issues/1442
		ctx2, e2 = MagentoWorkspaceRouter.resolve_targets((sa_c / 'A.php', sa_m / 'M.php'), m_latest_root=ml)
		self.assertTrue((not e2) and None is not ctx2 and ((ml_core / 'A.php').resolve(), (sa_m / 'M.php').resolve()) == ctx2['target_files'] and sa_m.resolve() == (ctx2.get('worktree_overlay') or {}).get('worktree_root'))
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root = self._base() / 't3'
		m2 = root / 'store'
		(m2 / 'vendor/acme/mod').mkdir(parents=True)
		(m2 / 'vendor/autoload.php').write_text('<?php\n', encoding='utf-8')
		(m2 / 'app/etc').mkdir(parents=True)
		(m2 / 'composer.json').write_text('{"name":"acme/store"}', encoding='utf-8')
		f_php = m2 / 'vendor/acme/mod/Block.php'
		f_php.write_text('<?php\n', encoding='utf-8')
		ctx, errs = MagentoWorkspaceRouter.resolve_targets((f_php,), m_latest_root=root / 'no_ml', require_idea=False)
		self.assertTrue((not errs) and None is not ctx and None is ctx['instance_dir'] and m2.resolve() == ctx['magento_root'] and (f_php.resolve(),) == ctx['target_files'])
		ctx_idea, e_idea = MagentoWorkspaceRouter.resolve_targets((f_php,), m_latest_root=root / 'no_ml', require_idea=True)
		self.assertTrue(None is ctx_idea and any(('No IntelliJ IDEA workspace' in e for e in e_idea)))
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		root = self._base() / 't4'
		ml, ml_core = self._seed_ml(root)
		ctx, errs = IdeaPhpInspectionRunner.resolve_context(ml_core / 'A.php', m_latest_root=ml)
		self.assertTrue((not errs) and None is not ctx and {'idea_macros', 'instance_dir', 'magento_root', 'scope_dir', 'target_files', 'workspace_root'}.issubset(set(ctx)))
		self.assertEqual((ml_core / 'A.php').resolve(), ctx['target_files'][0])
		ctx_empty, e_empty = MagentoWorkspaceRouter.resolve_targets((), m_latest_root=ml, require_idea=False)
		self.assertTrue(None is ctx_empty and any(('At least one target' in e for e in e_empty)))
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		root = self._base() / 't5'
		ml, ml_core = self._seed_ml(root)
		s1, s2 = (root / 's1', root / 's2')
		for st in (s1, s2):
			(st / 'app/etc').mkdir(parents=True)
			(st / 'vendor/acme/m').mkdir(parents=True)
			(st / 'vendor/autoload.php').write_text('<?php\n', encoding='utf-8')
			(st / 'vendor/acme/m/X.php').write_text('<?php\n', encoding='utf-8')
		c_cross, e_cross = MagentoWorkspaceRouter.resolve_targets((s1 / 'vendor/acme/m/X.php', s2 / 'vendor/acme/m/X.php'), m_latest_root=root / 'no_ml', require_idea=False)
		self.assertTrue(None is c_cross and any(('escapes workspace root' in e for e in e_cross)))
		c_mix, e_mix = MagentoWorkspaceRouter.resolve_targets((s1 / 'vendor/acme/m/X.php', ml_core / 'A.php'), m_latest_root=ml, require_idea=False)
		self.assertTrue(None is c_mix and any(('Cannot mix m/latest mirror' in e for e in e_mix)))
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		root = self._base() / 't6'
		ml, ml_core = self._seed_ml(root)
		acme = root / 'acme'
		(acme / '.idea/acme--1/.idea').mkdir(parents=True)
		(acme / 'sub').mkdir(parents=True)
		c_dir, e_dir = MagentoWorkspaceRouter.resolve_targets((acme / 'sub',), m_latest_root=ml, require_idea=True)
		self.assertTrue((not e_dir) and None is not c_dir and ((acme / 'sub').resolve(),) == c_dir['target_files'])
		ml_hl = root / 'hl_ml'
		(ml_hl / 'app/etc').mkdir(parents=True)
		(ml_hl / 'vendor/mage2pro/core').mkdir(parents=True)
		(ml_hl / 'vendor/autoload.php').write_text('<?php\n', encoding='utf-8')
		(ml_hl / 'vendor/mage2pro/core/composer.json').write_text('{"name":"mage2pro/core"}', encoding='utf-8')
		(ml_hl / 'vendor/mage2pro/core/A.php').write_text('<?php\n', encoding='utf-8')
		c_hl, e_hl = MagentoWorkspaceRouter.resolve_targets((ml_core / 'A.php',), m_latest_root=ml_hl, require_idea=False)
		self.assertTrue((not e_hl) and None is not c_hl and ml_hl.resolve() == c_hl['magento_root'])
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		root = self._base() / 't7'
		ml, ml_core = self._seed_ml(root)
		app_f = ml / 'm/app/code/Ac/Mod/B.php'
		app_f.parent.mkdir(parents=True)
		app_f.write_text('<?php\n', encoding='utf-8')
		c_in, e_in = MagentoWorkspaceRouter.resolve_targets((ml_core / 'A.php', app_f), m_latest_root=ml, require_idea=False)
		self.assertTrue((not e_in) and None is not c_in and ((ml_core / 'A.php').resolve(), app_f.resolve()) == c_in['target_files'])
		ws = root / 'ws_sub'
		(ws / '.idea/ws--1/.idea').mkdir(parents=True)
		(ws / 'sub_m/app/etc').mkdir(parents=True)
		(ws / 'sub_m/vendor/ac/m').mkdir(parents=True)
		(ws / 'sub_m/vendor/autoload.php').write_text('<?php\n', encoding='utf-8')
		sub_f = ws / 'sub_m/vendor/ac/m/C.php'
		sub_f.write_text('<?php\n', encoding='utf-8')
		c_sub, e_sub = MagentoWorkspaceRouter.resolve_targets((sub_f,), m_latest_root=root / 'no_ml', require_idea=False)
		self.assertTrue((not e_sub) and None is not c_sub and (ws / 'sub_m').resolve() == c_sub['magento_root'])
		c_bad, e_bad = MagentoWorkspaceRouter.resolve_targets((sub_f,), project_root=ws / 'sub_m/nonexistent', require_idea=False)
		self.assertTrue(None is c_bad and any(('Project root not found' in e for e in e_bad)))
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	# @used-by :meth:`T133.t1()`
	# @used-by :meth:`T133.t2()`
	# @used-by :meth:`T133.t3()`
	# @used-by :meth:`T133.t4()`
	# @used-by :meth:`T133.t5()`
	# @used-by :meth:`T133.t6()`
	# @used-by :meth:`T133.t7()`
	@classmethod
	def _base(cls) -> Path:
		if None is cls._TMP:
			td = tempfile.TemporaryDirectory()
			atexit.register(td.cleanup)
			cls._TMP = Path(td.name).resolve()
		return cls._TMP
	# 2026-12-29
	# "Extract shared MagentoWorkspaceRouter facade from IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1256
	# @used-by :meth:`T133.t1()`
	# @used-by :meth:`T133.t2()`
	# @used-by :meth:`T133.t4()`
	# @used-by :meth:`T133.t5()`
	# @used-by :meth:`T133.t6()`
	# @used-by :meth:`T133.t7()`
	@staticmethod
	def _seed_ml(root: Path) -> tuple[Path, Path]:
		ml = root / 'm_latest'
		(ml / '.idea/m-latest--1/.idea').mkdir(parents=True)
		(ml / '.idea/.properties').write_text('df.m=../m\n', encoding='utf-8')
		ml_core = ml / 'm/vendor/mage2pro/core'
		ml_core.mkdir(parents=True)
		(ml_core / 'composer.json').write_text('{"name":"mage2pro/core"}', encoding='utf-8')
		(ml_core / 'A.php').write_text('<?php\n', encoding='utf-8')
		return (ml, ml_core)
if '__main__' == __name__:
	unittest.main()