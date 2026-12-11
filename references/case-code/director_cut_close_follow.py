"""Eight-spread narrative cut: independent paper scenery, character poses, timed visual gags."""
import math, subprocess, time, wave
from pathlib import Path
import numpy as np, cv2, imageio_ffmpeg
import popup_render_v2 as e

ROOT=Path(__file__).resolve().parent
OUT=ROOT.parent/'outputs'
W,H=e.W,e.H
FPS=24
# The side-facing locomotive is a separate paper element; its front points right.
e.elements[1][0]=e.load_element('cloud_train_right.png')
EDGES=[0,7.5,15,22.5,30,37.5,45,52.5,60]
PAGE_SCENES=[0,0,1,2,2,3,3,3]
TITLES=[
 '邮局收到一封信：收件人，月亮。',
 '月亮看了一眼，竟然溜走了！',
 '小刺猬追上云朵火车，纵身一跳！',
 '扑通！月亮掉进了海里。',
 '捞上来一看：原来是一条圆脸鱼！',
 '月亮跑去坐摩天轮了！',
 '小刺猬终于追上了它。',
 '原来是邀请信：今晚一起看星星！'
]
CAPS=[e.common.label(t,36,stroke=2) for t in TITLES]
pose_names=['hero_happy','hero_surprised','hero_running','hero_jump','hero_fishing','hero_deliver']
poses={n:e.load_element(n+'.png') for n in pose_names}
poses['original']=e.hero
envelope=e.load_element('envelope.png')

def smooth(x): return e.smooth(x)
def lerp(a,b,t): return a+(b-a)*smooth(t)

def shot_for(t):
    return min(7,max(i for i in range(8) if t>=EDGES[i]))

def character_x(t):
    page=shot_for(t); local=t-EDGES[page]
    if page==0: return lerp(-3.4,-2.4,local/7)
    if page==1: return lerp(-3.8,2.0,(local-1)/6)
    if page==2: return lerp(-4.4,-.7,(local-.6)/5)
    if page==3: return lerp(-3.8,-1.3,local/7)
    if page==4: return lerp(-2.5,-.6,local/6)
    if page==5: return lerp(-4,-1,(local-1)/6)
    if page==6: return lerp(-3.5,1.0,local/5)
    return 1.0

# Smooth the character track across page turns so the camera never snaps to a
# new page's starting position. The camera moves only a fraction of the subject.
camera_times=np.arange(60*FPS+1)/FPS
targets=np.array([-15*character_x(float(t)) for t in camera_times],np.float32)
sigma=FPS*1.0
radius=int(3*sigma)
grid=np.arange(-radius,radius+1,dtype=np.float32)
weights=np.exp(-.5*(grid/sigma)**2); weights/=weights.sum()
camera_track=np.convolve(np.pad(targets,(radius,radius),mode='edge'),weights,mode='valid')

def camera_at(t):
    t=max(0.,min(60.,t)); i=min(int(t*FPS),len(camera_track)-2)
    fraction=t*FPS-i
    pan=float(camera_track[i]*(1-fraction)+camera_track[i+1]*fraction)
    # Show the book through page turns, then push in on the character. The
    # character track is smoothed before it becomes a camera target.
    turn_distance=min(abs(t-edge) for edge in EDGES)
    close=smooth(turn_distance/1.65)
    zoom=1.14+.39*close
    hero_position=-pan/15
    target=800+hero_position*102+100  # leave room in front of the right-facing hero
    cx=800+(target-800)*close
    # Keep the transformed frame inside the source image.
    cx=max(W/(2*zoom),min(W-W/(2*zoom),cx))
    return cx,535.,zoom

def stage_items(page):
    # Rear scenery first, then character/action, then a restrained foreground.
    l=e.layouts[PAGE_SCENES[page]]
    if page in (0,1): return l[:6]+[l[-1]]
    if page==2: return l[:6]+[l[-1]]
    if page in (3,4): return l[:5]+[l[5],l[6]]
    return l[:3]+[l[-1]]

