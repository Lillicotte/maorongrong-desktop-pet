"""Independent, unwarped foreground animation in 640 x 480 sticker coordinates."""
from functools import lru_cache
from math import sin,cos,tau
import json
import cv2
import numpy as np
from PySide6.QtCore import Qt,QPointF
from PySide6.QtGui import QImage,QPainter,QPixmap,QColor,QPen,QPainterPath
from pose_change import pixels,still
from fluid_fx import FLUID,plates,draw_flow,refine_small

LAYERED=FLUID|{2,3,4,5,8,12,13,14,15,17,20,21}
FMT=QImage.Format_ARGB32_Premultiplied

def pixmap(data):
    a=np.ascontiguousarray(data)
    return QPixmap.fromImage(QImage(a.data,a.shape[1],a.shape[0],a.strides[0],FMT).copy())

def polygon(points):
    mask=np.zeros((480,640),np.uint8)
    cv2.fillPoly(mask,[np.array(points,np.int32)],255,lineType=cv2.LINE_AA)
    return mask

def part(data,mask):
    x,y,w,h=cv2.boundingRect(mask)
    region=data[y:y+h,x:x+w]
    ink=region.astype(np.uint16)*mask[y:y+h,x:x+w,None]//255
    return pixmap(ink.astype(np.uint8)),x+w/2,y+h/2

def hd(root,n):
    return pixels(still(root/'hd'/f'{n:02}.png',0).scaled(640,480,Qt.IgnoreAspectRatio,Qt.SmoothTransformation))

def hearts(root,src):
    # The three hearts overlap an ear, a cheek and the tail. Use registered
    # matching fur from the open smile, never a crop of the surrounding body.
    shapes=[
      [(64,94),(146,92),(166,110),(177,118),(181,134),(179,151),(169,167),(156,180),(128,199),(66,194)],
      [(86,272),(123,274),(137,282),(149,273),(163,269),(178,273),(186,287),(184,302),(174,320),(153,342),(125,332),(106,320),(96,318)],
      [(439,157),(464,164),(477,167),(488,153),(502,147),(516,150),(535,156),(534,193),(518,196),(509,210),(500,217),(481,216),(437,202)]]
    donor=hd(root,25)
    body=src.copy()
    parts=[]
    for i,points in enumerate(shapes):
        mask=polygon(points)
        pigment=src[:,:,2].astype(float)-src[:,:,0]
        matte=np.uint8(np.clip((pigment-10)/17,0,1)*mask)
        matte=cv2.morphologyEx(matte,cv2.MORPH_CLOSE,np.ones((7,7),np.uint8))
        matte=cv2.GaussianBlur(matte,(3,3),.65)
        parts.append(part(src,matte))
        shift=[(1,-11),(0,-6),(0,-11)][i]
        patch=cv2.warpAffine(donor,np.float32([[1,0,shift[0]],[0,1,shift[1]]]),(640,480))
        cover=cv2.GaussianBlur(cv2.dilate(mask,np.ones((7,7),np.uint8)),(7,7),1.25)[:,:,None]/255
        body=np.uint8(body*(1-cover)+patch*cover)
    return body,parts

def music(root,src):
    # Contour at the staff/ear crossing; the ear is kept in front of the staff.
    mask=polygon([(54,460),(54,182),(122,161),(134,151),(168,153),(202,162),
        (233,165),(304,152),(346,149),(370,126),(391,92),(394,95),(410,132),
        (431,152),(453,207),(465,279),(471,281),(474,212),(469,179),
        (481,159),(557,167),(570,459)])
    body=cv2.multiply(src,np.repeat(mask[:,:,None],4,axis=2),scale=1/255)
    # Restore the hidden tip with the clean tail of the same character.
    tip=cv2.warpAffine(hd(root,25),np.float32([[1,0,15],[0,1,12]]),(640,480))
    yy,xx=np.mgrid[:480,:640]
    # Continue the inner tail edge down to the root. Preserve full source alpha.
    body[(xx>=466)&(yy>=180)]=src[(xx>=466)&(yy>=180)]
    cover=np.clip((209-yy)/42,0,1)*np.clip((xx-456)/8,0,1)
    body=np.uint8(body*(1-cover[:,:,None])+tip*cover[:,:,None])
    # Preserve the brown pigment of the notes. The original blue staff is
    # reconstructed continuously under every note and behind the ear.
    b,g,r,a=cv2.split(src.astype(np.float32))
    brown=np.clip((r-b+19)/31,0,1)*np.clip((a*.68-b)/35,0,1)
    parts=[]
    for points in [
        [(107,121),(109,106),(131,96),(131,47),(189,52),(185,147),(158,142)],
        [(188,151),(188,127),(207,124),(207,81),(274,81),(270,154),(242,159),(225,151)],
        [(279,151),(279,131),(302,124),(302,86),(318,86),(325,144),(301,151)],
        [(338,127),(338,92),(370,75),(370,93),(354,130)],
        [(404,52),(427,52),(449,117),(426,124),(405,104)],
        [(436,141),(440,123),(463,119),(463,72),(526,88),(499,167),(475,162)]]:
        matte=np.uint8(polygon(points)*brown)
        parts.append(part(src,matte))
    # Reuse intact note glyphs where the low-res source obscures a stem.
    for i,donor,scale in [(2,2,1),(3,2,.69),(4,2,.80),(5,0,1.02)]:
        note=parts[donor][0]
        if i!=2:
            parts[i]=(note.scaledToHeight(round(note.height()*scale),Qt.SmoothTransformation),*parts[i][1:])
    return body,parts

