// 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
import {spawn} from 'node:child_process';
/**
 * 2026-12-30
 * "Extract ChromeSettingsPipeRunner inline Node.js blob into chrome_settings_pipe.mjs":
 * https://github.com/dmitry-ai/harness/issues/1375
 * @private
 * @used-by {@link _handleSettings}
 */
const _applyPrefs = async (send, stSid, updates) => {
	const failed = {};
	for (const [k, v] of Object.entries(updates || {})) {
		try {
			const ok = await _evalVal(send, stSid, `new Promise(res => chrome.settingsPrivate.setPref(${JSON.stringify(k)}, ${JSON.stringify(v)}, '', r => res(r)))`);
			if (!ok) {
				failed[k] = {expected: v, reason: 'setPref returned false'};
			}
		}
		catch (e) {
			failed[k] = {expected: v, reason: String(e && e.message || e)};
		}
	}
	return failed;
};
/**
 * 2026-12-30
 * "Extract ChromeSettingsPipeRunner inline Node.js blob into chrome_settings_pipe.mjs":
 * https://github.com/dmitry-ai/harness/issues/1375
 * @private
 * @used-by {@link _applyPrefs}
 * @used-by {@link _handleExtensions}
 * @used-by {@link _handleSettings}
 * @used-by {@link _uninstallExts}
 */
const _evalVal = async (send, sid, expr) => {
	const ev = await send('Runtime.evaluate', {awaitPromise: true, expression: expr, returnByValue: true}, sid);
	if (ev && ev.exceptionDetails) {
		throw new Error(`WebUI eval failed: ${JSON.stringify(ev.exceptionDetails)}`);
	}
	return ev && ev.result ? ev.result.value : null;
};
/**
 * 2026-12-30
 * "Extract ChromeSettingsPipeRunner inline Node.js blob into chrome_settings_pipe.mjs":
 * https://github.com/dmitry-ai/harness/issues/1375
 * @private
 * @used-by {@link _run}
 */
const _handleExtensions = async (send, cfg, out) => {
	if (('inspect' === cfg.mode && cfg.includeExtensions) || ('apply' === cfg.mode && 0 < (cfg.uninstallExts || []).length)) {
		const {targetId: exId} = await send('Target.createTarget', {hidden: true, url: 'chrome://extensions/'});
		const {sessionId: exSid} = await send('Target.attachToTarget', {flatten: true, targetId: exId});
		const probe = 'inspect' === cfg.mode
			? 'Boolean(chrome&&chrome.developerPrivate&&chrome.developerPrivate.getExtensionsInfo)'
			: 'Boolean(chrome&&chrome.developerPrivate&&chrome.developerPrivate.getExtensionsInfo&&chrome.management&&chrome.management.uninstall)';
		await _waitReady(send, exSid, probe);
		if ('inspect' === cfg.mode) {
			const exts = await _evalVal(send, exSid, 'new Promise(res => chrome.developerPrivate.getExtensionsInfo({includeDisabled: true}, x => res(x)))');
			out.extensions = (exts || []).map(e => ({id: e.id, location: e.location, name: e.name, pinned: Boolean(e.pinnedToToolbar), state: e.state, version: e.version}));
		}
		else {
			const uRes = await _uninstallExts(send, exSid, cfg.uninstallExts || []);
			out.uninstalled = uRes.uninstalled;
			out.failed_uninstalls = uRes.failed_uninstalls;
		}
		try {
			await send('Target.closeTarget', {targetId: exId});
		}
		catch {
		}
	}
};
/**
 * 2026-12-30
 * "Extract ChromeSettingsPipeRunner inline Node.js blob into chrome_settings_pipe.mjs":
 * https://github.com/dmitry-ai/harness/issues/1375
 * @private
 * @used-by {@link _run}
 */
