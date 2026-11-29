from PIL import Image, ImageDraw, ImageFont
import random, json, math
F='/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc'
def f(s): return ImageFont.truetype(F,s,index=0)
W,H=1280,720
BAND=172; BOT_S=120; TOPS=170
def tw(d,t,ft): b=d.textbbox((0,0),t,font=ft); return b[2]-b[0]
def outline_text(d,x,y,t,ft,fill,w=7):
    for dx in range(-w,w+1):
        for dy in range(-w,w+1):
            if dx*dx+dy*dy<=w*w: d.text((x+dx,y+dy),t,font=ft,fill=(0,0,0))
    d.text((x,y),t,font=ft,fill=fill)
def top_band(d, parts, color=(255,214,0)):
    d.rectangle((0,0,W,BAND),fill=color)
    s=TOPS
    while sum(tw(d,t,f(s)) for t,_ in parts)>1230: s-=4
    ft=f(s); total=sum(tw(d,t,ft) for t,_ in parts); x=(W-total)//2
    b=d.textbbox((0,0),parts[0][0],font=ft); y=4-b[1]
    for t,c in parts:
        if color==(20,20,20) and c==BLK:
            d.text((x,y),t,font=ft,fill=(255,255,255))
        else:
            d.text((x,y),t,font=ft,fill=c,stroke_width=9,stroke_fill=(255,255,255))
        x+=tw(d,t,ft)
    return s
def bottom(d,t):
    assert len(t)<=10
    ft=f(BOT_S); b=d.textbbox((0,0),t,font=ft); x=(W-(b[2]-b[0]))//2-b[0]; y=H-18-(b[3])
    outline_text(d,x,y,t,ft,(255,255,255),8)
    return x+b[0], x+b[2], y+b[1]
def quiz_base(parts,btxt):
    im=Image.new('RGB',(W,H),(236,242,248)); d=ImageDraw.Draw(im)
    random.seed(3)
    for _ in range(120):
        x,y=random.randint(0,W),random.randint(BAND,H); r=random.randint(2,5)
        d.ellipse((x-r,y-r,x+r,y+r),fill=(255,255,255))
    s=top_band(d,parts)
    cx0,cy0,cx1,cy1=150,212,1130,568
    d.rounded_rectangle((cx0+8,cy0+10,cx1+8,cy1+10),radius=36,fill=(190,200,215))
    d.rounded_rectangle((cx0,cy0,cx1,cy1),radius=36,fill=(255,255,255),outline=(120,140,170),width=5)
    bx=bottom(d,btxt)
    return im,d,(cx0,cy0,cx1,cy1),s,bx
RED=(220,20,30); BLK=(20,20,20)
# 3 spot the difference
src=Image.open('/home/claude/koyomi-company/outputs/prototypes/style_2026-11-26/Y_a.png').convert('RGB')
sub=json.load(open('/home/claude/koyomi-company/outputs/prototypes/style_2026-11-26/Y_a.png.subject.json'))['box']
im=Image.new('RGB',(W,H),(255,255,255)); d=ImageDraw.Draw(im)
pw=636; ph=H-BAND
# crop: aspect pw:ph, center on subject, subject fits between band and bottom text (~bottom 120px)
sx0,sy0,sx1,sy1=sub; scw=src.size[0]
cw=src.size[0]; ch=int(cw*ph/pw); scl=pw/cw
cxm=(sx0+sx1)//2; x0=max(0,min(src.size[0]-cw,cxm-cw//2))
y0=max(0,min(src.size[1]-ch, sy0-int(15/scl)))
crop=src.crop((x0,y0,x0+cw,y0+ch)).resize((pw,ph))
im.paste(crop,(0,BAND)); im.paste(crop,(W-pw,BAND))
d.rectangle((pw,BAND,W-pw,H),fill=(30,30,30))
s=top_band(d,[('全部',RED),('見つかる？',BLK)],color=(20,20,20))
bx=bottom(d,'間違いさがし')
im.save('v7_spot_black.jpg',quality=92); print('spot',s,bx)
