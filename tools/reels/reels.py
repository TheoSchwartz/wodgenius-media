"""Rend les Reels WOD Genius (1080x1920, 30 fps) à partir de scènes HTML animées.
Usage : python3 reels.py <sortie_dir> [slug ...] [--frames t1,t2]  (--frames : PNG de contrôle seulement)
"""
import sys, os, subprocess, wave
from pathlib import Path
import numpy as np

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from parts import SVG
from render_slides import font_faces
from playwright.sync_api import sync_playwright

W, H, FPS = 1080, 1920, 30
BEEPS = False  # bips jugés pénibles : la musique vient de loop.py / music.py
FONTS = HERE.parent / 'fonts'

CSS = """
html,body{margin:0;background:#0e1013}
#v{position:relative;width:1080px;height:1920px;overflow:hidden;background:#0e1013;color:#f2efe8;font-family:Inter,sans-serif}
.a{position:absolute;left:96px;right:150px;opacity:0;will-change:transform,opacity}
.tag{display:inline-flex;align-items:center;height:64px;padding:0 32px;border-radius:999px;font-family:'JetBrains Mono',monospace;font-size:30px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;background:#f3c34f;color:#0e1013}
.tag.ol{background:transparent;border:3px solid #f3c34f;color:#f3c34f;height:58px}
.mono{font-family:'JetBrains Mono',monospace}
.ch{color:#f3c34f}.muted{color:#c4c8cd}
.tc{font-family:Anton,sans-serif;font-size:170px;line-height:200px;text-transform:uppercase;margin:0}
.ts{font-family:Anton,sans-serif;font-size:110px;line-height:132px;text-transform:uppercase;margin:0}
.hero{font-family:'JetBrains Mono',monospace;font-weight:700;letter-spacing:-.04em;color:#f3c34f;margin:0}
.b{font-size:50px;line-height:66px;font-weight:600;margin:0}
/* Lisibilité après recompression d'Instagram (22 déc. 2026) : texte courant en 600, gris éclairci. */
.row{display:flex;justify-content:space-between;align-items:baseline;padding:30px 0;border-top:2px solid #2a2e35;font-size:48px;line-height:58px}
.rk{font-family:'JetBrains Mono',monospace;font-size:32px;font-weight:600;color:#c4c8cd}
.brand{position:absolute;left:96px;top:262px;display:inline-flex;align-items:center;gap:20px;font-family:'JetBrains Mono',monospace;font-size:34px;line-height:40px;font-weight:600;color:#9ba1a8}
.brand svg{width:48px;height:78px;display:block;transform:translateY(-15px)}
.brand .acc{fill:#f3c34f}.brand .accs{stroke:#f3c34f}
.hl{color:#5e646c;transition:none}
.vbar{width:46px;border-radius:8px 8px 0 0;transform-origin:bottom center}
.grp{flex:1;display:flex;justify-content:center;align-items:flex-end;gap:10px}
.col{display:flex;flex-direction:column;align-items:center;gap:8px}
.v{font-family:'JetBrains Mono',monospace;font-size:28px;line-height:32px;color:#9ba1a8}
.vA{color:#f3c34f;font-weight:700}
.xl{flex:1;text-align:center;font-family:'JetBrains Mono',monospace;font-size:30px;color:#9ba1a8}
.pill{display:inline-flex;align-items:center;height:76px;padding:0 36px;border-radius:999px;border:3px solid #f3c34f;color:#f2efe8;font-size:42px}
.step2{display:flex;align-items:baseline;gap:24px;padding:28px 0;border-top:2px solid #2a2e35}
.card2{background:#1a1d22;border-radius:24px;padding:36px 48px}
.stamp{display:inline-block;padding:8px 36px;border:6px solid #f3c34f;border-radius:16px;color:#f3c34f;font-family:Anton,sans-serif;font-size:110px;line-height:130px;text-transform:uppercase;transform:rotate(-6deg)}
.bar{height:56px;border-radius:0 10px 10px 0;background:#5e646c;transform-origin:left center}
"""

JS = """
const ease = x => 1 - Math.pow(1 - Math.min(Math.max(x,0),1), 3);
function frame(t){
  for (const e of document.querySelectorAll('.a')){
    const i = +e.dataset.in, o = e.dataset.out ? +e.dataset.out : 1e9;
    const pi = ease((t - i) / 0.4), po = ease((t - o) / 0.3);
    e.style.opacity = (pi * (1 - po)).toFixed(3);
    e.style.transform = `translateY(${((1 - pi) * 48 - po * 24).toFixed(1)}px)`;
  }
  for (const e of document.querySelectorAll('.cnt')){
    const [a, b, t0, t1] = [+e.dataset.from, +e.dataset.to, +e.dataset.t0, +e.dataset.t1];
    const p = Math.min(Math.max((t - t0) / (t1 - t0), 0), 1);
    const v = a + (b - a) * (e.dataset.lin ? p : ease(p));
    const f = e.dataset.fmt;
    if (f === 'time') { const s = Math.floor(v); e.textContent = Math.floor(s/60) + ':' + String(s%60).padStart(2,'0'); }
    else if (f === 'ceil') e.textContent = Math.ceil(v - 1e-6);
    else if (f === 'half') { const r = Math.round(v*2)/2; e.textContent = String(r).replace('.', ','); }
    else e.textContent = Math.round(v);
  }
  for (const e of document.querySelectorAll('.hl')){
    e.style.color = t >= +e.dataset.on ? '#f3c34f' : '#5e646c';
  }
  for (const e of document.querySelectorAll('.growy')){
    const p = ease((t - +e.dataset.t0) / 0.6);
    e.style.transform = `scaleY(${p.toFixed(3)})`;
  }
  for (const e of document.querySelectorAll('.lin')){
    const p = Math.min(Math.max((t - +e.dataset.t0) / (+e.dataset.t1 - +e.dataset.t0), 0), 1);
    e.style.transform = `scaleX(${p.toFixed(4)})`;
  }
  for (const e of document.querySelectorAll('.grow')){
    const p = ease((t - +e.dataset.t0) / 0.6);
    e.style.transform = `scaleX(${p.toFixed(3)})`;
  }
  if (window.scene) window.scene(t);
}
"""

OFFSET = 150   # contenu centré dans la zone utile (sous la barre du haut, au-dessus du pseudo et de la légende)

def A(t_in, t_out, top, inner, extra=''):
    top += OFFSET
    o = f' data-out="{t_out}"' if t_out else ''
    return f'<div class="a" data-in="{t_in}"{o} style="top:{top}px;{extra}">{inner}</div>'

BRAND = f'<div class="brand">{SVG}<span>@wodgenius</span></div>'

# ---------------- Fran (17 s) ----------------
def fran():
    e = []
    e.append(A(0.0, 3.2, 300, '<span class="tag">Benchmark</span>'))
    e.append(A(0.15, 3.2, 420, '<h1 class="tc" style="font-size:300px;line-height:320px">Fran</h1>'))
    e.append(A(0.45, 3.2, 760, '<p class="hero" style="font-size:190px;line-height:200px">21-15-9</p>'))
    e.append(A(0.9, 3.2, 1010, '<p class="b" style="font-size:60px;line-height:76px">Tu connais ton temps ?</p>'))
    e.append(A(3.4, 7.8, 300, '<h2 class="ts">Le WOD</h2>'))
    rows = [('FORMAT', 'Pour le temps'), ('REPS', '<span class="mono ch" style="font-weight:700">21-15-9</span>'),
            ('MOUVEMENT 1', 'Thruster'), ('MOUVEMENT 2', 'Pull-up'), ('CHARGE RX', '43 kg · 29 kg')]
    for k, (a, b) in enumerate(rows):
        e.append(A(3.7 + k * 0.4, 7.8, 500 + k * 120, f'<div class="row"><span class="rk">{a}</span><span style="font-weight:600">{b}</span></div>'))
    e.append(A(8.0, 12.4, 300, '<span class="tag ol">Exemple illustratif</span>'))
    e.append(A(8.1, 12.4, 440, '<p class="b muted">Fran scaled, chrono en main</p>'))
    e.append(A(8.1, 12.4, 560, '<p class="hero cnt" data-from="0" data-to="365" data-t0="8.4" data-t1="11.0" data-fmt="time" data-lin="1" style="font-size:280px;line-height:300px">0:00</p>'))
    e.append(A(8.2, 12.4, 920, '<p class="mono" style="font-size:110px;line-height:130px;font-weight:700;margin:0">'
               '<span class="hl" data-on="8.4">21</span> <span class="muted">·</span> <span class="hl" data-on="9.4">15</span> <span class="muted">·</span> <span class="hl" data-on="10.2">9</span></p>'))
    e.append(A(11.1, 12.4, 1110, '<p class="b">Temps final : <span class="mono ch" style="font-weight:700">6:05</span></p>'))
    e.append(A(12.6, None, 420, '<h2 class="tc">Note<br>ton temps</h2>'))
    e.append(A(13.0, None, 860, '<p class="b">Même version, même standards. Refais-le dans quelques mois : le chrono dira le reste.</p>'))
    e.append(A(13.6, None, 1150, '<p class="mono ch" style="font-size:42px;line-height:56px;font-weight:700;margin:0">Enregistre · Partage à ton binôme</p>'))
    return ''.join(e), 17.0, []

# ---------------- RPE (20 s) ----------------
def rpe():
    e = []
    e.append(A(0.0, 3.2, 300, '<span class="tag">Data</span>'))
    e.append(A(0.15, 3.2, 440, '<p class="hero" style="font-size:300px;line-height:300px">8/10</p>'))
    e.append(A(0.5, 3.2, 780, '<h1 class="tc">Ton effort<br>a une note</h1>'))
    e.append(A(3.4, 9.6, 300, '<h2 class="ts">L\'échelle RPE</h2>'))
    scale = [('10', 'Plus aucune rep possible', 100, True), ('9', '1 rep en réserve', 85, False),
             ('8', '2 reps en réserve', 70, False), ('7', '3 reps en réserve', 55, False)]
    for k, (n, lab, w, acc) in enumerate(scale):
        t = 3.8 + k * 0.8
        col = '#f3c34f' if acc else '#5e646c'
        e.append(A(t, 9.6, 480 + k * 205,
                   f'<div style="display:flex;align-items:baseline;gap:28px"><span class="mono" style="font-size:72px;font-weight:700;width:110px;color:{"#f3c34f" if acc else "#f2efe8"}">{n}</span>'
                   f'<span class="b">{lab}</span></div>'
                   f'<div class="bar grow" data-t0="{t}" style="width:{w}%;margin-top:18px;background:{col}"></div>'))
    e.append(A(9.8, 15.0, 300, '<span class="tag ol">Exemple illustratif</span>'))
    e.append(A(9.9, 15.0, 440, '<h2 class="ts">Même charge,<br>moins d\'effort</h2>'))
    e.append(A(10.3, 15.0, 740, '<p class="b muted">Squat 80 kg × 5 · 4 semaines</p>'))
    e.append(A(10.5, 15.0, 860, '<p class="hero" style="font-size:190px;line-height:220px">RPE&nbsp;<span class="cnt" data-from="9" data-to="7" data-t0="11.0" data-t1="12.8" data-fmt="half">9</span></p>'))
    e.append(A(13.0, 15.0, 1180, '<p class="b">Le même travail coûte moins cher : tu progresses.</p>'))
    e.append(A(15.2, None, 420, '<h2 class="tc">Note-le</h2>'))
    e.append(A(15.6, None, 680, '<p class="b">Un chiffre de 1 à 10 après chaque WOD. Dix secondes, et tes séances deviennent comparables.</p>'))
    e.append(A(16.3, None, 1040, '<p class="mono ch" style="font-size:40px;line-height:56px;font-weight:700;margin:0">L\'app WOD Genius arrive.<br>Suis @wodgenius</p>'))
    return ''.join(e), 20.0, []

# ---------------- Hollow ----------------
def figure(step):
    s = 'stroke="#f2efe8" stroke-width="26" stroke-linecap="round" stroke-linejoin="round" fill="none"'
    out = ['<line x1="0" y1="392" x2="900" y2="392" stroke="#2a2e35" stroke-width="4"/>']
    arm = (30, 196) if step == 4 else (420, 282)
    out.append(f'<line x1="215" y1="290" x2="{arm[0]}" y2="{arm[1]}" {s}/>')
    out.append(f'<path d="M215 290 Q330 362 470 364" {s}/>')
    tuck = '<polyline points="470,364 545,215 665,245" ' + s + '/>'
    ext = '<line x1="470" y1="364" x2="850" y2="282" ' + s + '/>'
    out += {1: [tuck], 2: [ext, tuck], 3: [ext], 4: [ext]}[step]
    out.append('<circle cx="150" cy="246" r="40" fill="#0e1013" stroke="#f2efe8" stroke-width="20"/>')
    out.append('<circle cx="380" cy="376" r="14" fill="#f3c34f"/>')
    return f'<svg viewBox="0 0 900 420" width="834" height="389">{"".join(out)}</svg>'

