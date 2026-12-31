# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from Df.Apps.Magento.Common.MagentoWorkspaceRouter import MagentoWorkspaceRouter
from Df.Apps.Magento.Verify.IdeaInspectionReportParser import IdeaInspectionReportParser
from Df.Apps.Magento.Verify.IdeaPhpInspectionRunner import IdeaPhpInspectionRunner
from Df.Apps.Magento.Verify.MagentoWorktreeAnalysisSandbox import MagentoWorktreeAnalysisSandbox
# 2026-12-31
# "Support per-file Magento verification receipts in release and close gates":
# https://github.com/dmitry-ai/harness/issues/1472
import atexit
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
# 2026-12-31
# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
# https://github.com/dmitry-ai/harness/issues/1442
class T200(unittest.TestCase):
	_PHP = '<?php\n'
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	_TMP: Path | None = None
	# 2026-12-31
	# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
	# https://github.com/dmitry-ai/harness/issues/1442
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			ws, m_root, wt, inst = self._seed_env(Path(td).resolve())
			orig_iml = (inst / 'Magento.iml').read_text(encoding='utf-8')
			sb = MagentoWorktreeAnalysisSandbox.prepare_idea_sandbox(ws, inst, m_root, {'mirror_root': m_root / 'vendor/mage2pro/core', 'package_name': 'mage2pro/core', 'worktree_root': wt})
			self.assertTrue(sb['sandbox_instance_dir'].is_dir())
			self.assertTrue(sb['sandbox_instance_dir'].is_relative_to(ws / 'ꘖ/data/idea-inspect-sandbox'))
			self.assertEqual('.idea', sb['sandbox_idea_dir'].name)
			props = (sb['sandbox_idea_dir'] / '.properties').read_text(encoding='utf-8')
			self.assertIn('df.extra=', props)
			self.assertEqual(m_root.resolve(), (sb['sandbox_idea_dir'] / dict((ln.split('=', 1) for ln in props.splitlines()))['df.m']).resolve())
			sb_iml = ET.fromstring((sb['sandbox_instance_dir'] / 'Magento.iml').read_text(encoding='utf-8'))
			urls = [c.attrib.get('url', '') for c in sb_iml.findall('.//content')]
			self.assertIn(f'file://{wt.as_posix()}', urls)
			ex = [e.attrib.get('url', '') for e in sb_iml.findall('.//excludeFolder')]
			self.assertIn('file://$df.m$/vendor/mage2pro/core', ex)
			self.assertEqual(orig_iml, (inst / 'Magento.iml').read_text(encoding='utf-8'))
	# 2026-12-31
	# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
	# https://github.com/dmitry-ai/harness/issues/1442
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			ws, _, wt, _ = self._seed_env(Path(td).resolve())
			php = wt / 'Catalog/Image.php'
			h1 = MagentoWorktreeAnalysisSandbox.tree_sha256(wt)
			rec_p = MagentoWorktreeAnalysisSandbox.write_receipt(ws, 'magento_idea_inspect', wt, {'min_severity': 'ERROR', 'problem_count': 0, 'valid': True})
			self.assertTrue(rec_p.is_file())
			rec = MagentoWorktreeAnalysisSandbox.read_receipt(ws, 'magento_idea_inspect', wt)
			self.assertIsNotNone(rec)
			self.assertEqual(h1, rec['tree_sha256'])
			self.assertTrue(MagentoWorktreeAnalysisSandbox.is_receipt_fresh(ws, 'magento_idea_inspect', wt, min_severity='ERROR'))
			self.assertFalse(MagentoWorktreeAnalysisSandbox.is_receipt_fresh(ws, 'magento_idea_inspect', wt, min_severity='WARNING'))
			php.write_text(self._PHP + 'class Image { function x():int {return 2;} }', encoding='utf-8')
			self.assertNotEqual(h1, MagentoWorktreeAnalysisSandbox.tree_sha256(wt))
			self.assertFalse(MagentoWorktreeAnalysisSandbox.is_receipt_fresh(ws, 'magento_idea_inspect', wt))
	# 2026-12-31
	# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
	# https://github.com/dmitry-ai/harness/issues/1442
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			ws, m_root, wt, _ = self._seed_env(Path(td).resolve())
			php, same_php = (wt / 'Catalog/Image.php', wt / 'Catalog/Same.php')
			ctx, errs = MagentoWorkspaceRouter.resolve_context(same_php, m_latest_root=ws)
			self.assertEqual([], errs)
			self.assertIsNotNone(ctx)
			self.assertEqual((same_php.resolve(),), ctx['target_files'])
			self.assertEqual('mage2pro/core', ctx['worktree_overlay']['package_name'])
			self.assertEqual(wt.resolve(), ctx['worktree_overlay']['worktree_root'])
			wt2 = self._seed_second_pkg(Path(td).resolve(), m_root)
			ctx2, errs2 = MagentoWorkspaceRouter.resolve_targets((php, wt2 / 'Method.php'), m_latest_root=ws, require_idea=False)
			self.assertEqual([], errs2)
			self.assertEqual(m_root.resolve(), ctx2['magento_root'])
			self.assertEqual((wt.resolve(), wt2.resolve()), tuple((o['worktree_root'] for o in ctx2['worktree_overlays'])))
	# 2026-12-31
	# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
	# https://github.com/dmitry-ai/harness/issues/1442
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		# 2026-12-31
		# "Support per-file Magento verification receipts in release and close gates":
		# https://github.com/dmitry-ai/harness/issues/1472
		base = self._base() / 't4'
		ws, _, wt, _ = self._seed_env(base)
		opts, seen_cmd = (self._seed_fake_idea_tools(base), [])
		runner = IdeaPhpInspectionRunner(opts={**opts, 'm_latest_root': ws}, runner_fn=lambda cmd, **kw: self._fake_idea_run(cmd, kw, seen_cmd), slot_ctx_fn=lambda _: nullcontext())
		res_full = runner.run_target(wt)
		self.assertTrue(res_full['valid'], res_full)
		self.assertIn('idea-inspect-sandbox', res_full['instance_dir'])
		self.assertIn(wt.as_posix(), ' '.join(seen_cmd).replace('\\', '/'))
		self.assertTrue(MagentoWorktreeAnalysisSandbox.is_receipt_fresh(ws, 'magento_idea_inspect', wt, min_severity='WARNING'))
	# 2026-12-31
	# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
	# https://github.com/dmitry-ai/harness/issues/1442
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		# 2026-12-31
		# "Support per-file Magento verification receipts in release and close gates":
		# https://github.com/dmitry-ai/harness/issues/1472
		base = self._base() / 't5'
		ws, m_root, wt, _ = self._seed_env(base)
		opts, seen_cmd = (self._seed_fake_idea_tools(base), [])
		runner = IdeaPhpInspectionRunner(opts={**opts, 'm_latest_root': ws}, runner_fn=lambda cmd, **kw: self._fake_idea_run(cmd, kw, seen_cmd), slot_ctx_fn=lambda _: nullcontext())
		res_part = runner.run_target(wt / 'Catalog/Image.php')
		self.assertTrue(res_part['valid'], res_part)
		self.assertFalse(MagentoWorktreeAnalysisSandbox.is_receipt_fresh(ws, 'magento_idea_inspect', wt, min_severity='WARNING'))
		ctx, _ = MagentoWorkspaceRouter.resolve_context(wt, m_latest_root=ws)
		probs, errs, _ = IdeaInspectionReportParser.collect_outputs(self._seed_prob_dir(base), {**ctx, 'scope_dir': m_root}, IdeaInspectionReportParser.SEVERITY_RANK['WARNING'])
		self.assertEqual(([], (m_root / 'app/Foo.php').resolve().as_posix()), (errs, probs[0]['file']))
	# 2026-12-31
	# "Reject empty PHP file scopes in IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1450
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			ws, _, wt, _ = self._seed_env(base)
			empty_dir = wt / 'docs'
			empty_dir.mkdir(parents=True)
			(empty_dir / 'README.md').write_text('# docs\n', encoding='utf-8')
			opts, called = (self._seed_fake_idea_tools(base), [])
			runner = IdeaPhpInspectionRunner(opts={**opts, 'm_latest_root': ws}, runner_fn=lambda cmd, **kw: called.append(cmd) or self._fake_idea_run(cmd, kw, []), slot_ctx_fn=lambda _: nullcontext())
			res_dir = runner.run_target(empty_dir)
			res_file = runner.run_target(wt, file_filters=('docs/README.md',))
			self.assertTrue((not res_dir['valid']) and 2 == res_dir['exit_code'] and any(('No target PHP' in e for e in res_dir['errors'])))
			self.assertTrue((not res_file['valid']) and 2 == res_file['exit_code'] and any(('No target PHP' in e for e in res_file['errors'])))
			self.assertEqual([], called)
	# 2026-12-31
	# "Filter canonical mage2pro false positives in IdeaInspectionReportParser":
	# https://github.com/dmitry-ai/harness/issues/1473
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			ws, _, wt, _ = self._seed_env(base)
			out = self._seed_fp_case(base, wt)
			ctx, _ = MagentoWorkspaceRouter.resolve_context(wt, m_latest_root=ws)
			probs, errs, _ = IdeaInspectionReportParser.collect_outputs(out, {**ctx, 'scope_dir': wt}, IdeaInspectionReportParser.SEVERITY_RANK['WARNING'])
			self.assertEqual([], errs)
			got = [(Path(p['file']).name, p['line'], p['inspection'], p['description']) for p in probs]
			self.assertEqual([('o.php', 5, 'PhpUndefinedClassInspection', 'Undefined class MissingClass'), ('o.php', 6, 'PhpUndefinedClassInspection', 'Undefined class MissingSee'), ('o.php', 7, 'PhpUnusedParameterInspection', "Unused parameter 'sb'"), ('o.php', 8, 'PhpUndefinedClassInspection', 'Undefined class MissingExec'), ('o.php', 8, 'PhpUndefinedMethodInspection', 'Undefined method run'), ('Ctx.php', 3, 'PhpUnusedParameterInspection', "Unused parameter 'x'")], got)
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		base = self._base() / 't8'
		ws, _, wt, _ = self._seed_env(base)
		img, note = (wt / 'Catalog/Image.php', wt / 'README.md')
		note.write_text('# note\n', encoding='utf-8')
		written = MagentoWorktreeAnalysisSandbox.write_file_receipts(ws, 'magento_phpstan', (img, wt / 'Catalog', note), {'level': '5', 'problem_count': 0, 'valid': True})
		rp_img = MagentoWorktreeAnalysisSandbox.file_receipt_path(ws, 'magento_phpstan', img)
		doc = json.loads(rp_img.read_text(encoding='utf-8'))
		self.assertEqual((2, MagentoWorktreeAnalysisSandbox.file_sha256(img), img.resolve().as_posix(), 'magento_phpstan', True), (len(written), doc['file_sha256'], doc['target_file'], doc['tool'], doc['valid']))
		runner = IdeaPhpInspectionRunner(opts={**self._seed_fake_idea_tools(base), 'm_latest_root': ws}, runner_fn=lambda cmd, **kw: self._fake_idea_run(cmd, kw, []), slot_ctx_fn=lambda _: nullcontext())
		self.assertTrue(runner.run_target(img)['valid'] and (not MagentoWorktreeAnalysisSandbox.is_receipt_fresh(ws, 'magento_idea_inspect', wt, min_severity='WARNING')))
		idea_rp = MagentoWorktreeAnalysisSandbox.file_receipt_path(ws, 'magento_idea_inspect', img)
		self.assertTrue(idea_rp.is_file() and MagentoWorktreeAnalysisSandbox.file_sha256(img) == json.loads(idea_rp.read_text(encoding='utf-8'))['file_sha256'])
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		base = self._base() / 't9'
		ws, _, wt, _ = self._seed_env(base)
		same = wt / 'Catalog/Same.php'
		runner = IdeaPhpInspectionRunner(opts={**self._seed_fake_idea_tools(base), 'm_latest_root': ws}, runner_fn=lambda cmd, **kw: self._fake_idea_run(cmd, kw, []), slot_ctx_fn=lambda _: nullcontext())
		self.assertTrue(runner.run_target(wt / 'Catalog')['valid'] and MagentoWorktreeAnalysisSandbox.file_receipt_path(ws, 'magento_idea_inspect', same).is_file())
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	# @used-by :meth:`T200.t4()`
	# @used-by :meth:`T200.t5()`
	# @used-by :meth:`T200.t8()`
	# @used-by :meth:`T200.t9()`
	@classmethod
	def _base(cls) -> Path:
		if None is cls._TMP:
			td = tempfile.TemporaryDirectory()
			atexit.register(td.cleanup)
			cls._TMP = Path(td.name).resolve()
		return cls._TMP
	# 2026-12-31
	# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
	# https://github.com/dmitry-ai/harness/issues/1442
	# @used-by :meth:`T200.t4()`
	# @used-by :meth:`T200.t5()`
	# @used-by :meth:`T200.t6()`
	# @used-by :meth:`T200.t8()`
	# @used-by :meth:`T200.t9()`
	@staticmethod
	def _fake_idea_run(cmd: list[str], kw: dict, seen_cmd: list[str]) -> SimpleNamespace:
		seen_cmd.extend(cmd)
		out_d = Path(cmd[cmd.index('-d') - 1])
		(out_d / '.descriptions.xml').write_text('<inspections/>', encoding='utf-8')
		log_p = next((ln.split('=', 1)[1] for ln in Path(kw['env']['IDEA_PROPERTIES']).read_text(encoding='utf-8').splitlines() if ln.startswith('idea.log.path=')), '')
		(Path(log_p) / 'idea.log').write_text('Loaded bundled plugins: (com.jetbrains.php, 2026.3)\n', encoding='utf-8')
		return SimpleNamespace(returncode=0, stdout='', stderr='')
	# 2026-12-31
	# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
	# https://github.com/dmitry-ai/harness/issues/1442
	# @used-by :meth:`T200.t1()`
	# @used-by :meth:`T200.t2()`
	# @used-by :meth:`T200.t3()`
	# @used-by :meth:`T200.t4()`
	# @used-by :meth:`T200.t5()`
	# @used-by :meth:`T200.t6()`
	# @used-by :meth:`T200.t7()`
	# @used-by :meth:`T200.t8()`
	# @used-by :meth:`T200.t9()`
	@classmethod
	def _seed_env(cls, base: Path) -> tuple[Path, Path, Path, Path]:
		ws = base / 'm'
		m_root = ws / 'Ⰿ/≻/♕/⛯/𝐖/2/latest/⛯'
		mirror, wt, inst = (m_root / 'vendor/mage2pro/core', base / 'wt-core', ws / '.idea/m--1')
		for d in (ws / 'ꘖ/data', inst / '.idea', mirror / 'Catalog', wt / 'Catalog', m_root / 'app/etc'):
			d.mkdir(parents=True, exist_ok=True)
		(m_root / 'vendor/autoload.php').write_text(cls._PHP, encoding='utf-8')
		(ws / '.idea/.properties').write_text('df.m=../Ⰿ/≻/♕/⛯/𝐖/2/latest/⛯\ndf.extra=../ꘖ\n', encoding='utf-8')
		(ws / '.idea/_.iml').write_text('<module type="JAVA_MODULE" version="4"><component name="NewModuleRootManager"><content url="file://$MODULE_DIR$"/></component></module>', encoding='utf-8')
		(inst / '.idea/modules.xml').write_text('<project version="4"><component name="ProjectModuleManager"><modules><module fileurl="file://$PROJECT_DIR$/Magento.iml" filepath="$PROJECT_DIR$/Magento.iml"/><module fileurl="file://$PROJECT_DIR$/../_.iml" filepath="$PROJECT_DIR$/../_.iml"/></modules></component></project>', encoding='utf-8')
		(inst / 'Magento.iml').write_text('<module type="JAVA_MODULE" version="4"><component name="NewModuleRootManager"><content url="file://$df.m$"><excludeFolder url="file://$df.m$/var"/></content></component></module>', encoding='utf-8')
		for root, val in ((mirror, '0'), (wt, '1')):
			(root / 'composer.json').write_text(json.dumps({'name': 'mage2pro/core', 'type': 'magento2-module'}), encoding='utf-8')
			(root / 'Catalog/Image.php').write_text(cls._PHP + f'class Image {{ function x():int {{return {val};}} }}', encoding='utf-8')
			(root / 'Catalog/Same.php').write_text(cls._PHP + 'class Same {}', encoding='utf-8')
		return (ws, m_root, wt, inst)
	# 2026-12-31
	# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
	# https://github.com/dmitry-ai/harness/issues/1442
	# @used-by :meth:`T200.t4()`
	# @used-by :meth:`T200.t5()`
	# @used-by :meth:`T200.t6()`
	# @used-by :meth:`T200.t8()`
	# @used-by :meth:`T200.t9()`
	@staticmethod
	def _seed_fake_idea_tools(base: Path) -> dict[str, Path]:
		jb = base / 'jb'
		(jb / 'bin').mkdir(parents=True)
		(jb / 'plugins/php/lib').mkdir(parents=True)
		ibat = jb / 'bin/idea.exe'
		ibat.write_text('', encoding='utf-8')
		with zipfile.ZipFile(jb / 'plugins/php/lib/php.jar', 'w') as zf:
			zf.writestr('META-INF/plugin.xml', '<idea-plugin><id>com.jetbrains.php</id><extensions><localInspection shortName="PhpUndefinedMethodInspection"/></extensions></idea-plugin>')
		prof = base / 'dfediuk.xml'
		prof.write_text('<profile version="1.0"><inspection_tool class="PhpUndefinedMethodInspection" enabled="true" level="WARNING"/></profile>', encoding='utf-8')
		df_jar = base / 'df-idea.jar'
		with zipfile.ZipFile(df_jar, 'w') as zf:
			zf.writestr('META-INF/plugin.xml', '<idea-plugin><id>df.idea</id></idea-plugin>')
		return {'df_idea_jar': df_jar, 'inspect_bat': ibat, 'plugins_dir': jb / 'plugins', 'profile_xml': prof}
	# 2026-12-31
	# "Filter canonical mage2pro false positives in IdeaInspectionReportParser":
	# https://github.com/dmitry-ai/harness/issues/1473
	# @used-by :meth:`T200.t7()`
	@classmethod
	def _seed_fp_case(cls, base: Path, wt: Path) -> Path:
		plug, lib = (wt / 'Plugin/Model/Ctx.php', wt / 'Eav/lib/o.php')
		for p in (plug, lib):
			p.parent.mkdir(parents=True, exist_ok=True)
		plug.write_text(cls._PHP + 'class Ctx {\n\tfunction beforeRun(Sb $sb, int $x):array {return [];}\n\tfunction afterRun($sb):void {}\n}\n', encoding='utf-8')
		lib.write_text(cls._PHP + '/**\n * @used-by Sharapov\\Cabinetsbay\\Setup\\InstallData::install()\n/** @used-by Acme\\Missing\\Helper::run() */\n * @param MissingClass $x\n * @see MissingSee::m()\nfunction helper(Sb $sb):void {\n\tnew MissingExec();\n}\n', encoding='utf-8')
		out = base / 'fp-out'
		out.mkdir(parents=True, exist_ok=True)
		(out / '.descriptions.xml').write_text('<inspections/>', encoding='utf-8')
		p_url, l_url = (f'file://{plug.as_posix()}', f'file://{lib.as_posix()}')
		rows = ((p_url, 3, 'PhpUnusedParameterInspection', "Unused parameter 'sb'"), (p_url, 3, 'PhpUnusedParameterInspection', "Unused parameter 'x'"), (p_url, 4, 'PhpUnusedParameterInspection', 'Unused parameter `sb`'), (l_url, 3, 'PhpUndefinedNamespaceInspection', 'Undefined namespace Sharapov'), (l_url, 4, 'PhpUndefinedClassInspection', 'Undefined class Helper'), (l_url, 5, 'PhpUndefinedClassInspection', 'Undefined class MissingClass'), (l_url, 6, 'PhpUndefinedClassInspection', 'Undefined class MissingSee'), (l_url, 7, 'PhpUnusedParameterInspection', "Unused parameter 'sb'"), (l_url, 8, 'PhpUndefinedClassInspection', 'Undefined class MissingExec'), (l_url, 8, 'PhpUndefinedMethodInspection', 'Undefined method run'))
		xml = ''.join((f'<problem><file>{u}</file><line>{ln}</line><problem_class id="{iid}" severity="WARNING">{iid}</problem_class><description>{d}</description></problem>' for u, ln, iid, d in rows))
		(out / 'all.xml').write_text(f'<problems>{xml}</problems>', encoding='utf-8')
		return out
	# 2026-12-31
	# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
	# https://github.com/dmitry-ai/harness/issues/1442
	# @used-by :meth:`T200.t5()`
	@staticmethod
	def _seed_prob_dir(base: Path) -> Path:
		out = base / 'prob-out'
		out.mkdir(parents=True, exist_ok=True)
		(out / '.descriptions.xml').write_text('<inspections/>', encoding='utf-8')
		(out / 'PhpUndefinedMethodInspection.xml').write_text('<problems><problem><file>file://$df.m$/app/Foo.php</file><line>3</line><problem_class severity="WARNING">Method not found</problem_class><description>bad</description></problem></problems>', encoding='utf-8')
		return out
	# 2026-12-31
	# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
	# https://github.com/dmitry-ai/harness/issues/1442
	# @used-by :meth:`T200.t3()`
	@classmethod
	def _seed_second_pkg(cls, base: Path, m_root: Path) -> Path:
		m2, wt2 = (m_root / 'vendor/mage2pro/moip', base / 'wt-moip')
		for root, val in ((m2, '0'), (wt2, '1')):
			root.mkdir(parents=True, exist_ok=True)
			(root / 'composer.json').write_text(json.dumps({'name': 'mage2pro/moip', 'type': 'magento2-module'}), encoding='utf-8')
			(root / 'Method.php').write_text(cls._PHP + f'class Method {{ function m():int {{return {val};}} }}', encoding='utf-8')
		return wt2
if '__main__' == __name__:
	unittest.main()