"""Bake an articulated collapse and a surface-tension driven puddle from pose 26."""
import cv2
import numpy as np
from PIL import Image
import process_assets as p

Y,X=np.mgrid[:480,:640].astype(np.float32)
def ease(t):
    t=np.clip(t,0,1)
    return t*t*(3-2*t)

def sample(image,x,y):
    return cv2.remap(image,np.float32(x),np.float32(y),cv2.INTER_LINEAR)

def collapse(src,t):
    # Build a forward height field for each column, then invert it for sampling.
    # Tips fold first, the tail trails and the heavy belly stays on the floor.
    h=np.maximum(0,416-Y)
    fall=ease((t-.11)/.56)
    ear=np.exp(-((np.abs(X-292)-151)/55)**2)*ease((235-Y)/104)
    tail=ease((X-(459+4*ease((148-Y)/19)+6*ease((Y-195)/55)))/3)*ease((338-Y)/41)
    softness=ease((t-.025)/.30)
    drop=(.88*fall+.14*ease((t-.39)/.25))*h
    drop+=19*np.exp(-((Y-285)/76)**2)*np.sin(np.pi*fall)**2
    drop+=ear*42*softness*(1-fall)

    drop+=np.sin(.021*X+7*t)*5*ease(h/180)*np.sin(np.pi*fall)
    mapped=Y+drop
    mapped=np.maximum.accumulate(mapped,axis=0)
    sy=np.empty_like(Y)
    for j in range(640):
        sy[:,j]=np.interp(Y[:,j],mapped[:,j],Y[:,j])
    low=ease((sy-202)/186)
    stretch=1+(.06+.20*low)*ease((t-.10)/.48)
    sx=295+(X-295)/stretch

    sx-=np.sign(X-292)*10*softness*ease((223-sy)/113)*(1-tail)
    sx+=5*np.sin(t*10+sy*.022)*low*np.sin(np.pi*fall)
    # The tail's delayed fall is evaluated independently of the ears.
    sy=sample(sy,sx,Y)
    body=sample(src*(1-tail[:,:,None]),sx,sy)
    tailfall=ease((t-.165)/.375)
    ty=416-(416-Y)/max(.13,1-.91*tailfall)
    bend=ease((323-ty)/200)
    tx=295+(X-295)/(1+.19*fall)
    tx+=bend*(11*np.sin(t*11)+16*tailfall)*ease(t/.16)
    curved=sample(src*tail[:,:,None],tx,ty)*(1-ease((t-.44)/.09))
    # Continue the junction under the body as the tip curls inward.
    base=sample(src,sx,sy)
    join=ease((sy-271)/42)[:,:,None]
    body=body*(1-join)+base*join
    f=ease((t-.01)/.15)
    return base*(1-f)+(body+curved*(1-body[:,:,3:4]/255))*f

def puddle(src,t):
    # A low, slightly asymmetric meniscus develops around the sinking body.
    spread=ease((t-.12)/.47)
    shrink=ease((t-.705)/.294)
    r=(141+133*spread+6*np.sin(32*t)*ease((t-.5)/.14))*(1-shrink)
    b=(20+23*spread-15*ease((t-.6)/.18))*(1-shrink)**.68
    u=(X-298-4*np.sin(t*12))/max(r,1)
    v=(Y-382-14*ease((t-.61)/.36))/max(b,1)
    # A softly rippled ellipse without sharp points at its lateral extremes.
    v=v+.055*np.sin(7*u+9*t)+.034*np.sin(13*u-6*t)
    rho=np.hypot(u,v)
    edge=1+.065*np.cos(9*u+5*t)+.025*np.sin(15*u-7*t)
    depth=(edge-rho)*max(b,1)
    alpha=ease((depth+1.3)/2.8)*ease((t-.16)/.18)*(1-ease((t-.965)/.032))
    # Keep the painted fur, tint and reflected light of the original belly.
    texture=sample(src,296+144*np.clip(u,-1,1),349+17*np.clip(v,-1,1))[:,:,:3]
    shade=1-.17*np.exp(-np.maximum(0,depth)/3)-.08*(1-np.clip(v,-1,1))
    rgb=texture*shade[:,:,None]
    line=np.exp(-((depth-4)/2.5)**2)*np.clip(v+.1,0,1)
    light=.44*line+.045*np.sin(8*rho-t*23)*np.exp(-((rho-.64)/.4)**2)
    for x,y,w,h in [(-.70,.47,.11,.083),(-.55,.55,.035,.055),(.59,.56,.155,.085),(.79,.33,.044,.058),(-.20,-.38,.10,.068)]:
        light+=.78*np.exp(-((u-x)/w)**2-((v-y+.62*(u-x)*np.sign(x))/h)**2)
    rgb+=(np.float32([255,246,239])-rgb)*np.clip(light,0,.9)[:,:,None]
    return np.dstack((rgb*alpha[:,:,None],255*alpha))

