"""Render the live pet's body and independent overlays as transparent sharing GIFs."""
import os,sys,math,json
from pathlib import Path
os.environ['QT_QPA_PLATFORM']='offscreen'
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import cv2
import numpy as np
from PIL import Image
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage,QImageReader,QPixmap
from PySide6.QtCore import QSize
from live_rig import JellyRig
from layered_fx import Overlay,LAYERED,ease
from pose_change import PoseChange
from expression_motion import PROFILES

assets=root/'assets'
out=root/'artifacts'/'gif17'
size=QSize(640,480)
cv2.setNumThreads(2)

def frames(path):
    r=QImageReader(str(path))
    result=[]
    for _ in range(r.imageCount()):
        pic=QPixmap.fromImage(r.read())
        assert pic.size()==size,path
        result.append(pic)
    return result

def rgba(pic):
    im=pic.toImage().convertToFormat(QImage.Format_RGBA8888)
    return np.frombuffer(im.constBits(),np.uint8).reshape(480,640,4).copy()

def encode(images,path,min_frames=16):
    # Derive one palette from the visible artwork for temporally stable colour.
    samples=np.concatenate([a[::5,::5].reshape(-1,4) for a in images[::3]])
    samples=samples[samples[:,3]>150,:3]
    palette=Image.fromarray(samples[:,None,:]).quantize(255,dither=Image.Dither.NONE)
    colors=palette.getpalette()[:765]
    palette.putpalette(colors+colors[:3])
    seq=[]
    for a in images:
        im=Image.fromarray(a[:,:,:3]).quantize(palette=palette,dither=Image.Dither.NONE)
        data=np.asarray(im).copy()
        data[data==255]=0
        data[a[:,:,3]<86]=255
        im=Image.fromarray(data)
        im.putpalette(colors+colors[:3])
        seq.append(im)
    seq[0].save(path,save_all=True,append_images=seq[1:],loop=0,disposal=2,
                duration=60,transparency=255,background=255,optimize=False)
    with Image.open(path) as im:
        assert im.size==(640,480) and im.info['loop']==0 and im.n_frames>=min_frames
        duration=0
        for k in range(im.n_frames):
            im.seek(k)
            duration+=im.info['duration']
            assert im.convert('RGBA').getpixel((0,0))[3]==0
        assert duration==60*len(images),(path,duration)

def render(n,action):
    rig=JellyRig(0)
    rig.rng.seed(107+n)
    rig.next_ear=100
    fx=Overlay(assets)
    if n in LAYERED:
        fx.select(n,0,0)
        source=[fx.body(size)]
    else:
        source=frames(assets/'loops'/f'{n:02}.webp' if n else assets/'idles'/'calm.webp')
    calm=QPixmap(str(assets/'idles'/'calm.png'))
    if action:
        enter=PoseChange(calm,source[0],n)
    if not n:blink=frames(assets/'idles'/'calm_blink.webp')
    # Use whole puff / sleep / dot cycles, with no neutral interlude for states.
    seconds={0:5.76,2:3.30,3:5.76,5:5.76,8:5.76,9:4.8,10:3.45,
             13:4.48,14:5.76,15:4.14,16:3.45,20:5.76,22:3.45,24:3.22}.get(n,4.48)
    count=83 if action else round(seconds/.06)
    phase=PROFILES[n][2] if n else 2.88
    cycles=max(1,round(seconds/phase))
    rig.loop_motion(n,0,1)
    rig.expression.next_blink=1.42
    result=[]
    for k in range(count):
        u=k/count
        t=k*.06
        if action and k<10:
            pic=enter.render(k/10)
        elif action and k>=72:
            if k==72:
                leave=PoseChange(body,calm,0,previous=n)
                fx.select(None,t-.60,0)
            pic=fx.composite(leave.render((k-72)/10),t-.60,1)
        else:
            clock=(k-10)*.06 if action else phase*cycles*u
            idx=round(clock/.08) if action else round(2*u*len(source))
            base=source[idx%len(source)]
            if not n and 41<=k<50:base=blink[(k-41)*len(blink)//9]
            rig.step(clock,(0,0),False,(0,0),None,False,1)
            rig.loop_motion(n,clock,1)
            if not action:
                smooth=ease(min(u,1-u)*10)
                if rig.pose is not None:rig.pose*=smooth
                rig.expression.offset*=smooth
            body=rig.render(base)
            when=t-.60 if action else seconds*(1+u)
            # Keep translucent ink above GIF's binary alpha threshold. Flashing
            # stars would otherwise break into isolated pixels near minimum glow.
            pic=fx.composite(body,when,1,anchor=rig.anchor,looped=True)
            if n in (3,20):
                rig.expression.age=u*seconds
                pic=rig.expression.particles(pic,assets/'loops'/f'{n:02}.webp',cycle=seconds)
        result.append(rgba(pic))
    return result

if __name__=='__main__':
    app=QApplication([])
    out.mkdir(exist_ok=True,parents=True)
    items=json.loads((assets/'manifest.json').read_text('utf8'))
    for item in [dict(id=0,name='常态',kind='state')]+items:
        n=item['id']
        if len(sys.argv)>1 and str(n) not in sys.argv[1:]:continue
        path=out/f"{n:02}_{item['name']}.gif"
        encode(render(n,item['kind']=='action'),path)
        print(n,path.stat().st_size,flush=True)
