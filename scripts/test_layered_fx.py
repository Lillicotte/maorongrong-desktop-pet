"""Run the actual desktop compositor and check layer isolation."""
import os,sys,tempfile,time
from pathlib import Path
from unittest.mock import patch
os.environ['QT_QPA_PLATFORM']='offscreen'
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QPixmap,QPainter
from PySide6.QtCore import QSettings,QSize,Qt
from PySide6.QtTest import QTest
from app import Pet,ASSETS
from layered_fx import Overlay,LAYERED,assets,staff
from pose_change import pixels
import numpy as np
app=QApplication([])
app.setQuitOnLastWindowClosed(False)
for n in sorted(LAYERED):
    body,sprites=assets(ASSETS,n)
    assert not body.isNull() and all(not s[0].isNull() for s in sprites)
    if n in (17,21):assert len(sprites)=={17:6,21:3}[n]
    fx=Overlay(ASSETS)
    fx.select(n,0,.56)
    for w in (120,301,600):
        clear=QPixmap(w,int(w*.75));clear.fill(Qt.transparent)
        assert not np.any(pixels(fx.composite(clear,.45,1)))
        still=pixels(fx.composite(clear,1.6,1))
        assert still[:,:,3].max()>0,n
        assert np.array_equal(still,pixels(fx.composite(clear,1.6,1,.035,48))),n
        assert not np.array_equal(still,pixels(fx.composite(clear,2.4,1))),n
        if n==17:
            # Verify the rear staff before the noteheads occlude it.
            back=clear.copy()
            painter=QPainter(back)
            painter.scale(w/640,back.height()/480)
            staff(painter,3.2,1)
            painter.end()
            cyan=pixels(back)[:,:,3]>65
            for x in (.21,.42,.65,.74):
                rows=cyan[:,int(w*x)]
                if w==600:assert np.count_nonzero(rows[1:] & ~rows[:-1])==5
    if n in (9,19,24):
        assert len(sprites)==(1 if n==9 else 2)
        clear=QPixmap(640,480)
        clear.fill(Qt.transparent)
        base=pixels(fx.composite(clear,1.6,1))
        moved=pixels(fx.composite(clear,1.6,1,anchor=lambda x,y:(8,-4)))
        if n==9:
            assert np.array_equal(base,moved)
        else:
            assert not np.array_equal(base[:300],moved[:300])
            assert np.array_equal(base[420:],moved[420:])
            # No open holes on either cheek or across the restored belly.
            assert pixels(body)[265:365,180:396,3].min()==255
    if n in (9,18):
        import cv2
        # A disconnected lobe during the warp would open up a visible seam.
        for k in range(72):
            alpha=pixels(fx.composite(clear,1+k*.04,1))[:,:,3]
            count,_=cv2.connectedComponents(np.uint8(alpha>70))
            assert count==2,(n,k,count)
    if n in (2,15):
        clear=QPixmap(640,480)
        clear.fill(Qt.transparent)
        period=1.65 if n==2 else 1.38
        for u,visible in ((.45,True),(.93,False),(1.45,True)):
            alpha=pixels(fx.composite(clear,.56+period*u,1))[:,:,3]
            if n==2:alpha=alpha[330:]
            assert bool(alpha.max())==visible,(n,u)
    fx.select(None,3,0)
    assert not np.any(pixels(fx.composite(clear,3.3,1)))
print(f'PASS {len(LAYERED)} independent overlays, identical pixels during walk, delayed entrance and clean removal')
with tempfile.TemporaryDirectory() as tmp:
    settings=QSettings(str(Path(tmp)/'isolated.ini'),QSettings.IniFormat)
    with patch('app.QSettings',return_value=settings):pet=Pet()
    pet.audio_timer.stop()
    pet.show()
    pet.select_expression(21)
    QTest.qWait(1500)
    assert pet.fx.n==21 and not pet.transitioning
    pet.select_expression(17)
    QTest.qWait(1500)
    assert pet.fx.n==17 and not pet.transitioning
    pet.audio_active=True
    pet.select_expression(0)
    QTest.qWait(950)
    assert pet.fx.n==17 and pet.current_id==0
    with patch.object(pet.audio_monitor,'poll',return_value=False):pet.update_audio()
    QTest.qWait(650)
    assert pet.fx.n is None and pet.fx.outgoing is None
    pet.tray.hide()
    pet.hide()
print('PASS heart -> manual music -> automatic music -> idle')
