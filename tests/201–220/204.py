# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Apps.Magento.Aspect.MagentoCoreReuseCheck import MagentoCoreReuseCheck
from Df.Apps.Magento.Aspect.MagentoModuleMirrorCompatCheck import MagentoModuleMirrorCompatCheck
from Df.Apps.Magento.Aspect.MagentoPhpDocStyleCheck import MagentoPhpDocStyleCheck
from Df.Apps.Magento.Aspect.PhpDiAbiCompatibilityCheck import PhpDiAbiCompatibilityCheck
from Df.Apps.Magento.Aspect.PhpTestHygieneCheck import PhpTestHygieneCheck
from Df.Apps.Magento.Common.AuthorExemplarCatalog import AuthorExemplarCatalog
# 2027-01-01
# "Prevent CoreHelperCatalog.resolve_core_root from escaping tempfile.gettempdir()":
# https://github.com/dmitry-ai/harness/issues/1616
from Df.Apps.Magento.Common.CoreHelperCatalog import CoreHelperCatalog
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Harness.Arch.ArchReportContract import ARCH_FINDING_CLASSES
from Df.Harness.Arch.PreflightSourceGuards import PreflightSourceGuards
from Df.Harness.Arch.PrePrepareStaticGate import PrePrepareStaticGate
from Df.Harness.Arch.ReviewContextEnricher import ReviewContextEnricher
from Df.Harness.Arch.ReviewInputProjector import ReviewInputProjector
# 2026-12-31 "Unwrap Markdown-fenced JSON verdicts with SHA-256 verification":
# https://github.com/dmitry-ai/harness/issues/1580
from Df.Harness.Arch.ReviewStore import ReviewStore
from Df.Harness.Arch.ReviewValidator import ReviewValidator
from Df.Harness.Arch.VerdictDecoder import VerdictDecoder
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.StagedGates import StagedGates
from Df.Harness.Tdd.Enforcement import Enforcement
# 2026-12-31 "Unwrap Markdown-fenced JSON verdicts with SHA-256 verification":
# https://github.com/dmitry-ai/harness/issues/1580
import hashlib
import importlib
import json
import tempfile
import unittest
# 2026-12-31
# "Add test-file Tier-0 checks and author_style_divergence to arch-auditor":
# https://github.com/dmitry-ai/harness/issues/1463
# @used-by pytest
class T204(unittest.TestCase):
	_WARM = (MagentoCoreReuseCheck, MagentoModuleMirrorCompatCheck, MagentoPhpDocStyleCheck, PhpDiAbiCompatibilityCheck, PhpTestHygieneCheck, StagedGates, *(importlib.import_module(s.module_path) for s in AspectCatalog.sub_registry(AspectCatalog.GIT_STAGED_ASPECT_IDS).all_specs() if s.module_path))
	# 2026-12-31
	# "Add test-file Tier-0 checks and author_style_divergence to arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t1(self) -> None:
		self.assertIn('author_style_divergence', ARCH_FINDING_CLASSES)
		self.assertIn('arch-2:author_style_divergence', ReviewValidator.CANONICAL_RULE_IDS)
		val = ReviewValidator()
		self.assertEqual([], val.validate(self._verdict('needs_changes'), package_rel='pkg.json', package_sha256='a' * 64))
		errs = val.validate(self._verdict('approved'), package_rel='pkg.json', package_sha256='a' * 64)
		self.assertTrue(any(('significant or critical' in e for e in errs)))
	# 2026-12-31
	# "Add test-file Tier-0 checks and author_style_divergence to arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t2(self) -> None:
		bad_php = '\n'.join(('<?php', 'spl_autoload_register(function():void {});', '$x = 1;', '$r = $x === 1;'))
		with tempfile.TemporaryDirectory() as td:
			root, repo = self._mk_magento_repo(Path(td), bad_php)
			# 2027-01-01
			# "Prevent CoreHelperCatalog.resolve_core_root from escaping tempfile.gettempdir()":
			# https://github.com/dmitry-ai/harness/issues/1616
			with patch.object(CoreHelperCatalog, 'load', side_effect=AssertionError('must not escape temp dir')), patch.object(ReviewContextEnricher, 'dirty_test_files', return_value=['Catalog/Test/Plugin/Image.php']), patch.object(GitBatchBlobReader, 'read_batch_text', return_value={}), patch.object(PreflightSourceGuards, 'resolve_policy', return_value=TurnAspectPolicy.empty()):
				errs = ReviewContextEnricher.check_modified_tests('code_diff', repo, root)
		self.assertTrue(errs)
		self.assertTrue(any(('TEST_STATIC_ASPECT_VIOLATION' in e for e in errs)))
	# 2026-12-31
	# "Add test-file Tier-0 checks and author_style_divergence to arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t3(self) -> None:
		big_test = '\n'.join(('<?php', *(['# x'] * 1200)))
		ex_src = '\n'.join(('<?php', 'final class Ex {}'))
		fake_ex = {'archetype': 'plugin', 'author_gold_tag': '11.6.6', 'core_root': '/core', 'exemplars': [{'content': ex_src, 'path': 'Catalog/Plugin/Ex.php'}], 'helpers': []}
		with tempfile.TemporaryDirectory() as td:
			_, repo = self._mk_magento_repo(Path(td), big_test)
			with patch.object(ReviewContextEnricher, 'dirty_test_files', return_value=[]), patch.object(AuthorExemplarCatalog, 'resolve_git_core_root', return_value=repo), patch.object(AuthorExemplarCatalog, 'exemplars_for', return_value=fake_ex):
				extras = ReviewContextEnricher.collect_extras('code_diff', repo, ['Catalog/Plugin/Image.php'])
		self.assertEqual(1, len(extras['companion_tests']))
		self.assertTrue(extras['companion_tests'][0]['truncated'])
		self.assertLessEqual(len(extras['companion_tests'][0]['content']), ReviewContextEnricher.MAX_EXCERPT_CHARS)
		self.assertEqual('11.6.6', extras['author_exemplars'][0]['author_gold_tag'])
		self.assertEqual('Catalog/Plugin/Ex.php', extras['author_exemplars'][0]['exemplars'][0]['path'])
	# 2026-12-31
	# "Add test-file Tier-0 checks and author_style_divergence to arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t4(self) -> None:
		art = {'author_exemplars': [{'archetype': 'plugin', 'author_gold_tag': '11.6.6', 'exemplars': [{'content': 'A' * 3000, 'path': 'Catalog/Plugin/Ex.php', 'truncated': False}]}], 'companion_tests': [{'content': 'B' * 3000, 'path': 'Catalog/Test/Plugin/Image.php', 'truncated': False}]}
		merged = PrePrepareStaticGate.artifact_extras('code_diff', art)
		self.assertIn('companion_tests', merged)
		self.assertIn('author_exemplars', merged)
		with tempfile.TemporaryDirectory() as td:
			compact = ReviewInputProjector.project(Path(td), merged, full=False)
			full_proj = ReviewInputProjector.project(Path(td), merged, full=True)
		self.assertTrue(compact['companion_tests'][0]['truncated'])
		self.assertLessEqual(len(compact['companion_tests'][0]['content']), 2048)
		self.assertTrue(compact['author_exemplars'][0]['exemplars'][0]['truncated'])
		self.assertLessEqual(len(compact['author_exemplars'][0]['exemplars'][0]['content']), 2048)
		self.assertEqual(3000, len(full_proj['companion_tests'][0]['content']))
		self.assertEqual(3000, len(full_proj['author_exemplars'][0]['exemplars'][0]['content']))
	# 2026-12-31
	# "Add test-file Tier-0 checks and author_style_divergence to arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t5(self) -> None:
		bad_php = '\n'.join(('<?php', 'spl_autoload_register(function():void {});'))
		with tempfile.TemporaryDirectory() as td:
			root, repo = self._mk_magento_repo(Path(td), bad_php)
			self.assertEqual([], ReviewContextEnricher.check_modified_tests('design', repo, root))
			self.assertEqual({}, ReviewContextEnricher.collect_extras('design', repo, ['Catalog/Plugin/Image.php']))
			unr = TurnAspectPolicy(presets=frozenset({TurnAspectPolicy.UNRESTRICTED_PRESET}))
			with patch.object(ReviewContextEnricher, 'dirty_test_files', return_value=['Catalog/Test/Plugin/Image.php']), patch.object(Enforcement, 'git_head_text', return_value=None), patch.object(PreflightSourceGuards, 'resolve_policy', return_value=unr):
				self.assertEqual([], ReviewContextEnricher.check_modified_tests('code_diff', repo, root))
			plain = Path(td) / 'plain'
			(plain / 'tests').mkdir(parents=True)
			(plain / 'tests/t1.py').write_text('x = 1\n', encoding='utf-8')
			with patch.object(ReviewContextEnricher, 'dirty_test_files', return_value=['tests/t1.py']):
				ex = ReviewContextEnricher.collect_extras('code_diff', plain, ['src/a.py'])
			self.assertIn('companion_tests', ex)
			self.assertNotIn('author_exemplars', ex)
	# 2026-12-31
	# "Add test-file Tier-0 checks and author_style_divergence to arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			_, repo = self._mk_magento_repo(Path(td), '<?php\n')
			(repo / '.git/refs/heads').mkdir(parents=True, exist_ok=True)
			(repo / '.git/HEAD').write_text('ref: refs/heads/task\n', encoding='utf-8')
			(repo / '.git/refs/heads/task').write_text(('a' * 40) + '\n', encoding='utf-8')
			(repo / '.git/refs/heads/main').write_text(('b' * 40) + '\n', encoding='utf-8')
			fake_cp = SimpleNamespace(returncode=0, stdout='Catalog/Test/Plugin/Image.php\nCatalog/Plugin/Image.php\n')
			with patch('Df.Harness.Arch.ReviewContextEnricher.subprocess.run', return_value=fake_cp):
				self.assertEqual(['Catalog/Test/Plugin/Image.php'], ReviewContextEnricher.dirty_test_files(repo))
	# 2026-12-31
	# "Add test-file Tier-0 checks and author_style_divergence to arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t7(self) -> None:
		clean_php = '\n'.join(('<?php', 'namespace Df\\Catalog\\Test\\Plugin;', 'use Df\\Core\\TestCase as _P;', 'use PHPUnit\\Framework\\Attributes\\Test;', 'final class Image extends _P {', '\t/** @test */', '\t#[Test]', '\tfunction t01():void {self::assertTrue(1 === (int)true);}', '}'))
		with tempfile.TemporaryDirectory() as td:
			root, repo = self._mk_magento_repo(Path(td), clean_php)
			with patch.object(ReviewContextEnricher, 'dirty_test_files', return_value=['Catalog/Test/Plugin/Image.php']), patch.object(GitBatchBlobReader, 'read_batch_text', return_value={}), patch.object(PreflightSourceGuards, 'resolve_policy', return_value=TurnAspectPolicy.empty()):
				self.assertEqual([], ReviewContextEnricher.check_modified_tests('code_diff', repo, root))
	# 2026-12-31
	# "Add test-file Tier-0 checks and exemplar enrichment to arch-prepare":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t8(self) -> None:
		bad_php = '\n'.join(('<?php', 'spl_autoload_register(function():void {});', '$x = 1;', '$r = $x === 1;'))
		with tempfile.TemporaryDirectory() as td:
			root, repo = self._mk_magento_repo(Path(td), bad_php)
			(repo / '.git/refs/heads').mkdir(parents=True, exist_ok=True)
			(repo / '.git/HEAD').write_text('ref: refs/heads/task\n', encoding='utf-8')
			(repo / '.git/refs/heads/task').write_text(('a' * 40) + '\n', encoding='utf-8')
			(repo / '.git/refs/heads/main').write_text(('b' * 40) + '\n', encoding='utf-8')
			mb_cp = SimpleNamespace(returncode=0, stdout=('c' * 40) + '\n')
			with patch.object(ReviewContextEnricher, 'dirty_test_files', return_value=['Catalog/Test/Plugin/Image.php']) as m_dirty, patch('Df.Harness.Arch.ReviewContextEnricher.subprocess.run', return_value=mb_cp), patch.object(GitBatchBlobReader, 'read_batch_text', return_value={}), patch.object(Enforcement, 'git_head_text', return_value=bad_php), patch.object(PreflightSourceGuards, 'resolve_policy', return_value=TurnAspectPolicy.empty()):
				errs, _ = ReviewContextEnricher.evaluate_and_collect('code_diff', repo, ['Catalog/Plugin/Image.php'], root)
				self.assertTrue(any(('TEST_STATIC_ASPECT_VIOLATION' in e for e in errs)))
				self.assertEqual(1, m_dirty.call_count)
	# 2026-12-31
	# "Add test-file Tier-0 checks and exemplar enrichment to arch-prepare":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t9(self) -> None:
		fake_ex = {'archetype': 'plugin', 'author_gold_tag': '11.6.6', 'core_root': '/core', 'exemplars': [{'content': 'ok', 'path': 'Catalog/Plugin/Ex.php'}], 'helpers': []}
		with tempfile.TemporaryDirectory() as td:
			root, repo = self._mk_magento_repo(Path(td), '<?php\n')
			(root / 'ꘖ/data').mkdir(parents=True, exist_ok=True)
			with patch.object(ReviewContextEnricher, 'dirty_test_files', return_value=[]) as m_dirty, patch.object(AuthorExemplarCatalog, 'resolve_git_core_root', return_value=repo), patch.object(AuthorExemplarCatalog, 'exemplars_for', return_value=fake_ex) as m_ex:
				errs, extras = ReviewContextEnricher.evaluate_and_collect('code_diff', repo, ['Catalog/Plugin/Image.php'], root)
				self.assertEqual([], errs)
				self.assertEqual(1, m_dirty.call_count)
				self.assertEqual('magento-exemplar-cache', Path(m_ex.call_args.kwargs['cache_dir']).name)
				self.assertIn('author_exemplars', extras)
	# 2026-12-31 "Unwrap Markdown-fenced JSON verdicts with SHA-256 verification":
	# https://github.com/dmitry-ai/harness/issues/1580
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t10(self) -> None:
		raw = json.dumps(self._verdict('approved')).encode('utf-8')
		fenced = b'```json\n' + raw + b'\n```'
		fenced_sha = hashlib.sha256(fenced).hexdigest()
		self.assertEqual('approved', VerdictDecoder.parse_verdict_bytes(fenced)['result'])
		self.assertTrue(VerdictDecoder.matches_authenticated_digest(fenced, fenced_sha))
		self.assertTrue(VerdictDecoder.matches_authenticated_digest(raw, fenced_sha))
		self.assertFalse(VerdictDecoder.matches_authenticated_digest(raw + b' ', '0' * 64))
		with self.assertRaises(ValueError):
			VerdictDecoder.parse_verdict_bytes(b'```json\n[1, 2]\n```')
		with tempfile.TemporaryDirectory() as td:
			ev = Path(td) / 'ev.json'
			ev.write_text('{}', encoding='utf-8')
			proof = {'final_response_sha256': fenced_sha, 'review_inputs': []}
			with patch('agent_tools.metrics.verify_native_proof', return_value=proof):
				self.assertEqual(proof, ReviewStore.authenticate_report(Path(td), 'p', 'r', raw, 'pkg.json', native_evidence=ev, wait_timeout=0.0, platform=None, instance=None))
				with self.assertRaises(ValueError):
					ReviewStore.authenticate_report(Path(td), 'p', 'r', b'{"result":"tampered"}', 'pkg.json', native_evidence=ev, wait_timeout=0.0, platform=None, instance=None)
	# 2026-12-31
	# "Run Tier-0 StagedGates preflight on target modules in PrePrepareStaticGate":
	# https://github.com/dmitry-ai/harness/issues/1582
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t11(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / 'scripts').mkdir()
			(repo / 'scripts/demo.py').write_text("X = '\\u2c0f'\n", encoding='utf-8')
			with patch.object(PreflightSourceGuards, 'resolve_policy', return_value=TurnAspectPolicy.empty()):
				bad = PrePrepareStaticGate.check('code_diff', repo=repo, target_rels=['scripts/demo.py'], base_texts={'scripts/demo.py': None})
				self.assertFalse(bad['valid'])
				self.assertTrue(any(('PROD_STATIC_ASPECT_VIOLATION' in v and 'code1.literal_unicode' in v for v in bad['violations'])), bad['violations'])
				(repo / 'scripts/demo.py').write_text("X = 'Ⰿ'\n", encoding='utf-8')
				ok = PrePrepareStaticGate.check('code_diff', repo=repo, target_rels=['scripts/demo.py'], base_texts={'scripts/demo.py': None})
				self.assertTrue(ok['valid'], ok['violations'])
	# 2026-12-31
	# "Add test-file Tier-0 checks and author_style_divergence to arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :meth:`T204.t2()`
	# @used-by :meth:`T204.t3()`
	# @used-by :meth:`T204.t5()`
	# @used-by :meth:`T204.t6()`
	# @used-by :meth:`T204.t7()`
	# @used-by :meth:`T204.t8()`
	# @used-by :meth:`T204.t9()`
	@staticmethod
	def _mk_magento_repo(tmp: Path, test_php: str) -> tuple[Path, Path]:
		root = tmp / 'ws'
		(root / 'ꘖ').mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/project.json').write_text(json.dumps({'apps': ['magento']}), encoding='utf-8')
		repo = root / 'vendor/mage2pro/core'
		(repo / '.git').mkdir(parents=True, exist_ok=True)
		(repo / 'composer.json').write_text(json.dumps({'name': 'mage2pro/core', 'type': 'magento2-module'}), encoding='utf-8')
		(repo / 'Catalog/Plugin').mkdir(parents=True, exist_ok=True)
		(repo / 'Catalog/Plugin/Image.php').write_text('\n'.join(('<?php', 'final class Image {}')), encoding='utf-8')
		(repo / 'Catalog/Test/Plugin').mkdir(parents=True, exist_ok=True)
		(repo / 'Catalog/Test/Plugin/Image.php').write_text(test_php, encoding='utf-8')
		return (root, repo)
	# 2026-12-31
	# "Add test-file Tier-0 checks and author_style_divergence to arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1463
	# @used-by :meth:`T204.t1()`
	# @used-by :meth:`T204.t10()`
	@staticmethod
	def _verdict(result: str) -> dict:
		return {'findings': [{'description': 'Diverges from 11.6.6 plugin exemplar', 'id': 'F-1', 'rule_id': 'arch-2:author_style_divergence', 'severity': 'significant', 'status': 'open', 'symbol': 'Image::afterGet', 'target': 'Catalog/Plugin/Image.php', 'violation_class': 'author_style_divergence'}], 'package': 'pkg.json', 'package_sha256': 'a' * 64, 'pattern_checks': [{'category': 'Structural', 'evidence': 'Verified', 'outcome': 'grounded', 'overengineering_risk': 'low', 'participants_verified': True, 'pattern': 'Facade'}], 'result': result, 'review_mode': 'falsifier', 'schema_version': 1, 'summary': 'Audit summary'}
