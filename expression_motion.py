"""Loop controls in the original 640 x 480 artwork coordinate system."""
from functools import lru_cache
import math
import cv2
import numpy as np
from PySide6.QtGui import QImage,QPixmap,QPainter
from PySide6.QtCore import QPointF

# Lateral excursion, vertical excursion, period, roll, mouth movement.
PROFILES={
    1:(3,3,4.6,1,0), 2:(6,5,3.7,4,1.6), 3:(7,4,4.3,3,1),
    4:(5,4,2.3,3,3), 5:(2,5,4.8,1.4,1), 6:(4,5,2.2,2,4),
    7:(3,4,1.8,2,3), 8:(1.6,4,5.6,1,1), 9:(4,5,1.6,2,3),
    10:(4,4,3.4,2,1), 11:(4,2,4.8,3,1), 12:(5,4,2.6,3,2),
    13:(3,2.5,4.4,1.6,0), 14:(7,3,4.1,6,1), 15:(3,5,2.4,2,2),
    16:(4,3,3.2,2,1), 17:(6,3,2.88,4,2), 18:(2,4,2.7,1,4),
    19:(3,5,2.1,2,2), 20:(7,6,1.9,4,3), 21:(6,4,2.8,3,2),
    22:(3,3,2.8,2,1), 23:(4,3,3.6,2,2), 24:(4,5,2.5,3,4),
    25:(6,6,2.4,3,4), 26:(2,4,5.1,1,1)
}
# Individual centres and vertical radii of the exposed eyes. Closed expressions
# keep their own painted eyelids and the wink keeps the original shut eye.
EYES={
    1:((214,251,23),(374,247,23)),3:((216,227,26),(377,223,26)),
    4:((370,244,23),),6:((214,245,23),(373,242,23)),
    7:((214,244,23),(372,241,23)),9:((209,247,23),(367,245,23)),
    10:((212,246,22),(371,242,22)),11:((213,245,17),(372,243,17)),
    12:((207,237,23),(366,232,23)),13:((207,245,23),(366,241,23)),
    14:((220,243,18),(378,256,19)),16:((215,234,23),(374,230,23)),
    18:((219,249,22),(381,246,22)),19:((214,246,20),(371,241,21)),
    22:((212,253,23),(371,249,23)),23:((208,240,23),(367,236,23))
}
Y,X=np.mgrid[4:480:8,4:640:8].astype(np.float32)
def zone(x,y,w,h):
    return np.exp(-((X-x)/w)**2-((Y-y)/h)**2)

