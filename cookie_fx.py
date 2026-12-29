"""Cookie wish and feeding overlay, in the pet's 640 x 480 canvas."""
import math
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap

class Cookie:
    def __init__(self, assets):
        self.image=QPixmap(str(assets/'cookie.png'))
        self.next_wish=0
        self.start=self.meal=-math.inf
        self.revision=None

    def tick(self, now, rules, available):
        if rules.hunger>30:
            self.next_wish=0
        if (rules.hunger>30 or not available or rules.state in (1,5,7,8)
                or rules.resume_sleep or now-self.meal<2):
            self.start=-math.inf
        elif now>=self.next_wish:
            self.start=now
            self.next_wish=now+120

    def feed(self,now,revision):
        self.start=-math.inf
        self.next_wish=now+120
        self.meal=now
        self.revision=revision

    def hit(self,pos,size,now):
        return (0<=now-self.start<8 and
                math.hypot(pos.x()*640/size.width()-88,pos.y()*480/size.height()-82)<76)

    def render(self,frame,now,revision):
        age=now-self.start
        t=now-self.meal
        eating=revision==self.revision and 0<=t<1.55
        if not eating and not 0<=age<8:return frame
        out=frame.copy()
        p=QPainter(out)
        p.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
        p.scale(out.width()/640,out.height()/480)
        if eating:
            u=min(1,t/.94)
            u=u*u*(3-2*u)
            bite=max(0,(t-.94)/.61)
            p.translate(88+206*u,82+183*u-48*math.sin(math.pi*u)+6*math.sin(4*math.pi*bite))
            p.rotate(-14+40*u+7*math.sin(4*math.pi*bite))
            scale=min(1,.65+t*3)*(1-.32*u)*(1-bite**2)
            p.scale(scale,scale)
            p.setClipRect(QRectF(-48,-65,96,130-120*bite))
        else:
            p.setOpacity(min(1,age*5,(8-age)*3))
            p.translate(88,82+5*math.sin(age*3))
            p.setPen(QPen(QColor('#926349'),4))
            p.setBrush(QColor('#fff7e6'))
            for x,y,r in [(77,74,7),(59,56,12),(0,0,67)]:
                p.drawEllipse(QPointF(x,y),r,r)
            p.rotate(-6+5*math.sin(3*age))
        p.drawPixmap(QRectF(-36,-48,72,96),self.image,QRectF(self.image.rect()))
        p.end()
        return out
