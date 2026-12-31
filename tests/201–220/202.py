# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Apps.Magento.Common.CleanCoreReferenceProvider import CleanCoreReferenceProvider
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.WinAdaptationCatalog import WinAdaptationCatalog
from Df.Apps.Magento.Sync.CoreBaselineStager import CoreBaselineStager
from Df.Apps.Magento.Sync.MagentoSnapshotReconciler import MagentoSnapshotReconciler
from Df.Apps.Magento.Sync.SnapshotPullRequest import SnapshotPullRequest
from Df.Harness.Config.AtomicWriter import AtomicWriter
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
# 2026-12-31
# "Guard TranscriptSpanReader handle registration against BaseException leaks":
# https://github.com/dmitry-ai/harness/issues/1468
from Df.Harness.Hook.TranscriptSpanReader import TranscriptSpanReader
# 2026-12-31
# "Persist SuiteProfiler JSON output atomically via dfh_replace_bytes":
# https://github.com/dmitry-ai/harness/issues/1461
from Df.Harness.Perf.SuiteProfiler import SuiteProfiler
# 2026-12-31
# "Persist SuiteWorker JSON output atomically via dfh_replace_bytes":
# https://github.com/dmitry-ai/harness/issues/1462
from Df.Harness.Perf.SuiteWorker import SuiteWorker
# 2026-12-31
# "Persist TimesheetBuilder JSON reports atomically via dfh_replace_bytes":
# https://github.com/dmitry-ai/harness/issues/1464
from Df.Harness.Perf.TimesheetBuilder import TimesheetBuilder
from Df.Harness.Perf.TimesheetCommon import TimesheetCommon
from Df.Harness.lib import storage
# 2026-12-31
# "Make dfh_rewrite_json_file atomic in lib/project.py": https://github.com/dmitry-ai/harness/issues/1466
from Df.Harness.lib.project import dfh_rewrite_json_file
# 2026-12-31
# "Make rule_splitter persistence atomic with BaseException rollback":
# https://github.com/dmitry-ai/harness/issues/1467
from Df.Harness.lib.rule_splitter import dfh_split_rules
import atexit
import io
import json
import os
import shutil
import tarfile
import tempfile
import unittest
# 2026-12-31
# "Route Magento sync store writes through atomic fsync streams":
# https://github.com/dmitry-ai/harness/issues/1460
class T202(unittest.TestCase):
	_TMP = Path(tempfile.mkdtemp(prefix='df_t202_')).resolve()
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-31
	# "Route Magento sync store writes through atomic fsync streams":
	# https://github.com/dmitry-ai/harness/issues/1460
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		d = self._TMP / 't1'
		dst = d / 'sub/out.bin'
		seen_chunks: list[int] = []
		storage.dfh_replace_stream(dst, io.BytesIO(b'hello world'), on_chunk=lambda c: seen_chunks.append(len(c)), chunk_size=5)
		self.assertEqual((b'hello world', [5, 5, 1]), (dst.read_bytes(), seen_chunks))
		# @used-by :meth:`T202.t1()`
		def _boom(chunk: bytes) -> None:
			if chunk:
				raise ValueError('budget boom')
		with self.assertRaises(ValueError):
			storage.dfh_replace_stream(dst, io.BytesIO(b'corrupted'), on_chunk=_boom, chunk_size=4)
		self.assertEqual((b'hello world', ['out.bin']), (dst.read_bytes(), sorted((p.name for p in dst.parent.iterdir()))))
		with patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '0'}), patch('Df.Harness.Config.AtomicWriter.os.fsync') as m_sync:
			storage.dfh_replace_stream(dst, io.BytesIO(b'synced'))
		self.assertEqual((b'synced', 1), (dst.read_bytes(), m_sync.call_count))
	# 2026-12-31
	# "Route Magento sync store writes through atomic fsync streams":
	# https://github.com/dmitry-ai/harness/issues/1460
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		store, ref_root, cfg = self._seed_store(self._TMP / 't2')
		clean_get = self._php("$fileAbsolutePath = __DIR__ . '/' . $relativePath;\n")
		(ref_root / '2.4.7-p4/pub/get.php').write_text(clean_get, encoding='utf-8', newline='\n')
		(ref_root / '2.4.7-p4/lib/web/a.js').write_bytes(b'a\n')
		unsorted = '*\n!*/\n# 2026-12-31 Dmitrii Fediuk https://github.com/o/r/issues/2\n!/pub/get.php\n# 2026-12-31 Dmitrii Fediuk https://github.com/o/r/issues/1\n!/lib/web/a.js'
		(store / '.gitignore').write_text(unsorted, encoding='utf-8', newline='\n')
		seen, orig_init = ([], AtomicWriter.__init__)
		# @used-by :meth:`T202.t2()`
		def _spy(inst: AtomicWriter, path: str | Path, data: bytes, *, mode: str='replace') -> None:
			seen.append(Path(path).resolve())
			orig_init(inst, path, data, mode=mode)
		prov = CleanCoreReferenceProvider(store, config=cfg, local_versions_root=ref_root)
		with patch.object(AtomicWriter, '__init__', autospec=True, side_effect=_spy):
			res_win = WinAdaptationCatalog.apply_to_store(store, prov)
			res_st = CoreBaselineStager(store, cfg, reference_provider=prov, index_stage_fn=lambda _r, _e: (_ for _ in ()).throw(OSError('stage boom'))).stage_baseline(('lib/web/a.js',), sort_gitignore=True)
		self.assertTrue(['pub/get.php'] == res_win['applied'] and (not res_st['valid']) and unsorted == (store / '.gitignore').read_text(encoding='utf-8'))
		self.assertTrue((store / 'pub/get.php').resolve() in seen and 2 <= seen.count((store / '.gitignore').resolve()))
	# 2026-12-31
	# "Route Magento sync store writes through atomic fsync streams":
	# https://github.com/dmitry-ai/harness/issues/1460
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		store, ref_root, cfg = self._seed_store(self._TMP / 't3')
		root, clean_get = (store.parent, self._php("$fileAbsolutePath = __DIR__ . '/' . $relativePath;\n"))
		(ref_root / '2.4.7-p4/vendor/magento/module-email/Base.php').write_bytes(self._php('$b = 1;\n').encode('utf-8'))
		inv = {'core_version': '2.4.7-p4', 'junk_hits': [], 'large_files': [], 'secret_hits': [], 'top_level': []}
		tar_gz = self._make_tar_gz({'./composer.lock': (store / 'composer.lock').read_bytes(), './pub/get.php': clean_get.encode('utf-8')})
		tr = SshPosixTransport(ssh_exe='ssh', runner_fn=lambda a, input_text=None, timeout=60.0: SimpleNamespace(returncode=0, stdout=json.dumps(inv), stderr=''), stream_runner_fn=lambda a, input_bytes, on_chunk, timeout=60.0: (on_chunk(tar_gz), (0, '', False))[1])
		stream_paths, byte_paths = ([], [])
		orig_s, orig_b = (storage.dfh_replace_stream, storage.dfh_replace_bytes)
		# @used-by :meth:`T202.t3()`
		def _s_spy(path: Path, src, *, on_chunk=None, chunk_size: int=65536) -> None:
			stream_paths.append(Path(path).resolve())
			orig_s(path, src, on_chunk=on_chunk, chunk_size=chunk_size)
		# @used-by :meth:`T202.t3()`
		def _b_spy(path: Path, data: bytes) -> None:
			byte_paths.append(Path(path).resolve())
			orig_b(path, data)
		with patch('Df.Apps.Magento.Sync.MagentoSnapshotReconciler.dfh_replace_stream', side_effect=_s_spy), patch('Df.Apps.Magento.Sync.MagentoSnapshotReconciler.dfh_replace_bytes', side_effect=_b_spy):
			res = MagentoSnapshotReconciler(root, store_root=store, config=cfg, transport=tr, local_versions_root=ref_root).pull_snapshot('production', SnapshotPullRequest(dry_run=False, mode='delta', reconcile_gitignore=False))
		self.assertTrue(res['valid'] and 1 == res['seeded_files'] and (store / 'vendor/magento/module-email/Base.php').resolve() in stream_paths and (store / 'pub/get.php').resolve() in stream_paths and (store / 'pub/get.php').resolve() in byte_paths)
	# 2026-12-31
	# "Persist SuiteProfiler JSON output atomically via dfh_replace_bytes":
	# https://github.com/dmitry-ai/harness/issues/1461
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		out_f = (self._TMP / 't4/prof.json').resolve()
		seen, orig_init = ([], AtomicWriter.__init__)
		# @used-by :meth:`T202.t4()`
		def _spy(inst: AtomicWriter, path: str | Path, data: bytes, *, mode: str='replace') -> None:
			seen.append((Path(path).resolve(), data))
			orig_init(inst, path, data, mode=mode)
		args = SimpleNamespace(cprofile=False, cprofile_top=5, module=[], module_timeout=10.0, output=out_f, pattern='*.py', target=self._TMP, top=5, workers=1)
		with patch.object(SuiteProfiler, 'profile', return_value={'valid': True}), patch.object(AtomicWriter, '__init__', autospec=True, side_effect=_spy):
			rep = SuiteProfiler.run_cli(args)
		self.assertTrue(out_f.as_posix() == rep['output_file'] and [out_f] == [p for p, _ in seen] and json.loads(out_f.read_text(encoding='utf-8'))['valid'])
	# 2026-12-31
	# "Persist SuiteWorker JSON output atomically via dfh_replace_bytes":
	# https://github.com/dmitry-ai/harness/issues/1462
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		out_f = (self._TMP / 't5/worker.json').resolve()
		seen, orig_init = ([], AtomicWriter.__init__)
		# @used-by :meth:`T202.t5()`
		def _spy(inst: AtomicWriter, path: str | Path, data: bytes, *, mode: str='replace') -> None:
			seen.append((Path(path).resolve(), data))
			orig_init(inst, path, data, mode=mode)
		with patch.object(SuiteWorker, 'run', return_value={'file': 'x.py', 'tests_run': 1}), patch.object(AtomicWriter, '__init__', autospec=True, side_effect=_spy):
			rc = SuiteWorker.main([str(self._TMP / 'x.py'), str(self._TMP), str(out_f), '0'])
		self.assertTrue(0 == rc and [out_f] == [p for p, _ in seen] and 1 == json.loads(out_f.read_text(encoding='utf-8'))['tests_run'])
	# 2026-12-31
	# "Persist TimesheetBuilder JSON reports atomically via dfh_replace_bytes":
	# https://github.com/dmitry-ai/harness/issues/1464
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		out_f = (self._TMP / 't6/ts.json').resolve()
		seen, orig_init = ([], AtomicWriter.__init__)
		# @used-by :meth:`T202.t6()`
		def _spy(inst: AtomicWriter, path: str | Path, data: bytes, *, mode: str='replace') -> None:
			seen.append((Path(path).resolve(), data))
			orig_init(inst, path, data, mode=mode)
		src = {'conversation_id': 'c1', 'summary_db': None, 'trace_path': self._TMP / 't.jsonl', 'turn_start_step': None}
		args = SimpleNamespace(conversation=None, instance=None, journal_step=None, output=out_f, platform=None, project=None, summary_db=None, top_gaps=5, trace=None, turn_end_step=None, turn_start_step=None)
		with patch.object(TimesheetCommon, 'resolve_trace_source', return_value=src), patch.object(TimesheetBuilder, 'build', return_value={'valid': True}), patch.object(AtomicWriter, '__init__', autospec=True, side_effect=_spy):
			rep = TimesheetBuilder.run_cli(args)
		self.assertTrue(out_f.as_posix() == rep['output_file'] and [out_f] == [p for p, _ in seen] and json.loads(out_f.read_text(encoding='utf-8'))['valid'])
	# 2026-12-31
	# "Make dfh_rewrite_json_file atomic in lib/project.py":
	# https://github.com/dmitry-ai/harness/issues/1466
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		d = self._TMP / 't7'
		d.mkdir(parents=True, exist_ok=True)
		src = (d / 'state.json').resolve()
		src.write_text('{"keep": "/old/x", "path": "/old/a"}\n', encoding='utf-8', newline='\n')
		seen, orig_init = ([], AtomicWriter.__init__)
		# @used-by :meth:`T202.t7()`
		def _spy(inst: AtomicWriter, path: str | Path, data: bytes, *, mode: str='replace') -> None:
			seen.append((Path(path).resolve(), data))
			orig_init(inst, path, data, mode=mode)
		with patch.object(AtomicWriter, '__init__', autospec=True, side_effect=_spy):
			ok = dfh_rewrite_json_file(src, [('/old', '/new')], preserve_keys=('keep',))
			missing = dfh_rewrite_json_file(d / 'missing.json', [('/old', '/new')])
		doc = json.loads(src.read_text(encoding='utf-8'))
		self.assertTrue(ok and (not missing) and [src] == [p for p, _ in seen] and '/old/x' == doc['keep'] and '/new/a' == doc['path'])
	# 2026-12-31
	# "Make rule_splitter persistence atomic with BaseException rollback":
	# https://github.com/dmitry-ai/harness/issues/1467
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		d = self._TMP / 't8'
		d.mkdir(parents=True, exist_ok=True)
		src = (d / '90-project.md').resolve()
		orig_txt = '---\ntrigger: always_on\n---\n\n# Project\nBase\n\n# Deploy\nRun steps\n'
		src.write_text(orig_txt, encoding='utf-8', newline='\n')
		seen, orig_init = ([], AtomicWriter.__init__)
		# @used-by :meth:`T202.t8()`
		def _spy(inst: AtomicWriter, path: str | Path, data: bytes, *, mode: str='replace') -> None:
			seen.append(Path(path).resolve())
			orig_init(inst, path, data, mode=mode)
		with patch.object(AtomicWriter, '__init__', autospec=True, side_effect=_spy):
			ok = dfh_split_rules(d, max_bytes=10, force=True)
		self.assertTrue(ok and src in seen and (d / '91-deploy.md').resolve() in seen)
		(d / '91-deploy.md').unlink()
		src.write_text(orig_txt, encoding='utf-8', newline='\n')
		with patch('Df.Harness.lib.rule_splitter._write_updated_project_map', side_effect=KeyboardInterrupt('abort')), self.assertRaises(KeyboardInterrupt):
			dfh_split_rules(d, max_bytes=10, force=True)
		self.assertTrue((not (d / '91-deploy.md').exists()) and orig_txt == src.read_text(encoding='utf-8'))
		with patch('Df.Harness.lib.rule_splitter.dfh_replace_bytes', side_effect=[None, OSError('map'), OSError('rb')]), self.assertRaises(OSError) as cm:
			dfh_split_rules(d, max_bytes=10, force=True)
		self.assertTrue(any(('rollback restore failed' in n for n in getattr(cm.exception, '__notes__', ()))))
	# 2026-12-31
	# "Make rule_splitter persistence atomic with BaseException rollback":
	# https://github.com/dmitry-ai/harness/issues/1467
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		d = self._TMP / 't9'
		d.mkdir(parents=True, exist_ok=True)
		src, mod_f = ((d / '90-project.md').resolve(), (d / '91-deploy.md').resolve())
		orig_raw = b'---\r\ntrigger: always_on\r\n---\r\n\r\n# Project\r\nBase\r\n\r\n# Deploy\r\nRun steps\r\n'
		src.write_bytes(orig_raw)
		self.assertTrue(dfh_split_rules(d, max_bytes=10, force=True) and (b'\r' not in mod_f.read_bytes()) and (b'\r' not in src.read_bytes()))
		mod_f.unlink()
		src.write_bytes(orig_raw)
		orig_rep = storage.dfh_replace_bytes
		with patch('Df.Harness.lib.rule_splitter.dfh_replace_bytes', side_effect=lambda p, b: (orig_rep(p, b), (_ for _ in ()).throw(KeyboardInterrupt('mid'))) if p == mod_f else orig_rep(p, b)), self.assertRaises(KeyboardInterrupt):
			dfh_split_rules(d, max_bytes=10, force=True)
		self.assertTrue((not mod_f.exists()) and orig_raw == src.read_bytes())
	# 2026-12-31
	# "Guard TranscriptSpanReader handle registration against BaseException leaks":
	# https://github.com/dmitry-ai/harness/issues/1468
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		src = self._TMP / 't10.jsonl'
		src.write_bytes(b'{"a":1}\n')
		opened, real_open, n = ([], open, [0])
		class _Key:
			# @used-by :meth:`T202.t10()`
			def __hash__(self) -> int:
				n[0] += 1
				if 1 < n[0]:
					raise KeyboardInterrupt('pool boom')
				return 1
		# @used-by :meth:`T202.t10()`
		def _spy_open(p: Path, mode: str='r'):
			fh = real_open(p, mode)
			opened.append(fh)
			return fh
		with TranscriptSpanReader.session(), patch('Df.Harness.Hook.TranscriptSpanReader.os.path.normcase', return_value=_Key()), patch('builtins.open', side_effect=_spy_open), self.assertRaises(KeyboardInterrupt):
			TranscriptSpanReader.get_session_handle(src)
		self.assertTrue(1 == len(opened) and opened[0].closed)
	# 2026-12-31
	# "Route Magento sync store writes through atomic fsync streams":
	# https://github.com/dmitry-ai/harness/issues/1460
	# @used-by :meth:`T202.t3()`
	@staticmethod
	def _make_tar_gz(files: dict[str, bytes]) -> bytes:
		buf = io.BytesIO()
		with tarfile.open(fileobj=buf, mode='w:gz') as tf:
			for name, data in files.items():
				info = tarfile.TarInfo(name=name)
				info.size = len(data)
				tf.addfile(info, io.BytesIO(data))
		return buf.getvalue()
	# 2026-12-31
	# "Route Magento sync store writes through atomic fsync streams":
	# https://github.com/dmitry-ai/harness/issues/1460
	# @used-by :meth:`T202.t2()`
	# @used-by :meth:`T202.t3()`
	@staticmethod
	def _php(body: str) -> str:
		return '<' + '?php\n' + body
	# 2026-12-31
	# "Route Magento sync store writes through atomic fsync streams":
	# https://github.com/dmitry-ai/harness/issues/1460
	# @used-by :meth:`T202.t2()`
	# @used-by :meth:`T202.t3()`
	@staticmethod
	def _seed_store(root: Path) -> tuple[Path, Path, MagentoProjectConfig]:
		store, ref_root = (root / 'store', root / 'm2v')
		ref_v = ref_root / '2.4.7-p4'
		for d in (root / 'ꘖ/apps/magento', store / 'lib/web', store / 'pub', store / 'vendor/magento/module-email', ref_v / 'lib/web', ref_v / 'pub', ref_v / 'vendor/magento/module-email'):
			d.mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/apps/magento/config.json').write_text(json.dumps({'default_branch': 'main', 'owned_modules': {'ngp/core': {'scope': 'dedicated'}}, 'reference_policy': {'local_versions_root_var': 'M2_VERSIONS_ROOT'}, 'schema_version': 1}), encoding='utf-8')
		(root / 'ꘖ/environments.json').write_text(json.dumps({'environments': {'local': {'kind': 'local', 'root_dir': store.as_posix(), 'url': 'http://localhost.com:2266'}, 'production': {'confinement_prefix': '/home/u/site/html', 'kind': 'remote', 'requires_receipt_from': ['local'], 'root_dir': '/home/u/site/html', 'ssh_target': 'u@host', 'verify_urls': ['https://example.com/']}}, 'schema_version': 1}), encoding='utf-8')
		lock = json.dumps({'packages': [{'name': 'magento/product-community-edition', 'version': '2.4.7-p4'}, {'name': 'magento/module-email', 'version': '101.0.0'}]})
		(store / 'composer.lock').write_text(lock, encoding='utf-8')
		(ref_v / 'composer.lock').write_text(lock, encoding='utf-8')
		return (store, ref_root, MagentoProjectConfig.load(root))
