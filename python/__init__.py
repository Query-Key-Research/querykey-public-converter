"""
==========================================================================
@fileOverview
Public QKey converter entrypoint that mirrors the commercial surface while
exposing GPL-safe extensions for the open distribution.
@author
Farrel Wilson - Contact@QueryKey.com
@maintainer
Open Source Enablement Guild
@usage
from qkey_converter import QKeyConverter
@dependencies
None - standard library only.
@notes
- Auto-registers textRecordsExtension to preserve parity with the commercial engine.
@license
GPL-3.0-only. QueryKey is a trademark of Farrel Wilson. All rights reserved.
@timestamp
2025-11-03 12:00:00 PM UTC
==========================================================================
"""

from .qkey_converter import QKeyConverter, extensions
from .qkey_converter.extensions import (
	JSON_FORMAT_EXTENSION,
	TEXT_RECORDS_EXTENSION,
	TIMING_EXTENSION,
)

for _extension in (TEXT_RECORDS_EXTENSION, JSON_FORMAT_EXTENSION, TIMING_EXTENSION):
	QKeyConverter.use(_extension)
del _extension

__all__ = ['QKeyConverter', 'extensions', 'TEXT_RECORDS_EXTENSION', 'JSON_FORMAT_EXTENSION', 'TIMING_EXTENSION']
__version__ = '1.0.1'
__author__ = 'Farrel Wilson'
__email__ = 'contact@querykey.com'
