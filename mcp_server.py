"""
I-SIMPA AI MCP Server Launcher
==============================
Main launcher for backwards-compatible execution:
    python mcp_server.py
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from isimpa_mcp.mcp_server import mcp, main

if __name__ == "__main__":
    main()
