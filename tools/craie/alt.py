# Reels craie, formes alternatives (58 v2 avant/après au ralenti, 59 v2 question + compteur)
import sys,json,base64,subprocess,numpy as np,cv2
sys.path.insert(0,'/home/claude/wodgenius-media/tools')
from pathlib import Path
from render_slides import font_faces
from playwright.sync_api import sync_playwright
V=sys.argv[1];O=Path('/tmp/alt')/V;O.mkdir(exist_ok=True)
Y='#f3c34f';R='#ff5c75';BG=np.array([0x13,0x10,0x0e],np.uint8);W,H=1080,1920
SVGB=open('/tmp/alt/brand.html').read()
css=f"""@font-face{{font-family:PM;src:url(data:font/woff2;base64,{base64.b64encode(open('/tmp/fnt/fontsource-permanent-marker-6.0.0/package/files/permanent-marker-latin-400-normal.woff2','rb').read()).decode()})}}html,body{{margin:0;background:transparent}}.l{{position:absolute;color:#f2efe8;font-family:Inter;display:none}}
.tc{{font-family:Anton;text-transform:uppercase;margin:0;white-space:nowrap}}.pm{{font-family:PM;margin:0}}.b{{font-weight:600;margin:0}}.mono{{font-family:'JetBrains Mono';font-weight:700;margin:0}}
.brand{{display:inline-flex;align-items:center;gap:20px;font:600 34px/40px 'JetBrains Mono';color:#9ba1a8}}.brand svg{{width:48px;height:78px;transform:translateY(-15px)}}.brand .acc{{fill:#f3c34f}}.brand .accs{{stroke:#f3c34f}}
.pill{{display:inline-block;padding:0 30px;height:96px;line-height:96px;border:5px solid #f2efe8;border-radius:99px;font:400 60px Anton;margin-right:18px}}"""
L={}
def a(id,top,html,left=96,right=96,center=False):L[id]=f'<div class="l" id="{id}" style="top:{top}px;left:{left}px;right:{right}px;{"text-align:center" if center else ""}">{html}</div>'
a('brand',206,SVGB)
if V=='bbj':
    M='bbj'
    a('hook',1110,'<h1 class="tc" style="font-size:114px;line-height:128px">Ton premier <span style="color:'+Y+'">saut</span><br>est trop long</h1>')
    a('hooks',1400,'<p class="b muted" style="font-size:48px;color:#c4c8cd">Une seule erreur. Au ralenti.</p>')
    a('slow',206,'<p class="mono" style="text-align:right;font-size:36px;color:#c4c8cd">RALENTI ×0,5</p>')
    a('av',1110,f'<p class="pm" style="font-size:120px;line-height:140px;color:{R}">Avant</p>')
    a('avc',1270,'<p class="b" style="font-size:58px;line-height:74px">Tu plonges loin,<br>tu atterris assis,<br>tu repars à froid.</p>')
    a('ap',1110,f'<p class="pm" style="font-size:120px;line-height:140px;color:{Y}">Après</p>')
    a('apc',1270,'<p class="b" style="font-size:58px;line-height:74px">Un saut moyen,<br>tu retombes sous toi,<br>tu enchaînes.</p>')
    a('sa',300,f'<p class="pm" style="font-size:64px;color:{R}">Avant</p>');a('sb',1010,f'<p class="pm" style="font-size:64px;color:{Y}">Après</p>')
    a('end',420,'<h2 class="tc" style="font-size:170px;line-height:186px">Saute<br>moins loin.<br><span style="color:'+Y+'">Va plus vite.</span></h2>')
    a('ends',1080,f'<p class="mono" style="font-size:44px;line-height:60px;color:{Y}">Envoie-le au binôme<br>qui part comme une fusée</p>')
    a('cov',1180,'<h1 class="tc" style="font-size:180px;line-height:190px;text-align:center">Ton premier<br><span style="color:'+Y+'">saut</span></h1>',0,0)
    def fig(k):  # (scène, image) -> liste d'appels draw2
        return None
    S=[('hook',90),('w1',150),('c1',150),('cmp',120),('end',105)]
    def calls(s,k):
        t=k/30
        if s=='hook':return [('hook',t)]
        if s=='w1':return [('w1',min(t*.45,2.2))]
        if s=='c1':return [('c1',min(t*.45,2.2))]
        if s=='cmp':return [('w1',min(t,2)),('c1',min(t,2))]
        return []
