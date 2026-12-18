from math import hypot, pi, radians, tan
from .models import Bend, BendLine, Hole, SheetRules

LIMITATION = (
    "Preliminary analytical screening only. Confirm material data, tooling, "
    "load cases and supplier limits; not FEA, forming simulation or design approval."
)

def bend_metrics(thickness_mm: float, bend: Bend) -> dict:
    a = radians(bend.angle_deg)
    r = bend.inside_radius_mm
    neutral = r + bend.k_factor * thickness_mm
    ba = a * neutral
    setback = (r + thickness_mm) * tan(a / 2)
    # Nominal engineering strain relative to the modeled neutral layer.
    return {
        "thickness_mm": thickness_mm,
        "inside_radius_mm": r,
        "bend_angle_deg": bend.angle_deg,
        "k_factor": bend.k_factor,
        "neutral_radius_mm": neutral,
        "bend_allowance_mm": ba,
        "outside_setback_mm": setback,
        "bend_deduction_mm": 2 * setback - ba,
        "outer_fiber_nominal_strain_pct": 100 * (1-bend.k_factor) * thickness_mm / neutral,
        "radius_to_thickness": r / thickness_mm,
        "limitation": LIMITATION,
    }

def flat_blank(thickness_mm: float, width_mm: float,
               straight_lengths_mm: list[float], bends: list[Bend]) -> dict:
    if len(straight_lengths_mm) != len(bends) + 1:
        raise ValueError("Provide exactly one more straight tangent length than bends.")
    metrics = [bend_metrics(thickness_mm, b) for b in bends]
    pos = straight_lengths_mm[0]
    zones = []
    for i, metric in enumerate(metrics):
        ba = metric["bend_allowance_mm"]
        zones.append({"index": i + 1, "start_x_mm": pos,
                      "center_x_mm": pos + ba / 2, "end_x_mm": pos + ba})
        pos += ba + straight_lengths_mm[i + 1]
    return {
        "length_mm": pos, "width_mm": width_mm, "thickness_mm": thickness_mm,
        "blank_area_mm2": pos * width_mm, "bend_zones": zones,
        "method": "Straight tangent segments plus neutral-axis bend allowances; no CAD unfolding.",
        "limitation": LIMITATION,
    }

def hole_layout(length_mm: float, width_mm: float, thickness_mm: float,
                holes: list[Hole], edge_clearance_mm: float,
                hole_ligament_mm: float, min_diameter_mm: float,
                bend_lines: list[BendLine] | None = None) -> dict:
    issues = []
    rows = []
    for line in bend_lines or []:
        if line.x_mm >= length_mm:
            raise ValueError("Bend line must be strictly inside the rectangular blank.")
    for i, h in enumerate(holes, 1):
        r = h.diameter_mm / 2
        edge = min(h.x_mm-r, length_mm-h.x_mm-r, h.y_mm-r, width_mm-h.y_mm-r)
        rows.append({"hole": i, "min_edge_clearance_mm": edge})
        if edge <= 0 or edge < edge_clearance_mm:
            issues.append({"code":"EDGE_CLEARANCE", "hole":i, "actual_mm":edge,
                           "required_mm":edge_clearance_mm})
        if h.diameter_mm < min_diameter_mm:
            issues.append({"code":"HOLE_DIAMETER", "hole":i, "actual_mm":h.diameter_mm,
                           "required_mm":min_diameter_mm})
        for j, line in enumerate(bend_lines or [], 1):
            c = abs(h.x_mm-line.x_mm)-r
            if c < line.clearance_mm:
                issues.append({"code":"BEND_LINE_CLEARANCE", "hole":i, "bend_line":j,
                               "actual_mm":c,"required_mm":line.clearance_mm})
        for j, other in enumerate(holes[:i-1], 1):
            ligament = hypot(h.x_mm-other.x_mm, h.y_mm-other.y_mm) - r - other.diameter_mm/2
            if ligament <= 0 or ligament < hole_ligament_mm:
                issues.append({"code":"HOLE_LIGAMENT", "holes":[j,i],"actual_mm":ligament,
                               "required_mm":hole_ligament_mm})
    return {"meets_entered_criteria": not issues, "issues":issues, "holes":rows,
            "thickness_mm":thickness_mm, "limitation":LIMITATION}