const _handleSettings = async (send, cfg, out) => {
	const {targetId: stId} = await send('Target.createTarget', {newWindow: true, url: 'chrome://settings/'});
	const {sessionId: stSid} = await send('Target.attachToTarget', {flatten: true, targetId: stId});
	await _waitReady(send, stSid, 'Boolean(chrome&&chrome.settingsPrivate&&chrome.settingsPrivate.getAllPrefs)');
	if ('inspect' === cfg.mode) {
		out.prefs = await _evalVal(send, stSid, 'new Promise(res => chrome.settingsPrivate.getAllPrefs(p => res(p)))');
	}
	else {
		out.failed = await _applyPrefs(send, stSid, cfg.updates || {});
		out.uninstalled = [];
		out.failed_uninstalls = {};
	}
	try {
		await send('Target.closeTarget', {targetId: stId});
	}
	catch {
	}
};
/**
 * 2026-12-30
 * "Extract ChromeSettingsPipeRunner inline Node.js blob into chrome_settings_pipe.mjs":
 * https://github.com/dmitry-ai/harness/issues/1375
 * @private
 * @used-by scripts/Df/Harness/Text/Browser/ChromeSettingsPipeRunner.py
 * @used-by {@link import('./chrome_settings_pipe.mjs')}
 */
const _run = async cfg => {
	const launchArgs = [...(cfg.args || []), '--window-position=-32000,-32000', '--window-size=800,600'];
	const child = spawn(cfg.chrome, launchArgs, {stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe'], windowsHide: true});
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
		resolve({code, sig});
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
	const timer = setTimeout(() => fail('Timed out syncing Chrome settings via pipe'), Math.max(5000, (cfg.timeout || 45) * 1000));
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
		const out = {};
		await _handleSettings(send, cfg, out);
		await _handleExtensions(send, cfg, out);
		closing = true;
		await send('Browser.close', {});
		const exited = await Promise.race([exitPromise, new Promise(ok => setTimeout(() => ok({timeout: true}), 10000))]);
		if (exited.timeout || 0 !== exited.code || null !== exited.sig) {
			throw new Error(`Chrome did not exit cleanly after Browser.close: ${JSON.stringify(exited)}`);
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
 * "Extract ChromeSettingsPipeRunner inline Node.js blob into chrome_settings_pipe.mjs":
 * https://github.com/dmitry-ai/harness/issues/1375
 * @private
 * @used-by {@link _handleExtensions}
 */
const _uninstallExts = async (send, exSid, ids) => {
	const done = [];
	const failed = {};
	for (const id of ids) {
		try {
			await _evalVal(send, exSid, `new Promise((res, rej) => chrome.management.uninstall(${JSON.stringify(id)}, {showConfirmDialog: false}, () => chrome.runtime.lastError ? rej(chrome.runtime.lastError.message) : res()))`);
			done.push(id);
		}
		catch (e) {
			failed[id] = String(e && e.message || e);
		}
	}
	const rem = await _evalVal(send, exSid, 'new Promise(res => chrome.developerPrivate.getExtensionsInfo({includeDisabled: true}, x => res(x)))');
	const remIds = new Set((rem || []).map(e => e.id));
	for (const id of done) {
		if (remIds.has(id)) {
			failed[id] = 'still_present_after_uninstall';
		}
	}
	return {failed_uninstalls: failed, uninstalled: done.filter(id => !failed[id])};
};
/**
 * 2026-12-30
 * "Extract ChromeSettingsPipeRunner inline Node.js blob into chrome_settings_pipe.mjs":
 * https://github.com/dmitry-ai/harness/issues/1375
 * @private
 * @used-by {@link _handleExtensions}
 * @used-by {@link _handleSettings}
 */
const _waitReady = async (send, sid, expr) => {
	let ready = false;
	for (let k = 0; 150 > k; k++) {
		const ev = await send('Runtime.evaluate', {expression: expr, returnByValue: true}, sid);
		if (ev && ev.exceptionDetails) {
			throw new Error(`WebUI probe failed: ${JSON.stringify(ev.exceptionDetails)}`);
		}
		if (ev && ev.result && ev.result.value) {
			ready = true;
			break;
		}
		await new Promise(ok => setTimeout(ok, 100));
	}
	if (!ready) {
		throw new Error('Timed out waiting for Chrome WebUI API');
	}
};
_run(JSON.parse(process.env.HARNESS_SETTINGS_SYNC_CFG || '{}'));