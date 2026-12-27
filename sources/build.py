import os,math,unicodedata,sys
from functools import lru_cache
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.misc.roundTools import noRound
import pathops,numpy as np
from lib import inst,poly,spans
VF=TTFont("noto.ttf");CM=VF.getBestCmap();REV={}
for u,n in CM.items():REV.setdefault(n,u)
CAP=764;XH=539;DESC=-240;K=CAP/714
# ink widths as a share of capital height, grouped so related letters agree
CW=dict(A=.80,B=.62,C=.75,D=.77,E=.58,F=.57,G=.86,H=.78,K=.70,L=.51,M=.90,N=.78,O=.88,P=.62,R=.63,S=.61,T=.66,U=.78,V=.74,W=1.10,X=.72,Y=.68,Z=.65)
CW.update({"0":.655,"2":.60,"3":.60,"4":.68,"5":.60,"6":.62,"7":.60,"8":.62,"9":.62})
@lru_cache(None)
def gs(wd,wt): return VF.getGlyphSet(location={"wdth":wd,"wght":wt})
def outline(ch,wd,wt):
    """contours as [[x,y,on],...] plus advance"""
    g=gs(wd,wt);p=DecomposingRecordingPen(g);n=CM[ord(ch)] if len(ch)==1 else ch;g[n].draw(p)
    q=TTGlyphPen(None);p.replay(q);G=q.glyph(dropImpliedOnCurves=False,round=noRound);C=[];s=0
    for e in G.endPtsOfContours:C.append([[x,y,f&1] for (x,y),f in zip(G.coordinates[s:e+1],G.flags[s:e+1])]);s=e+1
    return C,g[n].width
def bb(C):
    x=[p[0] for c in C for p in c];y=[p[1] for c in C for p in c];return min(x),min(y),max(x),max(y)
def poly_of(C):
    P=pathops.Path();draw(C,P.getPen(glyphSet=None));from_=DecomposingRecordingPen({});P.draw(from_);return poly(from_.value)
def scale(C,sx,sy): return [[[x*sx,y*sy,o] for x,y,o in c] for c in C]
def mirror(C,adv): return [[[adv-x,y,o] for x,y,o in c][::-1] for c in C]
@lru_cache(None)
def stem(ch,wd,wt):
    c,_=outline(ch,wd,wt);x=sorted(p[0] for p in c[0]);y=200
    # left stem width of H / n measured from vertical edges
    from shapely.geometry import Polygon
    s=spans(Polygon([(p[0],p[1]) for p in c[0]]).buffer(0),y=y)[0];return s[1]-s[0] if False else _st(ch,wd,wt)
def _st(ch,wd,wt):
    c,_=outline(ch,wd,wt);L=min(p[0] for p in c[0]);xs=sorted({round(p[0],2) for p in c[0] if p[1]<5 and p[2]});return xs[1]-xs[0]
def bis(f,lo,hi,t):
    for _ in range(18):
        m=(lo+hi)/2
        if f(m)<t:lo=m
        else:hi=m
    return round((lo+hi)/2,2)
def lcwt(wd,S): return bis(lambda w:_st("n",wd,w),200,900,S)
def capglyph(ch,Wt,S):
    """glyph with wanted ink width and exactly stem S, by choosing real width/weight, not by stretching"""
    def ink(wd):
        wt=bis(lambda w:_st("H",wd,w)*K,150,900,S);b=bb(outline(ch,wd,wt)[0]);return (b[2]-b[0])*K,wt
    if Wt is None: return None
    if ink(100)[0]>=Wt:
        wd=bis(lambda d:ink(d)[0],62.5,100,Wt) if ink(62.5)[0]<Wt else 62.5
        wt=ink(wd)[1];C,a=outline(ch,wd,wt);b=bb(C);sx=Wt/(b[2]-b[0]) if ink(62.5)[0]>=Wt else K
        if sx<K*.999:
            for _ in range(4):
                wt=bis(lambda w:_st("H",wd,w)*sx,150,900,S);C,a=outline(ch,wd,wt);b=bb(C);sx=Wt/(b[2]-b[0])
        return scale(C,sx,K),a*sx
    sx=K
    for _ in range(5):
        wt=bis(lambda w:_st("H",100,w)*sx,150,900,S);C,a=outline(ch,100,wt);b=bb(C);sx=Wt/(b[2]-b[0])
    return scale(C,sx,K),a*sx