def hollow():
    e = []
    e.append(A(0.0, 3.2, 300, '<span class="tag">Scaling</span>'))
    e.append(A(0.15, 3.2, 420, '<h1 class="tc">Le hollow<br>avant le<br>kipping</h1>'))
    e.append(A(0.7, 3.2, 1080, '<p class="b muted">La position de base de la gym, en 4 étapes.</p>'))
    e.append(A(3.4, 14.1, 300, '<h2 class="ts">4 étapes</h2>'))
    steps = ['Genoux pliés, bras le long du corps', 'Une jambe tendue, l\'autre pliée',
             'Deux jambes tendues, bras le long du corps', 'Jambes tendues, bras derrière la tête']
    for k, txt in enumerate(steps):
        t0 = 3.7 + k * 2.6
        t1 = t0 + 2.6 if k < 3 else 14.1
        e.append(A(t0, t1, 540, figure(k + 1)))
        e.append(A(t0, t1, 980, f'<p class="mono ch" style="font-size:44px;font-weight:700;margin:0">ÉTAPE 0{k+1}</p><p class="b" style="margin-top:16px">{txt}</p>'))
    e.append(A(3.8, 14.1, 1250, '<p class="b muted" style="font-size:40px;line-height:54px"><span class="ch">●</span> bas du dos plaqué au sol</p>'))
    e.append(A(14.3, None, 420, '<h2 class="tc">Gaine<br>d\'abord</h2>'))
    e.append(A(14.7, None, 860, '<p class="b">Le bas du dos décolle ? Reviens à l\'étape d\'avant.</p>'))
    e.append(A(15.2, None, 1060, '<p class="mono ch" style="font-size:42px;line-height:56px;font-weight:700;margin:0">Enregistre · Partage</p>'))
    return ''.join(e), 18.5, []

# ---------------- Reels du lot 1 (novembre, week-ends) ----------------
def vbars(pairs, t0, step, scale, hmax):
    out = []
    for k, (a, b) in enumerate(pairs):
        t = t0 + k * step
        def bar(v, acc):
            if v is None:
                return '<div class="col"><span class="v">–</span><div style="width:46px;height:0"></div></div>'
            return (f'<div class="col"><span class="v{" vA" if acc else ""}">{v}</span>'
                    f'<div class="vbar growy" data-t0="{t}" style="height:{int(v*scale)}px;background:{"#f3c34f" if acc else "#5e646c"}"></div></div>')
        out.append(f'<div class="grp">{bar(a, True)}{bar(b, False)}</div>')
    return f'<div style="display:flex;align-items:flex-end;height:{hmax}px;border-bottom:2px solid #2a2e35">{"".join(out)}</div>'

def pacing():
    e = []
    e.append(A(0.0, 3.2, 300, '<span class="tag">Data</span>'))
    e.append(A(0.15, 3.2, 420, '<p class="hero" style="font-size:230px;line-height:240px">8 vs 6</p>'))
    e.append(A(0.5, 3.2, 700, '<h1 class="tc">Départ<br>canon ?</h1>'))
    e.append(A(0.9, 3.2, 1120, '<p class="b muted">AMRAP 12 min : qui fait le plus de tours ?</p>'))
    e.append(A(3.4, 9.4, 300, '<span class="tag ol">Exemple illustratif</span>'))
    e.append(A(3.5, 9.4, 400, '<h2 class="ts">Temps par tour</h2>'))
    e.append(A(3.7, 9.4, 560, '<div style="display:flex;gap:40px"><span class="b" style="font-size:38px"><span class="ch">■</span> Rythme régulier</span><span class="b muted" style="font-size:38px">■ Départ canon</span></div>'))
    pairs = [(88, 70), (88, 80), (89, 95), (90, 110), (90, 125), (91, 140)]
    e.append(A(3.9, 9.4, 660, vbars(pairs, 4.1, 0.5, 3.4, 520)))
    e.append(A(4.0, 9.4, 1200, '<div style="display:flex">' + ''.join(f'<span class="xl">T{k+1}</span>' for k in range(6)) + '</div>'))
    e.append(A(7.0, 9.4, 1270, '<p class="b muted" style="font-size:40px;line-height:54px">Secondes par tour. Le départ canon ralentit à chaque tour.</p>'))
    e.append(A(9.6, 13.8, 340, '<h2 class="ts">En 12 minutes</h2>'))
    e.append(A(10.0, 13.8, 560, '<p class="hero" style="font-size:220px;line-height:230px">8<span style="font-size:70px;letter-spacing:0;margin-left:28px">tours</span></p><p class="b ch">Rythme régulier</p>'))
    e.append(A(10.6, 13.8, 900, '<p class="hero" style="font-size:220px;line-height:230px;color:#5e646c">6<span style="font-size:70px;letter-spacing:0;margin-left:28px">tours</span></p><p class="b muted">Départ canon</p>'))
    e.append(A(14.0, None, 300, '<h2 class="ts">Ton plan</h2>'))
    for k, (l, txt) in enumerate([('A', 'Premier tour à 85–90 % de ton max'), ('B', 'Même découpage des reps à chaque tour'), ('C', 'Accélère dans les 2 dernières minutes')]):
        e.append(A(14.3 + k * 0.6, None, 500 + k * 170, f'<div class="step2"><span class="mono ch" style="font-size:56px;font-weight:700;width:80px">{l}</span><span class="b">{txt}</span></div>'))
    e.append(A(16.3, None, 1080, '<p class="mono ch" style="font-size:42px;line-height:56px;font-weight:700;margin:0">Enregistre · Partage</p>'))
    return ''.join(e), 19.5, []

def tabata():
    e = []
    e.append(A(0.0, 3.2, 300, '<span class="tag">Tabata</span>'))
    e.append(A(0.15, 3.2, 420, '<p class="hero" style="font-size:240px;line-height:250px">20/10</p>'))
    e.append(A(0.5, 3.2, 700, '<h1 class="tc">3 erreurs<br>à éviter</h1>'))
    e.append(A(0.9, 3.2, 1120, '<p class="b muted">8 rounds, 4 minutes. Pas le droit de les gâcher.</p>'))
    errs = [('Partir<br>à 100 %', 'Ton score, c\'est ton round le plus faible. Un départ à fond le fait chuter.', None),
            ('Un mouvement<br>trop technique', 'À la fatigue, la technique se dégrade. Privilégie :', ['Air squats', 'Burpees', 'Rameur', 'Vélo']),
            ('Ne pas<br>compter', 'Note tes reps à chaque round : c\'est le seul moyen de connaître ton vrai score.', None)]
    for k, (title, txt, pills) in enumerate(errs):
        t0 = 3.4 + k * 4.2; t1 = t0 + 4.0
        e.append(A(t0, t1, 300, f'<p class="mono ch" style="font-size:48px;font-weight:700;margin:0">ERREUR {k+1}</p>'))
        e.append(A(t0 + 0.2, t1, 400, f'<h2 class="ts">{title}</h2>'))
        e.append(A(t0 + 0.7, t1, 700, f'<p class="b">{txt}</p>'))
        if pills:
            e.append(A(t0 + 1.2, t1, 920, '<div style="display:flex;flex-wrap:wrap;gap:20px">' + ''.join(f'<span class="pill">{p}</span>' for p in pills) + '</div>'))
    e.append(A(16.2, None, 420, '<h2 class="tc">4 minutes<br>bien faites</h2>'))
    e.append(A(16.6, None, 860, '<p class="b">Un mouvement simple, un rythme régulier, et de quoi noter.</p>'))
    e.append(A(17.1, None, 1060, '<p class="mono ch" style="font-size:42px;line-height:56px;font-weight:700;margin:0">Enregistre · Partage</p>'))
    return ''.join(e), 20.0, []

def emom():
    e = []
    e.append(A(0.0, 3.2, 300, '<span class="tag">EMOM</span>'))
    e.append(A(0.15, 3.2, 420, '<p class="hero" style="font-size:240px;line-height:250px">00:40</p>'))
    e.append(A(0.5, 3.2, 700, '<h1 class="tc">La règle<br>des 40 s</h1>'))
    e.append(A(0.9, 3.2, 1120, '<p class="b muted">Pour tenir jusqu\'à la dernière minute.</p>'))
    e.append(A(3.4, 8.4, 300, '<h2 class="ts">Le principe</h2>'))
    e.append(A(3.8, 8.4, 480, '<p class="b">Chaque minute se partage entre travail et repos.</p>'))
    e.append(A(4.3, 8.4, 700, '<div style="display:flex;height:96px;border-radius:12px;overflow:hidden">'
               '<div class="grow" data-t0="4.5" style="width:66.7%;background:#f3c34f;transform-origin:left"></div>'
               '<div class="grow" data-t0="5.0" style="width:33.3%;background:#5e646c;transform-origin:left"></div></div>'
               '<div style="display:flex;justify-content:space-between;margin-top:20px" class="mono"><span class="ch" style="font-size:36px;font-weight:700">TRAVAIL · 40 s</span><span class="muted" style="font-size:36px">REPOS · 20 s</span></div>'))
    e.append(A(5.6, 8.4, 960, '<p class="b">Si le travail mange toute la minute, tout s\'effondre.</p>'))
    e.append(A(8.6, 13.0, 360, '<p class="hero" style="font-size:180px;line-height:200px">30–40 s</p>'))
    e.append(A(9.0, 13.0, 620, '<h2 class="ts">de travail<br>par minute</h2>'))
    e.append(A(9.6, 13.0, 930, '<p class="b">Garde au moins <span class="ch" style="font-weight:600">20 s de repos</span> : c\'est ce qui te fait tenir.</p>'))
    e.append(A(13.2, None, 300, '<h2 class="ts">Ajuste<br>en direct</h2>'))
    e.append(A(13.6, None, 600, '<div class="card2"><p class="rk" style="margin:0">MINUTE 1 FINIE APRÈS 45 S ?</p><p class="b" style="margin-top:12px;font-weight:600">Retire 2 reps dès la minute 2.</p></div>'))
    e.append(A(14.4, None, 870, '<div class="card2"><p class="rk" style="margin:0">FINIE EN 25 S ?</p><p class="b" style="margin-top:12px;font-weight:600">Ajoute 1 à 2 reps la prochaine fois.</p></div>'))
    e.append(A(15.4, None, 1160, '<p class="mono ch" style="font-size:42px;line-height:56px;font-weight:700;margin:0">Enregistre · Partage à ton binôme</p>'))
    return ''.join(e), 19.0, []

def scaling():
    e = []
    e.append(A(0.0, 3.2, 300, '<span class="tag">Scaling</span>'))
    e.append(A(0.15, 3.2, 420, '<p class="hero" style="font-size:220px;line-height:220px">3</p>'))
    e.append(A(0.5, 3.2, 660, '<h1 class="tc">Scaler<br>n\'est pas<br>tricher</h1>'))
    e.append(A(3.4, 7.6, 300, '<h2 class="ts">La règle d\'or</h2>'))
    e.append(A(3.8, 7.6, 520, '<p class="b">Garde le stimulus : même durée, même intensité.</p>'))
    e.append(A(4.6, 7.6, 720, '<p class="b" style="font-weight:600">Change tout le reste.</p>'))
    levers = [('La charge', 'Thruster', '40 kg', '30 kg'), ('Le volume', 'Reps', '21-15-9', '15-12-9'), ('Le mouvement', 'Gym', 'Pull-up', 'Ring row')]
    for k, (name, what, a, b) in enumerate(levers):
        t0 = 7.8 + k * 2.8; t1 = t0 + 2.6
        e.append(A(t0, t1, 300, f'<p class="mono ch" style="font-size:48px;font-weight:700;margin:0">LEVIER {k+1}</p>'))
        e.append(A(t0 + 0.15, t1, 400, f'<h2 class="ts">{name}</h2>'))
        e.append(A(t0 + 0.5, t1, 640, f'<p class="rk" style="margin:0">{what.upper()}</p><p class="mono" style="font-size:72px;line-height:90px;font-weight:700;margin:12px 0 0"><span class="muted">{a}</span> <span class="ch">→ {b}</span></p>'))
    e.append(A(16.4, None, 420, '<h2 class="tc">Pas d\'ego</h2>'))
    e.append(A(16.8, None, 680, '<p class="b">Le meilleur WOD est celui que tu finis avec une technique propre.</p>'))
    e.append(A(17.3, None, 920, '<p class="mono ch" style="font-size:42px;line-height:56px;font-weight:700;margin:0">Enregistre · Partage à ton binôme</p>'))
    return ''.join(e), 20.0, []

# ---------------- Nouveaux formats (week-ends de novembre) ----------------
def cindy():
    e = []
    e.append(A(0.0, 3.4, 300, '<span class="tag">WOD du week-end</span>'))
    e.append(A(0.15, 3.4, 420, '<p class="hero" style="font-size:230px;line-height:240px">20:00</p>'))
    e.append(A(0.5, 3.4, 700, '<h1 class="tc" style="font-size:240px;line-height:260px">Cindy</h1>'))
    e.append(A(0.9, 3.4, 1000, '<p class="b muted">Un benchmark classique à faire ce week-end.</p>'))
    e.append(A(3.6, 9.0, 300, '<h2 class="ts">Le WOD</h2>'))
    rows = [('FORMAT', 'AMRAP 20 min'), ('1', '5 pull-ups'), ('2', '10 push-ups'), ('3', '15 air squats'), ('SCORE', 'Tours + reps')]
    for k, (a, b) in enumerate(rows):
        e.append(A(4.0 + k * 0.5, 9.0, 500 + k * 120, f'<div class="row"><span class="rk">{a}</span><span style="font-weight:600">{b}</span></div>'))
    e.append(A(9.2, 13.6, 300, '<h2 class="ts">Version<br>scaled</h2>'))
    e.append(A(9.6, 13.6, 600, '<div class="row"><span class="rk">PULL-UP</span><span style="font-weight:600"><span class="ch">→</span> Ring row</span></div>'))
    e.append(A(10.1, 13.6, 720, '<div class="row"><span class="rk">PUSH-UP</span><span style="font-weight:600"><span class="ch">→</span> Mains surélevées</span></div>'))
    e.append(A(10.6, 13.6, 880, '<p class="b">Même durée, même rythme : garde-toi en mouvement 20 minutes.</p>'))
    e.append(A(13.8, None, 300, '<span class="tag ol">Top départ</span>'))
    e.append(A(13.9, None, 420, '<p class="hero cnt" data-from="1200" data-to="1194" data-t0="14.2" data-t1="20.2" data-fmt="time" data-lin="1" style="font-size:280px;line-height:300px">20:00</p>'))
    e.append(A(14.4, None, 800, '<p class="b">Poste ton score en commentaire : <span class="ch" style="font-weight:600">tours + reps</span>, RX ou scaled.</p>'))
    e.append(A(15.0, None, 1060, '<p class="mono ch" style="font-size:42px;line-height:56px;font-weight:700;margin:0">Enregistre pour ce week-end</p>'))
    return ''.join(e), 19.5, []