def render(base,t):
    if t==0:return base.copy()
    src=np.array(base,dtype=np.float32)
    src[:,:,:3]*=src[:,:,3:4]/255
    pool=puddle(src,t)
    body=collapse(src,t) if t<.59 else np.zeros_like(src)
    # The foreground lip progressively covers the face; the back stays behind.
    # Let the waterline travel up from below the chin as the ears settle.
    rise=ease((t-.37)/.225)
    cover=ease((Y-408+91*rise+3*np.sin(X*.04+15*t))/32)*ease((t-.33)/.10)
    body*=1-ease((t-.47)/.12)
    back=body+pool*(1-body[:,:,3:4]/255)
    front=pool+body*(1-pool[:,:,3:4]/255)
    result=back+(front-back)*cover[:,:,None]
    # Keep the surface opaque where the body submerges.
    wet=ease((t-.49)/.10)*ease((408-Y)/19)
    result+=(pool-result)*wet[:,:,None]*(pool[:,:,3:4]/255)
    result[:,:,:3]*=255/np.maximum(result[:,:,3:4],1)
    return Image.fromarray(np.uint8(np.clip(result+.5,0,255)))

def finish_gif(path):
    # Pillow can omit fully transparent frames after disposal 2. Explicitly
    # retain the clear interval before the standalone GIF loops.
    from PIL import GifImagePlugin
    with Image.open(path) as gif:
        palette=gif.getpalette()
        gif.seek(gif.n_frames-1)
        if gif.convert('RGBA').getbbox() is None:return
    blank=Image.new('P',(1,1),255)
    blank.putpalette(palette)
    block=b''.join(GifImagePlugin.getdata(blank,transparency=255,duration=400,disposal=2))
    data=path.read_bytes()
    assert data.endswith(b';')
    path.write_bytes(data[:-1]+block+b';')
    with Image.open(path) as gif:
        gif.seek(gif.n_frames-1)
        assert gif.convert('RGBA').getbbox() is None

def export_melt():
    base=Image.open(p.ASSETS/'loops/26.webp').convert('RGBA')
    frames=[render(base,i/56) for i in range(57)]
    path=p.ASSETS/'exits/melt.gif'
    frames[0].save(path.with_suffix('.webp'),save_all=True,append_images=frames[1:],
                   duration=40,loop=0,lossless=True,method=3)
    visible=[f for f in frames if f.getchannel('A').getextrema()[1]>=128]
    p.encode(visible,path,write_webp=False,duration=40)
    finish_gif(p.ASSETS/'exits/melt.gif')

if __name__=='__main__':
    from build_idles import smile,normalized,tail_loop
    normal=normalized(smile())
    normal.save(p.ASSETS/'idles/smile.png')
    p.encode([tail_loop(normal,i) for i in range(36)],p.ASSETS/'idles/smile.gif')
    export_melt()
