# Worked example (frontispiece restoration): no-model photo clean. Set REINK_IN_DIR / REINK_OUT_DIR or adapt paths.
# v3 (same day, author notes): descreened (median + 2x bilateral, plus a strong blur on light skin tones only,
# because the screen here is irregular, not a regular grid, so an FFT notch finds no peaks), crisper tone curve,
# hand-drawn shoulder polygon unioned into the mask (the coat is the same gray as the paper, so a threshold mask
# fades it), shoulders held to a gray floor (<=230) with a soft lower edge. Run: python3 photo-clean-example.py [v1|v3|v4]
import os
import sys
VER=sys.argv[1] if len(sys.argv)>1 else "v3"

import numpy as np
from PIL import Image, ImageFilter, ImageDraw
from scipy import ndimage as ndi
D=os.environ.get("REINK_OUT_DIR", "./out/")
K=os.environ.get("REINK_IN_DIR", "./in/")
ph=Image.open(K+"n-001.png").convert("L")
a=np.array(ph).astype(float)
a=a[14:1008,10:950]   # crop scan border strips
H,W=a.shape
yy=np.arange(H)[:,None]
blur=ndi.gaussian_filter(a,5)
mask=blur<196
mask=ndi.binary_closing(mask,iterations=6)
mask=ndi.binary_fill_holes(mask)
lab,n=ndi.label(mask);sizes=ndi.sum(mask,lab,range(1,n+1));mask=lab==(1+np.argmax(sizes))
mask=ndi.binary_opening(mask,iterations=3)
if VER=="v4":
    # v1 tone curve + gentle face descreen + shoulders extended with a soft vignette (no cap, no slab)
    def bil(img,r,ss,sr):
        pd=np.pad(img,r,mode="reflect");num=np.zeros_like(img);den=np.zeros_like(img)
        for dy in range(-r,r+1):
            for dx in range(-r,r+1):
                q=pd[r+dy:r+dy+H,r+dx:r+dx+W]
                w=np.exp(-(dx*dx+dy*dy)/(2*ss*ss))*np.exp(-((q-img)**2)/(2*sr*sr))
                num+=w*q;den+=w
        return num/den
    xx=np.arange(W)[None,:]
    face=np.clip(1-(((xx-455)/175)**2+((yy-430)/215)**2),0,1)   # ellipse over the face
    face=ndi.gaussian_filter((face>0).astype(float),14)
    d=bil(ndi.gaussian_filter(ndi.median_filter(a,3),1.2),5,2.5,16)
    a2=a*(1-face)+d*face
    poly=Image.new("L",(W,H),0)
    ImageDraw.Draw(poly).polygon([(330,640),(230,715),(185,770),(170,850),(175,930),(195,975),(720,975),(830,975),(868,930),(872,850),(855,780),(800,700),(700,640)],fill=255)
    mask=mask|(np.array(poly)>0)
    mask=ndi.binary_dilation(mask,iterations=14)
    soft=ndi.gaussian_filter(mask.astype(float),5)
    # vignette: coat fades from y=780 to white by y=985, and in from the flanks
    vy=1-np.clip((yy-780)/205,0,1); vy=vy*vy*(3-2*vy)
    vx=np.clip(np.minimum(xx-150,890-xx)/90,0,1); vx=vx*vx*(3-2*vx)
    lower=np.clip((yy-620)/80,0,1)
    soft=soft*(1-lower*(1-vy*vx))
    wy=np.clip((yy-620)/90,0,1); wy=wy*wy*(3-2*wy)
    WP=222+(275-222)*wy   # coat keeps darker/textured
    x=np.clip((a2-35)/(WP-35),0,1)**1.1
    x=x*x*(3-2*x)*0.35+x*0.65
    t=x*255; ul=(2,60)
elif VER=="v1":
    mask=ndi.binary_dilation(mask,iterations=14)
    soft=ndi.gaussian_filter(mask.astype(float),5)
    x=np.clip((a-35)/(222-35),0,1)**1.1
    x=x*x*(3-2*x)*0.35+x*0.65
    t=x*255; ul=(2,60)
