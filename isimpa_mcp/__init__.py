"""
I-SIMPA AI MCP Package
======================
Model Context Protocol (MCP) server for I-SIMPA 1.3.4 room acoustics simulation suite.
"""

__version__ = "1.0.0"
__author__ = "Ziad Amr"

from .isimpa_client import ISIMPAClient
from .mcp_server import mcp, main

__all__ = ["ISIMPAClient", "mcp", "main", "__version__"]
