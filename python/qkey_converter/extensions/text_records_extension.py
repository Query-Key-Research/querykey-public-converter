"""
==========================================================================
@fileOverview
GPL-friendly text records extension that mirrors the commercial JavaScript
behaviour for block-structured QKey documents.
@author
Farrel Wilson - Contact@QueryKey.com
@maintainer
Open Source Enablement Guild
@usage
from qkey_converter.extensions import TEXT_RECORDS_EXTENSION
@dependencies
None - standard library only.
@notes
- Activates when consumers pass {'asRecords': True} to parse_text for parity.
@license
GPL-3.0-only. QueryKey is a trademark of Farrel Wilson. All rights reserved.
@timestamp
2025-11-03 12:00:00 PM UTC
==========================================================================
"""

from __future__ import annotations

from typing import Any, Dict, Tuple


def _strip_quotes(value: str) -> str:
    if not value:
        return ''
    first = value[0]
    last = value[-1]
    if (first == '"' and last == '"') or (first == "'" and last == "'"):
        return value[1:-1]  # remove enclosing quotes while keeping inner escapes
    return value


def _normalise_scalar(value: str) -> Any:
    if value == 'null':
        return None
    if value == 'true':
        return True
    if value == 'false':
        return False
    if value and value.replace('.', '', 1).replace('-', '', 1).isdigit():
        try:
            return float(value) if '.' in value else int(value)
        except Exception:  # noqa: BLE001
            return value
    return value


def _parse_block_structured_text(source: str) -> Tuple[Dict[str, Any], Dict[str, Any], list[Dict[str, Any]]]:
    metadata: Dict[str, Any] = {}
    schema: Dict[str, Any] = {}
    records: list[Dict[str, Any]] = []

    current_block = None
    current_record: Dict[str, Any] | None = None

    lines = [line.strip() for line in str(source or '').splitlines()]  # trim upfront so downstream checks stay simple
    for line in lines:
        if not line or line.startswith('//') or line.startswith('#'):
            continue  # ignore comments and blank lines for compatibility with annotated schemas
        if line == '}':
            if current_block == 'record' and current_record:
                records.append(current_record)  # flush the accumulated record once we hit its closing brace
            current_block = None
            current_record = None
            continue
        if line.endswith('{') and ':' in line:
            identifier = line.split(':', 1)[0].strip()
            lowered = identifier.lower()
            if lowered in {'schema', '@schema'}:
                current_block = 'schema'  # accept either "schema" or "@schema" headers for legacy docs
                current_record = None
                continue
            if identifier == '@metadata':
                current_block = 'metadata'
                current_record = None
                continue
            current_block = 'record'
            current_record = {'_id': identifier}
            continue
        if ':' not in line:
            continue
        key, value = line.split(':', 1)
        key = key.strip()
        value = value.strip()
        if not key:
            continue
        if value.endswith(','):
            value = value[:-1].strip()
        normalized = _normalise_scalar(_strip_quotes(value))  # convert literals so downstream JSON consumers see native types
        if current_block == 'metadata':
            metadata[key] = normalized
            continue
        if current_block == 'schema':
            schema[key] = normalized
            continue
        if current_block == 'record' and current_record is not None:
            current_record[key] = normalized
            continue
        metadata[key] = normalized
    return metadata, schema, records


def _after_parse_text(context: Dict[str, Any]) -> None:
    options = context.get('options') or {}
    as_records = options.get('asRecords') or options.get('as_records')
    if as_records is not True:
        return
    source = context.get('input')
    if not isinstance(source, str) or not source.strip():
        return
    metadata, schema, records = _parse_block_structured_text(source)
    base_result = context.get('result')
    enriched: Dict[str, Any] = dict(base_result) if isinstance(base_result, dict) else {}
    if metadata:
        enriched['metadata'] = metadata
    if schema:
        enriched['schema'] = schema
    enriched['records'] = records  # always emit the key so callers can rely on the shape even when empty
    context['result'] = enriched


TEXT_RECORDS_EXTENSION = {
    'id': 'qkey-text-records-extension',
    'name': 'textRecordsExtension',
    'after_parse_text': _after_parse_text,
    'afterParseText': _after_parse_text,
    'formats': {},
}
