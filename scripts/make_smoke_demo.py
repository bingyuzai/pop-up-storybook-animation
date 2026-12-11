#!/usr/bin/env python3
"""Create a tiny synthetic test project. Its simple shapes are not final artwork."""
import argparse,json
from pathlib import Path
from PIL import Image, ImageDraw

p=argparse.ArgumentParser(description=__doc__); p.add_argument('directory',type=Path); args=p.parse_args()
d=args.directory; d.mkdir(parents=True,exist_ok=True)
for name,color in [('ground_a',(199,221,172)),('ground_b',(143,204,220))]:
    im=Image.new('RGB',(960,540),color); draw=ImageDraw.Draw(im)
    draw.line([(0,270),(220,200),(450,330),(700,200),(960,250)],fill=(245,224,165),width=80)
    for x in range(35,960,140): draw.ellipse((x,35,x+18,53),fill=(255,244,202))
    im.save(d/(name+'.png'))
for name,color,shape in [('hero',(207,117,66),'hero'),('tree',(75,139,82),'tree'),('hero_jump',(207,117,66),'jump')]:
    im=Image.new('RGBA',(300,360)); q=ImageDraw.Draw(im)
    if shape=='tree':
        q.rectangle((125,190,175,340),fill=(130,81,45),outline='ivory',width=5)
        q.ellipse((35,20,265,240),fill=color,outline='ivory',width=8)
    else:
        q.ellipse((55,60,245,270),fill=color,outline='ivory',width=8)
        q.ellipse((170,112,183,125),fill='black'); q.rectangle((90,260,120,330),fill=color); q.rectangle((175,260,205,330),fill=color)
        if shape=='jump': q.line((75,220,20,130),fill=color,width=22); q.line((225,220,280,130),fill=color,width=22)
    im.save(d/(name+'.png'))
manifest={'fps':24,'output_size':[640,360],'turn_seconds':1.0,'follow':'hero','scenes':[]}
for i in range(2):
    manifest['scenes'].append({'duration':3,'floor':f'ground_{"a" if i==0 else "b"}.png','caption':f'Test page {i+1}',
      'objects':[{'id':'tree','image':'tree.png','x':2.7,'y':-.9,'height':2.5},
        {'id':'hero','image':'hero.png','poses':{'jump':'hero_jump.png'},'pose_keys':[{'t':1.5,'pose':'jump'}],
         'x':-3,'y':.8,'height':1.7,'keyframes':[{'t':0,'x':-3},{'t':2.5,'x':1.2,'jump':.4}]}]})
(d/'story.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
print(d/'story.json')
