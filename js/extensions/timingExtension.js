/**
 * QKey Public Converter – Timing extension
 * Captures parse/stringify durations so callers can inspect performance
 * characteristics without wrapping the converter themselves.
 */

const timingExtension = {
  id: 'timing-extension',
  name: 'timingExtension',

  beforeParseText(ctx) {
    const meta = ensureMeta(ctx);
    meta._timing = meta._timing || {};
    meta._timing.parseTextStart = now(); // capture a high resolution start time
  },

  afterParseText(ctx) {
    const meta = ensureMeta(ctx);
    const stop = now();
    meta._timing = meta._timing || {};
    const start = meta._timing.parseTextStart || stop;
    meta._timing.parseTextMs = roundDuration(stop - start);
    delete meta._timing.parseTextStart; // keep the timing bag tidy so JSON output stays lean
  },

  beforeStringifyText(ctx) {
    const meta = ensureMeta(ctx);
    meta._timing = meta._timing || {};
    meta._timing.stringifyTextStart = now();
  },

  afterStringifyText(ctx) {
    const meta = ensureMeta(ctx);
    const stop = now();
    meta._timing = meta._timing || {};
    const start = meta._timing.stringifyTextStart || stop;
    meta._timing.stringifyTextMs = roundDuration(stop - start);
    delete meta._timing.stringifyTextStart;
  }
};

function ensureMeta(ctx = {}) {
  if (!ctx.meta) {
    ctx.meta = {}; // lazily create the metadata object so other hooks can share it
  }
  return ctx.meta;
}

function now() {
  if (typeof performance !== 'undefined' && typeof performance.now === 'function') {
    return performance.now();
  }
  return Date.now();
}

function roundDuration(value) {
  return Math.round((value + Number.EPSILON) * 1000) / 1000; // keep three decimal places for readability
}

export default timingExtension;
export { timingExtension };
