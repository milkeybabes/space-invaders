"""Rebuild educational SVG figures using the project's original ROM-derived
bitmaps and the translated Rack.draw_shifted_sprite implementation.

No game code is modified. Standard library only; run from any directory:
    python docs/tools/build_technical_figures.py
"""
from pathlib import Path
import sys
from html import escape

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from alien_data import ALIEN_IMAGES
from combat import ALIEN_EXPLOSION
from rack import Rack

OUT = ROOT / 'docs' / 'figures'
OUT.mkdir(parents=True, exist_ok=True)
BG = '#0a111b'; PANEL = '#142233'; INK = '#e9f3ff'; MUTED = '#a7bed4'; BLUE = '#67d4ff'; GOLD = '#f1c46e'; GREEN = '#62dfab'; RED = '#ff8d7b'


def svg_begin(w,h):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">',
            f'<rect width="{w}" height="{h}" fill="{BG}"/>']

def end(parts,path):
    parts.append('</svg>')
    path.write_text('\n'.join(parts), encoding='utf-8')

def text(p,x,y,msg,size=17,fill=INK,weight='normal',anchor='start'):
    p.append(f'<text x="{x}" y="{y}" font-family="Segoe UI,Arial,sans-serif" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{fill}">{escape(msg)}</text>')

def rect(p,x,y,w,h,fill,rx=0,stroke=None,sw=1):
    p.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"'+(f' stroke="{stroke}" stroke-width="{sw}"' if stroke else '')+'/>')

def line(p,x1,y1,x2,y2,stroke=BLUE,sw=2):
    p.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" stroke-width="{sw}"/>')

# 1. Spatial index and cursor route, not a decorative fleet icon.
p=svg_begin(900,365)
text(p,26,40,'One surviving alien is selected per refresh',25,weight='bold')
text(p,26,67,'Five rows × eleven columns; cursor indices advance along a row before the next row.',15,MUTED)
for r in range(5):
    for c in range(11):
        idx=(4-r)*11+c
        x,y=28+c*55,100+r*43
        selected=(idx==14)
        rect(p,x,y,47,32,BLUE if selected else PANEL,5, BLUE if selected else '#33495f')
        text(p,x+23.5,y+22,str(idx).zfill(2),15,BG if selected else INK,'bold', 'middle')
for r,label in enumerate(['top · 30','row · 20','row · 20','bottom · 10','bottom · 10']):
    text(p,650,123+r*43,label,16,GREEN if r==4 else MUTED)
text(p,28,341,'0–10 bottom  ·  11–21  ·  22–32  ·  33–43  ·  44–54 top',16,GOLD)
text(p,650,330,'Blue: example cursor',14,BLUE)
end(p,OUT/'rack_index.svg')

# 2. Movement rate is 1 refresh per living alien; plot 60 for easy reading.
p=svg_begin(900,400)
text(p,25,40,'The acceleration emerges from the cursor length',25,weight='bold')
text(p,25,70,'Approximate full-rack moves per second at 60 updates/second (not a programmable speed formula).',15,MUTED)
counts=[55,40,20,10,5,1]
for i,n in enumerate(counts):
    y=103+i*48; bar=round((60/n)/60*590)
    text(p,34,y+24,f'{n:>2} alive',18,INK)
    rect(p,170,y,590,32,'#172739',5)
    rect(p,170,y,max(4,bar),32,BLUE if n>1 else GOLD,5)
    text(p,782,y+23,f'{60/n:.2f} steps/s',16,GOLD if n==1 else INK)
text(p,25,393,'At one alien, its horizontal displacement is also asymmetric: +3 pixels right, −2 left.',15,GREEN)
end(p,OUT/'movement_rates.svg')

# 3. Actual ROM graphics, each 16 columns x 8 bits.
# Rack.portrait_luma maps bit 7 to the top of each column and bit 0 to the bottom.
p=svg_begin(1050,430)
text(p,26,39,'Original ROM bitmaps — each invader is 16 × 8 pixels',25,weight='bold')
text(p,26,66,'Source: alien_data.py = ROM $1C00–$1C5F. White squares are 1-bits; nothing is antialiased.',15,MUTED)
styles=[('bottom — 10 points',0,3),('middle — 20 points',1,4),('top — 30 points',2,5)]
cell=9
for t,(label,idxa,idxb) in enumerate(styles):
    x0=24+t*345
    text(p,x0+10,107,label,17,GREEN,weight='bold')
    for j,idx in enumerate([idxa,idxb]):
        xx=x0+10+j*166; yy=136
        text(p,xx,yy-11,'frame '+str(j),13,MUTED)
        sprite=ALIEN_IMAGES[idx*16:(idx+1)*16]
        rect(p,xx-3,yy-3,150,78,PANEL,4)
        for x,byt in enumerate(sprite):
            for y in range(8):
                if byt & (0x80 >> y): rect(p,xx+x*9,yy+y*9,8,8,INK,0)
    text(p,x0+10,248,'16 bytes per frame',14,MUTED)
