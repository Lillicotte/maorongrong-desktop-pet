"""Render real source frames through all expression controls with no live settings."""
import os,sys
from pathlib import Path
os.environ['QT_QPA_PLATFORM']='offscreen'
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QPixmap,QPainter,QColor
from live_rig import JellyRig
from expression_motion import PROFILES,EYES,sprites
from pose_change import pixels
import numpy as np

app=QApplication([])
assert set(PROFILES)==set(range(1,27))
assert len(EYES)==16
def render(rig,source,path,n,t,strength=1):
    rig.step(t,(0,0),False,(0,0),None,False,0)
    rig.loop_motion(n,t,strength)
    return rig.expression.particles(rig.render(source),path)

out=QPixmap(5*256,6*192)
out.fill(QColor('#efeae4'))
p=QPainter(out)
try:
    for n in PROFILES:
        path=root/'assets'/'loops'/f'{n:02}.webp'
        original=QPixmap(str(path))
        if n in (3,20):assert len(sprites(path))>=5
        for size in (120,301,600):
            f=original.scaledToWidth(size)
            rig=JellyRig(0)
            render(rig,f,path,n,0)
            rig.expression.next_blink=1
            render(rig,f,path,n,1)
            closed=render(rig,f,path,n,1.13)
            assert (rig.expression.blink==1)==(n in EYES)
            opened=render(rig,f,path,n,1.6)
            assert rig.expression.blink==0
            a,b=pixels(closed),pixels(opened)
            assert np.any(a!=b),n
            assert np.all(a[:,:,:3]<=a[:,:,3:])
            if n in (7,18):
                col=round(.78*size)
                assert np.array_equal(a[:,col:],pixels(f)[:,col:]),n
            if n not in (2,3,19,20,21,24):
                assert np.array_equal(a[round(.74*f.height()):],pixels(f)[round(.74*f.height()):]),n
            assert render(rig,f,path,n,2,0) is f
            if size==600:p.drawPixmap((n-1)%5*256,(n-1)//5*192,256,192,closed)
finally:
    p.end()
out.save(str(root/'artifacts'/'expression-check.png'))
print('PASS 26 motions at 120, 301, 600 px, 16 blink profiles, fixed tails, opacity, particles, off switch')