def terminals(C,S,flat=.5):
    """one rule for every open curve: end cut vertical, arm flattened"""
    for c in C:
        n=len(c);todo=[]
        for i in range(n):
            a,b=c[i],c[(i+1)%n]
            if not(a[2] and b[2]):continue
            if c[i-1][2] or c[(i+2)%n][2]:continue
            dx,dy=b[0]-a[0],b[1]-a[1];l=math.hypot(dx,dy)
            if .55*S<l<1.45*S and abs(dx)<abs(dy)*1.35: todo.append(i)
        for i in todo:
            a,b=c[i],c[(i+1)%n]
            right=(c[i-1][0]+c[(i+2)%n][0])/2<(a[0]+b[0])/2
            x=max(a[0],b[0]) if right else min(a[0],b[0]);a[0]=b[0]=x
            for st,di in((i,-1),((i+1)%n,1)):
                ch=[st];j=st;s=0
                for _ in range(5):
                    k=(j+di)%n;d=c[k][1]-c[j][1]
                    if abs(d)<.01 or(s and d*s<0):break
                    s=d;ch.append(k);j=k
                    if c[k][2]:break
                e=c[ch[-1]][1]
                if abs(e-c[st][1])<.16*CAP:
                    for k in ch:c[k][1]=e-(e-c[k][1])*flat
    return C
def toPath(C):
    P=pathops.Path();p=P.getPen(glyphSet=None);draw(C,p);return P
def draw(C,p):
    from fontTools.pens.pointPen import PointToSegmentPen
    q=PointToSegmentPen(p)
    for c in C:
        q.beginPath()
        for i,(x,y,o) in enumerate(c): q.addPoint((x,y),("qcurve" if not c[i-1][2] else "line") if o else None)
        q.endPath()
def fromPath(P):
    q=TTGlyphPen(None);P.draw(Cu2QuPen(q,.5));G=q.glyph(dropImpliedOnCurves=False,round=noRound);C=[];s=0
    for e in G.endPtsOfContours:C.append([[x,y,f&1] for (x,y),f in zip(G.coordinates[s:e+1],G.flags[s:e+1])]);s=e+1
    return C
def rect(a,b,c,d): return [[a,b,1],[a,d,1],[c,d,1],[c,b,1]]
def pg(*p):
    A=sum(p[i][0]*p[(i+1)%len(p)][1]-p[(i+1)%len(p)][0]*p[i][1] for i in range(len(p)))
    p=p if A<0 else p[::-1];return [[x,y,1] for x,y in p]
def union(*Cs):
    r=toPath(Cs[0])
    for c in Cs[1:]: r=pathops.op(r,toPath(c),pathops.PathOp.UNION)
    return fromPath(r)
def clip(C,r): return fromPath(pathops.op(toPath(C),toPath([r]),pathops.PathOp.INTERSECTION))

def cub(*segs):
    """closed contour from ('M',pt) ('L',pt) ('C',a,b,pt)"""
    P=pathops.Path();p=P.getPen(glyphSet=None)
    for t,*a in segs: {"M":p.moveTo,"L":p.lineTo,"C":p.curveTo}[t](*a)
    p.closePath();return P
def op(A,B,o): return pathops.op(A,B,o)
U_=pathops.PathOp.UNION;D_=pathops.PathOp.DIFFERENCE;I_=pathops.PathOp.INTERSECTION
def fitk(P,cx,ex,my,ey):
    """how square the round letter o is, so loops and arches can share its curve"""
    from shapely.geometry import LineString
    best=(9e9,)
    for k in np.arange(.5,.75,.005):
        t=.5;x=(ex+3*ex+3*(cx+(ex-cx)*k)+cx)/8;y=(my+3*(my+(ey-my)*k)+3*ey+ey)/8
        d=P.distance(__import__("shapely").Point(x,y))
        if d<best[0]:best=(d,k)
    return float(best[1])