else:
    M='farm'
    a('hook',280,'<h1 class="tc" style="font-size:140px;line-height:150px">Tu poses<br>tous les<br><span style="color:'+Y+'">combien ?</span></h1>')
    a('m',290,'',)
    a('cu0',1360,'<p class="pm" style="font-size:84px;line-height:100px">Épaules en arrière.</p>')
    a('cu1',1360,'<p class="pm" style="font-size:84px;line-height:100px">Buste droit.</p>')
    a('cu2',1360,f'<p class="pm" style="font-size:84px;line-height:100px;color:{Y}">Petits pas rapides.</p>')
    a('cu3',1360,'<p class="pm" style="font-size:84px;line-height:100px">Tu ne poses pas.</p>')
    a('end',330,'<h2 class="tc" style="font-size:150px;line-height:164px">Et toi,<br>tu poses à<br>combien ?</h2>')
    a('opts',900,''.join(f'<span class="pill">{x}</span>' for x in ['10 m','25 m','50 m']),96,0)
    a('opt2',1020,f'<span class="pill" style="border-color:{Y};color:{Y}">jamais</span>',96,0)
    a('ends',1180,'<p class="b" style="font-size:52px;line-height:68px">Réponds en commentaire.<br>Enregistre pour ta séance de grip.</p>')
    a('cov',300,'<h1 class="tc" style="font-size:180px;line-height:196px;text-align:center">Tu poses<br>tous les<br><span style="color:'+Y+'">combien ?</span></h1>',0,0)
    for d in range(0,55,5):a(f'd{d}',1170,f'<p class="tc" style="text-align:right;font-size:150px;line-height:160px;color:{Y}">{d} m</p>')
    S=[('hook',90),('walk',375),('end',105)]
    def calls(s,k):
        t=k/30
        if s=='hook':return [('hook',min(t,3))]
        if s=='walk':return [('hook',.9+(t%1.6))]
        return []
html=f'<!doctype html><meta charset=utf8><style>{font_faces(Path("/home/claude/wodgenius-media/tools/fonts"))}{css}</style>'+''.join(L.values())
(O/'l.html').write_text(html)
LY={};F={}
with sync_playwright() as p:
    b=p.chromium.launch();pg=b.new_page(viewport={'width':W,'height':H});pg.goto(f'file://{O}/l.html');pg.evaluate("Promise.all([document.fonts.load('80px PM','Avant'),document.fonts.ready])")
    pg.wait_for_timeout(300)
    for id in L:
        r=pg.evaluate("""id=>{document.querySelectorAll('.l').forEach(e=>e.style.display='none');const e=document.getElementById(id);e.style.display='block';const R=document.createRange();let x=0;const w=document.createTreeWalker(e,4);while(w.nextNode()){R.selectNodeContents(w.currentNode);x=Math.max(x,R.getBoundingClientRect().right)}return x}""",id)
        if r>985 and id!='cov':print('OVER',id,r)
        im=cv2.imdecode(np.frombuffer(pg.screenshot(omit_background=True),np.uint8),cv2.IMREAD_UNCHANGED)
        ys,xs=np.where(im[...,3]>0)
        if len(ys)==0:continue
        y,x=ys.min(),xs.min();im=im[y:ys.max()+1,x:xs.max()+1];LY[id]=(y,x,im[...,:3].astype(np.float32),im[...,3:].astype(np.float32)/255)
    fp=b.new_page(viewport={'width':1080,'height':880});fp.goto('file:///tmp/s3/fig.html');fp.wait_for_timeout(500)
    need={c for s,n in S for k in range(n) for c in calls(s,k)}|{('hook',{'bbj':1.5,'farm':1.3}[M])}
    for kk,t in sorted(need):
        d=fp.evaluate("([m,k,t])=>{draw2(m,k,t);return cv.toDataURL('image/jpeg',.95)}",[M,kk,t])
        F[(kk,t)]=cv2.imdecode(np.frombuffer(base64.b64decode(d.split(',')[1]),np.uint8),1)
    b.close()
