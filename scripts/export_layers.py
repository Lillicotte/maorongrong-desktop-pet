"""Generate individually aligned transparent layers for the desktop renderer."""
import os,sys,json
from pathlib import Path
os.environ['QT_QPA_PLATFORM']='offscreen'
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QPixmap,QPainter
from PySide6.QtCore import Qt
from layered_fx import make_assets,LAYERED,staff

def save(pic,file):
    if not pic.save(str(file)):raise OSError(file)

def export(ids=LAYERED):
    assets=root/'assets'
    for n in sorted(ids):
        folder=assets/'layers'/f'{n:02}'
        folder.mkdir(exist_ok=True,parents=True)
        body,parts=make_assets(assets,n)
        save(body,folder/'body.png')
        index=[]
        for i,(pic,x,y) in enumerate(parts):
            back=n in (9,18) or (n==20 and i>=8)
            name=('back' if back else 'front')+f'-{i+1:02}.png'
            left,top=round(x-pic.width()/2),round(y-pic.height()/2)
            layer=QPixmap(640,480)
            layer.fill(Qt.transparent)
            p=QPainter(layer)
            p.drawPixmap(left,top,pic)
            p.end()
            save(layer,folder/name)
            index.append(dict(file=name,center=[x,y],rect=[left,top,pic.width(),pic.height()]))
        if n==17:
            layer=QPixmap(640,480)
            layer.fill(Qt.transparent)
            p=QPainter(layer)
            staff(p,0,1)
            p.end()
            save(layer,folder/'staff.png')
        (folder/'layers.json').write_text(json.dumps(index,indent=2),'utf8')
if __name__=='__main__':
    app=QApplication([])
    export(set(map(int,sys.argv[1:])) if sys.argv[1:] else LAYERED)
