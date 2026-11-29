from PIL import Image, ImageDraw, ImageFont
import random, json
F='/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc'
def f(s): return ImageFont.truetype(F,s,index=0)
W,H=1920,1080
BG=(236,242,248)
SPEC={
 "frame":[1920,1080],
 "heading":{"box":[160,50,1760,190],"text":"つづけて 頭の体操しませんか？"},
 "video_left":{"box":[150,230,870,635],"studio":"動画（視聴者に最適）"},
 "video_right":{"box":[1050,230,1770,635],"studio":"再生リスト", "playlist":"間違い探し｜毎日の脳トレ（文字クイズの回は 文字の脳トレ｜毎日1分）"},
 "label_left":{"box":[150,645,870,715],"text":"つぎの おすすめ"},
 "label_right":{"box":[1050,645,1770,715],"text":"ぜんぶ まとめて"},
 "subscribe":{"center":[960,790],"diameter":170,"studio":"チャンネル登録"},
 "subtitle_zone":{"box":[120,910,1800,1060],"note":"こよみ先生の声の字幕だけを置く。ほかの文字は置かない"},
 "duration_sec":20
}
def draw(guide=False):
    im=Image.new('RGB',(W,H),BG); d=ImageDraw.Draw(im)
    random.seed(7)
    for _ in range(220):
        x,y=random.randint(0,W),random.randint(0,H); r=random.randint(2,6)
        d.ellipse((x-r,y-r,x+r,y+r),fill=(255,255,255))
    def tw(t,ft): b=d.textbbox((0,0),t,font=ft); return b[2]-b[0],b
    # heading
    t=SPEC['heading']['text']; ft=f(96); w,b=tw(t,ft)
    x=(W-w)//2-b[0]; y=60-b[1]
    d.text((x,y),t,font=ft,fill=(30,40,60),stroke_width=8,stroke_fill=(255,255,255))
    # frames: slightly larger than element so element covers interior
    for k in ['video_left','video_right']:
        x0,y0,x1,y1=SPEC[k]['box']
        d.rounded_rectangle((x0-14,y0-14,x1+14,y1+14),radius=26,fill=(255,214,0))
        d.rounded_rectangle((x0,y0,x1,y1),radius=10,fill=(40,52,75))
        if guide:
            g=SPEC[k]['studio']; ft2=f(34); w2,b2=tw(g,ft2)
            d.text(((x0+x1)//2-w2//2-b2[0],(y0+y1)//2-20),g,font=ft2,fill=(255,255,255))
    for k in ['label_left','label_right']:
        x0,y0,x1,y1=SPEC[k]['box']; t=SPEC[k]['text']; ft=f(54); w,b=tw(t,ft)
        d.text(((x0+x1)//2-w//2-b[0],y0+8-b[1]),t,font=ft,fill=(30,40,60))
    cx,cy=SPEC['subscribe']['center']; r=SPEC['subscribe']['diameter']//2
    d.ellipse((cx-r-14,cy-r-14,cx+r+14,cy+r+14),fill=(220,20,30))
    d.ellipse((cx-r,cy-r,cx+r,cy+r),fill=(255,255,255))
    if guide:
        ft2=f(30); t='登録'; w2,b2=tw(t,ft2); d.text((cx-w2//2-b2[0],cy-18),t,font=ft2,fill=(220,20,30))
    if guide:
        x0,y0,x1,y1=SPEC['subtitle_zone']['box']
        for xx in range(x0,x1,30): d.line((xx,y0,xx+15,y0),fill=(120,120,120),width=3); d.line((xx,y1,xx+15,y1),fill=(120,120,120),width=3)
        ft2=f(40); t='字幕のスペース（こよみ先生の声）'; w2,b2=tw(t,ft2); d.text(((x0+x1)//2-w2//2,y0+45),t,font=ft2,fill=(120,120,120))
    return im
draw().save('endscreen_template.png')
draw(True).save('endscreen_guide.png')
json.dump(SPEC,open('endscreen_spec.json','w'),ensure_ascii=False,indent=1)