ease=lambda x:1-(1-min(max(x,0),1))**3
def put(fr,id,al=1,dy=0):
    if al<=0 or id not in LY:return
    y,x,c,a_=LY[id];y+=int(round(dy));h,w=a_.shape[:2];r=fr[y:y+h,x:x+w];a_=a_*al
    fr[y:y+h,x:x+w]=(r*(1-a_)+c*a_+.5).astype(np.uint8)
def paste(fr,g,top,sc=1.0):
    if sc!=1:g=cv2.resize(g,None,fx=sc,fy=sc,interpolation=cv2.INTER_AREA)
    h,w=g.shape[:2];x=(W-w)//2;fr[top:top+h,x:x+w]=np.where(g.max(2,keepdims=True)>25,g,fr[top:top+h,x:x+w])
def comp(s,k):
    fr=np.empty((H,W,3),np.uint8);fr[:]=BG;t=k/30;put(fr,'brand')
    an=lambda id,t0:put(fr,id,ease((t-t0)/.35),(1-ease((t-t0)/.35))*36)
    cs=calls(s,k)
    if M=='bbj':
        if s=='cmp':paste(fr,F[cs[0]],330,.72);paste(fr,F[cs[1]],1040,.72);an('sa',0);an('sb',.15)
        elif cs:paste(fr,F[cs[0]],240)
        if s=='hook':put(fr,'hook');put(fr,'hooks')
        if s=='w1':put(fr,'slow');an('av',0);an('avc',.3)
        if s=='c1':put(fr,'slow');an('ap',0);an('apc',.3)
        if s=='end':an('end',0);an('ends',.6)
    else:
        if cs:paste(fr,F[cs[0]],470)
        if s=='hook':put(fr,'hook')
        if s=='walk':
            put(fr,'hook',1-ease(t/.3));d=min(50,int(t/12*55)//5*5);put(fr,f'd{d}',1,-870)
            i=min(3,int(t/3.1));an(f'cu{i}',i*3.1)
        if s=='end':an('end',0);an('opts',.3);an('opt2',.5);an('ends',.8)
    return fr
fr=[(s,k) for s,n in S for k in range(n)];T=len(fr)/30;print(V,T)
if len(sys.argv)>2:
    acc=0;ims=[]
    for s,n in S:ims+=[comp(s,min(n-1,20)),comp(s,n-1)]
    cv2.imwrite(f'{O}/chk.jpg',np.hstack([cv2.resize(i,(270,480)) for i in ims]));sys.exit()
c=np.empty((H,W,3),np.uint8);c[:]=BG;put(c,'brand');paste(c,F[('hook',{'bbj':1.5,'farm':1.3}[M])],{'bbj':240,'farm':880}[M]);put(c,'cov')
cv2.imwrite(f'{O}/cover.jpg',c,[cv2.IMWRITE_JPEG_QUALITY,95])
ff=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','bgr24','-s','1080x1920','-r','30','-i','-','-i',f'{O}/m.wav','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-preset','medium','-tune','animation','-crf','10','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:a','aac','-b:a','192k','-ar','48000','-shortest','-movflags','+faststart',f'{O}/reel.mp4'],stdin=subprocess.PIPE)
for q in fr:ff.stdin.write(comp(*q).tobytes())
ff.stdin.close();print('ffmpeg',ff.wait())
