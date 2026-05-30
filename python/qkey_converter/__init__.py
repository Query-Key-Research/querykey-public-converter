"""
==========================================================================
@fileOverview
Core package namespace for the GPL QKey converter, exporting the public
converter and bundled extensions.
@author
Farrel Wilson - Contact@QueryKey.com
@maintainer
Open Source Enablement Guild
@usage
from qkey_converter import QKeyConverter, extensions
@dependencies
None - standard library only.
@notes
- Keeps module structure in sync with the commercial package for compatibility.
@license
GPL-3.0-only. QueryKey is a trademark of Farrel Wilson. All rights reserved.
@timestamp
2025-11-03 12:00:00 PM UTC
==========================================================================
"""

from .qkey_converter import QKeyConverter
from . import extensions

__all__ = ['QKeyConverter', 'extensions']
