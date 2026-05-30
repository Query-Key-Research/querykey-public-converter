"""
==========================================================================
@fileOverview
GPL QKey converter core aligned with the commercial engine, providing shared
extension hooks plus text, binary, CSV, and XML helpers for the open edition.
Supports QKeyDB schema formats (implicit/enhanced, single DB and multi DB containers).
@author
Farrel Wilson - Contact@QueryKey.com
@maintainer
Open Source Enablement Guild
@usage
from qkey_converter import QKeyConverter
@dependencies
None - standard library only.
@notes
- Normalizes hook names (snake and camel case) to keep community extensions portable.
- Mirrors commercial format registry behaviour while omitting proprietary codecs.
@license
GPL-3.0-only. QueryKey is a trademark of Farrel Wilson. All rights reserved.
@timestamp
2025-11-03 12:00:00 PM UTC
==========================================================================
"""

from __future__ import annotations

import base64
import csv
import io
import re
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple, Type, Union
import xml.etree.ElementTree as ET


def _is_likely_qkeydb(text: str) -> bool:
    if not isinstance(text, str):
        return False
    return bool(re.search(r'(^|\n)\s*@metadata\s*\{', text)) or bool(re.search(r'(^|\n)\s*tables\s*:?\s*\{', text))


def _tokenize_qkeydb(src: str) -> List[Tuple[str, Any]]:
    tokens: List[Tuple[str, Any]] = []
    i = 0
    length = len(src)

    def is_ws(ch: str) -> bool:
        return ch in (' ', '\t', '\n', '\r')

    def is_ident_start(ch: str) -> bool:
        return ch.isalpha() or ch in ('_', '@')

    def is_ident(ch: str) -> bool:
        return ch.isalnum() or ch in ('_', '@', '.', '-')

    while i < length:
        ch = src[i]
        if is_ws(ch):
            i += 1
            continue
        if ch == '/' and i + 1 < length and src[i + 1] == '/':
            while i < length and src[i] != '\n':
                i += 1
            continue
        if ch == '#':
            while i < length and src[i] != '\n':
                i += 1
            continue
        if ch == '/' and i + 1 < length and src[i + 1] == '*':
            i += 2
            while i + 1 < length and not (src[i] == '*' and src[i + 1] == '/'):
                i += 1
            i += 2
            continue
        if ch in '{}[]:(),':
            tokens.append(('punct', ch))
            i += 1
            continue
        if ch == '"':
            j = i + 1
            out = ''
            while j < length:
                cj = src[j]
                if cj == '\\':
                    nxt = src[j + 1] if j + 1 < length else ''
                    if nxt == 'n':
                        out += '\n'
                        j += 2
                        continue
                    if nxt == 'r':
                        out += '\r'
                        j += 2
                        continue
                    if nxt == 't':
                        out += '\t'
                        j += 2
                        continue
                    out += nxt
                    j += 2
                    continue
                if cj == '"':
                    break
                out += cj
                j += 1
            tokens.append(('string', out))
            i = j + 1
            continue
        if ch == '-' or ch.isdigit():
            j = i + 1 if ch == '-' else i
            if ch == '-':
                j = i + 1
            while j < length and src[j].isdigit():
                j += 1
            if j < length and src[j] == '.':
                j += 1
                while j < length and src[j].isdigit():
                    j += 1
            raw = src[i:j]
            try:
                num = float(raw) if '.' in raw else int(raw)
            except Exception:
                num = raw
            tokens.append(('number', num))
            i = j
            continue
        if is_ident_start(ch):
            j = i + 1
            while j < length and is_ident(src[j]):
                j += 1
            raw = src[i:j]
            tokens.append(('identifier', raw))
            i = j
            continue
        i += 1

    return tokens


