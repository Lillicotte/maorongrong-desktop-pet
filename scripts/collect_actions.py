"""Export current transparent GIFs, including interactive poses and transitions."""
import shutil
from export_live_gifs import (root,assets,render,encode,rgba,size,Overlay,LAYERED,
    QApplication,QPixmap,JellyRig,PoseChange,math,json,Path)
from PySide6.QtGui import QPainter,QImage
from PySide6.QtCore import Qt

def movement(mode):
    base=QPixmap(str(assets/'idles/calm.png'))
    rig=JellyRig(0)
    rig.next_ear=100
    rig.traction.grab(235,185)
    last=(0,0)
    pics=[]
    def ease(t):
        u=min(1,max(t,0))
        return u*u*(3-2*u)
    for i in range(78):
        t=.06*i
        held=False
        heading=None
        x=y=0
        if mode in ('爬行','快速回家'):
            quick=mode=='快速回家'
            travel=.88 if quick else 1.66
            second=2.23
            offset=ease((t-.2)/travel)-ease((t-second)/travel)
            x=offset*(103 if quick else 69)
            y=offset*(43 if quick else 0)
            if .2<t<.2+travel:heading=math.atan2(y,x)
            if second<t<second+travel:heading=math.atan2(y,x)+math.pi
        elif mode=='拖动回弹':
            x=142*(ease((t-.36)/.39)-ease((t-2.14)/.49))
            y=-60*ease((t-.25)/.43)+103*ease((t-1)/.49)-43*ease((t-2.1)/.46)
            held=.18<t<2.65
            if held:rig.traction.pull(x-last[0],y-last[1])
            last=x,y
        else:
            held=.3<t<.85 or 2<t<2.56
            if i in (6,34):rig.touch(int(i>10))
        rig.traction.step(.06,1,held,heading,mode=='快速回家')
        rig.step(t,(0,0),mode=='按压回弹' and held,(0,0),None,True,.9)
        frame=QPixmap(size)
        frame.fill(Qt.transparent)
        p=QPainter(frame)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.translate(320,240)
        if mode!='按压回弹':
            p.scale(.84,.84)
            p.translate(x-(70 if mode=='拖动回弹' else 49),y-(22 if mode=='快速回家' else 0))
        p.drawPixmap(-320,-240,rig.render(base))
        p.end()
        pics.append(rgba(frame))
    return pics

def body(n):
    if not n:return QPixmap(str(assets/'idles/calm.png'))
    if n not in LAYERED:return QPixmap(str(assets/'loops'/f'{n:02}.webp'))
    fx=Overlay(assets)
    fx.select(n,0,0)
    return fx.body(size)

def transition(old,new):
    source,target=body(old),body(new)
    change=PoseChange(source,target,new,previous=old)
    fx=Overlay(assets)
    if old in LAYERED:fx.select(old,-.86,0)
    fx.select(new if new in LAYERED else None,0,.59)
    pics=[]
    for i in range(21):
        t=.06*i
        frame=change.render(min(1,t/(.91 if old and new else .64)))
        pics.append(rgba(fx.composite(frame,t,1)))
    return pics

if __name__=='__main__':
    app=QApplication([])
    dest=root/'artifacts'/'actions20'
    dest.mkdir(exist_ok=True)
    def write(folder,name,fn):
        path=dest/folder/(name+'.gif')
        path.parent.mkdir(exist_ok=True)
        if not path.exists():
            tmp=path.with_suffix('.tmp.gif')
            encode(fn(),tmp,min_frames=9 if folder=="表情过渡" else 16)
            tmp.replace(path)
    for f in (assets/'gif').glob('*.gif'):shutil.copy2(f,dest/f.name)
    folder=dest/'常态与退出'
    folder.mkdir(exist_ok=True)
    for key,name in [('calm','平静'),('calm_blink','平静眨眼'),('curious','好奇'),('curious_blink','好奇眨眼'),('rest','闭眼'),('smile','微笑')]:
        shutil.copy2(assets/'idles'/(key+'.gif'),folder/(name+'.gif'))
    shutil.copy2(assets/'exits/melt.gif',folder/'退出融化.gif')
    for mode in ['爬行','快速回家','拖动回弹','按压回弹']:
        write('移动与互动',mode,lambda:movement(mode))
    print('Movement done',flush=True)
    items=json.loads((assets/'manifest.json').read_text('utf8'))
    for item in items:
        n=item['id']
        name=f"{n:02}_{item['name']}"
        if item['kind']=='action':
            write('短动作持续循环',name,lambda:render(n,False))
        write('表情过渡',name+'_进入',lambda:transition(0,n))
        write('表情过渡',name+'_恢复',lambda:transition(n,0))
        print(n,flush=True)
    write('表情过渡','05_酣睡转酣睡2',lambda:transition(5,8))
