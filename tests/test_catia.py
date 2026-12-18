from contextlib import contextmanager
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch, MagicMock

from catia_sheet_metal_mcp import catia
from catia_sheet_metal_mcp.models import Point3, Direction3

class Collection:
    def __init__(self,*objs): self.objs=list(objs)
    @property
    def Count(self): return len(self.objs)
    def Item(self,i): return self.objs[i-1]

class RoutingTests(TestCase):
    def setUp(self):
        self.a=SimpleNamespace(Name="A")
        self.b=SimpleNamespace(Name="B")
        self.part=MagicMock()
        self.part.InWorkObject=self.a
        self.hb=MagicMock()
        self.hb.Name="TestSet"
        self.hb.HybridShapes=Collection(self.a,self.b)
        self.hb.AppendHybridShape.side_effect=self.hb.HybridShapes.objs.append
        self.part.HybridBodies=Collection(self.hb)
        self.doc=SimpleNamespace(Name="Test.CATPart",Part=self.part)
        self.app=SimpleNamespace(ActiveDocument=self.doc,Documents=Collection(self.doc))
        self.part.CreateReferenceFromObject.side_effect=lambda x: x
        @contextmanager
        def fake_session():
            yield self.app
        self.session_patch=patch.object(catia,"session",fake_session)
        self.session_patch.start()
        self.addCleanup(self.session_patch.stop)

    def test_write_disabled(self):
        with patch.dict("os.environ",{"CATIA_ENABLE_WRITES":"0"}):
            with self.assertRaises(catia.CatiaError): catia.new_part(True)
    def test_write_requires_approval(self):
        with patch.dict("os.environ",{"CATIA_ENABLE_WRITES":"1"}):
            with self.assertRaises(catia.CatiaError): catia.new_part(False)
    def test_mismatch(self):
        with self.assertRaises(catia.CatiaError): catia.active_part(self.app,"Other.CATPart")
    def test_ambiguous_name(self):
        self.app.Documents.objs.append(self.doc)
        with self.assertRaises(catia.CatiaError): catia.active_part(self.app,"Test.CATPart")
    def test_duplicate_feature(self):
        with patch.dict("os.environ",{"CATIA_ENABLE_WRITES":"1"}):
            with self.assertRaises(catia.CatiaError):
                catia.point("Test.CATPart","TestSet","A",Point3(x_mm=1,y_mm=2,z_mm=3),True)
        self.part.HybridShapeFactory.AddNewPointCoord.assert_not_called()
    def test_point_routing(self):
        with patch.dict("os.environ",{"CATIA_ENABLE_WRITES":"1"}):
            r=catia.point("Test.CATPart","TestSet","P",Point3(x_mm=1,y_mm=2,z_mm=3),True)
        self.part.HybridShapeFactory.AddNewPointCoord.assert_called_once_with(1,2,3)
        self.assertEqual(r["feature"],"P")
        self.part.UpdateObject.assert_called_once()
        self.assertIs(self.part.InWorkObject,self.a)
    def test_extrude_routing(self):
        with patch.dict("os.environ",{"CATIA_ENABLE_WRITES":"1"}):
            r=catia.extrusion("Test.CATPart","TestSet","Skin","A",Direction3(x=0,y=2,z=0),50,True)
        self.assertEqual(r["feature"],"Skin")
        self.part.HybridShapeFactory.AddNewDirectionByCoord.assert_called_once_with(0.,1.,0.)
        self.part.HybridShapeFactory.AddNewExtrude.assert_called_once_with(
            self.a,0.,50,self.part.HybridShapeFactory.AddNewDirectionByCoord.return_value)
    def test_restore_on_update_failure(self):
        self.part.UpdateObject.side_effect=RuntimeError("kernel failure")
        with patch.dict("os.environ",{"CATIA_ENABLE_WRITES":"1"}):
            with self.assertRaises(RuntimeError):
                catia.point("Test.CATPart","TestSet","P",Point3(x_mm=1,y_mm=2,z_mm=3),True)
        self.assertIs(self.part.InWorkObject,self.a)

if __name__ == "__main__":
    import unittest
    unittest.main()