def quiz():
    e = []
    e.append(A(0.0, 3.0, 300, '<span class="tag">Quiz</span>'))
    e.append(A(0.15, 3.0, 420, '<h1 class="tc">Devine<br>le WOD</h1>'))
    e.append(A(0.6, 3.0, 860, '<p class="b muted">3 benchmarks célèbres. Réponds avant la fin du compte à rebours.</p>'))
    wods = [('Grace', ['30 clean & jerks', '61 kg · 43 kg', 'Pour le temps']),
            ('Helen', ['3 tours', '400 m de course', '21 kettlebell swings', '12 pull-ups']),
            ('Murph', ['1,6 km de course', '100 pull-ups', '200 push-ups', '300 squats', '1,6 km de course'])]
    for k, (name, lines) in enumerate(wods):
        t0 = 3.2 + k * 5.2; t1 = t0 + 5.0
        e.append(A(t0, t1, 300, f'<p class="mono muted" style="font-size:40px;font-weight:700;margin:0">WOD {k+1}/3</p>'))
        body = ''.join(f'<div class="row" style="padding:22px 0"><span style="font-weight:600">{l}</span></div>' for l in lines)
        e.append(A(t0 + 0.2, t1, 400, f'<div style="border-bottom:2px solid #2a2e35">{body}</div>'))
        e.append(A(t0 + 1.4, t0 + 3.4, 1080, f'<p class="hero cnt" data-from="3" data-to="0.6" data-t0="{t0 + 1.4}" data-t1="{t0 + 3.4}" data-lin="1" style="font-size:150px;line-height:160px">3</p>'))
        e.append(A(t0 + 3.5, t1, 1060, f'<h2 class="tc ch" style="font-size:180px;line-height:200px">{name}</h2>'))
    e.append(A(18.8, None, 420, '<h2 class="tc">Ton score ?</h2>'))
    e.append(A(19.2, None, 660, '<p class="b">Combien en as-tu trouvé sur 3 ? Dis-le en commentaire.</p>'))
    e.append(A(19.7, None, 880, '<p class="mono ch" style="font-size:42px;line-height:56px;font-weight:700;margin:0">Partage à ton binôme</p>'))
    return ''.join(e), 22.0, []

def sac():
    e = []
    e.append(A(0.0, 3.2, 300, '<span class="tag">Box</span>'))
    e.append(A(0.15, 3.2, 420, '<p class="hero" style="font-size:240px;line-height:240px">7</p>'))
    e.append(A(0.5, 3.2, 680, '<h1 class="tc"><span class="ch">Essentiels</span><br>dans ton<br>sac de box</h1>'))
    items = ['Corde à sauter', 'Gourde', 'Serviette', 'Maniques', 'Bandes de poignets', 'Chaussures stables', 'De quoi noter tes scores']
    e.append(A(3.4, 12.2, 300, '<h2 class="ts">Les essentiels</h2>'))
    for k, it in enumerate(items):
        last = k == len(items) - 1
        e.append(A(3.8 + k * 0.7, 12.2, 460 + k * 122,
                   f'<div style="display:flex;align-items:center;gap:28px;padding:24px 0;border-top:2px solid #2a2e35">'
                   f'<span class="mono ch" style="font-size:44px;font-weight:700">✓</span><span class="b"{" style=\"font-weight:600;color:#f3c34f\"" if last else ""}>{it}</span></div>'))
    e.append(A(12.4, 16.2, 300, '<p class="mono ch" style="font-size:44px;font-weight:700;margin:0">LE PLUS OUBLIÉ</p>'))
    e.append(A(12.6, 16.2, 400, '<h2 class="ts">Noter<br>ses scores</h2>'))
    e.append(A(13.2, 16.2, 700, '<p class="b">Sans trace de tes séances, impossible de voir ta progression.</p>'))
    e.append(A(16.4, None, 420, '<h2 class="tc">Et dans<br>ton sac ?</h2>'))
    e.append(A(16.8, None, 860, '<p class="b">Dis-nous ce qu\'on a oublié en commentaire.</p>'))
    e.append(A(17.3, None, 1060, '<p class="mono ch" style="font-size:40px;line-height:56px;font-weight:700;margin:0">L\'app WOD Genius arrive :<br>timer + suivi des PR</p>'))
    return ''.join(e), 20.5, []

def mythes():
    e = []
    e.append(A(0.0, 3.2, 300, '<span class="tag">Mythe ou réalité</span>'))
    e.append(A(0.15, 3.2, 420, '<h1 class="tc"><span class="ch">3 idées<br>reçues</span><br>de box</h1>'))
    myths = [('« Pas de courbatures = séance ratée »', 'Les courbatures ne disent pas si ta séance était bonne. Ta progression se lit dans tes scores.'),
             ('« Scaled = moins efficace »', 'Un WOD bien scalé garde le stimulus prévu. Souvent plus utile qu\'un RX subi.'),
             ('« Plus lourd = mieux »', 'Une charge que tu bouges proprement et vite sert mieux le WOD qu\'une charge qui te bloque.')]
    for k, (claim, real) in enumerate(myths):
        t0 = 3.4 + k * 5.4; t1 = t0 + 5.2
        e.append(A(t0, t1, 300, f'<p class="mono muted" style="font-size:40px;font-weight:700;margin:0">IDÉE {k+1}/3</p>'))
        e.append(A(t0 + 0.2, t1, 400, f'<p class="b" style="font-size:66px;line-height:84px;font-weight:600">{claim}</p>'))
        e.append(A(t0 + 1.4, t1, 680, '<span class="stamp">Mythe</span>'))
        e.append(A(t0 + 2.0, t1, 900, f'<p class="b">{real}</p>'))
    e.append(A(19.8, None, 420, '<h2 class="tc">Et toi ?</h2>'))
    e.append(A(20.2, None, 660, '<p class="b">Quelle idée reçue t\'a le plus marqué en box ?</p>'))
    e.append(A(20.7, None, 880, '<p class="mono ch" style="font-size:42px;line-height:56px;font-weight:700;margin:0">Enregistre · Partage</p>'))
    return ''.join(e), 23.0, []

# ---------------- Lot du 2 au 8 décembre (accroche visible dès la frame 0 : data-in négatif) ----------------
H0 = -1.0   # entrée avant 0 s : l'accroche est déjà en place sur la première image

def ab_burpees():
    e = []
    e.append(A(H0, 3.6, 260, '<span class="tag">A ou B ?</span>'))
    e.append(A(H0, 3.6, 390, '<h1 class="tc" style="font-size:190px;line-height:210px"><span class="ch">100<br>burpees</span></h1>'))
    e.append(A(H0, 3.6, 840, '<p class="b" style="font-size:78px;line-height:96px;font-weight:600">Lequel est<br>le plus dur ?</p>'))
    for k, (lt, name, rows, t0) in enumerate([
            ('A', 'For Time', ['100 burpees', 'Le plus vite possible', 'Pause quand tu veux'], 3.8),
            ('B', 'EMOM 10 min', ['10 burpees par minute', 'Repos : le reste de la minute', '10 minutes, pas une de plus'], 8.2)]):
        t1 = t0 + 4.2
        e.append(A(t0, t1, 260, f'<p class="hero" style="font-size:260px;line-height:260px">{lt}</p>'))
        e.append(A(t0 + 0.4, t1, 560, f'<h2 class="ts">{name}</h2>'))
        for j, r in enumerate(rows):
            e.append(A(t0 + 0.9 + j * 0.5, t1, 740 + j * 120, f'<div class="row"><span style="font-weight:600">{r}</span></div>'))
    e.append(A(12.6, 16.6, 260, '<p class="mono muted" style="font-size:40px;font-weight:700;margin:0">MÊME TOTAL</p>'))
    e.append(A(12.8, 16.6, 360, '<h2 class="ts">Deux pièges<br>différents</h2>'))
    e.append(A(13.4, 16.6, 680, '<div class="card2"><p class="rk" style="margin:0">A</p><p class="b" style="margin-top:8px;font-weight:600">Tu gères ton rythme… et tes pauses.</p></div>'))
    e.append(A(14.0, 16.6, 960, '<div class="card2"><p class="rk" style="margin:0">B</p><p class="b" style="margin-top:8px;font-weight:600">Le chrono décide. Ton repos fond.</p></div>'))
    e.append(A(16.8, None, 360, '<h2 class="tc" style="font-size:220px;line-height:240px">A ou B ?</h2>'))
    e.append(A(17.2, None, 660, '<p class="b">Vote en commentaire : <span style="font-weight:600">lequel est le plus dur ?</span></p>'))
    e.append(A(17.7, None, 900, '<p class="mono ch" style="font-size:42px;line-height:58px;font-weight:700;margin:0">Envoie-le à ton binôme :<br>il fait l\'autre.</p>'))
    return ''.join(e), 21.0, []

def defi_binome():
    e = []
    e.append(A(H0, 3.6, 260, '<span class="tag">Défi à deux</span>'))
    e.append(A(H0, 3.6, 400, '<h1 class="tc" style="font-size:150px;line-height:178px">Qui lâche<br>en premier ?</h1>'))
    e.append(A(H0, 3.6, 820, '<p class="b muted" style="font-size:56px;line-height:72px">Toi ou ton binôme de box.</p>'))
    e.append(A(3.8, 10.4, 260, '<h2 class="ts">Les règles</h2>'))
    rules = [('A', '10 burpees'), ('B', 'Tient la planche pendant ce temps'), ('↻', 'Vous inversez les rôles')]
    for k, (l, txt) in enumerate(rules):
        e.append(A(4.2 + k * 0.7, 10.4, 440 + k * 170, f'<div class="step2"><span class="mono ch" style="font-size:56px;font-weight:700;width:80px">{l}</span><span class="b">{txt}</span></div>'))
    e.append(A(6.4, 10.4, 980, '<p class="hero" style="font-size:180px;line-height:190px">5 tours</p>'))
    e.append(A(10.6, 15.2, 260, '<h2 class="ts">Qui perd ?</h2>'))
    e.append(A(11.0, 15.2, 460, '<p class="b" style="font-size:60px;line-height:78px">Le premier qui pose les genoux pendant sa planche.</p>'))
    e.append(A(11.8, 15.2, 820, '<div class="card2"><p class="rk" style="margin:0">LE GAGE</p><p class="b" style="margin-top:8px;font-weight:600">Il range le matériel des deux.</p></div>'))
    e.append(A(15.4, None, 360, '<h2 class="tc">Ton binôme<br>est prêt ?</h2>'))
    e.append(A(15.8, None, 800, '<p class="b">Scaled : planche sur les genoux, burpees sans saut.</p>'))
    e.append(A(16.4, None, 1020, '<p class="mono ch" style="font-size:44px;line-height:60px;font-weight:700;margin:0">Envoie-le à ton binôme de box</p>'))
    return ''.join(e), 20.5, []

def no_rep():
    e = []
    e.append(A(H0, 3.2, 260, '<span class="tag">Standards</span>'))
    e.append(A(H0, 3.2, 400, '<h1 class="tc" style="font-size:130px;line-height:158px"><span class="ch">4 reps</span><br>que ton coach<br>ne compte pas</h1>'))
    moves = [('Push-up', 'La poitrine ne touche pas le sol.'),
             ('Pull-up', 'Le menton ne passe pas au-dessus de la barre.'),
             ('Toes-to-bar', 'Les deux pieds ne touchent pas la barre ensemble.'),
             ('Box jump', 'Pas debout, hanches tendues, en haut de la box.')]
    for k, (name, why) in enumerate(moves):
        t0 = 3.4 + k * 3.9; t1 = t0 + 3.7
        e.append(A(t0, t1, 260, f'<p class="mono muted" style="font-size:40px;font-weight:700;margin:0">{k+1}/4</p>'))
        e.append(A(t0 + 0.1, t1, 360, f'<h2 class="ts" style="font-size:130px;line-height:150px">{name}</h2>'))
        e.append(A(t0 + 0.6, t1, 590, '<span class="stamp">No rep</span>'))
        e.append(A(t0 + 1.1, t1, 840, f'<p class="b" style="font-size:58px;line-height:76px">{why}</p>'))
    e.append(A(19.2, None, 360, '<h2 class="tc">Avoue.</h2>'))
    e.append(A(19.6, None, 620, '<p class="b">Laquelle tu fais encore ? Dis-le en commentaire.</p>'))
    e.append(A(20.1, None, 860, '<p class="mono ch" style="font-size:42px;line-height:58px;font-weight:700;margin:0">Envoie-le à celui<br>qui compte large</p>'))
    return ''.join(e), 22.6, []

