from contextlib import contextmanager
from math import hypot
import os
import sys
from threading import RLock

from .engineering import bent_profile, hole_layout
from .models import Direction3, Hole, Point3

_LOCK = RLock()

class CatiaError(RuntimeError):
    """Actionable error reported to the MCP client."""

def writes_enabled() -> bool:
    return os.environ.get("CATIA_ENABLE_WRITES") == "1"

def require_write(confirm: bool) -> None:
    if not writes_enabled():
        raise CatiaError("CAD writes disabled. Set CATIA_ENABLE_WRITES=1 and restart the MCP server.")
    if confirm is not True:
        raise CatiaError("Explicit user approval required (confirm=true).")

@contextmanager
def session():
    if sys.platform != "win32":
        raise CatiaError("Live CAD tools require CATIA V5 and Python on the same Windows workstation.")
    try:
        import pythoncom
        import win32com.client
    except ImportError as exc:
        raise CatiaError("Install pywin32 in the MCP server's Windows Python environment.") from exc
    with _LOCK:
        pythoncom.CoInitialize()
        app = None
        try:
            try:
                app = win32com.client.GetActiveObject("CATIA.Application")
            except Exception as exc:
                raise CatiaError("Cannot attach to CATIA. Start CATIA V5 in the same Windows user session.") from exc
            yield app
        except CatiaError:
            raise
        except Exception as exc:
            raise CatiaError(f"CATIA Automation failed: {exc}. Check the workbench/license and active part. "
                             "If writing, inspect the feature tree for partial unsaved changes.") from exc
        finally:
            app = None
            pythoncom.CoUninitialize()

def items(collection):
    return [collection.Item(i) for i in range(1, int(collection.Count)+1)]

def matching(collection, name: str):
    result = [obj for obj in items(collection) if str(obj.Name) == name]
    if len(result) != 1:
        raise CatiaError(f"Expected exactly one object named {name!r}; found {len(result)}.")
    return result[0]

def assert_new(collection, name: str):
    if any(str(obj.Name) == name for obj in items(collection)):
        raise CatiaError(f"Name {name!r} already exists in the target collection.")

def active_part(app, document: str | None = None):
    if int(app.Documents.Count) == 0:
        raise CatiaError("No active CATPart. Open or create a test CATPart first.")
    doc = app.ActiveDocument
    if document is not None:
        if str(doc.Name) != document:
            raise CatiaError(f"Active document mismatch: CATIA has {doc.Name!r}, expected {document!r}.")
        if sum(str(d.Name) == document for d in items(app.Documents)) != 1:
            raise CatiaError("Document name is ambiguous. Close duplicate-name documents first.")
    try:
        part = doc.Part
    except Exception as exc:
        raise CatiaError("The active document is not a CATPart.") from exc
    return doc, part

def status() -> dict:
    with session() as app:
        count = int(app.Documents.Count)
        return {"connected":True, "open_document_count":count,
                "active_document":str(app.ActiveDocument.Name) if count else None,
                "writes_enabled":writes_enabled()}

def list_documents() -> dict:
    with session() as app:
        count = int(app.Documents.Count)
        return {"documents":[str(doc.Name) for doc in items(app.Documents)],
                "active_document":str(app.ActiveDocument.Name) if count else None}

def new_part(confirm: bool) -> dict:
    require_write(confirm)
    with session() as app:
        doc = app.Documents.Add("Part")
        return {"document":str(doc.Name), "saved":False}

def tree(document: str) -> dict:
    """Direct top-level sets and body features (not a complete recursive tree)."""
    with session() as app:
        _, part = active_part(app, document)
        sets = [{"name":str(s.Name),"features":[str(f.Name) for f in items(s.HybridShapes)]}
                for s in items(part.HybridBodies)]
        bodies = [{"name":str(b.Name),"features":[str(f.Name) for f in items(b.Shapes)]}
                  for b in items(part.Bodies)]
        return {"document":document,"top_level_geometrical_sets":sets,"bodies":bodies}

def create_set(document: str, set_name: str, confirm: bool) -> dict:
    require_write(confirm)
    with session() as app:
        _, part = active_part(app, document)
        assert_new(part.HybridBodies, set_name)
        hb = part.HybridBodies.Add()
        hb.Name = set_name
        part.Update()
        return {"document":document,"geometrical_set":str(hb.Name),"updated":True}

