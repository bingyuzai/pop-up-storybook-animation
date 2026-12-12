#!/usr/bin/env python3
"""Render a manifest-driven 2.5D paper storybook; see references/renderer.md."""
import argparse, bisect, json, math, subprocess, sys
from pathlib import Path
import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1600, 900

def ease(x):
    x=max(0.,min(1.,float(x)))
    return x*x*(3-2*x)

def proj(x,y,z):
    return (800+x*(100+3.7*y)+y*11,630+y*48-z*115)

def alpha_over(dst, src, x, y):
    x,y=int(x),int(y); h,w=src.shape[:2]
    x0,y0=max(0,x),max(0,y); x1,y1=min(dst.shape[1],x+w),min(dst.shape[0],y+h)
    if x1<=x0 or y1<=y0: return
    cut=src[y0-y:y1-y,x0-x:x1-x]; a=cut[:,:,3:4].astype(np.float32)/255
    dst[y0:y1,x0:x1]=(cut[:,:,:3]*a+dst[y0:y1,x0:x1]*(1-a)).astype(np.uint8)

def polygon(img, coords, color):
    pts=np.array([proj(*p) for p in coords],np.int32)
    cv2.fillPoly(img,[pts],color,cv2.LINE_AA)
    return pts

def book_base():
    y,x=np.indices((H,W)); img=np.empty((H,W,3),np.uint8)
    grain=np.sin(y*.09)*2+(y/H)*9
    for i,c in enumerate((65,91,122)): img[:,:,i]=np.clip(c+grain,0,255)
    cv2.ellipse(img,(800,782),(690,72),0,0,360,(33,43,59),-1,cv2.LINE_AA)
    polygon(img,[(-6.25,-2.7,-.22),(6.25,-2.7,-.22),(6.25,2.8,-.22),(-6.25,2.8,-.22)],(52,64,114))
    for z in (-.17,-.12,-.07):
        polygon(img,[(-6.05,-2.57,z),(6.05,-2.57,z),(6.05,2.63,z),(-6.05,2.63,z)],(165,197,222))
    polygon(img,[(-6,-2.5,0),(0,-2.5,.03),(0,2.5,.03),(-6,2.5,0)],(208,229,241))
    polygon(img,[(0,-2.5,.03),(6,-2.5,0),(6,2.5,0),(0,2.5,.03)],(216,235,246))
    return img

def texture_page(base, texture):
    h,w=texture.shape[:2]
    src=np.float32([[0,0],[w-1,0],[w-1,h-1],[0,h-1]])
    dst=np.float32([proj(-5.82,-2.32,.04),proj(5.82,-2.32,.04),proj(5.82,2.28,.04),proj(-5.82,2.28,.04)])
    m=cv2.getPerspectiveTransform(src,dst)
    layer=cv2.warpPerspective(texture,m,(W,H)); mask=cv2.warpPerspective(np.full((h,w),255,np.uint8),m,(W,H))
    a=mask[:,:,None].astype(np.float32)/255; frame=(layer*a+base*(1-a)).astype(np.uint8)
    p=tuple(map(int,proj(0,-2.32,.05))); q=tuple(map(int,proj(0,2.28,.05)))
    cv2.line(frame,p,q,(135,150,155),5,cv2.LINE_AA)
    cv2.line(frame,(p[0]+4,p[1]),(q[0]+4,q[1]),(222,232,237),2,cv2.LINE_AA)
    return frame

def soft_shadow(dst,x,y,width,jump):
    """Blend a soft contact shadow with the page rather than painting a gray disc."""
    px,py=proj(x,y+.07,.01)
    radius=max(5,int(width*32)); spread=12
    x0=max(0,int(px)-radius-spread); x1=min(W,int(px)+radius+spread+1)
    y0=max(0,int(py)-20); y1=min(H,int(py)+21)
    if x1<=x0 or y1<=y0: return
    mask=np.zeros((y1-y0,x1-x0),np.uint8)
    cv2.ellipse(mask,(int(px)-x0,int(py)-y0),(radius,6),0,0,360,255,-1,cv2.LINE_AA)
    mask=cv2.GaussianBlur(mask,(0,0),sigmaX=7,sigmaY=4)
    opacity=.24/(1+max(0.,jump)*.5)
    a=mask[:,:,None].astype(np.float32)*(opacity/255.)
    area=dst[y0:y1,x0:x1]
    area[:]=(area*(1-a)+np.array([54,61,65],np.float32)*a).astype(np.uint8)