def detached(src,n):
    # Label complete ink islands, preserving antialiasing around their edges.
    _,labels,stats,_=cv2.connectedComponentsWithStats(np.uint8(src[:,:,3]>64))
    main=1+np.argmax(stats[1:,4])
    body=src.copy()
    selected=[j for j in range(1,len(stats)) if j!=main and stats[j,4]>25]
    if n==3:selected=[j for j in selected if not 190<stats[j,1]<230]
    if n==13:selected.sort(key=lambda j:stats[j,0])
    parts=[]
    groups=[selected] if n in (5,8,14,15) else [[j] for j in selected]
    for group in groups:
        m=np.uint8(np.isin(labels,group))*255
        m=cv2.dilate(m,np.ones((5,5),np.uint8))
        m[labels==main]=0
        parts.append(part(src,m))
        body[m>0]=0
    if n==3:
        # The three red petals cross the tail and the two sides of the puddle.
        # Restore just those intersections from neighbouring fur before motion.
        for points,contour,shift in [
            ([(506,172),(538,154),(570,169),(574,214),(544,213),(533,194)],
             [(490,140),(548,140),(533,162),(528,184),(536,220),(496,225)],(-22,0)),
            ([(95,310),(110,292),(146,300),(144,324),(120,337),(93,326)],
             [(123,287),(155,290),(156,350),(81,350),(95,320),(114,310)],(54,0)),
            ([(453,372),(489,359),(536,357),(534,423),(461,423)],
             [(448,352),(523,343),(498,363),(480,383),(447,401)],(-45,-32))]:
            red=src[:,:,2].astype(float)-src[:,:,0]
            mask=cv2.min(polygon(points),np.uint8(np.clip((red-25)*7,0,255)))
            mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((5,5),np.uint8))
            parts.append(part(src,mask))
            fill=cv2.dilate(mask,np.ones((5,5),np.uint8))
            alpha=cv2.GaussianBlur(polygon(contour),(9,9),2)
            # Sample inside the matching surface. Avoid the transparent border
            # and other nearby petals when replacing the covered texture.
            repair=np.roll(src,(-shift[1],-shift[0]),axis=(0,1))
            if shift[0]==-22:
                repair[:,500:555]=cv2.resize(src[:,498:509],(55,480),interpolation=cv2.INTER_CUBIC)
            weak=repair[:,:,3]<190
            repair[weak]=(161,158,156,255)
            repair=cv2.multiply(repair,np.repeat(alpha[:,:,None],4,axis=2),scale=1/255)
            mix=cv2.GaussianBlur(cv2.dilate(fill,np.ones((5,5),np.uint8)),(9,9),1.8)[:,:,None]/255
            body=np.uint8(body*(1-mix)+repair*mix)
    return body,parts

def party(root,src):
    # Streamers and pennants behind the ears and the tail. Keep the hat and
    # bow attached to the character. Recover fur where the tail crosses a loop.
    from fluid_fx import shift,feather,mix
    body,parts=detached(src,20)
    clean=shift(hd(root,25),5,7)
    for points in [
        [(71,114),(137,113),(171,134),(164,161),(143,178),(127,172),(127,144),(72,144)],
        [(78,151),(155,207),(151,244),(77,244)],
        [(341,162),(362,133),(357,70),(396,89),(385,148),(356,165)],
        [(424,146),(477,76),(520,75),(522,105),(464,117),(479,132),(474,161),(429,167)],
        [(437,211),(471,204),(488,238),(466,232),(451,254),(445,256)],
        [(506,193),(559,161),(546,231),(513,210)]]:
        m=polygon(points)
        chroma=src[:,:,2].astype(float)-src[:,:,0]
        m=cv2.min(m,np.uint8(np.clip((chroma-13)*12,0,255)))
        m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((5,5),np.uint8))
        ink=cv2.min(m,np.uint8(np.clip((src[:,:,2].astype(float)-95)*6,0,255)))
        _,labels,stats,_=cv2.connectedComponentsWithStats(np.uint8(ink>8))
        ink[stats[labels,4]<25]=0
        parts.append(part(src,ink))
        body=mix(body,clean,feather(m,2,1.3))
    return body,parts

