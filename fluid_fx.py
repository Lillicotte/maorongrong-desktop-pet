"""Source mattes in 640x480 sticker coordinates for independent effect animation."""
from functools import lru_cache
from math import sin,cos,tau
import cv2
import numpy as np
from PySide6.QtCore import QPointF
from PySide6.QtGui import QPainter
from pose_change import pixels

FLUID={9,10,16,18,19,22,24}
Y,X=np.mgrid[:480,:640].astype(np.float32)

def mix(src,patch,mask):
    f=np.clip(mask,0,1)[:,:,None].astype(np.float32)
    return np.uint8(src*(1-f)+patch*f+.5)

def blur(m,sigma):
    return cv2.GaussianBlur(m.astype(np.float32),(0,0),sigma)

def shift(a,dx,dy):
    return cv2.warpAffine(a,np.float32([[1,0,dx],[0,1,dy]]),(640,480))

def feather(m,expand=4,sigma=1.8):
    return blur(cv2.dilate(m,np.ones((expand*2+1,)*2,np.uint8))/255,sigma)

def ellipse(x,y,w,h):
    return np.clip((1-((X-x)/w)**2-((Y-y)/h)**2)*3,0,1)

def repair(src,mask,donor):
    # Preserve each cheek's tint under the stream. Transfer only short fur
    # texture from intact skin, keeping lids, brows and mouth outside the fill.
    damaged=np.uint8(mask>8)*255
    damaged=cv2.dilate(damaged,np.ones((7,7),np.uint8))
    box=cv2.boundingRect(damaged)
    x,y,w,h=box
    s=np.s_[max(0,y-12):y+h+12,max(0,x-12):x+w+12]
    patch=src[s].copy()
    rgb=cv2.inpaint(patch[:,:,:3],damaged[s],6,cv2.INPAINT_TELEA)
    tex=donor[s][:,:,:3].astype(np.float32)
    tex=np.clip(tex-blur(tex,2),-6,6)
    patch[:,:,:3]=np.uint8(np.clip(rgb+tex,0,255))
    out=src.copy()
    out[s]=mix(src[s],patch,blur(damaged[s]/255,1.2))
    return out

