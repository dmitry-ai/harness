# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Isolate live browser tests into tests/live tier with runner priority control": https://github.com/dmitry-ai/harness/issues/863
from __future__ import annotations
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import threading
import unittest
ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from Df.Harness.TestRunner.ProcessTree import ProcessTree
from Df.Harness.TestRunner.WorkerSemaphore import WorkerSemaphore
from Df.Harness.Text.Browser.ChromeExtensionInstaller import ChromeExtensionInstaller
from agent_tools.path_registry import load_registry
# 2026-12-24 "Install Harness extension with persisted profileDirectory across all Chrome profiles": https://github.com/dmitry-ai/harness/issues/901
_PING_SCRIPT = (
	"import {spawn} from 'node:child_process';"
	"const cfg=JSON.parse(process.env.HARNESS_PING_CFG||'{}');"
	"const child=spawn(cfg.chrome,cfg.args,{stdio:['ignore','ignore','ignore','pipe','pipe'],windowsHide:true});"
	'const w=child.stdio[3],r=child.stdio[4];'
	'let buf=Buffer.alloc(0),seq=0,closing=false;const pending=new Map();'
	'const rejectAll=err=>{for(const [,p] of pending){p.reject(err);}pending.clear();};'
	"const exitPromise=new Promise(resolve=>child.once('exit',(code,sig)=>{if(!closing)rejectAll(new Error(`Chrome exited early (${code}/${sig})`));resolve(code??0);}));"
	"child.on('error',err=>rejectAll(err));"
	"const fail=m=>{try{child.kill();}catch{}process.stderr.write(String(m)+'\\n');process.exit(1);};"
	"const timer=setTimeout(()=>fail('Timed out probing Harness ping over pipe'),25000);"
	"r.on('data',chunk=>{buf=Buffer.concat([buf,chunk]);let i;while((i=buf.indexOf(0))!==-1){const raw=buf.subarray(0,i).toString('utf8');buf=buf.subarray(i+1);if(!raw)continue;const msg=JSON.parse(raw);if(msg.id&&pending.has(msg.id)){const p=pending.get(msg.id);pending.delete(msg.id);if(msg.error)p.reject(new Error(JSON.stringify(msg.error)));else p.resolve(msg.result||{});}}});"
	"const send=(method,params={},sessionId)=>new Promise((resolve,reject)=>{if(child.exitCode!==null||child.signalCode!==null){reject(new Error('Chrome already exited'));return;}const id=++seq;pending.set(id,{resolve,reject});const msg=sessionId?{id,method,params,sessionId}:{id,method,params};w.write(JSON.stringify(msg)+'\\0');});"
	"(async()=>{try{const offUrl=`chrome-extension://${cfg.extId}/offscreen.html`;let offId=null;const dead=Date.now()+10000;while(Date.now()<dead){const tRes=await send('Target.getTargets',{});const hit=(tRes.targetInfos||[]).find(t=>t.url===offUrl);if(hit&&hit.targetId){offId=hit.targetId;break;}await new Promise(ok=>setTimeout(ok,50));}if(!offId)throw new Error('Harness offscreen target missing after restart');const {sessionId}=await send('Target.attachToTarget',{targetId:offId,flatten:true});let res=null;const pDead=Date.now()+5000;while(Date.now()<pDead){const ev=await send('Runtime.evaluate',{expression:\"typeof globalThis.__harnessBroker==='function'?globalThis.__harnessBroker({action:'ping'}):null\",awaitPromise:true,returnByValue:true},sessionId);if(ev&&ev.exceptionDetails)throw new Error(JSON.stringify(ev.exceptionDetails));const val=ev&&ev.result?ev.result.value:null;if(val&&val.ok){res=val;break;}await new Promise(ok=>setTimeout(ok,50));}closing=true;try{await send('Browser.close',{});}catch{}if(child.exitCode===null&&child.signalCode===null){await Promise.race([exitPromise,new Promise(ok=>setTimeout(ok,6000))]);}try{if(child.exitCode===null&&child.signalCode===null)child.kill();}catch{}clearTimeout(timer);process.stdout.write(JSON.stringify(res)+'\\n');process.exit(0);}catch(e){clearTimeout(timer);fail(e&&e.message?e.message:e);}})();"
)
# @used-by :meth:`LiveChromeExtensionInstallerTests.test_01_live_chrome_139_installs_persists_without_flags_and_preserves_sessions()`
def _start_probe_server() -> tuple[HTTPServer, int, list[tuple[str, dict[str, str]]]]:
	captured: list[tuple[str, dict[str, str]]] = []
	body = b'<!doctype html><html><body><pre id="out"></pre><script>document.getElementById("out").textContent=navigator.userAgent;</script></body></html>'
	class Handler(BaseHTTPRequestHandler):
		# @used-by :func:`_start_probe_server()`
		def do_GET(self) -> None:
			captured.append((self.path, {k.lower(): v for k, v in self.headers.items()}))
			self.send_response(200)
			self.send_header('Content-Type', 'text/html; charset=utf-8')
			self.send_header('Content-Length', str(len(body)))
			self.end_headers()
			self.wfile.write(body)
		# @used-by :func:`_start_probe_server()`
		def log_message(self, *_args) -> None:
			return None
	srv = HTTPServer(('127.0.0.1', 0), Handler)
	threading.Thread(target=srv.serve_forever, daemon=True).start()
	return (srv, srv.server_address[1], captured)