def _parse_qkeydb_text(text: str) -> Dict[str, Any]:
    src = str(text or '')
    tokens = _tokenize_qkeydb(src)
    pos = 0

    def peek():
        return tokens[pos] if pos < len(tokens) else None

    def next_tok():
        nonlocal pos
        tok = tokens[pos]
        pos += 1
        return tok

    def parse_value():
        t = peek()
        if t is None:
            raise SyntaxError('Unexpected end of input')
        ttype, tval = t
        if ttype == 'punct' and tval == '{':
            return parse_object()
        if ttype == 'punct' and tval == '[':
            return parse_array()
        if ttype == 'string':
            next_tok()
            return tval
        if ttype == 'number':
            next_tok()
            return tval
        if ttype == 'identifier':
            if tval in ('true', 'false'):
                next_tok()
                return tval == 'true'
            if tval == 'null':
                next_tok()
                return None
            # Handle function-like tokens (e.g. UUID("..."))
            if pos + 1 < len(tokens):
                t2 = tokens[pos + 1]
                if t2[0] == 'punct' and t2[1] == '(':
                    fn = tval
                    next_tok()  # fn
                    next_tok()  # (
                    inner = parse_value()
                    if peek() and peek()[0] == 'punct' and peek()[1] == ')':
                        next_tok()
                    if fn.upper() == 'UUID' and isinstance(inner, str):
                        return f'UUID("{inner}")'
                    inner_repr = f'"{inner}"' if isinstance(inner, str) else str(inner)
                    return f'{fn}({inner_repr})'
            next_tok()
            return tval
        raise SyntaxError('Unexpected token')

    def parse_object():
        obj: Dict[str, Any] = {}
        if peek() and peek()[0] == 'punct' and peek()[1] == '{':
            next_tok()
        while pos < len(tokens):
            t = peek()
            if t is None:
                break
            if t[0] == 'punct' and t[1] == '}':
                next_tok()
                break
            if t[0] == 'punct' and t[1] == ',':
                next_tok()
                continue
            if t[0] not in ('identifier', 'string'):
                raise SyntaxError('Expected key')
            key = next_tok()[1]
            if peek() and peek()[0] == 'punct' and peek()[1] == ':':
                next_tok()
            val = parse_value()
            obj[key] = val
            if peek() and peek()[0] == 'punct' and peek()[1] == ',':
                next_tok()
        return obj

    def parse_array():
        arr: List[Any] = []
        if peek() and peek()[0] == 'punct' and peek()[1] == '[':
            next_tok()
        while pos < len(tokens):
            t = peek()
            if t is None:
                break
            if t[0] == 'punct' and t[1] == ']':
                next_tok()
                break
            if t[0] == 'punct' and t[1] == ',':
                next_tok()
                continue
            arr.append(parse_value())
            if peek() and peek()[0] == 'punct' and peek()[1] == ',':
                next_tok()
        return arr

    def parse_document():
        root: Dict[str, Any] = {}
        while pos < len(tokens):
            t = peek()
            if t is None:
                break
            if t[0] == 'punct' and t[1] == ',':
                next_tok()
                continue
            if t[0] not in ('identifier', 'string'):
                next_tok()
                continue
            key = next_tok()[1]
            if peek() and peek()[0] == 'punct' and peek()[1] == ':':
                next_tok()
            val = parse_value()
            root[key] = val
            if peek() and peek()[0] == 'punct' and peek()[1] == ',':
                next_tok()
        return root

    return parse_document()


def _is_qkeydb_root(obj: Any) -> bool:
    return isinstance(obj, dict) and (
        '@metadata' in obj or '@schema' in obj or 'tables' in obj
    )


