"""Bu salonun 16:9 basketbol kaydı için iki aşamalı otomatik kadraj."""
import argparse, json, math, os, random, subprocess as sp
from fractions import Fraction
from pathlib import Path
import cv2 as cv
import numpy as np

ROOT = Path(__file__).resolve().parent / 'outputs'
CENTER = np.array([640., 360.])
cv.setNumThreads(4)

def info(path):
    meta = json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(path)]))
    s = next(s for s in meta['streams'] if s['codec_type']=='video')
    if s['width']*9 != s['height']*16 or s['width']%2 or s['height']%2:
        raise ValueError("Çift piksel boyutlu 16:9 video bekleniyor.")
    return s

def decode(path,start,count,small,threads=5):
    args = ['ffmpeg','-nostdin','-v','error','-threads',str(threads),'-ss',str(start),'-i',str(path),
            '-map','0:v:0','-an','-sn','-dn','-frames:v',str(count),'-fps_mode','passthrough']
    if small:
        args += ['-filter_threads',str(min(threads,3)),'-vf','scale=1280:720:flags=bilinear','-pix_fmt','bgr24']
    else:
        args += ['-pix_fmt','yuv420p']
    return sp.Popen(args+['-threads','2','-f','rawvideo','pipe:1'],stdout=sp.PIPE,bufsize=2**20)

def motion(last,gray):
    # Oyuncular yerine duvar, tavan ve zemin üzerindeki sabit noktaları yeğle.
    if last is None:
        return [0.,0.,0.]
    pts=cv.goodFeaturesToTrack(last,300,.009,10,blockSize=5)
    if pts is None or len(pts)<12:
        return [0.,0.,0.]
    q,ok,err=cv.calcOpticalFlowPyrLK(last,gray,pts,None,winSize=(21,21),maxLevel=3)
    keep=(ok.ravel()>0)&(err.ravel()<25)
    if keep.sum()<12:
        return [0.,0.,0.]
    a=pts[keep].reshape(-1,2)*2-CENTER
    b=q[keep].reshape(-1,2)*2-CENTER
    mat,idx=cv.estimateAffinePartial2D(a,b,method=cv.RANSAC,ransacReprojThreshold=2.6)
    if mat is None or idx.sum()<10:
        return [0.,0.,0.]
    angle=math.atan2(mat[1,0],mat[0,0])
    if abs(angle)>.10 or np.linalg.norm(mat[:,2])>160:
        return [0.,0.,0.]
    return [*mat[:,2].tolist(),angle]

def verticals(gray,lsd):
    # Sahanın perspektifte eğimli yatay çizgileri yerine dikey yapı elemanları.
    lines=lsd.detect(gray)[0]
    hist=np.zeros(51)
    if lines is not None:
        for x,y,u,v in lines.reshape(-1,4):
            if abs(v-y)<18 or abs(u-x)>.46*abs(v-y) or (y+v)>550:
                continue
            a=math.degrees(math.atan((u-x)/(v-y)))
            hist[round(a)+25]+=min(abs(v-y),85)**1.35 * (1 if abs(x-320)<220 else .45)
    return hist.round(1).tolist()

def detect(model,im):
    # Sıralar ve kenar tribünleri dışında kalan geniş saha şeridi.
    left,top=64,112
    res=model.predict(im[top:624,left:1216],imgsz=1152,classes=[0,32],
                      conf=.045,iou=.55,verbose=False,device='cpu')[0]
    people,balls=[],[]
    for x,y,u,v,p,k in res.boxes.data.cpu().numpy().astype(float):
        x+=left; u+=left; y+=top; v+=top
        w,h=u-x,v-y
        cx,cy=(x+u)/2,(y+v)/2
        if k==32:
            if 3<max(w,h)<39 and .48<w/h<2 and 115<cx<1165:
                balls.append([cx,cy,p,max(w,h)])
            continue
        if not (p>.15 and 32<h<218 and .13<w/h<1.07 and 105<cx<1175
                and 225<v<615 and y>top+2):
            continue
        patch=im[int(y+.21*h):int(y+.66*h),int(x+.23*w):int(u-.23*w)]
        b,g,r=cv.split(patch.astype(np.float32))
        red=((r>56)&(r>g*1.43)&(r>b*1.15)&(g<118)).mean()
        white=((r>115)&(g>101)&(b>75)&(r-g<46)&(g-b<51)&(b-g<20)).mean()
        people.append([cx,cy,w,h,p,float(red),float(white)])
    return [np.round(x,4).tolist() for x in (people,balls)]