@contextmanager
def set_context(document, set_name, confirm):
    require_write(confirm)
    with session() as app:
        _, part = active_part(app, document)
        hb = matching(part.HybridBodies, set_name)
        # CATIA may change InWorkObject as new features are added.
        previous = part.InWorkObject
        part.InWorkObject = hb
        try:
            yield part, hb, part.HybridShapeFactory
        finally:
            part.InWorkObject = previous

def ref(part, hb, name):
    return part.CreateReferenceFromObject(matching(hb.HybridShapes, name))

def append(part, hb, feature, name):
    feature.Name = name
    hb.AppendHybridShape(feature)
    part.InWorkObject = feature
    part.UpdateObject(feature)
    return feature

def result(document, set_name, feature):
    return {"document":document,"geometrical_set":set_name,"feature":str(feature.Name),
            "updated":True,"saved":False}

def point(document, set_name, name, location: Point3, confirm):
    with set_context(document,set_name,confirm) as (part,hb,f):
        assert_new(hb.HybridShapes,name)
        obj = append(part,hb,f.AddNewPointCoord(location.x_mm,location.y_mm,location.z_mm),name)
        return result(document,set_name,obj)

def line(document, set_name, name, start_point, end_point, confirm):
    if start_point == end_point:
        raise CatiaError("Choose distinct endpoint features.")
    with set_context(document,set_name,confirm) as (part,hb,f):
        assert_new(hb.HybridShapes,name)
        obj = append(part,hb,f.AddNewLinePtPt(ref(part,hb,start_point),ref(part,hb,end_point)),name)
        return result(document,set_name,obj)

def circle(document,set_name,name,point_names,confirm):
    if len(set(point_names)) != 3:
        raise CatiaError("Choose three distinct, non-collinear points.")
    with set_context(document,set_name,confirm) as (part,hb,f):
        assert_new(hb.HybridShapes,name)
        obj = f.AddNewCircle3Points(*(ref(part,hb,p) for p in point_names))
        obj.SetLimitation(1)  # complete circle
        return result(document,set_name,append(part,hb,obj,name))

def extrusion(document,set_name,name,profile,direction:Direction3,length_mm,confirm):
    with set_context(document,set_name,confirm) as (part,hb,f):
        assert_new(hb.HybridShapes,name)
        source = ref(part,hb,profile)
        # Direction is embedded in the resulting feature by CATIA.
        scale = hypot(direction.x,direction.y,direction.z)
        d = f.AddNewDirectionByCoord(direction.x/scale,direction.y/scale,direction.z/scale)
        obj = f.AddNewExtrude(source,0.0,length_mm,d)
        return result(document,set_name,append(part,hb,obj,name))

def offset(document,set_name,name,surface,offset_mm,reverse,confirm):
    with set_context(document,set_name,confirm) as (part,hb,f):
        assert_new(hb.HybridShapes,name)
        obj = f.AddNewOffset(ref(part,hb,surface),offset_mm,reverse,0.01)
        return result(document,set_name,append(part,hb,obj,name))

def join(document,set_name,name,features,confirm):
    if len(set(features)) != len(features):
        raise CatiaError("Join inputs must be distinct.")
    with set_context(document,set_name,confirm) as (part,hb,f):
        assert_new(hb.HybridShapes,name)
        refs = [ref(part,hb,p) for p in features]
        obj = f.AddNewJoin(refs[0],refs[1])
        for r in refs[2:]:
            obj.AddElement(r)
        return result(document,set_name,append(part,hb,obj,name))

def boundary(document,set_name,name,surface,confirm):
    with set_context(document,set_name,confirm) as (part,hb,f):
        assert_new(hb.HybridShapes,name)
        obj = f.AddNewBoundaryOfSurface(ref(part,hb,surface))
        return result(document,set_name,append(part,hb,obj,name))

def measure(document,set_name,feature,quantity):
    with session() as app:
        doc, part = active_part(app,document)
        hb = matching(part.HybridBodies,set_name)
        workbench = doc.GetWorkbench("SPAWorkbench")
        measurable = workbench.GetMeasurable(ref(part,hb,feature))
        if quantity == "area":
            # SPA Measurable.Area API returns square metres.
            val = float(measurable.Area)
            return {"feature":feature,"area_m2":val,"area_mm2":val*1e6}
        if quantity == "length":
            return {"feature":feature,"length_mm":float(measurable.Length)}
        raise CatiaError("Unsupported measurement type.")