def ring(x0,x1,y0,y1,cx,tl,tr,th,ro,ri,ko,ki):
    """loop whose left side is a stem: one small shared corner at the stem, o's own curve on the far side"""
    my=(y0+y1)/2;K_=.5523
    def shape(a,b,c,d,r,k):
        r=min(r,(d-c)/2-1,cx-a-1);q=r*(1-K_)
        return cub(("M",(a,c+r)),("L",(a,d-r)),("C",(a,d-q),(a+q,d),(a+r,d)),("L",(cx,d)),("C",(cx+(b-cx)*k,d),(b,my+(d-my)*k),(b,my)),("C",(b,my+(c-my)*k),(cx+(b-cx)*k,c),(cx,c)),("L",(a+r,c)),("C",(a+q,c),(a,c+q),(a,c+r)))
    return shape(x0,x1,y0,y1,ro,ko),shape(x0+tl,x1-tr,y0+th,y1-th,ri,ki)
def box(a,b,c,d): return toPath([rect(a,b,c,d)])
def flip(C,sx=None,sy=None): return [[[(sx-x if sx is not None else x),(sy-y if sy is not None else y),o] for x,y,o in (c if (sx is None)==(sy is None) else c[::-1])] for c in C]
OPEN=set("CGSceasfrtgj2356 9".replace(" ",""))
REF=103.33;MULTI=[]
def make(fam,style,wclass,wd,wt,k,out,slant=0):
    # Narrow: capitals are narrowed less than lowercase, and figures and the hyphen not at all
    kc=.875 if k<1 else 1;kd=1
    S=_st("n",wd,wt);SC=S*1.035;grow=max(0,SC-107*(1 if k==1 else .944));base=inst(wd,wt);f=TTFont(None) if 0 else __import__("copy").deepcopy(base)
    gl=f["glyf"];cm=f.getBestCmap();N={};A={}
    lc=lambda ch,dw: outline(ch,min(100,wd+dw),lcwt(min(100,wd+dw),S))
    DOT=S*1.13
    def put(ch,C,a): N[cm[ord(ch)]]=C;A[cm[ord(ch)]]=a
    # lowercase: every round letter shares one width setting, every arch another
    R=4 if wd<100 else 0
    for ch in "abcdefghijklmnopqrstuvwxyz":
        dw=R if ch in "bcdegopq" else -4 if ch in "ar" else 0
        C,a=lc(ch,max(dw,62.5-wd))
        if ch in OPEN:C=terminals(C,S)
        put(ch,C,a)
    for s,t in(("d","b"),("q","p")): C,a=lc(s,R);put(t,mirror(C,a),a)
    C,a=outline("l",wd,lcwt(wd,S));l=bb(C);x0=l[0];put("l",[rect(x0,0,x0+S,CAP)],2*x0+S)
    for ch in "bdhk":   # tall letters stop exactly at capital height
        C=N[cm[ord(ch)]];t=bb(C)[3]
        for c in C:
            for p in c:
                if p[1]>t-2:p[1]=CAP
    dcy=.905*CAP
    dot=lambda cx,cy:rect(cx-DOT/2,cy-DOT/2,cx+DOT/2,cy+DOT/2)
    put("i",[rect(x0,0,x0+S,XH),dot(x0+S/2,dcy)],2*x0+S)
    C=N[cm[ord("j")]];C=sorted(C,key=lambda c:-max(p[1] for p in c));js=max(p[0] for p in C[1]);put("j",[C[1],dot(js-S/2,dcy)],A[cm[ord("j")]])
    N[cm[0x131]]=[rect(x0,0,x0+S,XH)];A[cm[0x131]]=2*x0+S
    # y: v with one straight stroke running through to the descender
    V,a=lc("v",0);b=bb(V);V=V[0];top=sorted(p[0] for p in V if p[1]>XH-3 and p[2]);bot=sorted(p[0] for p in V if p[1]<1 and p[2])
    m=(top[3]-bot[-1])/XH;w=top[3]-top[2];ln=lambda x,y:x-m*(XH-y)
    st=pg((top[2],XH),(top[3],XH),(ln(top[3],DESC),DESC),(ln(top[2],DESC),DESC))
    m2=(bot[0]-top[0])/XH;arm=pg((top[0],XH),(top[1],XH),(top[1]+m2*XH,0),(bot[0],0))
    cutl=pg((-600,XH+5),(ln(top[3],XH+5)-w*.3,XH+5),(ln(top[3],-5)-w*.3,-5),(-600,-5))
    put("y",union([st],clip([arm],cutl)),a)

    # ---- stems and loops: no spurs. One corner (ro, ri) and one curve (ko, ki) for a b d g h m n p q r u ----
    from shapely.geometry import Polygon
    from lib import gpoly
    ob=bb(N[cm[ord("o")]]);OP=poly_of(N[cm[ord("o")]]);ha=(ob[2]-ob[0])/2;oc=(ob[0]+ob[2])/2;om=(ob[1]+ob[3])/2
    sp=spans(OP,y=om);TS=sp[0][1]-sp[0][0];sv=spans(OP,x=oc);TH=sv[0][1]-sv[0][0];TOP,BOT=ob[3],ob[1]
    ko=fitk(OP.exterior,oc,ob[2],om,TOP);ki=fitk(OP.interiors[0],oc,ob[2]-TS,om,TOP-TH)
    gw=max(0,S-REF);ro=1.3*min(S,REF)+gw*.55;ri=.8*min(S,REF)-gw*.12
    B_=bb(N[cm[ord("b")]]);bx,bw,ba=B_[0],B_[2]-B_[0],A[cm[ord("b")]]
    o_,i_=ring(bx,bx+bw,BOT,TOP,bx+bw-ha,S,TS,TH,ro,ri,ko,ki)
    cut=lambda *st_: fromPath(op(__import__('functools').reduce(lambda a,b:op(a,b,U_),st_,o_),i_,D_))
    tj=box(bx,TOP-ro,bx+ro,TOP);bj=box(bx,BOT,bx+ro,BOT+ro)
    b=cut(box(bx,BOT+ro,bx+S,CAP),tj);p=cut(box(bx,DESC,bx+S,TOP-ro),bj)
    put("b",b,ba);put("p",p,ba);put("d",flip(b,sx=ba),ba);put("q",flip(p,sx=ba),ba);put("\u00fe",cut(box(bx,DESC,bx+S,CAP),tj,bj),ba)
    # g: q's loop, with the stem running into a hook
    gC=N[cm[ord("g")]];gR=bb(gC)[2];hk=op(toPath(gC),box(-99,DESC-9,gR+9,BOT-6),I_)
    m_g=lambda P:toPath(flip(fromPath(P),sx=ba));sx0=ba-bx-S
    # lift the hook's shoulder straight up the stem into the shared loop
    g=op(op(op(op(m_g(o_),hk,U_),box(sx0,BOT-8,gR,TOP-ro),U_),m_g(bj),U_),m_g(i_),D_)
    put("g",fromPath(g),ba)
    # open arches (h m n r u) keep their crisp corner: the samples show it there, unlike on closed loops
    # a: same corner at the foot, a shorter copy of the loop
    aC=N[cm[ord("a")]];a0=bb(aC);aw=a0[2]-a0[0];ax=a0[2];sa=spans(poly_of(aC),x=(a0[0]+a0[2])/2);bt=sa[1][1]
    top=op(toPath(aC),box(a0[0]-9,bt+TH*.35,ax+9,TOP+9),I_)
    L_=ax-S;hw=min(ha*.92,aw*.55)
    ao,ai=ring(0,aw,BOT,bt,aw-hw,S,TS*.98,TH*.94,ro,ri*.8,ko,ki)
    m_=lambda P: toPath(flip(fromPath(P),sx=ax))
    put("a",fromPath(op(op(op(m_(ao),op(box(L_,BOT+ro,ax,bt+TH*.35+2),box(ax-ro,bt-TH*.9,ax,bt),U_),U_),top,U_),m_(ai),D_)),A[cm[ord("a")]])
    # capitals and figures
    for ch,r in CW.items():
        C,a=capglyph(ch,r*CAP*(kd if ch.isdigit() else kc)+grow*(.95 if ch in 'MW' else .55 if ch not in 'EFLT' else .4),SC)
        if ch in OPEN:C=terminals(C,SC)
        put(ch,C,a)
    hb=bb(N[cm[72]]);sb=hb[0]
    put("I",[rect(sb,0,sb+SC,CAP)],2*sb+SC)
    U=N[cm[ord("U")]];u=bb(U);uc=(u[0]+u[2])/2;J=clip(U,rect(uc,-60,u[2]+9,CAP+9));yb=max(p[1] for p in J[0] if p[1]<.3*CAP and abs(p[0]-uc)<1);ext=.415*CAP*kc+grow*.5-(u[2]-uc)
    J=union(J,[rect(uc-ext,bb(U)[1],uc+1,yb)]);sh=.05*CAP*kc-(uc-ext);J=[[[x+sh,y,o] for x,y,o in c] for c in J];put("J",J,bb(J)[2]+sb)
    O=N[cm[ord("O")]];o=bb(O);ow=o[2]-o[0];t=SC*1.32
    # tail: a stroke of normal weight, cut square inside the bowl and level with the baseline
    x1,y1=o[0]+ow*.60,.265*CAP;x2=o[0]+ow*.90;h=y1;dx=x2-x1;l=math.hypot(dx,h);nx,ny=h/l*SC/2,dx/l*SC/2
    ux,uy=dx/l,-h/l;far=lambda px,py:(px+ux*(py-0)/-uy,0)
    put("Q",union(O,[pg((x1-nx,y1-ny),(x1+nx,y1+ny),far(x1+nx,y1+ny),far(x1-nx,y1-ny))]),A[cm[ord("O")]])
    C,a=capglyph("1",(lambda b:(b[2]-b[0])*K)(bb(outline("1",90,wt)[0])),SC);put("1",C,a)
    da=.73*CAP*kd+grow*.6
    for ch in "0123456789":
        n=cm[ord(ch)];b=bb(N[n]);dx=(da-(b[2]-b[0]))/2-b[0]-(0.02*CAP*kd if ch=="1" else 0);N[n]=[[[x+dx,y,o] for x,y,o in c] for c in N[n]];A[n]=da
    # one dot everywhere
    pa=DOT+2*.085*CAP*k**.5;c=pa/2
    put(".",[dot(c,DOT/2)],pa);ca=.392*CAP*k+grow*.35;put(":",[dot(ca/2,DOT/2),dot(ca/2,.60*CAP)],ca)
    H=.112*CAP*((wt/500)**.45 if wt<=500 else S/REF/(1 if k==1 else .944))
    L=.55*CAP*kd;hs=.105*CAP*kd;put("-",[rect(hs,.43*CAP-H/2,hs+L,.43*CAP+H/2)],L+2*hs)
    C,a=outline(",",wd,wt);put(",",C,a);cc=max(p[1] for p in C[0]);put(";",[C[0],dot((bb(C)[0]+bb(C)[2])/2,.60*CAP)],a)
    for n in f.getGlyphOrder():
        if n in N or gl[n].isComposite() or gl[n].numberOfContours==0:continue
        u=REV.get(n);ch=chr(u) if u else "";C,a=outline(n,wd,wt)
        if ch in "'\"°":
            sy=.84;t=bb(C)[3];q=sy if ch=='°' else 1;C=[[[x*q,CAP*1.03-(t-y)*sy,o] for x,y,o in c] for c in C];a*=q
        elif ch=="!" or ch=="?":
            C=scale(C,K,K);a*=K;C=sorted(C,key=lambda c:max(p[1] for p in c));b=bb([C[0]]);C[0]=dot((b[0]+b[2])/2,DOT/2)
        elif u and unicodedata.category(ch) not in("Ll","Mn","Sk","Lm") : 
            w2=bis(lambda w:_st("H",wd,w)*K,150,900,SC);C,a=outline(n,wd,w2);C=scale(C,K,K);a*=K
        if n in("dieresis","dotaccent","uni0308") and len(C)<=2:
            cs_=sorted(((bb([c])[0]+bb([c])[2])/2,(bb([c])[1]+bb([c])[3])/2) for c in C)
            q_=1 if S<=REF else .84;hd=DOT*q_/2
            if len(cs_)==2:
                mid=(cs_[0][0]+cs_[1][0])/2;half=max((cs_[1][0]-cs_[0][0])/2,DOT*.80) if S<=REF else hd*1.42;cs_=[(mid-half,cs_[0][1]),(mid+half,cs_[1][1])]
            C=[rect(c[0]-hd,c[1]-hd,c[0]+hd,c[1]+hd) for c in cs_]
        N[n]=C;A[n]=a
    fn=cm[ord("f")];need=.30*S
    gap=min(A[fn]-bb(N[fn])[2]+min(p[0] for c in N[cm[ord(x)]] for p in c if p[1]>.8*CAP) for x in "ij")
    if gap<need:A[fn]+=need-gap
    old={n:f["hmtx"][n][0] for n in f.getGlyphOrder()}
    for n,C in N.items():
        q=TTGlyphPen(None);draw(C,q);g=q.glyph(dropImpliedOnCurves=False);gl[n]=g;g.recalcBounds(gl);f["hmtx"][n]=(round(A[n]),getattr(g,"xMin",0) if g.numberOfContours else 0)
    for n in f.getGlyphOrder():
        g=gl[n]
        if not g.isComposite():continue
        b=g.components[0].glyphName;up=b in cm.values() and chr(REV.get(b,97)).isupper()
        spacing=[q for q in g.components if unicodedata.category(chr(REV.get(q.glyphName,97)))not in("Mn","Sk","Lm") and old.get(q.glyphName,0)>0 and (q is g.components[0] or REV.get(q.glyphName) is not None)]
        multi=len(spacing)>1
        if multi:
            on=nn=0
            for q in g.components: q.x=round(nn+(q.x-on));on+=old[q.glyphName];nn+=f["hmtx"][q.glyphName][0]
            tot=round(nn+(old[n]-on));MULTI.append(n)
        else:
            for q in g.components[1:]: q.x=round(q.x+(f["hmtx"][b][0]-old[b])/2);q.y=round(q.y+(CAP-714 if up else 0))
        g.components[0].x=round(g.components[0].x);g.components[0].y=round(g.components[0].y);g.recalcBounds(gl);f["hmtx"][n]=(tot if multi else f["hmtx"][b][0],g.xMin)
    if slant:
        T_=math.tan(math.radians(slant));sh0=T_*XH/2
        for n in f.getGlyphOrder():
            g=gl[n]
            if g.isComposite():
                for q in g.components: q.x=round(q.x+q.y*T_)
            elif g.numberOfContours>0:
                g.coordinates=GlyphCoordinates([(round(x+y*T_-sh0),y) for x,y in g.coordinates])
        for n in f.getGlyphOrder():
            g=gl[n]
            if g.isComposite():
                for q in g.components[1:]: q.x=round(q.x)
            if g.numberOfContours!=0: g.recalcBounds(gl);f["hmtx"][n]=(f["hmtx"][n][0],g.xMin)
        f["post"].italicAngle=-slant;f["hhea"].caretSlopeRise=1000;f["hhea"].caretSlopeRun=round(1000*T_)
    if "GSUB" in f:
        for fr in f["GSUB"].table.FeatureList.FeatureRecord:
            if fr.FeatureTag in("liga","dlig","clig"): fr.Feature.LookupListIndex=[];fr.Feature.LookupCount=0
    for tb in("fpgm","prep","cvt ","gasp","STAT","HVAR","MVAR","avar","DSIG"):
        if tb in f:del f[tb]
    o=f["OS/2"];o.sCapHeight=CAP;o.sxHeight=XH;o.usWeightClass=wclass;o.usWidthClass=3 if "Narrow" in fam else 5
    nm=f["name"];nm.names=[r for r in nm.names if r.nameID in(0,13,14)];ps=fam.replace(" ","")+"-"+style;st_=style;bold="Strong" in st_;ob="Oblique" in st_;rib={(0,0):"Regular",(1,0):"Bold",(0,1):"Italic",(1,1):"Bold Italic"}[(int(bold),int(ob))]
    med=style=="Medium";f["head"].fontRevision=1.1;f["head"].macStyle=(1 if bold else 0)|(2 if ob else 0)
    o.fsSelection=(o.fsSelection&~0x261)|(0x20 if bold else 0)|(0x201 if ob else 0)|(0x40 if not bold and not ob else 0)
    for i,t in{1:f"{fam} Medium" if med else fam,2:rib,3:"1.1;"+ps,4:f"{fam} {style}",5:"Version 1.100",6:ps.replace("Strong Oblique","StrongOblique"),10:"Modified from Noto Sans under the SIL Open Font License 1.1.",16:fam,17:style}.items():nm.setName(t,i,3,1,0x409)
    f.save(out);return S,SC
STY=[("Regular",400,440,0),("Oblique",400,440,10),("Medium",500,500,0),("Strong",700,690,0),("Strong Oblique",700,690,10)]
if __name__=="__main__":
    for fam,wd,kk in(("Yoder Sans",90,1),("Yoder Sans Narrow",70,.83)):
        for st,cl,w,sl in STY: print(fam,st,[round(v,1) for v in make(fam,st,cl,wd,w,kk,f"../fonts/ttf/{fam.replace(' ','')}-{st.replace(' ','')}.ttf",sl)])
    print("multi-part glyphs handled:",sorted(set(MULTI)))