def color_candidates(im):
    roi=im[153:572,95:1185]
    hsv=cv.cvtColor(roi,cv.COLOR_BGR2HSV)
    mask=cv.inRange(hsv,(0,87,60),(12,238,191))
    mask=cv.morphologyEx(mask,cv.MORPH_OPEN,np.ones((3,3),np.uint8))
    n,_,stats,cent=cv.connectedComponentsWithStats(mask)
    valid=np.where((stats[:,2]>=4)&(stats[:,3]>=4)&(stats[:,2]<=24)&(stats[:,3]<=24)&
                   (stats[:,4]>=18)&(stats[:,4]>=.48*stats[:,2]*stats[:,3]))[0]
    result=[]
    for j in valid:
        x,y,w,h,area=map(int,stats[j])
        if min(w,h)<.62*max(w,h) or x<12 or y<12: continue
        a,b=cent[j]
        # Renk ve şekil, topun arka planla arasındaki renk farkı.
        block=roi[y-5:y+h+5,x-5:x+w+5].astype(np.float32)
        red=block[:,:,2]-block[:,:,1]
        diff=red[6:h+4,6:w+4].mean()-np.mean([red[:3].mean(),red[-3:].mean(),red[:,:3].mean(),red[:,-3:].mean()])
        if diff>=12:
            result.append([round(a+95,1),round(b+153,1),round(float(diff),2),(w+h)/2])
    return result

def blur(x,sigma):
    k=max(1,round(sigma*3))
    w=np.exp(-.5*(np.arange(-k,k+1)/sigma)**2)
    return np.convolve(np.pad(x,k,mode='edge'),w/w.sum(),'valid')

def rotate(x,y,a):
    c,s=np.cos(a),np.sin(a)
    return c*x-s*y,s*x+c*y

def quant(x,w,q):
    j=np.argsort(x)
    c=np.cumsum(w[j])-.5*w[j]
    return np.interp(q,c/w.sum(),x[j])

def roll(rows,theta,fps):
    samples=np.arange(0,len(rows),6)
    tilt=[]
    for i in samples:
        h=np.array(rows[i][2])
        # Uç değerleri bastır, salonun farklı bölümlerindeki perspektifi ortala.
        if h.sum()<120:
            tilt.append(np.nan)
        else:
            q=np.average(np.arange(-25,26),weights=h)
            mid=quant(np.arange(-25,26),h,.5)
            tilt.append(.57*q+.43*mid)
    valid=np.isfinite(tilt)
    raw=np.interp(np.arange(len(rows)),samples[valid],np.deg2rad(tilt)[valid]) if valid.any() else np.zeros(len(rows))
    return np.clip(.74*blur(raw+theta,1.35*fps)+.26*blur(theta,.5*fps)-theta,-.34,.34)

def flight(rows,i,shift):
    # Kamera hareketi çıkarıldıktan sonra üç örnekte tutarlı bir hız ara.
    if i<2 or i+2>=len(rows) or not rows[i][3]: return []
    def nearby(j):
        a=np.asarray(rows[j][3],float).reshape(-1,4)
        a[:,:2]+=shift[i]-shift[j]
        return a
    prev,nxt=nearby(i-2),nearby(i+2)
    if not len(prev) or not len(nxt): return []
    out=[]
    for x,y,contrast,d in rows[i][3]:
        if d<5.5 or d>18 or not (155<x<1125 and 195<y<510): continue
        delta=[x,y]-prev[:,:2]
        speed=np.linalg.norm(delta,axis=1)
        mask=(speed>10)&(speed<53)&(np.abs(prev[:,3]-d)<4)
        if not mask.any(): continue
        dist=np.linalg.norm(delta[mask,None,:]+[x,y]-nxt[None,:,:2],axis=2)
        dist[:,np.abs(nxt[:,3]-d)>4]=100
        if dist.min()<4.4:
            out.append([x,y,.5-.028*dist.min(),d])
    return out

