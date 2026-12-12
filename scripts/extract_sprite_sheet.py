#!/usr/bin/env python3
"""Extract an evenly spaced RGBA character sheet to equal PNG frames and a GIF."""
import argparse,math
from pathlib import Path
import cv2,numpy as np
from PIL import Image

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('sheet',type=Path);p.add_argument('--columns',type=int,required=True);p.add_argument('--rows',type=int,required=True)
    p.add_argument('--output-dir',type=Path,required=True);p.add_argument('--gif',type=Path)
    p.add_argument('--frame-ms',type=int,default=125);p.add_argument('--alpha-cutoff',type=int,default=35)
    args=p.parse_args()
    if args.columns<1 or args.rows<1 or args.frame_ms<10 or not 0<=args.alpha_cutoff<=255:raise ValueError('Invalid grid or timing')
    sheet=cv2.imread(str(args.sheet),cv2.IMREAD_UNCHANGED)
    if sheet is None or sheet.ndim!=3 or sheet.shape[2]!=4:raise ValueError('Expected RGBA PNG sprite sheet')
    h,w=sheet.shape[:2];cw=math.ceil(w/args.columns);ch=math.ceil(h/args.rows);args.output_dir.mkdir(parents=True,exist_ok=True)
    frames=[]
    for row in range(args.rows):
        for col in range(args.columns):
            cell=sheet[round(row*h/args.rows):round((row+1)*h/args.rows),round(col*w/args.columns):round((col+1)*w/args.columns)].copy()
            count,labels,stats,_=cv2.connectedComponentsWithStats((cell[:,:,3]>128).astype(np.uint8))
            if count<2:raise ValueError(f'Frame {row*args.columns+col+1} has no visible sprite')
            component=1+int(np.argmax(stats[1:,4]));x,y,bw,bh,area=stats[component]
            if x<=0 or y<=0 or x+bw>=cell.shape[1] or y+bh>=cell.shape[0]:raise ValueError(f'Frame {row*args.columns+col+1} touches a cell edge; inspect or regenerate')
            keep=cv2.dilate((labels==component).astype(np.uint8),np.ones((5,5),np.uint8),iterations=1)
            cell[:,:,3]=np.where((keep>0)&(cell[:,:,3]>=args.alpha_cutoff),cell[:,:,3],0).astype(np.uint8)
            canvas=np.zeros((ch,cw,4),np.uint8);canvas[:cell.shape[0],:cell.shape[1]]=cell
            out=args.output_dir/f'frame_{row*args.columns+col+1:02d}.png';cv2.imwrite(str(out),canvas)
            if args.gif:
                rgba=Image.fromarray(cv2.cvtColor(canvas,cv2.COLOR_BGRA2RGBA));indexed=rgba.convert('RGB').quantize(colors=255,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
                mask=rgba.getchannel('A').point(lambda a:255 if a<96 else 0)
                indexed.paste(255,mask=mask);indexed.info['transparency']=255;frames.append(indexed)
    if args.gif:
        args.gif.parent.mkdir(parents=True,exist_ok=True)
        frames[0].save(args.gif,save_all=True,append_images=frames[1:],duration=args.frame_ms,loop=0,transparency=255,disposal=2,optimize=False)
    print(f'{args.rows*args.columns} frames extracted; inspect every frame for lost disconnected parts, edge halos, proportions and gait.')

if __name__=='__main__':main()
