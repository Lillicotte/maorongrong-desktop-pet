"""Flower animation master. Register the clean fur to the flower pose, in 640x480 coordinates."""
from pathlib import Path
import os,sys
os.environ['QT_QPA_PLATFORM']='offscreen'
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt,QPointF
from PySide6.QtGui import QImage,QPainter,QPainterPath,QColor,QPen,QLinearGradient,QRadialGradient
import cv2,numpy as np
A=root/'assets'
S=2.4
W,H=1536,1152
fmt=QImage.Format_ARGB32_Premultiplied

def array(img):
    return np.frombuffer(img.constBits(),np.uint8).reshape(H,W,4).copy()

def flower_warp():
    """Thin plate registration: flower silhouette -> cleaned fur, in sticker pixels."""
    points=np.float64([
        (145,96,148,96),(157,127,152,127),(156,150,149,150),(147,190,151,190),
        (166,109,172,109),(205,128,210,128),(231,137,228,133),
        (300,131,300,125),(371,138,375,133),(417,124,417,117),
        (461,92,452,95),(454,120,452,120),(452,172,450,172),(454,198,446,198),
        (135,222,144,222),(126,257,137,257),(120,291,130,291),
        (95,313,110,313),(85,340,93,340),(90,362,96,362),
        (104,385,110,385),(142,400,142,398),(191,399,191,398),
        (240,412,240,417),(300,428,300,424),(361,414,361,416),
        (410,401,410,408),(439,389,447,396),(462,376,469,385),
        (481,364,486,368),(496,342,506,342),(516,310,514,310),
        (466,235,466,235),(476,274,476,274),
        (484,151,487,151),(500,105,506,105),(533,85,534,91),(560,106,555,106),
        (528,147,525,147),(545,182,534,182),(551,215,545,215),(547,251,543,251),
        (509,237,510,237),(519,274,519,274),(501,294,501,294),
        (216,227,215,227),(377,223,374,223),(302,268,302,268),
        (212,197,211,197),(379,195,376,195),(216,252,215,248),(377,247,374,245),
        (330,166,330,166),(300,340,300,340),(0,0,0,0),(640,0,640,0),
        (640,480,640,480),(0,480,0,480)])
    centers=points[:,:2]/100
    def radial(q):
        r=((q[:,None]-centers)**2).sum(axis=-1)
        return r*np.log(r+1e-15)
    def affine(q):return np.column_stack((np.ones(len(q)),q))
    mat=affine(centers)
    system=np.block([[radial(centers),mat],[mat.T,np.zeros((3,3))]])
    weights=np.linalg.solve(system,np.vstack((points[:,2:]-points[:,:2],np.zeros((3,2)))))
    v,u=np.mgrid[1:480:2,1:640:2]
    q=np.column_stack((u.ravel(),v.ravel()))/100
    shift=np.column_stack((radial(q),affine(q)))@weights
    return cv2.resize(shift.reshape(*u.shape,2).astype(np.float32),(W,H),interpolation=cv2.INTER_CUBIC)

