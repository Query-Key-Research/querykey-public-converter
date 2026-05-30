/**
 * QKey Public Converter – Text Records extension
 * Replays the classic block-structured text layout whenever callers set
 * { asRecords: true } so the JS build mirrors the Python/GPL behaviour.
 */

const METADATA_HEADER = '@metadata';
const SCHEMA_HEADER = '@schema';

const textRecordsExtension = {
  id: 'qkey-text-records-extension',
  name: 'textRecordsExtension',

  afterParseText(ctx = {}) {
    const options = ctx.options || {};
    // Respect both camelCase and snake_case toggles to match SDK parity.
    const wantsRecords = options.asRecords === true || options.as_records === true;
    if (!wantsRecords) return; // bail out when the caller does not ask for record mode

    const source = typeof ctx.input === 'string' ? ctx.input : '';
    if (!source.trim()) return; // nothing to parse -> leave original result untouched

    const { metadata, schema, records } = parseBlockStructuredText(source);
    const baseResult = ctx.result && typeof ctx.result === 'object' ? { ...ctx.result } : {};

    if (Object.keys(metadata).length) baseResult.metadata = metadata;
    if (Object.keys(schema).length) baseResult.schema = schema;
    baseResult.records = records; // always expose records, even if empty, for consistent shape

    ctx.result = baseResult;
  }
};

function parseBlockStructuredText(raw) {
  const metadata = {};
  const schema = {};
  const records = [];

  let currentSection = null; // null | 'metadata' | 'schema' | 'record'
  let currentRecord = null;

  const lines = String(raw || '')
    .split(/\r?\n/)
    .map((line) => line.trim()); // quick canonicalization lets us parse with simple string ops

  for (const line of lines) {
    if (!line || line.startsWith('//') || line.startsWith('#')) {
      continue; // ignore blank & comment-only lines
    }

    if (line === '}') {
      if (currentSection === 'record' && currentRecord) {
        records.push(currentRecord); // close out the in-flight record before resetting state
      }
      currentSection = null;
      currentRecord = null;
      continue;
    }

    if (line.endsWith('{') && line.includes(':')) {
      const header = line.split(':', 1)[0].trim();
      const headerLower = header.toLowerCase(); // treat SCHEMA or @schema uniformly for backward compatibility
      if (header === METADATA_HEADER) {
        currentSection = 'metadata';
        currentRecord = null;
        continue;
      }
      if (headerLower === 'schema' || headerLower === SCHEMA_HEADER) {
        currentSection = 'schema';
        currentRecord = null;
        continue;
      }
      currentSection = 'record';
      currentRecord = { _id: header.replace(/^@/, '') }; // store original name so stringifyText can replay it
      continue;
    }

    if (!line.includes(':')) {
      continue; // skip malformed rows to avoid throwing inside extensions
    }

    const [rawKey, rawValue] = line.split(':', 1);
    const key = rawKey.trim();
    let value = rawValue.trim();
    if (!key) continue;

    if (value.endsWith(',')) {
      value = value.slice(0, -1).trim();
    }

    const normalized = normalizeScalar(stripQuotes(value)); // coerce string tokens into native types when possible
    if (currentSection === 'metadata') {
      metadata[key] = normalized;
      continue;
    }
    if (currentSection === 'schema') {
      schema[key] = normalized;
      continue;
    }
    if (currentSection === 'record' && currentRecord) {
      currentRecord[key] = normalized;
      continue;
    }
    metadata[key] = normalized;
  }

  return { metadata, schema, records };
}

function stripQuotes(value) {
  if (!value) return '';
  const first = value[0];
  const last = value[value.length - 1];
  if ((first === '"' && last === '"') || (first === "'" && last === "'")) {
    return value.slice(1, -1);
  }
  return value;
}

function normalizeScalar(value) {
  if (value === 'null') return null;
  if (value === 'true') return true;
  if (value === 'false') return false;
  if (/^-?\d+(?:\.\d+)?$/.test(value)) {
    return value.includes('.') ? parseFloat(value) : parseInt(value, 10);
  }
  return value;
}

export default textRecordsExtension;
export { textRecordsExtension };
