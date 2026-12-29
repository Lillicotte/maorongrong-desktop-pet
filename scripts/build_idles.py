"""Original-sticker idle rigs, eye blinks, tail sway, and exit melt."""
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
import numpy as np
import process_assets as p

def normalized(im):
    canvas=Image.new('RGBA',(640,480))
    canvas.alpha_composite(im.resize((560,391),Image.Resampling.LANCZOS),(40,59))
    return canvas

def smile_ink():
    """A continuous eyelid arc with softly rounded, tapered ends."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage,QPainter,QPainterPath,QColor
    scale=8
    mask=QImage(68*scale,57*scale,QImage.Format_ARGB32_Premultiplied)
    mask.fill(Qt.transparent)
    painter=QPainter(mask)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.scale(scale,scale)
    curve=QPainterPath()
    curve.moveTo(15.5,27.5)
    curve.cubicTo(23.8,12.6,42.1,12.6,50.4,27.5)
    curve.cubicTo(52.6,31.5,48.0,34.3,45.2,31.0)
    curve.cubicTo(38.2,22.3,27.7,22.3,20.7,31.0)
    curve.cubicTo(17.9,34.3,13.3,31.5,15.5,27.5)
    curve.closeSubpath()
    painter.fillPath(curve,QColor(77,52,48))
    painter.end()
    patch=mask.scaled(68,57,Qt.IgnoreAspectRatio,Qt.SmoothTransformation).convertToFormat(QImage.Format_RGBA8888)
    return Image.frombytes('RGBA',(68,57),bytes(patch.constBits()))

def smile():
    import cv2
    im=p.clean_source(25)
    pixels=np.array(im);rgb=pixels[:,:,:3].copy();mask=np.zeros(rgb.shape[:2],dtype='uint8')
    # Clear the old wide smile and eyelids locally; retain the original body,
    # ears, tail and surrounding fur instead of pasting a rectangular muzzle.
    cv2.ellipse(mask,(158,169),(25,14),0,0,360,255,-1)
    cv2.ellipse(mask,(303,169),(25,14),0,0,360,255,-1)
    cv2.fillPoly(mask,[np.array([(179,183),(209,186),(238,183),(280,184),(287,207),(277,232),(252,246),(219,248),(194,235),(181,214)],dtype='int32')],255)
    repaired=cv2.inpaint(rgb,mask,4,cv2.INPAINT_TELEA)
    yy,xx=np.mgrid[:rgb.shape[0],:rgb.shape[1]]
    glow=np.exp(-(((xx-235)/115)**2+((yy-193)/100)**2)*1.5)[:,:,None]
    repaired=np.uint8(np.clip(repaired.astype(float)+glow*7,0,255))
    pixels[:,:,:3]=repaired;im=Image.fromarray(pixels)
    from reference_strokes import ink_patch
    ref=Image.open(p.ASSETS/'references'/'idle-smile.png').convert('RGB')
    scale=400/99
    # Use one ink mask on both sides. Preserve the reference's slight tilt.
    eye=smile_ink()
    im.alpha_composite(eye,(127,148))
    im.alpha_composite(eye.transpose(Image.Transpose.FLIP_LEFT_RIGHT),(272,154))
    mouth,_=ink_patch(ref,(43,51,71,63),(round(28*scale),round(12*scale)),photographic=True)
    im.alpha_composite(mouth,(183,184))
    return im

def tail_loop(base,k):
    return p.sway_tail(p.breathe(base,k,36),k,period=36)


def blink(source):
    # Two eye patches shrink vertically while a source-derived closed eyelid
    # replaces the fully closed phase. All fur and eyelid pixels are original.
    frames=[];rest=p.clean_source(26)
    for openness in (1,.65,.20,0,.20,.65,1):
        f=source.copy()
        for x in (132,280):
            box=(x,137,x+48,192);eye=source.crop(box)
            clean=source.crop((x,197,x+48,227)).resize((48,55),Image.Resampling.BICUBIC)
            m=Image.new('L',(48,55));ImageDraw.Draw(m).ellipse((2,0,45,54),fill=255)
            clean.putalpha(m.filter(ImageFilter.GaussianBlur(3)));f.alpha_composite(clean,(x,137))
            if openness:
                height=max(3,round(55*openness));eye=eye.resize((48,height),Image.Resampling.BICUBIC)
                mask=m.resize((48,height),Image.Resampling.LANCZOS);eye.putalpha(mask)
                f.alpha_composite(eye,(x,165-height//2))
            else:
                lid=rest.crop((x,193,x+48,214))
                lm=Image.new('L',lid.size);ImageDraw.Draw(lm).ellipse((0,0,47,20),fill=255)
                lid.putalpha(lm.filter(ImageFilter.GaussianBlur(2)));f.alpha_composite(lid,(x,155))
        frames.append(normalized(f))
    return frames

def main():
    folder=p.ASSETS/'idles';folder.mkdir(exist_ok=True)
    flat=p.clean_source(13);flat.paste((0,0,0,0),(170,30,287,65))
    sources={'calm':flat,'smile':smile(),'rest':p.clean_source(26),'curious':p.clean_source(23)}
    for name,source in sources.items():
        base=normalized(source);base.save(folder/f'{name}.png')
        frames=[tail_loop(base,k) for k in range(36)]
        p.encode(frames,folder/f'{name}.gif')
        if name in ('calm','curious'):p.encode(blink(source),folder/f'{name}_blink.gif')
        print('idle',name,flush=True)
    folder=p.ASSETS/'exits';folder.mkdir(exist_ok=True)
    from exit_motion import export_melt
    export_melt()

if __name__=='__main__':main()
