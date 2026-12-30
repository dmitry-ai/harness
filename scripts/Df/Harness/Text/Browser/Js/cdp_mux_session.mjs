// 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
import readline from 'node:readline';
/**
 * 2026-12-30
 * "Extract browser CDP client and mux session inline Node.js blobs into native ESM modules":
 * https://github.com/dmitry-ai/harness/issues/1379
 * @private
 * @used-by {@link _handleMessage}
 */
const _filterEvent = (state, m) => {
	const p = m.params || {};
	let r = m;
	if (state.eventErrorOnly) {
		if ('Network.requestWillBeSent' === m.method) {
			const rid = String(p.requestId || '');
			const u = String((p.request || {}).url || '');
			if (rid && u) {
				if (2048 <= state.reqUrls.size) {
					state.reqUrls.delete(state.reqUrls.keys().next().value);
				}
				state.reqUrls.set(rid, u);
			}
			r = null;
		}
		else if ('Network.responseReceived' === m.method) {
			if (p.requestId) {
				state.reqUrls.delete(String(p.requestId));
			}
			r = 400 <= Number((p.response || {}).status || 0) ? m : null;
		}
		else if ('Network.loadingFailed' === m.method) {
			const rid = String(p.requestId || '');
			const u = state.reqUrls.get(rid) || '';
			state.reqUrls.delete(rid);
			r = p.canceled ? null : {method: m.method, params: u && !p.url ? {...p, url: u} : p, sessionId: m.sessionId};
		}
		else if ('Runtime.consoleAPICalled' === m.method) {
			r = 'error' === p.type ? m : null;
		}
		else if ('Log.entryAdded' === m.method) {
			r = 'error' === (p.entry || {}).level ? m : null;
		}
	}
	return r;
};
/**
 * 2026-12-30
 * "Extract browser CDP client and mux session inline Node.js blobs into native ESM modules":
 * https://github.com/dmitry-ai/harness/issues/1379
 * @private
 * @used-by {@link _run}
 */
const _handleLine = (state, socket, rl, line) => {
	if (line.trim()) {
		let req = null;
		try {
			req = JSON.parse(line);
		}
		catch {
			req = null;
		}
		if (req) {
			if (req.close) {
				try {
					socket.close();
				}
				catch {
				}
				rl.close();
			}
			else if (undefined !== req.subscribe_events) {
				state.eventMethods = req.subscribe_events ? new Set(Array.isArray(req.event_methods) ? req.event_methods : []) : null;
				state.eventSid = req.sessionId || null;
				state.eventErrorOnly = Boolean(req.subscribe_events && req.error_only);
				state.reqUrls.clear();
				process.stdout.write(`${JSON.stringify({req_id: req.req_id, result: {subscribed: Boolean(state.eventMethods)}})}\n`);
			}
			else {
				const id = req.req_id;
				const timeoutMs = Math.max(1000, Number(req.timeout_ms || 12000));
				const timer = setTimeout(() => {
					if (state.pending.has(id)) {
						state.pending.delete(id);
						process.stdout.write(`${JSON.stringify({error: {message: 'CDP request timeout'}, req_id: id})}\n`);
					}
				}, timeoutMs);
				state.pending.set(id, {timer});
				const payload = {id, method: req.method, params: req.params || {}};
				if (req.sessionId) {
					payload.sessionId = req.sessionId;
				}
				socket.send(JSON.stringify(payload));
			}
		}
	}
};
/**
 * 2026-12-30
 * "Extract browser CDP client and mux session inline Node.js blobs into native ESM modules":
 * https://github.com/dmitry-ai/harness/issues/1379
 * @private
 * @used-by {@link _run}
 */
const _handleMessage = (state, raw) => {
	let msg = null;
	try {
		msg = JSON.parse(raw);
	}
	catch {
		msg = null;
	}
	if (msg) {
		if ('string' === typeof msg.method && state.eventMethods && state.eventMethods.has(msg.method) && (!state.eventSid || msg.sessionId === state.eventSid)) {
			const out = _filterEvent(state, msg);
			if (out) {
				process.stdout.write(`${JSON.stringify({event: out.method, params: out.params || {}, sessionId: out.sessionId || ''})}\n`);
			}
		}
		else if ('number' === typeof msg.id && state.pending.has(msg.id)) {
			const entry = state.pending.get(msg.id);
			state.pending.delete(msg.id);
			clearTimeout(entry.timer);
			const out = msg.error ? {error: msg.error, req_id: msg.id} : {req_id: msg.id, result: msg.result || {}};
			process.stdout.write(`${JSON.stringify(out)}\n`);
		}
	}
};
/**
 * 2026-12-30
 * "Extract browser CDP client and mux session inline Node.js blobs into native ESM modules":
 * https://github.com/dmitry-ai/harness/issues/1379
 * @private
 * @used-by scripts/Df/Harness/Text/Browser/CdpSession.py
 * @used-by {@link import('./cdp_mux_session.mjs')}
 */
const _run = async browserUrl => {
	const state = {eventErrorOnly: false, eventMethods: null, eventSid: null, pending: new Map(), reqUrls: new Map()};
	const socket = new WebSocket(browserUrl);
	await new Promise((resolve, reject) => {
		const timer = setTimeout(() => {
			try {
				socket.close();
			}
			catch {
			}
			reject(new Error('CDP browser connect timeout'));
		}, 10000);
		socket.onopen = () => {
			clearTimeout(timer);
			resolve();
		};
		socket.onerror = () => {
			clearTimeout(timer);
			reject(new Error('CDP browser connection failed'));
		};
	});
	process.stdout.write(`${JSON.stringify({ready: true})}\n`);
	socket.onmessage = event => _handleMessage(state, event.data);
	socket.onclose = () => {
		for (const [id, entry] of state.pending.entries()) {
			clearTimeout(entry.timer);
			process.stdout.write(`${JSON.stringify({error: {message: 'CDP socket closed'}, req_id: id})}\n`);
		}
		state.pending.clear();
		state.reqUrls.clear();
		process.exit(0);
	};
	const rl = readline.createInterface({crlfDelay: Infinity, input: process.stdin});
	rl.on('line', line => _handleLine(state, socket, rl, line));
	rl.on('close', () => {
		try {
			socket.close();
		}
		catch {
		}
	});
};
_run(process.env.HARNESS_CDP_WS);