text(p,26,302,'Alien explosion — ROM $1CC0, written by DrawSprite ($15D3)',18,GOLD,weight='bold')
sprite=ALIEN_EXPLOSION
rect(p,27,323,300,90,PANEL,4)
for x,byt in enumerate(sprite):
    for y in range(8):
        if byt & (0x80 >> y):rect(p,38+x*15,334+y*9,13,8,GOLD,0)
text(p,355,349,'Explosion overwrites old alien bits,',17,INK)
text(p,355,374,'rather than ORing on top of its sprite.',17,INK)
end(p,OUT/'rom_sprite_atlas.svg')

# 4. Pixel-bit operations on concrete 8-bit examples.
p=svg_begin(1060,360)
text(p,26,41,'Three different ways the 8080 modifies the same video byte',25,weight='bold')
old=0b11001100; sprite=0b00111000
rows=[('Existing VRAM',old,INK),('Shifted sprite mask',sprite,BLUE),('DRAW / COLLISION   old OR mask',old|sprite,GREEN),('ERASE   old AND NOT mask',old & (~sprite&255),RED),('OVERWRITE   new = mask',sprite,GOLD),('HIT?   old AND mask != 0',old & sprite,BLUE)]
for i,(name,val,color) in enumerate(rows):
    y=77+i*43
    text(p,29,y+24,name,16,MUTED)
    for bit in range(8):
        xx=415+bit*57
        active=bool(val & (1<<(7-bit)))
        rect(p,xx,y,48,33,color if active else PANEL,4,'#324c60')
        text(p,xx+24,y+23,'1' if active else '0',18,BG if active else MUTED,'bold','middle')
text(p,918,103,'$CC',18,INK); text(p,918,146,'$38',18,BLUE)
text(p,918,189,'$FC',18,GREEN); text(p,918,232,'$C4',18,RED)
text(p,918,275,'$38',18,GOLD); text(p,918,318,'$08',18,BLUE)
end(p,OUT/'vram_bit_operations.svg')

# 5. Actual previously written pixels after six successive draws at +2 and +3.
p=svg_begin(1050,380)
text(p,25,40,'The original Rainbow / fence bug — demonstrated from actual bitmap writes',24,weight='bold')
text(p,25,68,'Six 16-byte octopus writes, using Rack.draw_shifted_sprite and ROM $1C00. Orange marks stale 1-bits.',15,MUTED)
start_y=0x38; x=0x78; cell=8
for i,delta in enumerate([2,3]):
    lab='2-pixel movement  ·  clean' if delta==2 else '3-pixel movement  ·  leftover fence'
    x0=28+i*520
    text(p,x0,107,lab,17,GREEN if delta==2 else GOLD,'bold')
    rr=Rack(1)
    for k in range(6):rr.draw_shifted_sprite(x,start_y+k*delta,0)
    actual=rr.portrait_luma()
    last=Rack(1);last.draw_shifted_sprite(x,start_y+5*delta,0)
    newest=last.portrait_luma()
    xscan0=22; xscan1=90; yscan0=128; yscan1=136
    rect(p,x0,123,505,165,PANEL,5)
    # 43 columns, 8 original bit lines (display cropped for illustration)
    for dy in range(8):
        yp=yscan0+dy
        for dx in range(43):
            xp=22+dx
            n=newest[yp*224+xp]>0
            a=actual[yp*224+xp]>0
            if a:
                rect(p,x0+20+dx*10.5,137+dy*15,9.5,12,INK if n else GOLD)
    leftovers=sum(1 for a,b in zip(actual,newest) if a and not b)
    text(p,x0+4,318,f'Stale lit pixels: {leftovers}',19,GOLD if leftovers else GREEN, 'bold')
text(p,25,370,'Historical name “Rainbow” does not imply actual colour hardware: the original video RAM is monochrome.',14,MUTED)
end(p,OUT/'rainbow_fence.svg')
print('Figures built:',*[x.name for x in OUT.glob('*.svg')])
