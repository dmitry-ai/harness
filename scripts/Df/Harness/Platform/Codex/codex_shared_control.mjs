// 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
/**
 * 2026-12-30
 * "Extract codex_control inline Node.js blob into codex_shared_control.mjs":
 * https://github.com/dmitry-ai/harness/issues/1376
 * @private
 * @used-by scripts/Df/Harness/lib/codex_control.py
 * @used-by {@link import('./codex_shared_control.mjs')}
 */
const _run = async helperUri => {
	const {controlWithHelper: control} = await import(helperUri);
	let input = '';
	for await (const part of process.stdin) {
		input += part;
	}
	console.log(JSON.stringify(await control(JSON.parse(input))));
};
_run(process.argv[2]);