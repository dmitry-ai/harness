// 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
/**
 * 2026-12-30
 * "Extract browser CDP client and mux session inline Node.js blobs into native ESM modules":
 * https://github.com/dmitry-ai/harness/issues/1379
 * @private
 * @used-by scripts/Df/Harness/lib/browser.py
 * @used-by {@link import('./cdp_client.mjs')}
 */
const _run = async () => {
	let input = '';
	for await (const chunk of process.stdin) {
		input += chunk;
	}
	const {method, params, sessionId, url} = JSON.parse(input);
	const result = await new Promise((resolve, reject) => {
		const socket = new WebSocket(url);
		const timer = setTimeout(() => {
			socket.close();
			reject(new Error('CDP timeout'));
		}, 12000);
		socket.onopen = () => socket.send(JSON.stringify({id: 1, method, params: params || {}, ...(sessionId ? {sessionId} : {})}));
		socket.onerror = () => {
			clearTimeout(timer);
			reject(new Error('CDP connection failed'));
		};
		socket.onmessage = event => {
			const message = JSON.parse(event.data);
			if (1 === message.id) {
				clearTimeout(timer);
				socket.close();
				if (message.error) {
					reject(new Error(JSON.stringify(message.error)));
				}
				else {
					resolve(message.result);
				}
			}
		};
		socket.onclose = () => {
			clearTimeout(timer);
			reject(new Error('CDP socket closed before its response'));
		};
	});
	process.stdout.write(JSON.stringify(result));
};
_run();