def apres_wod():
    e = []
    e.append(A(H0, 3.4, 260, '<span class="tag">Récup</span>'))
    e.append(A(H0, 3.4, 400, '<h1 class="tc" style="font-size:150px;line-height:178px">WOD fini ?<br>Ne t\'assieds<br>pas.</h1>'))
    e.append(A(H0, 3.4, 980, '<p class="b muted">5 réflexes pour bien finir.</p>'))
    e.append(A(3.6, 10.6, 260, '<h2 class="ts">Les <span class="ch">5</span> réflexes</h2>'))
    items = ['Marche quelques minutes', 'Bois de l\'eau', 'Note ton score', 'Range ton matériel', 'Mange un vrai repas ensuite']
    for k, it in enumerate(items):
        e.append(A(4.0 + k * 0.7, 10.6, 440 + k * 130,
                   f'<div style="display:flex;align-items:center;gap:28px;padding:26px 0;border-top:2px solid #2a2e35">'
                   f'<span class="mono ch" style="font-size:44px;font-weight:700">✓</span><span class="b">{it}</span></div>'))
    e.append(A(10.8, 15.0, 260, '<p class="mono ch" style="font-size:44px;font-weight:700;margin:0">LE PLUS ZAPPÉ</p>'))
    e.append(A(11.0, 15.0, 360, '<h2 class="ts">Ranger<br>son matos</h2>'))
    e.append(A(11.6, 15.0, 680, '<p class="b">Barre, disques, balle : tout reprend sa place. La box, c\'est aussi les autres.</p>'))
    e.append(A(15.2, None, 360, '<h2 class="tc" style="font-size:150px;line-height:175px">On a tous<br>un binôme<br>allongé<br>par terre</h2>'))
    e.append(A(16.2, None, 1110, '<p class="mono ch" style="font-size:44px;line-height:60px;font-weight:700;margin:0">Envoie-le-lui</p>'))
    return ''.join(e), 20.0, []

def death_by():
    e = []
    e.append(A(H0, 3.6, 260, '<span class="tag">Death By</span>'))
    e.append(A(H0, 3.6, 400, '<h1 class="tc" style="font-size:150px;line-height:178px">Tu tiens<br><span class="ch">combien de<br>minutes ?</span></h1>'))
    e.append(A(H0, 3.6, 980, '<p class="b muted" style="font-size:56px;line-height:72px">Death By pull-ups. Une rep de plus chaque minute.</p>'))
    e.append(A(3.8, 10.4, 260, '<h2 class="ts">Les règles</h2>'))
    rules = [('1', 'Minute 1 : 1 pull-up'), ('2', 'Minute 2 : 2 pull-ups'), ('+1', 'Une rep de plus chaque minute'),
             ('✕', 'Minute pas finie ? C\'est terminé.')]
    for k, (l, txt) in enumerate(rules):
        e.append(A(4.2 + k * 0.7, 10.4, 440 + k * 170, f'<div class="step2"><span class="mono ch" style="font-size:56px;font-weight:700;width:96px">{l}</span><span class="b">{txt}</span></div>'))
    e.append(A(10.6, 15.6, 260, '<h2 class="ts">Ça monte vite</h2>'))
    e.append(A(10.9, 15.6, 440, '<p class="b muted">Pull-ups faits au total</p>'))
    for k, (m, tot) in enumerate([(5, 15), (10, 55), (15, 120)]):
        acc = k == 2
        e.append(A(11.3 + k * 0.7, 15.6, 580 + k * 180,
                   f'<div class="row" style="padding:36px 0"><span class="rk" style="font-size:40px">MINUTE {m}</span>'
                   f'<span class="mono" style="font-size:84px;line-height:90px;font-weight:700;color:{"#f3c34f" if acc else "#f2efe8"}">{tot}</span></div>'))
    e.append(A(15.8, None, 300, '<h2 class="tc">Ton score ?</h2>'))
    e.append(A(16.2, None, 560, '<p class="b">Ta dernière minute complète. Dis-la en commentaire.</p>'))
    e.append(A(16.8, None, 800, '<p class="b muted" style="font-size:44px;line-height:58px">Scaled : ring rows, même règle.</p>'))
    e.append(A(17.4, None, 1000, '<p class="mono ch" style="font-size:44px;line-height:60px;font-weight:700;margin:0">Envoie-le à ton binôme :<br>qui tient le plus ?</p>'))
    return ''.join(e), 21.0, []

def double_unders():
    e = []
    e.append(A(H0, 3.6, 260, '<span class="tag">Technique</span>'))
    e.append(A(H0, 3.6, 400, '<h1 class="tc" style="font-size:150px;line-height:178px">Toujours pas<br>de <span class="ch">double<br>unders</span> ?</h1>'))
    e.append(A(H0, 3.6, 980, '<p class="b muted" style="font-size:56px;line-height:72px">3 étapes, dans l\'ordre.</p>'))
    steps = [('Des simples<br>rapides', 'Saute sur place, bras près du corps : ce sont les poignets qui tournent, pas les épaules.', '30 s sans arrêt'),
             ('Simple, simple,<br>double', 'Deux sauts simples pour le rythme, un double. Puis on recommence, sans s\'arrêter.', '5 cycles sans arrêt'),
             ('Les doubles<br>enchaînés', 'Saut un peu plus haut, même rythme, regard droit devant. Commence par 2, puis 3.', 'Séries courtes')]
    for k, (title, txt, goal) in enumerate(steps):
        t0 = 3.8 + k * 4.2; t1 = t0 + 4.0
        e.append(A(t0, t1, 260, f'<p class="mono ch" style="font-size:48px;font-weight:700;margin:0">ÉTAPE 0{k+1}</p>'))
        e.append(A(t0 + 0.2, t1, 360, f'<h2 class="ts">{title}</h2>'))
        e.append(A(t0 + 0.7, t1, 680, f'<p class="b">{txt}</p>'))
        e.append(A(t0 + 1.3, t1, 1000, f'<span class="pill"><span class="mono ch" style="font-weight:700;margin-right:18px">OBJECTIF</span>{goal}</span>'))
    e.append(A(16.6, None, 300, '<h2 class="tc">Tu en es<br>où ?</h2>'))
    e.append(A(17.0, None, 740, '<p class="b">Étape 1, 2 ou 3 ? Dis-le en commentaire.</p>'))
    e.append(A(17.6, None, 960, '<p class="mono ch" style="font-size:44px;line-height:60px;font-weight:700;margin:0">Envoie-le à celui qui se<br>fouette les mollets</p>'))
    return ''.join(e), 21.0, []

def profils_box():
    e = []
    e.append(A(H0, 3.6, 260, '<span class="tag">Vie de box</span>'))
    e.append(A(H0, 3.6, 400, '<h1 class="tc" style="font-size:150px;line-height:178px"><span class="ch">5 profils</span><br>dans toutes<br>les box</h1>'))
    e.append(A(H0, 3.6, 980, '<p class="b muted" style="font-size:56px;line-height:72px">Tu es lequel ?</p>'))
    profils = ['Demande «&nbsp;on en est à combien de tours&nbsp;?&nbsp;» en plein WOD',
               'Pose la barre à 2 secondes de la fin',
               'Annonce «&nbsp;je suis cuit&nbsp;» dès l\'échauffement',
               'Range le matériel de tout le monde',
               'Connaît le score de chacun, sauf le sien']
    for k, txt in enumerate(profils):
        t0 = 3.8 + k * 2.9; t1 = t0 + 2.8
        e.append(A(t0, t1, 260, f'<p class="hero" style="font-size:200px;line-height:210px">{k+1}</p>'))
        e.append(A(t0, t1, 500, '<p class="mono muted" style="font-size:44px;font-weight:700;margin:0">CELUI QUI…</p>'))
        e.append(A(t0 + 0.3, t1, 600, f'<p class="b" style="font-size:78px;line-height:98px;font-weight:600">{txt}</p>'))
    e.append(A(18.4, None, 300, '<h2 class="tc">Coupable ?</h2>'))
    e.append(A(18.8, None, 560, '<p class="b">Tu es le combien ? Réponds en commentaire.</p>'))
    e.append(A(19.4, None, 800, '<p class="mono ch" style="font-size:44px;line-height:60px;font-weight:700;margin:0">Envoie-le à celui<br>qui se reconnaît</p>'))
    return ''.join(e), 22.0, []

def squat_3():
    e = []
    e.append(A(H0, 3.6, 260, '<span class="tag">1 mouvement, 3 versions</span>'))
    e.append(A(H0, 3.6, 400, '<h1 class="tc" style="font-size:150px;line-height:178px"><span class="ch">3 squats</span><br>Lequel est<br>le plus dur ?</h1>'))
    e.append(A(H0, 3.6, 980, '<p class="b muted" style="font-size:56px;line-height:72px">Garde ta réponse en tête.</p>'))
    vs = [('Air squat', 'POIDS DU CORPS', 'Hanches sous les genoux, talons au sol. Simple… jusqu\'à la 50e rep.'),
          ('Front squat', 'BARRE DEVANT', 'Barre posée sur les épaules, coudes hauts : le buste doit rester droit.'),
          ('Overhead squat', 'BARRE AU-DESSUS', 'Bras tendus, barre au-dessus de la tête : épaules, gainage et mobilité en même temps.')]
    for k, (name, sub, txt) in enumerate(vs):
        t0 = 3.8 + k * 4.4; t1 = t0 + 4.2
        e.append(A(t0, t1, 260, f'<p class="hero" style="font-size:200px;line-height:210px">{k+1}</p>'))
        e.append(A(t0 + 0.2, t1, 500, f'<h2 class="ts">{name}</h2>'))
        e.append(A(t0 + 0.5, t1, 650, f'<p class="mono muted" style="font-size:40px;font-weight:700;margin:0">{sub}</p>'))
        e.append(A(t0 + 1.0, t1, 760, f'<p class="b">{txt}</p>'))
    e.append(A(17.2, None, 300, '<h2 class="tc">Alors ?</h2>'))
    e.append(A(17.6, None, 560, '<p class="b">Ton plus dur : 1, 2 ou 3 ? Vote en commentaire.</p>'))
    e.append(A(18.2, None, 800, '<p class="mono ch" style="font-size:44px;line-height:60px;font-weight:700;margin:0">Envoie-le à ton binôme :<br>il dira l\'inverse.</p>'))
    return ''.join(e), 21.0, []

# ---------------- Lot du 9 au 15 décembre ----------------
def coach_traduit():
    e = []
    e.append(A(H0, 3.6, 260, '<span class="tag">Vie de box</span>'))
    e.append(A(H0, 3.6, 400, '<h1 class="tc" style="font-size:150px;line-height:178px"><span class="ch">4 phrases</span><br>de coach,<br>traduites</h1>'))
    e.append(A(H0, 3.6, 980, '<p class="b muted" style="font-size:56px;line-height:72px">Tu les as toutes entendues.</p>'))
    lines = [('« Encore 3 reps ! »', 'Il en reste dix.'),
             ('« C\'est un WOD court. »', 'Tu vas le sentir longtemps.'),
             ('« Prends une charge confortable. »', 'Je vais te dire d\'en rajouter.'),
             ('« Garde un rythme régulier. »', 'Arrête de sprinter au premier tour.')]
    for k, (said, real) in enumerate(lines):
        t0 = 3.8 + k * 3.7; t1 = t0 + 3.6
        e.append(A(t0, t1, 260, f'<p class="hero" style="font-size:200px;line-height:210px">{k+1}</p>'))
        e.append(A(t0, t1, 500, '<p class="mono muted" style="font-size:40px;font-weight:700;margin:0">IL DIT</p>'))
        e.append(A(t0 + 0.2, t1, 580, f'<p class="b" style="font-size:72px;line-height:90px;font-weight:600">{said}</p>'))
        e.append(A(t0 + 1.0, t1, 880, '<p class="mono muted" style="font-size:40px;font-weight:700;margin:0">TRADUCTION</p>'))
        e.append(A(t0 + 1.0, t1, 960, f'<h2 class="ts" style="font-size:96px;line-height:116px">{real}</h2>'))
    e.append(A(18.8, None, 300, '<h2 class="tc">Il en<br>manque ?</h2>'))
    e.append(A(19.2, None, 740, '<p class="b">Ta phrase de coach préférée, en commentaire.</p>'))
    e.append(A(19.8, None, 960, '<p class="mono ch" style="font-size:44px;line-height:60px;font-weight:700;margin:0">Envoie-le à ton coach</p>'))
    return ''.join(e), 22.4, []

def trop_vite():
    e = []
    e.append(A(H0, 3.6, 260, '<span class="tag">Pacing</span>'))
    e.append(A(H0, 3.6, 400, '<h1 class="tc" style="font-size:150px;line-height:178px"><span class="ch">4 signes</span><br>que tu pars<br>trop vite</h1>'))
    e.append(A(H0, 3.6, 980, '<p class="b muted" style="font-size:56px;line-height:72px">Compte combien te concernent.</p>'))
    items = ['Ton 1er tour est bien plus rapide que les suivants',
             'Tu poses la barre avant la moitié du WOD',
             'Au 2e tour, tu ne peux plus dire une phrase',
             'Ton dernier tour est le plus lent']
    e.append(A(3.8, 14.6, 260, '<h2 class="ts">Tu pars trop<br>vite si…</h2>'))
    for k, it in enumerate(items):
        e.append(A(4.2 + k * 2.6, 14.6, 560 + k * 190,
                   f'<div style="display:flex;align-items:flex-start;gap:28px;padding:26px 0;border-top:2px solid #2a2e35">'
                   f'<span class="mono ch" style="font-size:48px;line-height:66px;font-weight:700">✓</span><span class="b">{it}</span></div>'))
    e.append(A(14.8, 18.0, 260, '<p class="mono ch" style="font-size:44px;font-weight:700;margin:0">LE REPÈRE</p>'))
    e.append(A(15.0, 18.0, 360, '<h2 class="ts">Un 1er tour<br>que tu peux<br>répéter</h2>'))
    e.append(A(15.5, 18.0, 800, '<p class="b">Jusqu\'au bout du WOD, au même rythme.</p>'))
    e.append(A(18.2, None, 300, '<h2 class="tc">Ton score<br>sur 4 ?</h2>'))
    e.append(A(18.6, None, 740, '<p class="b">Dis-le en commentaire.</p>'))
    e.append(A(19.1, None, 900, '<p class="mono ch" style="font-size:44px;line-height:60px;font-weight:700;margin:0">Envoie-le à celui<br>qui part à fond</p>'))
    return ''.join(e), 21.8, []

