import os,sys,time,tempfile
from pathlib import Path
from unittest.mock import patch
os.environ['QT_QPA_PLATFORM']='offscreen'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import QApplication,QSettings,Pet,QPoint,Qt
from PySide6.QtTest import QTest
app=QApplication([])
with tempfile.TemporaryDirectory() as tmp:
 s=QSettings(str(Path(tmp)/'cookie.ini'),QSettings.IniFormat)
 with patch('app.QSettings',return_value=s):pet=Pet()
 pet.audio_timer.stop()
 pet.set_size(320)
 pet.show()
 QTest.qWait(900)
 pet.hunger=30
 QTest.qWait(400)
 c=pet.cookie
 assert not c.image.isNull()
 a=c.start
 assert a>0
 pt=QPoint(44,41)
 assert c.hit(pt,pet.size(),a+7) and not c.hit(pt,pet.size(),a+8)
 c.tick(a+119,pet.rules,True)
 assert c.start==a
 c.tick(a+120,pet.rules,True)
 assert c.start==a+120
 c.start=a
 pet.grab().save('artifacts/wish203.png')
 QTest.mouseClick(pet,Qt.LeftButton,Qt.NoModifier,pt)
 QTest.qWait(730)
 assert (pet.hunger,pet.affection,pet.current_id)==(50,35,21)
 pet.grab().save('artifacts/eat203.png')
 QTest.qWait(950)
 assert pet.current_id==21
 pet.tray.hide()
 pet.hide()
 print('PASS cookie')