def backdrop(src,gold):
    """Continue the original painted tips behind the cat on one continuous matte."""
    from layered_fx import polygon,part
    if gold:
        islands=[[(82,287),(82,65),(407,66),(389,141),(372,165),
                  (264,174),(195,130),(139,286)]]
        bridge=[(119,264),(151,178),(161,130),(185,117),(202,122),(225,134),
                (337,145),(380,139),(360,204),(229,237),(177,270),(155,288),(131,280)]
    else:
        islands=[[(207,146),(229,60),(391,52),(382,138),(351,159),(232,159)],
                 [(61,317),(62,127),(147,133),(154,196),(124,314),(115,321)],
                 [(425,173),(471,240),(475,275),(457,302),(423,280)]]
        bridge=[(110,298),(117,205),(151,195),(168,167),(203,151),(222,139),
                (365,129),(385,139),(411,184),(432,191),(456,248),(456,291),
                (427,315),(310,299),(162,299),(116,319)]
    border=np.maximum.reduce([polygon(points) for points in islands])
    inside=polygon(bridge)
    b,g,r,a=cv2.split(src.astype(np.float32))
    pigment=r-b
    valid=(a>235)&(border>100)&(pigment>36)&(r>165)&(g>112)
    if gold:valid&=(g>126)
    # Extrapolate hue into the occluded area. Never copy the ear or tail outline.
    _,labels=cv2.distanceTransformWithLabels(np.uint8(~valid),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
    paint=src[valid][labels-1].astype(np.float32)
    paint[:,:,3]=255
    paint=blur(paint,6)
    fidelity=np.clip((pigment-14)/20,0,1)*np.clip((r-93)/52,0,1)
    if gold:fidelity*=np.clip((g-86)/46,0,1)
    alpha=np.maximum(inside,np.minimum(a,border)*np.clip((pigment-6)/15,0,1))
    alpha=blur(cv2.morphologyEx(alpha,cv2.MORPH_CLOSE,np.ones((5,5),np.uint8)),.86)
    fidelity*=np.clip((g-66)/54,0,1)
    # Keep the colour blend inside the silhouette soft at the roots.
    paint=blur(paint,4)
    feathered=blur(border/255,4)
    weight=fidelity*np.maximum(feathered,1-inside/255)*np.clip((a-190)/60,0,1)
    if not gold:
        root=np.where(X<180,(146-X)/18,np.where(X>399,(X-438)/15,(151-Y)/16))
        weight*=np.clip(root,0,1)
    color=mix(paint,src,weight)
    color[:,:,3]=255
    return part(color,np.uint8(alpha))

def plates(root,n,src):
    from layered_fx import hd,polygon,part
    donor=hd(root,25)
    if n==9:
        # The original fire sticker has three overlapping tail traces. Use
        # the matching single-tail silhouette, with the original angry face.
        body=shift(donor,-6,4)
        # Restrict the original angry face to the interior of the clean coat.
        inset=cv2.erode(body[:,:,3],np.ones((33,33),np.uint8))
        body=mix(body,src,blur(inset/255,4)*np.clip((465-X)/28,0,1))
        return body,[backdrop(src,False)]
    if n==18:
        # Keep the straight tail and original surprised features. Remove the
        # disconnected white compression specks beyond the tip.
        body=src.copy()
        body[:,562:]=0
        # Align the clean outline to the slightly wider surprised head.
        clean=cv2.warpAffine(donor,np.float32([[1.036,0,6],[0,.995,12]]),(640,480))
        seam=polygon([(50,48),(408,48),(389,144),(364,189),(249,196),
                      (204,155),(151,282),(117,300),(57,301)])
        body=mix(body,clean,blur(seam/255,3))
        return body,[backdrop(src,True)]
    if n==19:
        # Rebuild the complete lower body including the translucent puddle rim.
        # The open smile supplies the missing lower lip. Keep the painted top lip.
        clean=shift(donor,1,-2)
        mouth=cv2.warpAffine(donor,np.float32([[.94,0,17],[0,.9,15]]),(640,480))
        clean=mix(clean,mouth,ellipse(298,284,89,80))
        cover=polygon([(251,277),(275,274),(333,267),(350,279),(365,375),
                       (396,396),(393,468),(121,465),(137,385),(185,365),(213,302)])
        body=mix(src,clean,feather(cover,3,2.6))
        ribbon=polygon([(195,406),(201,365),(210,337),(229,304),(252,289),
                        (278,277),(305,276),(341,272),(345,295),(321,326),
                        (312,351),(315,408),(277,426),(233,421)])
        ribbon=np.uint8(blur(ribbon,1.2)*np.clip((Y-272)/12,0,1))
        pool=polygon([(159,431),(159,414),(174,407),(164,394),(174,385),
                      (199,387),(241,405),(303,388),(337,388),(353,399),
                      (349,408),(364,416),(357,438),(310,454),(200,455)])
        pool=np.uint8(blur(pool,1)*np.clip((Y-390)/23+np.clip((abs(X-257)-47)/10,0,1),0,1))
        return body,[part(src,ribbon),part(src,pool)]
    if n==24:
        contours=[
            [(186,253),(226,243),(228,277),(224,319),(222,362),(177,362),(182,312)],
            [(355,243),(395,253),(400,362),(353,362),(354,321),(356,280)]]
        body=src.copy()
        parts=[]
        for i,points in enumerate(contours):
            m=polygon(points)
            # Leave each original dark lid on the character.
            dx=(X-205) if i==0 else (377-X)
            top=250-.28*dx
            m=np.uint8(blur(m,1)*np.clip((Y-top+2)/3,0,1))
            parts.append(part(src,np.uint8(m*np.clip((361-Y)/13,0,1))))
            cheek=mix(shift(hd(root,0),4,-30),hd(root,0),np.clip((Y-267)/30,0,1))
            cover=feather(m,5,2.6)*np.clip((Y-top+1)/5,0,1)
            body=mix(body,cheek,cover)
        return body,parts
    drops={
        10:[[(145,267),(198,254),(178,302),(156,302),(144,286)],
            [(383,253),(433,263),(436,286),(420,301),(401,298)]],
        16:[[(225,183),(245,148),(263,187),(261,209),(231,209)],
            [(395,275),(413,242),(433,279),(426,297),(397,297)],
            [(358,316),(373,291),(389,317),(383,337),(360,337)]],
        22:[[(378,303),(395,278),(414,311),(403,325),(385,325)],
            [(378,342),(390,325),(404,345),(395,355),(381,352)]]}
    body=src.copy()
    parts=[]
    for j,points in enumerate(drops[n]):
        m=polygon(points)
        blue=src[:,:,0].astype(float)-src[:,:,2]
        ink=cv2.min(m,np.uint8(np.clip((blue+3)*15,0,255)))
        ink=cv2.morphologyEx(ink,cv2.MORPH_CLOSE,np.ones((7,7),np.uint8))
        if n==10:
            ink=cv2.max(ink,polygon([(154,274),(194,259),(171,291)] if j==0 else [(391,259),(425,273),(409,291)]))
        parts.append(part(src,np.uint8(blur(ink,1.0))))
        if n==10:
            body=mix(body,shift(hd(root,0),5,1),feather(m,4,2.4))
        elif n==16:
            body=mix(body,shift(hd(root,0),8,-11),feather(m,3,2))
        else:body=repair(body,m,donor)
    if n==22:
        # The five anxiety strokes start above the head. Sample adjacent coat
        # horizontally on each scanline so the dark hairline stays continuous.
        for x,y,end in [(247,149,251),(271,124,260),(294,132,256),(318,146,261),(339,145,245)]:
            f=np.clip((X-x+6)/12,0,1)[:,:,None]
            patch=np.uint8(body[:,x-6:x-5]*(1-f)+body[:,x+6:x+7]*f)
            diff=patch[:,:,:3].astype(float)-body[:,:,:3]
            mask=np.clip((6-abs(X-x))/3,0,1)*np.clip((end-Y)/10,0,1)*(Y>=y)
            # Recover translucent ink without carrying the underlying fur.
            ink=np.zeros_like(src)
            ink[:]=[84,61,47,255]
            visible=np.clip(diff.mean(axis=2)/np.maximum(24,patch[:,:,:3].mean(axis=2)-64),0,.83)
            visible[Y<163]=np.clip(body[:,:,3].astype(float)-patch[:,:,3],0,255)[Y<163]/255
            visible=blur(np.float32(visible),.72)
            parts.append(part(ink,np.uint8(255*mask*visible)))
            body=mix(body,patch,mask)
    return body,parts

@lru_cache(maxsize=24)
def sample_grid(w,h):
    y,x=np.mgrid[-12:h+12,-12:w+12].astype(np.float32)
    return x,y,np.clip(y/max(1,h-1),0,1)

def surface(pic,dx,dy,light=0,coverage=1):
    from layered_fx import pixmap
    x,y,_=sample_grid(pic.width(),pic.height())
    rgba=cv2.remap(pixels(pic),np.float32(x-dx),np.float32(y-dy),cv2.INTER_LINEAR)
    if isinstance(light,np.ndarray):
        alpha=rgba[:,:,3,None]
        rgb=rgba[:,:,:3].astype(np.float32)
        rgba[:,:,:3]=np.uint8(np.clip(rgb+light[:,:,None]*(alpha-rgb),0,alpha))
    if isinstance(coverage,np.ndarray):
        rgba=np.uint8(rgba*coverage[:,:,None])
    return pixmap(rgba)

def draw_flow(p,n,parts,age,strength,opacity,front,anchor):
    """Offsets at the eye and mouth travel with the face, never the whole stream."""
    from layered_fx import ease
    if front==(n in (9,18)):return
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    for i,(sprite,cx,cy) in enumerate(parts):
        x,y,v=sample_grid(sprite.width(),sprite.height())
        a=age*tau
        phase=a+i*2.08
        dx=dy=0.
        scale=alpha=1.
        if n==9:
            # A single flow field avoids moving seams at the ears.
            tip=np.clip((1-v)*1.4,0,1)
            phase=phase*1.13+x*.021
            flame=phase*1.36+x*.062
            sx=(5*np.sin(phase*1.25+y*.045)+2*np.cos(flame))*strength*tip
            sy=(7*np.sin(flame)+3*np.cos(phase*2.3-x*.094))*strength*tip
            light=(.05+.045*np.cos(y*.07+phase*2))*strength
            sprite=surface(sprite,sx,sy,light)
        elif n==18:
            scale=1+.023*strength*sin(a*1.5)
            dy=-4*strength*cos(a*1.5)
        elif n==22 and i>=2:
            ox,oy=anchor(cx,cy)
            dx=ox
            dy=oy+strength*2*sin(a*.84-i*.65)
            alpha=1-strength*.45*(.5+.5*cos(a*.84-i*.65))
        elif n==24:
            ox,oy=anchor(206 if i==0 else 375,245)
            wave=phase*1.24-v*10
            sx=ox*(1-v)+strength*v*(3*np.sin(wave)+1.6*np.sin(phase*2-v*16))
            sy=oy*(1-v)+strength*v*(3*np.sin(phase*1.55)+2*np.cos(wave))
            glint=np.maximum(0,np.cos(v*13-phase*1.55+x*.04))**5
            light=(.32*glint-.05)*strength
            coverage=np.clip((ease(age/.32)-v)*15+1,0,1)
            sprite=surface(sprite,sx,sy,light,coverage)
        elif n==19:
            if i==0:
                ox,oy=anchor(298,278)
                sx=ox*(1-v)+4.5*np.sin(v*8-a)*np.sin(v*np.pi)*strength
                sy=oy*(1-v)+1.8*np.sin(a-v*14)*v*strength
                light=.21*np.maximum(0,np.cos(v*14-a*1.6+x*.018))**6*strength
                coverage=np.clip((ease(age/.39)-v)*16+1,0,1)
                sprite=surface(sprite,sx,sy,light,coverage)
            else:
                alpha=ease((age-.29)/.21)
                scale=(.48+.52*alpha)*(1+.033*sin(a*1.6)*strength)
                dy=1.4*sin(a*1.6)*strength
        else:
            ox,oy=anchor(cx,cy)
            u=(age*.58+i*.47)%1
            dy=oy+strength*(12*ease(u)-4)
            dx=ox+strength*((-1 if i==0 else 1)*6*u if n==10 else 1.4*sin(phase))
            alpha=1-strength*.8*(1-ease(min(u,1-u)/.15))
        p.save()
        p.setOpacity(opacity*alpha)
        p.translate(cx+dx,cy+dy)
        p.scale(scale,scale)
        p.drawPixmap(QPointF(-sprite.width()/2,-sprite.height()/2),sprite)
        p.restore()
def refine_small(root,n,body):
    """Borrow high-frequency fur only. Keep local ink positions and accessories."""
    from layered_fx import hd
    donor=hd(root,0)
    # Sample the same cheek and tail surfaces as the larger, related stickers.
    if n==3:
        tail=cv2.warpAffine(donor,np.float32([[.95,0,58],[0,.95,-24]]),(640,480))
        # The ribbon crosses the tail below this coverage zone.
        window=np.clip((X-503)/12,0,1)*np.clip((235-Y)/26,0,1)*np.clip((Y-124)/24,0,1)
        body=mix(body,tail,window)
        body=mix(body,tail,ellipse(547,187,39,35))
        for x,y,w,h in [(118,317,32,31),(467,380,41,34)]:
            patch=cv2.warpAffine(donor,np.float32([[1.08,0,-16],[0,.95,-1]]),(640,480))
            body=mix(body,patch,ellipse(x,y,w,h)*.81)
        # Keep both ties, bouquet and the petals, removing stray isolated specks.
        count,labels,stats,_=cv2.connectedComponentsWithStats(np.uint8(body[:,:,3]>18))
        keep=(stats[:,4]>85)
        keep[0]=False
        body[cv2.dilate(np.uint8(keep[labels]),np.ones((5,5),np.uint8))==0]=0
    straight=cv2.cvtColor(body,cv2.COLOR_mRGBA2RGBA)
    rgb=straight[:,:,:3].astype(np.float32)
    gray=rgb.mean(axis=2)
    if n==17:
        # Replace block-shaped blush compression with the same colour on a
        # feathered mask. Dark original eyelids and the mouth remain untouched.
        for x,y in [(210,280),(392,260)]:
            skin=shift(donor,9,0)[:,:,:3].astype(np.float32)
            cheek=ellipse(x,y,53,39)*np.clip((gray-67)/45,0,1)
            # No donor eyes: sample below the cheek.
            clean=blur(np.roll(skin,-34,axis=0),3)
            blush=np.exp(-((X-x)/33)**2-((Y-y)/17)**2)
            clean+=blush[:,:,None]*np.float32([-15,-12,38])
            rgb=mix(rgb,clean,cheek*.89).astype(np.float32)
        mouth=ellipse(304,287,71,26)
        covered=np.clip((gray-64)/62,0,1)*mouth
        rgb=mix(rgb,blur(np.roll(donor[:,:,:3],-38,axis=0),3),covered*.82).astype(np.float32)
    # Edge-aware cleanup of compression blocks; preserve the painted silhouette.
    clean=cv2.bilateralFilter(rgb,9,22,3)
    skin=ellipse(294,260,174,128)*np.clip((gray-78)/47,0,1)
    if n==3:skin*=np.clip((322-Y)/26,0,1)
    tex=np.roll(donor[:,:,:3].astype(np.float32),-17,axis=0)
    tex=np.clip(tex-blur(tex,2.8),-6,6)
    fine=np.clip(clean-blur(clean,2.2),-18,18)
    ink=np.clip((160-gray)/90,0,1)
    rgb=clean+fine*(.46+.34*ink[:,:,None])+tex*skin[:,:,None]*.87
    straight[:,:,:3]=np.uint8(np.clip(rgb,0,255))
    return cv2.cvtColor(straight,cv2.COLOR_RGBA2mRGBA)
