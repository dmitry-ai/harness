# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Add sanctioned Chrome unpacked extension installer command": https://github.com/dmitry-ai/harness/issues/746
from __future__ import annotations
from ctypes import wintypes
from pathlib import Path
import ctypes
import json
import os
import socket
import subprocess
from Df.Harness.lib.browser import NO_WINDOW, dfh_node_binary
from agent_tools.path_registry import load_registry
from agent_tools.runtime import settings
_NODE_PIPE_INSTALLER = (
	"import {spawn} from 'node:child_process';"
	"const cfg=JSON.parse(process.env.HARNESS_EXT_INSTALL_CFG||'{}');"
	"const child=spawn(cfg.chrome,cfg.args,{stdio:['ignore','ignore','ignore','pipe','pipe'],windowsHide:true});"
	'const w=child.stdio[3],r=child.stdio[4];'
	'let buf=Buffer.alloc(0),seq=0,closing=false;const pending=new Map();'
	'const rejectAll=err=>{for(const [,p] of pending){p.reject(err);}pending.clear();};'
	"const exitPromise=new Promise(resolve=>child.once('exit',(code,sig)=>{if(!closing)rejectAll(new Error(`Chrome exited early (${code}/${sig})`));resolve(code??0);}));"
	"child.on('error',err=>rejectAll(err));"
	"const fail=m=>{try{child.kill();}catch{}process.stderr.write(String(m)+'\\n');process.exit(1);};"
	"const timer=setTimeout(()=>fail('Timed out installing Chrome extensions via pipe'),Math.max(5000,(cfg.timeout||20)*1000));"
	"r.on('data',chunk=>{buf=Buffer.concat([buf,chunk]);let i;while((i=buf.indexOf(0))!==-1){const raw=buf.subarray(0,i).toString('utf8');buf=buf.subarray(i+1);if(!raw)continue;const msg=JSON.parse(raw);if(msg.id&&pending.has(msg.id)){const p=pending.get(msg.id);pending.delete(msg.id);if(msg.error)p.reject(new Error(JSON.stringify(msg.error)));else p.resolve(msg.result||{});}}});"
	"const send=(method,params={},sessionId)=>new Promise((resolve,reject)=>{if(child.exitCode!==null||child.signalCode!==null){reject(new Error('Chrome already exited'));return;}const id=++seq;pending.set(id,{resolve,reject});const msg=sessionId?{id,method,params,sessionId}:{id,method,params};w.write(JSON.stringify(msg)+'\\0');});"
	"(async()=>{try{const {targetId}=await send('Target.createTarget',{url:'chrome://extensions/',hidden:true});const {sessionId}=await send('Target.attachToTarget',{targetId,flatten:true});let ready=false;for(let k=0;k<30;k++){const ev=await send('Runtime.evaluate',{expression:'Boolean(chrome&&chrome.developerPrivate&&chrome.developerPrivate.updateProfileConfiguration)',returnByValue:true},sessionId);if(ev&&ev.exceptionDetails)throw new Error('developerPrivate probe failed: '+JSON.stringify(ev.exceptionDetails));if(ev&&ev.result&&ev.result.value){ready=true;break;}await new Promise(ok=>setTimeout(ok,100));}if(!ready)throw new Error('chrome.developerPrivate.updateProfileConfiguration unavailable');const devRes=await send('Runtime.evaluate',{expression:'chrome.developerPrivate.updateProfileConfiguration({inDeveloperMode:true})',awaitPromise:true},sessionId);if(devRes&&devRes.exceptionDetails)throw new Error('updateProfileConfiguration failed: '+JSON.stringify(devRes.exceptionDetails));try{await send('Target.closeTarget',{targetId});}catch{}const out=[];for(const p of cfg.extensions){const res=await send('Extensions.loadUnpacked',{path:p});const extId=String(res&&res.id?res.id:'');if(!extId)throw new Error('Extensions.loadUnpacked returned empty id for '+p);out.push({extension_id:extId,path:p});}await new Promise(ok=>setTimeout(ok,400));closing=true;try{await send('Browser.close',{});}catch{}if(child.exitCode===null&&child.signalCode===null){await Promise.race([exitPromise,new Promise(ok=>setTimeout(ok,6000))]);}try{if(child.exitCode===null&&child.signalCode===null)child.kill();}catch{}clearTimeout(timer);process.stdout.write(JSON.stringify(out)+'\\n');process.exit(0);}catch(e){clearTimeout(timer);fail(e&&e.message?e.message:e);}})();"
)
class ChromeExtensionInstaller:
	__ERROR_SHARING_VIOLATION = 32
	__GENERIC_READ = 0x80000000
	__OPEN_EXISTING = 3
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_chrome_install_ext()`
	# @used-by :meth:`test_chrome_extension_installer.ChromeExtensionInstallerTests.test_02_discovers_user_profiles_and_builds_default_plan_harness_default_only_df_all()`
	# @used-by :meth:`test_chrome_extension_installer.ChromeExtensionInstallerTests.test_03_running_chrome_guard_refuses_without_mutating_user_data_dir()`
	# @used-by :meth:`test_chrome_extension_installer.ChromeExtensionInstallerTests.test_04_live_chrome_139_installs_persists_without_flags_and_preserves_sessions()`
	def __init__(self, *, user_data_dir: Path | str | None=None, chrome_exe: Path | str | None=None, df_extension_dir: Path | str | None=None, harness_extension_dir: Path | str | None=None, profiles: list[str] | tuple[str, ...] | None=None, extensions: list[Path | str] | tuple[Path | str, ...] | None=None, config: dict | None=None, timeout: float=20.0) -> None:
		self.__config = settings() if None is config else config
		reg = load_registry()
		browser = (self.__config.get('text') or {}).get('browser') or {}
		prof_cfg = ((browser.get('sessions') or {}).get(browser.get('primary_session_id') or 'chrome-default') or {}).get('profile') or {}
		self.__primary_profile = str(prof_cfg.get('profile_directory') or 'Default')
		self.__user_data_dir = Path(user_data_dir) if None is not user_data_dir else Path(prof_cfg.get('path') or reg.expand('${CHROME_PROFILE_DIR}'))
		self.__chrome_exe = Path(chrome_exe) if None is not chrome_exe else Path(reg.expand('${CHROME_EXE}'))
		ua_path = (browser.get('user_agent_extension') or {}).get('extension_path') or reg.expand('${CHROME_EXT_DF_DIR}')
		h_path = prof_cfg.get('extension_path') or reg.expand('${CHROME_EXT_HARNESS_DIR}')
		self.__df_dir = Path(df_extension_dir) if None is not df_extension_dir else Path(ua_path)
		self.__harness_dir = Path(harness_extension_dir) if None is not harness_extension_dir else Path(h_path)
		self.__profiles = [str(p) for p in (profiles or []) if str(p).strip()]
		self.__extensions = [Path(e) for e in (extensions or []) if str(e).strip()]
		self.__timeout = float(timeout)
	# @used-by :meth:`ChromeExtensionInstaller.__install_for_profile()`
	def __build_launch_args(self, profile_name: str) -> list[str]:
		return ['--no-startup-window', '--no-first-run', '--no-default-browser-check', f'--user-data-dir={self.__user_data_dir}', f'--profile-directory={profile_name}', '--remote-debugging-pipe', '--enable-unsafe-extension-debugging']
	# @used-by :meth:`ChromeExtensionInstaller.is_chrome_running()`
	def __devtools_port_reachable(self) -> bool:
		dap = self.__user_data_dir / 'DevToolsActivePort'
		r = False
		if dap.is_file():
			lines = [ln.strip() for ln in dap.read_text(encoding='utf-8', errors='replace').splitlines() if ln.strip()]
			if lines and lines[0].isdigit():
				try:
					with socket.create_connection(('127.0.0.1', int(lines[0])), timeout=0.3):
						r = True
				except OSError:
					r = False
		return r
	# @used-by :meth:`ChromeExtensionInstaller.install()`
	def __install_for_profile(self, profile_name: str, ext_paths: list[str]) -> list[dict[str, str]]:
		node = dfh_node_binary(self.__config)
		if not node:
			raise ValueError('Configure a Node runtime for Chrome pipe extension installation')
		payload = {'args': self.__build_launch_args(profile_name), 'chrome': str(self.__chrome_exe), 'extensions': [str(Path(p).resolve()) for p in ext_paths], 'timeout': self.__timeout}
		env = {**os.environ, 'HARNESS_EXT_INSTALL_CFG': json.dumps(payload)}
		proc = subprocess.run([node, '--input-type=module', '-e', _NODE_PIPE_INSTALLER], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=self.__timeout + 10.0, env=env, creationflags=NO_WINDOW)
		if 0 != proc.returncode:
			raise RuntimeError(f'Chrome pipe extension install failed for {profile_name}: {proc.stderr.strip() or proc.stdout.strip()}')
		return json.loads(proc.stdout.strip())
	# @used-by :meth:`ChromeExtensionInstaller.is_chrome_running()`
	def __lockfile_held(self) -> bool:
		lock = self.__user_data_dir / 'lockfile'
		r = False
		if 'nt' == os.name and lock.is_file():
			k32 = ctypes.WinDLL('kernel32', use_last_error=True)
			k32.CreateFileW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
			k32.CreateFileW.restype = wintypes.HANDLE
			k32.CloseHandle.argtypes = (wintypes.HANDLE,)
			k32.CloseHandle.restype = wintypes.BOOL
			handle = k32.CreateFileW(str(lock), self.__GENERIC_READ, 0, None, self.__OPEN_EXISTING, 0, None)
			invalid = ctypes.c_void_p(-1).value
			if invalid == handle:
				r = self.__ERROR_SHARING_VIOLATION == ctypes.get_last_error()
			else:
				k32.CloseHandle(handle)
		return r
	# @used-by :meth:`ChromeExtensionInstaller.install()`
	# @used-by :meth:`test_chrome_extension_installer.ChromeExtensionInstallerTests.test_02_discovers_user_profiles_and_builds_default_plan_harness_default_only_df_all()`
	def build_plan(self) -> dict[str, list[str]]:
		targets = self.__profiles if self.__profiles else self.discover_profiles()
		plan: dict[str, list[str]] = {}
		for prof in targets:
			if self.__extensions:
				plan[prof] = [str(p) for p in self.__extensions]
			else:
				items = [str(self.__df_dir)]
				if self.__primary_profile == prof:
					items.append(str(self.__harness_dir))
				plan[prof] = items
		return plan
	# @used-by :meth:`ChromeExtensionInstaller.build_plan()`
	# @used-by :meth:`ChromeExtensionInstaller.install()`
	# @used-by :meth:`test_chrome_extension_installer.ChromeExtensionInstallerTests.test_02_discovers_user_profiles_and_builds_default_plan_harness_default_only_df_all()`
	def discover_profiles(self) -> list[str]:
		numbered: list[tuple[int, str]] = []
		has_default = False
		if self.__user_data_dir.is_dir():
			for entry in self.__user_data_dir.iterdir():
				if not entry.is_dir():
					continue
				if 'Default' == entry.name:
					has_default = True
				elif entry.name.startswith('Profile ') and entry.name[8:].isdigit():
					numbered.append((int(entry.name[8:]), entry.name))
		return (['Default'] if has_default else []) + [name for _, name in sorted(numbered)]
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_chrome_install_ext()`
	# @used-by :meth:`test_chrome_extension_installer.ChromeExtensionInstallerTests.test_03_running_chrome_guard_refuses_without_mutating_user_data_dir()`
	# @used-by :meth:`test_chrome_extension_installer.ChromeExtensionInstallerTests.test_04_live_chrome_139_installs_persists_without_flags_and_preserves_sessions()`
	def install(self, *, check: bool=False) -> dict:
		profiles = self.__profiles if self.__profiles else self.discover_profiles()
		plan = self.build_plan()
		running = self.is_chrome_running()
		base = {'chrome_exe': str(self.__chrome_exe), 'chrome_running': running, 'plan': plan, 'profiles': profiles, 'user_data_dir': str(self.__user_data_dir)}
		if check:
			r = {**base, 'check': True, 'valid': bool(profiles)}
		elif running:
			r = {**base, 'error': 'Chrome is currently running on user_data_dir; close Chrome before installing unpacked extensions (EXEC-3)', 'installed': {}, 'valid': False}
		elif not self.__chrome_exe.is_file():
			r = {**base, 'error': f'Chrome executable not found: {self.__chrome_exe}', 'installed': {}, 'valid': False}
		else:
			installed = {prof: self.__install_for_profile(prof, exts) for prof, exts in plan.items() if exts}
			r = {**base, 'installed': installed, 'valid': bool(installed)}
		return r
	# @used-by :meth:`ChromeExtensionInstaller.install()`
	# @used-by :meth:`test_chrome_extension_installer.ChromeExtensionInstallerTests.test_03_running_chrome_guard_refuses_without_mutating_user_data_dir()`
	def is_chrome_running(self) -> bool:
		return self.__lockfile_held() or self.__devtools_port_reachable()
