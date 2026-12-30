// 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
import {spawn} from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
/**
 * 2026-12-30
 * "Extract ChromePipeRunner inline Node.js blob into chrome_pipe_install.mjs":
 * https://github.com/dmitry-ai/harness/issues/1374
 * @private
 * @used-by {@link _run}
 */
const _bindHarnessProfile = async (send, cfg, out) => {
	const hEntry = cfg.harnessExtensionId && cfg.profileName ? out.find(item => item.extension_id === cfg.harnessExtensionId) : null;
	if (hEntry) {
		const offUrl = `chrome-extension://${cfg.harnessExtensionId}/offscreen.html`;
		let offId = null;
		const offDead = Date.now() + 8000;
		while (Date.now() < offDead) {
			const tRes = await send('Target.getTargets', {});
			const hit = (tRes.targetInfos || []).find(t => t.url === offUrl);
			if (hit && hit.targetId) {
				offId = hit.targetId;
				break;
			}
			await new Promise(ok => setTimeout(ok, 50));
		}
		if (!offId) {
			throw new Error(`Harness offscreen target not found for ${cfg.profileName}`);
		}
		const {sessionId: offSid} = await send('Target.attachToTarget', {flatten: true, targetId: offId});
		let bound = null;
		const bindDead = Date.now() + 5000;
		const expr = `typeof globalThis.__harnessBroker==='function'?globalThis.__harnessBroker(${JSON.stringify({action: 'setProfile', profileDirectory: cfg.profileName})}):null`;
		while (Date.now() < bindDead) {
			const ev = await send('Runtime.evaluate', {awaitPromise: true, expression: expr, returnByValue: true}, offSid);
			if (ev && ev.exceptionDetails) {
				throw new Error(`Harness setProfile failed: ${JSON.stringify(ev.exceptionDetails)}`);
			}
			const val = ev && ev.result ? ev.result.value : null;
			if (val && val.ok && val.profileDirectory) {
				bound = val.profileDirectory;
				break;
			}
			if (val && false === val.ok) {
				throw new Error(val.error || 'Harness setProfile rejected');
			}
			await new Promise(ok => setTimeout(ok, 50));
		}
		try {
			await send('Target.detachFromTarget', {sessionId: offSid});
		}
		catch {
		}
		const expProf = 'default' === cfg.profileName.trim().toLowerCase() ? 'Default' : cfg.profileName.trim();
		if (bound !== expProf) {
			throw new Error(`Harness profileDirectory mismatch for ${cfg.profileName}: got ${bound}`);
		}
		hEntry.profile_directory = bound;
	}
};
/**
 * 2026-12-30
 * "Extract ChromePipeRunner inline Node.js blob into chrome_pipe_install.mjs":
 * https://github.com/dmitry-ai/harness/issues/1374
 * @private
 * @used-by {@link _run}
 */
const _enableDevMode = async send => {
	const {targetId} = await send('Target.createTarget', {hidden: true, url: 'chrome://extensions/'});
	const {sessionId} = await send('Target.attachToTarget', {flatten: true, targetId});
	let ready = false;
	for (let k = 0; 150 > k; k++) {
		const ev = await send('Runtime.evaluate', {expression: 'Boolean(chrome&&chrome.developerPrivate&&chrome.developerPrivate.updateProfileConfiguration)', returnByValue: true}, sessionId);
		if (ev && ev.exceptionDetails) {
			throw new Error(`developerPrivate probe failed: ${JSON.stringify(ev.exceptionDetails)}`);
		}
		if (ev && ev.result && ev.result.value) {
			ready = true;
			break;
		}
		await new Promise(ok => setTimeout(ok, 100));
	}
	if (!ready) {
		throw new Error('chrome.developerPrivate.updateProfileConfiguration unavailable');
	}
	const devRes = await send('Runtime.evaluate', {awaitPromise: true, expression: 'chrome.developerPrivate.updateProfileConfiguration({inDeveloperMode:true})'}, sessionId);
	if (devRes && devRes.exceptionDetails) {
		throw new Error(`updateProfileConfiguration failed: ${JSON.stringify(devRes.exceptionDetails)}`);
	}
	try {
		await send('Target.closeTarget', {targetId});
	}
	catch {
	}
};
/**
 * 2026-12-30
 * "Extract ChromePipeRunner inline Node.js blob into chrome_pipe_install.mjs":
 * https://github.com/dmitry-ai/harness/issues/1374
 * @private
 * @used-by scripts/Df/Harness/Text/Browser/ChromePipeRunner.py
 * @used-by {@link import('./chrome_pipe_install.mjs')}
 */