def tabata_squats():
    e = []
    e.append(A(H0, 3.6, 260, '<span class="tag">WOD à faire · Tabata</span>'))
    e.append(A(H0, 3.6, 400, '<h1 class="tc" style="font-size:150px;line-height:178px"><span class="ch">8 rounds</span><br>Seul le pire<br>compte</h1>'))
    e.append(A(H0, 3.6, 980, '<p class="b muted" style="font-size:56px;line-height:72px">Tabata air squats. 4 minutes.</p>'))
    e.append(A(3.8, 9.4, 260, '<h2 class="ts">La règle</h2>'))
    rules = [('20 s', 'Air squats, max de reps'), ('10 s', 'Repos'), ('× 8', 'Rounds, sans pause'), ('=', 'Ton score : ton round le plus faible')]
    for k, (l, txt) in enumerate(rules):
        e.append(A(4.2 + k * 0.7, 9.4, 440 + k * 170, f'<div class="step2"><span class="mono ch" style="font-size:52px;font-weight:700;width:150px;flex:none">{l}</span><span class="b">{txt}</span></div>'))
    reps = [22, 21, 21, 20, 19, 19, 18, 17]
    e.append(A(9.6, 15.6, 260, '<h2 class="ts">Le score</h2>'))
    e.append(A(9.6, 15.6, 400, '<p class="mono muted" style="font-size:34px;font-weight:700;margin:0">EXEMPLE ILLUSTRATIF · REPS PAR ROUND</p>'))
    cols = []
    for k, r in enumerate(reps):
        low = r == min(reps) and k == len(reps) - 1
        cols.append(f'<div class="col" style="flex:1"><span class="v{" vA" if low else ""}" style="font-size:34px">{r}</span>'
                    f'<div class="vbar growy" data-t0="{10.0 + k * 0.2:.2f}" style="width:64px;height:{r * 22}px;background:{"#f3c34f" if low else "#5e646c"}"></div>'
                    f'<span class="xl" style="font-size:26px">R{k+1}</span></div>')
    e.append(A(9.8, 15.6, 500, f'<div style="display:flex;align-items:flex-end;height:560px;border-bottom:2px solid #2a2e35">{"".join(cols)}</div>'))
    e.append(A(12.0, 15.6, 1120, '<p class="b" style="font-weight:600">Score : <span class="mono ch" style="font-weight:700">17</span></p>'))
    e.append(A(15.8, None, 300, '<h2 class="tc">Ton score ?</h2>'))
    e.append(A(16.2, None, 560, '<p class="b">Ton pire round, en commentaire.</p>'))
    e.append(A(16.7, None, 760, '<p class="b muted" style="font-size:44px;line-height:58px">Scaled : squats jusqu\'à une box.</p>'))
    e.append(A(17.3, None, 960, '<p class="mono ch" style="font-size:44px;line-height:60px;font-weight:700;margin:0">Défie ton binôme :<br>qui a le meilleur pire round ?</p>'))
    return ''.join(e), 20.6, []

def mythes_2():
    e = []
    e.append(A(H0, 3.6, 260, '<span class="tag">Mythe ou réalité</span>'))
    e.append(A(H0, 3.6, 400, '<h1 class="tc" style="font-size:150px;line-height:178px"><span class="ch">3 phrases</span><br>de box : vrai<br>ou faux ?</h1>'))
    e.append(A(H0, 3.6, 980, '<p class="b muted" style="font-size:56px;line-height:72px">Réponds avant le tampon.</p>'))
    items = [('« Plus tu transpires, plus ta séance était efficace »', 'Mythe',
              'La sueur dépend surtout de la chaleur, de l\'humidité et de chacun. Pas de la qualité du WOD.'),
             ('« Il faut être en forme avant de commencer »', 'Mythe',
              'Chaque WOD se scale : charge, volume, mouvement. On commence à son niveau.'),
             ('« Une mauvaise nuit se sent dans le WOD »', 'Réalité',
              'Le sommeil fait partie de la récupération. Mal dormi ? Adapte l\'intensité du jour.')]
    for k, (claim, verdict, real) in enumerate(items):
        t0 = 3.8 + k * 5.4; t1 = t0 + 5.2
        e.append(A(t0, t1, 260, f'<p class="mono muted" style="font-size:40px;font-weight:700;margin:0">PHRASE {k+1}/3</p>'))
        e.append(A(t0 + 0.2, t1, 360, f'<p class="b" style="font-size:66px;line-height:84px;font-weight:600">{claim}</p>'))
        e.append(A(t0 + 1.4, t1, 680, f'<span class="stamp">{verdict}</span>'))
        e.append(A(t0 + 2.0, t1, 900, f'<p class="b">{real}</p>'))
    e.append(A(20.2, None, 300, '<h2 class="tc">3/3 ?</h2>'))
    e.append(A(20.6, None, 560, '<p class="b">Ton score en commentaire.</p>'))
    e.append(A(21.1, None, 760, '<p class="mono ch" style="font-size:44px;line-height:60px;font-weight:700;margin:0">Envoie-le à celui qui<br>juge sa séance à la sueur</p>'))
    return ''.join(e), 23.0, []

# ---------------- Lot du 16 au 22 décembre ----------------
def accro_box():
    e = []
    e.append(A(H0, 3.6, 260, '<span class="tag">Vie de box · Le test</span>'))
    e.append(A(H0, 3.6, 400, '<h1 class="tc" style="font-size:150px;line-height:178px"><span class="ch">5 signes</span><br>que la box<br>t\'a eu</h1>'))
    e.append(A(H0, 3.6, 980, '<p class="b muted" style="font-size:56px;line-height:72px">Compte tes points.</p>'))
    signes = ['Tu lances la cuisson des pâtes avec «&nbsp;3, 2, 1, go&nbsp;»',
              'Tu montes les escaliers en comptant tes reps',
              'Chaque banc public te semble parfait pour des box jumps',
              'Tu choisis tes vacances selon la box du coin',
              'Tu connais ton temps sur Fran, pas ton code de carte']
    for k, txt in enumerate(signes):
        t0 = 3.8 + k * 2.9; t1 = t0 + 2.8
        e.append(A(t0, t1, 260, f'<p class="hero" style="font-size:200px;line-height:210px">{k+1}</p>'))
        e.append(A(t0 + 0.3, t1, 520, f'<p class="b" style="font-size:78px;line-height:98px;font-weight:600">{txt}</p>'))
    e.append(A(18.4, None, 300, '<h2 class="tc">Ton score<br>sur 5 ?</h2>'))
    e.append(A(18.8, None, 740, '<p class="b">5/5 : on ne peut plus rien pour toi.</p>'))
    e.append(A(19.4, None, 960, '<p class="mono ch" style="font-size:44px;line-height:60px;font-weight:700;margin:0">Envoie-le à ton binôme<br>le plus accro</p>'))
    return ''.join(e), 22.0, []

def tu_preferes():
    e = []
    e.append(A(H0, 3.6, 260, '<span class="tag">Tu préfères ?</span>'))
    e.append(A(H0, 3.6, 400, '<h1 class="tc" style="font-size:150px;line-height:178px"><span class="ch">4 choix</span><br>impossibles<br>en box</h1>'))
    e.append(A(H0, 3.6, 980, '<p class="b muted" style="font-size:56px;line-height:72px">Réponds vite. Pas de joker.</p>'))
    duels = [('50 burpees', '50 thrusters'), ('2 km de rameur', '2 km de course'),
             ('EMOM 20 min', 'AMRAP 20 min'), ('Un WOD de 4 min', 'Un WOD de 40 min')]
    for k, (a, b) in enumerate(duels):
        t0 = 3.8 + k * 4.0; t1 = t0 + 3.9
        e.append(A(t0, t1, 260, f'<p class="mono muted" style="font-size:40px;font-weight:700;margin:0">CHOIX {k+1}/4</p>'))
        e.append(A(t0 + 0.2, t1, 380, f'<div class="card2"><p class="mono ch" style="margin:0;font-size:44px;font-weight:700">A</p><p class="ts" style="font-size:96px;line-height:116px;margin-top:4px">{a}</p></div>'))
        e.append(A(t0 + 0.7, t1, 690, '<p class="mono muted" style="font-size:56px;font-weight:700;margin:0;text-align:center">ou</p>'))
        e.append(A(t0 + 1.2, t1, 800, f'<div class="card2"><p class="mono ch" style="margin:0;font-size:44px;font-weight:700">B</p><p class="ts" style="font-size:96px;line-height:116px;margin-top:4px">{b}</p></div>'))
    e.append(A(20.0, None, 300, '<h2 class="tc">Tes 4<br>réponses ?</h2>'))
    e.append(A(20.4, None, 740, '<p class="b">En commentaire : A, B, B, A…</p>'))
    e.append(A(20.9, None, 940, '<p class="mono ch" style="font-size:44px;line-height:60px;font-weight:700;margin:0">Envoie-le à ton binôme :<br>il répondra l\'inverse.</p>'))
    return ''.join(e), 23.4, []

def rameur_500():
    e = []
    e.append(A(H0, 3.6, 260, '<span class="tag">Défi · Rameur</span>'))
    e.append(A(H0, 3.6, 400, '<h1 class="tc" style="font-size:170px;line-height:196px"><span class="ch">500 m</span><br>sous 2<br>minutes ?</h1>'))
    e.append(A(H0, 3.6, 1020, '<p class="b muted" style="font-size:56px;line-height:72px">Le test le plus simple de la box.</p>'))
    e.append(A(3.8, 9.6, 260, '<h2 class="ts">Les règles</h2>'))
    rules = [('1', '500 m au rameur, départ arrêté'), ('2', 'Le chrono part au premier coup de rame'), ('3', 'Ton score : ton temps')]
    for k, (l, txt) in enumerate(rules):
        e.append(A(4.2 + k * 0.7, 9.6, 440 + k * 190, f'<div class="step2"><span class="mono ch" style="font-size:56px;font-weight:700;width:80px;flex:none">{l}</span><span class="b">{txt}</span></div>'))
    # chrono en accéléré : 2:00 pour 500 m
    e.append(A(9.8, 15.8, 260, '<p class="mono muted" style="font-size:36px;font-weight:700;margin:0">L\'OBJECTIF · EN ACCÉLÉRÉ</p>'))
    e.append(A(9.8, 15.8, 340, '<p class="hero" style="font-size:240px;line-height:250px"><span class="cnt" data-from="0" data-to="120" data-t0="10.2" data-t1="13.6" data-lin="1" data-fmt="time">0:00</span></p>'))
    e.append(A(9.8, 15.8, 640, '<div style="height:56px;background:#1a1d22;border-radius:10px;overflow:hidden"><div style="height:56px;background:#f3c34f;transform-origin:left center;transform:scaleX(0)" class="lin" data-t0="10.2" data-t1="13.6"></div></div>'))
    e.append(A(9.8, 15.8, 730, '<p class="b"><span class="mono" style="font-weight:700"><span class="cnt" data-from="0" data-to="500" data-t0="10.2" data-t1="13.6" data-lin="1">0</span> m</span> <span class="muted">/ 500 m</span></p>'))
    e.append(A(11.0, 15.8, 900, '<div class="card2"><p class="rk" style="margin:0">LE REPÈRE</p><p class="b" style="margin-top:8px;font-weight:600">Regarde ton allure au 500 m sur l\'écran : 2:00 du début à la fin.</p></div>'))
    e.append(A(16.0, None, 300, '<h2 class="tc">Ton temps ?</h2>'))
    e.append(A(16.4, None, 560, '<p class="b">Dis-le en commentaire.</p>'))
    e.append(A(17.0, None, 760, '<p class="mono ch" style="font-size:44px;line-height:60px;font-weight:700;margin:0">Envoie-le à ton binôme :<br>qui fait le meilleur temps ?</p>'))
    return ''.join(e), 20.6, []

def wod_noel():
    e = []
    e.append(A(H0, 3.6, 260, '<span class="tag">WOD de Noël · For Time</span>'))
    e.append(A(H0, 3.6, 400, '<h1 class="tc" style="font-size:150px;line-height:178px"><span class="ch">364 reps</span><br>avant Noël.<br>Tu finis ?</h1>'))
    e.append(A(H0, 3.6, 980, '<p class="b muted" style="font-size:56px;line-height:72px">Le WOD des 12 jours.</p>'))
    e.append(A(3.8, 9.8, 260, '<h2 class="ts">La règle</h2>'))
    rules = [('R1', '1 rep du mouvement 1'), ('R2', '2 reps du mouvement 2, puis 1 du mouvement 1'),
             ('+1', 'Chaque round ajoute un mouvement'), ('R12', 'De 12 reps jusqu\'à 1 : c\'est fini')]
    for k, (l, txt) in enumerate(rules):
        e.append(A(4.2 + k * 0.7, 9.8, 440 + k * 170, f'<div class="step2"><span class="mono ch" style="font-size:48px;font-weight:700;width:130px;flex:none">{l}</span><span class="b">{txt}</span></div>'))
    moves = ['Power clean', 'Toes-to-bar', 'Burpees', 'KB swings', 'Push-ups', 'Box jumps',
             'Wall balls', 'Sit-ups', 'Lunges', 'Air squats', 'Pull-ups', 'Cal rameur']
    e.append(A(10.0, 16.6, 260, '<h2 class="ts">Les 12</h2>'))
    for r in range(6):
        cells = ''.join(f'<div style="flex:1;display:flex;gap:18px;align-items:baseline"><span class="mono ch" style="font-size:36px;font-weight:700;width:60px">{2*r+c+1}</span><span style="font-size:42px;font-weight:600">{moves[2*r+c]}</span></div>' for c in range(2))
        e.append(A(10.3 + r * 0.4, 16.6, 420 + r * 104, f'<div style="display:flex;gap:24px;padding:22px 0;border-top:2px solid #2a2e35">{cells}</div>'))
    e.append(A(12.8, 16.6, 1080, '<p class="b muted" style="font-size:44px;line-height:58px">Charges légères. Ton score : ton temps.</p>'))
    e.append(A(16.8, None, 300, '<h2 class="tc">Seul ou<br>à deux ?</h2>'))
    e.append(A(17.2, None, 740, '<p class="b">Scaled : mouvements simplifiés, charges plus légères.</p>'))
    e.append(A(17.8, None, 980, '<p class="mono ch" style="font-size:44px;line-height:60px;font-weight:700;margin:0">Envoie-le à ton binôme :<br>vous le faites ensemble ?</p>'))
    return ''.join(e), 21.6, []

