# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Completion.CompactionHashVerifier import CompactionHashVerifier
from Df.Harness.Gate.RuleReadWindowStore import RuleReadWindowStore
from Df.Harness.Git.GlobalIgnoreSyncer import GlobalIgnoreSyncer
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Migrate import V3ProjectAuditor as _aud_mod
from Df.Harness.Migrate.V3ProjectAuditor import V3ProjectAuditor
from Df.Harness.Migrate.V3ProjectMigrator import V3ProjectMigrator
from Df.Harness.Perf import HookTimingLogRepository as _htl_mod
from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
from Df.Harness.Runtime.LauncherRenderer import LauncherRenderer
from Df.Harness.Runtime.SnapshotPromoter import SnapshotPromoter
from Df.Harness.lib.cli_registry_defs import REGISTRY, dfh_ensure_builtin_plugins
from Df.Harness.lib.path_schema import dfh_is_app_only_project_json
from Df.Harness.lib.request_binding import dfh_completion_project_id, dfh_native_project_id, dfh_text_project_id
from Df.Harness.lib.runtime_snapshot_ops import dfh_runtime_store_dir
import json
import os
import tempfile
import unittest
# 2027-01-02
# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
# https://github.com/dmitry-ai/harness/issues/1691
class T260(unittest.TestCase):
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			plain = Path(tmp).resolve() / 'legacy_site'
			plain.mkdir()
			doc = plain / 'notes.md'
			doc.write_text('keep\n', encoding='utf-8')
			mt = doc.stat().st_mtime_ns
			res = V3ProjectMigrator(plain).run()
			self.assertFalse(res['valid'])
			self.assertIn('NON_HARNESS_DIR', res['error'])
			self.assertEqual(['notes.md'], [p.name for p in plain.iterdir()])
			self.assertEqual(mt, doc.stat().st_mtime_ns)
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			p = Path(tmp).resolve() / 'proj'
			for rel, txt in (('ꘖ/KB/Project.md', '# P\n'), ('ꘖ/.journal/seq.json', '{"n":1}\n'), ('ꘖ/project.json', '{"fs_version":2,"name":"p"}\n'), ('ꘖ/data/turns/tk1.json', '{"status":"delivered"}\n'), ('ꘖ/data/turns/c1-active-context.json', '{"conversation_id":"c1","turn_key":"tk1"}\n'), ('ꘖ/data/arch-reviews/index.json', '{"items":[]}\n'), ('ꘖ/data/arch-reviews/packages/p1.json', '{}\n'), ('ꘖ/data/phpstan-cache/c.bin', 'x'), ('ꘖ/data/idea-inspect/i.dat', 'y'), ('ꘖ/data/scratch/s.md', 'z')):
				fp = p / rel
				fp.parent.mkdir(parents=True, exist_ok=True)
				fp.write_text(txt, encoding='utf-8')
			res = V3ProjectMigrator(p).run()
			self.assertTrue(res['valid'] and res['migrated'] and (p / 'ꘖ/Ⰿ/♕/KB/Project.md').is_file() and (p / 'ꘖ/Ⰿ/♕/.journal/seq.json').is_file() and (p / 'ꘖ/Ⰿ/♕/turns/tk1.json').is_file() and (p / 'ꘖ/Ⰿ/♕/arch-reviews/index.json').is_file())
			self.assertTrue((p / 'ꘖ/Ⰿ/♙/phpstan/c.bin').is_file() and (p / 'ꘖ/Ⰿ/♙/idea-inspect/i.dat').is_file() and b'*\n' == (p / 'ꘖ/Ⰿ/♙/.gitignore').read_bytes())
			self.assertTrue((p / 'ꘖ/♺/active-turns/c1.json').is_file() and (p / 'ꘖ/♺/scratch/s.md').is_file() and (p / 'ꘖ/♺/arch-reviews/packages/p1.json').is_file() and b'*\n' == (p / 'ꘖ/♺/.gitignore').read_bytes())
			self.assertTrue((not (p / 'ꘖ/data').exists()) and (not (p / 'ꘖ/KB').exists()) and 3 == json.loads((p / 'ꘖ/Ⰿ/♕/project.json').read_text(encoding='utf-8'))['fs_version'] and 3 == json.loads((p / 'ꘖ/Ⰿ/♕/.v3-layout.json').read_text(encoding='utf-8'))['version'])
			aud = V3ProjectAuditor(p).audit()
			self.assertTrue(aud['valid'] and 3 == aud['version'] and [] == aud['issues'])
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			p = Path(tmp).resolve() / 'p3'
			for rel, txt in (('🕮/Notes.md', '[a](../ꘖ/KB/Project.md) [b](ꘖ/KB/Project.md)\n'), ('ꘖ/KB/Evidence/a.md', '[n](../../../🕮/Notes.md)\n'), ('ꙮ/≺/1–20/1.md', '[j](../ꘖ/KB/Project.md)\n'), ('ꘖ/data/turns/tk-o.json', json.dumps({'prepared': {'response_file': f'{p.as_posix()}/ꘖ/data/scratch/ans.md'}, 'status': 'open', 'turns_dir': f'{p.as_posix()}/ꘖ/data/turns'}) + '\n')):
				fp = p / rel
				fp.parent.mkdir(parents=True, exist_ok=True)
				fp.write_text(txt, encoding='utf-8')
			j_before = (p / 'ꙮ/≺/1–20/1.md').read_bytes()
			res = V3ProjectMigrator(p).run()
			self.assertTrue(res['valid'] and j_before == (p / 'ꙮ/≺/1–20/1.md').read_bytes())
			self.assertEqual('[a](../ꘖ/Ⰿ/♕/KB/Project.md) [b](ꘖ/Ⰿ/♕/KB/Project.md)\n', (p / '🕮/Notes.md').read_text(encoding='utf-8'))
			self.assertEqual('[n](../../../../../🕮/Notes.md)\n', (p / 'ꘖ/Ⰿ/♕/KB/Evidence/a.md').read_text(encoding='utf-8'))
			td = json.loads((p / 'ꘖ/Ⰿ/♕/turns/tk-o.json').read_text(encoding='utf-8'))
			self.assertTrue(td['turns_dir'].endswith('/ꘖ/Ⰿ/♕/turns') and td['prepared']['response_file'].endswith('/ꘖ/♺/scratch/ans.md'))
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			p = Path(tmp).resolve() / 'v1p'
			for rel, txt in (('_/ꘖ/KB/Project.md', '# V1\n'), ('_/ꘖ/project.json', '{"fs_version":1}\n'), ('_/ꘖ/data/turns/t1.json', '{"status":"delivered"}\n')):
				fp = p / rel
				fp.parent.mkdir(parents=True, exist_ok=True)
				fp.write_text(txt, encoding='utf-8')
			r1 = V3ProjectMigrator(p).run()
			r2 = V3ProjectMigrator(p).run()
			self.assertTrue(r1['valid'] and r1['migrated'] and (not (p / '_/ꘖ').exists()) and (p / 'ꘖ/Ⰿ/♕/KB/Project.md').is_file())
			self.assertTrue(r2['valid'] and r2.get('already_v3') and (not r2['migrated']))
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			p = Path(tmp).resolve() / 'rb'
			for rel, txt in (('ꘖ/KB/Project.md', '# RB\n'), ('ꘖ/data/turns/t1.json', '{"status":"delivered"}\n')):
				fp = p / rel
				fp.parent.mkdir(parents=True, exist_ok=True)
				fp.write_text(txt, encoding='utf-8')
			wb = lambda dst, data: (_ for _ in ()).throw(OSError('disk full')) if '.v3-layout.json' == dst.name else dst.write_bytes(data)
			res = V3ProjectMigrator(p, write_bytes_fn=wb).run()
			self.assertTrue((not res['valid']) and res.get('rolled_back') and (p / 'ꘖ/KB/Project.md').is_file() and (p / 'ꘖ/data/turns/t1.json').is_file() and (not (p / 'ꘖ/Ⰿ/♕/.v3-layout.json').is_file()))
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			p = Path(tmp).resolve() / 'gp'
			(p / '.git').mkdir(parents=True)
			for rel, txt in (('ꘖ/KB/Project.md', '# G\n'), ('ꘖ/data/phpstan-cache/c.bin', 'x')):
				fp = p / rel
				fp.parent.mkdir(parents=True, exist_ok=True)
				fp.write_text(txt, encoding='utf-8')
			calls: list[list[str]] = []
			rr = lambda a, check=False: SimpleNamespace(returncode=0, stdout=f'{p.as_posix()}\n'.encode() if 'rev-parse' == a[0] else (f'{a[-1]}/f\n'.encode() if 'ls-files' == a[0] and ('ꘖ/KB' in a or 'ꘖ/data/phpstan-cache' in a) else b''))
			gx = lambda _r, *a: (calls.append(list(a)), (p / a[2]).parent.mkdir(parents=True, exist_ok=True) if 'mv' == a[0] else None, (p / a[1]).rename(p / a[2]) if 'mv' == a[0] else None, SimpleNamespace(returncode=0, stderr='', stdout=''))[-1]
			with patch.object(RepoGate, 'run_read', side_effect=rr), patch.object(GlobalIgnoreSyncer, 'sync_project_gitignore', return_value={'valid': True}):
				res = V3ProjectMigrator(p, git_exec_fn=gx).run()
			self.assertTrue(res['valid'] and any((['mv', 'ꘖ/KB'] == c[:2] for c in calls)) and any((['rm', '-r', '--cached'] == c[:3] for c in calls)))
			with patch.object(RepoGate, 'run_read', side_effect=lambda a, check=False: SimpleNamespace(returncode=0, stdout=f'{p.as_posix()}\n'.encode() if 'rev-parse' == a[0] else ('ꘖ/Ⰿ/♙/phpstan/c.bin\n'.encode() if 'ls-files' == a[0] and 'ꘖ/Ⰿ/♙' in a else b''))):
				bad = V3ProjectAuditor(p).audit()
			self.assertTrue((not bad['valid']) and any(('TRACKED_IGNORED_CONTOUR' in x for x in bad['issues'])))
		dfh_ensure_builtin_plugins(target_cmd='migrate-v3')
		self.assertTrue('migrate-v3' in REGISTRY and 'audit-v3' in REGISTRY)
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			base = Path(tmp).resolve()
			p1, p2, pdir = (base / 'p one', base / 'p2', base / 'ag/projects')
			for d in (p1 / 'ꘖ/Ⰿ/♕', p2 / 'ꘖ/data', pdir):
				d.mkdir(parents=True)
			(pdir / 'a.json').write_text(json.dumps({'projectResources': {'resources': [{'folderUri': f"file:///{p1.as_posix().replace(' ', '%20')}"}]}}), encoding='utf-8')
			reg = SimpleNamespace(overlay_discovery_globs=(), overlay_discovery_roots=(), resolved_variables={'P2': p2.as_posix()})
			with patch.object(_aud_mod, 'dfh_load_registry', return_value=reg), patch.object(_aud_mod, 'dfh_platform_instances', return_value={'A0': {'system_paths': {'projects_dir': pdir.as_posix()}}}):
				found = V3ProjectAuditor.discover_projects()
		self.assertEqual(sorted([p1.resolve(), p2.resolve()], key=lambda x: x.as_posix().casefold()), found)
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			v1 = Path(tmp).resolve() / 'v1_links'
			for rel, txt in (('🕮/Ref.md', '[v1](../_/ꘖ/KB/Project.md)\n'), ('_/ꘖ/KB/Evidence/a.md', '[r](../../../../🕮/Ref.md)\n'), ('_/ꘖ/data/turns/t1.json', json.dumps({'lease': f'{v1.as_posix()}/_/ꘖ/data/repo-leases/a.json', 'pkg': f'{v1.as_posix()}/_/ꘖ/data/arch-reviews/packages/p.json', 'status': 'open', 'turns_dir': f'{v1.as_posix()}/_/ꘖ/data/turns'}) + '\n'), ('_/ꘖ/data/repo-leases/a.json', '{}'), ('_/ꘖ/data/browser-locks/b.lock', ''), ('_/ꘖ/data/grounding-cache.json', '{}'), ('_/ꘖ/data/http-index.json', '{}')):
				fp = v1 / rel
				fp.parent.mkdir(parents=True, exist_ok=True)
				fp.write_text(txt, encoding='utf-8')
			self.assertTrue(V3ProjectMigrator(v1).run()['valid'] and '[v1](../ꘖ/Ⰿ/♕/KB/Project.md)\n' == (v1 / '🕮/Ref.md').read_text(encoding='utf-8') and '[r](../../../../../🕮/Ref.md)\n' == (v1 / 'ꘖ/Ⰿ/♕/KB/Evidence/a.md').read_text(encoding='utf-8'))
			td = json.loads((v1 / 'ꘖ/Ⰿ/♕/turns/t1.json').read_text(encoding='utf-8'))
			self.assertTrue(td['lease'].endswith('/ꘖ/♺/leases/a.json') and td['pkg'].endswith('/ꘖ/♺/arch-reviews/packages/p.json') and (v1 / 'ꘖ/♺/leases/a.json').is_file() and (v1 / 'ꘖ/♺/locks/browser/b.lock').is_file() and (v1 / 'ꘖ/Ⰿ/♙/grounding-cache.json').is_file() and (v1 / 'ꘖ/Ⰿ/♙/http-index.json').is_file())
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			p = Path(tmp).resolve() / 'r_git'
			(p / '.git').mkdir(parents=True)
			(p / '.gitignore').write_text('orig\n', encoding='utf-8')
			(p / 'ꘖ/data/phpstan-cache').mkdir(parents=True)
			(p / 'ꘖ/data/phpstan-cache/c.bin').write_text('x', encoding='utf-8')
			calls: list[list[str]] = []
			rr = lambda a, check=False: SimpleNamespace(returncode=0, stdout=f'{p.as_posix()}\n'.encode() if 'rev-parse' == a[0] else (f'{a[-1]}/f\n'.encode() if 'ls-files' == a[0] and 'ꘖ/data/phpstan-cache' in a else b''))
			gx = lambda _r, *a: (calls.append(list(a)), SimpleNamespace(returncode=0, stderr='', stdout=''))[-1]
			wb = lambda dst, data: (_ for _ in ()).throw(OSError('disk full')) if '.v3-layout.json' == dst.name else dst.write_bytes(data)
			with patch.object(RepoGate, 'run_read', side_effect=rr), patch.object(GlobalIgnoreSyncer, 'sync_project_gitignore', side_effect=lambda r: (r / '.gitignore').write_text('mut\n', encoding='utf-8') and {'valid': True}):
				rb = V3ProjectMigrator(p, git_exec_fn=gx, write_bytes_fn=wb).run()
			self.assertTrue((not rb['valid']) and rb.get('rolled_back') and 'orig\n' == (p / '.gitignore').read_text(encoding='utf-8') and any((['reset', 'HEAD', '--', 'ꘖ/data/phpstan-cache'] == c for c in calls)))
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			p = Path(tmp).resolve() / 'cli_p'
			(p / 'ꘖ/KB').mkdir(parents=True)
			(p / 'ꘖ/KB/Project.md').write_text('# C\n', encoding='utf-8')
			m_res = V3ProjectMigrator.exec_cli(SimpleNamespace(project=p))
			a_one = V3ProjectAuditor.exec_cli(SimpleNamespace(all=False, project=p))
			with patch.object(V3ProjectAuditor, 'discover_projects', return_value=[p]):
				a_all = V3ProjectAuditor.exec_cli(SimpleNamespace(all=True, project=p))
		self.assertTrue(m_res['valid'] and a_one['valid'] and a_all['valid'] and 1 == a_all['v3_count'])
	# 2027-01-02
	# "Route runtime-snapshots and hook timings to dfh_local_dir_for with legacy current.json bridge (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1692
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t11(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve() / 'hm'
			prim, stg, leg = (root / 'Ⰿ/≻/♕/⛯', root / 'ꘖ/Ⰿ/♙/runtime-snapshots/.staging-1', root / 'ꘖ/data/runtime-snapshots')
			for d in (prim, root / 'ꘖ/Ⰿ/♕', stg / 'scripts', leg):
				d.mkdir(parents=True)
			(root / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			want = (root / 'ꘖ/Ⰿ/♙/runtime-snapshots').resolve()
			self.assertEqual(want, dfh_runtime_store_dir(prim))
			self.assertIn(want.as_posix(), LauncherRenderer(prim).run())
			with patch.dict(os.environ, {'HARNESS_RUNTIME_STORE': ''}), patch.object(_htl_mod, 'dfh_var_value', return_value=prim.as_posix()):
				self.assertEqual(want, HookTimingLogRepository().log_path().parent)
			res = SnapshotPromoter(prim, configure_repo_hooks=False).activate_staged({'commit_sha': 'abc123', 'staging_dir': stg.as_posix(), 'store_dir': want.as_posix()})
			self.assertTrue(res['valid'] and 'abc123' == json.loads((want / 'current.json').read_text(encoding='utf-8'))['current'] and 'abc123' == json.loads((leg / 'current.json').read_text(encoding='utf-8'))['current'])
	# 2027-01-02
	# "Treat V3 layout-only project.json as non-Upwork in dfh_is_app_only_project_json":
	# https://github.com/dmitry-ai/harness/issues/1693
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t12(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			base = Path(tmp).resolve()
			v3_only, up_v3, empty_j = (base / 'v3_only', base / 'up_v3', base / 'empty_j')
			for p, doc in ((v3_only, {'fs_version': 3}), (up_v3, {'fs_version': 3, 'job_id': '~022'}), (empty_j, {})):
				q = p / 'ꘖ/Ⰿ/♕'
				q.mkdir(parents=True)
				(q / '.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
				(q / 'project.json').write_text(json.dumps(doc), encoding='utf-8')
			(v3_only / 'ꘖ/Ⰿ/♕/text-project.json').write_text(json.dumps({'id': dfh_text_project_id(v3_only), 'kind': 'client_text_workspace', 'project_root': v3_only.as_posix(), 'schema_version': 1}), encoding='utf-8')
			self.assertEqual((True, False, False), (dfh_is_app_only_project_json(v3_only / 'ꘖ/Ⰿ/♕/project.json'), dfh_is_app_only_project_json(up_v3 / 'ꘖ/Ⰿ/♕/project.json'), dfh_is_app_only_project_json(empty_j / 'ꘖ/Ⰿ/♕/project.json')))
			self.assertTrue(dfh_completion_project_id(v3_only).startswith('text-') and dfh_native_project_id(v3_only).startswith('text-') and '~022' == dfh_native_project_id(up_v3))
	# 2027-01-02
	# "Route V3 compaction and rule read-digests to ꘖ/♺/turns/read-digests (Slice R2)":
	# https://github.com/dmitry-ai/harness/issues/1698
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t13(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			root, leg = (Path(tmp).resolve() / 'v3p', Path(tmp).resolve() / 'v2p')
			v3_t, leg_t, doc = (root / 'ꘖ/Ⰿ/♕/turns', leg / 'ꘖ/data/turns', root / 'a.txt')
			for d in (v3_t, leg_t):
				d.mkdir(parents=True)
			(root / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			doc.write_text('hello\n', encoding='utf-8')
			self.assertTrue(CompactionHashVerifier.record_pre_read_digest(doc, {'conversationId': 'cid-1', 'cwd': str(root)}))
			self.assertTrue((root / 'ꘖ/♺/turns/read-digests/cid-1.json').is_file() and b'*\n' == (root / 'ꘖ/♺/.gitignore').read_bytes() and (not (root / 'ꘖ/data').exists()) and (not (v3_t / 'read-digests').exists()))
			rec = CompactionHashVerifier.build_recovery_receipt(root, 'tk1', {'evicted_unreread_files': ['a.txt'], 'pre_checkpoint_read_files': ['a.txt']}, True, 'r', lambda: 'now', conversation_id='cid-1', turns_dir=v3_t)
			self.assertIn('a.txt', rec['file_hashes'])
			rw = RuleReadWindowStore(v3_t, 'tk-1')
			self.assertTrue(rw.record_reads(('CODE-1',), watermark=1) and rw.has_read('CODE-1', watermark=1) and (root / 'ꘖ/♺/turns/read-digests/tk-1-rules.json').is_file())
			self.assertEqual(leg_t / 'read-digests', CompactionHashVerifier.read_digests_dir(leg_t))
	# 2027-01-02
	# "Resolve V3 parent turns directory for ꘖ/♺/worktrees in ExecutionReceiptRepository (Slice R3)":
	# https://github.com/dmitry-ai/harness/issues/1699
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t14(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			base = Path(tmp).resolve()
			v3p, v2p = (base / 'v3', base / 'v2')
			v3_wt, v3_t = (v3p / 'ꘖ/♺/worktrees/w1/scripts', v3p / 'ꘖ/Ⰿ/♕/turns')
			v2_wt, v2_t = (v2p / 'ꘖ/data/worktrees/w2/scripts', v2p / 'ꘖ/data/turns')
			for d in (v3_wt, v3_t, v2_wt, v2_t):
				d.mkdir(parents=True)
			(v3p / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			with patch('Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.issue_target_for_path', return_value=None):
				self.assertEqual(v3_t, ExecutionReceiptRepository.resolve_turns_dir(v3_wt, env={}))
				self.assertEqual(v2_t, ExecutionReceiptRepository.resolve_turns_dir(v2_wt, env={}))
				(v3p / 'ꘖ/Ⰿ/♕/.v3-layout.json').unlink()
				self.assertIsNone(ExecutionReceiptRepository.resolve_turns_dir(v3_wt, env={}))
