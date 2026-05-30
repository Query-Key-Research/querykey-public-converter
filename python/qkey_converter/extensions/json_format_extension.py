"""
==========================================================================
@fileOverview
JSON format extension shared with the commercial build while keeping the
implementation GPL-friendly. Provides a clean parse/stringify surface so the
converter can round-trip JSON payloads directly through the extension registry.
@author
Farrel Wilson - Contact@QueryKey.com
@maintainer
Open Source Enablement Guild
@usage
from qkey_converter.extensions import JSON_FORMAT_EXTENSION
@dependencies
Python standard library only.
@notes
- Adds the "json" format to parse_format/stringify_format.
@license
GPL-3.0-only. QueryKey is a trademark of Farrel Wilson. All rights reserved.
@timestamp
2025-11-03 12:00:00 PM UTC
==========================================================================
"""

from __future__ import annotations

import json
from typing import Any, Dict

_DEFAULT_ENCODING = 'utf-8'
_JSON_META = {'format': 'json'}


def _normalize_input(target: Any, encoding: str) -> str:
    if target is None:
        return ''
    if isinstance(target, str):
        return target.strip()  # hot path – most callers already provide strings
    if isinstance(target, (bytes, bytearray, memoryview)):
        return bytes(target).decode(encoding, errors='ignore').strip()
    if hasattr(target, 'read'):
        return str(target.read() or '').strip()  # lightweight support for file-like objects
    return str(target).strip()


def _parse_json(target: Any, options: Dict[str, Any] | None, ctx: Dict[str, Any] | None) -> Dict[str, Any]:
    opts = options or {}
    encoding = opts.get('encoding', _DEFAULT_ENCODING)
    text = _normalize_input(target, encoding)
    if not text:
        if opts.get('allow_empty'):
            return {'data': None, 'meta': {**_JSON_META, 'source': 'empty'}}
        raise ValueError('JSON input is empty. Pass allow_empty=True to suppress this error.')
    try:
        parsed = json.loads(
            text,
            object_hook=opts.get('object_hook'),
            parse_float=opts.get('parse_float'),
            parse_int=opts.get('parse_int'),
        )  # delegate to stdlib so behaviour matches the commercial runtime exactly
        return {'data': parsed, 'meta': {**_JSON_META, 'source': 'string'}}
    except json.JSONDecodeError as exc:  # noqa: F841 - context for new error
        raise ValueError(f'Failed to parse JSON: {exc.msg}') from exc


def _unwrap_payload(payload: Any) -> Any:
    if isinstance(payload, dict) and 'data' in payload:
        return payload['data']  # the converter passes {'data': value, 'meta': {...}} to format hooks
    return payload


def _sort_value(value: Any) -> Any:
    if isinstance(value, list):
        return [_sort_value(item) for item in value]
    if isinstance(value, dict):
        return {key: _sort_value(value[key]) for key in sorted(value)}
    return value


def _stringify_json(payload: Any, options: Dict[str, Any] | None, ctx: Dict[str, Any] | None) -> str:
    opts = options or {}
    value = _unwrap_payload(payload)
    if opts.get('sort_keys'):
        value = _sort_value(value)  # deep sort ensures deterministic output for signing / hashing
    indent = opts.get('indent', 2)
    ensure_ascii = opts.get('ensure_ascii', False)
    return json.dumps(value, indent=indent, ensure_ascii=ensure_ascii, default=opts.get('default'))


JSON_FORMAT_EXTENSION = {
    'id': 'json-format-extension',
    'name': 'jsonFormatExtension',
    'formats': {
        'json': {
            'parse': _parse_json,
            'stringify': _stringify_json,
        },
    },
}

__all__ = ['JSON_FORMAT_EXTENSION']