def thicken(document,set_name,surface,body_name,thickness_mm,reverse,confirm):
    require_write(confirm)
    with session() as app:
        _,part = active_part(app,document)
        hb = matching(part.HybridBodies,set_name)
        source = ref(part,hb,surface)
        assert_new(part.Bodies,body_name)
        previous = part.InWorkObject
        try:
            body = part.Bodies.Add()
            body.Name = body_name
            part.InWorkObject = body
            top, bottom = (0.0, thickness_mm) if reverse else (thickness_mm, 0.0)
            solid = part.ShapeFactory.AddNewThickSurface(source,0,top,bottom)
            solid.Name = "SheetThickness"
            part.UpdateObject(solid)
            return {"document":document,"body":str(body.Name),"feature":str(solid.Name),
                    "updated":True,"saved":False,"native_sheet_metal_feature":False}
        finally:
            part.InWorkObject = previous

def ideal_bend_skin(document,set_name,name,leg1_mm,leg2_mm,inside_radius_mm,
                    angle_deg,width_mm,confirm):
    """Build two tangents and an exact circular arc, join, then sweep across +Y."""
    coords = bent_profile(leg1_mm,leg2_mm,inside_radius_mm,angle_deg)
    suffixes = ["_P0","_P1","_PM","_P2","_P3","_L1","_ARC","_L2","_PROFILE","_SKIN"]
    with set_context(document,set_name,confirm) as (part,hb,f):
        for suffix in suffixes:
            assert_new(hb.HybridShapes,name+suffix)
        p = [append(part,hb,f.AddNewPointCoord(*xyz),name+s)
             for s,xyz in zip(suffixes[:5],coords.values())]
        r = [part.CreateReferenceFromObject(obj) for obj in p]
        l1 = append(part,hb,f.AddNewLinePtPt(r[0],r[1]),name+"_L1")
        arc = f.AddNewCircle3Points(r[1],r[2],r[3])
        arc.SetLimitation(2)  # trimmed arc through the three supplied points
        arc = append(part,hb,arc,name+"_ARC")
        l2 = append(part,hb,f.AddNewLinePtPt(r[3],r[4]),name+"_L2")
        profile = f.AddNewJoin(part.CreateReferenceFromObject(l1),part.CreateReferenceFromObject(arc))
        profile.AddElement(part.CreateReferenceFromObject(l2))
        profile = append(part,hb,profile,name+"_PROFILE")
        direction = f.AddNewDirectionByCoord(0.,1.,0.)
        skin = append(part,hb,f.AddNewExtrude(part.CreateReferenceFromObject(profile),0.,width_mm,direction),
                      name+"_SKIN")
        return {**result(document,set_name,skin),"profile":str(profile.Name),
                "native_sheet_metal_feature":False,
                "note":"Idealized inner skin. Visually verify arc orientation, join and extrusion before thickening."}

def flat_plate(document,body_name,length_mm,width_mm,thickness_mm,holes:list[Hole],confirm):
    require_write(confirm)
    # Strictly positive clearances, because touching/tangent loops are invalid sketches.
    layout = hole_layout(length_mm,width_mm,thickness_mm,holes,1e-6,1e-6,0.)
    if not layout["meets_entered_criteria"]:
        raise CatiaError(f"Holes must be inside and non-overlapping: {layout['issues']}")
    with session() as app:
        _,part = active_part(app,document)
        assert_new(part.Bodies,body_name)
        previous = part.InWorkObject
        try:
            body = part.Bodies.Add()
            body.Name = body_name
            part.InWorkObject = body
            plane = part.CreateReferenceFromObject(part.OriginElements.PlaneXY)
            sketch = body.Sketches.Add(plane)
            sketch.Name = "BlankProfile"
            f = sketch.OpenEdition()
            try:
                corners = [(0.,0.),(length_mm,0.),(length_mm,width_mm),(0.,width_mm)]
                points = [f.CreatePoint(*corner) for corner in corners]
                for i, a in enumerate(corners):
                    j = (i+1) % len(corners)
                    segment = f.CreateLine(*a,*corners[j])
                    segment.StartPoint = points[i]
                    segment.EndPoint = points[j]
                for hole in holes:
                    f.CreateClosedCircle(hole.x_mm,hole.y_mm,hole.diameter_mm/2)
            finally:
                sketch.CloseEdition()
            part.UpdateObject(sketch)
            part.InWorkObject = sketch
            pad = part.ShapeFactory.AddNewPad(sketch,thickness_mm)
            pad.Name = "FlatPlate"
            part.UpdateObject(pad)
            return {"document":document,"body":str(body.Name),"feature":str(pad.Name),
                    "hole_count":len(holes),"updated":True,"saved":False,
                    "native_sheet_metal_feature":False}
        finally:
            part.InWorkObject = previous