def manufacturing_review(thickness_mm: float, bends: list[Bend],
                         straight_lengths_mm: list[float], rules: SheetRules) -> dict:
    if len(straight_lengths_mm) != len(bends)+1:
        raise ValueError("Expected one more straight length than bend count.")
    issues = []
    for i, bend in enumerate(bends, 1):
        ratio = bend.inside_radius_mm / thickness_mm
        if ratio < rules.min_inside_radius_over_thickness:
            issues.append({"code":"MIN_BEND_RADIUS", "bend":i, "actual_ratio":ratio,
                           "required_ratio":rules.min_inside_radius_over_thickness})
    for i, length in enumerate(straight_lengths_mm, 1):
        ratio = length/thickness_mm
        if ratio < rules.min_straight_flange_over_thickness:
            issues.append({"code":"MIN_STRAIGHT_LENGTH", "segment":i, "actual_ratio":ratio,
                           "required_ratio":rules.min_straight_flange_over_thickness})
    return {"meets_entered_criteria":not issues, "issues":issues,
            "limitation":LIMITATION,
            "not_evaluated":["springback","wrinkling","splitting","thinning","forming limit diagram",
                             "die access","tool interference","grain direction","fatigue"]}

def sheet_mass(surface_area_mm2: float, thickness_mm: float, density_kg_m3: float) -> dict:
    volume = surface_area_mm2 * thickness_mm
    return {"volume_mm3":volume, "estimated_mass_kg":volume*1e-9*density_kg_m3,
            "method":"Uniform thickness times supplied developed surface area; ignores local thinning."}

def cantilever_strip(length_mm: float, width_mm: float, thickness_mm: float,
                     tip_load_n: float, youngs_modulus_mpa: float,
                     yield_strength_mpa: float) -> dict:
    # Flat rectangular cantilever, tip force normal to the sheet.
    inertia = width_mm * thickness_mm**3 / 12
    stress = tip_load_n*length_mm*(thickness_mm/2)/inertia
    deflection = tip_load_n*length_mm**3/(3*youngs_modulus_mpa*inertia)
    warnings = []
    if deflection/length_mm > 0.05:
        warnings.append("Deflection exceeds 5% of span: small-deflection model may be invalid.")
    if stress >= yield_strength_mpa:
        warnings.append("Nominal stress reaches/exceeds supplied yield strength; elastic model may be invalid.")
    return {"second_moment_mm4":inertia,"nominal_bending_stress_mpa":stress,
            "elastic_tip_deflection_mm":deflection,
            "nominal_yield_ratio":stress/yield_strength_mpa,
            "yield_factor":yield_strength_mpa/stress if stress else None,
            "warnings":warnings, "assumptions":"Flat constant rectangular cantilever, fixed root, static tip load.",
            "limitation":LIMITATION}

def joint_bearing(load_n: float, thickness_mm: float, hole_diameter_mm: float,
                  allowable_bearing_mpa: float, fastener_count: int) -> dict:
    nominal = load_n/(fastener_count*thickness_mm*hole_diameter_mm)
    return {"nominal_bearing_stress_mpa":nominal,
            "utilization":nominal/allowable_bearing_mpa,
            "below_supplied_allowable":nominal <= allowable_bearing_mpa,
            "assumptions":"Equal load sharing, projected bearing area t*d for each fastener.",
            "not_evaluated":["tear-out","net-section tension","fastener shear","eccentric loading","fatigue"],
            "limitation":LIMITATION}

def weld_shear(load_n: float, nugget_diameter_mm: float, weld_count: int,
               allowable_nominal_shear_mpa: float) -> dict:
    stress = load_n/(weld_count*pi*nugget_diameter_mm**2/4)
    return {"nominal_shear_mpa":stress,
            "utilization":stress/allowable_nominal_shear_mpa,
            "below_supplied_allowable":stress <= allowable_nominal_shear_mpa,
            "assumptions":"Identical circular nugget sections, equal direct shear only.",
            "not_evaluated":["peel","cross-tension","pullout","fatigue","process quality"],
            "limitation":LIMITATION}

def bent_profile(leg1_mm: float, leg2_mm: float, inside_radius_mm: float,
                 angle_deg: float) -> dict:
    """Inner-skin XZ profile: +X first tangent, circular turn toward +Z."""
    from math import sin, cos
    a = radians(angle_deg)
    r = inside_radius_mm
    def arc(theta):
        return (leg1_mm+r*sin(theta), 0.0, r*(1-cos(theta)))
    start, mid, end = arc(0), arc(a/2), arc(a)
    tip = (end[0]+leg2_mm*cos(a),0.0,end[2]+leg2_mm*sin(a))
    return {"origin":(0.0,0.0,0.0), "arc_start":start, "arc_mid":mid,
            "arc_end":end,"tip":tip}