def plan(rows,fps,max_zoom=2.0):
    n=len(rows)
    frames=np.arange(n)
    m=np.array([row[0] for row in rows])
    theta=np.cumsum(m[:,2])
    a=roll(rows,theta,fps)
    # Sabit salon koordinatlarında ileri ve geri bakarak yumuşat.
    sx,sy=rotate(m[:,0],m[:,1],-theta)
    sx,sy=np.cumsum(sx),np.cumsum(sy)
    shift=np.cumsum(m[:,:2],axis=0)
    obs=[]
    for i in range(0,n,6):
        people,balls=rows[i][1]
        if len(people)<2: continue
        x,y,w,h,conf,red,white=np.array(people).T
        # Bu maçın bordo ve açık formaları. Tek başına renk yeterli değil.
        uniform=np.maximum(red/.38,white/.44)
        plausible=(conf>.21)&(h>40)&(h<175)&(x>138)&(x<1142)&(uniform>.43)
        if plausible.sum()<2: continue
        size=np.median(h[plausible])
        good=plausible&(h<min(183,1.93*size))&(h>max(44,.62*size))
        if good.sum()<2: continue
        x,y,h,conf,uniform,w=[v[good] for v in (x,y,h,conf,uniform,w)]
        # Kenarlara, oturanlara ve oyuncu kümesinden kopuk kişilere düşük ağırlık.
        wt=np.sqrt(conf)*np.minimum(1,uniform)**1.6
        wt*=np.clip((560-abs(x-640))/190,.08,1)*np.clip((1.02-w/h)*2,.25,1)
        wt*=np.clip((h/size-.55)*3,.15,1)
        density=np.exp(-.5*((x[:,None]-x)/166)**2)@wt
        wt*=.37+.63*density/density.max()
        # Uzun süre aynı yerde kalan kenar görevlileri ve yedekler.
        still=np.zeros_like(wt)
        for j in (i-24,i+24):
            if 0<=j<n and rows[j][1][0]:
                prev=np.asarray(rows[j][1][0])
                ax,ay=rotate(prev[:,0]-640,prev[:,1]-360,-theta[j])
                ax,ay=rotate(ax+sx[i]-sx[j],ay+sy[i]-sy[j],theta[i])
                dist=np.hypot(x[:,None]-640-ax,y[:,None]-360-ay)
                still+=np.any((dist<8)&(abs(h[:,None]-prev[:,3])<10),axis=1)
        wt*=np.where(still>=2,.47,1.)
        if wt.sum()<.42: continue
        xl,yl=rotate(x-640,y-360,a[i])
        lo,hi=quant(xl,wt,[.055,.945])
        x0=.68*np.average(xl,weights=wt)+.32*(lo+hi)*.5
        y0=quant(yl,wt,.5)-min(47,.48*size)
        # Şut ve paslar için üstte, koşu için yanlarda pay bırak.
        span=hi-lo
        height=quant(h,wt,.85)
        candidates=list(balls)
        for j in range(max(0,i-2),min(n,i+3),2):
            candidates.extend(flight(rows,j,shift))
        best=0
        for bx,by,p,d in candidates:
            if p<.26 or not (.055*size<d<.32*size): continue
            tx,ty=rotate(bx-640,by-360,a[i])
            if not (lo-148<tx<hi+148 and y0-2.05*size<ty<y0+1.04*size): continue
            if np.min(np.hypot(xl-tx,yl-ty))>max(160,2.5*size): continue
            score=p*(1 if ty<y0+.45*size else .73)
            if score>best: best,bestx,besty=score,tx,ty
        if best:
            x0+=min(.48,best*.85)*np.clip(bestx-x0,-230,230)
            y0+=.28*min(0,besty-y0)
            span=max(span,2*abs(bestx-x0)+40)
        # Ölçümler arasında kısa süreli kayıplarda son güvenilir plana dön.
        px,py=rotate(x0,y0,-a[i]-theta[i])
        width=max(1280./max_zoom,span+175,5.35*height)
        obs.append([i,px-sx[i],py-sy[i],min(width,1000)])
    if not obs: raise RuntimeError("Bu aralıkta oyuncu grubu bulunamadı.")
    ids,xx,yy,ww=np.asarray(obs).T
    def interp(v): return np.interp(frames,ids,v)
    # Kamera çevrilirken geçişi biraz genişlet. Tek karelik sıçramalar zoom yapmasın.
    cx=blur(interp(xx),fps*.57)
    cy=blur(interp(yy),fps*.58)
    speed=np.hypot(np.gradient(cx),np.gradient(cy))*fps
    width=blur(interp(ww)+np.clip((speed-56)*.80,0,156),fps*.86)
    dx,dy=rotate(cx+sx,cy+sy,theta)
    c,s=np.abs(np.cos(a)),np.abs(np.sin(a))
    fx,fy=c+.5625*s,s+.5625*c
    width=np.minimum(width,np.minimum(1274/fx,714/fy))
    # Her köşe kaynak içinde kalır. Dönüşten kaynaklı siyah kenar oluşmaz.
    bx,by=637-width*fx/2,357-width*fy/2
    x=640+np.clip(dx,-bx,bx)
    y=360+np.clip(dy,-by,by)
    return np.stack([x,y,width,a],axis=1)

def transform(item,source_width,output_width):
    x,y,width,angle=item
    k=source_width/1280
    ratio=width*k/output_width
    c,s=ratio*np.cos(angle),ratio*np.sin(angle)
    M=np.array([[c,s],[-s,c]])
    origin=np.array([x,y])*k-.5-M@(np.array([output_width,output_width*9/16])*.5-.5)
    return np.column_stack([M,origin])