class LiveChromeExtensionInstallerTests(unittest.TestCase):
	# 2026-12-24 "Install Harness extension with persisted profileDirectory across all Chrome profiles": https://github.com/dmitry-ai/harness/issues/901
	# @used-by :meth:`LiveChromeExtensionInstallerTests._assert_persisted()`
	def _assert_harness_ping(self, chrome: Path, udd: Path, prof: str) -> None:
		from Df.Harness.lib.browser import dfh_node_binary
		from agent_tools.runtime import settings
		import os
		node = dfh_node_binary(settings())
		payload = {'args': ['--no-startup-window', '--no-first-run', '--no-default-browser-check', f'--user-data-dir={udd}', f'--profile-directory={prof}', '--remote-debugging-pipe'], 'chrome': str(chrome), 'extId': 'ijadacmfoiadhndncikfnnpcmhkfdbhf'}
		with WorkerSemaphore.browser_slot():
			proc = subprocess.run([node, '--input-type=module', '-e', _PING_SCRIPT], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=40, env={**os.environ, 'HARNESS_PING_CFG': json.dumps(payload)}, **ProcessTree.normal_popen_kwargs())
		self.assertEqual(0, proc.returncode, proc.stderr)
		ping = json.loads(proc.stdout.strip())
		self.assertTrue(ping['ok'], ping)
		self.assertEqual(prof, ping['profileDirectory'], ping)
	# @used-by :meth:`LiveChromeExtensionInstallerTests.test_01_live_chrome_139_installs_persists_without_flags_and_preserves_sessions()`
	def _assert_persisted(self, chrome: Path, udd: Path, port: int, captured: list[tuple[str, dict[str, str]]], expected_ua: str) -> None:
		# 2026-12-24 "Install Harness extension with persisted profileDirectory across all Chrome profiles": https://github.com/dmitry-ai/harness/issues/901
		for prof in ('Default', 'Profile 2'):
			sp = json.loads((udd / prof / 'Secure Preferences').read_text(encoding='utf-8'))['extensions']['settings']
			self.assertIn('ijadacmfoiadhndncikfnnpcmhkfdbhf', sp)
			self.assertEqual([], sp['ijadacmfoiadhndncikfnnpcmhkfdbhf'].get('disable_reasons') or [])
			self._assert_harness_ping(chrome, udd, prof)
			captured.clear()
			cmd = [str(chrome), '--headless=new', '--no-first-run', '--no-default-browser-check', f'--user-data-dir={udd}', f'--profile-directory={prof}', '--dump-dom', f'http://127.0.0.1:{port}/persist']
			with WorkerSemaphore.browser_slot():
				proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=45, **ProcessTree.normal_popen_kwargs())
			self.assertEqual(0, proc.returncode, proc.stderr)
			self.assertTrue(captured, f'No HTTP request captured for {prof}')
			self.assertEqual(expected_ua, captured[0][1].get('user-agent'), f'Persist failed for {prof}')
			self.assertIn(expected_ua, proc.stdout, f'JS persist failed for {prof}')
	# @used-by :mod:`unittest`
	def test_01_live_chrome_139_installs_persists_without_flags_and_preserves_sessions(self) -> None:
		reg = load_registry(ROOT / 'paths.json')
		chrome = Path(reg.expand('${CHROME_EXE}'))
		df_dir = Path(reg.expand('${CHROME_EXT_DF_DIR}'))
		h_dir = Path(reg.expand('${CHROME_EXT_HARNESS_DIR}'))
		if not chrome.is_file() or (not df_dir.is_dir()) or (not h_dir.is_dir()):
			self.skipTest('Chrome binary or relocated extensions unavailable')
		expected_ua = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36 (Dmitrii Fediuk)'
		srv, port, captured = _start_probe_server()
		try:
			with tempfile.TemporaryDirectory() as td:
				udd = Path(td).resolve() / 'udd'
				s1 = udd / 'Default' / 'Sessions' / 'Session_123456'
				s2 = udd / 'Profile 2' / 'Sessions' / 'Session_654321'
				s1.parent.mkdir(parents=True)
				s2.parent.mkdir(parents=True)
				s1.write_bytes(b'SNSS-SENTINEL-DEFAULT')
				s2.write_bytes(b'SNSS-SENTINEL-PROFILE2')
				installer = ChromeExtensionInstaller(user_data_dir=udd, chrome_exe=chrome, df_extension_dir=df_dir, harness_extension_dir=h_dir)
				res = installer.install(check=False)
				self.assertTrue(res['valid'], res)
				self.assertEqual(['nmmeaikfjnlboclcmfeopfifnhcboakn', 'ijadacmfoiadhndncikfnnpcmhkfdbhf'], [item['extension_id'] for item in res['installed']['Default']])
				# 2026-12-24 "Install Harness extension with persisted profileDirectory across all Chrome profiles": https://github.com/dmitry-ai/harness/issues/901
				self.assertEqual('Default', res['installed']['Default'][1]['profile_directory'])
				self.assertEqual(['nmmeaikfjnlboclcmfeopfifnhcboakn', 'ijadacmfoiadhndncikfnnpcmhkfdbhf'], [item['extension_id'] for item in res['installed']['Profile 2']])
				self.assertEqual('Profile 2', res['installed']['Profile 2'][1]['profile_directory'])
				self.assertTrue(installer.install(check=False)['valid'])
				self.assertEqual(b'SNSS-SENTINEL-DEFAULT', s1.read_bytes())
				self.assertEqual(b'SNSS-SENTINEL-PROFILE2', s2.read_bytes())
				self._assert_persisted(chrome, udd, port, captured, expected_ua)
		finally:
			srv.shutdown()
			srv.server_close()
if '__main__' == __name__:
	unittest.main()
