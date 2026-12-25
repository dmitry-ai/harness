# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Add sanctioned Chrome profile settings sync command": https://github.com/dmitry-ai/harness/issues/882
from __future__ import annotations
from pathlib import Path
from Df.Harness.TestRunner.ProcessTree import ProcessTree
from Df.Harness.TestRunner.WorkerSemaphore import WorkerSemaphore
from Df.Harness.lib.browser import dfh_node_binary
import json
import os
import subprocess
class ChromeSettingsPipeRunner:
	DEFAULT_TIMEOUT = 45.0
	PIPE_SCRIPT = (
		"import {spawn} from 'node:child_process';"
		"const cfg=JSON.parse(process.env.HARNESS_SETTINGS_SYNC_CFG||'{}');"
		# 2026-12-24 "Fix Chrome 139 crash when opening chrome://settings in hidden target": https://github.com/dmitry-ai/harness/issues/884
		"const launchArgs=[...(cfg.args||[]),'--window-position=-32000,-32000','--window-size=800,600'];"
		"const child=spawn(cfg.chrome,launchArgs,{stdio:['ignore','ignore','ignore','pipe','pipe'],windowsHide:true});"
		'const w=child.stdio[3],r=child.stdio[4];'
		'let buf=Buffer.alloc(0),seq=0,closing=false;const pending=new Map();'
		'const rejectAll=err=>{for(const [,p] of pending){p.reject(err);}pending.clear();};'
		"const exitPromise=new Promise(resolve=>child.once('exit',(code,sig)=>{if(!closing)rejectAll(new Error(`Chrome exited early (${code}/${sig})`));resolve({code,sig});}));"
		"child.on('error',err=>rejectAll(err));"
		"const fail=m=>{try{child.kill();}catch{}process.stderr.write(String(m)+'\\n');process.exit(1);};"
		"const timer=setTimeout(()=>fail('Timed out syncing Chrome settings via pipe'),Math.max(5000,(cfg.timeout||45)*1000));"
		"r.on('data',chunk=>{buf=Buffer.concat([buf,chunk]);let i;while((i=buf.indexOf(0))!==-1){const raw=buf.subarray(0,i).toString('utf8');buf=buf.subarray(i+1);if(!raw)continue;const msg=JSON.parse(raw);if(msg.id&&pending.has(msg.id)){const p=pending.get(msg.id);pending.delete(msg.id);if(msg.error)p.reject(new Error(JSON.stringify(msg.error)));else p.resolve(msg.result||{});}}});"
		"const send=(method,params={},sessionId)=>new Promise((resolve,reject)=>{if(child.exitCode!==null||child.signalCode!==null){reject(new Error('Chrome already exited'));return;}const id=++seq;pending.set(id,{resolve,reject});const msg=sessionId?{id,method,params,sessionId}:{id,method,params};w.write(JSON.stringify(msg)+'\\0');});"
		"const waitReady=async(sid,expr)=>{for(let k=0;k<150;k++){const ev=await send('Runtime.evaluate',{expression:expr,returnByValue:true},sid);if(ev&&ev.exceptionDetails)throw new Error('WebUI probe failed: '+JSON.stringify(ev.exceptionDetails));if(ev&&ev.result&&ev.result.value)return;await new Promise(ok=>setTimeout(ok,100));}throw new Error('Timed out waiting for Chrome WebUI API');};"
		"const evalVal=async(sid,expr)=>{const ev=await send('Runtime.evaluate',{expression:expr,awaitPromise:true,returnByValue:true},sid);if(ev&&ev.exceptionDetails)throw new Error('WebUI eval failed: '+JSON.stringify(ev.exceptionDetails));return ev&&ev.result?ev.result.value:null;};"
		'(async()=>{try{'
		'const out={};'
		"const {targetId:stId}=await send('Target.createTarget',{url:'chrome://settings/',newWindow:true});"
		"const {sessionId:stSid}=await send('Target.attachToTarget',{targetId:stId,flatten:true});"
		"await waitReady(stSid,'Boolean(chrome&&chrome.settingsPrivate&&chrome.settingsPrivate.getAllPrefs)');"
		"if('inspect'===cfg.mode){"
		"out.prefs=await evalVal(stSid,'new Promise(res=>chrome.settingsPrivate.getAllPrefs(p=>res(p)))');"
		'}else{'
		'const upJson=JSON.stringify(cfg.updates||{});'
		"const setRes=await evalVal(stSid,`((async()=>{const ups=${upJson};const failed={};for(const [k,v] of Object.entries(ups)){try{const ok=await new Promise(res=>chrome.settingsPrivate.setPref(k,v,'',r=>res(r)));if(!ok)failed[k]={expected:v,reason:'setPref returned false'};}catch(e){failed[k]={expected:v,reason:String(e&&e.message||e)};}}return {failed};})())`);"
		'out.failed=setRes.failed||{};out.uninstalled=[];out.failed_uninstalls={};'
		'}'
		"try{await send('Target.closeTarget',{targetId:stId});}catch{}"
		"if(('inspect'===cfg.mode&&cfg.includeExtensions)||('apply'===cfg.mode&&(cfg.uninstallExts||[]).length>0)){"
		"const {targetId:exId}=await send('Target.createTarget',{url:'chrome://extensions/',hidden:true});"
		"const {sessionId:exSid}=await send('Target.attachToTarget',{targetId:exId,flatten:true});"
		"await waitReady(exSid,'inspect'===cfg.mode?'Boolean(chrome&&chrome.developerPrivate&&chrome.developerPrivate.getExtensionsInfo)':'Boolean(chrome&&chrome.developerPrivate&&chrome.developerPrivate.getExtensionsInfo&&chrome.management&&chrome.management.uninstall)');"
		"if('inspect'===cfg.mode){"
		"const exts=await evalVal(exSid,'new Promise(res=>chrome.developerPrivate.getExtensionsInfo({includeDisabled:true},x=>res(x)))');"
		'out.extensions=(exts||[]).map(e=>({id:e.id,name:e.name,state:e.state,location:e.location,version:e.version,pinned:Boolean(e.pinnedToToolbar)}));'
		'}else{'
		'const idsJson=JSON.stringify(cfg.uninstallExts||[]);'
		"const uRes=await evalVal(exSid,`((async()=>{const ids=${idsJson};const done=[],failed={};for(const id of ids){try{await new Promise((res,rej)=>chrome.management.uninstall(id,{showConfirmDialog:false},()=>chrome.runtime.lastError?rej(chrome.runtime.lastError.message):res()));done.push(id);}catch(e){failed[id]=String(e&&e.message||e);}}const rem=await new Promise(res=>chrome.developerPrivate.getExtensionsInfo({includeDisabled:true},x=>res(x)));const remIds=new Set((rem||[]).map(e=>e.id));for(const id of done){if(remIds.has(id))failed[id]='still_present_after_uninstall';}return {uninstalled:done.filter(id=>!failed[id]),failed_uninstalls:failed};})())`);"
		'out.uninstalled=uRes.uninstalled||[];out.failed_uninstalls=uRes.failed_uninstalls||{};'
		'}'
		"try{await send('Target.closeTarget',{targetId:exId});}catch{}"
		'}'
		"closing=true;await send('Browser.close',{});"
		'const exited=await Promise.race([exitPromise,new Promise(ok=>setTimeout(()=>ok({timeout:true}),10000))]);'
		"if(exited.timeout||0!==exited.code||null!==exited.sig)throw new Error('Chrome did not exit cleanly after Browser.close: '+JSON.stringify(exited));"
		"clearTimeout(timer);process.stdout.write(JSON.stringify(out)+'\\n');process.exit(0);"
		'}catch(e){clearTimeout(timer);fail(e&&e.message?e.message:e);}})();'
	)
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeSettingsSyncer.ChromeSettingsSyncer.__init__()`
	# @used-by :meth:`live.test_live_chrome_settings_syncer.LiveChromeSettingsSyncerTests.test_01_live_chrome_139_inspects_and_syncs_settings_without_crash()`
	# @used-by :meth:`test_chrome_settings_syncer.ChromeSettingsSyncerTests.test_06_pipe_runner_kills_process_tree_on_timeout()`
	# @used-by :meth:`test_chrome_settings_syncer.ChromeSettingsSyncerTests.test_07_pipe_runner_apply_profile_parses_stdout_json()`
	def __init__(self, config: dict) -> None:
		self.__config = config
	# @used-by :meth:`ChromeSettingsPipeRunner.apply_profile()`
	# @used-by :meth:`ChromeSettingsPipeRunner.inspect_profile()`
	# @uses :meth:`Df.Harness.TestRunner.ProcessTree.ProcessTree.kill()`
	# @uses :meth:`Df.Harness.TestRunner.ProcessTree.ProcessTree.normal_popen_kwargs()`
	# @uses :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.browser_slot()`
	def __execute(self, payload: dict, profile_name: str, timeout: float | None) -> dict:
		node = dfh_node_binary(self.__config)
		if not node:
			raise ValueError('Configure a Node runtime for Chrome pipe settings sync')
		eff_timeout = self.DEFAULT_TIMEOUT if None is timeout else float(timeout)
		env = {**os.environ, 'HARNESS_SETTINGS_SYNC_CFG': json.dumps({**payload, 'timeout': eff_timeout})}
		with WorkerSemaphore.browser_slot():
			proc = subprocess.Popen([node, '--input-type=module', '-e', self.PIPE_SCRIPT], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8', env=env, **ProcessTree.normal_popen_kwargs())
			try:
				stdout, stderr = proc.communicate(timeout=eff_timeout + 10.0)
			except Exception:
				ProcessTree(proc).kill()
				raise
		if 0 != proc.returncode:
			raise RuntimeError(f'Chrome pipe settings sync failed for {profile_name}: {(stderr or stdout).strip()}')
		return json.loads(stdout.strip())
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeSettingsSyncer.ChromeSettingsSyncer.__apply_and_verify()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeSettingsSyncer.ChromeSettingsSyncer.sync()`
	# @used-by :meth:`live.test_live_chrome_settings_syncer.LiveChromeSettingsSyncerTests.test_01_live_chrome_139_inspects_and_syncs_settings_without_crash()`
	# @used-by :meth:`test_chrome_settings_syncer.ChromeSettingsSyncerTests.test_07_pipe_runner_apply_profile_parses_stdout_json()`
	def apply_profile(self, *, chrome_exe: Path, launch_args: list[str], profile_name: str, updates: dict, uninstall_exts: list[str], timeout: float | None=None) -> dict:
		return self.__execute({'args': launch_args, 'chrome': str(chrome_exe), 'mode': 'apply', 'uninstallExts': list(uninstall_exts), 'updates': dict(updates)}, profile_name, timeout)
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeSettingsSyncer.ChromeSettingsSyncer.__apply_and_verify()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeSettingsSyncer.ChromeSettingsSyncer.__sync_in_slot()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeSettingsSyncer.ChromeSettingsSyncer.sync()`
	# @used-by :meth:`test_chrome_settings_syncer.ChromeSettingsSyncerTests.test_06_pipe_runner_kills_process_tree_on_timeout()`
	def inspect_profile(self, *, chrome_exe: Path, launch_args: list[str], profile_name: str, include_extensions: bool, timeout: float | None=None) -> dict:
		return self.__execute({'args': launch_args, 'chrome': str(chrome_exe), 'includeExtensions': bool(include_extensions), 'mode': 'inspect'}, profile_name, timeout)