const _run = async cfg => {
	const child = spawn(cfg.chrome, cfg.args, {stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe'], windowsHide: true});
	const w = child.stdio[3];
	const r = child.stdio[4];
	let buf = Buffer.alloc(0);
	let seq = 0;
	let closing = false;
	const pending = new Map();
	const rejectAll = err => {
		for (const [, p] of pending) {
			p.reject(err);
		}
		pending.clear();
	};
	const exitPromise = new Promise(resolve => child.once('exit', (code, sig) => {
		if (!closing) {
			rejectAll(new Error(`Chrome exited early (${code}/${sig})`));
		}
		resolve(code ?? 0);
	}));
	child.on('error', err => rejectAll(err));
	const fail = m => {
		try {
			child.kill();
		}
		catch {
		}
		process.stderr.write(`${String(m)}\n`);
		process.exit(1);
	};
	const timer = setTimeout(() => fail('Timed out installing Chrome extensions via pipe'), Math.max(5000, (cfg.timeout || 45) * 1000));
	r.on('data', chunk => {
		buf = Buffer.concat([buf, chunk]);
		let i = buf.indexOf(0);
		while (-1 !== i) {
			const raw = buf.subarray(0, i).toString('utf8');
			buf = buf.subarray(i + 1);
			if (raw) {
				const msg = JSON.parse(raw);
				if (msg.id && pending.has(msg.id)) {
					const p = pending.get(msg.id);
					pending.delete(msg.id);
					if (msg.error) {
						p.reject(new Error(JSON.stringify(msg.error)));
					}
					else {
						p.resolve(msg.result || {});
					}
				}
			}
			i = buf.indexOf(0);
		}
	});
	const send = (method, params = {}, sessionId = undefined) => new Promise((resolve, reject) => {
		if (null !== child.exitCode || null !== child.signalCode) {
			reject(new Error('Chrome already exited'));
		}
		else {
			const id = ++seq;
			pending.set(id, {reject, resolve});
			const msg = sessionId ? {id, method, params, sessionId} : {id, method, params};
			w.write(`${JSON.stringify(msg)}\0`);
		}
	});
	try {
		await _enableDevMode(send);
		const out = [];
		for (const p of cfg.extensions) {
			const res = await send('Extensions.loadUnpacked', {path: p});
			const extId = String(res && res.id ? res.id : '');
			if (!extId) {
				throw new Error(`Extensions.loadUnpacked returned empty id for ${p}`);
			}
			out.push({extension_id: extId, path: p});
		}
		await _bindHarnessProfile(send, cfg, out);
		await _waitPrefs(cfg, out);
		closing = true;
		try {
			await send('Browser.close', {});
		}
		catch {
		}
		if (null === child.exitCode && null === child.signalCode) {
			await Promise.race([exitPromise, new Promise(ok => setTimeout(ok, 6000))]);
		}
		try {
			if (null === child.exitCode && null === child.signalCode) {
				child.kill();
			}
		}
		catch {
		}
		clearTimeout(timer);
		process.stdout.write(`${JSON.stringify(out)}\n`);
		process.exit(0);
	}
	catch (e) {
		clearTimeout(timer);
		fail(e && e.message ? e.message : e);
	}
};
/**
 * 2026-12-30
 * "Extract ChromePipeRunner inline Node.js blob into chrome_pipe_install.mjs":
 * https://github.com/dmitry-ai/harness/issues/1374
 * @private
 * @used-by {@link _run}
 */
const _waitPrefs = async (cfg, out) => {
	const deadline = Date.now() + 2000;
	while (cfg.profileDir && Date.now() < deadline) {
		let blob = '';
		for (const fn of ['Secure Preferences', 'Preferences']) {
			try {
				blob += fs.readFileSync(path.join(cfg.profileDir, fn), 'utf8');
			}
			catch {
			}
		}
		if (out.every(item => blob.includes(item.extension_id))) {
			break;
		}
		await new Promise(ok => setTimeout(ok, 25));
	}
};
_run(JSON.parse(process.env.HARNESS_EXT_INSTALL_CFG || '{}'));