"""Regression for eye whites expanding to rectangular patches during a partial blink."""
from collect_actions import body
from export_live_gifs import QApplication,assets,QImageReader
from expression_motion import EYES,blink_pixels
from pose_change import pixels
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
import cv2,numpy as np
from unittest.mock import patch
app=QApplication([])
remap=cv2.remap
def checked(data,x,y,*args,**kw):
    assert x.dtype==y.dtype==np.float32
    assert x.shape==y.shape
    return remap(data,x,y,*args,**kw)

def check():
    count=0
    for n,eyes in EYES.items():
        source=body(n)
        for w in (120,180,240,301,600,640):
            data=pixels(source.scaledToWidth(w,Qt.SmoothTransformation))
            h=data.shape[0]
            for amount in (.04,.2,.36,.53,.71,.84,.92,1,.81,.6,.25):
                result=blink_pixels(data,n,amount)
                for cx,cy,r in eyes:
                    region=np.s_[round((cy-r)*h/480):round((cy+r)*h/480),
                                 round((cx-31)*w/640):round((cx+31)*w/640),:3]
                    bright=np.mean(result[region],axis=2)>191
                    initial=np.mean(data[region],axis=2)>191
                    widest=int(bright.sum(axis=1).max())
                    assert widest<=int(initial.sum(axis=1).max())+max(1,round(w/180)),(n,w,amount,widest)
                    if amount==1:assert not bright.any(),(n,w,cx)
                count+=1
    print('PASS',len(EYES),'profiles,',count,'frames')
with patch.object(cv2,'remap',checked):check()
for name in ['calm_blink','curious_blink']:
    r=QImageReader(str(assets/'idles'/(name+'.webp')))
    widths=[]
    for k in range(r.imageCount()):
        im=r.read().convertToFormat(QImage.Format_RGBA8888)
        a=np.frombuffer(im.constBits(),np.uint8).reshape(480,640,4)
        widths.append(int((a[208:279,175:246,:3].mean(2)>195).sum(1).max()))
    assert max(widths)<=widths[0]+2 and min(widths)==0,(name,widths)
    print('PASS',name,widths)
