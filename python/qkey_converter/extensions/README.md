# QKey Converter Extensions (Python)

**Document Role:** Unclassified
**Author:** legacy/not tracked
**Maintainer:** legacy/not tracked
**Created:** legacy/not tracked
**Last Updated:** 2026-03-24
**Source Of Truth:** This document

The public Python package mirrors the commercial namespace so extension
modules stay portable. Everything defined here becomes available through
`qkey_converter.extensions` and can be auto-registered at import time.

## Bundled extensions

- `text_records_extension.py` – enriches `parse_text()` responses with record
  arrays when `{'asRecords': True}` is passed in the options.
- `json_format_extension.py` – adds support for `QKeyConverter.parse_format('json', ...)`.
- `timing_extension.py` – records parse/stringify durations under
  `context['meta']['_timing']`.

`qkey_converter/__init__.py` automatically calls `QKeyConverter.use()` for each
built-in extension so they are active as soon as you import the package.

## Authoring your own extension

Extensions are plain dictionaries (or classes) that expose hook functions and
optional `formats`. Hook names may be snake_case or camelCase; the converter
normalises both variants.

```python
def _before_parse_text(ctx):
	ctx.setdefault('meta', {})['started'] = True

def _parse_yaml(target, options, helpers):
	data = yaml.safe_load(target)
	return {'data': data}

YAML_EXTENSION = {
	'id': 'yaml-extension',
	'before_parse_text': _before_parse_text,
	'formats': {
		'yaml': {
			'parse': _parse_yaml,
		},
	},
}

QKeyConverter.use(YAML_EXTENSION)
```

Format handlers always receive `(payload, options, helpers)` and should return
data the same way the built-in helpers do. Hooks receive a mutable context with
`input`, `result`, `options`, and `stage` metadata so you can observe or modify
the conversion lifecycle.
