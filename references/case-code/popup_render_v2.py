import math, subprocess, time
from pathlib import Path
import cv2, numpy as np
import imageio_ffmpeg
import render as common

ROOT=Path(__file__).resolve().parent
OUT=ROOT.parent/'outputs'
W,H=1600,900
FPS=24
DURATION=60

def project(x,y,z):
    return (800+x*(100+3.7*y)+y*11, 630+y*48-z*115)

def polygon(frame,xyz,color):
    pts=np.array([project(*p) for p in xyz],np.int32)
    cv2.fillPoly(frame,[pts],color,cv2.LINE_AA)
    return pts

def book_base():
    yy,xx=np.indices((H,W)); rng=np.random.default_rng(21)
    grain=rng.normal(0,2,(H,W)); v=np.clip((yy/H)*9+np.sin(yy*.09)*2+grain, -15,20)
    img=np.empty((H,W,3),np.uint8)
    for k,c in enumerate((65,91,122)): img[:,:,k]=np.clip(c+v,0,255)
    cv2.ellipse(img,(800,782),(690,72),0,0,360,(33,43,59),-1,cv2.LINE_AA)
    # Hard cover, layered page block and open pages projected on the table.
    cover=[(-6.25,-2.7,-.22),(6.25,-2.7,-.22),(6.25,2.8,-.22),(-6.25,2.8,-.22)]
    polygon(img,cover,(52,64,114))
    for offset in [-.17,-.12,-.07]:
        polygon(img,[(-6.05,-2.57,offset),(6.05,-2.57,offset),(6.05,2.63,offset),(-6.05,2.63,offset)],(165,197,222))
    polygon(img,[(-6,-2.5,0),(0,-2.5,.03),(0,2.5,.03),(-6,2.5,0)],(208,229,241))
    polygon(img,[(0,-2.5,.03),(6,-2.5,0),(6,2.5,0),(0,2.5,.03)],(216,235,246))
    p1=tuple(map(int,project(0,-2.5,.04))); p2=tuple(map(int,project(0,2.5,.04)))
    cv2.line(img,p1,p2,(162,189,205),5,cv2.LINE_AA)
    cv2.line(img,(p1[0]+5,p1[1]),(p2[0]+5,p2[1]),(233,245,251),2,cv2.LINE_AA)
    return img

base=book_base()

def floor_frame(name):
    texture=cv2.imread(str(ROOT/name),cv2.IMREAD_COLOR)
    if texture is None: raise RuntimeError('Missing floor: '+name)
    th,tw=texture.shape[:2]
    src=np.float32([[0,0],[tw-1,0],[tw-1,th-1],[0,th-1]])
    dst=np.float32([project(-5.82,-2.32,.04),project(5.82,-2.32,.04),project(5.82,2.28,.04),project(-5.82,2.28,.04)])
    matrix=cv2.getPerspectiveTransform(src,dst)
    page=cv2.warpPerspective(texture,matrix,(W,H),flags=cv2.INTER_LINEAR)
    mask=cv2.warpPerspective(np.full((th,tw),255,np.uint8),matrix,(W,H),flags=cv2.INTER_LINEAR)
    frame=base.copy(); a=mask.astype(np.float32)[:,:,None]/255
    frame[:]=(page*a+frame*(1-a)).astype(np.uint8)
    a=tuple(map(int,project(0,-2.32,.05))); b=tuple(map(int,project(0,2.28,.05)))
    cv2.line(frame,a,b,(135,150,155),5,cv2.LINE_AA)
    cv2.line(frame,(a[0]+4,a[1]),(b[0]+4,b[1]),(222,232,237),2,cv2.LINE_AA)
    return frame

floors=[floor_frame(n) for n in ['floor_forest.png','floor_cloud.png','floor_ocean.png','floor_park.png']]
floor_textures=[cv2.imread(str(ROOT/n),cv2.IMREAD_COLOR) for n in ['floor_forest.png','floor_cloud.png','floor_ocean.png','floor_park.png']]

def trim(img):
    a=img[:,:,3]; yy,xx=np.where(a>12)
    return img[yy.min():yy.max()+1,xx.min():xx.max()+1] if len(xx) else None

def load_png(name):
    im=cv2.imread(str(ROOT/name),cv2.IMREAD_UNCHANGED)
    if im is None or len(im.shape)!=3 or im.shape[2]!=4: raise Exception('Missing transparent image: '+name)
    # Generated transparency can contain low-alpha haze outside the paper silhouette.
    if name.endswith('_sheet.png'):
        a=im[:,:,3].astype(np.float32)
        im[:,:,3]=np.clip((a-65)*255/150,0,255).astype(np.uint8)
    return im

def load_element(name):
    img=load_png(name)
    alpha=img[:,:,3].astype(np.float32)
    # Suppress semitransparent background haze from generated paper cutouts.
    img[:,:,3]=np.clip((alpha-45)*255/180,0,255).astype(np.uint8)
    img=trim(img)
    if img is None: raise RuntimeError('Empty element: '+name)
    h,w=img.shape[:2]
    if max(w,h)>900:
        scale=900/max(w,h); img=cv2.resize(img,(round(w*scale),round(h*scale)),interpolation=cv2.INTER_AREA)
    return img

