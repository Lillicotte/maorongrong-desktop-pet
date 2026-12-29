"""Pose-to-pose animation from the current sticker, without a neutral cutaway."""
import math
from functools import lru_cache
import cv2
import numpy as np
from PySide6.QtGui import QImage, QImageReader, QPixmap
from PySide6.QtCore import Qt

# Head dip, lateral lean, rebound, eyelid closure, mouth opening delay.
# Signed lean mirrors the gesture. Sleep has almost no overshoot.
POSES = {
    0:(10,0,.40,.50,.36), 1:(10,0,.15,.15,.28),
    2:(12,-13,.48,.68,.42), 3:(13,8,.55,.25,.35),
    4:(12,-10,.65,.90,.38), 5:(19,-9,.06,.78,.52),
    6:(15,0,.67,.24,.46), 7:(22,0,.75,.65,.34),
    8:(11,-6,.05,.10,.54), 9:(19,4,.74,.40,.30),
    10:(15,-5,.10,.36,.46), 11:(8,12,.25,.49,.52),
    12:(16,10,.72,.50,.32), 13:(8,0,.08,.27,.51),
    14:(9,17,.23,.33,.54), 15:(22,-4,.35,.68,.39),
    16:(10,-8,.30,.30,.47), 17:(11,16,.50,.61,.42),
    18:(21,0,.95,.35,.25), 19:(23,-7,.22,.53,.36),
    20:(18,11,.82,.78,.31), 21:(14,-7,.63,.71,.39),
    22:(16,6,.22,.46,.40), 23:(9,-6,.46,.38,.42),
    24:(18,-3,.24,.74,.39), 25:(18,3,.72,.80,.36),
    26:(16,0,.10,.68,.51)
}
# These clips already contain independently animated accents after frame 7.
ACCENTS = {2,4,5,8,12,18,20,21,24}
FMT=QImage.Format_ARGB32_Premultiplied
Y,X=np.mgrid[2:480:4,2:640:4].astype('float32')
def ease(t):
    t=np.clip(t,0,1)
    return t*t*(3-2*t)

head=ease((323-Y)/153)*ease((488-X)/60)*ease((X-84)/70)*ease((Y-28)/60)
eyes=np.exp(-((X-213)/43)**2-((Y-243)/33)**2)+np.exp(-((X-373)/43)**2-((Y-243)/33)**2)
mouth=np.exp(-((X-294)/63)**4-((Y-284)/38)**2)
edge=ease((Y-320)/42)
eye_area=ease((55-np.minimum(abs(X-213),abs(X-373)))/19)*ease((54-abs(Y-248))/20)
lip_area=ease((78-abs(X-298))/20)*ease((Y-252)/14)*ease((348-Y)/15)*(1-eye_area*ease((276-Y)/16))
# Centres of the actual linework in the two tilted sleeping poses.
def landmarks(n):
    anchors={5:((219,262),(377,250),(301,285)),
             8:((218,266),(381,255),(302,289)),
             6:((214,245),(373,242),(298,277)),
             25:((212,246),(370,244),(297,271)),
             26:((214,282),(374,282),(297,304))}
    left,right,lip=anchors.get(n,((214,244),(373,242),(297,278)))
    return np.array(left),np.array(right),np.array(lip)


@lru_cache(maxsize=32)
def still(path,index):
    reader=QImageReader(str(path))
    for _ in range(index+1):
        frame=reader.read()
        if frame.isNull():raise ValueError(str(path))
    return QPixmap.fromImage(frame)

def pixels(pix):
    image=pix.toImage().convertToFormat(FMT)
    return np.frombuffer(image.constBits(),np.uint8).reshape(image.height(),image.width(),4).copy()

def motion(a,b):
    def grey(data):
        return cv2.cvtColor(cv2.resize(data,(160,120),interpolation=cv2.INTER_AREA),cv2.COLOR_BGRA2GRAY)
    flow=cv2.calcOpticalFlowFarneback(grey(a),grey(b),None,.5,3,17,3,5,1.2,0)
    # Suppress unreliable large matches from sparks, text and detached effects.
    return cv2.GaussianBlur(np.clip(flow*4,-22,22),(0,0),1.6)

