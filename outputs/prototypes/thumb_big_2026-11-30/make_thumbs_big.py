from PIL import Image, ImageDraw, ImageFont
import random, json, math
F='/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc'
def f(s): return ImageFont.truetype(F,s,index=0)
W,H=1280,720
BAND=200; BOT_S=96
def tw(d,t,ft): b=d.textbbox((0,0),t,font=ft); return b[2]-b[0]
def outline_text(d,x,y,t,ft,fill,w=7):
    for dx in range(-w,w+1):
        for dy in range(-w,w+1):
            if dx*dx+dy*dy<=w*w: d.text((x+dx,y+dy),t,font=ft,fill=(0,0,0))
    d.text((x,y),t,font=ft,fill=fill)
def top_band(d, parts, color=(255,214,0)):
    # parts: [(text,color)] ; big size, fit width 1240
    d.rectangle((0,0,W,BAND),fill=color)
    s=170
    while sum(tw(d,t,f(s)) for t,_ in parts)>1240: s-=4
    ft=f(s); total=sum(tw(d,t,ft) for t,_ in parts); x=(W-total)//2
    b=d.textbbox((0,0),parts[0][0],font=ft); y=(BAND-(b[3]-b[1]))//2-b[1]
    for t,c in parts:
        d.text((x,y),t,font=ft,fill=c); x+=tw(d,t,ft)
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
    cx0,cy0,cx1,cy1=150,BAND+22,1130,580
    d.rounded_rectangle((cx0+8,cy0+10,cx1+8,cy1+10),radius=36,fill=(190,200,215))
    d.rounded_rectangle((cx0,cy0,cx1,cy1),radius=36,fill=(255,255,255),outline=(120,140,170),width=5)
    bx=bottom(d,btxt)
    return im,d,(cx0,cy0,cx1,cy1),s,bx
RED=(220,20,30); BLK=(20,20,20)
# 1 prefecture hard
im,d,(cx0,cy0,cx1,cy1),s,bx=quiz_base([('満点',RED),('とれる？',BLK)],'都道府県クイズ')
hint='ヒント：さくらんぼの生産 日本一'
fh=f(46); d.text(((W-tw(d,hint,fh))//2,cy0+16),hint,font=fh,fill=(60,70,90))
fk=f(170); box=170; gk=26
kb=d.textbbox((0,0),'県',font=fk); kw=kb[2]-kb[0]
total=box*2+kw+gk*2; x=(W-total)//2; top=cy0+85; bot=cy1-18; h=bot-top; by=top+(h-box)//2
for _ in range(2):
    d.rounded_rectangle((x,by,x+box,by+box),radius=16,outline=(200,30,40),width=11); x+=box+gk
d.text((x-kb[0],top+(h-(kb[3]-kb[1]))//2-kb[1]),'県',font=fk,fill=(30,40,60))
im.save('v3_pref.jpg',quality=92); print('pref',s,bx)
# 2 silhouette
im,d,(cx0,cy0,cx1,cy1),s,bx=quiz_base([('何県',RED),('かわかる？',BLK)],'シルエットクイズ')
g=json.load(open('japan.geojson'))
feat=[x for x in g['features'] if x['properties']['nam_ja']=='石川県'][0]
polys=feat['geometry']['coordinates']
def area(r): return abs(sum(r[i][0]*r[i-1][1]-r[i-1][0]*r[i][1] for i in range(len(r))))/2
rings=[p[0] for p in polys]; mx=max(area(r) for r in rings); rings=[r for r in rings if area(r)>mx*0.002]
lat0=sum(p[1] for r in rings for p in r)/sum(len(r) for r in rings); k=math.cos(math.radians(lat0))
pts=[(p[0]*k,-p[1]) for r in rings for p in r]
minx=min(p[0] for p in pts); maxx=max(p[0] for p in pts); miny=min(p[1] for p in pts); maxy=max(p[1] for p in pts)
bw,bh=420,(cy1-cy0)-40; sc=min(bw/(maxx-minx),bh/(maxy-miny))
ox=cx0+50+(bw-(maxx-minx)*sc)/2; oy=cy0+(cy1-cy0-(maxy-miny)*sc)/2
for r in rings:
    d.polygon([(ox+(p[0]*k-minx)*sc, oy+(-p[1]-miny)*sc) for p in r],fill=(40,55,85))
fk2=f(140); box2=130; g2=16
kb=d.textbbox((0,0),'県',font=fk2); kw=kb[2]-kb[0]
total=box2*2+kw+g2*2; x=cx1-55-total; cy=(cy0+cy1)//2; by=cy-box2//2
for _ in range(2):
    d.rounded_rectangle((x,by,x+box2,by+box2),radius=14,outline=(200,30,40),width=10); x+=box2+g2
d.text((x-kb[0],cy-(kb[3]-kb[1])//2-kb[1]),'県',font=fk2,fill=(30,40,60))
im.save('v3_sil.jpg',quality=92); print('sil',s,bx)
# 3 spot the difference
src=Image.open('/home/claude/koyomi-company/outputs/prototypes/style_2026-11-26/Y_a.png').convert('RGB')
sub=json.load(open('/home/claude/koyomi-company/outputs/prototypes/style_2026-11-26/Y_a.png.subject.json'))['box']
im=Image.new('RGB',(W,H),(255,255,255)); d=ImageDraw.Draw(im)
pw=636; ph=H-BAND
# crop: aspect pw:ph, center on subject, subject fits between band and bottom text (~bottom 120px)
sx0,sy0,sx1,sy1=sub; scw=src.size[0]
cw=src.size[0]; ch=int(cw*ph/pw); scl=pw/cw
cxm=(sx0+sx1)//2; x0=max(0,min(src.size[0]-cw,cxm-cw//2))
y0=max(0,min(src.size[1]-ch, sy0-int(8/scl)))
crop=src.crop((x0,y0,x0+cw,y0+ch)).resize((pw,ph))
im.paste(crop,(0,BAND)); im.paste(crop,(W-pw,BAND))
d.rectangle((pw,BAND,W-pw,H),fill=(30,30,30))
s=top_band(d,[('全部',RED),('見つかる？',BLK)])
bx=bottom(d,'間違いさがし')
im.save('v3_spot.jpg',quality=92); print('spot',s,bx)