def draw_card(dst,img,x,y,height,fold=1.,angle=0.,jump=0.,shadow=True,tab=True):
    ih,iw=img.shape[:2]; width=height*iw/ih*.85
    theta=max(.035,min(1.,fold))*math.pi/2
    lift,lean=height*math.sin(theta),height*math.cos(theta)
    pts=np.float32([proj(x-width/2,y-lean,lift),proj(x+width/2,y-lean,lift),proj(x+width/2,y,0),proj(x-width/2,y,0)])
    pts[:,1]-=jump*115
    if angle:
        center=np.array(proj(x,y,0)); cs,sn=math.cos(angle),math.sin(angle)
        pts=(pts-center)@np.array([[cs,sn],[-sn,cs]])+center
    if shadow:
        soft_shadow(dst,x,y,width,jump)
    if tab:
        p=np.array([proj(x-.14,y,.03),proj(x+.14,y,.03),proj(x,y+.30,.02)],np.int32)
        cv2.fillPoly(dst,[p],(214,229,235),cv2.LINE_AA); cv2.polylines(dst,[p],True,(155,177,185),1,cv2.LINE_AA)
    x0=max(0,int(pts[:,0].min())-2); y0=max(0,int(pts[:,1].min())-2)
    x1=min(W,int(pts[:,0].max())+3); y1=min(H,int(pts[:,1].max())+3)
    if x1<=x0 or y1<=y0: return
    src=np.float32([[0,0],[iw-1,0],[iw-1,ih-1],[0,ih-1]])
    m=cv2.getPerspectiveTransform(src,(pts-np.float32([x0,y0])).astype(np.float32))
    warp=cv2.warpPerspective(img,m,(x1-x0,y1-y0),flags=cv2.INTER_LINEAR)
    alpha_over(dst,warp,x0,y0)

def state_at(obj,t):
    # Values omitted from a keyframe inherit the object's defaults.
    initial={'x':0.,'y':0.,'height':1.5,'angle':0.,'jump':0.}
    initial.update({k:float(obj[k]) for k in initial if k in obj})
    keys=sorted(obj.get('keyframes',[]),key=lambda k:k['t'])
    if not keys: return initial
    complete=[]; current=initial.copy()
    for k in keys:
        current=current.copy(); current.update({p:float(k[p]) for p in initial if p in k})
        complete.append((float(k['t']),current))
    if t<=complete[0][0]: return complete[0][1]
    for (ta,a),(tb,b) in zip(complete,complete[1:]):
        if t<=tb:
            u=ease((t-ta)/(tb-ta)) if tb>ta else 1.
            return {k:a[k]+(b[k]-a[k])*u for k in initial}
    return complete[-1][1]

def rig_value(part,t):
    keys=part.get('keys',[]); value=float(part.get('angle',0))
    if not keys: return value
    if t<=float(keys[0]['t']): return float(keys[0]['angle'])
    for a,b in zip(keys,keys[1:]):
        if t<=float(b['t']):
            u=ease((t-float(a['t']))/(float(b['t'])-float(a['t'])))
            return float(a['angle'])+(float(b['angle'])-float(a['angle']))*u
    return float(keys[-1]['angle'])

