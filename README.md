# CATIA Sheet Metal Engineering MCP

AI-powered MCP server for CATIA V5, specialized in automotive sheet metal surface design, assembly features, structural assessment, and metal stamping and forming manufacturability.

**Version 0.1.0 · Independent engineering project · Experimental CATIA integration**

A local Model Context Protocol server that connects an MCP-capable AI assistant to CATIA V5 Automation and a deterministic sheet metal engineering library. It turns structured requests into conventional CAD operations and preliminary engineering calculations. No AI model is bundled; the connected MCP client supplies the conversational intelligence.

## Overview

| Domain | Capabilities |
| --- | --- |
| Surface engineering | Reference points, lines and circles; extruded skins; surface offsets, joins, boundaries, measurements |
| Sheet metal design | Idealized single-bend skin with circular radius, one-sided thickening, flat solid plate with mounting holes |
| Assembly engineering | Hole diameter, edge distance, hole-to-hole ligament and bend-line clearance; nominal fastener bearing and spot-weld shear |
| Manufacturing engineering | Bend allowance, deduction, outside setback, neutral-axis development, bend-radius/flange rules, rectangular DXF |
| Structural screening | Uniform-thickness mass estimate; linear elastic cantilever strip; nominal bearing and direct weld shear |

### Implementation status

- **Offline calculation tools:** implemented and covered by automated numerical tests.
- **MCP transport:** 27 registered tools; real stdio client/server integration test included.
- **Live CATIA tools:** implemented using documented CATIA V5 Automation calls; **experimental and not yet qualified against a live CATIA installation**. Check your release, license and Windows COM environment.
- **Not implemented:** native Sheet Metal Design features/unfold, multistage forming, FLD, thickness prediction, springback, full FEA, production approval.

A GSD-generated bend skin and a Part Design thickness feature are not native sheet metal bends. The flat blank calculator estimates a simple constant-width strip; it does not unfold an arbitrary CATPart. DXF output is an analytical rectangular blank, not an approved manufacturing drawing.

## Architecture

```mermaid
flowchart TD
    A[MCP-capable AI client] -->|JSON-RPC over stdio| B[FastMCP server]
    B --> C[Validated tool arguments]
    C --> D[Deterministic engineering library]
    C --> E[Local CAD write guard]
    E --> F[Windows COM adapter]
    F --> G[CATIA V5 Automation]
    D --> H[Calculations and DXF text]
    G --> I[CAD feature names and measurements]
    H --> B
    I --> B
```

The server runs locally with no API key, cloud hosting or additional LLM. The MCP client may have its own subscription and may transmit tool results to its model provider; check its privacy settings before using company data.

## Installation

### Requirements

- Python 3.10+
- For CAD operations: Windows, an installed and running CATIA V5, relevant workbench licenses (GSD, Part Design, SPA measurement), and a matching interactive user session.
- An MCP-capable client supporting local stdio, or the example Python client.
- For offline analysis only: Windows, Linux or macOS; CATIA and COM are not needed.

### Windows (PowerShell)

Extract the project / clone your repository, then:

```powershell
cd catia-sheet-metal-engineering-mcp
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe examples\offline_demo.py
```

Adjust the Python version if necessary. CATIA itself is not shipped, installed or licensed by this project.