def stars(root,src,n):
    body=pixels(still(root/'transitions'/f'{n:02}_in.webp',7))
    if n==2:
        parts=[]
        for i in range(3):
            ink=pixels(still(root/'rig'/f'smug{i}.png',0))
            parts.append(part(ink,np.uint8(ink[:,:,3]>1)*255))
    else:
        outline=polygon([(55,50),(161,52),(159,104),(145,143),(146,152),
                         (190,182),(182,182),(133,172),(126,182),(93,248),(55,202)])
        xmask=polygon([(122,133),(181,106),(198,125),(194,144),(140,150),
                       (165,246),(137,252),(120,181)])
        rays=np.uint8(np.clip((src[:,:,2].astype(float)-157)*4,0,255))
        shape=np.maximum(outline,cv2.min(xmask,rays))
        parts=[part(src,shape)]
        donor=cv2.warpAffine(hd(root,25),np.float32([[1,0,-6],[0,1,-11]]),(640,480))
        body=src.copy()
        replace=cv2.dilate(np.maximum(outline,xmask),np.ones((5,5),np.uint8))
        cover=cv2.GaussianBlur(replace,(7,7),1.5)[:,:,None]/255
        body=np.uint8(body*(1-cover)+donor*cover)
    return body,parts

@lru_cache(maxsize=24)
def assets(root,n):
    folder=root/'layers'/f'{n:02}'
    index=folder/'layers.json'
    if index.is_file():
        data=json.loads(index.read_text('utf8'))
        body=QPixmap(str(folder/'body.png'))
        parts=[(QPixmap(str(folder/row['file'])).copy(*row['rect']),*row['center'])
               for row in data]
        if not body.isNull() and all(not p.isNull() for p,_,_ in parts):
            return body,parts
    return make_assets(root,n)

