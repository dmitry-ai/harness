# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Core.Codec.FileUriCodec import FileUriCodec
from Df.Harness.Receipt.HermeticTestFirewall import HermeticTestFirewall
from Df.Harness.Receipt.PerTestDurationPlugin import PerTestDurationPlugin
from Df.Harness.TestRunner.UnittestDurationRunner import UnittestDurationRunner
import conftest
import io
import os
import socket
import sqlite3
import sys
import tempfile
import unittest
# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
class T18(unittest.TestCase):
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`T18.t13()`
	# @used-by :meth:`T18.t14()`
	# @used-by :meth:`T18.t15()`
	# @used-by :meth:`T18.t16()`
	# @used-by :meth:`T18.t4()`
	# @used-by :meth:`T18.t5()`
	# @used-by :meth:`T18.t6()`
	# @used-by :meth:`T18.t7()`
	# @used-by :meth:`T18.t8()`
	@staticmethod
	def _mk_dirs(base: Path) -> tuple[Path, Path, Path]:
		allow, prot, other = (base / 'allow', base / 'prot', base / 'other')
		tuple((d.mkdir(parents=True, exist_ok=True) for d in (allow, prot, other)))
		return (allow, prot, other)
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`T18.t13()`
	# @used-by :meth:`T18.t14()`
	# @used-by :meth:`T18.t6()`
	# @used-by :meth:`T18.t7()`
	@staticmethod
	def _seed_db(db_path: Path) -> Path:
		conn = sqlite3.connect(str(db_path))
		conn.executescript('PRAGMA synchronous=OFF;CREATE TABLE items(v INT);INSERT INTO items VALUES(42)')
		conn.commit()
		conn.close()
		return db_path
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertEqual('C:\\a\\b.db', FileUriCodec.decode_file_uri('file:///C:\\a\\b.db'))
		self.assertEqual('C:\\a\\b.db', FileUriCodec.decode_file_uri('file:/C:\\a\\b.db'))
		self.assertEqual('C:\\a\\b.db', FileUriCodec.decode_file_uri('file://localhost/C:\\a\\b.db'))
		self.assertEqual('C:\\a\\b.db', FileUriCodec.decode_file_uri('file:///C:%5Ca%5Cb.db'))
		self.assertEqual('C:/a/b.db', FileUriCodec.decode_file_uri('file:///C:/a/b.db'))
		self.assertEqual('C:\\a\\b.db', FileUriCodec.strip_win_extended_prefix('\\\\?\\C:\\a\\b.db'))
		self.assertEqual('\\\\127.0.0.1\\c$\\b.db', FileUriCodec.strip_win_extended_prefix('\\\\?\\UNC\\127.0.0.1\\c$\\b.db'))
		self.assertEqual('\\\\127.0.0.1\\c$\\b.db', FileUriCodec.strip_win_extended_prefix('\\\\?\\unc\\127.0.0.1\\c$\\b.db'))
		for keep in ('\\\\?\\GLOBALROOT\\Device\\X', '\\\\?\\Volume{1}\\x', '\\\\?\\C:', '\\\\.\\C:\\x'):
			self.assertEqual(keep, FileUriCodec.strip_win_extended_prefix(keep))
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with HermeticTestFirewall.suspended(), tempfile.TemporaryDirectory() as td:
			self.assertFalse(HermeticTestFirewall.is_armed())
			sys.dont_write_bytecode = False
			fw = HermeticTestFirewall(allowed_roots=(td,))
			with patch.object(sys, 'addaudithook', wraps=sys.addaudithook) as m_add:
				with fw:
					self.assertTrue(HermeticTestFirewall.is_armed() and sys.dont_write_bytecode)
				self.assertFalse(HermeticTestFirewall.is_armed() or sys.dont_write_bytecode)
				with fw:
					with fw:
						self.assertTrue(HermeticTestFirewall.is_armed())
					self.assertTrue(HermeticTestFirewall.is_armed())
				self.assertLessEqual(m_add.call_count, 1)
			with self.assertRaises(ValueError):
				with fw:
					raise ValueError('boom')
			self.assertFalse(HermeticTestFirewall.is_armed() or sys.dont_write_bytecode)
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with HermeticTestFirewall.suspended(), tempfile.TemporaryDirectory() as td:
			fw = HermeticTestFirewall(allowed_roots=(td,))
			events = (('subprocess.Popen', ('cmd', None, None, None)), ('os.system', ('echo 1',)), ('os.spawn', (0, 'cmd', (), ())), ('os.exec', ('cmd', (), ())), ('os.fork', ()), ('os.forkpty', ()), ('os.posix_spawn', ('cmd', (), ())), ('os.startfile', ('x', None)), ('_winapi.CreateProcess', ('cmd', '', None)), ('webbrowser.open', ('https://example.com',)), ('socket.sendmsg', (None, None)))
			with fw:
				for ev, args in events:
					with self.assertRaisesRegex(RuntimeError, 'HERMETIC_TEST_VIOLATION'):
						sys.audit(ev, *args)
				sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
				try:
					for fn in (lambda: sock.connect(('127.0.0.1', 9)), lambda: sock.bind(('127.0.0.1', 0)), lambda: sock.sendto(b'x', ('127.0.0.1', 9))):
						with self.assertRaisesRegex(RuntimeError, 'HERMETIC_TEST_VIOLATION'):
							fn()
				finally:
					sock.close()
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with HermeticTestFirewall.suspended(), tempfile.TemporaryDirectory() as td:
			allow, prot, other = T18._mk_dirs(Path(td).resolve())
			sub_allow, sub_prot, prot_f = (prot / 'ok_sub', allow / 'bad_sub', prot / 'r.txt')
			tuple((d.mkdir() for d in (sub_allow, sub_prot)))
			prot_f.write_text('hi', encoding='utf-8')
			with HermeticTestFirewall(allowed_roots=(allow, sub_allow), protected_roots=(prot, sub_prot)):
				self.assertEqual('hi', prot_f.read_text(encoding='utf-8'))
				with open(os.devnull, 'w', encoding='utf-8') as dn:
					dn.write('ok')
				(allow / 'a.txt').write_text('1', encoding='utf-8')
				(sub_allow / 'b.txt').write_text('2', encoding='utf-8')
				for bad in (prot / 'w.txt', other / 'w.txt', sub_prot / 'w.txt'):
					with self.assertRaisesRegex(RuntimeError, 'HERMETIC_TEST_VIOLATION'):
						io.open(bad, 'w', encoding='utf-8')
				with self.assertRaisesRegex(RuntimeError, 'HERMETIC_TEST_VIOLATION'):
					os.open(str(prot_f), os.O_WRONLY)
				os.close(os.open(str(prot_f), os.O_RDONLY))
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with HermeticTestFirewall.suspended(), tempfile.TemporaryDirectory() as td:
			allow, prot, _ = T18._mk_dirs(Path(td).resolve())
			with HermeticTestFirewall(allowed_roots=(allow,), protected_roots=(allow,)):
				with self.assertRaisesRegex(RuntimeError, 'HERMETIC_TEST_VIOLATION'):
					(allow / 'tie.txt').write_text('x', encoding='utf-8')
			with HermeticTestFirewall(allowed_roots=(allow,), protected_roots=(prot,)):
				f1, f2, f3 = (allow / 'f1', allow / 'f2', allow / 'f3')
				f1.write_text('abc', encoding='utf-8')
				for op in (lambda: os.truncate(f1, 1), lambda: os.chmod(f1, 0o666), lambda: os.utime(f1, None), lambda: os.link(f1, f2), lambda: os.rename(f2, f3), lambda: os.remove(f3), lambda: os.mkdir(allow / 'd1'), lambda: os.rmdir(allow / 'd1')):
					op()
				for ev, args in (('os.remove', ('rel.txt', 3)), ('os.mkdir', ('d', 0o755, 3)), ('os.rename', ('a', 'b', 3, -1)), ('os.symlink', ('t', str(prot / 'lnk'), -1)), ('os.link', (str(prot / 's'), str(allow / 'd'), -1, -1))):
					with self.assertRaisesRegex(RuntimeError, 'HERMETIC_TEST_VIOLATION'):
						sys.audit(ev, *args)
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with HermeticTestFirewall.suspended(), tempfile.TemporaryDirectory() as td:
			allow, prot, _ = T18._mk_dirs(Path(td).resolve())
			p_db, a_db = (T18._seed_db(prot / 'p.db'), allow / 'a.db')
			with HermeticTestFirewall(allowed_roots=(allow,), protected_roots=(prot,)):
				for mem in ('', ':memory:'):
					c_m = sqlite3.connect(mem)
					self.assertEqual([(1,)], c_m.execute('SELECT 1').fetchall())
					c_m.close()
				c_a = sqlite3.connect(str(a_db))
				c_a.execute('CREATE TABLE t (x INT)')
				c_a.close()
				c_ro = sqlite3.connect(f'{p_db.as_uri()}?mode=ro', uri=True)
				self.assertEqual([(42,)], c_ro.execute('SELECT v FROM items').fetchall())
				self.assertEqual([(1,)], c_ro.execute('PRAGMA query_only').fetchall())
				with self.assertRaises(sqlite3.DatabaseError):
					c_ro.execute('PRAGMA query_only = OFF')
				with self.assertRaises(sqlite3.OperationalError):
					c_ro.execute('CREATE TABLE z (x INT)')
				c_ro.close()
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with HermeticTestFirewall.suspended(), tempfile.TemporaryDirectory() as td:
			allow, prot, _ = T18._mk_dirs(Path(td).resolve())
			p_db = T18._seed_db(prot / 'p.db')
			s_p = str(p_db)
			bad_uris = (s_p, f'file:///{s_p}', f'file:/{s_p}', f'file://localhost/{s_p}', f"file:///{s_p.replace(chr(92), '%5C')}", f'{p_db.as_uri()}?mode=ro+', f'{p_db.as_uri()}?mode=ro&mode=rwc', f'{p_db.as_uri()}?mode=ro;mode=rwc', f'{p_db.as_uri()}?mode=ro%00', f'{p_db.as_uri()}?mo\tde=ro', f'{p_db.as_uri()}?m\node=ro', f'{p_db.as_uri()}?m\rode=ro', f'FILE://{p_db.as_uri()[7:]}?mode=ro', 'file:p.db?mode=ro', 'file://127.0.0.1/c$/p.db')
			win_uris = (f'\\\\.\\{s_p}', '\\\\?\\unc\\127.0.0.1\\c$\\p.db', '\\\\?\\GLOBALROOT\\Device\\X', '\\\\?\\Volume{1}\\p.db', '\\\\?\\C:')
			orig_cwd = os.getcwd()
			try:
				with HermeticTestFirewall(allowed_roots=(allow,), protected_roots=(prot,)):
					for cwd, uris in ((prot, bad_uris), (allow, win_uris)):
						os.chdir(cwd)
						for bad in uris:
							with self.assertRaisesRegex(RuntimeError, 'HERMETIC_TEST_VIOLATION'):
								sqlite3.connect(bad, uri=bad.startswith('file:'))
					with self.assertRaisesRegex(RuntimeError, 'HERMETIC_TEST_VIOLATION'):
						sqlite3.Connection(s_p)
			finally:
				os.chdir(orig_cwd)
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with HermeticTestFirewall.suspended(), tempfile.TemporaryDirectory() as td:
			allow, prot, _ = T18._mk_dirs(Path(td).resolve())
			p_db, a_db = (prot / 'p.db', allow / 'a.db')
			with HermeticTestFirewall(allowed_roots=(allow,), protected_roots=(prot,)):
				conn = sqlite3.connect(':memory:')
				try:
					with self.assertRaises(sqlite3.DatabaseError):
						conn.execute(f"ATTACH DATABASE '{p_db.as_posix()}' AS bad")
					with self.assertRaises(sqlite3.DatabaseError):
						conn.execute('ATTACH DATABASE ? AS bad_param', (str(p_db),))
					conn.execute(f"ATTACH DATABASE '{a_db.as_posix()}' AS ok_db")
					conn.execute("ATTACH DATABASE ':memory:' AS mem2")
				finally:
					conn.close()
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with HermeticTestFirewall.suspended(), tempfile.TemporaryDirectory() as td:
			meta = Path(td).resolve() / 'meta'
			wt, main_repo = (meta / '\ua616/data/worktrees/wt1', meta / '\u2c0f/\u227b/\u2655/\u26ef')
			(wt / 'tests').mkdir(parents=True)
			(main_repo / '.git/worktrees/wt1').mkdir(parents=True)
			(main_repo / '.git/worktrees/wt1/commondir').write_text('../..\n', encoding='utf-8')
			(wt / '.git').write_text(f"gitdir: {(main_repo / '.git/worktrees/wt1').as_posix()}\n", encoding='utf-8')
			sdir, cdir, extra = (wt / 'shards', wt / 'cov', wt / 'extra')
			tuple((d.mkdir() for d in (sdir, cdir, extra)))
			env = {PerTestDurationPlugin.SHARDS_DIR_ENV: str(sdir), 'HARNESS_DIFF_COV_DIR': str(cdir), 'HARNESS_TEST_ALLOWED_WRITE_ROOTS': str(extra)}
			with patch.dict(os.environ, env), HermeticTestFirewall.for_tests_dir(wt / 'tests'):
				tuple(((d / 'ok').write_text('1', encoding='utf-8') for d in (sdir, cdir, extra)))
				for bad in (wt / 'x', main_repo / 'x', meta / 'x'):
					with self.assertRaisesRegex(RuntimeError, 'HERMETIC_TEST_VIOLATION'):
						bad.write_text('no', encoding='utf-8')
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with HermeticTestFirewall.suspended(), tempfile.TemporaryDirectory() as td:
			tdir = Path(td).resolve() / 'tests'
			tdir.mkdir()
			seen_h: list[bool] = []
			fake_pt = SimpleNamespace(hookimpl=lambda **kw: (seen_h.append(bool(kw.get('hookwrapper'))) or (lambda fn: fn)))
			for pt_mod, exp_h in ((None, []), (fake_pt, [True])):
				with patch.dict(sys.modules, {'pytest': pt_mod}):
					pl = HermeticTestFirewall.create_pytest_plugin(tdir)
					self.assertEqual(exp_h, seen_h)
					gen = pl.pytest_runtest_protocol(None, None)
					next(gen)
					self.assertTrue(HermeticTestFirewall.is_armed())
					self.assertRaises(StopIteration, next, gen)
					self.assertFalse(HermeticTestFirewall.is_armed())
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with HermeticTestFirewall.suspended(), tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			root, log_f = (base / 'repo', base / 'hooks.log')
			tdir, sdir = (root / 'tests', base / 'shards')
			(tdir / '1\u201320').mkdir(parents=True)
			mod_p = tdir / '1\u201320/9.py'
			rec = f"open({str(log_f)!r}, 'a', encoding='utf-8').write(str(HermeticTestFirewall.is_armed()) + '\\n')"
			mod_p.write_text(f"from pathlib import Path\nfrom Df.Harness.Receipt.HermeticTestFirewall import HermeticTestFirewall\nimport unittest\ndef setUpModule():\n\t{rec}\ndef tearDownModule():\n\t{rec}\nclass T9(unittest.TestCase):\n\t@classmethod\n\tdef setUpClass(cls):\n\t\t{rec}\n\t@classmethod\n\tdef tearDownClass(cls):\n\t\t{rec}\n\tdef t1(self):\n\t\t(Path(__file__).resolve().parents[2] / 'leak.txt').write_text('no', encoding='utf-8')\n\tdef t2(self):\n\t\tself.assertTrue(True)\n", encoding='utf-8')
			rc_mod = UnittestDurationRunner.run_module(mod_p, tdir, failfast=False, shards_dir=sdir, perf_counter_fn=lambda: 1.0)
			self.assertEqual((1, ['True', 'True', 'True', 'True']), (rc_mod, log_f.read_text(encoding='utf-8').splitlines()))
			self.assertTrue((not (root / 'leak.txt').exists()) and any(sdir.glob('*.json')))
			self.assertEqual(0, UnittestDurationRunner.run_nodeids(tdir, ['tests/1\u201320/9.py::T9::t2'], shards_dir=sdir, perf_counter_fn=lambda: 1.0))
			self.assertFalse(HermeticTestFirewall.is_armed())
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		with HermeticTestFirewall.suspended(), tempfile.TemporaryDirectory() as td:
			allow, prot = (Path(td).resolve() / 'allow', Path(td).resolve() / 'prot')
			tuple((d.mkdir() for d in (allow, prot)))
			real_rp = os.path.realpath
			lnk_f, lnk_d = (allow / 'lnk_f', allow / 'lnk_d')
			fake_rp = lambda p: str(prot / 'secret.txt') if str(p).rstrip('\\/') == str(lnk_f) else (str(prot) if str(p).rstrip('\\/') == str(lnk_d) else real_rp(p))
			with patch.object(os.path, 'realpath', side_effect=fake_rp), HermeticTestFirewall(allowed_roots=(allow,), protected_roots=(prot,)):
				with self.assertRaisesRegex(RuntimeError, 'HERMETIC_TEST_VIOLATION'):
					sys.audit('open', str(lnk_f), 'w', os.O_WRONLY)
				sys.audit('os.remove', str(lnk_f), -1)
				with self.assertRaisesRegex(RuntimeError, 'HERMETIC_TEST_VIOLATION'):
					sys.audit('os.remove', str(lnk_d / 'secret.txt'), -1)
			regs: list[str] = []
			fake_pm = SimpleNamespace(hasplugin=lambda n: n in regs, register=lambda _p, name: regs.append(name))
			with patch.dict(os.environ, {'HARNESS_RECEIPT_SUPPRESS': '1'}):
				conftest.pytest_configure(SimpleNamespace(pluginmanager=fake_pm))
			self.assertIn('df_harness_hermetic_firewall', regs)
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		with HermeticTestFirewall.suspended(), tempfile.TemporaryDirectory() as td:
			allow, prot, _ = T18._mk_dirs(Path(td).resolve())
			p_db = T18._seed_db(prot / 'p.db')
			conn = sqlite3.connect(str(p_db))
			try:
				with HermeticTestFirewall(allowed_roots=(allow,), protected_roots=(prot,)):
					disp = HermeticTestFirewall._HermeticTestFirewall__audit
					tuple((disp(e, a) for e, a in (('open', (str(allow / 'x.txt'), 'w', os.O_WRONLY)), ('os.mkdir', (str(allow / 'd'), 0o755, -1)), ('os.rmdir', (str(allow), -1)), ('sqlite3.connect', (f'{p_db.as_uri()}?mode=ro',)), ('sqlite3.connect/handle', (conn,)))))
					self.assertEqual([(1,)], conn.execute('PRAGMA query_only').fetchall())
					with self.assertRaises(sqlite3.DatabaseError):
						conn.execute(f"ATTACH DATABASE '{(prot / 'other.db').as_posix()}' AS bad")
			finally:
				conn.close()
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		with HermeticTestFirewall.suspended(), tempfile.TemporaryDirectory() as td:
			allow, prot, _ = T18._mk_dirs(Path(td).resolve())
			errs = iter((sqlite3.ProgrammingError('not init'), sqlite3.OperationalError('locked')))
			flaky_cls = type('_FlakyConn', (sqlite3.Connection,), {'execute': lambda s, sql, *a, **kw: (_ for _ in ()).throw(e) if None is not (e := next(errs, None)) else sqlite3.Connection.execute(s, sql, *a, **kw)})
			boom_cls = type('_BoomConn', (sqlite3.Connection,), {'execute': lambda s, sql, *a, **kw: (_ for _ in ()).throw(sqlite3.OperationalError('qo fail')) if 'query_only' in sql else sqlite3.Connection.execute(s, sql, *a, **kw)})
			conns = (sqlite3.connect(':memory:', factory=flaky_cls), sqlite3.connect(str(T18._seed_db(prot / 'p.db')), factory=boom_cls))
			prev_p = lambda *_a: None
			sys.setprofile(prev_p)
			try:
				with HermeticTestFirewall(allowed_roots=(allow,), protected_roots=(prot,)):
					for c in conns:
						HermeticTestFirewall._HermeticTestFirewall__audit('sqlite3.connect/handle', (c,))
						with self.assertRaises(sqlite3.DatabaseError):
							c.execute('SELECT 1')
					self.assertIs(prev_p, sys.getprofile())
			finally:
				sys.setprofile(None)
				tuple((c.close() for c in conns))
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		with HermeticTestFirewall.suspended(), tempfile.TemporaryDirectory() as td:
			allow, prot, _ = T18._mk_dirs(Path(td).resolve())
			tdir, sub, d_rm = (allow / 'tests', allow / 'sub', allow / 'rm_d')
			tuple((d.mkdir() for d in (tdir, sub, d_rm)))
			fw1, rp_cache = (HermeticTestFirewall.for_tests_dir(tdir), HermeticTestFirewall._HermeticTestFirewall__RP_CACHE)
			same_fw = fw1 is HermeticTestFirewall.for_tests_dir(tdir)
			with patch.dict(os.environ, {'HARNESS_TEST_ALLOWED_WRITE_ROOTS': str(sub)}):
				self.assertTrue(same_fw and fw1 is not HermeticTestFirewall.for_tests_dir(tdir))
			with HermeticTestFirewall(allowed_roots=(allow,), protected_roots=(prot,)):
				for d in (d_rm, sub):
					(d / 'a.tmp').write_text('x', encoding='utf-8')
					os.replace(d / 'a.tmp', d / 'a.txt')
					os.remove(d / 'a.txt')
				self.assertTrue(str(sub) in rp_cache and str(d_rm) in rp_cache)
				self.assertRaisesRegex(RuntimeError, 'HERMETIC_TEST_VIOLATION', open, f'{sub}{os.sep}..{os.sep}..{os.sep}prot{os.sep}x.txt', 'w')
				os.rmdir(d_rm)
				self.assertTrue(str(d_rm) not in rp_cache and str(sub) in rp_cache)
				sys.audit('os.symlink', str(sub), str(allow / 'lnk'), -1)
				self.assertEqual({}, rp_cache)
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		with HermeticTestFirewall.suspended(), tempfile.TemporaryDirectory() as td:
			allow, prot, _ = T18._mk_dirs(Path(td).resolve())
			sub_p, d_dot, drv, orig_cwd = (allow / 'bad_sub', allow / 'dot_d', os.path.splitdrive(str(prot))[0], os.getcwd())
			tuple((d.mkdir() for d in (sub_p, d_dot)))
			try:
				os.chdir(prot)
				with HermeticTestFirewall(allowed_roots=(f'{drv}{os.sep}',), protected_roots=(prot,)):
					sys.audit('os.remove', f'{drv}{os.sep}top_probe', -1)
					if drv:
						self.assertRaisesRegex(RuntimeError, 'HERMETIC_TEST_VIOLATION', sys.audit, 'os.remove', f'{drv}secret.txt', -1)
			finally:
				os.chdir(orig_cwd)
			with HermeticTestFirewall(allowed_roots=(allow,), protected_roots=(sub_p,)):
				(d_dot / 'f').write_text('1', encoding='utf-8')
				os.remove(d_dot / 'f')
				for bad in (f'{sub_p}.', f'{sub_p} ', f'{sub_p}:ads'):
					self.assertRaisesRegex(RuntimeError, 'HERMETIC_TEST_VIOLATION', sys.audit, 'os.rmdir', bad, -1)
				sys.audit('os.rmdir', f'{d_dot}.', -1)
				self.assertNotIn(str(d_dot), HermeticTestFirewall._HermeticTestFirewall__RP_CACHE)