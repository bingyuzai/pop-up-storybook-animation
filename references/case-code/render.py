import os, math, subprocess, wave, sys, time
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import imageio_ffmpeg

ROOT=Path(__file__).resolve().parent
OUT=ROOT.parent/'outputs'
OUT.mkdir(exist_ok=True)
W,H=1600,900
FPS=24
DURATION=60
FONT='C:/Windows/Fonts/msyh.ttc'
BOLD='C:/Windows/Fonts/msyhbd.ttc'
SCENES=['forest.png','clouds.png','ocean.png','park.png']
for f in ['hero.png','moon.png','fish.png']+SCENES:
    if not (ROOT/f).exists(): raise SystemExit(f'Missing {ROOT/f}')

def cover(img,size):
    tw,th=size; h,w=img.shape[:2]; s=max(tw/w,th/h)
    a=cv2.resize(img,(round(w*s),round(h*s)),interpolation=cv2.INTER_AREA)
    y=(a.shape[0]-th)//2; x=(a.shape[1]-tw)//2
    return a[y:y+th,x:x+tw].copy()

def label(text, size, color=(255,250,231,255), stroke=0):
    font=ImageFont.truetype(BOLD if size>=37 else FONT,size)
    l,t,r,b=font.getbbox(text,stroke_width=stroke)
    im=Image.new('RGBA',(r-l+24,b-t+18),(0,0,0,0)); d=ImageDraw.Draw(im)
    d.text((12-l,9-t),text,font=font,fill=color,stroke_width=stroke,stroke_fill=(55,37,30,230))
    return cv2.cvtColor(np.array(im),cv2.COLOR_RGBA2BGRA)

def over(dst,src,x,y,opacity=1.):
    x=int(x); y=int(y); h,w=src.shape[:2]; x0=max(0,x); y0=max(0,y); x1=min(dst.shape[1],x+w); y1=min(dst.shape[0],y+h)
    if x1<=x0 or y1<=y0: return
    crop=src[y0-y:y1-y,x0-x:x1-x]
    a=crop[:,:,3:4].astype(np.float32)*(opacity/255.)
    dst[y0:y1,x0:x1]=(crop[:,:,:3]*a+dst[y0:y1,x0:x1]*(1-a)).astype(np.uint8)

