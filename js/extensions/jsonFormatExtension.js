/**
 * QKey Public Converter – JSON format extension
 * Provides a GPL-friendly json parse/stringify surface identical to the
 * commercial distribution so community tooling can share extensions.
 */

const JSON_FORMAT_ID = 'json';
const DEFAULT_ENCODING = 'utf-8';

const jsonFormatExtension = {
  id: 'json-format-extension',
  name: 'jsonFormatExtension',
  formats: {
    [JSON_FORMAT_ID]: {
      parse(target, options = {}, ctx = {}) {
        const encoding = options.encoding || DEFAULT_ENCODING;
        const text = normalizeToString(target, encoding);
        if (!text.length) {
          if (options.allowEmpty === true) {
            return { data: null, meta: buildMeta('empty') };
          }
          throw createParseError('JSON input is empty', 'QKEY_JSON_EMPTY');
        }

        try {
          // Delegate to the native parser so we inherit full JSON semantics, but wrap
          // the result with metadata so downstream hooks can inspect the source format.
          const parsed = JSON.parse(text, options.reviver);
          return { data: parsed, meta: buildMeta('string') };
        } catch (error) {
          throw createParseError(`Failed to parse JSON: ${error.message}`, 'QKEY_JSON_PARSE_FAILED', error);
        }
      },
      stringify(payload, options = {}, ctx = {}) {
        const value = unwrapPayload(payload);
        const normalised = options.sortKeys ? sortValue(value) : value;
        const replacer = options.replacer ?? null;
        const space = options.space ?? 2;
        // Mirror the commercial build defaults (2-space indent, null replacer) for parity
        // so JSON emitted from either edition stays byte-for-byte identical.
        return JSON.stringify(normalised, replacer, space);
      }
    }
  }
};

function unwrapPayload(payload) {
  if (payload && typeof payload === 'object' && !Array.isArray(payload) && 'data' in payload) {
    return payload.data;
  }
  return payload;
}

function normalizeToString(input, encoding) {
  if (input == null) return '';
  if (typeof input === 'string') {
    return input.trim(); // already a string, just normalize whitespace boundaries
  }
  if (typeof Buffer !== 'undefined' && Buffer.isBuffer && Buffer.isBuffer(input)) {
    return input.toString(encoding).trim(); // Node.js Buffer instance
  }
  if (input instanceof ArrayBuffer) {
    const view = new Uint8Array(input);
    return decodeBytes(view, encoding).trim();
  }
  if (ArrayBuffer.isView && ArrayBuffer.isView(input)) {
    const view = input instanceof Uint8Array ? input : new Uint8Array(input.buffer, input.byteOffset, input.byteLength);
    return decodeBytes(view, encoding).trim();
  }
  throw createParseError(`Unsupported JSON input type: ${typeof input}`, 'QKEY_JSON_UNSUPPORTED_TYPE');
}

function decodeBytes(bytes, encoding) {
  if (typeof TextDecoder === 'function') {
    return new TextDecoder(encoding).decode(bytes);
  }
  if (typeof Buffer !== 'undefined') {
    return Buffer.from(bytes).toString(encoding);
  }
  throw createParseError('No binary decoder available in this runtime', 'QKEY_TEXT_DECODER_MISSING');
}

function sortValue(value) {
  if (Array.isArray(value)) {
    return value.map(sortValue); // sort nested array elements recursively
  }
  if (isPlainObject(value)) {
    return Object.keys(value)
      .sort()
      .reduce((acc, key) => {
        acc[key] = sortValue(value[key]);
        return acc;
      }, {});
  }
  return value;
}

function isPlainObject(candidate) {
  return Boolean(candidate) && Object.getPrototypeOf(candidate) === Object.prototype;
}

function buildMeta(source) {
  return { format: JSON_FORMAT_ID, source };
}

function createParseError(message, code, cause) {
  const error = new SyntaxError(message);
  error.code = code;
  if (cause) error.cause = cause;
  return error;
}

export default jsonFormatExtension;
export { jsonFormatExtension };
