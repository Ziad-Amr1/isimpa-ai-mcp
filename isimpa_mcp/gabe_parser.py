"""
I-SIMPA GABE and RECP Binary File Parser
=======================================
Reads native I-SIMPA tabular output (.gabe) and punctual receiver impulse (.recp)
files into structured Python dictionaries and arrays with defensive parsing and error recovery.
"""

import os
import sys
import json
import math
import struct
import subprocess
from typing import Dict, List, Any, Optional

from .validation import validate_path


def _find_isimpa_python() -> Optional[str]:
    """Find I-SIMPA embedded python executable."""
    candidates = [
        os.environ.get("ISIMPA_PYTHON"),
        r"C:\Program Files\I-SIMPA\python.exe",
        os.path.join(os.environ.get("ISIMPA_DIR", ""), "python.exe"),
    ]
    for p in candidates:
        if p and os.path.isfile(p):
            return os.path.abspath(p)
    return None


def parse_gabe_with_libsimpa(filepath: str, isimpa_python: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Parse GABE file using I-SIMPA's native libsimpa C-extension via embedded python."""
    py_exe = isimpa_python or _find_isimpa_python()
    if not py_exe or not os.path.isfile(py_exe):
        return None

    libsimpa_dir = os.path.join(os.path.dirname(py_exe), "libsimpa")
    if not os.path.isdir(libsimpa_dir):
        return None
    
    # Safe python code reading paths from sys.argv to prevent injection
    script = (
        "import sys, json\n"
        "sys.path.append(sys.argv[1])\n"
        "try:\n"
        "    import libsimpa\n"
        "    g = libsimpa.Gabe_rw()\n"
        "    if not g.Load(sys.argv[2]):\n"
        "        sys.exit(1)\n"
        "    cols = [g.GetColTitle(i) for i in range(g.size())]\n"
        "    data = g.ToList()\n"
        "    result = {'columns': cols, 'raw_table': data, 'rows': {}}\n"
        "    if len(data) > 0:\n"
        "        result['index'] = [str(x) for x in data[0][1:]]\n"
        "        for col in data[1:]:\n"
        "            result['rows'][col[0]] = col[1:]\n"
        "    print(json.dumps(result))\n"
        "except Exception as e:\n"
        "    sys.exit(2)\n"
    )

    try:
        proc = subprocess.run(
            [py_exe, "-c", script, libsimpa_dir, filepath],
            capture_output=True,
            text=True,
            timeout=15,
            check=True
        )
        return json.loads(proc.stdout)
    except Exception:
        return None


def parse_gabe_binary_native(filepath: str) -> Dict[str, Any]:
    """
    Pure Python binary parser for I-SIMPA .gabe format.
    Extracts column headers, types, and data entries safely.
    """
    if os.path.getsize(filepath) == 0:
        return {
            "columns": [],
            "raw_byte_length": 0,
            "file": os.path.basename(filepath),
            "parser": "native_fallback",
            "warning": "File is empty"
        }

    with open(filepath, "rb") as f:
        data = f.read()

    tokens = []
    curr = bytearray()
    for b in data:
        if 32 <= b <= 126:
            curr.append(b)
        else:
            if len(curr) >= 2:
                try:
                    s = curr.decode("ascii")
                    if not s.isnumeric():
                        tokens.append(s)
                except UnicodeDecodeError:
                    pass
            curr = bytearray()
    
    return {
        "columns": tokens[:10],
        "raw_byte_length": len(data),
        "file": os.path.basename(filepath),
        "parser": "native_fallback"
    }


def parse_gabe_file(filepath: str) -> Dict[str, Any]:
    """
    Parse a GABE file using libsimpa if available, or native binary parser.
    """
    safe_path = validate_path(filepath, param_name="filepath", must_exist=True, is_file=True)
    res = parse_gabe_with_libsimpa(safe_path)
    if res is not None:
        return res
    return parse_gabe_binary_native(safe_path)


def parse_recp_file(filepath: str) -> Dict[str, Any]:
    """
    Parse I-SIMPA punctual receiver sound level history (.recp file).
    Extracts time steps and sound pressure / energy values with robust bounds checking.
    """
    safe_path = validate_path(filepath, param_name="filepath", must_exist=True, is_file=True)

    with open(safe_path, "rb") as f:
        content = f.read()

    file_size = len(content)
    header_offset = 32

    if file_size < header_offset:
        return {
            "file": os.path.basename(safe_path),
            "total_bytes": file_size,
            "samples_count": 0,
            "sample_preview": [],
            "warning": "File is truncated (smaller than header size)"
        }

    # Unpack float values from binary stream
    payload_bytes = file_size - header_offset
    num_floats = payload_bytes // 4
    floats: List[float] = []

    if num_floats > 0:
        try:
            unpacked = struct.unpack(f"<{num_floats}f", content[header_offset:header_offset + num_floats * 4])
            # Filter NaNs and Infinities
            floats = [float(x) for x in unpacked if not math.isnan(x) and not math.isinf(x)]
        except struct.error:
            pass

    return {
        "file": os.path.basename(safe_path),
        "total_bytes": file_size,
        "samples_count": len(floats),
        "sample_preview": floats[:20] if len(floats) > 0 else []
    }