def put_text(dst,img,cx,y): over(dst,img,cx-img.shape[1]//2,y)

def soft_bg():
    y,x=np.indices((H,W)); d=np.sqrt(((x-W*.50)/(W*.73))**2+((y-H*.47)/(H*.74))**2)
    base=np.empty((H,W,3),np.uint8)
    for c,(center,edge) in enumerate([(72,31),(95,48),(112,61)]): base[:,:,c]=np.clip(center-(center-edge)*d,0,255)
    return base

base=soft_bg()
# A dimensional book with thick cover, layered page edges, gutter and cast shadow.
cv2.ellipse(base,(800,766),(677,78),0,0,360,(27,35,43),-1,cv2.LINE_AA)
cv2.fillPoly(base,[np.array([[135,182],[1462,182],[1513,743],[89,743]],np.int32)],(48,66,112),cv2.LINE_AA)
cv2.fillPoly(base,[np.array([[112,714],[1488,714],[1463,767],[137,767]],np.int32)],(64,83,131),cv2.LINE_AA)
for i in range(9):
    cv2.line(base,(145,728+i*3),(1455,728+i*3),(148+i*4,180+i*4,207+i*3),1,cv2.LINE_AA)
cv2.fillPoly(base,[np.array([[145,185],[1455,185],[1482,725],[118,725]],np.int32)],(191,221,239),cv2.LINE_AA)
cv2.line(base,(800,191),(800,726),(163,190,205),4,cv2.LINE_AA)
cv2.line(base,(806,191),(806,726),(227,239,245),2,cv2.LINE_AA)
# Stage backdrop is inset within the open book with shadow and an illustrated paper border.
stage=(181,206,1238,464)
sx,sy,sw,sh=stage
cv2.rectangle(base,(sx-12,sy-9),(sx+sw+13,sy+sh+13),(96,123,144),-1,cv2.LINE_AA)
cv2.rectangle(base,(sx-7,sy-7),(sx+sw+7,sy+sh+7),(221,235,243),-1,cv2.LINE_AA)
scenes=[]
for f in SCENES:
    im=cv2.imread(str(ROOT/f),cv2.IMREAD_COLOR)
    if im is None: raise RuntimeError(f)
    scenes.append(cover(im,(sw,sh)))
hero=cv2.imread(str(ROOT/'hero.png'),cv2.IMREAD_UNCHANGED)
if hero is None or hero.shape[2]!=4: raise RuntimeError('hero needs transparent PNG')
# Trim transparent image to the hero's silhouette.
ys,xs=np.where(hero[:,:,3]>8); hero=hero[ys.min():ys.max()+1,xs.min():xs.max()+1]
hero=cv2.resize(hero,(round(hero.shape[1]*250/hero.shape[0]),250),interpolation=cv2.INTER_AREA)
def sprite_load(name,height):
    im=cv2.imread(str(ROOT/name),cv2.IMREAD_UNCHANGED)
    if im is None or im.shape[2]!=4: raise RuntimeError(name+' needs transparency')
    ys,xs=np.where(im[:,:,3]>8); im=im[ys.min():ys.max()+1,xs.min():xs.max()+1]
    return cv2.resize(im,(round(im.shape[1]*height/im.shape[0]),height),interpolation=cv2.INTER_AREA)
moon=sprite_load('moon.png',155)
fish=sprite_load('fish.png',115)

subtitles=[
 (0,5,'小邮差和逃跑的月亮'),
 (5,10,'小刺猬收到一封信：收件人，月亮。'),
 (10,14,'它背起邮包，出发！'),
 (14,20,'月亮坐上了云朵火车？'),
 (20,27,'等等，星星也要搭便车！'),
 (27,33,'月亮掉进了海里！'),
 (33,40,'捞起来一看……原来是一条圆脸鱼。'),
 (40,47,'追到游乐园，月亮正在坐摩天轮。'),
 (47,53,'阿嚏！星星撒了一地。'),
 (53,57,'信里写着：今晚早点回家。'),
 (57,60,'月亮笑了，小邮差也回家啦。')]
text_cache={s:label(s,36 if i else 46,stroke=2) for i,(_,_,s) in enumerate(subtitles)}
chapter=[label(x,22,(81,78,95,255)) for x in ['01   森林邮局','02   云朵车站','03   海底奇遇','04   月亮游乐园']]

def audio():
    sr=22050; dur=DURATION; tt=np.arange(sr*dur)/sr; sig=np.zeros(len(tt),np.float32)
    # Light original music: plucked celesta melody over warm sustained chord tones.
    melody=[72,76,79,76,74,77,81,77,72,76,79,84,83,79,76,74,69,72,76,72,71,74,79,74,72,76,79,76,74,72,67,71]
    beat=.375
    for i,start in enumerate(np.arange(0,dur,beat)):
        note=melody[i%len(melody)]; hz=440*2**((note-69)/12); n=min(int(sr*.75),len(sig)-int(start*sr)); q=np.arange(n)/sr
        tone=(np.sin(2*np.pi*hz*q)+.26*np.sin(2*np.pi*hz*2*q)+.09*np.sin(2*np.pi*hz*3*q))*np.exp(-q*5.2)
        sig[int(start*sr):int(start*sr)+n]+=tone*.075
    chords=[[48,55,60],[53,57,60],[45,52,60],[43,50,59]]
    for i,start in enumerate(np.arange(0,dur,3.0)):
        n=min(int(sr*2.9),len(sig)-int(start*sr)); q=np.arange(n)/sr
        env=np.minimum(q*2,1)*np.minimum((2.9-q)*2,1)
        for note in chords[i%4]: sig[int(start*sr):int(start*sr)+n]+=.019*np.sin(2*np.pi*(440*2**((note-69)/12))*q)*env
    rng=np.random.default_rng(4)
    for start in [13,26,39,52]:
        n=int(sr*1.1); q=np.arange(n)/sr; noise=rng.normal(0,1,n); noise=np.convolve(noise,np.ones(25)/25,'same')
        sig[int(start*sr):int(start*sr)+n]+=(noise*np.sin(np.pi*q/1.1)**2*.11).astype(np.float32)
    fade=np.minimum(1,tt/1.2)*np.minimum(1,(dur-tt)/2); sig=np.clip(sig*fade,-.95,.95)
    with wave.open(str(ROOT/'soundtrack.wav'),'wb') as f:
        f.setparams((1,2,sr,0,'NONE','not compressed')); f.writeframes((sig*32767).astype('<i2').tobytes())

def place_hero(frame,t,scene):
    local=t-[0,14,27,40][scene]
    x=245+min(local*56,820)
    bounce=abs(math.sin(t*7.7))*13
    angle=math.sin(t*7.7)*4.7
    if 7.5<t<9.0: angle+=30*math.sin((t-7.5)/1.5*math.pi)
    if 47<t<49: angle+=14*math.sin((t-47)*12)
    scale=1+.025*math.sin(t*7.7)
    M=cv2.getRotationMatrix2D((hero.shape[1]/2,hero.shape[0]/2),angle,scale)
    sprite=cv2.warpAffine(hero,M,(hero.shape[1],hero.shape[0]),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT,borderValue=(0,0,0,0))
    y=sy+sh-213-bounce
    cv2.ellipse(frame,(int(x+hero.shape[1]/2),sy+sh-2),(95,16),0,0,360,(55,67,64),-1,cv2.LINE_AA)
    over(frame,sprite,x,y)

def place_cast(frame,t,scene):
    if scene in (1,3):
        local=t-(14 if scene==1 else 40)
        x=(sx+sw-260 if scene==3 else sx+sw-180-min(local*25,260))
        y=sy+45+14*math.sin(t*1.8)
        angle=math.sin(t*2)*5
        if 46.8<t<49.0: angle+=18*math.sin((t-46.8)*16)
        M=cv2.getRotationMatrix2D((moon.shape[1]/2,moon.shape[0]/2),angle,1)
        obj=cv2.warpAffine(moon,M,(moon.shape[1],moon.shape[0]),borderValue=(0,0,0,0))
        over(frame,obj,x,y)
    if scene==2 and t>32:
        x=sx+sw-300-80*math.sin((t-32)*.6)
        y=sy+sh-190+15*math.sin(t*2)
        over(frame,fish,x,y)
        for j in range(4):
            bx=int(x-20-j*22); by=int(y+35-((t*25+j*18)%80))
            cv2.circle(frame,(bx,by),4+j,(222,235,190),2,cv2.LINE_AA)

def render(t):
    frame=base.copy()
    scene=0 if t<14 else 1 if t<27 else 2 if t<40 else 3
    frame[sy:sy+sh,sx:sx+sw]=scenes[scene]
    place_cast(frame,t,scene)
    # Tiny floating particles give the papercut stage ongoing life.
    for j in range(12):
        px=int(sx+40+((j*107+t*(8+j%3))%(sw-80)))
        py=int(sy+30+(j*53+11*math.sin(t*1.3+j))%(sh*.55))
        cv2.circle(frame,(px,py),2+(j%2),(195,230,248),-1,cv2.LINE_AA)
    place_hero(frame,t,scene)
    # The previous spread folds into the spine as the next spread opens.
    for index,start in enumerate([13.0,26.0,39.0]):
        u=(t-start)/1.0
        if 0<=u<1:
            old=scenes[index]; new=scenes[index+1]
            frame[sy:sy+sh,sx:sx+sw]=new
            if u<.5:
                p=u*2; right=sx+sw; edge=int(sx+sw*(1-p));
                src=np.float32([[0,0],[sw,0],[sw,sh],[0,sh]])
                dst=np.float32([[sx,sy],[edge,sy+32*p],[edge,sy+sh-25*p],[sx,sy+sh]])
            else:
                p=(u-.5)*2; edge=int(sx+sw*p)
                src=np.float32([[0,0],[sw,0],[sw,sh],[0,sh]])
                dst=np.float32([[sx,sy],[edge,sy+32*(1-p)],[edge,sy+sh-25*(1-p)],[sx,sy+sh]])
                old=new
            m=cv2.getPerspectiveTransform(src,dst)
            card=cv2.warpPerspective(old,m,(W,H)); mask=cv2.warpPerspective(np.full((sh,sw),255,np.uint8),m,(W,H))
            frame[mask>0]=card[mask>0]
            cv2.line(frame,(edge,sy+int(32*(1-abs(2*u-1)))),(edge,sy+sh-int(25*(1-abs(2*u-1)))),(240,240,239),4,cv2.LINE_AA)
    over(frame,chapter[scene],sx+20,690)
    for a,b,s in subtitles:
        if a<=t<b:
            img=text_cache[s]; x=W//2-img.shape[1]//2; y=787
            cv2.rectangle(frame,(x-14,y+2),(x+img.shape[1]+14,y+img.shape[0]-2),(43,46,58),-1,cv2.LINE_AA)
            over(frame,img,x,y); break
    return frame

def main():
    audio()
    out=OUT/'小邮差和逃跑的月亮.mp4'
    ff=imageio_ffmpeg.get_ffmpeg_exe()
    cmd=[ff,'-y','-loglevel','error','-f','rawvideo','-vcodec','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i',str(ROOT/'soundtrack.wav'),'-vf','scale=1920:1080:flags=lanczos','-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-movflags','+faststart','-shortest',str(out)]
    p=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    start=time.time()
    for n in range(DURATION*FPS):
        frame=render(n/FPS)
        if n in [120,420,750,1050,1350]: cv2.imwrite(str(ROOT/f'preview_{n}.jpg'),frame)
        p.stdin.write(frame.tobytes())
        if n%240==0: print(f'{n}/{DURATION*FPS} frames, {time.time()-start:.1f}s',flush=True)
    p.stdin.close(); rc=p.wait()
    if rc: raise SystemExit(rc)
    print(f'Finished: {out}',flush=True)
if __name__=='__main__': main()