elements=[[load_element(x) for x in names] for names in [
 ['forest_house.png','forest_tree.png','forest_mushrooms.png','forest_mailbox.png'],
 ['cloud_train.png','cloud_station.png','cloud_puff.png','park_stars.png'],
 ['ocean_wave.png','ocean_coral.png','ocean_shell.png'],
 ['park_wheel.png','park_tent.png','park_stars.png']]]
hero=trim(load_png('hero.png')); moon=trim(load_png('moon.png')); fish=trim(load_png('fish.png'))

def smooth(t):
    t=max(0,min(1,t)); return t*t*(3-2*t)

def paste_projected(dst,img,x,y,height,opening=1.,rotation=0,shadow=True,jump=0):
    ih,iw=img.shape[:2]; width=height*iw/ih*.85
    theta=max(.035,opening)*math.pi/2
    # Vertical card rotates about its paper hinge; every corner is projected from 3D.
    lift=height*math.sin(theta); lean=height*math.cos(theta)
    a=project(x-width/2,y,0); b=project(x+width/2,y,0)
    c=project(x+width/2,y-lean,lift); d=project(x-width/2,y-lean,lift)
    pts=np.array([d,c,b,a],np.float32)
    pts[:,1]-=jump*115
    if rotation:
        center=np.array(project(x,y,0)); cs=math.cos(rotation); sn=math.sin(rotation)
        pts=(pts-center)@np.array([[cs,sn],[-sn,cs]])+center
    if shadow:
        px,py=project(x,y+.07,.01)
        cv2.ellipse(dst,(int(px),int(py)),(max(3,int(width*32)),7),0,0,360,(120,138,143),-1,cv2.LINE_AA)
        # Small folded paper foot physically ties the upright cutout to the page.
        points=np.array([project(x-.14,y,0.03),project(x+.14,y,0.03),project(x,y+.30,0.02)],np.int32)
        cv2.fillPoly(dst,[points],(214,229,235),cv2.LINE_AA)
        cv2.polylines(dst,[points],True,(155,177,185),1,cv2.LINE_AA)
    x0=max(0,int(np.floor(pts[:,0].min()))-2); y0=max(0,int(np.floor(pts[:,1].min()))-2)
    x1=min(W,int(np.ceil(pts[:,0].max()))+2); y1=min(H,int(np.ceil(pts[:,1].max()))+2)
    if x1<=x0 or y1<=y0: return
    src=np.float32([[0,0],[iw-1,0],[iw-1,ih-1],[0,ih-1]])
    dstpts=pts-np.array([x0,y0],np.float32)
    mat=cv2.getPerspectiveTransform(src,dstpts.astype(np.float32))
    warp=cv2.warpPerspective(img,mat,(x1-x0,y1-y0),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)
    common.over(dst,warp,x0,y0)

# Each tuple is image index, x, depth on page, height. Items behind the hero are rendered first.
layouts=[
 [(1,-4.5,-1.7,3.6),(1,-2.4,-2,2.7),(0,2.4,-1.2,3.2),(2,-2.7,-.8,1.1),(2,-.2,-.5,1.25),(3,4.6,.2,1.35),(2,3.6,.8,.85),(2,-4.3,1.5,.75),(2,1.4,1.6,.7),(2,-3.2,1.4,.75)],
 [(1,-4.2,-1.6,2.7),(2,3.9,-1.6,1.6),(2,-1.8,-2,1.3),(0,-.7,-.65,2.1),(2,2.4,-.45,1.4),(2,-4.4,1.2,.8),(2,1.4,1.4,.8),(3,4.4,1.3,.85),(3,-2.8,.7,.6)],
 [(0,-3.7,-1.6,2.2),(0,3.5,-1.5,2.0),(1,-.6,-.6,1.8),(1,4.3,.1,1.4),(1,-2.8,.2,1.2),(2,-4.2,1.3,1.0),(2,3.0,1.5,.8),(2,1,1.6,.65)],
 [(0,-.4,-1.65,3.7),(1,3.6,-1.1,2.1),(1,-4.1,-1.,2.3),(2,-2,.3,.55),(2,-4.5,1.4,.55),(2,4.6,1.3,.55),(2,.6,1.5,.48)]
]
starts=[0.,14.,27.,40.]
ends=[14.,27.,40.,60.]
captions=common.subtitles
labels={s:common.label(s,36 if i else 46,stroke=2) for i,(_,_,s) in enumerate(captions)}

