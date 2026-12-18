from typing import Annotated, Literal
from pydantic import Field
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from . import catia, engineering
from .dxf import rectangular_blank_dxf
from .models import (
    Angle, Bend, BendLine, Coordinate, Direction3, DocumentName, Force, Hole,
    Length, Name, Nonnegative, Point3, SheetRules, Stress,
)

mcp = FastMCP(
    "CATIA Sheet Metal Engineering",
    instructions=(
        "Engineering tools are preliminary calculations, not manufacturing approval. "
        "Use the caller's material/tooling rules; do not invent allowables. CAD tools "
        "attach to a running CATIA V5 session. Ask the human before each CAD mutation "
        "and only then set confirm=true. Use exact active document names. Never retry "
        "a failed mutation automatically; inspect CATIA for partial changes. No CAD "
        "tool saves or closes files. Use synthetic or approved project data."
    ),
)
READ = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)
WRITE = ToolAnnotations(readOnlyHint=False, destructiveHint=True, idempotentHint=False, openWorldHint=False)
Bends = Annotated[list[Bend], Field(max_length=50)]
StraightLengths = Annotated[list[Length], Field(min_length=1,max_length=51)]
Holes = Annotated[list[Hole], Field(max_length=100)]
BendLines = Annotated[list[BendLine], Field(max_length=50)]
Count = Annotated[int, Field(ge=1,le=10000)]
Area = Annotated[float, Field(gt=0,le=1e12,allow_inf_nan=False)]

@mcp.tool(annotations=READ)
def get_capabilities() -> dict:
    """Describe the current server's operating modes and engineering limitations."""
    return {"server":"catia-sheet-metal-engineering-mcp","version":"0.1.0",
            "transport":"stdio","offline_analysis":True,"cad_writes_enabled":catia.writes_enabled(),
            "cad_platform":"Windows / running CATIA V5 / relevant workbench licenses",
            "cad_backend":"CATIA V5 Automation (COM)",
            "cad_validation_status":"Requires live CATIA V5 qualification",
            "units":"mm, N, MPa, kg, degrees (bend rotation from straight)",
            "not_implemented":["native Sheet Metal feature tree or unfold",
                               "full forming simulation","nonlinear FEA","production validation"]}

@mcp.tool(annotations=READ)
def calculate_bend_allowance(thickness_mm: Length,bend: Bend) -> dict:
    """Compute neutral-axis bend allowance, setback, deduction and nominal outer-fiber strain."""
    return engineering.bend_metrics(thickness_mm,bend)

@mcp.tool(annotations=READ)
def estimate_flat_blank(thickness_mm: Length,width_mm: Length,
                        straight_lengths_mm: StraightLengths,bends: Bends) -> dict:
    """Estimate simple constant-width developed blank from tangent lengths and ordered bends."""
    return engineering.flat_blank(thickness_mm,width_mm,straight_lengths_mm,bends)

@mcp.tool(annotations=READ)
def check_forming_rules(thickness_mm: Length,bends: Bends,
                        straight_lengths_mm: StraightLengths,rules: SheetRules) -> dict:
    """Compare bend radii and straight flange lengths against caller-provided rules; no forming simulation."""
    return engineering.manufacturing_review(thickness_mm,bends,straight_lengths_mm,rules)

@mcp.tool(annotations=READ)
def check_mounting_holes(length_mm: Length,width_mm: Length,thickness_mm: Length,
                        holes: Holes,rules: SheetRules,bend_lines: BendLines | None = None) -> dict:
    """Check round holes on a rectangular blank: diameters, edge clearances, ligaments and bend-line clearances."""
    return engineering.hole_layout(length_mm,width_mm,thickness_mm,holes,
        rules.min_edge_clearance_over_thickness*thickness_mm,
        rules.min_hole_ligament_over_thickness*thickness_mm,
        rules.min_hole_diameter_over_thickness*thickness_mm,bend_lines)