def rig_image(book,rig,t):
    """Compose independent paper parts in a hierarchical 2D joint rig."""
    size=int(rig.get('resolution',512)); canvas=np.zeros((size,size,4),np.uint8)
    transforms={}
    for part in rig['parts']:
        joint=np.asarray(part['joint'],np.float32)*size
        parent=part.get('parent'); base=joint.copy(); parent_angle=0.
        if parent:
            parent_base,parent_pos,parent_angle=transforms[parent]
            angle=math.radians(parent_angle); c,s=math.cos(angle),math.sin(angle)
            delta=joint-parent_base
            joint=parent_pos+np.array([c*delta[0]-s*delta[1],s*delta[0]+c*delta[1]])
        angle=parent_angle+rig_value(part,t); transforms[part['id']]=(base,joint,angle)
        src=book.read(part['image'],True); ih,iw=src.shape[:2]
        w,h=(max(1,int(float(v)*size)) for v in part['size'])
        anchor=np.array(part.get('anchor',[.5,.5]),np.float32)*[w,h]
        c,s=math.cos(math.radians(angle)),math.sin(math.radians(angle))
        m=np.array([[c*w/iw,-s*h/ih,joint[0]-c*anchor[0]+s*anchor[1]],
                    [s*w/iw,c*h/ih,joint[1]-s*anchor[0]-c*anchor[1]]],np.float32)
        layer=cv2.warpAffine(src,m,(size,size),flags=cv2.INTER_LINEAR)
        a=layer[:,:,3:4].astype(np.float32)/255.; da=canvas[:,:,3:4].astype(np.float32)/255.
        outa=a+da*(1-a); rgb=(layer[:,:,:3].astype(np.float32)*a+canvas[:,:,:3].astype(np.float32)*da*(1-a))/np.maximum(outa,1e-6)
        canvas[:,:,:3]=np.clip(rgb,0,255).astype(np.uint8);canvas[:,:,3]=(outa[:,:,0]*255).astype(np.uint8)
    return canvas

def camera_at(keys,t,default):
    complete=[]; current=default.copy()
    for k in keys:
        current=current.copy(); current.update({p:float(k[p]) for p in default if p in k})
        complete.append((float(k['t']),current,bool(k.get('cut',False))))
    if t<=complete[0][0]: return complete[0][1]
    for (ta,a,_),(tb,b,cut) in zip(complete,complete[1:]):
        if t<tb:
            u=0. if cut else ease((t-ta)/(tb-ta))
            return {k:a[k]+(b[k]-a[k])*u for k in default}
    return complete[-1][1]

def caption_image(text,font_path):
    if not text: return None
    try: font=ImageFont.truetype(str(font_path),36)
    except OSError: raise ValueError(f'Cannot open caption font: {font_path}')
    bbox=font.getbbox(text,stroke_width=2); l,t,r,b=bbox
    im=Image.new('RGBA',(r-l+24,b-t+18),(0,0,0,0)); d=ImageDraw.Draw(im)
    d.text((12-l,9-t),text,font=font,fill=(255,250,231,255),stroke_width=2,stroke_fill=(55,37,30,230))
    return cv2.cvtColor(np.array(im),cv2.COLOR_RGBA2BGRA)

