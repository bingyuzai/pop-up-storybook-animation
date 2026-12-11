#!/usr/bin/env python3
"""Preflight a story manifest and make contact sheets for human visual review."""
import argparse,math,sys,wave
from pathlib import Path
import cv2
import numpy as np
from PIL import Image,ImageDraw
from render_book import Book

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest',type=Path)
    parser.add_argument('--output-dir',type=Path,required=True)
    args=parser.parse_args(); book=Book(args.manifest); args.output_dir.mkdir(parents=True,exist_ok=True)
    notes=[]; seen=set()
    for i,scene in enumerate(book.scenes):
        ids=[o.get('id') for o in scene.get('objects',[])]
        if book.follow not in ids: notes.append(f'scene {i+1}: follow id {book.follow!r} absent; camera returns toward center')
        if scene.get('caption') and 'captions' not in scene and float(scene['duration'])>=8:
            notes.append(f'scene {i+1}: one caption spans a long scene; check for premature story reveals')
        for obj in scene.get('objects',[]):
            for name in [obj['image']]+list(obj.get('poses',{}).values()):
                path=(book.root/name).resolve()
                if path in seen: continue
                seen.add(path); img=cv2.imread(str(path),cv2.IMREAD_UNCHANGED)
                if img is None or img.ndim!=3 or img.shape[2]!=4: continue
                alpha=img[:,:,3]; border=np.concatenate((alpha[0,:],alpha[-1,:],alpha[:,0],alpha[:,-1]))
                if np.min(alpha)==255: notes.append(f'{name}: alpha is fully opaque; check for fake transparency')
                if np.count_nonzero(border>128)>4: notes.append(f'{name}: opaque pixels touch the image edge; inspect for clipping')
                if min(img.shape[:2])<256: notes.append(f'{name}: small source image may look soft in a close-up')
    audio=book.cfg.get('audio')
    if not audio: notes.append('No audio configured; verify this is intentional')
    else:
        path=(book.root/audio).resolve()
        if not path.is_file(): raise ValueError(f'Audio not found: {path}')
        if path.suffix.lower()=='.wav':
            with wave.open(str(path),'rb') as f: duration=f.getnframes()/f.getframerate()
            if duration+0.1<book.duration: notes.append(f'Audio is {duration:.1f}s for a {book.duration:.1f}s movie; renderer pads silence')
    samples={}
    def put(t,label):
        if 0<=t<book.duration:
            key=round(t,2); samples.setdefault(key,[]).append(label)
    for i,scene in enumerate(book.scenes):
        start=book.starts[i]; duration=float(scene['duration'])
        for fraction in (.12,.35,.6,.85): put(start+duration*fraction,f'scene {i+1}')
        for at in scene.get('review_times',[]):
            at=float(at)
            if not 0<=at<duration: raise ValueError(f'review_times value outside scene {i+1}: {at}')
            put(start+at,f'scene {i+1} selected beat')
        for cue in scene.get('captions',[]):
            put(start+(float(cue['start'])+float(cue['end']))/2,f'scene {i+1} caption')
    for n,edge in enumerate(book.starts[1:-1]):
        for offset in (-.3,0,.3): put(edge+offset,f'turn {n+1}')
    ordered=sorted(samples.items()); per_sheet=6; thumb_w,thumb_h=640,360; label_h=30
    for group in range(math.ceil(len(ordered)/per_sheet)):
        subset=ordered[group*per_sheet:(group+1)*per_sheet]
        sheet=Image.new('RGB',(thumb_w*3,(thumb_h+label_h)*2),'#f3f1eb'); draw=ImageDraw.Draw(sheet)
        for j,(at,labels) in enumerate(subset):
            frame=book.frame(at); frame=cv2.cvtColor(cv2.resize(frame,(thumb_w,thumb_h)),cv2.COLOR_BGR2RGB)
            x=(j%3)*thumb_w; y=(j//3)*(thumb_h+label_h)
            sheet.paste(Image.fromarray(frame),(x,y)); draw.text((x+8,y+thumb_h+6),f'{at:05.2f}s  {", ".join(labels)}',fill='#161616')
        output=args.output_dir/f'contact_{group+1:02d}.jpg'; sheet.save(output,quality=92); print(output)
    print(f'{len(book.scenes)} scenes; {book.duration:.2f}s; {len(ordered)} sampled frames')
    for note in notes: print('CHECK:',note)
    print('HUMAN REVIEW: inspect ground images for painted-in characters, visual continuity, interaction contact, pose identity, captions, and camera framing.')

if __name__=='__main__':
    try: main()
    except (ValueError,KeyError,OSError) as exc:
        print(f'Error: {exc}',file=sys.stderr); sys.exit(2)
