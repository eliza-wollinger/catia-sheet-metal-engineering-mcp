import math
import unittest
from pydantic import ValidationError

from catia_sheet_metal_mcp import engineering as e
from catia_sheet_metal_mcp.models import Bend, BendLine, Direction3, Hole, SheetRules

BEND = Bend(inside_radius_mm=2,angle_deg=90,k_factor=.4)
RULES = SheetRules(min_inside_radius_over_thickness=1.5,
                   min_edge_clearance_over_thickness=2,
                   min_hole_ligament_over_thickness=2,
                   min_hole_diameter_over_thickness=1,
                   min_straight_flange_over_thickness=4)

class EngineeringTests(unittest.TestCase):
    def test_bend(self):
        result=e.bend_metrics(1.5,BEND)
        self.assertAlmostEqual(result["bend_allowance_mm"],math.pi/2*2.6)
        self.assertAlmostEqual(result["outside_setback_mm"],3.5)
        self.assertAlmostEqual(result["bend_deduction_mm"],7-math.pi/2*2.6)
    def test_blank(self):
        result=e.flat_blank(1.5,50,[40,25],[BEND])
        self.assertAlmostEqual(result["length_mm"],65+math.pi/2*2.6)
        self.assertAlmostEqual(result["bend_zones"][0]["start_x_mm"],40)
        self.assertAlmostEqual(result["blank_area_mm2"],result["length_mm"]*50)
    def test_invalid_segment_count(self):
        with self.assertRaises(ValueError): e.flat_blank(1.5,50,[40],[BEND])
    def test_no_bends(self):
        self.assertEqual(e.flat_blank(2,50,[100],[])["length_mm"],100)
    def test_radius_rule(self):
        result=e.manufacturing_review(1.5,[BEND],[40,25],RULES)
        self.assertFalse(result["meets_entered_criteria"])
        self.assertEqual(result["issues"][0]["code"],"MIN_BEND_RADIUS")
    def test_valid_hole_layout(self):
        result=e.hole_layout(100,50,1.5,[Hole(x_mm=10,y_mm=10,diameter_mm=6)],3,3,1.5)
        self.assertTrue(result["meets_entered_criteria"])
    def test_hole_layout_bad(self):
        holes=[Hole(x_mm=2,y_mm=10,diameter_mm=6),Hole(x_mm=5,y_mm=10,diameter_mm=6)]
        result=e.hole_layout(100,50,1.5,holes,3,3,1.5,[BendLine(x_mm=5,clearance_mm=3)])
        self.assertFalse(result["meets_entered_criteria"])
        self.assertEqual({i["code"] for i in result["issues"]},{"EDGE_CLEARANCE","HOLE_LIGAMENT","BEND_LINE_CLEARANCE"})
    def test_tangent_holes_rejected(self):
        holes=[Hole(x_mm=2,y_mm=5,diameter_mm=4),Hole(x_mm=6,y_mm=5,diameter_mm=4)]
        self.assertFalse(e.hole_layout(50,50,1,holes,0,0,0)["meets_entered_criteria"])
    def test_bend_line_outside(self):
        with self.assertRaises(ValueError): e.hole_layout(50,50,1,[],0,0,0,[BendLine(x_mm=50,clearance_mm=0)])
    def test_mass(self):
        self.assertAlmostEqual(e.sheet_mass(10000,2,7850)["estimated_mass_kg"],.157)
    def test_strip(self):
        r=e.cantilever_strip(100,20,2,10,210000,250)
        self.assertAlmostEqual(r["nominal_bending_stress_mpa"],75)
        self.assertAlmostEqual(r["elastic_tip_deflection_mm"],10*100**3/(3*210000*(20*8/12)))
    def test_zero_load(self):
        self.assertIsNone(e.cantilever_strip(100,20,2,0,210000,250)["yield_factor"])
    def test_bearing(self):
        self.assertAlmostEqual(e.joint_bearing(600,2,6,100,2)["nominal_bearing_stress_mpa"],25)
    def test_weld(self):
        self.assertAlmostEqual(e.weld_shear(1000,5,2,100)["nominal_shear_mpa"],1000/(2*math.pi*25/4))
    def test_profile(self):
        p=e.bent_profile(40,25,2,90)
        self.assertAlmostEqual(p["arc_end"][0],42)
        self.assertAlmostEqual(p["arc_end"][2],2)
        self.assertAlmostEqual(p["tip"][0],42)
        self.assertAlmostEqual(p["tip"][2],27)
    def test_bad_inputs(self):
        for bad in [0,-1,float("inf"),float("nan")]:
            with self.assertRaises(ValidationError):
                Bend(inside_radius_mm=bad,angle_deg=90,k_factor=.4)
        with self.assertRaises(ValidationError):
            Bend(inside_radius_mm=2,angle_deg=180,k_factor=.4)
        with self.assertRaises(ValidationError):
            Bend(inside_radius_mm=2,angle_deg=90,k_factor=2)
        with self.assertRaises(ValidationError):
            Direction3(x=0,y=0,z=0)

if __name__ == "__main__": unittest.main()
