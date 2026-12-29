"""Soft-body transport in the sticker's 640 by 480 reference coordinates."""
import math
import numpy as np

Y,X=np.mgrid[4:480:8,4:640:8].astype(np.float32)
# Keep the silhouette inside the transparent padding, even during fast reversals.
EDGE=np.minimum(1,np.minimum.reduce([X,640-X,Y,480-Y])/86)[...,None]
BASE=np.clip((Y-205)/176,0,1)
BASE=BASE*BASE*(3-2*BASE)
FOOT=np.exp(-((Y-367)/54)**2)
SIDE=np.tanh((X-294)/140)

class Traction:
    def __init__(self):
        self.offset=np.zeros((*X.shape,2),np.float32)
        self.velocity=np.zeros_like(self.offset)
        self.active=False
        self.phase=0.
        self.grip=None
        self.slip=np.zeros(2)
        self.pending=np.zeros(2)
        self.held=False

    def grab(self,x,y):
        self.slip.fill(0)
        self.grip=1-np.exp(-((X-x)**2+(Y-y)**2)/13500)
        self.pending.fill(0)
        self.held=False

    def pull(self,dx,dy):
        self.pending+=(dx,dy)
        self.held=True

    def step(self,dt,strength,held,heading,fast=False):
        dt=min(.1,max(.001,dt))
        if not strength:
            self.slip.fill(0)
            self.offset.fill(0)
            self.velocity.fill(0)
            self.pending.fill(0)
            self.active=False
            self.held=False
            return
        target=0.
        if self.grip is not None and self.held:
            # Accumulate mouse events between paints, including very short flicks.
            # A bounded contact spring retains recent travel across mouse events.
            # The rim slips gradually when held still, then rebounds on release.
            decay=math.exp(-dt/.125)
            self.slip*=decay
            self.slip+=self.pending*(.125*(1-decay)/dt)
            length=math.hypot(*self.slip)
            if length>110:
                self.slip*=110/length
                length=110
            u,v=self.slip/max(1,length)
            load=math.tanh(length/64)
            # Pin the grab point. Extend the crown along the pull, narrow the
            # middle and let the contact patch widen behind the moving body.
            axial=(11-60*BASE-6*FOOT)*load
            cross=(-(X-294)*v+(Y-221)*u)
            pinch=-.043*cross*(1-BASE)*load
            flare=SIDE*FOOT*(9+5*abs(v))*load
            target=np.stack((axial*u-pinch*v+flare,
                             axial*v+pinch*u+3*BASE),axis=-1)
            target*=self.grip[...,None]
            self.pending.fill(0)
            self.held=held
        elif heading is not None:
            # A contraction travels from the leading edge to the trailing edge.
            self.phase=(self.phase+dt*(10.8 if fast else 7.4))%math.tau
            u,v=math.cos(heading),math.sin(heading)
            along=((X-296)*u+(Y-264)*v)/182
            across=(-(X-296)*v+(Y-264)*u)/182
            wave=np.sin(self.phase+along*1.62)
            reach=(8*wave+along*6-5*BASE)*(1.55 if fast else 1)
            squeeze=-across*(3+5*math.cos(self.phase))
            reach*=.32+.68*BASE
            squeeze*=.30+.70*BASE
            target=np.stack((reach*u-squeeze*v,reach*v+squeeze*u),axis=-1)
        elif not self.active:
            return
        target=target*EDGE*strength
        # Underdamped release, with substeps for slow displays.
        steps=math.ceil(dt*120)
        h=dt/steps
        for _ in range(steps):
            self.velocity+=((target-self.offset)*460-self.velocity*21)*h
            self.offset+=self.velocity*h
        self.active=bool(np.max(abs(self.offset))>.035 or np.max(abs(self.velocity))>.5)
        if not self.active:
            self.offset.fill(0)
            self.velocity.fill(0)
