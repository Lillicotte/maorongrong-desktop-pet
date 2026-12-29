"""Test every animated handoff plus energy-zero care using isolated Qt settings."""
import os,sys,tempfile,time
from pathlib import Path
from unittest.mock import patch
os.environ['QT_QPA_PLATFORM']='offscreen'
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QSettings
from PySide6.QtTest import QTest
from app import Pet,ASSETS
from pose_change import PoseChange,still,pixels,ACCENTS
import numpy as np

app=QApplication([])
app.setQuitOnLastWindowClosed(False)
def loop(n):
    return still(ASSETS/'loops'/f'{n:02}.webp',0).scaledToWidth(300)
for n in range(1,27):
    a=loop(8 if n!=8 else 5)
    b=still(ASSETS/'transitions'/f'{n:02}_in.webp',7).scaledToWidth(300) if n in ACCENTS else loop(n)
    change=PoseChange(a,b,n,previous=8 if n!=8 else 5)
    assert change.render(0) is a
    assert np.array_equal(pixels(change.render(1)),pixels(b))
    mid=pixels(change.render(.27))
    assert mid[115:155,115:170,3].min()>=min(pixels(f)[95:171,100:185,3].min() for f in (a,b))
    assert (mid[:,:,:3]<=mid[:,:,3:]).all()
    # Deformed contours must go beyond a weighted sum of two frozen endpoints.
    x,y=pixels(a),pixels(b)
    assert np.count_nonzero((mid<np.minimum(x,y))|(mid>np.maximum(x,y)))>400
print('PASS 26 distinct pose handoffs with moving geometry and preserved alpha',flush=True)

with tempfile.TemporaryDirectory() as temp:
    settings=QSettings(str(Path(temp)/'sleep.ini'),QSettings.IniFormat)
    settings.setValue('energy',0)
    settings.setValue('size',120)
    with patch('app.QSettings',return_value=settings):
        pet=Pet()
    pet.audio_timer.stop()
    pet.show()
    pet.open_panel()
    def settled(n):
        end=time.monotonic()+3
        while pet.transitioning and time.monotonic()<end:QTest.qWait(20)
        assert not pet.transitioning and pet.current_id==pet.rules.state==n
    settled(5)
    xy=pet.pos()
    for fn,n,stage in ((pet.feed,21,5),(pet.pat,25,8)):
        fn()
        assert pet.current_id==n and pet.change is not None
        settled(n)
        assert pet.movie.fileName().endswith(f'{n:02}.webp')
        QTest.qWait(3300)
        settled(stage)
        assert pet.pos()==xy
        if stage==5:
            pet.sleep_started_at=time.monotonic()-31
            pet.tick()
            settled(8)
    assert pet.energy==0 and pet.affection==45 and pet.hunger==95
    pet.energy=99
    pet.rules._sleep_elapsed=14.999
    QTest.qWait(120)
    settled(0)
    assert pet.energy==100 and not pet.rules.recovering
    assert settings.value('recovering')=='false'
    pet.tick_timer.stop()
    pet.tray.hide()
    pet.panel.hide()
    pet.hide()
    print('PASS empty save -> sleep -> feed -> sleep -> deep sleep -> pat -> deep sleep -> full wake')