def right_cheek(out):
    """Match the flower reference, before drawing the knot and blue ribbon."""
    region=np.s_[int(92*S):int(324*S),int(401*S):int(508*S)]
    yy,xx=np.mgrid[region].astype(np.float32)
    x,y=xx/S,yy/S
    def ramp(z):
        z=np.clip(z,0,1)
        return z*z*(3-2*z)
    def profile(rows):
        knots,vals=zip(*rows)
        return cv2.GaussianBlur(np.interp(y,knots,vals).astype(np.float32),(1,0),0,sigmaY=3*S)
    # The original ear has a narrow, nearly vertical inked edge. Its bend
    # starts below the tie and flattens before the cheek joins the tail.
    edge=profile([(95,460),(112,454),(126,452),(145,451.6),(182,451.6),
                  (194,452),(203,454),(215,460),(228,465),(243,469),
                  (257,473),(274,476),(290,480),(304,485)])
    d=edge-x
    mask=ramp((x-403)/30)*ramp((506-x)/24)*ramp((y-98)/23)*ramp((322-y)/26)
    mask*=ramp((d+8)/6)+ramp((y-251)/20)*(1-ramp((d+8)/6))
    offset=profile([(100,0),(119,-1.1),(150,-.5),(182,0),(192,-.9),
                    (204,1.5),(218,0),(229,-1.1),(244,.9),(260,.6),(280,0)])
    join=ramp((y-246)/35)*ramp((x-455)/25)*ramp((318-y)/29)
    moved=cv2.remap(out,xx+offset*S,yy-join*(15*S),cv2.INTER_CUBIC)
    alpha=moved[:,:,3:4].astype(np.float32)
    paint=moved[:,:,:3].astype(np.float32)
    # Carry fine fur through the shadow. Sample low frequencies from the
    # original cheek, excluding the cord, loose petals and the old matte.
    ref=QImage(str(A/'rig/flower-source.png')).convertToFormat(fmt)
    sample=array(ref).astype(np.float32)
    sample=cv2.GaussianBlur(sample,(0,0),3.1*S)
    tone=cv2.remap(sample,np.minimum(xx,(edge-7)*S),yy,cv2.INTER_LINEAR)
    tone=tone[:,:,:3]*255/np.maximum(tone[:,:,3:],1)
    low=cv2.GaussianBlur(paint,(0,0),2.6*S)
    inside=ramp((d-2)/9)*ramp((y-177)/15)*ramp((310-y)/22)
    paint+=(tone-low)*inside[:,:,None]*.82
    ear=ramp((y-108)/17)*ramp((198-y)/18)*ramp((22-d)/12)
    rim=ramp((d-3.4)/3.2)
    tint=np.float32([22,16,25])+rim[:,:,None]*np.float32([106,116,114])
    paint+=(tint*alpha/255-paint)*(ear*.9)[:,:,None]
    # The narrow red-brown cheek accent sits inside a dark outer shadow.
    band=ramp((y-192)/12)*ramp((303-y)/22)*ramp((20-d)/14)*ramp((d+6)/6)
    warmth=np.exp(-((y-249)/12)**4)
    shade=np.float32([29,28,43])+warmth[:,:,None]*np.float32([0,1,24])
    shade+=ramp((y-255)/35)[:,:,None]*np.float32([25,27,21])
    paint+=(shade*alpha/255-paint)*(band*.68)[:,:,None]
    # A smooth contour removes isolated stair steps along the original fur.
    clean=ramp((y-116)/14)*ramp((271-y)/15)*ramp((7-d)/4)*ramp((d+7)/5)
    opacity=ramp((d+1.05)/2.1)[:,:,None]*255
    fill=np.where((y<190)[:,:,None],tint,shade)
    paint=paint*(1-clean[:,:,None])+fill*opacity/255*clean[:,:,None]
    alpha=alpha*(1-clean[:,:,None])+opacity*clean[:,:,None]
    moved[:,:,3]=np.uint8(alpha[:,:,0])
    moved[:,:,:3]=np.uint8(np.clip(paint,0,alpha))
    out[region]=np.uint8(out[region]*(1-mask[:,:,None])+moved*mask[:,:,None]+.5)