def leaf(img,t):
    for index,at in enumerate(EDGES[1:-1]):
        u=(t-(at-.55))/1.1
        if not 0<=u<=1: continue
        angle=math.pi*u; x=6*math.cos(angle); z=3.2*math.sin(angle)
        pts=np.float32([e.project(0,-2.5,.08),e.project(x,-2.5,z),e.project(x,2.5,z),e.project(0,2.5,.08)])
        scene=PAGE_SCENES[index if u<.5 else index+1]
        texture=e.floor_textures[scene]; h,w=texture.shape[:2]
        part=texture[:,w//2:] if u<.5 else cv2.flip(texture[:,:w//2],1)
        hh,ww=part.shape[:2]; src=np.float32([[0,0],[ww-1,0],[ww-1,hh-1],[0,hh-1]])
        x0=max(0,int(pts[:,0].min())-3); x1=min(W,int(pts[:,0].max())+3)
        y0=max(0,int(pts[:,1].min())-3); y1=min(H,int(pts[:,1].max())+3)
        if x1>x0 and y1>y0:
            mat=cv2.getPerspectiveTransform(src,pts-np.float32([x0,y0])); size=(x1-x0,y1-y0)
            p=cv2.warpPerspective(part,mat,size); mask=cv2.warpPerspective(np.full((hh,ww),255,np.uint8),mat,size)
            a=mask[:,:,None].astype(np.float32)/255; region=img[y0:y1,x0:x1]; region[:]=(p*a+region*(1-a)).astype(np.uint8)
        cv2.polylines(img,[pts.astype(np.int32)],True,(147,175,193),3,cv2.LINE_AA)

def add(items,y,fn): items.append((y,fn))

def frame_at(t):
    page=shot_for(t); scene=PAGE_SCENES[page]; local=t-EDGES[page]; dur=EDGES[page+1]-EDGES[page]
    img=e.floors[scene].copy()
    opening=smooth((local-.1)/.9)
    closing=smooth((dur-local-.25)/.9) if page<7 else 1
    visible=opening*closing
    items=[]
    for i,(idx,x,y,height) in enumerate(stage_items(page)):
        pp=smooth((local-.08-i*.07)/.9)*closing
        sway=.025*math.sin(t*2+i)
        if page==2 and idx==0: x+=lerp(-1.6,1.7,(local-1)/5); height=2.15
        if page in (3,4) and idx==0: sway+=.13*math.sin(t*2+i)
        add(items,y,lambda idx=idx,x=x,y=y,height=height,pp=pp,sway=sway: e.paste_projected(img,e.elements[scene][idx],x+sway,y,height,pp))
    # Characters have an explicit pose and a purpose in every beat.
    if page==0:
        name='hero_happy' if local<3.5 else 'hero_surprised' if local<5.3 else 'hero_deliver'
        hx=lerp(-3.4,-2.4,local/7); hy=.9; jump=0
    elif page==1:
        name='hero_surprised' if local<2 else 'hero_running'
        hx=lerp(-3.8,2.0,(local-1)/6); hy=.8; jump=.07*abs(math.sin(t*8))
    elif page==2:
        name='hero_running' if local<2.5 else 'hero_jump' if local<5.3 else 'hero_surprised'
        hx=lerp(-4.4,-.7,(local-.6)/5); hy=.85
        jump=.65*math.sin(math.pi*min(1,max(0,(local-2.5)/2.8)))
    elif page==3:
        name='hero_surprised' if local<3 else 'hero_running'
        hx=lerp(-3.8,-1.3,local/7); hy=.8; jump=0
    elif page==4:
        name='hero_fishing' if local<5.4 else 'hero_surprised'
        hx=lerp(-2.5,-.6,local/6); hy=.8; jump=0
    elif page==5:
        name='hero_surprised' if local<2 else 'hero_running'
        hx=lerp(-4,-1,(local-1)/6); hy=.9; jump=.08*abs(math.sin(t*8))
    elif page==6:
        name='hero_running' if local<4.5 else 'hero_deliver'
        hx=lerp(-3.5,1.0,local/5); hy=.8; jump=.07*abs(math.sin(t*8))
    else:
        name='hero_deliver' if local<3 else 'hero_happy'
        hx=1.0; hy=.8; jump=.07*max(0,math.sin((local-3)*4))
    tilt=.035*math.sin(t*7) if name=='hero_running' else .025*math.sin(t*3)
    add(items,hy,lambda: e.paste_projected(img,poses[name],hx,hy,1.95,visible,tilt,jump=jump))
    # A single travelling envelope is not baked into the background.
    if page==0 and local<3.5:
        x=lerp(4.4,-1.7,(local-.5)/3); y=.3; altitude=.55+.24*math.sin(local*2)
        add(items,y,lambda: e.paste_projected(img,envelope,x,y,.65,visible,.1*math.sin(t*4),False,jump=altitude))
    if page==7 and 3.0<local<5.4:
        x=lerp(1.7,3.4,(local-3.0)/2.4); y=.6
        add(items,y,lambda: e.paste_projected(img,envelope,x,y,.6,visible,.04,False,jump=.9))
    # The moon's path is the visual thread tying all eight spreads together.
    if page in (1,2,3,5,6,7):
        if page==1: mx=lerp(.7,4.7,(local-1)/5); my=.15; altitude=1.35+.1*math.sin(t*3)
        elif page==2: mx=lerp(-1.0,2.4,local/7); my=.05; altitude=1.15
        elif page==3: mx=2.5; my=.1; altitude=max(0,1.9-local*.5)
        elif page==5:
            angle=local*.8; mx=-.35+1.05*math.sin(angle); my=-.4; altitude=1.65+1.05*math.cos(angle)
        elif page==6: mx=lerp(3.7,2.7,local/6); my=.2; altitude=lerp(1.4,.2,local/6)
        else: mx=3.4; my=.3; altitude=.2+.08*math.sin(t*2)
        add(items,my,lambda: e.paste_projected(img,e.moon,mx,my,1.15 if page==5 else 1.45,visible,.07*math.sin(t*2),jump=altitude))
    if page==4:
        fx=lerp(2.3,-.05,(local-.5)/2.4); fy=.2; rise=.06+max(0,math.sin(min(1,max(0,(local-2.7)/2))*math.pi))*.18
        add(items,fy,lambda: e.paste_projected(img,e.fish,fx,fy,1.22,visible,.1*math.sin(t*5),jump=rise))
    for _,fn in sorted(items,key=lambda x:x[0]): fn()
    leaf(img,t)
    # Push in and follow gently, pulling back to show each page turn.
    cx,cy,zoom=camera_at(t)
    mat=np.float64([[zoom,0,W/2-zoom*cx],[0,zoom,470-zoom*cy]])
    img=cv2.warpAffine(img,mat,(W,H),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
    cap=CAPS[page]; x=(W-cap.shape[1])//2; y=805
    cv2.rectangle(img,(x-14,y+2),(x+cap.shape[1]+14,y+cap.shape[0]-2),(43,46,58),-1,cv2.LINE_AA)
    e.common.over(img,cap,x,y)
    return img

def soundtrack():
    path=ROOT/'soundtrack.wav'
    sr=22050; duration=60; data=np.zeros(sr*duration,np.float32); times=np.arange(sr*duration)/sr
    melody=[72,76,79,76,74,77,81,77,72,76,79,84,83,79,76,74,69,72,76,72,71,74,79,74,72,76,79,76,74,72,67,71]
    for i,start in enumerate(np.arange(0,duration,.375)):
        n=min(int(sr*.75),len(data)-int(start*sr)); q=np.arange(n)/sr; hz=440*2**((melody[i%len(melody)]-69)/12)
        data[int(start*sr):int(start*sr)+n]+=(np.sin(2*np.pi*hz*q)+.26*np.sin(4*np.pi*hz*q)+.09*np.sin(6*np.pi*hz*q))*np.exp(-q*5.2)*.075
    chords=[[48,55,60],[53,57,60],[45,52,60],[43,50,59]]
    for i,start in enumerate(np.arange(0,duration,3.0)):
        n=min(int(sr*2.9),len(data)-int(start*sr)); q=np.arange(n)/sr; env=np.minimum(q*2,1)*np.minimum((2.9-q)*2,1)
        for note in chords[i%4]: data[int(start*sr):int(start*sr)+n]+=.019*np.sin(2*np.pi*(440*2**((note-69)/12))*q)*env
    rng=np.random.default_rng(94)
    for at in EDGES[1:-1]:
        n=int(sr*.75); q=np.arange(n)/sr; noise=np.convolve(rng.normal(0,1,n),np.ones(20)/20,'same')
        i=int((at-.38)*sr); data[i:i+n]+=(noise*np.sin(math.pi*q/.75)**2*.15).astype(np.float32)
    for at in (2.1,18.0,25.0,32.8,54.8):
        n=int(sr*.6); q=np.arange(n)/sr; f0=660 if at!=25 else 220
        tone=np.sin(2*np.pi*(f0*q-140*q*q))*np.exp(-q*7)*.09
        i=int(at*sr); data[i:i+n]+=tone.astype(np.float32)
    data*=np.minimum(1,times/1.2)*np.minimum(1,(duration-times)/2)
    with wave.open(str(path),'wb') as f:
        f.setparams((1,2,sr,0,'NONE','not compressed')); f.writeframes((np.clip(data,-.98,.98)*32767).astype('<i2').tobytes())

def main():
    soundtrack(); output=OUT/'小邮差和逃跑的月亮_推近跟随版.mp4'
    ff=imageio_ffmpeg.get_ffmpeg_exe()
    cmd=[ff,'-y','-loglevel','error','-f','rawvideo','-vcodec','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i',str(ROOT/'soundtrack.wav'),'-vf','scale=1920:1080:flags=lanczos','-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-movflags','+faststart','-shortest',str(output)]
    p=subprocess.Popen(cmd,stdin=subprocess.PIPE); start=time.time()
    for n in range(60*FPS):
        img=frame_at(n/FPS)
        if n in [72,240,420,600,780,960,1140,1320]: cv2.imwrite(str(ROOT/f'director_{n}.jpg'),img)
        p.stdin.write(img.tobytes())
        if n%240==0: print(n,'/',60*FPS,'elapsed',round(time.time()-start,1),flush=True)
    p.stdin.close(); rc=p.wait()
    if rc: raise SystemExit(rc)
    print('Finished:',output,flush=True)
if __name__=='__main__': main()
