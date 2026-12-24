# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Harden pytest narrowing guards and host browser slot scheduling": https://github.com/dmitry-ai/harness/issues/862
from __future__ import annotations
from pathlib import Path
from Df.Harness.TestRunner.ProcessTree import ProcessTree
from Df.Harness.TestRunner.WorkerSemaphore import WorkerSemaphore
from Df.Harness.lib.browser import dfh_node_binary
import json
import os
import subprocess
class ChromePipeRunner:
	DEFAULT_TIMEOUT = 45.0
	PIPE_SCRIPT = (
		"import {spawn} from 'node:child_process';"
		"import fs from 'node:fs';"
		"import path from 'node:path';"
		"const cfg=JSON.parse(process.env.HARNESS_EXT_INSTALL_CFG||'{}');"
		"const child=spawn(cfg.chrome,cfg.args,{stdio:['ignore','ignore','ignore','pipe','pipe'],windowsHide:true});"
		'const w=child.stdio[3],r=child.stdio[4];'
		'let buf=Buffer.alloc(0),seq=0,closing=false;const pending=new Map();'
		'const rejectAll=err=>{for(const [,p] of pending){p.reject(err);}pending.clear();};'
		"const exitPromise=new Promise(resolve=>child.once('exit',(code,sig)=>{if(!closing)rejectAll(new Error(`Chrome exited early (${code}/${sig})`));resolve(code??0);}));"
		"child.on('error',err=>rejectAll(err));"
		"const fail=m=>{try{child.kill();}catch{}process.stderr.write(String(m)+'\\n');process.exit(1);};"
		"const timer=setTimeout(()=>fail('Timed out installing Chrome extensions via pipe'),Math.max(5000,(cfg.timeout||45)*1000));"
		"r.on('data',chunk=>{buf=Buffer.concat([buf,chunk]);let i;while((i=buf.indexOf(0))!==-1){const raw=buf.subarray(0,i).toString('utf8');buf=buf.subarray(i+1);if(!raw)continue;const msg=JSON.parse(raw);if(msg.id&&pending.has(msg.id)){const p=pending.get(msg.id);pending.delete(msg.id);if(msg.error)p.reject(new Error(JSON.stringify(msg.error)));else p.resolve(msg.result||{});}}});"
		"const send=(method,params={},sessionId)=>new Promise((resolve,reject)=>{if(child.exitCode!==null||child.signalCode!==null){reject(new Error('Chrome already exited'));return;}const id=++seq;pending.set(id,{resolve,reject});const msg=sessionId?{id,method,params,sessionId}:{id,method,params};w.write(JSON.stringify(msg)+'\\0');});"
		# 2026-12-24 "Install Harness extension with persisted profileDirectory across all Chrome profiles": https://github.com/dmitry-ai/harness/issues/901
		"(async()=>{try{const {targetId}=await send('Target.createTarget',{url:'chrome://extensions/',hidden:true});const {sessionId}=await send('Target.attachToTarget',{targetId,flatten:true});let ready=false;for(let k=0;k<150;k++){const ev=await send('Runtime.evaluate',{expression:'Boolean(chrome&&chrome.developerPrivate&&chrome.developerPrivate.updateProfileConfiguration)',returnByValue:true},sessionId);if(ev&&ev.exceptionDetails)throw new Error('developerPrivate probe failed: '+JSON.stringify(ev.exceptionDetails));if(ev&&ev.result&&ev.result.value){ready=true;break;}await new Promise(ok=>setTimeout(ok,100));}if(!ready)throw new Error('chrome.developerPrivate.updateProfileConfiguration unavailable');const devRes=await send('Runtime.evaluate',{expression:'chrome.developerPrivate.updateProfileConfiguration({inDeveloperMode:true})',awaitPromise:true},sessionId);if(devRes&&devRes.exceptionDetails)throw new Error('updateProfileConfiguration failed: '+JSON.stringify(devRes.exceptionDetails));try{await send('Target.closeTarget',{targetId});}catch{}const out=[];for(const p of cfg.extensions){const res=await send('Extensions.loadUnpacked',{path:p});const extId=String(res&&res.id?res.id:'');if(!extId)throw new Error('Extensions.loadUnpacked returned empty id for '+p);out.push({extension_id:extId,path:p});}const hEntry=cfg.harnessExtensionId&&cfg.profileName?out.find(item=>item.extension_id===cfg.harnessExtensionId):null;if(hEntry){const offUrl=`chrome-extension://${cfg.harnessExtensionId}/offscreen.html`;let offId=null;const offDead=Date.now()+8000;while(Date.now()<offDead){const tRes=await send('Target.getTargets',{});const hit=(tRes.targetInfos||[]).find(t=>t.url===offUrl);if(hit&&hit.targetId){offId=hit.targetId;break;}await new Promise(ok=>setTimeout(ok,50));}if(!offId)throw new Error('Harness offscreen target not found for '+cfg.profileName);const {sessionId:offSid}=await send('Target.attachToTarget',{targetId:offId,flatten:true});let bound=null;const bindDead=Date.now()+5000;while(Date.now()<bindDead){const ev=await send('Runtime.evaluate',{expression:`typeof globalThis.__harnessBroker==='function'?globalThis.__harnessBroker(${JSON.stringify({action:'setProfile',profileDirectory:cfg.profileName})}):null`,awaitPromise:true,returnByValue:true},offSid);if(ev&&ev.exceptionDetails)throw new Error('Harness setProfile failed: '+JSON.stringify(ev.exceptionDetails));const val=ev&&ev.result?ev.result.value:null;if(val&&val.ok&&val.profileDirectory){bound=val.profileDirectory;break;}if(val&&val.ok===false)throw new Error(val.error||'Harness setProfile rejected');await new Promise(ok=>setTimeout(ok,50));}try{await send('Target.detachFromTarget',{sessionId:offSid});}catch{}const expProf='default'===cfg.profileName.trim().toLowerCase()?'Default':cfg.profileName.trim();if(bound!==expProf)throw new Error(`Harness profileDirectory mismatch for ${cfg.profileName}: got ${bound}`);hEntry.profile_directory=bound;}const deadline=Date.now()+2000;while(cfg.profileDir&&Date.now()<deadline){let blob='';for(const fn of ['Secure Preferences','Preferences']){try{blob+=fs.readFileSync(path.join(cfg.profileDir,fn),'utf8');}catch{}}if(out.every(item=>blob.includes(item.extension_id)))break;await new Promise(ok=>setTimeout(ok,25));}closing=true;try{await send('Browser.close',{});}catch{}if(child.exitCode===null&&child.signalCode===null){await Promise.race([exitPromise,new Promise(ok=>setTimeout(ok,6000))]);}try{if(child.exitCode===null&&child.signalCode===null)child.kill();}catch{}clearTimeout(timer);process.stdout.write(JSON.stringify(out)+'\\n');process.exit(0);}catch(e){clearTimeout(timer);fail(e&&e.message?e.message:e);}})();"
	)
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeExtensionInstaller.ChromeExtensionInstaller.__install_for_profile()`
	def __init__(self, config: dict) -> None:
		self.__config = config
	# 2026-12-24 "Install Harness extension with persisted profileDirectory across all Chrome profiles": https://github.com/dmitry-ai/harness/issues/901
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeExtensionInstaller.ChromeExtensionInstaller.__install_for_profile()`
	# @uses :meth:`Df.Harness.TestRunner.ProcessTree.ProcessTree.normal_popen_kwargs()`
	# @uses :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.browser_slot()`
	def run(self, *, chrome_exe: Path, launch_args: list[str], profile_name: str, profile_dir: Path, ext_paths: list[str], harness_extension_id: str | None=None, timeout: float | None=None) -> list[dict[str, str]]:
		node = dfh_node_binary(self.__config)
		if not node:
			raise ValueError('Configure a Node runtime for Chrome pipe extension installation')
		eff_timeout = self.DEFAULT_TIMEOUT if None is timeout else float(timeout)
		payload = {'args': launch_args, 'chrome': str(chrome_exe), 'extensions': [str(Path(p).resolve()) for p in ext_paths], 'harnessExtensionId': str(harness_extension_id or ''), 'profileDir': str(profile_dir), 'profileName': str(profile_name), 'timeout': eff_timeout}
		env = {**os.environ, 'HARNESS_EXT_INSTALL_CFG': json.dumps(payload)}
		with WorkerSemaphore.browser_slot():
			proc = subprocess.run([node, '--input-type=module', '-e', self.PIPE_SCRIPT], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=eff_timeout + 10.0, env=env, **ProcessTree.normal_popen_kwargs())
		if 0 != proc.returncode:
			raise RuntimeError(f'Chrome pipe extension install failed for {profile_name}: {proc.stderr.strip() or proc.stdout.strip()}')
		return json.loads(proc.stdout.strip())