def _stringify_qkeydb_value(value: Any, indent: str, depth: int) -> str:
    if value is None:
        return 'null'
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, str):
        escaped = value.replace('\\', '\\\\').replace('"', '\\"')
        return f"\"{escaped}\""
    if isinstance(value, list):
        if not value:
            return '[]'
        inner = ",\n".join(
            f"{indent * (depth + 1)}{_stringify_qkeydb_value(v, indent, depth + 1)}" for v in value
        )
        return f"[\n{inner}\n{indent * depth}]"
    if isinstance(value, dict):
        if not value:
            return '{}'
        inner = ",\n".join(
            f"{indent * (depth + 1)}{k}: {_stringify_qkeydb_value(v, indent, depth + 1)}" for k, v in value.items()
        )
        return f"{{\n{inner}\n{indent * depth}}}"
    escaped = str(value).replace('\\', '\\\\').replace('"', '\\"')
    return f"\"{escaped}\""


def _stringify_qkeydb_root(obj: Dict[str, Any]) -> str:
    indent = '  '
    out: List[str] = []
    if '@metadata' in obj:
        out.append(f"@metadata {_stringify_qkeydb_value(obj['@metadata'], indent, 0)}")
    if '@schema' in obj:
        out.append(f"@schema {_stringify_qkeydb_value(obj['@schema'], indent, 0)}")
    if 'tables' in obj:
        out.append(f"tables: {_stringify_qkeydb_value(obj['tables'], indent, 0)}")
    for k, v in obj.items():
        if k in ('@metadata', '@schema', 'tables'):
            continue
        out.append(f"{k}: {_stringify_qkeydb_value(v, indent, 0)}")
    return "\n".join(out) + ("\n" if out else "")

ExtensionType = Any