# ---------------- Reels « Fais-le avec moi » (chrono à suivre en direct) ----------------
def suivi_3min():
    """Mini-Tabata de 3 min sans matériel : 6 rounds de 20 s d'effort, 10 s de repos."""
    e = []
    moves = ['Air squats', 'Push-ups', 'Mountain climbers', 'Air squats', 'Push-ups', 'Mountain climbers']
    T0 = 5.0                                   # départ du premier round
    # accroche (visible dès 0 s) + compte à rebours de départ
    e.append(A(H0, T0, 260, '<span class="tag">Fais-le avec moi</span>'))
    e.append(A(H0, T0, 400, '<h1 class="tc" style="font-size:170px;line-height:196px"><span class="ch">3 minutes</span><br>chrono<br>en main</h1>'))
    e.append(A(H0, T0, 1030, '<p class="b muted" style="font-size:56px;line-height:72px">Aucun matériel. 6 rounds.</p>'))
    e.append(A(1.8, T0, 1180, f'<p class="mono" style="font-size:44px;font-weight:700;margin:0">DÉPART DANS <span class="cnt ch" data-from="3.2" data-to="0" data-t0="1.8" data-t1="{T0}" data-lin="1" data-fmt="ceil">3</span></p>'))
    t = T0
    for k, mv in enumerate(moves):
        w0, w1 = t, t + 20
        e.append(A(w0, w1, 260, f'<p class="mono muted" style="font-size:40px;font-weight:700;margin:0">ROUND {k+1}/6 · EFFORT</p>'))
        e.append(A(w0, w1, 340, f'<h2 class="ts" style="font-size:120px;line-height:136px">{mv}</h2>'))
        e.append(A(w0, w1, 560, f'<p class="hero" style="font-size:460px;line-height:460px"><span class="cnt" data-from="20" data-to="0" data-t0="{w0}" data-t1="{w1}" data-lin="1" data-fmt="ceil">20</span></p>'))
        e.append(A(w0, w1, 1060, '<p class="b muted" style="font-size:48px;line-height:62px">Un max de reps propres.</p>'))
        t = w1
        if k < 5:
            r0, r1 = t, t + 10
            e.append(A(r0, r1, 260, '<p class="mono muted" style="font-size:40px;font-weight:700;margin:0">REPOS</p>'))
            e.append(A(r0, r1, 560, f'<p class="hero" style="font-size:460px;line-height:460px;color:#5e646c"><span class="cnt" data-from="10" data-to="0" data-t0="{r0}" data-t1="{r1}" data-lin="1" data-fmt="ceil">10</span></p>'))
            e.append(A(r0, r1, 1060, f'<p class="b" style="font-size:52px;line-height:66px">Ensuite : <span style="font-weight:700">{moves[k+1]}</span></p>'))
            t = r1
    # barre de progression globale, toujours visible pendant le WOD
    e.append(A(T0 - 0.4, t, 1240, f'<div style="height:16px;background:#1a1d22;border-radius:8px;overflow:hidden"><div class="lin" data-t0="{T0}" data-t1="{t}" style="height:16px;background:#f3c34f;transform-origin:left center;transform:scaleX(0)"></div></div>'))
    end = t
    e.append(A(end, None, 300, '<h2 class="tc">Fini !</h2>'))
    e.append(A(end + 0.4, None, 560, '<p class="b" style="font-size:60px;line-height:78px">Combien de reps au total ? Dis-le en commentaire.</p>'))
    e.append(A(end + 1.0, None, 860, '<p class="b muted" style="font-size:46px;line-height:60px">Scaled : push-ups sur les genoux, squats jusqu\'à une chaise.</p>'))
    e.append(A(end + 1.6, None, 1080, '<p class="mono ch" style="font-size:44px;line-height:60px;font-weight:700;margin:0">Enregistre-le pour demain</p>'))
    return ''.join(e), end + 4.5, []

# ---------------- Reels « Mécanique » (mannequin 2D animé, affichage façon tableau de bord) ----------------
MECA_JS = r"""
<svg id="fig" width="1080" height="1920" viewBox="0 0 1080 1920" style="position:absolute;left:0;top:0"></svg>
<script>
(function(){
const S=405, AX=470, AY=1440, R=0.22, k=S/340;
const X=x=>AX+x*S, Y=y=>AY-y*S;
const ease=x=>{x=Math.min(Math.max(x,0),1);return x*x*(3-2*x);};
const lerp=(a,b,u)=>a+(b-a)*u, rad=d=>d*Math.PI/180;
function pose(t){
  if(t<3.6) return {p:0,r:0};
  if(t<8.0) return {p:0.35*ease((t-3.9)/2.0), r:ease((t-3.7)/0.8)};
  if(t<12.2) return {p:0,r:0};
  if(t<16.4) return {p:0.25*ease((t-12.8)/1.6),r:0};
  if(t<20.4) return {p:ease((t-16.8)/2.2),r:0};
  return {p:1,r:0};
}
function win(t,a,b){return Math.min(ease((t-a)/0.3),1-ease((t-(b-0.3))/0.3));}
window.scene=function(t){
  const {p,r}=pose(t);
  const a1=rad(lerp(15,0,p)), a2=rad(lerp(72,0,p)), a3=rad(lerp(63,0,p)+10*r);
  const A=[0,0.06], K=[A[0]+0.45*Math.sin(a1),A[1]+0.45*Math.cos(a1)];
  const H=[K[0]-0.45*Math.sin(a2),K[1]+0.45*Math.cos(a2)];
  const d=[Math.sin(a3),Math.cos(a3)], Sh=[H[0]+0.55*d[0],H[1]+0.55*d[1]];
  const perp=[-d[1],d[0]], M=[(H[0]+Sh[0])/2+perp[0]*0.16*r,(H[1]+Sh[1])/2+perp[1]*0.16*r];
  const ha=a3*0.8+rad(25)*r, He=[Sh[0]+0.15*Math.sin(ha),Sh[1]+0.15*Math.cos(ha)];
  const B=[lerp(0.10,0.06,p),Math.max(R,Sh[1]-0.66)];
  const P=v=>X(v[0]).toFixed(1)+','+Y(v[1]).toFixed(1);
  const seg=(a,b,w,c)=>`<line x1="${X(a[0])}" y1="${Y(a[1])}" x2="${X(b[0])}" y2="${Y(b[1])}" stroke="${c}" stroke-width="${w}" stroke-linecap="round"/>`;
  const torso=(w,c)=>`<path d="M${P(H)} Q${P(M)} ${P(Sh)}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round"/>`;
  const foot=c=>`<path d="M${P([-0.07,0])} L${P([0.25,0])} L${P([0.02,0.09])} Z" fill="${c}" stroke="${c}" stroke-width="18" stroke-linejoin="round"/>`;
  const body=(o,c)=>foot(c)+seg(A,K,34*k+o,c)+seg(K,H,46*k+o,c)+torso(56*k+o,c)+`<circle cx="${X(He[0])}" cy="${Y(He[1])}" r="${32*k+o/2}" fill="${c}"/>`+seg(Sh,B,24*k+o,c);
  let s='';
  s+=`<line x1="96" y1="${Y(0)+2}" x2="984" y2="${Y(0)+2}" stroke="#2a2e35" stroke-width="4"/>`;
  s+=body(8,'#9ba1a8')+body(0,'#1d2026');
  // dos : rond (piège) ou plat (repère 02)
  const back=[H[0]+perp[0]*0.085,H[1]+perp[1]*0.085], backS=[Sh[0]+perp[0]*0.085,Sh[1]+perp[1]*0.085], backM=[M[0]+perp[0]*0.085,M[1]+perp[1]*0.085];
  const wr=win(t,3.9,8.0)*r, wf=win(t,12.4,16.4);
  if(wr>0) s+=`<path d="M${P(back)} Q${P(backM)} ${P(backS)}" fill="none" stroke="#f3c34f" stroke-width="9" stroke-linecap="round" opacity="${wr}"/>`;
  if(wf>0) s+=`<path d="M${P(back)} L${P(backS)}" fill="none" stroke="#f3c34f" stroke-width="9" stroke-linecap="round" opacity="${wf}"/>`;
  // barre et disques
  s+=`<circle cx="${X(B[0])}" cy="${Y(B[1])}" r="${R*S}" fill="rgba(14,16,19,.35)" stroke="#f2efe8" stroke-width="7"/>`;
  s+=`<circle cx="${X(B[0])}" cy="${Y(B[1])}" r="${R*S*0.72}" fill="none" stroke="#5e646c" stroke-width="3"/>`;
  s+=`<circle cx="${X(B[0])}" cy="${Y(B[1])}" r="9" fill="#f2efe8"/>`;
  // repère 01 : milieu du pied
  const wm=win(t,8.2,12.2);
  if(wm>0) s+=`<g opacity="${wm}"><line x1="${X(0.09)}" y1="${Y(1.75)}" x2="${X(0.09)}" y2="${Y(0)+20}" stroke="#f3c34f" stroke-width="5" stroke-dasharray="18 14"/><text x="${X(0.09)+24}" y="${Y(1.55)}" font-family="JetBrains Mono" font-weight="700" font-size="30" fill="#f3c34f">MILIEU DU PIED</text></g>`;
  // repère 03 : flèches
  const wa=win(t,16.6,20.4);
  if(wa>0){ const arr=(x,y)=>`<path d="M${x} ${y+70} L${x} ${y} M${x-22} ${y+24} L${x} ${y} L${x+22} ${y+24}" stroke="#f3c34f" stroke-width="8" fill="none" stroke-linecap="round" stroke-linejoin="round"/>`;
    s+=`<g opacity="${wa}">${arr(X(H[0])-70,Y(H[1])-40)}${arr(X(Sh[0])+70,Y(Sh[1])-40)}<path d="M${X(0.09)} ${Y(0)+12} L${X(0.09)} ${Y(0)+54} M${X(0.09)-18} ${Y(0)+34} L${X(0.09)} ${Y(0)+54} L${X(0.09)+18} ${Y(0)+34}" stroke="#f3c34f" stroke-width="6" fill="none" stroke-linecap="round"/></g>`; }
  document.getElementById('fig').innerHTML=s;
};
})();
</script>
"""

def meca_hud(title, chapters, t_chap, total_end):
    """En-tête : titre, « MÉCANIQUE », barres de chapitres (la barre active passe en jaune), charge."""
    e = [A(H0, None, 210, f'<div style="display:flex;justify-content:space-between;align-items:baseline"><span class="tc" style="font-size:72px;line-height:80px">{title}</span>'
                          '<span class="mono muted" style="font-size:30px;font-weight:700;letter-spacing:.12em">MÉCANIQUE</span></div>')]
    cells = []
    for k, (lab, (a, b)) in enumerate(zip(chapters, t_chap)):
        cells.append(f'<div style="flex:1"><div style="height:8px;background:#2a2e35;border-radius:4px;overflow:hidden">'
                     f'<div class="lin" data-t0="{a}" data-t1="{b}" style="height:8px;background:#f3c34f;transform-origin:left center;transform:scaleX(0)"></div></div>'
                     f'<p class="mono" style="font-size:24px;color:#9ba1a8;margin:10px 0 0;letter-spacing:.06em">{lab}</p></div>')
    e.append(A(H0, None, 300, '<div style="display:flex;gap:14px">' + ''.join(cells) + '</div>'))
    return e

def meca_deadlift():
    e = meca_hud('Deadlift', ['PIÈGE', '01', '02', '03'], [(3.6, 8.0), (8.0, 12.2), (12.2, 16.4), (16.4, 20.4)], 23.3)
    cap = lambda a, b, big, small='': A(a, b, 390, f'<h2 class="tc" style="font-size:92px;line-height:104px">{big}</h2>'
                                              + (f'<p class="b muted" style="font-size:44px;line-height:56px;margin-top:10px">{small}</p>' if small else ''))
    e.append(cap(H0, 3.5, 'Ton deadlift :<br><span class="ch">1 piège</span>, 3 repères'))
    e.append(cap(3.7, 8.0, 'Piège : le dos<br>s\'arrondit', 'Tu perds ta position, la barre s\'éloigne.'))
    e.append(cap(8.1, 12.2, '01 · Barre au-dessus<br>du milieu du pied'))
    e.append(cap(12.3, 16.4, '02 · Dos plat,<br>poitrine sortie'))
    e.append(cap(16.5, 20.4, '03 · Pousse le sol,<br>finis debout'))
    e.append(A(20.5, None, 390, '<h2 class="tc" style="font-size:92px;line-height:104px">Ton binôme<br>arrondit le dos ?</h2>'))
    e.append(A(20.9, None, 640, '<p class="mono ch" style="font-size:42px;line-height:56px;font-weight:700;margin:0">Envoie-le-lui.</p>'))
    return MECA_JS + ''.join(e), 23.4, []

