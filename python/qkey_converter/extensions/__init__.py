"""
==========================================================================
@fileOverview
Extensions namespace for the GPL QKey converter, exposing bundled community
extensions aligned with the commercial distribution.
@author
Farrel Wilson - Contact@QueryKey.com
@maintainer
Open Source Enablement Guild
@usage
from qkey_converter.extensions import TEXT_RECORDS_EXTENSION
@dependencies
None - standard library only.
@notes
- Additional extensions should be registered here to maintain parity across builds.
@license
GPL-3.0-only. QueryKey is a trademark of Farrel Wilson. All rights reserved.
@timestamp
2025-11-03 12:00:00 PM UTC
==========================================================================
"""

from .json_format_extension import JSON_FORMAT_EXTENSION
from .text_records_extension import TEXT_RECORDS_EXTENSION
from .timing_extension import TIMING_EXTENSION

__all__ = ['TEXT_RECORDS_EXTENSION', 'JSON_FORMAT_EXTENSION', 'TIMING_EXTENSION']