class PoseChange:
    def __init__(self,source,target,n,*,previous=0):
        self.size=source.size()
        self.source=source
        self.target=target.scaled(self.size,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
        self.a=pixels(self.source)
        self.b=pixels(self.target)
        self.forward=motion(self.a,self.b)
        self.reverse=motion(self.b,self.a)
        self.dip,self.lean,self.bounce,self.blink,self.delay=POSES[n]
        if previous in (5,8) or n in (5,8):
            # Optical flow alone cannot match a closed lid to a bright open eye.
            delta=np.zeros_like(self.forward)
            for old,new,zone in zip(landmarks(previous),landmarks(n),
                    (eye_area*(X<294),eye_area*(X>=294),lip_area)):
                delta+=zone[:,:,None]*(new-old)
            cover=np.maximum(eye_area,lip_area)[:,:,None]
            self.forward=self.forward*(1-cover)+delta
            self.reverse=self.reverse*(1-cover)-delta
        self.old_marks=landmarks(previous)
        self.new_marks=landmarks(n)
        if previous in (5,8) and n not in (5,8):self.dip,self.lean,self.bounce,self.delay=17,7,.63,.51

        if n==4:self.blink=self.blink*ease((300-X)/40)
        self.scale=np.array([self.size.width()/640,self.size.height()/480],np.float32)
        self.coords=np.indices(self.a.shape[:2],dtype=np.float32)[::-1].transpose(1,2,0).copy()

    def render(self,t):
        if t<=0:return self.source
        if t>=1:return self.target
        u=float(ease(t))
        anticipation=math.sin(math.pi*min(t/.48,1))**2
        lift=math.sin(math.pi*max(0,(t-.38)/.62))**2
        squash=self.dip*(anticipation-self.bounce*lift)
        lean=self.lean*math.sin(math.pi*t)**2
        # Local inverse maps close the eyelids, then animate the mouth.
        dx=head*(lean+(X-294)*squash*.0024)
        dy=head*(squash+(X-294)*lean*.0014)
        left,right,lip=[a+(b-a)*u for a,b in zip(self.old_marks,self.new_marks)]
        lid=np.where(X<294,left[1],right[1])
        dy-=eyes*(Y-lid-dy)*self.blink*math.sin(math.pi*float(ease((t-.06)/.65)))**2*1.4
        dy-=mouth*(Y-lip[1]-dy)*.96*math.sin(math.pi*float(ease((t-self.delay+.27)/.63)))**2
        offset=np.stack((dx,dy),axis=2)
        def sample(data,flow,k):
            displacement=cv2.resize((offset+k*flow)*self.scale,
                                    (self.size.width(),self.size.height()),interpolation=cv2.INTER_CUBIC)
            return cv2.remap(data,self.coords-displacement,None,cv2.INTER_LINEAR)
        first=sample(self.a,self.forward,u)
        second=sample(self.b,self.reverse,1-u)
        # Keep opaque fur opaque. Eyes commit before the muzzle, contours settle last.
        timing=.24+.16*edge-.055*eyes+(self.delay-.17)*mouth
        amount=ease((t-timing)/.49)
        amount+=eye_area*(ease((t-.29)/.13)-amount)
        amount+=lip_area*(ease((t-self.delay)/.14)-amount)
        alpha=cv2.resize(amount,(self.size.width(),self.size.height()))
        alpha=np.repeat(alpha[:,:,None],4,axis=2)
        result=cv2.add(first,cv2.multiply(cv2.subtract(second,first,dtype=cv2.CV_32F),alpha),dtype=cv2.CV_8U)
        return QPixmap.fromImage(QImage(result.data,result.shape[1],result.shape[0],result.strides[0],FMT).copy())
