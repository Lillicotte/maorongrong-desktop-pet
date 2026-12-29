"""Offscreen runtime rig regression. Never write the user's registry."""
import os,sys,time,tempfile
from pathlib import Path
from unittest.mock import patch
os.environ['QT_QPA_PLATFORM']='offscreen'
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import numpy as np
from PySide6.QtCore import QSettings,QPoint,Qt
from PySide6.QtTest import QTest
from PySide6.QtGui import QPixmap,QImage
from PySide6.QtWidgets import QApplication
from app import Pet,ASSETS
from live_rig import JellyRig

def pixels(p):
    image=p.toImage().convertToFormat(QImage.Format_ARGB32_Premultiplied)
    return np.frombuffer(image.constBits(),np.uint8).reshape(image.height(),image.width(),4).copy()

app=QApplication([])
rig=JellyRig(0)
rig.touch(1)
source=QPixmap(str(ASSETS/'idles'/'calm.png'))
base=pixels(source)
for i in range(1,61):
    rig.step(i*.04,(1,-1) if i<15 else (0,0),i<10,(0,0),None,True,1)
    frame=rig.render(source)
    now=pixels(frame)
    assert np.array_equal(now[333:],base[333:])
    assert np.array_equal(now[:,510:],base[:,510:])
    if i==5:
        assert abs(rig.pos[2])>.7
        assert np.any(base!=now)
        frame.save(str(root/'artifacts'/'pressed.png'))
assert np.max(np.abs(rig.pos))<1e-5
rig.step(3,(1,1),True,(1,1),0,True,0)
assert rig.render(source) is source
print('PASS neutral recovery, anchored base and tail, original mode')
with tempfile.TemporaryDirectory() as temp:
    settings=QSettings(str(Path(temp)/'test.ini'),QSettings.IniFormat)
    settings.setValue('x',91)
    settings.setValue('y',82)
    with patch('app.QSettings',return_value=settings):
        pet=Pet()
    assert pet.pos()==QPoint(91,82)
    pet.audio_timer.stop()
    pet.preview_idle('calm')
    pet.show()
    pet.open_panel()
    pet.panel.tabs.setCurrentIndex(1)
    pet.panel.motion.setValue(64)
    pet.panel.follow.setChecked(False)
    assert settings.value('motion')==64 and settings.value('follow')=='false'
    pet.preview_idle('curious')
    assert pet.idle_key=='curious' and not pet.settings_open
    for size in [120,301,600,300]:
        pet.set_size(size)
        QTest.qWait(240)
        assert pet.drawn.size()==pet.size(),(pet.drawn.size(),pet.size())
    pt=QPoint(147,116)
    QTest.mousePress(pet,Qt.LeftButton,Qt.NoModifier,pt)
    QTest.qWait(240)
    assert pet.rig.pos[2]>.6
    QTest.mouseRelease(pet,Qt.LeftButton,Qt.NoModifier,pt)
    pet.click_timer.stop()
    pet.set_quiet(True)
    QTest.qWait(100)
    assert pet.rig.pose is None
    pet.tray.hide()
    pet.panel.hide()
    pet.hide()
print('PASS position, size, settings, preview, press and quiet')