def page_turn(img,t):
    for index,at in enumerate([14.,27.,40.]):
        u=(t-(at-.65))/1.3
        if 0<=u<=1:
            # Hinged paper leaf passes across the spine; animated polygon and fold shadow.
            angle=math.pi*u; x=6*math.cos(angle); z=3.2*math.sin(angle)
            pts=np.float32([project(0,-2.5,.08),project(x,-2.5,z),project(x,2.5,z),project(0,2.5,.08)])
            texture=floor_textures[index if u<.5 else index+1]
            h,w=texture.shape[:2]
            leaf=texture[:,w//2:] if u<.5 else cv2.flip(texture[:,:w//2],1)
            hh,ww=leaf.shape[:2]
            src=np.float32([[0,0],[ww-1,0],[ww-1,hh-1],[0,hh-1]])
            left=max(0,int(pts[:,0].min())-3); right=min(W,int(pts[:,0].max())+3)
            top=max(0,int(pts[:,1].min())-3); bottom=min(H,int(pts[:,1].max())+3)
            if right>left and bottom>top:
                mat=cv2.getPerspectiveTransform(src,pts-np.float32([left,top]))
                piece=cv2.warpPerspective(leaf,mat,(right-left,bottom-top))
                mask=cv2.warpPerspective(np.full((hh,ww),255,np.uint8),mat,(right-left,bottom-top))
                area=img[top:bottom,left:right]; a=mask[:,:,None].astype(np.float32)/255
                area[:]=(piece*a+area*(1-a)).astype(np.uint8)
            cv2.polylines(img,[pts.astype(np.int32)],True,(147,175,193),3,cv2.LINE_AA)

def frame_at(t):
    scene=max(i for i in range(4) if t>=starts[i]); local=t-starts[scene]; remain=ends[scene]-t
    img=floors[scene].copy()
    intro=smooth((local-.18)/1.5); outro=smooth((remain-.32)/1.25) if scene<3 else 1
    sprites=elements[scene]
    items=[]
    for i,(idx,x,y,height) in enumerate(layouts[scene]):
        # Staggered folding makes separate paper pieces rise one after another.
        phase=smooth((local-.10-i*.10)/1.25)*outro
        wobble=.025*math.sin(t*1.9+i)
        if scene==1 and idx==0: wobble+=max(0,min(1,(local-2)/8))*1.0
        if scene==2 and idx==0: wobble+=.12*math.sin(t*1.8+i)
        items.append((y,lambda idx=idx,x=x,y=y,height=height,phase=phase,wobble=wobble: paste_projected(img,sprites[idx],x+wobble,y,height,phase)))
    hx=-4.6+min(max(local-1,0)*.53,7.7)
    hy=.65+abs(math.sin(t*7.5))*.09
    hero_angle=.04*math.sin(t*7.5)
    if 7.8<t<9.0: hero_angle+=.3*math.sin((t-7.8)/1.2*math.pi)
    jump=0
    for jt in [8.,21.,35.,48.]:
        if jt<=t<jt+1: jump=.45*math.sin((t-jt)*math.pi)
    items.append((hy,lambda: paste_projected(img,hero,hx,hy,1.85,intro*outro,hero_angle,jump=jump)))
    if scene in (1,3):
        mx=(2.5 if scene==3 else 3.0)+math.sin(t*1.1)*.17
        my=.8 if scene==3 else -.15
        items.append((my,lambda: paste_projected(img,moon,mx,my,1.55 if scene==3 else 1.35,intro*outro,.07*math.sin(t*2))))
    if scene==2 and local>4:
        fx=2.5+math.sin(t*1.1)*.5
        items.append((.3,lambda: paste_projected(img,fish,fx,.3,1.2,smooth((local-4)*2)*outro,.06*math.sin(t*4))))
    if scene==2 and local<4:
        # Moon dips behind the waves before the fish appears.
        progress=min(1,local/3.5)
        items.append((-.25,lambda: paste_projected(img,moon,2.3,-.25,1.35,intro*outro,.13*math.sin(t*3),jump=.9*(1-progress))))
    for _,fn in sorted(items,key=lambda a:a[0]): fn()
    page_turn(img,t)
    for a,b,s in captions:
        if a<=t<b:
            cap=labels[s]; x=(W-cap.shape[1])//2; y=805
            cv2.rectangle(img,(x-14,y+2),(x+cap.shape[1]+14,y+cap.shape[0]-2),(43,46,58),-1,cv2.LINE_AA)
            common.over(img,cap,x,y); break
    return img

def main():
    common.audio()
    ff=imageio_ffmpeg.get_ffmpeg_exe(); output=OUT/'小邮差和逃跑的月亮_场景加强版.mp4'
    cmd=[ff,'-y','-loglevel','error','-f','rawvideo','-vcodec','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i',str(ROOT/'soundtrack.wav'),'-vf','scale=1920:1080:flags=lanczos','-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-movflags','+faststart','-shortest',str(output)]
    p=subprocess.Popen(cmd,stdin=subprocess.PIPE); start=time.time()
    for n in range(DURATION*FPS):
        img=frame_at(n/FPS)
        if n in [120,420,750,1050,1350]: cv2.imwrite(str(ROOT/f'popup_preview_{n}.jpg'),img)
        p.stdin.write(img.tobytes())
        if n%120==0: print(f'{n}/{DURATION*FPS} frames, {time.time()-start:.1f}s',flush=True)
    p.stdin.close(); rc=p.wait()
    if rc: raise SystemExit(rc)
    print('Finished:',output,flush=True)

if __name__=='__main__': main()