# ---------------- Lot du 23 au 29 décembre ----------------
def traduit(label, tag, titre, sous, lines, fin1, fin2, fin3):
    """Format « phrases traduites » (meilleur taux d'envoi au bilan du 12 déc.)."""
    e = []
    e.append(A(H0, 3.6, 260, f'<span class="tag">{tag}</span>'))
    e.append(A(H0, 3.6, 400, f'<h1 class="tc" style="font-size:150px;line-height:178px">{titre}</h1>'))
    e.append(A(H0, 3.6, 980, f'<p class="b muted" style="font-size:56px;line-height:72px">{sous}</p>'))
    for k, (said, real) in enumerate(lines):
        t0 = 3.8 + k * 3.7; t1 = t0 + 3.6
        e.append(A(t0, t1, 260, f'<p class="hero" style="font-size:200px;line-height:210px">{k+1}</p>'))
        e.append(A(t0, t1, 500, f'<p class="mono muted" style="font-size:40px;font-weight:700;margin:0">{label}</p>'))
        e.append(A(t0 + 0.2, t1, 580, f'<p class="b" style="font-size:72px;line-height:90px;font-weight:600">{said}</p>'))
        e.append(A(t0 + 1.0, t1, 880, '<p class="mono muted" style="font-size:40px;font-weight:700;margin:0">TRADUCTION</p>'))
        e.append(A(t0 + 1.0, t1, 960, f'<h2 class="ts" style="font-size:96px;line-height:116px">{real}</h2>'))
    e.append(A(18.8, None, 300, f'<h2 class="tc">{fin1}</h2>'))
    e.append(A(19.2, None, 740, f'<p class="b">{fin2}</p>'))
    e.append(A(19.8, None, 960, f'<p class="mono ch" style="font-size:44px;line-height:60px;font-weight:700;margin:0">{fin3}</p>'))
    return ''.join(e), 22.4, []

def athlete_traduit():
    return traduit('TU DIS', 'Vie de box · Traduction', '<span class="ch">4 phrases</span><br>d\'athlète,<br>traduites',
                   'Tu en as dit au moins une.',
                   [('« Je pars tranquille. »', 'Je sprinte jusqu\'à la 2e minute.'),
                    ('« Je l\'ai fait presque RX. »', 'Je l\'ai fait scaled.'),
                    ('« J\'ai mal dormi. »', 'Mon excuse est prête avant le WOD.'),
                    ('« Allez, dernier tour ! »', 'Il en reste deux.')],
                   'Il en<br>manque ?', 'Ta phrase préférée, en commentaire.',
                   'Envoie-le à ton binôme :<br>il se reconnaîtra')

def tableau_traduit():
    return traduit('LE TABLEAU DIT', 'WOD du jour · Traduction', '<span class="ch">4 lignes</span><br>du tableau,<br>traduites',
                   'Lis bien avant le « go ».',
                   [('« Time cap : 20 min »', 'Personne ne finit avant 19:50.'),
                    ('« Charge au choix »', 'Le coach va te dire d\'en rajouter.'),
                    ('« Partner WOD »', 'Ton binôme fera les reps difficiles.'),
                    ('« Échauffement léger »', 'Tu transpires déjà.')],
                   'Il en<br>manque ?', 'Ta ligne de tableau préférée, en commentaire.',
                   'Envoie-le à ton<br>partenaire de box')

def wod_fetes(hook):
    """Reel manuel d'essai A/B : seule l'accroche (0 à 3,6 s) change."""
    e = []
    if hook == 'a':   # chiffre
        e.append(A(H0, 3.6, 260, '<span class="tag">WOD à faire · AMRAP</span>'))
        e.append(A(H0, 3.6, 400, '<h1 class="tc" style="font-size:150px;line-height:178px"><span class="ch">0 matériel</span><br>12 minutes.<br>Combien<br>de tours ?</h1>'))
        e.append(A(H0, 3.6, 1160, '<p class="b muted" style="font-size:56px;line-height:72px">Le WOD des fêtes.</p>'))
    else:             # défi / tension
        e.append(A(H0, 3.6, 260, '<span class="tag">WOD à faire · AMRAP</span>'))
        e.append(A(H0, 3.6, 400, '<h1 class="tc" style="font-size:150px;line-height:178px">Pas de box<br>pendant<br>les fêtes ?<br><span class="ch">Zéro excuse</span></h1>'))
        e.append(A(H0, 3.6, 1160, '<p class="b muted" style="font-size:56px;line-height:72px">12 minutes, dans ton salon.</p>'))
    e.append(A(3.8, 10.2, 260, '<h2 class="ts">AMRAP 12 min</h2>'))
    e.append(A(3.8, 10.2, 400, '<p class="mono muted" style="font-size:36px;font-weight:700;margin:0">LE PLUS DE TOURS POSSIBLE</p>'))
    moves = [('12', 'Air squats'), ('9', 'Push-ups'), ('6', 'Burpees'), ('20', 'Mountain climbers')]
    for k, (n, mv) in enumerate(moves):
        e.append(A(4.3 + k * 0.7, 10.2, 500 + k * 170, f'<div class="step2"><span class="mono ch" style="font-size:64px;font-weight:700;width:130px;flex:none">{n}</span><span class="b" style="font-size:60px;font-weight:600">{mv}</span></div>'))
    e.append(A(10.4, 15.8, 260, '<p class="mono muted" style="font-size:36px;font-weight:700;margin:0">LE CHRONO · EN ACCÉLÉRÉ</p>'))
    e.append(A(10.4, 15.8, 340, '<p class="hero" style="font-size:240px;line-height:250px"><span class="cnt" data-from="720" data-to="0" data-t0="10.8" data-t1="13.8" data-lin="1" data-fmt="time">12:00</span></p>'))
    e.append(A(11.0, 15.8, 660, '<div class="card2"><p class="rk" style="margin:0">SCALED</p><p class="b" style="margin-top:8px;font-weight:600">Push-ups sur les genoux, burpees sans saut.</p></div>'))
    e.append(A(11.6, 15.8, 960, '<div class="card2"><p class="rk" style="margin:0">LE REPÈRE</p><p class="b" style="margin-top:8px;font-weight:600">Un rythme que tu tiens 12 minutes.</p></div>'))
    e.append(A(16.0, None, 300, '<h2 class="tc">Combien<br>de tours ?</h2>'))
    e.append(A(16.4, None, 740, '<p class="b">Ton score en commentaire, RX ou scaled.</p>'))
    e.append(A(17.0, None, 960, '<p class="mono ch" style="font-size:44px;line-height:60px;font-weight:700;margin:0">Envoie-le à ton binôme :<br>vous le faites à distance ?</p>'))
    return ''.join(e), 20.6, []

def pauses():
    e = []
    e.append(A(H0, 3.6, 260, '<span class="tag">Pacing · AMRAP</span>'))
    e.append(A(H0, 3.6, 400, '<h1 class="tc" style="font-size:150px;line-height:178px">Tu perds<br><span class="ch">3 minutes</span><br>sans bouger</h1>'))
    e.append(A(H0, 3.6, 980, '<p class="b muted" style="font-size:56px;line-height:72px">Dans un AMRAP de 12 min.</p>'))
    e.append(A(3.8, 10.4, 260, '<p class="mono muted" style="font-size:34px;font-weight:700;margin:0">EXEMPLE ILLUSTRATIF · AMRAP 12 MIN</p>'))
    e.append(A(3.8, 10.4, 340, '<h2 class="ts">Où passe<br>ton chrono</h2>'))
    e.append(A(4.4, 10.4, 640, '<p class="b" style="font-weight:600">En mouvement</p>'))
    e.append(A(4.4, 10.4, 720, '<div style="display:flex;align-items:center;gap:24px"><div class="bar grow" data-t0="4.6" style="width:620px;background:#5e646c"></div><span class="mono" style="font-size:52px;font-weight:700"><span class="cnt" data-from="0" data-to="540" data-t0="4.6" data-t1="5.6" data-fmt="time">0:00</span></span></div>'))
    e.append(A(5.6, 10.4, 860, '<p class="b" style="font-weight:600">À l\'arrêt</p>'))
    e.append(A(5.6, 10.4, 940, '<div style="display:flex;align-items:center;gap:24px"><div class="bar grow" data-t0="5.8" style="width:207px;background:#f3c34f"></div><span class="mono ch" style="font-size:52px;font-weight:700"><span class="cnt" data-from="0" data-to="180" data-t0="5.8" data-t1="6.8" data-fmt="time">0:00</span></span></div>'))
    e.append(A(7.0, 10.4, 1100, '<p class="b muted" style="font-size:44px;line-height:58px">Soit 1 minute sur 4.</p>'))
    e.append(A(10.6, 15.8, 260, '<h2 class="ts">Où elles<br>partent</h2>'))
    items = ['Mains sur les genoux avant de reprendre', 'Craie entre chaque tour', 'Lire le tableau en plein WOD', 'Barre posée « juste 5 secondes »']
    for k, it in enumerate(items):
        e.append(A(11.0 + k * 0.6, 15.8, 560 + k * 170, f'<div class="step2"><span class="mono ch" style="font-size:48px;font-weight:700;width:70px;flex:none">{k+1}</span><span class="b">{it}</span></div>'))
    e.append(A(16.0, None, 300, '<p class="mono ch" style="font-size:44px;font-weight:700;margin:0">LE REPÈRE</p>'))
    e.append(A(16.2, None, 400, '<h2 class="tc" style="font-size:130px;line-height:156px">5 respirations,<br>puis tu<br>repars</h2>'))
    e.append(A(16.8, None, 940, '<p class="b">Des pauses courtes et prévues.</p>'))
    e.append(A(17.4, None, 1080, '<p class="mono ch" style="font-size:44px;line-height:60px;font-weight:700;margin:0">Envoie-le à celui qui<br>se craie à chaque tour</p>'))
    return ''.join(e), 20.6, []

def janvier_box():
    e = []
    e.append(A(H0, 3.6, 260, '<span class="tag">Vie de box · Janvier</span>'))
    e.append(A(H0, 3.6, 400, '<h1 class="tc" style="font-size:150px;line-height:178px"><span class="ch">4 choses</span><br>vues en box<br>en janvier</h1>'))
    e.append(A(H0, 3.6, 980, '<p class="b muted" style="font-size:56px;line-height:72px">Dans toutes les box.</p>'))
    signes = ['Le parking plein à 18&nbsp;h, comme jamais',
              'Le nouveau qui part à fond au premier tour… et finit au sol',
              'La queue devant les rameurs avant le WOD',
              'Février&nbsp;: la moitié de la salle a disparu']
    for k, txt in enumerate(signes):
        t0 = 3.8 + k * 2.9; t1 = t0 + 2.8
        e.append(A(t0, t1, 260, f'<p class="hero" style="font-size:200px;line-height:210px">{k+1}</p>'))
        e.append(A(t0 + 0.3, t1, 520, f'<p class="b" style="font-size:78px;line-height:98px;font-weight:600">{txt}</p>'))
    e.append(A(15.6, None, 300, '<h2 class="tc" style="font-size:130px;line-height:156px">Toi, tu tiens<br>jusqu’en<br>mars&nbsp;?</h2>'))
    e.append(A(16.0, None, 820, '<p class="b">Régulier bat motivé.</p>'))
    e.append(A(16.0, None, 920, '<p class="b muted" style="font-size:48px;line-height:62px">Dis-le en commentaire.</p>'))
    e.append(A(16.6, None, 1080, '<p class="mono ch" style="font-size:44px;line-height:60px;font-weight:700;margin:0">Envoie-le à celui qui<br>a repris le 2 janvier</p>'))
    return ''.join(e), 20.2, []

def seg_bar(parts, total=100):
    cols = ['#f3c34f', '#c4c8cd']
    blocks = ''.join(f'<div style="flex:{p};height:64px;border-radius:10px;background:{cols[i % 2]};display:flex;align-items:center;justify-content:center;font:700 34px JetBrains Mono,monospace;color:#0e1013">{p}</div>' for i, p in enumerate(parts))
    return f'<div style="display:flex;gap:10px;width:888px">{blocks}</div>'

def wall_balls_100():
    e = []
    e.append(A(H0, 3.6, 260, '<span class="tag">Défi · Wall balls</span>'))
    e.append(A(H0, 3.6, 400, '<h1 class="tc" style="font-size:170px;line-height:196px"><span class="ch">100</span><br>wall balls</h1>'))
    e.append(A(H0, 3.6, 820, '<p class="b muted" style="font-size:56px;line-height:72px">Tu les découpes comment ?</p>'))
    opts = [('A', 'Tout d\'un coup', [100]), ('B', 'En dégressif', [40, 30, 20, 10]), ('C', '4 séries de 25', [25, 25, 25, 25]), ('D', '10 séries de 10', [10] * 10)]
    for k, (l, name, parts) in enumerate(opts):
        y = 300 + k * 270
        e.append(A(3.8 + k * 1.6, 16.2, y, f'<p class="mono ch" style="margin:0;font-size:44px;font-weight:700">{l} · <span style="color:#f2efe8">{name}</span></p>'))
        e.append(A(4.1 + k * 1.6, 16.2, y + 80, seg_bar(parts)))
    e.append(A(10.6, 16.2, 1390, '<p class="b muted" style="font-size:44px;line-height:58px">Pause courte entre les séries : 3 à 5 respirations.</p>'))
    e.append(A(16.4, None, 300, '<h2 class="tc">Toi,<br>A, B, C<br>ou D ?</h2>'))
    e.append(A(16.9, None, 1000, '<p class="b">Ta stratégie en commentaire.</p>'))
    e.append(A(17.5, None, 1130, '<p class="mono ch" style="font-size:44px;line-height:60px;font-weight:700;margin:0">Envoie-le à celui qui<br>part toujours en A</p>'))
    return ''.join(e), 21.0, []

