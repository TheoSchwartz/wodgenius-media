import sys,base64,json
sys.path.insert(0,'/home/claude/wodgenius-media/tools');sys.path.insert(0,'/home/claude/wodgenius-media/tools/reels')
from pathlib import Path
from render_slides import font_faces
from parts import SVG
from playwright.sync_api import sync_playwright
O=Path('/tmp/car');PMF='/tmp/fnt/fontsource-permanent-marker-6.0.0/package/files/permanent-marker-latin-400-normal.woff2'
pm=base64.b64encode(open(PMF,'rb').read()).decode()
with sync_playwright() as p:
    b=p.chromium.launch();fp=b.new_page(viewport={'width':1080,'height':880});fp.goto('file:///tmp/s3/fig.html');fp.wait_for_timeout(500)
    def fig(k,t,pre=''):
        return fp.evaluate("([k,t,pre])=>{eval(pre);draw2('kb',k,t);return cv.toDataURL('image/png')}",[k,t,pre])
    qa=fig('qa',1,"M.kb.T.qa=[[0,'sq'],[3,'sq']];M.kb.T.qb=[[0,'hin'],[3,'hin']];HLS.kb.qa=null;HLS.kb.qb=null")
    qb=fig('qb',1);ok=fig('c1',3);ko=fig('w1',3)
    Y='#f3c34f'
    css=font_faces(Path('/home/claude/wodgenius-media/tools/fonts'))+f"""@font-face{{font-family:PM;src:url(data:font/woff2;base64,{pm})}}
body{{margin:0}}.s{{width:1080px;height:1350px;position:relative;overflow:hidden;background:#0e1013;color:#f2efe8;font-family:Inter}}
.pm{{font-family:PM;margin:0}}.b{{font-weight:600;margin:0;font-size:50px;line-height:66px}}.mono{{font-family:'JetBrains Mono';font-weight:700;margin:0}}
.brand{{position:absolute;left:80px;top:64px;display:inline-flex;align-items:center;gap:18px;font:600 30px 'JetBrains Mono';color:#9ba1a8}}.brand svg{{width:40px;height:66px;transform:translateY(-12px)}}.brand .acc{{fill:{Y}}}.brand .accs{{stroke:{Y}}}
.n{{position:absolute;right:80px;top:70px;font:700 30px 'JetBrains Mono';color:#9ba1a8}}.x{{position:absolute;left:80px;right:80px}}img{{position:absolute}}"""
    br=f'<div class="brand">{SVG}<span>@wodgenius</span></div>'
    S=[
f'''{br}<div class="x" style="top:170px"><p class="pm" style="font-size:150px;line-height:160px">Swing.<br><span style="color:{Y}">A ou B ?</span></p></div>
<img src="{qa}" style="left:-90px;top:520px;width:700px"><img src="{qb}" style="left:420px;top:520px;width:700px">
<p class="pm" style="position:absolute;left:200px;top:1110px;font-size:110px">A</p><p class="pm" style="position:absolute;left:720px;top:1110px;font-size:110px">B</p>''',
f'''{br}<div class="n">2/5</div><div class="x" style="top:170px"><p class="pm" style="font-size:200px;line-height:200px;color:{Y}">B.</p>
<p class="b" style="margin-top:30px">Les fesses partent en arrière,<br>les genoux plient à peine.</p></div><img src="{ok}" style="left:90px;top:600px;width:900px">''',
f'''{br}<div class="n">3/5</div><div class="x" style="top:170px"><p class="pm" style="font-size:120px;line-height:130px;color:#ff5c75">A, c’est<br>un squat.</p>
<p class="b" style="margin-top:30px">Les genoux avancent. Tes cuisses<br>travaillent, la kettlebell ne vole pas.</p></div><img src="{ko}" style="left:90px;top:620px;width:900px">''',
f'''{br}<div class="n">4/5</div><div class="x" style="top:200px"><p class="mono" style="font-size:36px;color:#9ba1a8">À FAIRE AVANT TA PROCHAINE SÉANCE</p>
<p class="pm" style="font-size:130px;line-height:140px;margin-top:30px">Le test<br>du mur</p>
<p class="b" style="margin-top:60px;font-size:54px;line-height:74px">Dos au mur, talons à 30 cm.<br><br>Recule les fesses jusqu’à toucher le mur, sans plier les genoux davantage.<br><br><span style="color:{Y}">Cette position, c’est le bas de ton swing.</span></p></div>''',
f'''{br}<div class="n">5/5</div><div class="x" style="top:330px"><p class="pm" style="font-size:150px;line-height:170px">Avant de<br>swiper,<br>tu avais dit<br><span style="color:{Y}">A ou B ?</span></p>
<p class="b" style="margin-top:70px">Une lettre en commentaire.</p></div>''']
    html='<!doctype html><meta charset=utf8><style>'+css+'</style>'+''.join(f'<div class="s" id="s{i}">{x}</div>' for i,x in enumerate(S))
    (O/'c.html').write_text(html);pg=b.new_page(viewport={'width':1080,'height':1350},device_scale_factor=1);pg.goto(f'file://{O}/c.html')
    pg.evaluate("document.fonts.load('80px PM','A')");pg.wait_for_timeout(600)
    for i in range(len(S)):pg.locator(f'#s{i}').screenshot(path=f'{O}/63-swing-a-ou-b-{i+1}.jpg',type='jpeg',quality=94)
    # image seule sandbag (fond clair, pour casser la grille)
    sb=f'''<!doctype html><meta charset=utf8><style>{font_faces(Path('/home/claude/wodgenius-media/tools/fonts'))}@font-face{{font-family:PM;src:url(data:font/woff2;base64,{pm})}}
body{{margin:0}}.s{{width:1080px;height:1350px;background:#ece5d6;color:#16130f;font-family:Inter;position:relative}}.pm{{font-family:PM;margin:0}}
.brand{{position:absolute;left:80px;bottom:70px;display:inline-flex;align-items:center;gap:18px;font:600 30px 'JetBrains Mono';color:#6b655b}}.brand svg{{width:40px;height:66px;transform:translateY(-12px)}}.brand .acc{{fill:#c8901a}}.brand .accs{{stroke:#c8901a}}</style>
<div class="s" id="sb"><div style="position:absolute;left:80px;right:80px;top:100px">
<h1 style="font:400 150px/158px Anton;text-transform:uppercase;margin:0">Un sandbag<br>n’est pas<br><span style="color:#b5121b">une barre.</span></h1>
<p class="pm" style="font-size:64px;line-height:84px;margin-top:50px">Tu ne le tires pas,<br>tu le ramasses.</p>
<p class="pm" style="font-size:64px;line-height:84px;margin-top:34px">Serre-le contre toi,<br>pas au bout des bras.</p>
<p class="pm" style="font-size:64px;line-height:84px;margin-top:34px">D’abord sur les cuisses,<br>ensuite à l’épaule.</p></div>
<div class="brand">{SVG}<span>@wodgenius</span></div></div>'''
    (O/'sb.html').write_text(sb);pg.goto(f'file://{O}/sb.html');pg.evaluate("document.fonts.load('80px PM','A')");pg.wait_for_timeout(600)
    pg.locator('#sb').screenshot(path=f'{O}/64-sandbag-pas-une-barre.jpg',type='jpeg',quality=94)
    b.close()