else:
    def bil(img,r,ss,sr):
        p=np.pad(img,r,mode="reflect");num=np.zeros_like(img);den=np.zeros_like(img)
        for dy in range(-r,r+1):
            for dx in range(-r,r+1):
                s=p[r+dy:r+dy+H,r+dx:r+dx+W]
                w=np.exp(-(dx*dx+dy*dy)/(2*ss*ss))*np.exp(-((s-img)**2)/(2*sr*sr))
                num+=w*s;den+=w
        return num/den
    d=bil(ndi.gaussian_filter(ndi.median_filter(a,3),1.0),6,3.0,22)
    d=bil(d,6,3.0,22)
    wb=np.clip((d-150)/30,0,1)*(1-np.clip((yy-600)/60,0,1))   # heavy blur on light skin tones only, above the collar
    d=d*(1-wb)+ndi.gaussian_filter(d,5.0)*wb
    poly=Image.new("L",(W,H),0)
    ImageDraw.Draw(poly).polygon([(330,640),(230,715),(185,770),(170,850),(175,930),(195,975),(720,975),(830,975),(868,930),(872,850),(855,780),(800,700),(700,640)],fill=255)
    mask=mask|(np.array(poly)>0)
    mask=ndi.binary_dilation(mask,iterations=10)
    soft=ndi.gaussian_filter(mask.astype(float),4)*np.clip((985-yy)/14,0,1)   # clean lower edge
    wy=np.clip((yy-620)/90,0,1); wy=wy*wy*(3-2*wy)
    BP=55; WP=209+(236-209)*wy       # face white point 209, shoulders 236
    x=np.clip((d-BP)/(WP-BP),0,1)**(0.92+0.08*wy)
    x=x*x*(3-2*x)*0.35+x*0.65
    t=x*255
    t=t-wy*np.clip(t-230,0,None)     # shoulders never reach paper white
    ul=(2.5,110)
print("mask frac",mask.mean())
out=t*soft+255*(1-soft)
ph2=Image.fromarray(np.clip(out,0,255).astype(np.uint8)).resize((W*2,H*2),Image.LANCZOS)
ph2=ph2.filter(ImageFilter.UnsharpMask(radius=ul[0],percent=ul[1],threshold=2))
hi,lo=(248,8) if VER in("v1","v4") else (244,10)
pa=np.array(ph2); pa[pa>=hi]=255; pa[pa<=lo]=0   # true black/white points
# signature from 600dpi bilevel layer
s=np.array(Image.open(K+"n-000.png").convert("L"))[3600:4450,1100:3200]<128
lab,n=ndi.label(ndi.binary_dilation(s,iterations=6));sizes=ndi.sum(s,lab,range(1,n+1));keep=np.isin(lab,[k+1 for k,z in enumerate(sizes) if z>1500]);s=s&keep
ys,xs=np.where(s);s=s[ys.min():ys.max()+1,xs.min():xs.max()+1]
print("sig",s.shape)
sig=Image.fromarray(np.where(s,0,255).astype(np.uint8))
pw=pa.shape[1]
sw=int(pw*0.8);sh=int(sig.height*sw/sig.width)
sig=sig.resize((sw,sh),Image.LANCZOS)
sg=np.array(sig);sg=np.where(sg<140,0,255).astype(np.uint8)
pad=int(pw*0.06);gap=int(pw*0.12)
CW=pw+2*pad;CH=pad+pa.shape[0]+gap+sh+pad
canvas=np.full((CH,CW),255,np.uint8)
canvas[pad:pad+pa.shape[0],pad:pad+pw]=pa
sx=pad+(pw-sw)//2
canvas[pad+pa.shape[0]+gap:pad+pa.shape[0]+gap+sh,sx:sx+sw]=sg
Image.fromarray(canvas).save(D+VER+"-clean.png",dpi=(600,600))
print(canvas.shape,"bg255 frac",(canvas==255).mean(),"sig unique",np.unique(sg))
