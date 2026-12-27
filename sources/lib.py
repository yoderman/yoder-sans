from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from functools import lru_cache
import numpy as np
from fontTools.pens.recordingPen import DecomposingRecordingPen
from shapely.geometry import Polygon,LineString
from shapely.ops import unary_union
@lru_cache(None)
def inst(wd,wt): return instantiateVariableFont(TTFont("noto.ttf"),{"wdth":wd,"wght":wt},inplace=False)
def poly(rec):
    P=[];c=[]
    def q(a,b,d,n=10): return [((1-t)**2*a[0]+2*t*(1-t)*b[0]+t*t*d[0],(1-t)**2*a[1]+2*t*(1-t)*b[1]+t*t*d[1]) for t in np.linspace(0,1,n+1)[1:]]
    for op,a in rec:
        if op=="moveTo":c=[a[0]]
        elif op=="lineTo":c.append(a[0])
        elif op=="qCurveTo":
            pts=list(a);
            if pts[-1] is None:
                pts=pts[:-1];s=((pts[0][0]+pts[-1][0])/2,(pts[0][1]+pts[-1][1])/2);c=[s];pts.append(s)
            for i in range(len(pts)-1):
                e=pts[-1] if i==len(pts)-2 else ((pts[i][0]+pts[i+1][0])/2,(pts[i][1]+pts[i+1][1])/2);c+=q(c[-1],pts[i],e)
        elif op in("closePath","endPath"):P.append(c)
    r=None
    for c in P:
        p=Polygon(c).buffer(0);r=p if r is None else r.symmetric_difference(p)
    return r
def gpoly(f,ch):
    gs=f.getGlyphSet();p=DecomposingRecordingPen(gs);gs[f.getBestCmap()[ord(ch)]].draw(p);return poly(p.value)
def spans(P,y=None,x=None):
    l=LineString([(-500,y),(2500,y)]) if y is not None else LineString([(x,-500),(x,1500)])
    g=l.intersection(P);gs=[s for s in getattr(g,"geoms",[g]) if s.length>1];j=0 if y is not None else 1
    return sorted((round(s.bounds[j]),round(s.bounds[j+2])) for s in gs)
