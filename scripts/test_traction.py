"""Motion physics and real Qt drag dispatch using isolated preferences."""
import os,sys,time,tempfile,math
from pathlib import Path
from unittest.mock import patch
os.environ['QT_QPA_PLATFORM']='offscreen'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from traction import Traction
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QSettings,QPoint,Qt
from PySide6.QtTest import QTest
from app import Pet

for vector in [(45,0),(-45,0),(0,-45),(30,30)]:
    t=Traction()
    t.grab(292,204)
    for i in range(8):
        t.pull(*vector)
        t.step(.04,.8,True,None)
    assert np.linalg.norm(t.offset[25,36])<.01
    assert t.offset[44,21]@vector < -400
    direction=np.array(vector)/math.hypot(*vector)
    assert t.offset[15,36]@direction > 1
    assert t.offset[46,36]@direction < -20
    # Check that extreme pulls never invert the sampling grid.
    dy,dx=np.gradient(t.offset,8,axis=(0,1))
    assert np.min((1-dx[:,:,0])*(1-dy[:,:,1])-dx[:,:,1]*dy[:,:,0])>0
    t.step(.04,.8,False,None)
    samples=[]
    for i in range(30):
        t.step(.04,.8,False,None)
        samples.append(t.offset[44,21]@vector)
    assert max(samples)>0 and not t.active
for a in np.arange(8)*math.pi/4:
    t=Traction()
    for i in range(24):t.step(.04,.8,False,a)
    assert np.max(abs(t.offset))>4
    assert np.max(abs(t.offset[14:25,22:52])) < 5
    t.step(.04,0,False,a)
    assert not np.any(t.offset)
app=QApplication([])
with tempfile.TemporaryDirectory() as tmp:
    settings=QSettings(str(Path(tmp)/'drag.ini'),QSettings.IniFormat)
    with patch('app.QSettings',return_value=settings):pet=Pet()
    pet.audio_timer.stop()
    pet.show()
    pet.set_size(240)
    pet.move(180,170)
    QTest.qWait(620)
    start=pet.pos()
    pt=QPoint(110,95)
    QTest.mousePress(pet,Qt.LeftButton,Qt.NoModifier,pt)
    for i in range(6):
        QTest.mouseMove(pet,pt+QPoint(21,0))
        QTest.qWait(42)
    assert pet.dragged and pet.rig.traction.offset[43,24,0]<-10
    for i in range(5):
        QTest.mouseMove(pet,pt-QPoint(20,0))
        QTest.qWait(44)
    assert pet.rig.traction.offset[43,24,0]>8
    QTest.mouseRelease(pet,Qt.LeftButton,Qt.NoModifier,pt)
    assert not pet.click_timer.isActive()
    stop=pet.pos()
    QTest.qWait(1150)
    assert pet.pos()==stop and not pet.rig.traction.active
    pet.home()
    QTest.qWait(320)
    assert pet.moving and pet.rig.traction.active
    pet.tray.hide()
    pet.hide()
print('PASS grab, reversal, release, no click, 8 headings, home, off switch')