def froning_2010():
    e = []
    e.append(A(H0, 3.6, 260, '<span class="tag">Histoire · 2010</span>'))
    e.append(A(H0, 3.6, 400, '<h1 class="tc" style="font-size:150px;line-height:178px">Il perd<br>le titre sur<br><span class="ch">une corde</span></h1>'))
    e.append(A(H0, 3.6, 980, '<p class="b muted" style="font-size:56px;line-height:72px">Et c’est sa meilleure leçon.</p>'))
    e.append(A(3.8, 8.0, 300, '<p class="mono muted" style="font-size:40px;font-weight:700;margin:0">GAMES 2010 · DERNIÈRE ÉPREUVE</p>'))
    e.append(A(4.0, 8.0, 400, '<h2 class="ts">Rich Froning<br>est <span class="ch">en tête</span>.</h2>'))
    e.append(A(5.2, 8.0, 720, '<p class="b">Il reste des montées de corde.</p>'))
    e.append(A(8.2, 12.6, 300, '<h2 class="ts">Il grimpe<br><span class="ch">avec les bras</span></h2>'))
    e.append(A(8.8, 12.6, 600, '<p class="b">Sans bloquer la corde avec les pieds.</p>'))
    e.append(A(9.6, 12.6, 760, '<p class="b">Il glisse, redescend, recommence.</p>'))
    e.append(A(10.6, 12.6, 920, '<p class="b muted">12e de l’épreuve. 2e au général.</p>'))
    e.append(A(12.8, 16.6, 300, '<p class="mono muted" style="font-size:40px;font-weight:700;margin:0">LES ANNÉES SUIVANTES</p>'))
    e.append(A(13.0, 16.6, 400, '<h2 class="tc" style="font-size:170px;line-height:190px"><span class="ch">4 titres</span><br>d’affilée</h2>'))
    e.append(A(13.8, 16.6, 820, '<p class="mono" style="font-size:52px;font-weight:700;margin:0">2011 · 2012 · 2013 · 2014</p>'))
    e.append(A(16.8, None, 300, '<p class="mono ch" style="font-size:44px;font-weight:700;margin:0">LA LEÇON</p>'))
    e.append(A(17.0, None, 400, '<h2 class="tc" style="font-size:130px;line-height:156px">Ta pire<br>épreuve te dit<br>quoi travailler</h2>'))
    e.append(A(17.8, None, 940, '<p class="mono ch" style="font-size:44px;line-height:60px;font-weight:700;margin:0">Envoie-le à celui qui<br>évite les cordes</p>'))
    return ''.join(e), 21.6, []

def froning_2010_v2():
    e = []
    e.append(A(H0, 3.6, 260, '<span class="tag">Histoire · 2010</span>'))
    e.append(A(H0, 3.6, 400, '<h1 class="tc" style="font-size:150px;line-height:178px">Il perd<br>le titre sur<br><span class="ch">une corde</span></h1>'))
    e.append(A(H0, 3.6, 980, '<p class="b muted" style="font-size:56px;line-height:72px">Il est à quelques cordes du titre.</p>'))
    e.append(A(3.8, 8.0, 300, '<p class="mono muted" style="font-size:40px;font-weight:700;margin:0">GAMES 2010 · DERNIÈRE ÉPREUVE</p>'))
    e.append(A(4.0, 8.0, 400, '<h2 class="ts">Rich Froning<br>est <span class="ch">en tête</span>.</h2>'))
    e.append(A(5.2, 8.0, 720, '<p class="b">Il reste des montées de corde.</p>'))
    e.append(A(8.2, 12.6, 300, '<h2 class="ts">Il grimpe<br><span class="ch">avec les bras</span></h2>'))
    e.append(A(8.8, 12.6, 600, '<p class="b">Sans bloquer la corde avec les pieds.</p>'))
    e.append(A(9.6, 12.6, 760, '<p class="b">Il glisse, redescend, recommence.</p>'))
    e.append(A(10.6, 12.6, 920, '<p class="b muted">12e de l’épreuve. 2e au général.</p>'))
    e.append(A(12.8, None, 300, '<p class="mono muted" style="font-size:40px;font-weight:700;margin:0">LES ANNÉES SUIVANTES</p>'))
    e.append(A(13.0, None, 400, '<h2 class="tc" style="font-size:170px;line-height:190px"><span class="ch">4 titres</span><br>d’affilée</h2>'))
    e.append(A(13.8, None, 820, '<p class="mono" style="font-size:52px;font-weight:700;margin:0">2011 · 2012 · 2013 · 2014</p>'))
    e.append(A(16.0, None, 1100, '<p class="b muted" style="font-size:44px;line-height:58px">Pour celui qui saute toujours les cordes.</p>'))
    return ''.join(e), 19.0, []

def husafell():
    import base64 as _b
    pm = _b.b64encode(open('/tmp/fnt/fontsource-permanent-marker-6.0.0/package/files/permanent-marker-latin-400-normal.woff2','rb').read()).decode()
    e = [f'<style>@font-face{{font-family:PM;src:url(data:font/woff2;base64,{pm})}}.pm{{font-family:PM;margin:0}}</style>']
    e.append(A(H0, 3.6, 260, '<p class="pm ch" style="font-size:250px;line-height:270px">186 kg</p>'))
    e.append(A(H0, 3.6, 600, '<p class="b" style="font-size:64px;line-height:82px">Une pierre.<br>La porte d’une bergerie.<br>Un test de force.</p>'))
    e.append(A(3.8, 8.0, 300, '<p class="mono muted" style="font-size:42px;font-weight:700;margin:0">ISLANDE, VERS 1756</p>'))
    e.append(A(4.0, 8.0, 400, '<p class="b" style="font-size:66px;line-height:86px">Un pasteur construit<br>une bergerie à Húsafell.</p>'))
    e.append(A(5.2, 8.0, 640, '<p class="pm" style="font-size:96px;line-height:116px">La porte,<br><span class="ch">c’est la pierre.</span></p>'))
    e.append(A(8.2, 14.2, 260, '<p class="b" style="font-size:56px;line-height:72px">Tu la soulèves, tu la serres<br>contre toi, et tu fais<br>le tour de l’enclos.</p>'))
    e.append(A(8.4, 14.2, 560, '<svg width="760" height="520" viewBox="0 0 760 520"><path id="pen" d="M380 40 C600 36 720 130 712 260 C704 400 580 484 380 480 C170 476 52 392 48 258 C44 120 170 44 380 40 Z" fill="none" stroke="#c4c8cd" stroke-width="10" stroke-linecap="round" stroke-dasharray="2 26"/><circle id="dot" r="26" fill="#f3c34f" cx="380" cy="40"/><text x="380" y="285" text-anchor="middle" font-family="PM" font-size="86" fill="#f2efe8" id="dist">0 m</text></svg>'))
    e.append(A(12.0, 14.2, 1110, '<p class="pm ch" style="font-size:84px;line-height:100px">Fullsterkur.</p><p class="b muted" style="font-size:46px;line-height:60px">« Pleinement fort », en islandais.</p>'))
    e.append(A(14.4, 17.4, 300, '<p class="mono muted" style="font-size:42px;font-weight:700;margin:0">2017</p>'))
    e.append(A(14.6, 17.4, 400, '<p class="b" style="font-size:66px;line-height:86px">Hafþór Björnsson<br>la porte en ligne droite<br>sur</p><p class="pm ch" style="font-size:220px;line-height:240px">90 m</p>'))
    e.append(A(17.6, None, 300, '<h2 class="tc" style="font-size:140px;line-height:160px">Et toi ?</h2>'))
    e.append(A(18.0, None, 520, '<p class="b" style="font-size:60px;line-height:78px">Ton sandbag le plus lourd,<br>tu le portes sur<br>combien de mètres ?</p>'))
    e.append(A(18.6, None, 820, '<p class="mono ch" style="font-size:44px;font-weight:700;margin:0">Un chiffre en commentaire.</p>'))
    e.append("""<script>window.scene=function(t){const p=document.getElementById('pen');if(!p)return;const L=p.getTotalLength(),u=Math.min(Math.max((t-9.2)/2.8,0),1),q=p.getPointAtLength(L*u),d=document.getElementById('dot');d.setAttribute('cx',q.x);d.setAttribute('cy',q.y);document.getElementById('dist').textContent=Math.round(34*u)+' m';};</script>""")
    return ''.join(e), 20.6, []

REELS = {'62-husafell': husafell, '61-v2-froning-2010': froning_2010_v2, '60-wall-balls-100': wall_balls_100, '61-froning-2010': froning_2010, '55-janvier-box': janvier_box, '45-athlete-traduit': athlete_traduit, '46-wod-fetes-a': lambda: wod_fetes('a'), '46-wod-fetes-b': lambda: wod_fetes('b'),
         '48-tableau-traduit': tableau_traduit, '49-pauses': pauses,
         'meca-deadlift': meca_deadlift, 'suivi-3min': suivi_3min, '32-accro-box': accro_box, '33-tu-preferes': tu_preferes, '35-rameur-500': rameur_500, '36-wod-noel': wod_noel,
         '27-coach-traduit': coach_traduit, '28-trop-vite': trop_vite, '30-tabata-squats': tabata_squats, '31-mythes-2': mythes_2,
         '25-squat-3-versions': squat_3, '24-profils-box': profils_box, '23-double-unders': double_unders, '22-death-by': death_by, '10-fran': fran, '11-rpe': rpe, '12-hollow': hollow,
         '13-cindy': cindy, '14-quiz-benchmarks': quiz, '15-sac-de-box': sac, '16-mythes': mythes,
         '17-a-ou-b-burpees': ab_burpees, '18-defi-binome': defi_binome, '20-no-rep': no_rep, '21-apres-wod': apres_wod}

def page_html(body):
    return (f"<!doctype html><html lang='fr'><head><meta charset='utf-8'><style>{font_faces(FONTS)}\n{CSS}</style></head>"
            f"<body><div id='v'>{body}{BRAND}</div><script>{JS}</script></body></html>")

def audio(path, dur, sounds):
    sr = 48000
    x = np.zeros(int(sr * dur))
    def tone(t0, f, d, vol):
        n = int(sr * d); tt = np.arange(n) / sr
        env = np.minimum(1, tt / 0.004) * np.exp(-tt / (d / 3))
        s = int(sr * t0); x[s:s + n] += vol * env * np.sin(2 * np.pi * f * tt)
    for t, kind in (sounds if BEEPS else []):
        if kind == 'click': tone(t, 1800, 0.05, 0.18)
        elif kind == 'tick': tone(t, 1400, 0.04, 0.12)
        elif kind == 'go':
            for k in range(3): tone(t - 0.9 + k * 0.3, 880, 0.12, 0.3)
            tone(t, 1320, 0.35, 0.35)
        elif kind == 'stop': tone(t, 1320, 0.6, 0.35)
    pcm = (np.clip(x, -1, 1) * 32767).astype('<i2')
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())

def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    out = Path(args[0]); out.mkdir(parents=True, exist_ok=True)
    slugs = args[1:] or list(REELS)
    frames = next((a.split('=', 1)[1] for a in sys.argv if a.startswith('--frames=')), None)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={'width': W, 'height': H}, device_scale_factor=1)
        for slug in slugs:
            body, dur, sounds = REELS[slug]()
            hp = out / f'.{slug}.html'; hp.write_text(page_html(body), encoding='utf-8')
            pg.goto(hp.as_uri())
            miss = pg.evaluate("""async () => { const o=[]; for (const f of ['Anton','JetBrains Mono','Inter']) { if(!(await document.fonts.load(`40px '${f}'`)).length) o.push(f);} return o; }""")
            if miss: sys.exit(f'Police manquante : {miss}')
            pg.evaluate('document.fonts.ready')
            el = pg.locator('#v')
            if frames:
                for t in frames.split(','):
                    pg.evaluate(f'frame({t})'); el.screenshot(path=str(out / f'{slug}-t{t}.png'))
                continue
            # couverture
            pg.evaluate('frame(2.0)'); el.screenshot(path=str(out / f'{slug}-cover.jpg'), type='jpeg', quality=97)
            wav = out / f'.{slug}.wav'; audio(wav, dur, sounds)
            tmp = out / f'.{slug}.tmp.mp4'
            # Export haute qualité (22 déc. 2026) : images PNG sans perte, couleurs BT.709 balisées,
            # x264 très peu compressé et une image clé par seconde, pour que la recompression
            # d'Instagram parte d'une source propre (avant : JPEG + CRF 18, environ 0,3 Mb/s).
            ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', str(FPS), '-c:v', 'png', '-i', '-',
                                   '-i', str(wav), '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
                                   '-c:v', 'libx264', '-preset', 'slow', '-tune', 'animation', '-crf', '10', '-g', str(FPS),
                                   '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
                                   '-r', str(FPS), '-c:a', 'aac', '-b:a', '128k', '-ar', '48000', '-shortest', '-movflags', '+faststart', str(tmp)],
                                  stdin=subprocess.PIPE)
            for i in range(int(dur * FPS)):
                pg.evaluate(f'frame({i / FPS})')
                ff.stdin.write(el.screenshot(type='png'))
            ff.stdin.close()
            if ff.wait() == 0:
                tmp.rename(out / f'{slug}-reel.mp4')
            else:
                sys.exit(f'ffmpeg a échoué pour {slug}')
            wav.unlink(); hp.unlink()
            print('ok', slug)
        b.close()

main()