@mcp.tool(annotations=READ)
def generate_flat_blank_dxf(length_mm: Length,width_mm: Length,holes: Holes,
                            bend_lines: BendLines) -> dict:
    """Return ASCII DXF text (rectangular blank only, no files written). Import as mm; BEND lines are not cuts."""
    validation = engineering.hole_layout(length_mm,width_mm,1.,holes,1e-6,1e-6,0.,bend_lines)
    if not validation["meets_entered_criteria"]:
        raise ValueError(f"Invalid blank geometry: {validation['issues']}")
    return {"filename":"flat_blank.dxf","units":"mm (set on import; R12 has no embedded units)",
            "layers":{"CUT":"outline and holes","BEND":"reference lines only, do not cut"},
            "dxf_text":rectangular_blank_dxf(length_mm,width_mm,holes,bend_lines),
            "limitation":"Rectangular analytical blank only; verify in CAD/CAM before use."}

@mcp.tool(annotations=READ)
def estimate_sheet_mass(developed_area_mm2: Area,thickness_mm: Length,
                        density_kg_m3: Length) -> dict:
    """Estimate mass from net developed area, uniform thickness and supplied material density."""
    return engineering.sheet_mass(developed_area_mm2,thickness_mm,density_kg_m3)

@mcp.tool(annotations=READ)
def estimate_cantilever_strip(length_mm: Length,width_mm: Length,thickness_mm: Length,
                              tip_load_n: Force,youngs_modulus_mpa: Stress,
                              yield_strength_mpa: Stress) -> dict:
    """Linear elastic strip screening under static transverse tip load; not shell FEA."""
    return engineering.cantilever_strip(length_mm,width_mm,thickness_mm,tip_load_n,
                                          youngs_modulus_mpa,yield_strength_mpa)

@mcp.tool(annotations=READ)
def estimate_fastener_bearing(load_n: Force,thickness_mm: Length,hole_diameter_mm: Length,
                              allowable_bearing_mpa: Stress,fastener_count: Count) -> dict:
    """Screen direct fastener bearing stress with supplied allowable and equal load sharing."""
    return engineering.joint_bearing(load_n,thickness_mm,hole_diameter_mm,allowable_bearing_mpa,fastener_count)

@mcp.tool(annotations=READ)
def estimate_spot_weld_shear(load_n: Force,nugget_diameter_mm: Length,weld_count: Count,
                             allowable_nominal_shear_mpa: Stress) -> dict:
    """Screen nominal direct shear in equally loaded circular spot weld nuggets."""
    return engineering.weld_shear(load_n,nugget_diameter_mm,weld_count,allowable_nominal_shear_mpa)

@mcp.tool(annotations=READ)
def preview_bend_profile(leg1_mm: Length,leg2_mm: Length,inside_radius_mm: Length,
                         bend_angle_deg: Angle) -> dict:
    """Return exact XZ tangent/arc construction points for a single idealized inner-skin bend."""
    return {"units":"mm","points_xyz":engineering.bent_profile(leg1_mm,leg2_mm,inside_radius_mm,bend_angle_deg)}

@mcp.tool(annotations=READ)
def get_catia_status() -> dict:
    """Attach to a running CATIA V5 instance; report active document and write mode."""
    return catia.status()

@mcp.tool(annotations=READ)
def list_documents() -> dict:
    """List currently open CATIA document names without opening files."""
    return catia.list_documents()

@mcp.tool(annotations=READ)
def inspect_part(document: DocumentName) -> dict:
    """List direct top-level geometrical sets and body features of the active CATPart."""
    return catia.tree(document)

@mcp.tool(annotations=WRITE)
def create_part(confirm: bool = False) -> dict:
    """Create a new unsaved CATPart. Requires local write opt-in and human approval."""
    return catia.new_part(confirm)

@mcp.tool(annotations=WRITE)
def create_geometrical_set(document: DocumentName,set_name: Name,confirm: bool = False) -> dict:
    """Add a uniquely named top-level geometrical set to the exact active CATPart."""
    return catia.create_set(document,set_name,confirm)

@mcp.tool(annotations=WRITE)
def create_point(document: DocumentName,set_name: Name,name: Name,location: Point3,
                 confirm: bool = False) -> dict:
    """Create a coordinate point in a named top-level set; useful for weld or mounting references."""
    return catia.point(document,set_name,name,location,confirm)

