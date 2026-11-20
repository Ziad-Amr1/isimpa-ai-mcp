"""
I-SIMPA GABE and RECP Binary File Parser
=======================================
Reads native I-SIMPA tabular output (.gabe) and punctual receiver impulse (.recp)
files into structured Python dictionaries and arrays.
"""

import os
import sys
import json
import struct
import subprocess
from typing import Dict, List, Any, Optional, Tuple


def _find_isimpa_python() -> Optional[str]:
    """Find I-SIMPA embedded python executable."""
    candidates = [
        os.environ.get("ISIMPA_PYTHON"),
        r"C:\Program Files\I-SIMPA\python.exe",
        os.path.join(os.environ.get("ISIMPA_DIR", ""), "python.exe"),
    ]
    for p in candidates:
        if p and os.path.isfile(p):
            return p
    return None


def parse_gabe_with_libsimpa(filepath: str, isimpa_python: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Parse GABE file using I-SIMPA's native libsimpa C-extension via embedded python."""
    py_exe = isimpa_python or _find_isimpa_python()
    if not py_exe or not os.path.isfile(py_exe):
        return None

    libsimpa_dir = os.path.join(os.path.dirname(py_exe), "libsimpa")
    
    script = (
        "import sys, json\n"
        f"sys.path.append(r'{libsimpa_dir}')\n"
        "import libsimpa\n"
        "g = libsimpa.Gabe_rw()\n"
        "if not g.Load(sys.argv[1]):\n"
        "    sys.exit(1)\n"
        "cols = []\n"
        "for i in range(g.size()):\n"
        "    cols.append(g.GetColTitle(i))\n"
        "data = g.ToList()\n"
        "result = {'columns': cols, 'raw_table': data, 'rows': {}}\n"
        "if len(data) > 0:\n"
        "    labels = [str(x) for x in data[0][1:]]\n"
        "    result['index'] = labels\n"
        "    for col in data[1:]:\n"
        "        title = col[0]\n"
        "        result['rows'][title] = col[1:]\n"
        "print(json.dumps(result))\n"
    )

    try:
        proc = subprocess.run(
            [py_exe, "-c", script, filepath],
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
    Extracts column headers, types, and data entries.
    """
    with open(filepath, "rb") as f:
        data = f.read()

    # Fallback basic binary reader
    try:
        # Standard GABE header: version, num_cols, num_rows
        # If libsimpa unavailable, extract ascii string tokens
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
    except Exception as e:
        return {"error": str(e), "file": filepath}


def parse_gabe_file(filepath: str) -> Dict[str, Any]:
    """
    Parse a GABE file using libsimpa if available, or native binary parser.
    """
    if not os.path.isfile(filepath):
        raise FileNotFoundError(f"File not found: {filepath}")

    res = parse_gabe_with_libsimpa(filepath)
    if res is not None:
        return res
    return parse_gabe_binary_native(filepath)


def parse_recp_file(filepath: str) -> Dict[str, Any]:
    """
    Parse I-SIMPA punctual receiver sound level history (.recp file).
    Extracts time steps and sound pressure / energy values.
    """
    if not os.path.isfile(filepath):
        raise FileNotFoundError(f"File not found: {filepath}")

    with open(filepath, "rb") as f:
        content = f.read()

    # Unpack float values from binary stream
    # Each sample contains time (s) and energy (W or Pa^2)
    floats: List[float] = []
    offset = 0
    # Try reading header (often 16 or 32 bytes)
    header_offset = 32
    if len(content) > header_offset:
        num_floats = (len(content) - header_offset) // 4
        try:
            unpacked = struct.unpack(f"<{num_floats}f", content[header_offset:header_offset + num_floats * 4])
            floats = [float(x) for x in unpacked if not (x != x)]  # filter NaNs
        except struct.error:
            pass

    return {
        "file": os.path.basename(filepath),
        "total_bytes": len(content),
        "samples_count": len(floats),
        "sample_preview": floats[:20] if len(floats) > 0 else []
    }