muzzle=zone(296,294,54,29)*np.clip((322-Y)/17,0,1)
def blink_pixels(data,n,amount):
    if amount<.015 or n not in EYES:return data
    result=data.copy()
    h,w=data.shape[:2]
    for cx,cy,r in EYES[n]:
        x0,x1=round((cx-34)*w/640),round((cx+34)*w/640)
        # Flower lashes extend farther above the eye than the lower lid.
        upper=r+11 if n==3 else r
        y0,y1=round((cy-upper-12)*h/480),round((cy+r+12)*h/480)
        yy,xx=np.mgrid[y0:y1,x0:x1].astype(np.float32)
        x=(xx+.5)*640/w-cx
        y=(yy+.5)*480/h-cy
        arc=2.8-4*(x/19)**2
        center=arc*amount
        distance=y-center
        # The closing lids reveal fur, not a vertically stretched eyebrow.
        # Sample both sides of the same eye and feather into its surroundings.
        radius=np.where(distance<0,upper,r).astype(np.float32)
        height=np.maximum(np.float32(1),radius*np.float32(1-amount))
        d=np.abs(distance)
        src=distance*radius/height
        # OpenCV expects two single-channel float32 maps. A NumPy scalar
        # can promote just the vertical map to float64 on symmetric eyelids.
        eye_y=np.asarray((src+cy)*h/480-.5,dtype=np.float32)
        eye=cv2.remap(data,xx,eye_y,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
        fur=np.zeros_like(eye,dtype=np.float32)
        for direction in (-1,1):
            sx=(cx+direction*28+x*.15)*w/640-.5
            sample=cv2.remap(data,sx,yy,cv2.INTER_LINEAR)
            fur+=sample*np.clip(.5+direction*x/52,0,1)[:,:,None]
        exposed=np.clip((d-height+3)/6,0,1)[:,:,None]
        boundary=(np.clip((31-abs(x))/9,0,1)*np.clip((np.where(y<0,upper,r)+9-abs(y))/9,0,1))[:,:,None]
        original=data[y0:y1,x0:x1]
        patch=np.uint8(np.clip(original*(1-boundary)+(fur*exposed+eye*(1-exposed))*boundary,0,255))
        # A very narrow opening aliases to a white dot. Close with the original
        # lid pigment sampled from this eye's own upper rim.
        if amount>.78:
            rim=data[round((cy-r)*h/480):round((cy-3)*h/480)+1,
                     round((cx-12)*w/640):round((cx+12)*w/640)+1].reshape(-1,4)
            ink=rim[np.argmin(rim[:,:3].sum(axis=1))].astype(float)
            ink[:3]=np.minimum(ink[:3],(48,42,68))
            thickness=max(3.0,1.05*480/h)
            cover=np.clip((thickness+1.5-abs(distance))/2,0,1)*np.clip((21-abs(x))/5,0,1)
            opacity=(cover*min(1,(amount-.78)/.16))[:,:,None]
            patch=np.uint8(patch*(1-opacity)+ink*opacity)
        result[y0:y1,x0:x1]=patch
    return result

@lru_cache(maxsize=2)
def sprites(path):
    image=QImage(str(path)).convertToFormat(QImage.Format_ARGB32_Premultiplied)
    if image.isNull():return ()
    data=np.frombuffer(image.constBits(),np.uint8).reshape(image.height(),image.width(),4)
    count,labels,stats,_=cv2.connectedComponentsWithStats(np.uint8(data[:,:,3]>20))
    parts=[]
    for i in range(1,count):
        x,y,w,h,area=map(int,stats[i])
        if not 140<area<1800 or max(w,h)>60:continue
        mask=labels[y:y+h,x:x+w]==i
        part=data[y:y+h,x:x+w].copy()
        part[~mask]=0
        parts.append(QPixmap.fromImage(QImage(part.data,w,h,4*w,image.format()).copy()))
    return tuple(parts)

class ExpressionMotion:
    def __init__(self,rng):
        self.rng=rng
        self.n=None
        self.strength=self.blink=0
        self.offset=np.zeros((60,80,2),np.float32)

    def update(self,n,now,strength):
        if self.n!=n:
            self.n=n
            self.start=now
            self.next_blink=now+self.rng.uniform(.82,1.85)
            self.blink_start=-100
        self.offset.fill(0)
        self.strength=self.blink=0
        if not n or not strength:return
        age=self.age=now-self.start
        self.strength=strength*min(1,age/.32)
        sway,bob,period,roll,mouth=PROFILES[n]
        t=math.tau*age/period
        if n in EYES:
            if now>=self.next_blink:
                self.blink_start=now
                self.next_blink=now+self.rng.uniform(4.1,8.2)
            elapsed=now-self.blink_start
            if 0<=elapsed<.285:
                f=max(0,min(1,elapsed/.105,(.285-elapsed)/.13))
                self.blink=f*f*(3-2*f)
        dx=sway*math.sin(t)
        dy=-bob*math.sin(t*1.17)
        if n in (7,22,24):
            dx+=math.sin(21*age)*1.9*(.5+.5*math.sin(t))
        if n==17:
            # Follow the original music loop, whose tail already counterswings.
            dy=-bob*math.sin(t*2)
        self.offset[:,:,1]+=muzzle*mouth*math.sin(2*t+.6)
        self.offset*=np.clip((320-Y)/24,0,1)[:,:,None]
        # Clean body plates need their own tail movement. Falloff pins the root.
        if n in (2,3,4,5,8,9,10,12,13,14,15,16,17,19,20,21,22,24):
            tail=np.clip((X-448)/34,0,1)*np.clip((324-Y)/163,0,1)**1.6
            if n==9:
                self.offset[:,:,0]+=tail*18*math.sin(2*t)
            else:self.offset[:,:,0]+=tail*(-8 if n==17 else 4)*math.sin(t)
        self.offset*=self.strength
        return self.strength*np.array([[dx,dx*.20,2*math.sin(t),-2*math.sin(t+.5),-dy*.22],
            [dy,dy*.13,2*math.cos(t),-2*math.cos(t),roll*math.sin(t+.42)]],np.float32)

    def particles(self,pix,path,cycle=None):
        if self.n not in (3,20) or self.strength<=0:return pix
        parts=sprites(path)
        if not parts:return pix
        result=pix.copy()
        p=QPainter(result)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.scale(pix.width()/640,pix.height()/480)
        for i in range(7 if self.n==3 else 10):
            speed=(.17 if self.n==3 else .26)+.019*(i%4)
            if cycle:speed=max(1,round(speed*cycle))/cycle
            u=(self.age*speed+i*.381966)%1
            phase=i*2.4+u*math.tau
            side=1 if i%2 else -1
            x=320+side*(223+i*13%51+22*math.sin(phase))
            y=16+438*u
            if i%4==0:
                x=320+side*(90+160*u+30*math.sin(phase))
                y=4+360*u
            p.save()
            p.setOpacity(min(1,u*6,(1-u)*5)*self.strength)
            p.translate(x,y)
            p.rotate(side*(u*265+24*math.sin(phase*2)))
            scale=.42+.12*(i%3)
            p.scale(scale*(.25+.75*abs(math.cos(phase))),scale)
            part=parts[i%len(parts)]
            p.drawPixmap(QPointF(-part.width()/2,-part.height()/2),part)
            p.restore()
        p.end()
        return result