def default_font():
    paths=[Path('C:/Windows/Fonts/msyh.ttc'),Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'),Path('/System/Library/Fonts/PingFang.ttc')]
    return next((p for p in paths if p.exists()),None)

def turn_page(img,texture,u):
    angle=math.pi*u; x=6*math.cos(angle); z=3.2*math.sin(angle)
    pts=np.float32([proj(0,-2.5,.08),proj(x,-2.5,z),proj(x,2.5,z),proj(0,2.5,.08)])
    h,w=texture.shape[:2]; part=texture[:,w//2:] if u<.5 else cv2.flip(texture[:,:w//2],1)
    hh,ww=part.shape[:2]; src=np.float32([[0,0],[ww-1,0],[ww-1,hh-1],[0,hh-1]])
    x0=max(0,int(pts[:,0].min())-3); x1=min(W,int(pts[:,0].max())+3)
    y0=max(0,int(pts[:,1].min())-3); y1=min(H,int(pts[:,1].max())+3)
    if x1>x0 and y1>y0:
        m=cv2.getPerspectiveTransform(src,pts-np.float32([x0,y0])); size=(x1-x0,y1-y0)
        layer=cv2.warpPerspective(part,m,size); mask=cv2.warpPerspective(np.full((hh,ww),255,np.uint8),m,size)
        a=mask[:,:,None].astype(np.float32)/255; area=img[y0:y1,x0:x1]; area[:]=(layer*a+area*(1-a)).astype(np.uint8)
    cv2.polylines(img,[pts.astype(np.int32)],True,(147,175,193),3,cv2.LINE_AA)

class Book:
    def __init__(self,path):
        self.path=Path(path).resolve(); self.root=self.path.parent
        self.cfg=json.loads(self.path.read_text(encoding='utf-8'))
        self.scenes=self.cfg['scenes']; self.fps=float(self.cfg.get('fps',24))
        if not self.scenes or self.fps<=0: raise ValueError('At least one scene and positive fps required')
        for key in ('turn_seconds','camera_transition','wide_zoom','close_zoom','camera_smoothing'):
            if key in self.cfg and float(self.cfg[key])<=0: raise ValueError(f'{key} must be positive')
        self.starts=[0.]
        for s in self.scenes:
            dur=float(s['duration'])
            if dur<=0: raise ValueError('Scene duration must be positive')
            self.starts.append(self.starts[-1]+dur)
        self.duration=self.starts[-1]; self.images={}; self.floors=[]; self.pages=[]; base=book_base()
        font=self.cfg.get('font') or default_font()
        if font and not Path(font).is_absolute(): font=self.root/font
        self.captions=[]
        for s in self.scenes:
            floor=self.read(s['floor'],False); self.floors.append(floor); self.pages.append(texture_page(base,floor))
            cues=s.get('captions')
            if cues is None:
                cues=[{'start':0.,'end':float(s['duration']),'text':s.get('caption','')}]
            if not isinstance(cues,list): raise ValueError('Scene captions must be a list')
            prepared=[]; last_end=0.
            for cue in sorted(cues,key=lambda c:float(c['start'])):
                start,end=float(cue['start']),float(cue['end'])
                if start<0 or end<=start or end>float(s['duration']) or start<last_end:
                    raise ValueError('Caption cues must be ordered, non-overlapping, and within scene duration')
                value=cue.get('text','')
                prepared.append((start,end,caption_image(value,font) if value else None)); last_end=end
            self.captions.append(prepared)
            ids=set()
            for obj in s.get('objects',[]):
                oid=obj.get('id')
                if oid and oid in ids: raise ValueError(f'Duplicate object id in scene: {oid}')
                if oid: ids.add(oid)
                last=-1.
                for key in obj.get('keyframes',[]):
                    at=float(key['t'])
                    if at<0 or at>float(s['duration']) or at<=last:
                        raise ValueError(f'Keyframe times for {oid or obj["image"]} must increase and stay within the scene')
                    if 'height' in key and float(key['height'])<=0: raise ValueError('Keyframe height must be positive')
                    last=at
                for pose in obj.get('pose_keys',[]):
                    if pose.get('pose') not in obj.get('poses',{}): raise ValueError(f'Undefined pose for {oid or obj["image"]}: {pose.get("pose")}')
                    if not 0<=float(pose['t'])<float(s['duration']): raise ValueError('Pose time must be within the scene')
                for name in set([obj['image']]+list(obj.get('poses',{}).values())): self.read(name,True)
                if 'rig' in obj:
                    ids=set()
                    for part in obj['rig']['parts']:
                        if part['id'] in ids or (part.get('parent') and part['parent'] not in ids): raise ValueError('Rig parts must have unique ids and parents earlier in draw order')
                        ids.add(part['id']); self.read(part['image'],True)
                        if len(part['joint'])!=2 or len(part['size'])!=2 or any(float(x)<=0 for x in part['size']): raise ValueError('Invalid rig joint or size')
                        last=-1.
                        for key in part.get('keys',[]):
                            if not last<float(key['t'])<=float(s['duration']): raise ValueError('Rig key times must increase within scene')
                            last=float(key['t'])
            last=-1.
            for key in s.get('camera_keys',[]):
                if not last<float(key['t'])<=float(s['duration']): raise ValueError('Camera key times must increase within scene')
                if 'zoom' in key and float(key['zoom'])<=0: raise ValueError('Camera zoom must be positive')
                last=float(key['t'])
        self.follow=self.cfg.get('follow','hero')
        times=np.arange(round(self.duration*self.fps)+1)/self.fps
        raw=[]
        for t in times:
            i=self.scene_at(t); local=min(float(t)-self.starts[i],float(self.scenes[i]['duration']))
            obj=next((o for o in self.scenes[i].get('objects',[]) if o.get('id')==self.follow),None)
            raw.append(state_at(obj,local)['x'] if obj else 0.)
        sigma=max(1.,self.fps*float(self.cfg.get('camera_smoothing',1.0))); n=int(3*sigma)
        grid=np.arange(-n,n+1,dtype=np.float32); kernel=np.exp(-.5*(grid/sigma)**2); kernel/=kernel.sum()
        self.track=np.convolve(np.pad(np.array(raw,np.float32),(n,n),mode='edge'),kernel,mode='valid')

    def read(self,name,alpha):
        p=(self.root/name).resolve(); key=(str(p),alpha)
        if key in self.images: return self.images[key]
        img=cv2.imread(str(p),cv2.IMREAD_UNCHANGED if alpha else cv2.IMREAD_COLOR)
        if img is None: raise ValueError(f'Cannot read image: {p}')
        if alpha:
            if len(img.shape)!=3 or img.shape[2]!=4: raise ValueError(f'Expected RGBA PNG: {p}')
            cutoff=int(self.cfg.get('alpha_cutoff',0))
            if cutoff: img[:,:,3]=np.where(img[:,:,3]<cutoff,0,img[:,:,3]).astype(np.uint8)
            yy,xx=np.where(img[:,:,3]>8)
            if not len(xx): raise ValueError(f'Empty transparent image: {p}')
            img=img[yy.min():yy.max()+1,xx.min():xx.max()+1]
            h,w=img.shape[:2]
            if max(w,h)>900:
                scale=900/max(w,h); img=cv2.resize(img,(round(w*scale),round(h*scale)),interpolation=cv2.INTER_AREA)
        self.images[key]=img
        return img

    def scene_at(self,t): return min(len(self.scenes)-1,max(0,bisect.bisect_right(self.starts,t)-1))

    def frame(self,t):
        t=max(0.,min(self.duration-1e-7,t)); i=self.scene_at(t); s=self.scenes[i]; local=t-self.starts[i]; dur=float(s['duration'])
        frame=self.pages[i].copy(); turn=float(self.cfg.get('turn_seconds',1.1)); half=turn/2
        intro=ease((local-.05)/max(.1,half)); outro=ease((dur-local-.15)/max(.1,half)) if i<len(self.scenes)-1 else 1.
        items=[]
        for j,obj in enumerate(s.get('objects',[])):
            state=state_at(obj,local)
            fold=ease((local-float(obj.get('delay',j*.07)))/max(.1,float(obj.get('rise',.9))))*outro
            name=obj['image']
            for pose in sorted(obj.get('pose_keys',[]),key=lambda p:p['t']):
                if local>=pose['t']: name=obj.get('poses',{}).get(pose['pose'],name)
            image=rig_image(self,obj['rig'],local) if obj.get('rig') else self.read(name,True)
            items.append((state['y'],obj,state,fold,image))
        for _,obj,st,fold,image in sorted(items,key=lambda z:z[0]):
            draw_card(frame,image,st['x'],st['y'],st['height'],fold,math.radians(st['angle']),st['jump'],obj.get('shadow',True),obj.get('tab',True))
        for n,edge in enumerate(self.starts[1:-1]):
            u=(t-(edge-half))/turn
            if 0<=u<=1: turn_page(frame,self.floors[n if u<.5 else n+1],u)
        nearest=min(abs(t-edge) for edge in self.starts)
        strength=ease(nearest/float(self.cfg.get('camera_transition',1.65)))
        zoom=float(self.cfg.get('wide_zoom',1.14))+(float(self.cfg.get('close_zoom',1.53))-float(self.cfg.get('wide_zoom',1.14)))*strength
        idx=min(round(t*self.fps),len(self.track)-1); target=800+float(self.track[idx])*102+float(self.cfg.get('look_ahead',100))
        cx=800+(target-800)*strength; cx=max(W/(2*zoom),min(W-W/(2*zoom),cx)); cy=float(self.cfg.get('camera_y',535))
        if s.get('camera_keys'):
            shot=camera_at(s['camera_keys'],local,{'zoom':zoom,'cx':cx,'cy':cy})
            zoom,cx,cy=shot['zoom'],shot['cx'],shot['cy']
            cx=max(W/(2*zoom),min(W-W/(2*zoom),cx));cy=max(H/(2*zoom),min(H-H/(2*zoom),cy))
        mat=np.float64([[zoom,0,W/2-zoom*cx],[0,zoom,470-zoom*cy]])
        frame=cv2.warpAffine(frame,mat,(W,H),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
        cap=next((image for start,end,image in self.captions[i] if start<=local<end),None)
        if cap is not None:
            x=(W-cap.shape[1])//2; y=805
            cv2.rectangle(frame,(x-14,y+2),(x+cap.shape[1]+14,y+cap.shape[0]-2),(43,46,58),-1,cv2.LINE_AA); alpha_over(frame,cap,x,y)
        return frame

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('manifest',type=Path); p.add_argument('--output',type=Path)
    p.add_argument('--preview',help='Comma-separated timestamps in seconds; writes JPEGs instead of MP4')
    p.add_argument('--preview-dir',type=Path,default=Path('previews'))
    args=p.parse_args(); book=Book(args.manifest)
    if args.preview:
        args.preview_dir.mkdir(parents=True,exist_ok=True)
        for t in map(float,args.preview.split(',')):
            out=args.preview_dir/f'frame_{t:07.2f}.jpg'; cv2.imwrite(str(out),book.frame(t)); print(out)
        return
    if not args.output: p.error('--output is required unless --preview is used')
    args.output.parent.mkdir(parents=True,exist_ok=True)
    w,h=book.cfg.get('output_size',[1920,1080]); w,h=int(w),int(h)
    if w<=0 or h<=0 or w%2 or h%2: raise ValueError('Output dimensions must be positive even integers')
    cmd=[imageio_ffmpeg.get_ffmpeg_exe(),'-y','-loglevel','error','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r',str(book.fps),'-i','-']
    audio=book.cfg.get('audio')
    if audio:
        ap=(book.root/audio).resolve()
        if not ap.is_file(): raise ValueError(f'Audio not found: {ap}')
        cmd+=['-i',str(ap),'-af','apad','-t',str(book.duration),'-c:a','aac','-b:a','160k']
    cmd+=['-vf',f'scale={w}:{h}:flags=lanczos','-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart',str(args.output.resolve())]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    try:
        count=round(book.duration*book.fps)
        for n in range(count):
            proc.stdin.write(book.frame(n/book.fps).tobytes())
            if n%max(1,round(book.fps*10))==0: print(f'{n}/{count} frames',flush=True)
        proc.stdin.close(); rc=proc.wait()
        if rc: raise RuntimeError(f'FFmpeg exited with status {rc}')
    except BaseException:
        proc.kill(); proc.wait(); raise
    print(args.output.resolve())

if __name__=='__main__':
    try: main()
    except (ValueError,KeyError,OSError,json.JSONDecodeError) as exc:
        print(f'Error: {exc}',file=sys.stderr); sys.exit(2)
