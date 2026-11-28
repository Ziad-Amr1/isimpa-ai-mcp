# I-SIMPA AI MCP Server (Room Acoustics Automation)

An AI Model Context Protocol (MCP) server and automation suite for **I-SIMPA 1.3.4** room acoustic simulation software. Connect AI assistants (such as Google Antigravity, Claude Desktop, Cursor, or OpenCode) directly to I-SIMPA to automate 3D tetrahedral meshing (TetGen), Classical Theory (Sabine & Eyring equations), SPPS energetic particle tracing, binary result parsing (.gabe / .recp), and ISO 3382 acoustic parameters calculation.

---

## Architecture Overview

```
+-------------------------------------------------------------+
| AI Agent / Client (Claude, Antigravity, Cursor)             |
+-------------------------------------------------------------+
                               |
                        MCP Protocol (JSON-RPC stdio)
                               v
+-------------------------------------------------------------+
| I-SIMPA FastMCP Server (mcp_server.py / isimpa-mcp)         |
| Exposes 13 standard room acoustics MCP tools                |
+-------------------------------------------------------------+
   |             |                 |                 |
   v             v                 v                 v
+-----------+ +---------------+ +-----------------+ +---------------+
| Solver    | | Config        | | Binary Parsers  | | Standards     |
| Client    | | Builder       | | GABE & RECP     | | ISO 3382 &    |
| SPPS/TC   | | XML generator | | libsimpa        | | DIN 18041     |
+-----------+ +---------------+ +-----------------+ +---------------+
```

---

## Key Features

- **Automated Solver Execution**: Run `spps.exe` (particle tracing) and `classicalTheory.exe` headlessly with timeout management and process log capture.
- **Project Structure Validation**: Automatically scaffolds compliant project workspaces including the 5 mandatory subdirectories required by SPPS (`Intensity animation/`, `Punctual receivers/`, `Surface receiver/`, `Particles/`, `loudspeakers/`).
- **Dynamic Config Generation**: Programmatically build `config.xml` files with arbitrary sources (positions, power levels, directivity), punctual receivers, and material spectrums.
- **TetGen 3D Meshing**: Invokes TetGen (`-Qpq1.414An`) on boundary `.poly` models to create valid volumetric tetrahedral meshes (`tetramesh.mbin`).
- **Native Binary Parsers**: Parse I-SIMPA's proprietary `.gabe` tabular files and `.recp` punctual receiver impulse responses into clean Python dictionaries.
- **ISO 3382 Room Acoustic Metrics**:
  - $T_{30}$ and $T_{20}$ Reverberation Time via Schroeder backwards integration
  - $EDT$ (Early Decay Time)
  - $C_{50}$ (Speech Clarity) & $C_{80}$ (Music Clarity)
  - $D_{50}$ (Sound Definition) & $T_s$ (Center Time)
  - Relative Sound Pressure Level ($SPL$)
- **Architectural Material Database**: Standard octave-band absorption ($\alpha$) and scattering ($s$) coefficients (125 Hz to 4000 Hz) across 8 architectural categories.
- **Acoustic Standards Benchmarking**: Compare simulated metrics directly against international standards (ISO 3382, DIN 18041, BB93, ANSI S12.60) across educational, performance, commercial, and sacred spaces.

---

## Requirements

- **Python**: 3.10, 3.11, or 3.12
- **I-SIMPA**: Version 1.3.4 (typically located at `C:\Program Files\I-SIMPA`) for running external solvers (`spps.exe`, `classicalTheory.exe`, `tetgen.exe`).
- *Note:* Analysis, parameter calculation, GABE/RECP parsing, and configuration building can run headlessly on any platform (Windows, Linux, macOS).

---

## Installation & Setup

### 1. Install Package
```bash
git clone https://github.com/Ziad-Amr1/isimpa-ai-mcp.git
cd isimpa-ai-mcp
pip install -e .
```

### 2. Install Development & Test Dependencies
```bash
pip install -e ".[test]"
```

### 3. Run Automated Tests
```bash
pytest -v
```

---

## MCP Client Configuration

Add the server to your MCP client configuration:

### Claude Desktop (`claude_desktop_config.json`)
```json
{
  "mcpServers": {
    "isimpa": {
      "command": "isimpa-mcp",
      "env": {
        "ISIMPA_DIR": "C:\\Program Files\\I-SIMPA"
      }
    }
  }
}
```

### Antigravity (`settings.json`)
```json
{
  "mcp": {
    "servers": {
      "isimpa": {
        "command": "isimpa-mcp"
      }
    }
  }
}
```

---