def make_assets(root,n):
    if n==3 and (root/'rig/flower-master.png').exists():
        # Petals stay registered to the original art, even after replacing the coat.
        raw=still(root/'rig/flower-source.png',0).scaled(640,480,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
        _,parts=detached(pixels(raw),3)
        clean=still(root/'rig/flower-master.png',0).scaled(640,480,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
        return clean,parts
    src=hd(root,n)
    if n in FLUID:body,parts=plates(root,n,src)
    elif n==20:body,parts=party(root,src)
    elif n==21:body,parts=hearts(root,src)
    elif n==17:body,parts=music(root,src)
    elif n in (2,12):body,parts=stars(root,src,n)
    else:body,parts=detached(src,n)
    if n in (3,17):body=refine_small(root,n,body)
    return pixmap(body),parts

def ease(x):
    x=max(0,min(1,x))
    return x*x*(3-2*x)

def staff(p,t,strength):
    # Identical displacement for all five lines maintains constant spacing.
    p.setRenderHint(QPainter.Antialiasing)
    for k in range(5):
        path=QPainterPath()
        for j in range(99):
            u=j/98
            x=94+453*u
            y=67+16*k+13*sin(tau*u-.28)+strength*5*sin(t+u*5.4)
            if j==0:path.moveTo(x,y)
            else:path.lineTo(x,y)
        for width,alpha in [(11,32),(7,60),(4,139)]:
            p.setPen(QPen(QColor(107,158,177,alpha),width,Qt.SolidLine,Qt.RoundCap))
            p.drawPath(path)

def stationary(x,y):return 0.,0.

def draw(p,n,root,age,strength,opacity=1,accessory=True,anchor=stationary,*,looped=False):
    _,parts=assets(root,n)
    if n in FLUID:return draw_flow(p,n,parts,age,strength,opacity,accessory,anchor)
    t=age*tau/(3.30 if looped and n==2 else 2.88)
    if not accessory and n!=20:
        if n==17:
            p.setOpacity(opacity)
            staff(p,t,strength)
        return
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    for i,(sprite,x,y) in enumerate(parts):
        if n==20 and accessory!=(i<8):continue
        phase=t+i*2.09
        dx=dy=angle=0
        alpha=scale=1
        if n==15 or (n==2 and i==2):
            # Original puff leaves the mouth, expands, curls away and clears
            # completely before the next breath. No duplicated background.
            u=(age/(1.65 if n==2 else 1.38))%1
            out=ease(u/.54)
            alpha=1-strength*(1-ease(u/.12)*ease((.84-u)/.32))
            scale=1+strength*(-.66+.66*out+.13*ease((u-.48)/.34))
            dx=(1-out)*(76 if n==2 else 45)-26*ease((u-.42)/.46)
            dy=(1-out)*(-58 if n==2 else 36)-28*ease((u-.44)/.42)
            angle=10*sin(u*tau)
        elif n==21:
            dx=6*sin(phase)
            dy=11*sin(phase+.7)
            angle=5*sin(phase-.5)
            alpha=ease((age-i*.095)/.28)
        elif n==17:
            dy=5*sin(t+x*.012)+3*cos(phase*1.5)
            dx=2*sin(phase)
            angle=5*sin(phase)
        elif n==20 and i>=8:
            dx,dy,angle=2*sin(phase),4*cos(phase),5*sin(phase)
        elif n in (3,20):
            dx,dy,angle=4*sin(phase),6*cos(phase*(1.5 if looped else 1.25)),10*sin(phase)
        elif n in (5,8):
            dx,dy,angle=5*sin(t),7*cos(t),4*sin(t)
            scale=1+.05*strength*sin(t)
            alpha=1-.24*strength*(1+cos(t))
        elif n==14:
            dx,dy,angle=3*sin(t),6*cos(t),9*sin(t)
            scale=1+.1*strength*max(0,cos(t))**5
        elif n==13:
            u=(age%2.24)/2.24
            alpha=ease((u-i*.115)/.09)*ease((.71+i*.115-u)/.09)
        elif n in (2,12) and i<2:
            pulse=(.5+.5*cos(phase*2))**3
            scale=1+strength*(.27*pulse-.13)
            alpha=1-strength*(.32 if looped else .52)*(1-pulse)
            angle=6*sin(phase)
        elif n==4:
            pulse=max(0,sin(age*5-i*.68))
            dx,dy=-6*pulse,2*sin(phase)
            scale=1+strength*(.16*pulse-.07)
            alpha=1-strength*.42*(1-pulse)
        else:dx,dy,angle=4*sin(t),5*cos(t),6*sin(t)
        p.save()
        p.setOpacity(opacity*alpha)
        p.translate(x+dx*strength,y+dy*strength)
        p.rotate(angle*strength)
        p.scale(scale,scale)
        p.drawPixmap(QPointF(-sprite.width()/2,-sprite.height()/2),sprite)
        p.restore()

class Overlay:
    """Track separate time origins, including interrupted transitions."""
    def __init__(self,root):
        self.root=root
        self.n=None
        self.start=0.
        self.outgoing=None
        self.cached=None

    def select(self,n,now,delay):
        if n==self.n:return
        if self.n and now>self.start:
            self.outgoing=(self.n,self.start,now)
        self.n=n
        self.cached=None
        self.start=now+delay if n else now

    def body(self,size):
        if self.cached is None or self.cached.size()!=size:
            self.cached=assets(self.root,self.n)[0].scaled(size,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
        return self.cached

    def composite(self,body,now,strength,stretch=0,angle=0,anchor=stationary,*,looped=False):
        tracks=[]
        if self.outgoing:
            n,start,end=self.outgoing
            fade=1-ease((now-end)/.24)
            if fade:tracks.append((n,now-start,fade*ease((end-start)/.24)))
            else:self.outgoing=None
        if self.n and now>self.start:
            age=now-self.start
            tracks.append((self.n,age,ease(age/.24)))
        if not tracks and not stretch:return body
        result=QPixmap(body.size())
        result.fill(Qt.transparent)
        p=QPainter(result)
        try:
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            for front in (False,True):
                if front:
                    p.save()
                    if stretch:
                        x,y=result.width()/2,result.height()*.67
                        p.translate(x,y)
                        p.rotate(angle)
                        p.scale(1+stretch,1-stretch*.7)
                        p.rotate(-angle)
                        p.translate(-x,-y)
                    p.drawPixmap(0,0,body)
                    p.restore()
                for n,age,opacity in tracks:
                    p.save()
                    p.scale(body.width()/640,body.height()/480)
                    draw(p,n,self.root,age,strength,opacity,front,anchor if n==self.n else stationary,looped=looped)
                    p.restore()
        finally:p.end()
        return result