class QKeyConverter:
    _extensions: List[ExtensionType] = []
    _format_parsers: Dict[str, Callable[..., Any]] = {}
    _format_stringifiers: Dict[str, Callable[..., Any]] = {}

    # ------------------------------------------------------------------
    # Extension management
    # ------------------------------------------------------------------
    @classmethod
    def use(cls, extension: ExtensionType) -> "Type[QKeyConverter]":
        if extension is None:
            return cls
        ext = extension
        if callable(ext) and not isinstance(ext, type):
            try:
                produced = ext({'qkey': cls})
                if produced and isinstance(produced, dict):
                    ext = produced
            except Exception:  # noqa: BLE001
                return cls
        if not isinstance(ext, dict) and not hasattr(ext, 'id') and not hasattr(ext, 'name'):
            return cls
        identifier = None
        if isinstance(ext, dict):
            identifier = ext.get('id') or ext.get('name')
        else:
            identifier = getattr(ext, 'id', None) or getattr(ext, 'name', None)
        if identifier and any((getattr(e, 'id', None) or getattr(e, 'name', None) or (e.get('id') if isinstance(e, dict) else None)) == identifier for e in cls._extensions):
            return cls
        cls._extensions.append(ext)
        formats = None
        if isinstance(ext, dict):
            formats = ext.get('formats')
        else:
            formats = getattr(ext, 'formats', None)
        if isinstance(formats, dict):
            for name, handler in formats.items():
                key = str(name).lower()
                parse_fn = handler.get('parse') if isinstance(handler, dict) else getattr(handler, 'parse', None)
                stringify_fn = handler.get('stringify') if isinstance(handler, dict) else getattr(handler, 'stringify', None)
                if callable(parse_fn):
                    cls._format_parsers[key] = parse_fn
                if callable(stringify_fn):
                    cls._format_stringifiers[key] = stringify_fn
        on_register = None
        if isinstance(ext, dict):
            on_register = ext.get('on_register') or ext.get('onRegister')
        else:
            on_register = getattr(ext, 'on_register', None) or getattr(ext, 'onRegister', None)
        if callable(on_register):
            try:
                on_register({'qkey': cls})
            except Exception:  # noqa: BLE001
                pass
        return cls

    @classmethod
    def list_extensions(cls) -> List[str]:
        labels: List[str] = []
        for ext in cls._extensions:
            if isinstance(ext, dict):
                labels.append(str(ext.get('id') or ext.get('name') or '[anonymous]'))
            else:
                labels.append(str(getattr(ext, 'id', None) or getattr(ext, 'name', None) or '[anonymous]'))
        return labels

    @classmethod
    def register_format(cls, name: str, parse_fn: Optional[Callable[..., Any]], stringify_fn: Optional[Callable[..., Any]] = None) -> "Type[QKeyConverter]":
        if not name:
            return cls
        key = str(name).lower()
        if callable(parse_fn):
            cls._format_parsers[key] = parse_fn
        if callable(stringify_fn):
            cls._format_stringifiers[key] = stringify_fn
        return cls

    @classmethod
    def _hook_variants(cls, name: str) -> List[str]:
        variants = [name]
        if '_' in name:
            parts = name.split('_')
            camel = parts[0] + ''.join(part.capitalize() for part in parts[1:])
            variants.append(camel)
        else:
            snake = re.sub(r'(?<!^)([A-Z])', r'_\1', name).lower()
            variants.append(snake)
        seen: List[str] = []
        for variant in variants:
            if variant and variant not in seen:
                seen.append(variant)
        return seen

    @classmethod
    def _run_hook(cls, hook: str, context: Dict[str, Any]) -> None:
        for ext in cls._extensions:
            for variant in cls._hook_variants(hook):
                fn = None
                if isinstance(ext, dict):
                    candidate = ext.get(variant)
                    if callable(candidate):
                        fn = candidate
                else:
                    candidate = getattr(ext, variant, None)
                    if callable(candidate):
                        fn = candidate
                if not fn:
                    continue
                try:
                    fn(context)
                except Exception:  # noqa: BLE001
                    continue
                break

    # ------------------------------------------------------------------
    # Text helpers
    # ------------------------------------------------------------------
    @classmethod
    def parse_text(cls, qkey_text: Union[str, bytes], options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        opts = options or {}
        if isinstance(qkey_text, bytes):
            text_input = qkey_text.decode('utf-8', errors='ignore')
        else:
            text_input = str(qkey_text or '')
        before_ctx = {'stage': 'before_parse_text', 'format': 'text', 'input': text_input, 'options': opts}
        cls._run_hook('before_parse_text', before_ctx)
        text_to_parse = str(before_ctx.get('input', text_input))
        if _is_likely_qkeydb(text_to_parse):
            parsed = _parse_qkeydb_text(text_to_parse)
            after_ctx = {'stage': 'after_parse_text', 'format': 'text', 'input': text_to_parse, 'options': opts, 'result': parsed}
            cls._run_hook('after_parse_text', after_ctx)
            final_result = after_ctx.get('result', parsed)
            return final_result if isinstance(final_result, dict) else parsed
        lines = text_to_parse.split('\n')
        result: Dict[str, Any] = {'metadata': {}, 'schema': {}, 'records': []}
        current_record: Dict[str, Any] = {}
        record_name = ''
        for line in lines:
            item = (line or '').strip()
            if not item or item.startswith('//'):
                continue
            if ': {' in item:
                record_name = item.split(':', 1)[0].strip()
                current_record = {}
            elif item == '}' and record_name:
                if current_record:
                    snapshot = dict(current_record)
                    snapshot['_id'] = record_name
                    result['records'].append(snapshot)
                current_record = {}
                record_name = ''
            elif ':' in item and record_name:
                key, value = item.split(':', 1)
                normalized = value.strip().strip('"').strip(',')
                current_record[key.strip()] = normalized
        after_ctx = {'stage': 'after_parse_text', 'format': 'text', 'input': text_to_parse, 'options': opts, 'result': result}
        cls._run_hook('after_parse_text', after_ctx)
        final_result = after_ctx.get('result', result)
        return final_result if isinstance(final_result, dict) else result

    @classmethod
    def stringify_text(cls, json_obj: Dict[str, Any], options: Optional[Dict[str, Any]] = None) -> str:
        opts = options or {}
        before_ctx = {'stage': 'before_stringify_text', 'format': 'text', 'data': json_obj, 'options': opts}
        cls._run_hook('before_stringify_text', before_ctx)
        payload = before_ctx.get('data', json_obj) or {}
        if _is_qkeydb_root(payload):
            output_text = _stringify_qkeydb_root(payload)
            after_ctx = {'stage': 'after_stringify_text', 'format': 'text', 'data': payload, 'options': opts, 'output': output_text}
            cls._run_hook('after_stringify_text', after_ctx)
            result_text = after_ctx.get('output', output_text)
            return str(result_text) if result_text is not None else output_text
        text_lines: List[str] = []
        metadata = payload.get('metadata') if isinstance(payload, dict) else None
        if isinstance(metadata, dict) and metadata:
            text_lines.append('@metadata: {')
            for key, value in metadata.items():
                text_lines.append(f'  {key}: "{value}"')
            text_lines.append('}')
        schema = payload.get('schema') if isinstance(payload, dict) else None
        if isinstance(schema, dict) and schema:
            text_lines.append('@schema: {')
            for key, value in schema.items():
                text_lines.append(f'  {key}: "{value}"')
            text_lines.append('}')
        records = payload.get('records') if isinstance(payload, dict) else None
        if isinstance(records, Iterable):
            for record in records:
                if not isinstance(record, dict):
                    continue
                record_name = record.get('_id', 'record')
                text_lines.append(f'{record_name}: {{')
                for key, value in record.items():
                    if key == '_id':
                        continue
                    text_lines.append(f'  {key}: "{value}"')
                text_lines.append('}')
        output_text = '\n'.join(text_lines)
        after_ctx = {'stage': 'after_stringify_text', 'format': 'text', 'data': payload, 'options': opts, 'output': output_text}
        cls._run_hook('after_stringify_text', after_ctx)
        result_text = after_ctx.get('output', output_text)
        return str(result_text) if result_text is not None else output_text

    # ------------------------------------------------------------------
    # Binary helpers
    # ------------------------------------------------------------------
    @classmethod
    def parse_binary(cls, qkb_buffer: Union[bytes, bytearray, memoryview, str], options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        opts = options or {}
        before_ctx = {'stage': 'before_parse_binary', 'format': 'binary', 'input': qkb_buffer, 'options': opts}
        cls._run_hook('before_parse_binary', before_ctx)
        candidate = before_ctx.get('input', qkb_buffer)
        try:
            if isinstance(candidate, str):
                text = candidate
            elif isinstance(candidate, (bytes, bytearray, memoryview)):
                text = bytes(candidate).decode('utf-8', errors='ignore')
            else:
                text = str(candidate or '')
            parsed = cls.parse_text(text, opts)
        except Exception:  # noqa: BLE001
            parsed = {'metadata': {}, 'schema': {}, 'records': []}
        after_ctx = {'stage': 'after_parse_binary', 'format': 'binary', 'input': candidate, 'options': opts, 'result': parsed}
        cls._run_hook('after_parse_binary', after_ctx)
        final_result = after_ctx.get('result', parsed)
        return final_result if isinstance(final_result, dict) else parsed

    @classmethod
    def stringify_binary(cls, json_obj: Dict[str, Any], options: Optional[Dict[str, Any]] = None) -> bytes:
        opts = options or {}
        before_ctx = {'stage': 'before_stringify_binary', 'format': 'binary', 'data': json_obj, 'options': opts}
        cls._run_hook('before_stringify_binary', before_ctx)
        payload = before_ctx.get('data', json_obj) or {}
        text = cls.stringify_text(payload, opts)
        buffer = text.encode('utf-8')
        after_ctx = {'stage': 'after_stringify_binary', 'format': 'binary', 'data': payload, 'options': opts, 'output': buffer}
        cls._run_hook('after_stringify_binary', after_ctx)
        final_value = after_ctx.get('output', buffer)
        return bytes(final_value) if isinstance(final_value, (bytes, bytearray, memoryview)) else buffer

    # ------------------------------------------------------------------
    # CSV helpers
    # ------------------------------------------------------------------
    @classmethod
    def parse_csv(cls, csv_text: Union[str, bytes]) -> Dict[str, Any]:
        if isinstance(csv_text, bytes):
            text = csv_text.decode('utf-8', errors='ignore')
        else:
            text = str(csv_text or '')
        reader = csv.DictReader(io.StringIO(text))
        records: List[Dict[str, Any]] = []
        for row in reader:
            record = {(k or '').strip(): (v.strip() if isinstance(v, str) else '') for k, v in row.items()}
            records.append(record)
        return {'records': records}

    @classmethod
    def stringify_csv(cls, json_obj: Dict[str, Any]) -> str:
        records = json_obj.get('records') if isinstance(json_obj, dict) else None
        if not records:
            return ''
        first = records[0]
        if not isinstance(first, dict):
            return ''
        headers = [key for key in first.keys() if key != '_id']
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=headers)
        writer.writeheader()
        for record in records:
            if not isinstance(record, dict):
                continue
            writer.writerow({key: record.get(key, '') for key in headers})
        return output.getvalue()

    # ------------------------------------------------------------------
    # XML helpers
    # ------------------------------------------------------------------
    @classmethod
    def parse_xml(cls, xml_text: Union[str, bytes]) -> Dict[str, Any]:
        try:
            text = xml_text.decode('utf-8') if isinstance(xml_text, bytes) else str(xml_text or '')
            root = ET.fromstring(text)
            records: List[Dict[str, Any]] = []
            for record_elem in root.findall('.//record'):
                record: Dict[str, Any] = {}
                for child in record_elem:
                    record[child.tag] = child.text or ''
                records.append(record)
            return {'records': records}
        except Exception:  # noqa: BLE001
            return {'records': []}

    @classmethod
    def stringify_xml(cls, json_obj: Dict[str, Any]) -> str:
        records = json_obj.get('records') if isinstance(json_obj, dict) else None
        if not records:
            return '<records></records>'
        root = ET.Element('records')
        for record in records:
            if not isinstance(record, dict):
                continue
            record_elem = ET.SubElement(root, 'record')
            for key, value in record.items():
                if key == '_id':
                    continue
                child = ET.SubElement(record_elem, key)
                child.text = str(value)
        return ET.tostring(root, encoding='unicode')

    # ------------------------------------------------------------------
    # Format registry / helpers
    # ------------------------------------------------------------------
    @classmethod
    def parse_format(cls, name: str, input_value: Any, options: Optional[Dict[str, Any]] = None) -> Any:
        key = str(name or 'text').lower()
        if key in cls._format_parsers:
            return cls._format_parsers[key](input_value, options or {}, {'qkey': cls})
        if key == 'text':
            return cls.parse_text(input_value, options)
        if key == 'binary':
            return cls.parse_binary(input_value, options)
        if key == 'csv':
            return cls.parse_csv(input_value)
        if key == 'xml':
            return cls.parse_xml(input_value)
        return {'metadata': {}, 'schema': {}, 'records': []}

    @classmethod
    def stringify_format(cls, name: str, data: Any, options: Optional[Dict[str, Any]] = None) -> Any:
        key = str(name or 'text').lower()
        if key in cls._format_stringifiers:
            return cls._format_stringifiers[key](data, options or {}, {'qkey': cls})
        if key == 'text':
            return cls.stringify_text(data, options)
        if key == 'binary':
            return cls.stringify_binary(data, options)
        if key == 'csv':
            return cls.stringify_csv(data)
        if key == 'xml':
            return cls.stringify_xml(data)
        return ''

    @classmethod
    def parse(cls, input_value: Any, options: Optional[Dict[str, Any]] = None) -> Any:
        opts = options or {}
        if 'format' in opts:
            return cls.parse_format(opts['format'], input_value, opts)
        if isinstance(input_value, (bytes, bytearray, memoryview)):
            return cls.parse_binary(input_value, opts)
        if isinstance(input_value, str):
            return cls.parse_text(input_value, opts)
        return input_value

    @classmethod
    def stringify(cls, data: Any, options: Optional[Dict[str, Any]] = None) -> Any:
        opts = options or {}
        if opts.get('format'):
            return cls.stringify_format(opts['format'], data, opts)
        if opts.get('binary') is True:
            return cls.stringify_binary(data, opts)
        return cls.stringify_text(data, opts)

    # ------------------------------------------------------------------
    # Validation helpers
    # ------------------------------------------------------------------
    @staticmethod
    def validate_ethereum_address(address: str) -> bool:
        return isinstance(address, str) and bool(re.match(r'^0x[0-9a-fA-F]{40}$', address))

    @staticmethod
    def validate_bitcoin_address(address: str) -> bool:
        if not isinstance(address, str):
            return False
        if re.match(r'^[13][a-km-zA-HJ-NP-Z1-9]{25,34}$', address):
            return True
        return bool(re.match(r'^(bc1|tb1)[ac-hj-np-z02-9]{11,71}$', address))

    @staticmethod
    def validate_signature(signature: str) -> bool:
        return isinstance(signature, str) and len(signature.strip()) > 0

    @staticmethod
    def is_hex(text: str) -> bool:
        return isinstance(text, str) and bool(re.match(r'^[0-9a-fA-F]+$', text))

    @staticmethod
    def is_base64(text: str) -> bool:
        if not isinstance(text, str):
            return False
        try:
            base64.b64decode(text, validate=True)
            return True
        except Exception:  # noqa: BLE001
            return False

    @staticmethod
    def validate_tx_hash(tx_hash: str) -> bool:
        return isinstance(tx_hash, str) and bool(re.match(r'^0x[a-fA-F0-9]{64}$', tx_hash))

    @staticmethod
    def validate_nft_token_id(token_id: str) -> bool:
        return isinstance(token_id, str) and (token_id.isdigit() or QKeyConverter.is_hex(token_id))

    @staticmethod
    def validate_qkey_text(qkey_text: str) -> bool:
        if not isinstance(qkey_text, str):
            return False
        if ': {' in qkey_text:
            return True
        if re.search(r'(^|\n)\s*@metadata\s*\{', qkey_text) or re.search(r'(^|\n)\s*tables\s*:?\s*\{', qkey_text):
            return True
        return False

    @staticmethod
    def validate_qkb(qkb_buffer: Union[bytes, bytearray, memoryview]) -> bool:
        if not isinstance(qkb_buffer, (bytes, bytearray, memoryview)):
            return False
        return len(qkb_buffer) > 0

    # ------------------------------------------------------------------
    # Commercial feature notices
    # ------------------------------------------------------------------
    @staticmethod
    def use_advanced_compression() -> bool:
        print('Warning: Advanced QKB compression is a commercial feature. Using basic compression instead.')
        print('For commercial licensing options, contact sales@Querykey.com')
        return False

    @staticmethod
    def use_streaming_api() -> bool:
        print('Warning: Streaming API is a commercial feature not available in the open source edition.')
        print('For commercial licensing options, contact sales@Querykey.com')
        return False

    @staticmethod
    def use_enterprise_security_features() -> bool:
        print('Warning: Enterprise security features are not available in the open source edition.')
        print('For commercial licensing options, contact sales@Querykey.com')
        return False

    @staticmethod
    def use_high_performance_binary() -> bool:
        print('Warning: High-performance binary format is a commercial feature.')
        print('For commercial licensing options, contact sales@Querykey.com')
        return False


__all__ = ['QKeyConverter']
__version__ = '1.0.1'
__author__ = 'Farrel Wilson'
__email__ = 'contact@querykey.com'
