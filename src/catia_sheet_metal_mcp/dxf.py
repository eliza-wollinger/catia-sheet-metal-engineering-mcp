from .models import Hole, BendLine

def rectangular_blank_dxf(length_mm: float, width_mm: float, holes: list[Hole],
                          bend_lines: list[BendLine]) -> str:
    data: list[str] = []
    def emit(*pairs):
        data.extend(str(v) for v in pairs)
    def line(layer, x1, y1, x2, y2):
        emit(0,"LINE",8,layer,10,x1,20,y1,30,0,11,x2,21,y2,31,0)
    # R12 coordinates are unitless: the receiving CAD system must import as millimetres.
    emit(0,"SECTION",2,"HEADER",9,"$ACADVER",1,"AC1009",0,"ENDSEC")
    emit(0,"SECTION",2,"TABLES",0,"TABLE",2,"LTYPE",70,1,0,"LTYPE",2,"CONTINUOUS",
         70,0,3,"Solid line",72,65,73,0,40,0,0,"ENDTAB")
    emit(0,"TABLE",2,"LAYER",70,2)
    for name,color in [("CUT",7),("BEND",3)]:
        emit(0,"LAYER",2,name,70,0,62,color,6,"CONTINUOUS")
    emit(0,"ENDTAB",0,"ENDSEC",0,"SECTION",2,"ENTITIES")
    for a,b in [((0,0),(length_mm,0)),((length_mm,0),(length_mm,width_mm)),
                ((length_mm,width_mm),(0,width_mm)),((0,width_mm),(0,0))]:
        line("CUT",*a,*b)
    for h in holes:
        emit(0,"CIRCLE",8,"CUT",10,h.x_mm,20,h.y_mm,30,0,40,h.diameter_mm/2)
    for b in bend_lines:
        line("BEND",b.x_mm,0,b.x_mm,width_mm)
    emit(0,"ENDSEC",0,"EOF")
    return "\n".join(data)+"\n"