### Linux/macOS (analysis only)

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python examples/offline_demo.py
```

### MCP client configuration

For clients that support the `mcpServers` JSON convention, merge the following server entry into your existing configuration. Replace the path with the actual absolute Windows path to the installed virtual environment.

```json
{
  "mcpServers": {
    "catia-sheet-metal-engineering": {
      "command": "C:\\Users\\YOUR_USER\\catia-sheet-metal-engineering-mcp\\.venv\\Scripts\\python.exe",
      "args": ["-m", "catia_sheet_metal_mcp"],
      "env": { "CATIA_ENABLE_WRITES": "0" }
    }
  }
}
```

Restart the MCP client and check that it discovers the tools. This configuration works only for clients that support this convention and run subprocesses on the same Windows machine. Other clients may require a different config structure. A browser chat alone does not provide local COM access.

To enable CAD editing, first open a disposable CATPart, change `CATIA_ENABLE_WRITES` to `1` and restart the client. Every mutation also requires `confirm=true` and, except creation of a blank document, the exact active CATPart document name. The flag is a local opt-in and the Boolean is an approval signal from the client, not an authenticated human authorization mechanism. Keep tool approval enabled in the client.

Manual server command (waits for MCP messages; it is not an interactive CLI):

```powershell
.\.venv\Scripts\python.exe -m catia_sheet_metal_mcp
```

## Tool catalog (27)

| Tool | Mode | Purpose |
| --- | --- | --- |
| `get_capabilities` | Offline | Report supported modes and limits |
| `calculate_bend_allowance` | Offline | Bend allowance, deduction, setback, nominal strain |
| `estimate_flat_blank` | Offline | Developed length and bend zones |
| `check_forming_rules` | Offline | User-defined bend and flange checks |
| `check_mounting_holes` | Offline | Hole/edge/ligament/bend-line screening |
| `generate_flat_blank_dxf` | Offline | Return simple rectangular DXF as text |
| `estimate_sheet_mass` | Offline | Mass from developed area and density |
| `estimate_cantilever_strip` | Offline | Elastic beam approximation |
| `estimate_fastener_bearing` | Offline | Nominal bearing stress and utilization |
| `estimate_spot_weld_shear` | Offline | Nominal direct shear and utilization |
| `preview_bend_profile` | Offline | Analytic bend construction points |
| `get_catia_status` | CAD read | Connect to current CATIA session |
| `list_documents` | CAD read | List open documents |
| `inspect_part` | CAD read | Inspect direct geometry sets and body features |
| `measure_geometry` | CAD read | Measure area or length (SPA) |
| `create_part` | CAD write | New unsaved CATPart |
| `create_geometrical_set` | CAD write | Add top-level geometrical set |
| `create_point` | CAD write | Coordinate reference point |
| `create_line` | CAD write | Line between points |
| `create_reference_circle` | CAD write | Circle through three points |
| `extrude_surface` | CAD write | Skin from a curve and direction |
| `offset_surface` | CAD write | Offset existing skin |
| `join_geometry` | CAD write | Join surfaces or curves |
| `extract_boundary` | CAD write | Surface boundary feature |
| `thicken_surface` | CAD write | Separate solid body from skin |
| `create_ideal_bend_skin` | CAD write | Single-radius tangent bend skin |
| `create_flat_plate` | CAD write | Rectangular Pad with circular holes |

## Demonstration: bent mounting bracket

Use synthetic values for a 1.5 mm sheet, 40 mm and 25 mm tangent legs, 2 mm inside bend radius, 90° bend rotation, 50 mm width and an illustrative K-factor of 0.4. These are example parameters, not material recommendations.

```
calculate_bend_allowance:
{
  "thickness_mm": 1.5,
  "bend": {
    "inside_radius_mm": 2.0,
    "angle_deg": 90,
    "k_factor": 0.4
  }
}
```

Expected analytical output:

| Result | Value |
| --- | ---: |
| Neutral radius | 2.60 mm |
| Bend allowance | 4.0841 mm |
| Outside setback | 3.50 mm |
| Bend deduction | 2.9159 mm |
| Developed length (40 + BA + 25) | 69.0841 mm |
| Bend-center x on flat blank | 42.0420 mm |
| Gross rectangular blank area | 3,454.20 mm² |

Example AI prompt:

> Estimate the developed length of a 50 mm wide bracket with tangent legs of 40 and 25 mm, a 90° bend, 2 mm inside radius, thickness 1.5 mm and K-factor 0.4. Show the bend allowance and the bend line on the flat blank. Do not modify CATIA.

For a live CAD demonstration, follow [the qualification checklist](docs/CATIA_LIVE_TEST.md) on an empty part. The project intentionally contains no CATIA screenshots or proprietary vehicle CAD assets.

## Test

Run from the repository root with the package installed:

```bash
python -m unittest discover -s tests -v
```

The suite covers numerical benchmarks, invalid inputs, hole geometry, duplicate feature names, document targeting, write authorization, mocked COM routing and a real MCP stdio round trip. The GitHub Actions workflow runs the suite on Linux and Windows; without CATIA, it tests the offline layer and fake COM objects only. A live CATIA qualification remains necessary.

## Design principles

- Explicit units: millimetres, newtons, MPa, kilograms, degrees.
- No arbitrary macro execution, external executable dispatch, or filesystem write tools.
- Never automatically save, close, delete, or overwrite CATIA documents.
- Write tools use new named features/bodies; active document and name collisions are checked.
- No guaranteed rollback: a failed COM operation can leave unsaved intermediate features. Inspect the tree before retrying.
- User-supplied material properties, process limits and allowables are mandatory where needed.
- Screening results are conditional on the supplied inputs, not statements of conformity.

Read [engineering notes](docs/ENGINEERING.md), [live-test instructions](docs/CATIA_LIVE_TEST.md) and [roadmap](docs/ROADMAP.md) for details.

## References

- [Model Context Protocol Python SDK](https://github.com/modelcontextprotocol/python-sdk) — v1 API (dependency constrained to `mcp<2`).
- [PyCATIA V5 Automation reference: HybridShapeFactory](https://pycatia.readthedocs.io/en/stable/api/pycatia/hybrid_shape_interfaces/hybrid_shape_factory.html) and [ShapeFactory](https://pycatia.readthedocs.io/en/stable/api/pycatia/part_interfaces/shape_factory.html) — reference for COM method signatures; the project uses pywin32 directly.
- [CATIA V5 Automation: Measurable](https://catiadesign.org/_doc/V5Automation/generated/interfaces/SpaceAnalysisInterfaces/interface_Measurable_34815.htm).
- [Autodesk: bend allowance and K-factor calculation](https://www.autodesk.com/support/technical/article/caas/sfdcarticles/sfdcarticles/How-to-calculate-K-Factor-for-Inventor-Sheet-Metal.html) — analytical bend relationships.

## License and independence

No open-source license has been selected yet. The repository owner should choose a license before permitting third-party reuse. CATIA and related names belong to their respective owners. This independent project is not affiliated with or endorsed by Dassault Systèmes.
