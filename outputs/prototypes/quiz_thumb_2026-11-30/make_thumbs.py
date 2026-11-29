from PIL import Image, ImageDraw, ImageFont
import random, json, math
F='/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc'
def f(s): return ImageFont.truetype(F,s,index=0)
W,H=1280,720
def base(top_a, top_b, bottom):
    im=Image.new('RGB',(W,H),(236,242,248)); d=ImageDraw.Draw(im)
    random.seed(3)
    for _ in range(120):
        x,y=random.randint(0,W),random.randint(150,H); r=random.randint(2,5)
        d.ellipse((x-r,y-r,x+r,y+r),fill=(255,255,255))
    d.rectangle((0,0,W,150),fill=(255,214,0))
    ft=f(96); gap=30
    wa=tw(d,top_a,ft); wb=tw(d,top_b,ft)
    s=96
    while wa+gap+wb>1220:
        s-=4; ft=f(s); wa=tw(d,top_a,ft); wb=tw(d,top_b,ft)
    x=(W-(wa+gap+wb))//2
    d.text((x,12+(96-s)//2),top_a,font=ft,fill=(220,20,30)); d.text((x+wa+gap,12+(96-s)//2),top_b,font=ft,fill=(20,20,20))
    cx0,cy0,cx1,cy1=150,180,1130,565
    d.rounded_rectangle((cx0+8,cy0+10,cx1+8,cy1+10),radius=36,fill=(190,200,215))
    d.rounded_rectangle((cx0,cy0,cx1,cy1),radius=36,fill=(255,255,255),outline=(120,140,170),width=5)
    s=96
    while tw(d,bottom,f(s))>600: s-=4
    fb=f(s); b=d.textbbox((0,0),bottom,font=fb); bx=(W-(b[2]-b[0]))//2-b[0]; by=590
    for dx in range(-7,8):
        for dy in range(-7,8):
            if dx*dx+dy*dy<=49: d.text((bx+dx,by+dy),bottom,font=fb,fill=(0,0,0))
    d.text((bx,by),bottom,font=fb,fill=(255,255,255))
    assert bx+b[2] < 960
    return im,d,(cx0,cy0,cx1,cy1)
def tw(d,t,ft): b=d.textbbox((0,0),t,font=ft); return b[2]-b[0]

# 1) harder prefecture
im,d,(cx0,cy0,cx1,cy1)=base('60代70代','満点とれる？','都道府県クイズ')
hint='ヒント：さくらんぼの生産 日本一'
fh=f(52); d.text(((W-tw(d,hint,fh))//2,cy0+22),hint,font=fh,fill=(60,70,90))
fk=f(200); box=200; gk=30
kb=d.textbbox((0,0),'県',font=fk); kw=kb[2]-kb[0]
total=box*2+kw+gk*2; x=(W-total)//2; top=cy0+115; bottom=cy1-30; h=bottom-top; by=top+(h-box)//2
for _ in range(2):
    d.rounded_rectangle((x,by,x+box,by+box),radius=18,outline=(200,30,40),width=12); x+=box+gk
ch=kb[3]-kb[1]; d.text((x-kb[0],top+(h-ch)//2-kb[1]),'県',font=fk,fill=(30,40,60))
im.save('thumb_pref_hard.jpg',quality=92)

# 2) silhouette
im,d,(cx0,cy0,cx1,cy1)=base('60代70代','何県かわかる？','シルエットクイズ')
g=json.load(open('japan.geojson'))
feat=[x for x in g['features'] if x['properties']['nam_ja']=='石川県'][0]
polys=feat['geometry']['coordinates'] if feat['geometry']['type']=='MultiPolygon' else [feat['geometry']['coordinates']]
def area(r): return abs(sum(r[i][0]*r[i-1][1]-r[i-1][0]*r[i][1] for i in range(len(r))))/2
rings=[p[0] for p in polys]; mx=max(area(r) for r in rings); rings=[r for r in rings if area(r)>mx*0.002]
lat0=sum(p[1] for r in rings for p in r)/sum(len(r) for r in rings); k=math.cos(math.radians(lat0))
pts=[(p[0]*k,-p[1]) for r in rings for p in r]
minx=min(p[0] for p in pts); maxx=max(p[0] for p in pts); miny=min(p[1] for p in pts); maxy=max(p[1] for p in pts)
bw,bh=440,345; sc=min(bw/(maxx-minx),bh/(maxy-miny))
ox=cx0+40+(bw-(maxx-minx)*sc)/2; oy=cy0+(cy1-cy0-(maxy-miny)*sc)/2
for r in rings:
    xy=[(ox+(p[0]*k-minx)*sc, oy+(-p[1]-miny)*sc) for p in r]
    d.polygon(xy,fill=(40,55,85))
fk2=f(150); box2=140; g2=18
kb=d.textbbox((0,0),'県',font=fk2); kw=kb[2]-kb[0]
total=box2*2+kw+g2*2; x=cx1-60-total; cy=(cy0+cy1)//2; by=cy-box2//2
for _ in range(2):
    d.rounded_rectangle((x,by,x+box2,by+box2),radius=14,outline=(200,30,40),width=10); x+=box2+g2
d.text((x-kb[0],cy-(kb[3]-kb[1])//2-kb[1]),'県',font=fk2,fill=(30,40,60))
im.save('thumb_silhouette.jpg',quality=92)