## Recommended Simulation Workflow

To achieve accurate, standards-compliant room acoustic simulations, execute tools in this sequence:

```
[isimpa_get_status]                  -> Verify solver executables (SPPS, Classical Theory, TetGen)
         |
[isimpa_analytical_rt60]             -> Estimate preliminary Sabine/Eyring RT60 feasibility (<1 ms)
         |
[isimpa_create_project]              -> Scaffold project folder and 5 mandatory subdirectories
         |
[isimpa_build_config]                -> Generate config.xml with sound sources, receivers, and materials
         |
[isimpa_run_tetgen]                  -> Generate 3D tetrahedral volumetric mesh (.poly -> .node/.ele)
         |
+--------+---------------------------+
|                                    |
v                                    v
[isimpa_run_classical_theory]        [isimpa_run_spps]
(Fast diffuse-field statistics)      (Full 3D energetic sound particle tracing)
|                                    |
v                                    v
[isimpa_parse_gabe]                  [isimpa_parse_recp]
(Parse Main results.gabe)            (Extract arrival time & energy series)
                                     |
                                     v
                                     [isimpa_calculate_acoustic_parameters]
                                     (Extract T30, T20, EDT, C50, C80, D50, Ts, SPL)
                                     |
                                     v
                                     [isimpa_evaluate_room_performance]
                                     (Benchmark against ISO 3382 / DIN 18041 / BB93)
```

---

## Exposed MCP Tools

The server exposes 13 tools with full MCP `ToolAnnotations` metadata:

| Tool Name | Type | Annotations | Description |
| :--- | :--- | :--- | :--- |
| `isimpa_get_status` | Inspection | `readOnly: true`, `destructive: false` | Verify I-SIMPA solver installation and executable presence. |
| `isimpa_create_project` | Project Setup | `readOnly: false`, `destructive: false` | Scaffold compliant project folder with mandatory subdirectories. |
| `isimpa_build_config` | Configuration | `readOnly: false`, `destructive: true` | Generate validated `config.xml` for sources, receivers, and materials. |
| `isimpa_run_tetgen` | Solver | `readOnly: false`, `destructive: true` | Run TetGen volumetric meshing from boundary `.poly` geometry. |
| `isimpa_run_classical_theory` | Solver | `readOnly: false`, `destructive: true` | Run Sabine and Eyring reverberation time calculations. |
| `isimpa_run_spps` | Solver | `readOnly: false`, `destructive: true` | Run SPPS energetic particle tracing acoustic simulation. |
| `isimpa_parse_gabe` | Parser | `readOnly: true`, `destructive: false` | Parse native `.gabe` binary simulation output into structured tabular data. |
| `isimpa_parse_recp` | Parser | `readOnly: true`, `destructive: false` | Parse punctual receiver energy arrival history (`.recp`). |
| `isimpa_calculate_acoustic_parameters` | DSP | `readOnly: true`, `destructive: false` | Compute ISO 3382 acoustic parameters ($T_{30}, EDT, C_{50}, C_{80}, D_{50}, SPL$). |
| `isimpa_get_material_library` | Catalog | `readOnly: true`, `destructive: false` | Query frequency-dependent absorption and scattering database. |
| `isimpa_get_room_typologies` | Standards | `readOnly: true`, `destructive: false` | List international target acoustic ranges across room types. |
| `isimpa_evaluate_room_performance` | Evaluation | `readOnly: true`, `destructive: false` | Benchmark metrics against ISO 3382 / DIN 18041 room standards. |
| `isimpa_analytical_rt60` | DSP | `readOnly: true`, `destructive: false` | Analytical Sabine and Eyring calculation for preliminary sizing. |

---

## Security & Reliability Considerations

1. **Path Safety:** All incoming paths are sanitized to prevent null-byte injection and validated for proper directory/file existence.
2. **Process Timeouts:** Subprocess calls (`spps.exe`, `classicalTheory.exe`, `tetgen.exe`) enforce configurable timeouts to prevent hanging indefinitely.
3. **Physical Bounds Validation:** Inputs such as particle count, temperature, humidity, and material absorption/scattering coefficients are strictly validated within physical boundaries before XML generation.
4. **Parser Defensive Fallbacks:** GABE and RECP parsers gracefully handle truncated, corrupt, or missing files without crashing the server process.

---

## Limitations

- External solver binaries (`spps.exe`, `classicalTheory.exe`) require the official Windows release of I-SIMPA 1.3.4.
- Very large particle simulations ($>1,000,000$ particles) can take substantial compute time; adjust `timeout_seconds` accordingly.

---

## License
Open source under the MIT License.