@mcp.tool(annotations=WRITE)
def create_line(document: DocumentName,set_name: Name,name: Name,start_point: Name,
                end_point: Name,confirm: bool = False) -> dict:
    """Create a line between two named points within a geometrical set."""
    return catia.line(document,set_name,name,start_point,end_point,confirm)

@mcp.tool(annotations=WRITE)
def create_reference_circle(document: DocumentName,set_name: Name,name: Name,
                            point_names: Annotated[list[Name],Field(min_length=3,max_length=3)],
                            confirm: bool = False) -> dict:
    """Create a full GSD circle through three non-collinear points; this is not a drilled hole."""
    return catia.circle(document,set_name,name,point_names,confirm)

@mcp.tool(annotations=WRITE)
def extrude_surface(document: DocumentName,set_name: Name,name: Name,profile: Name,
                    direction: Direction3,length_mm: Length,confirm: bool = False) -> dict:
    """Extrude a named curve in a specified normalized direction to create a skin."""
    return catia.extrusion(document,set_name,name,profile,direction,length_mm,confirm)

@mcp.tool(annotations=WRITE)
def offset_surface(document: DocumentName,set_name: Name,name: Name,surface: Name,
                   offset_mm: Length,reverse: bool = False,confirm: bool = False) -> dict:
    """Offset an existing skin, with optional normal reversal; inspect the resulting side."""
    return catia.offset(document,set_name,name,surface,offset_mm,reverse,confirm)

@mcp.tool(annotations=WRITE)
def join_geometry(document: DocumentName,set_name: Name,name: Name,
                  features: Annotated[list[Name],Field(min_length=2,max_length=30)],
                  confirm: bool = False) -> dict:
    """Join named connected surfaces or curves. CATIA determines geometric validity."""
    return catia.join(document,set_name,name,features,confirm)

@mcp.tool(annotations=WRITE)
def extract_boundary(document: DocumentName,set_name: Name,name: Name,surface: Name,
                     confirm: bool = False) -> dict:
    """Extract the full surface boundary as a GSD feature (not a complete topology audit)."""
    return catia.boundary(document,set_name,name,surface,confirm)

@mcp.tool(annotations=READ)
def measure_geometry(document: DocumentName,set_name: Name,feature: Name,
                     quantity: Literal["area","length"]) -> dict:
    """Read SPA surface area or curve length of an existing named feature."""
    return catia.measure(document,set_name,feature,quantity)

@mcp.tool(annotations=WRITE)
def thicken_surface(document: DocumentName,set_name: Name,surface: Name,body_name: Name,
                    thickness_mm: Length,reverse: bool = False,confirm: bool = False) -> dict:
    """Create an isolated Part Design body from a GSD skin with a one-sided thickness."""
    return catia.thicken(document,set_name,surface,body_name,thickness_mm,reverse,confirm)

@mcp.tool(annotations=WRITE)
def create_ideal_bend_skin(document: DocumentName,set_name: Name,
                           name: Annotated[str,Field(pattern=r"^[A-Za-z][A-Za-z0-9_.-]{0,47}$")],
                           leg1_mm: Length,leg2_mm: Length,inside_radius_mm: Length,
                           bend_angle_deg: Angle,width_mm: Length,confirm: bool = False) -> dict:
    """Build a single idealized tangential bend skin using GSD curves and extrusion (not native Sheet Metal)."""
    return catia.ideal_bend_skin(document,set_name,name,leg1_mm,leg2_mm,inside_radius_mm,bend_angle_deg,width_mm,confirm)

@mcp.tool(annotations=WRITE)
def create_flat_plate(document: DocumentName,body_name: Name,length_mm: Length,width_mm: Length,
                      thickness_mm: Length,holes: Holes,confirm: bool = False) -> dict:
    """Create a standalone flat Part Design pad with rectangular outer loop and circular holes; no native Sheet Metal feature."""
    return catia.flat_plate(document,body_name,length_mm,width_mm,thickness_mm,holes,confirm)

def main() -> None:
    mcp.run(transport="stdio")

if __name__ == "__main__":
    main()
