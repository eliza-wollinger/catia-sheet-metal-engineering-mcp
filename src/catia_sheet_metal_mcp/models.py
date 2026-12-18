from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field, model_validator

Length = Annotated[float, Field(ge=1e-6, le=1e6, allow_inf_nan=False)]
Nonnegative = Annotated[float, Field(ge=0, le=1e6, allow_inf_nan=False)]
Coordinate = Annotated[float, Field(ge=-1e6, le=1e6, allow_inf_nan=False)]
Angle = Annotated[float, Field(ge=1e-5, le=179.99999, allow_inf_nan=False)]
KFactor = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
Ratio = Annotated[float, Field(ge=0, le=1e4, allow_inf_nan=False)]
PositiveRatio = Annotated[float, Field(gt=0, le=1e4, allow_inf_nan=False)]
Stress = Annotated[float, Field(ge=1e-6, le=1e7, allow_inf_nan=False)]
Force = Annotated[float, Field(ge=0, le=1e9, allow_inf_nan=False)]
Name = Annotated[str, Field(pattern=r"^[A-Za-z][A-Za-z0-9_.-]{0,63}$")]
DocumentName = Annotated[str, Field(min_length=1, max_length=260)]

class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

class Point3(StrictModel):
    x_mm: Coordinate
    y_mm: Coordinate
    z_mm: Coordinate

class Direction3(StrictModel):
    x: Coordinate
    y: Coordinate
    z: Coordinate

    @model_validator(mode="after")
    def nonzero(self):
        if max(abs(self.x), abs(self.y), abs(self.z)) < 1e-12:
            raise ValueError("Direction must be nonzero.")
        return self

class Bend(StrictModel):
    inside_radius_mm: Length
    angle_deg: Angle
    k_factor: KFactor

class Hole(StrictModel):
    x_mm: Nonnegative
    y_mm: Nonnegative
    diameter_mm: Length

class SheetRules(StrictModel):
    """Project-specific criteria, not universal manufacturing standards."""
    min_inside_radius_over_thickness: PositiveRatio
    min_edge_clearance_over_thickness: Ratio
    min_hole_ligament_over_thickness: Ratio
    min_hole_diameter_over_thickness: PositiveRatio
    min_straight_flange_over_thickness: PositiveRatio

class BendLine(StrictModel):
    x_mm: Length
    clearance_mm: Nonnegative
