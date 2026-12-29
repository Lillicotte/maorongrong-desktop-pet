"""Interactive 2D deformation of original, premultiplied Qt frames."""
import math
import random
from traction import Traction
from expression_motion import ExpressionMotion, blink_pixels
import cv2
import numpy as np
from PySide6.QtGui import QImage, QPixmap


def smooth(x):
    t = np.clip(x, 0, 1)
    return t*t*(3-2*t)


# Coordinates in the original 640 x 480 sticker canvas. Every control
# decays continuously before reaching the puddle, tail or outer canvas.
y, x = np.mgrid[4:480:8, 4:640:8].astype(np.float32)
head = smooth((322-y)/162)*smooth((489-x)/62)*smooth((x-94)/65)*smooth((y-36)/56)
face = np.exp(-((x-294)/158)**4-((y-246)/72)**4)*smooth((322-y)/35)*smooth((482-x)/52)
ears = [np.exp(-((x-c)/46)**2-((y-117)/50)**2)*head for c in (172,419)]
cheek = (x-294)/145*head
weights = np.stack([head,face,ears[0],ears[1],cheek])
del x,y,head,face,ears,cheek


class JellyRig:
    def __init__(self, now):
        self.rng = random.Random()
        self.expression = ExpressionMotion(self.rng)
        self.next_ear = now+self.rng.uniform(2,6)
        self.ear_start = -100
        self.side = 0
        self.last = now
        self.pos = np.zeros(5)
        self.velocity = np.zeros(5)
        self.grid = None
        self.pose = None
        self.traction = Traction()
        self.phase = 0

    def touch(self, side):
        self.side = int(side)
        self.ear_start = self.last
        self.velocity[2] += 6.5

    def step(self, now, cursor, press, drag, heading, awake, strength):
        dt = max(0, min(.10, now-self.last))
        self.last = now
        if strength <= 0:
            self.pos.fill(0)
            self.velocity.fill(0)
            self.pose = None
            return
        if awake and now >= self.next_ear:
            self.side = self.rng.randrange(2)
            self.ear_start = now
            self.next_ear = now+self.rng.uniform(4,10)
        # Damped second-order response, independent of render rate.
        target = np.array([*cursor, float(press), *drag])
        steps = max(1, math.ceil(dt*120))
        for _ in range(steps):
            self.velocity += ((target-self.pos)*256-self.velocity*19)*(dt/steps)
            self.pos += self.velocity*(dt/steps)
        u,v,s,dx,dy = np.clip(self.pos,-1,1)
        a = now-self.ear_start
        flick = math.sin(a*22)*math.exp(-5*a) if awake and 0 <= a < .75 else 0
        left,right = (flick,0) if not self.side else (0,flick)
        wx=wy=0
        if heading is not None:
            self.phase += dt*9
            wx = math.cos(heading)*math.sin(self.phase)
            wy = math.sin(heading)*math.sin(self.phase)
        breath = math.sin(now*2.03)*2.6 if awake else 0
        self.pose = np.array([
            [7*u-13*dx+5*wx, 6*u, -13*left, 13*right, 5*s+breath*.23],
            [5*v+18*s-11*dy+5*wy-breath, 4*v, 11*left, 11*right, 4*u+3*wx]
        ],dtype=np.float32)*strength
        if np.max(np.abs(self.pose)) < .03:
            self.pose = None

    def loop_motion(self,n,now,strength):
        delta=self.expression.update(n,now,strength)
        if delta is not None:
            self.pose=delta if self.pose is None else self.pose+delta

    def anchor(self,x,y):
        if (self.pose is None and not self.traction.active) or not hasattr(self,'field'):return 0.,0.
        u,v=x,y
        for _ in range(2):
            ix,iy=u/8-.5,v/8-.5
            i,j=int(ix),int(iy)
            a,b=ix-i,iy-j
            row=(1-b)*self.field[j,i:i+2]+b*self.field[j+1,i:i+2]
            dx,dy=(1-a)*row[0]+a*row[1]
            u,v=x+float(dx),y+float(dy)
        return u-x,v-y

    def render(self, pix, transport_only=False):
        posing = self.pose is not None and not transport_only
        if (not posing and not self.traction.active) or pix.isNull():
            return pix
        w,h = pix.width(),pix.height()
        if self.grid is None or self.grid.shape[:2] != (h,w):
            self.grid = np.indices((h,w),dtype=np.float32)[::-1].transpose(1,2,0).copy()
        offsets = self.traction.offset.copy()
        if posing:
            offsets += (self.pose @ weights.reshape(5,-1)).T.reshape(60,80,2)
            offsets += self.expression.offset
        self.field=offsets.copy()
        offsets *= np.array([w/640,h/480],dtype=np.float32)
        coords = self.grid-cv2.resize(offsets,(w,h),interpolation=cv2.INTER_CUBIC)
        fmt = QImage.Format_ARGB32_Premultiplied
        image = pix.toImage().convertToFormat(fmt)
        rgba = np.frombuffer(image.constBits(),np.uint8).reshape(h,w,4)
        if posing:rgba=blink_pixels(rgba,self.expression.n,self.expression.blink)
        out = cv2.remap(rgba,coords,None,cv2.INTER_LINEAR)
        return QPixmap.fromImage(QImage(out.data,w,h,w*4,fmt).copy())
