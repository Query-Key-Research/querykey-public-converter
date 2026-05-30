"""
==========================================================================
@fileOverview
Lightweight timing extension capturing parse/stringify durations for the GPL
converter. Mirrors the commercial extension API so instrumentation remains
portable across editions.
@author
Farrel Wilson - Contact@QueryKey.com
@maintainer
Open Source Enablement Guild
@usage
from qkey_converter.extensions import TIMING_EXTENSION
@dependencies
Python standard library only.
@notes
- Stores metrics inside context['meta']['_timing'] for consumer inspection.
@license
GPL-3.0-only. QueryKey is a trademark of Farrel Wilson. All rights reserved.
@timestamp
2025-11-03 12:00:00 PM UTC
==========================================================================
"""

from __future__ import annotations

from time import perf_counter
from typing import Any, Dict


def _ensure_timing(ctx: Dict[str, Any]) -> Dict[str, float]:
    ctx.setdefault('meta', {})  # share the same metadata dictionary other hooks rely on
    meta = ctx['meta']
    meta.setdefault('_timing', {})  # stash measurements under _timing to keep JSON outputs tidy
    return meta['_timing']


def _before_parse_text(ctx: Dict[str, Any]) -> None:
    timing = _ensure_timing(ctx)
    timing['parse_text_start'] = perf_counter()  # capture a high resolution baseline (ns precision)


def _after_parse_text(ctx: Dict[str, Any]) -> None:
    timing = _ensure_timing(ctx)
    stop = perf_counter()
    start = timing.pop('parse_text_start', stop)
    timing['parse_text_ms'] = round((stop - start) * 1000, 3)  # milliseconds keep logs human-friendly


def _before_stringify_text(ctx: Dict[str, Any]) -> None:
    timing = _ensure_timing(ctx)
    timing['stringify_text_start'] = perf_counter()


def _after_stringify_text(ctx: Dict[str, Any]) -> None:
    timing = _ensure_timing(ctx)
    stop = perf_counter()
    start = timing.pop('stringify_text_start', stop)
    timing['stringify_text_ms'] = round((stop - start) * 1000, 3)


TIMING_EXTENSION = {
    'id': 'timing-extension',
    'name': 'timingExtension',
    'before_parse_text': _before_parse_text,
    'after_parse_text': _after_parse_text,
    'before_stringify_text': _before_stringify_text,
    'after_stringify_text': _after_stringify_text,
    'beforeParseText': _before_parse_text,
    'afterParseText': _after_parse_text,
    'beforeStringifyText': _before_stringify_text,
    'afterStringifyText': _after_stringify_text,
    'formats': {},
}

__all__ = ['TIMING_EXTENSION']