def jelly_rim(out):
    """Smooth the bend from the puddle to the tail before applying the glint."""
    # Follow the continuous arc of sticker 16, in the flower pose's coordinates.
    rows,cols=np.mgrid[int(299*S):int(424*S),int(396*S):int(520*S)].astype(np.float32)
    x,y=cols/S,rows/S
    t=np.linspace(0,1,512)
    def cubic(a,b,c,d):
        return a*(1-t)**3+3*b*t*(1-t)**2+3*c*t**2*(1-t)+d*t**3
    arc=np.interp(x,cubic(400,464,499,511),cubic(404,384,364,312))
    def ease(v):
        v=np.clip(v,0,1)
        return v*v*(3-2*v)
    coverage=ease((arc-y+1.2)/2.4)
    weight=ease((x-402)/22)*ease((511-x)/6)*ease((y-300)/16)
    section=out[int(299*S):int(424*S),int(396*S):int(520*S)]
    # Continue nearby fur through the tiny corners, without stretching the
    # texture across the cheek or pulling highlights out of the silhouette.
    old=section[:,:,3].astype(np.float32)/255
    fur=cv2.remap(out,cols-8*S,rows-9*S,cv2.INTER_LINEAR)
    rgb=fur[:,:,:3].astype(np.float32)
    opacity=old+(coverage-old)*weight
    old_dist=cv2.distanceTransform(np.uint8(old>.97),cv2.DIST_L2,5)/S
    blend=np.maximum(ease((7-old_dist)/5),ease((y-arc+6)/6))*weight
    ink=section[:,:,:3]/np.maximum(old[:,:,None],.001)
    tone=ink*(1-blend[:,:,None])+rgb*blend[:,:,None]
    section[:,:,:3]=np.uint8(np.clip(tone*opacity[:,:,None]+.5,0,255))
    section[:,:,3]=np.uint8(255*opacity+.5)
    region=np.s_[int(318*S):int(409*S),int(387*S):int(503*S)]
    yy,xx=np.mgrid[region].astype(np.float32)
    x,y=xx/S,yy/S
    skin=out[region]
    alpha=skin[:,:,3,None].astype(np.float32)
    rgb=skin[:,:,:3].astype(np.float32)
    # The narrow painted glint sits above a wider, softer reflected band.
    # Use the intact contour to follow the curve towards the bouquet.
    dist=cv2.distanceTransform(np.uint8(alpha[:,:,0]>240),cv2.DIST_L2,5)/S
    band=np.exp(-((x-453)/34)**4-((dist-2.3)/6.6)**2)
    ridge=361-.43*(x-453)
    core=np.exp(-((x-454)/17)**4-((y-ridge)/3.6)**2)
    flare=np.exp(-((x-464)/5)**2-((y-354)/4)**2)
    glint=np.exp(-((x-415)/5.6)**2-((y-389+.27*(x-415))/2.5)**2)
    weight=np.clip(.48*band+.56*core+.28*flare+.73*glint,0,.88)
    weight*=np.clip((x-391)/12,0,1)*np.clip((500-x)/14,0,1)
    light=alpha*np.float32([.955,.966,1.0])
    skin[:,:,:3]=np.uint8(np.clip(rgb+(light-rgb)*weight[:,:,None]+.5,0,alpha))

def coat():
    img=QImage(str(A/'hd/00.png')).convertToFormat(fmt)
    assert img.size().toTuple()==(W,H)
    y,x=np.mgrid[:H,:W].astype(np.float32)/S
    def smooth(a):
        a=np.clip(a,0,1)
        return a*a*(3-2*a)
    # Project the higher ear tips, lower belly and bent tail independently.
    grid=flower_warp()
    x0,y0=x,y
    x,y=x+grid[:,:,0],y+grid[:,:,1]
    top=smooth((225-y)/113)
    right=smooth((x-430)/66)
    foot=smooth((y-273)/115)
    xx=x-9-(x-298)*(.16*top*(1-right)+.05*foot)-right*(18-11*foot)
    yy=y+19+smooth((199-y)/47)*7-12*top*smooth((abs(x-302)-75)/65)+right*5-13*foot
    # The flower eyes are a little shorter than the calm expression.
    inside=smooth((39-np.minimum(abs(x0-216),abs(x0-377)))/16)
    delta=y0-np.where(x0<295,227,223)
    yy+=.095*inside*delta*smooth((36-abs(delta))/12)
    # Close mouth: sample the same fur below it, preserving the cheek texture.
    x,y=x0,y0
    master=array(img)
    src=master.copy()
    w=np.clip((1-((x-291)/57)**2-((y-269)/17)**2)*2.3,0,1)[:,:,None]
    master=np.uint8(master*(1-w)+np.roll(src,-64,axis=0)*w)
    out=cv2.remap(master,xx*S,yy*S,cv2.INTER_CUBIC)
    blush=np.exp(-((np.abs(x-301)-116)/46)**2-((y-259)/29)**2)
    out[:,:,:3]=np.uint8(np.clip(out[:,:,:3]+blush[:,:,None]*np.float32([-5,-8,12]),0,out[:,:,3,None]))
    right_cheek(out)
    jelly_rim(out)
    return QImage(out.data,W,H,W*4,fmt).copy()

def paint(body):
    canvas=QImage(W,H,fmt)
    canvas.fill(Qt.transparent)
    p=QPainter(canvas)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(S,S)
    def line(coords,col,width,fill=None):
        path=QPainterPath(QPointF(*coords[:2]))
        for i in range(2,len(coords),6):path.cubicTo(*coords[i:i+6])
        if fill is not None:
            path.closeSubpath()
            p.fillPath(path,fill)
        if width:p.strokePath(path,QPen(QColor(col),width,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
    def grad(x,y,r,*colors):
        g=QRadialGradient(x,y,r)
        for i,c in enumerate(colors):g.setColorAt(i/(len(colors)-1),QColor(c))
        return g
    # Both outer lashes taper back into the upper rim. The original inner
    # mouth stroke is lighter than the two short, broad corner strokes.
    lash=[197,218,204,211,206,202,210,196,212,192,215,195,217,199,
          220,203,228,203,233,219,227,210,220,207,214,207,
          209,209,205,215,197,218]
    # Mirror around the eye centres (216,227) and (377,223).
    for stroke in (lash,[593-v if i%2==0 else v-4 for i,v in enumerate(lash)]):
        line(stroke,None,0,QColor('#251319'))
    # Vary the lower lid weight without making a solid ring.
    line([201,238,209,247,218,247,230,237,224,247,220,250,215,250,
          210,250,204,245,201,238],None,0,QColor('#4b2827'))
    line([362,233,371,243,382,245,392,231,389,240,384,246,378,246,
          372,246,367,242,362,233],None,0,QColor('#492624'))
    arch=QLinearGradient(282,266,318,266)
    for pos,col in [(0,'#663d30'),(.24,'#947569'),(.52,'#b2a19a'),(.78,'#947569'),(1,'#673a31')]:
        arch.setColorAt(pos,QColor(col))
    path=QPainterPath(QPointF(282,266))
    path.cubicTo(290,270,309,270,318,266)
    p.strokePath(path,QPen(arch,2.2))
    line([290,269,284,268,274,266,275,261,276,255,281,258,283,261,
          285,264,286,267,290,269],None,0,QColor('#402326'))
    line([308,269,314,267,315,261,320,258,324,256,327,262,323,265,
          320,267,314,267,308,269],None,0,QColor('#402326'))
    # Original knotted cords sit outside the ears and loop back to the knot.
    def cord(a):
        line(a,'#38222a',5.6)
        line(a,'#93768b',1.7)
    cord([144,199,135,188,109,141,104,170,99,189,116,193,139,203])
    cord([142,198,134,169,133,146,142,146,150,148,143,181,144,198])
    cord([140,202,120,205,99,246,72,246,82,258,107,240,119,224,127,213,135,208,140,202])
    cord([137,203,116,196,106,205,84,220])
    cord([454,192,461,171,461,149,468,148,477,153,460,180,456,192])
    cord([454,193,468,172,494,163,500,189,501,210,488,205,478,195,468,187,460,190,454,193])
    cord([455,193,477,197,468,237,510,249,510,261,487,249,477,228,470,212,468,201,455,193])
    for x,y in ((142,201),(455,192)):
        p.setPen(QPen(QColor('#321e29'),2.7));p.setBrush(grad(x-2,y-2,8,'#ad8994','#634259','#321e29'))
        p.drawEllipse(QPointF(x,y),6,6)
    # Cornflower-blue ribbon tied around the original tail.
    blue='#344277'
    line([533,272,517,259,499,250,493,268,489,279,500,284,530,278],blue,3,grad(501,264,31,'#aec6fc','#698cdb','#404f9c'))
    line([529,271,510,266,480,275,478,305,496,300,513,291,530,279],blue,3,grad(491,284,34,'#9db8fa','#587cd1','#35488c'))
    line([534,271,550,252,565,257,558,287,548,286,543,282,534,278],blue,3,grad(548,267,21,'#91b1f4','#4b69bd','#303873'))
    line([533,277,542,287,535,307,545,323,556,321,561,301,577,303,566,284,552,275,533,271],blue,3,grad(554,295,26,'#94b2ef','#546fc4','#303d86'))
    line([526,277,513,278,508,283,501,285],'#455398',2.6)
    line([539,277,555,284,553,300,553,305],'#374886',2.8)
    p.setBrush(grad(529,270,14,'#b2ceff','#567cd5','#384b9c'));p.setPen(QPen(QColor(blue),2.6))
    p.drawEllipse(QPointF(532,273),8.5,10)
    line([490,290,493,285,501,281,505,281],'#9ac2fa',3)
    line([550,282,556,284,559,287,560,290],'#afc7ff',3)
    line([501,265,503,262,506,262,509,263],'#d3e3ff',3)
    bouquet(p,line,grad)
    p.end()
    # Soften the ink to match the original painted edges. Keep all alpha premultiplied.
    ink=array(canvas)
    rng=np.random.default_rng(302)
    texture=cv2.GaussianBlur(rng.normal(size=(H,W)).astype(np.float32),(0,0),2.5)*34
    y,x=np.mgrid[:H,:W].astype(np.float32)/S
    effect=((y>309)&(x<420))|((x>476)&(y>243))
    # Small broken wet-brush accents on the cords, ribbon and petals.
    grain=cv2.GaussianBlur(rng.normal(size=(H,W)).astype(np.float32),(0,0),7)
    texture+=(grain*315+cv2.GaussianBlur(grain,(0,0),14)*310)*effect
    alpha=ink[:,:,3,None]
    ink[:,:,:3]=np.uint8(np.clip(ink[:,:,:3]+texture[:,:,None]*alpha/255,0,alpha))
    # Maintain finer paint edges inside the tiny blossoms.
    soft=cv2.GaussianBlur(ink,(0,0),1.98)
    ink=cv2.GaussianBlur(ink,(0,0),1.36)
    ink[~effect]=soft[~effect]
    p=QPainter(body);p.drawImage(0,0,QImage(ink.data,W,H,W*4,fmt));p.end()
    return body

def bouquet(p,line,grad):
    # Trace the overlapping outer contours from the 03 master. Soft patches
    # of the original pigment separate the petals without radial outlines.
    for coords,col in [
        ([238,372,221,373,201,382,196,395,212,391,221,389,242,396],'#564334'),
        ([268,392,245,388,216,402,210,424,225,412,232,404,261,406],'#736138'),
        ([352,387,371,372,396,374,403,392,389,386,377,390,359,399],'#675037'),
        ([335,408,350,392,379,390,395,424,380,413,362,416,335,408],'#959350'),
        ([276,394,282,410,282,431,302,442,317,432,318,413,321,395],'#b5a66b')]:
        line(coords,'#492423',4.5,grad(coords[8],coords[9],39,col,'#948551','#453529'))
    line([231,374,240,385,256,390,294,385,302,399,300,403,284,409,
          271,398,251,411,232,408,248,402,250,395,231,374],'#402021',3,QColor('#55312c'))
    purple=[245,393,232,383,219,383,222,365,213,353,225,341,238,341,
            241,320,256,311,269,324,282,316,303,328,305,344,
            315,358,304,375,293,377,289,393,279,389,267,391,
            259,390,252,398,245,393]
    orange=[286,369,283,355,295,347,308,347,317,339,326,345,332,350,
            346,336,363,345,366,356,379,360,380,379,371,386,
            376,401,361,408,349,407,342,418,325,419,316,409,
            304,417,290,413,289,402,281,396,285,383,286,369]
    def bloom(points,colors,edge):
        path=QPainterPath(QPointF(*points[:2]))
        for k in range(2,len(points),6):path.cubicTo(*points[k:k+6])
        path.closeSubpath()
        p.save()
        p.setClipPath(path)
        p.fillPath(path,colors)
        # The source has block compression around the overlap. Use its
        # diffused colour only, retaining the traced edge and petal silhouettes.
        p.setOpacity(.77)
        p.drawImage(QPointF(0,0),pigment)
        p.restore()
        p.strokePath(path,QPen(QColor(edge),4.6,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
    rgba=array(QImage(str(A/'rig/flower-source.png')).convertToFormat(fmt))
    rgba=cv2.GaussianBlur(rgba,(0,0),2.35*S)
    pigment=QImage(rgba.data,W,H,W*4,fmt).copy()
    pigment.setDevicePixelRatio(S)
    def dab(x,y,w,h,angle,color,opacity):
        p.save()
        p.translate(x,y)
        p.rotate(angle)
        p.scale(w,h)
        p.setOpacity(opacity)
        c=QColor(color)
        g=QRadialGradient(0,0,1)
        g.setColorAt(0,c);g.setColorAt(.56,c)
        c.setAlpha(0)
        g.setColorAt(1,c)
        p.setBrush(g);p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(0,0),1,1)
        p.restore()
    bloom(purple,grad(250,333,62,'#ced4ff','#8289de','#51448c'),'#46233c')
    for params in [(257,335,9,15,-20,'#c4dcff',.93),(277,335,7,13,40,'#bfd2ff',.85),
                   (233,357,10,15,20,'#b2cfff',.92),(252,381,17,9,12,'#abaeee',.87),
                   (245,364,7,15,40,'#554889',.62),(271,368,21,9,-18,'#35337c',.86),
                   (258,350,6,9,26,'#f4d9cf',.62),(264,360,7,8,10,'#fff6d0',.97),
                   (244,375,5,4,0,'#daeaff',.88),(287,349,7,10,30,'#919aff',.77)]:
        dab(*params)
    line([242,347,241,354,248,360,254,360,247,362,240,354,242,347],None,0,QColor('#906158a2'))
    line([263,361,271,358,277,353,279,347,279,358,270,362,263,361],None,0,QColor('#be554b99'))
    line([248,380,256,378,258,369,256,366,262,367,261,380,248,380],None,0,QColor('#a4505095'))
    line([262,356,258,365,269,365,266,357,265,355,264,354,262,356],None,0,QColor('#fff8df'))
    line([250,329,252,326,260,326,261,334,257,330,254,332,250,329],None,0,QColor('#cddfff'))
    bloom(orange,grad(333,355,55,'#f7b377','#e9894e','#ffe3a3'),'#532724')
    for params in [(304,372,19,10,14,'#ffcf98',.85),(295,370,8,5,0,'#ffefd1',.85),
                   (303,401,13,8,15,'#fff1b0',.95),(319,360,8,16,-39,'#ffbf7e',.8),
                   (340,362,6,14,27,'#ffca86',.9),(345,358,4,5,0,'#fff0bc',.9),
                   (361,371,15,8,-32,'#ffae6a',.8),(358,398,15,9,-22,'#ffe9be',.84),
                   (334,404,14,9,12,'#ffedc0',.92),(340,390,9,14,-35,'#cb694e',.72),
                   (322,385,14,6,27,'#7f3025',.8),(335,379,6,13,29,'#b43f23',.82),
                   (329,381,3,3,0,'#ffe1a7',.89),(302,426,11,7,7,'#e7dc9f',.9)]:
        dab(*params)
    line([307,366,314,368,324,379,327,380,319,370,313,362,307,366],None,0,QColor('#bda04c32'))
    line([339,362,333,369,334,379,330,382,338,379,335,371,339,362],None,0,QColor('#cbb03825'))
    line([320,386,314,391,321,403,320,406,325,401,317,393,320,386],None,0,QColor('#ac773f2b'))
    line([340,384,347,385,359,377,362,374,359,380,346,390,340,384],None,0,QColor('#b4af4e34'))
    line([314,381,319,379,327,385,329,389,324,387,317,385,314,381],None,0,QColor('#963a24'))
    line([367,359,375,359,379,361,382,369],'#4d2827',3.4)
    line([282,412,289,418,306,419,315,412],'#603527',3.1)

if __name__=='__main__':
    app=QApplication([])
    body=paint(coat())
    if '--check' in sys.argv:
        body.scaled(640,480,Qt.IgnoreAspectRatio,Qt.SmoothTransformation).save(str(root/'artifacts/cheek-check.png'))
        sys.exit()
    assert body.save(str(A/'rig/flower-master.png'))
    small=body.scaled(640,480,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
    folder=A/'layers/03'
    assert small.save(str(folder/'body.png'))
    artist=QPainter(body)
    artist.setRenderHint(QPainter.SmoothPixmapTransform)
    for petal in sorted(folder.glob('front-*.png')):
        artist.drawImage(body.rect(),QImage(str(petal)))
    artist.end()
    assert body.save(str(A/'hd/03.png'))
