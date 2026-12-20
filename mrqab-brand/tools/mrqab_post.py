#!/usr/bin/env python3
"""Merqab post renderer: one spec (JSON) -> X image 4:5 PNG + 9:16 motion-graphics reel MP4
(no music; synthesized sound effects synced to the text). Rhythm: the big headline is TYPED letter by letter with a
soft keyboard sound per keystroke: the first three words type fast (slower than a burst) from ~0.1s, the rest of the headline types
calmly (short pauses at spaces and punctuation); then a pause; then the subtitle, then the chart
rows enter one by one and grow/count with a natural cadence; then footer + note. Last real motion lands ~15s on
average (row spacing is solved from the row count); video length = last motion + 1s hold.
+ <key>_cover.png: a dedicated COVER CARD (owner-approved, Box-Map style): logo bar on top and the big headline ALONE,
large (auto-fit, max 4 lines), right-aligned, vertically centred in the frame (inside the 3:4 profile-grid crop), mint <em> word,
short mint rule under it. No sub/chart/note/footer. The card fills the FIRST 0.3s of the reel (TikTok + Instagram grid cover);
then the normal animation starts (headline typed letter by letter, etc.). cover_ms = 150 (middle of the card).
Buffer: ALWAYS send thumbnailOffset = cover_ms exactly as printed (Instagram AND TikTok). NEVER send 0.

Usage:  python3 mrqab_post.py spec.json OUT_DIR [--brand BRAND_DIR]

spec = {
  "key": "daily_2026-11-26_activities",
  "kicker": "نبض السوق",
  "title": "رصدنا <em>36 متجــر</em> جديد",      # one <em> word (mint + kashida)
  "sub": "الأنشطة الأكثر رصد في 26 نوفمبر",    # optional
  "title_size": 70,      # optional headline size in px (default 78 on X, 82 on reels); only for long fixed headlines
  "body": {"type": "hbars", "rows": [["الأزياء والعبايات", 7], ...], "suffix": "", "highlight": [0]}
        | {"type": "vbars", "rows": [["سبتمبر", 120], ...], "highlight": [2]}
        | {"type": "bignum", "value": 36, "prefix": "", "suffix": "", "label": "...", "note": "...", "size": 250}   # size optional (px, default 300)
        | {"type": "cards", "items": [["1,420", "متجر منذ أكتوبر"], ...]}
        # six shapes approved by the owner on 2026-12-20:
        | {"type": "funnel", "rows": [["فحصناها", 1264], ["موثّقة بسجل تجاري", 348], ...], "highlight": [3]}   # 3-5 steps, never increasing; default highlight = last; widths are true to scale
        | {"type": "dots", "value": 9, "label": "بس من كل <span class=\"num\">100</span> متجر ..."}             # whole number 1-99 out of 100 dots; write "بالتقريب" in source if rounded
        | {"type": "split", "items": [{"name": "سلة", "value": 10.2, "suffix": "%", "text": "..."}, {...}], "highlight": 0}   # exactly two sides
        | {"type": "calendar", "rows": [["2026-12-04", 97], ...], "highlight": ["2026-12-08"]}              # consecutive days, max 5 calendar weeks (Sun-Sat); default highlight = max
        | {"type": "trend", "rows": [["8", 28], ["9", 28], ...], "suffix": "%"}                              # 4-12 points, oldest first (drawn right to left); high = mint, low = lavender
        | {"type": "myth", "myth": "الانطباع الشائع", "value": 97, "suffix": "%", "fact": "الواقع بالأرقام"},   # one-line myth; optional "myth_head" / "fact_head"
  "note": "سطر تفسير يظهر بمؤثر كتابي",            # optional
  "cta": {"text": "مقدم خدمات للمتاجر؟ اطلب القائمة...", "email": "mrqabco@gmail.com"},  # optional call-to-action box (after the note)
  "source": "رصد مرقاب لـ36 متجر جديد · 26 نوفمبر 2026",
  "duration": 16          # optional; default = last motion + 1s
}
Numbers inside Arabic text must be wrapped as <span class="num">42.5%</span>.
Latin words / domain extensions inside Arabic text too, or the dot jumps: <span class="num">.com</span>, <span class="num">.sa</span>.
Owner rule: numbers sit on the RIGHT (RTL) — the bignum value is right-aligned by the tool; never override alignment.
"highlight" is a list of row indexes (e.g. [1]); do not set "duration" in daily specs (computed).
"""
import json, sys, os, subprocess, shutil, tempfile, argparse, html as H

BASE_URL = "https://raw.githubusercontent.com/madhiwork-netizen/storesscraper/main/mrqab-brand"

CSS = r"""
@font-face{font-family:'TS';src:url('B/thmanyah-sans-Medium.woff2');font-weight:500}
@font-face{font-family:'TS';src:url('B/thmanyah-sans-Bold.woff2');font-weight:700}
@font-face{font-family:'TS';src:url('B/thmanyah-sans-Black.woff2');font-weight:900}
@font-face{font-family:'SG';src:url('B/space-grotesk-latin-700-normal.woff2');font-weight:700}
@font-face{font-family:'SG';src:url('B/space-grotesk-latin-500-normal.woff2');font-weight:500}
*{box-sizing:border-box;margin:0;padding:0}
html{overflow:hidden}
body{width:1080px;height:HPX;background:#0D0118;color:#F2EEFF;font-family:'TS';direction:rtl;overflow:hidden;position:relative}
.glow{position:absolute;top:-260px;left:-260px;width:900px;height:900px;border-radius:50%;background:radial-gradient(circle,rgba(123,69,218,.24),rgba(123,69,218,0) 65%);pointer-events:none}
.eye{position:absolute;left:50%;bottom:-330px;width:1100px;height:1100px;margin-left:-550px;opacity:.42;
 -webkit-mask-image:radial-gradient(circle at 50% 50%,#000 38%,transparent 68%),linear-gradient(to bottom,transparent 0%,#000 45%);
 -webkit-mask-composite:source-in;mask-composite:intersect;background:url('B/eye.png') center/cover;border-radius:50%}
.post{position:relative;width:1080px;height:HPX;padding:PAD;display:flex;flex-direction:column}
.top{display:flex;justify-content:space-between;align-items:center;height:76px}
.brand{display:flex;align-items:center;gap:22px}
.brand img{width:74px;height:74px;border-radius:50%;border:2px solid #2A1B45}
.brand span{font-weight:900;font-size:58px;font-feature-settings:'salt','ss04'}
.handle{font-family:'SG';font-weight:500;font-size:30px;color:#9A8FB5;direction:ltr}
.kicker{margin-top:56px;display:inline-flex;align-self:flex-start;gap:12px;align-items:center;font-weight:700;font-size:30px;color:#5FD3BF;border:2px solid rgba(95,211,191,.35);border-radius:40px;padding:8px 26px 10px}
.kicker i{width:12px;height:12px;border-radius:50%;background:#5FD3BF;display:block}
h1{margin-top:30px;font-weight:900;font-size:H1PX;line-height:1.22;font-feature-settings:'salt','ss04'}
h1 .w{display:inline-block}
h1 em{font-style:normal;color:#5FD3BF;display:inline-block}
.sub{margin-top:18px;font-weight:500;font-size:34px;line-height:1.55;color:#C9B0FF}
.num{font-family:'SG';font-weight:700;direction:ltr;unicode-bidi:isolate;display:inline-block}
.body{flex:1;display:flex;flex-direction:column;justify-content:center;min-height:0;padding:30px 0}
.foot{border-top:2px solid #241638;padding-top:28px;display:flex;justify-content:space-between;align-items:center;gap:30px}
.src{font-weight:500;font-size:22px;color:#9A8FB5;line-height:1.5}
.tag{font-family:'SG';font-weight:700;font-size:26px;direction:ltr;white-space:nowrap}
.tag b{color:#5FD3BF}
.note{margin-top:34px;font-weight:500;font-size:28px;color:#9A8FB5;line-height:1.6}
.hrow{display:flex;align-items:center;gap:22px;margin:13px 0}
.hrow .lab{width:330px;font-weight:700;font-size:32px;line-height:1.75;padding:2px 0 8px;margin:-2px 0 -8px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.hrow .trk{flex:1;height:34px;background:#1C1030;border-radius:17px;overflow:hidden;display:flex}
.hrow .fil{height:100%;background:#7B45DA;border-radius:17px}
.hrow.hl .fil{background:#5FD3BF}
.hrow .val{width:110px;font-family:'SG';font-weight:700;font-size:38px;text-align:left;direction:ltr}
.hrow.hl .val{color:#5FD3BF}
.vwrap{display:flex;align-items:flex-end;justify-content:space-between;gap:18px;height:620px}
.vcol{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;height:100%}
.vcol .v{font-family:'SG';font-weight:700;font-size:34px;margin-bottom:12px}
.vcol .bar{width:100%;background:#3A2366;border-radius:14px 14px 0 0}
.vcol.hl .bar{background:#5FD3BF}.vcol.hl .v{color:#5FD3BF}
.vcol .l{margin-top:14px;font-weight:500;font-size:26px;color:#9A8FB5;white-space:nowrap}
.big{font-family:'SG';font-weight:700;font-size:300px;line-height:1;color:#5FD3BF;direction:ltr;text-align:right}
.bigl{font-weight:700;font-size:40px;margin-top:20px;line-height:1.4}
.bign{font-weight:500;font-size:30px;color:#9A8FB5;margin-top:12px}
.cta{margin-top:40px;background:#150A24;border:3px solid #5FD3BF;border-radius:28px;padding:30px 40px 32px;display:flex;flex-direction:column;gap:14px}
.cta .ct{font-weight:700;font-size:34px;line-height:1.5;color:#F2EEFF}
.cta .cm{font-family:'SG';font-weight:700;font-size:46px;color:#5FD3BF;direction:ltr;text-align:right}
.cards{display:flex;flex-direction:column;gap:22px}
.card{background:#150A24;border:2px solid #2A1B45;border-radius:24px;padding:30px 40px;display:flex;align-items:center;gap:30px}
.card .cn{font-family:'SG';font-weight:700;font-size:56px;color:#F2EEFF;direction:ltr;min-width:240px;text-align:right}
.card:first-child .cn{color:#5FD3BF}
.card .cd{font-weight:500;font-size:27px;color:#9A8FB5;line-height:1.5}
.fn{display:flex;flex-direction:column;gap:12px}
.fr{display:flex;align-items:center;gap:26px}
.fr .t{width:270px;font-weight:700;font-size:31px;line-height:1.5}
.fr .z{flex:1;display:flex;justify-content:center;align-items:center;gap:18px}
.fr .fs{border-radius:22px;background:#7B45DA;display:flex;align-items:center;justify-content:center;white-space:nowrap;min-width:6px}
.fr .fv{font-family:'SG';font-weight:700;font-size:46px;direction:ltr}
.fr.hl .fs{background:#5FD3BF}.fr.hl .fs .fv{color:#0D0118}.fr.hl .z>.fv{color:#5FD3BF}
.dw{display:flex;align-items:center;gap:52px}
.dg{display:grid;grid-template-columns:repeat(10,1fr);gap:13px;width:540px;flex:none}
.dg i{aspect-ratio:1;border-radius:50%;background:#2C1A4F;display:block}
.dg i u{display:block;width:100%;height:100%;border-radius:50%;background:#5FD3BF;box-shadow:0 0 18px rgba(95,211,191,.5)}
.dt .dn{font-family:'SG';font-weight:700;font-size:170px;line-height:1;color:#5FD3BF;direction:ltr;text-align:right}
.dt .dl{font-weight:700;font-size:35px;line-height:1.5;margin-top:14px}
.sp{display:flex;gap:24px;height:600px}
.sd{flex:1;min-width:0;border-radius:32px;padding:44px 40px;display:flex;flex-direction:column;justify-content:space-between;background:#150A24;border:2px solid #2A1B45}
.sd .p{font-weight:900;font-size:60px;line-height:1.3;font-feature-settings:'salt','ss04'}
.sd .q{font-family:'SG';font-weight:700;font-size:112px;line-height:1;direction:ltr;text-align:right;white-space:nowrap}
.sd .m{font-weight:500;font-size:29px;line-height:1.5;margin-top:16px;color:#C9B0FF}
.sd.hl{background:#5FD3BF;border-color:#5FD3BF;color:#0D0118}.sd.hl .m{color:#0D0118}
.cl{display:grid;grid-template-columns:repeat(7,1fr);gap:14px}
.cl .wd{font-weight:500;font-size:24px;color:#9A8FB5;text-align:center;padding-bottom:4px}
.cl .d{border-radius:20px;padding:12px 14px;display:flex;flex-direction:column;justify-content:space-between}
.cl .d small{font-family:'SG';font-weight:500;font-size:24px;line-height:1.1;opacity:.75}
.cl .d b{font-family:'SG';font-size:40px;line-height:1.2;text-align:center}
.cl .d.e{background:#130821}.cl .d.hl{background:#5FD3BF;color:#0D0118}
.tr{position:relative;direction:ltr}
.tr svg{width:100%;display:block;overflow:visible}.tr svg+svg{position:absolute;inset:0}
.mf{display:flex;flex-direction:column;gap:26px}
.mf>div{border-radius:30px;padding:26px 36px}
.mf .h{font-weight:700;font-size:30px;margin-bottom:12px}
.my{border:3px dashed #4A3278}.my .h{color:#C9B0FF}
.my p{font-weight:700;font-size:34px;line-height:1.5;color:#9A8FB5;text-decoration:line-through;text-decoration-color:#7B45DA;text-decoration-thickness:4px}
.fa{background:#150A24;border:3px solid #5FD3BF}.fa .h{color:#5FD3BF}
.fa .g{font-family:'SG';font-weight:700;font-size:150px;line-height:1;color:#5FD3BF;direction:ltr;text-align:right}
.fa p{font-weight:700;font-size:32px;line-height:1.5;margin-top:14px}
"""

JS = r"""
const cl=x=>Math.min(Math.max(x,0),1);
const eOut=x=>1-Math.pow(1-cl(x),3);
const eSoft=x=>{x=cl(x);return x<.5?4*x*x*x:1-Math.pow(-2*x+2,3)/2;};
const seg=(t,a,b)=>eOut((t-a)/(b-a));
const sseg=(t,a,b)=>eSoft((t-a)/(b-a));
const fmt=(v,d)=>Number(v).toLocaleString('en-US',{minimumFractionDigits:d,maximumFractionDigits:d});
function set(el,o,y,s){if(!el)return;el.style.opacity=o;el.style.transform=`translateY(${y}px) scale(${s??1})`;}
window.render=function(t){
  const D=window.DUR, L=window.TL, fin=t>=D;
  const eye=document.querySelector('.eye'); if(eye){eye.style.transform=`scale(${1+0.05*t/D})`; eye.style.opacity=.42*seg(t,0,.6);}
  const g=document.querySelector('.glow'); if(g) g.style.opacity=.75+.25*Math.sin(t*1.3);
  let p=seg(t,L.top[0],L.top[1]); set(document.querySelector('.top'),p,(1-p)*-24);
  p=seg(t,L.kick[0],L.kick[1]); set(document.querySelector('.kicker'),p,0,.85+.15*p);
  const dot=document.querySelector('.kicker i'); dot.style.opacity=.45+.55*Math.abs(Math.cos(t*2.4));
  document.querySelectorAll('h1 .c').forEach((c,i)=>{const q=cl((t-L.cAt[i])/L.cFade);
    c.style.color=c.dataset.m?`rgba(95,211,191,${q})`:`rgba(242,238,255,${q})`;});
  const em=document.querySelector('h1 em'); if(em){const st=L.tEnd, q=seg(t,st,st+.4);
    const pulse=t>st? .5+.5*Math.sin((t-st)*2.0):0;
    em.style.textShadow=`0 0 ${16+24*pulse}px rgba(95,211,191,${(.25+.4*pulse)*q})`;}
  p=seg(t,L.sub[0],L.sub[1]); set(document.querySelector('.sub'),p,(1-p)*16);
  const at=i=>L.rowAt[Math.min(i,L.rowAt.length-1)];
  document.querySelectorAll('[data-in]').forEach(el=>{const a=at(+el.dataset.i||0), q=seg(t,a,a+L.rin); set(el,q,(1-q)*22);});
  document.querySelectorAll('[data-count]').forEach(el=>{const a=at(+el.dataset.i||0)+L.rin*.6, v=+el.dataset.count, d=+el.dataset.dec||0;
    const q=sseg(t,a,a+L.cnt); el.textContent=(el.dataset.pre||'')+fmt(v*q,d)+(el.dataset.suf||'');});
  document.querySelectorAll('[data-grow]').forEach(el=>{const a=at(+el.dataset.i||0)+L.rin*.6, q=sseg(t,a,a+L.cnt);
    el.style[el.dataset.axis||'width']=(+el.dataset.grow*q)+'%';});
  document.querySelectorAll('[data-lit]').forEach(el=>{const a=at(0)+L.rin*.6+L.cnt*(+el.dataset.lit); const q=seg(t,a,a+.3); el.style.opacity=q; el.style.transform=`scale(${.4+.6*q})`;});
  document.querySelectorAll('[data-draw]').forEach(el=>{const r=L.rowAt, p=cl((t-r[0]-.1)/(r[r.length-1]-r[0]||1)), f=t>=r[0]?(62+(+el.dataset.draw)*p)/900:0;
    el.style.clipPath=`inset(-80px -80px -80px ${100-100*f}%)`;});
  document.querySelectorAll('[data-strike]').forEach(el=>{const a=at(1)-.5; el.style.textDecorationColor=`rgba(123,69,218,${seg(t,a,a+.4)})`;});
  const lead=document.querySelector('.hrow.hl .fil, .vcol.hl .bar, .big, .card:first-child, .fr.hl .fs, .dn, .sd.hl, .cl .d.hl, .fa .g');
  if(lead && t>L.glow){const s=.5+.5*Math.sin((t-L.glow)*2.0); lead.style.filter=`drop-shadow(0 0 ${8+14*s}px rgba(95,211,191,.45))`;}
  const note=document.querySelector('.note'); if(note){const c=cl((t-L.note[0])/(L.note[1]-L.note[0]));
    note.style.clipPath=`inset(0 0 0 ${100-100*c}%)`; note.style.opacity=c>0?1:0;}
  const cta=document.querySelector('.cta'); if(cta){const q=seg(t,L.cta[0],L.cta[1]); set(cta,q,(1-q)*24,.96+.04*q);
    cta.querySelectorAll('.k').forEach((c,i)=>{const a=L.ctaAt[i], v=cl((t-a)/L.cFade);
      c.style.color=c.closest('.cm')?`rgba(95,211,191,${v})`:`rgba(242,238,255,${v})`;});
    const s=t>L.cta[2]? .5+.5*Math.sin((t-L.cta[2])*2.0):0; cta.style.boxShadow=`0 0 ${10+22*s}px rgba(95,211,191,${.35*q*(t>L.cta[2]?1:0)})`;}
  p=seg(t,L.foot[0],L.foot[1]); set(document.querySelector('.foot'),p,(1-p)*14);
  const tag=document.querySelector('.tag b'); if(tag) tag.style.textShadow=`0 0 ${10+10*Math.abs(Math.sin(t*1.7))}px rgba(95,211,191,.5)`;
  if(fin){document.querySelectorAll('*').forEach(e=>{e.style.filter='';});
    document.querySelectorAll('h1 em,.tag b').forEach(e=>e.style.textShadow='');
    const cf=document.querySelector('.cta'); if(cf){cf.style.boxShadow=''; cf.querySelectorAll('.k').forEach(c=>c.style.color='');}
    document.querySelectorAll('h1 .c').forEach(c=>c.style.color='');}
};
"""

PUNCT = set("؟?!،,.:؛")
def title_tokens(t):
    """Words of the headline; <em>..</em> and <span class="num">..</span> stay whole; a lone punctuation mark sticks to the word before it."""
    import re
    out = []
    for x in re.findall(r'<em>.*?</em>|<span class="num">.*?</span>|[^\s<]+', t):
        if out and x and all(c in PUNCT for c in x): out[-1] += x
        else: out.append(x)
    return out

def title_chars(t):
    """Per token: list of typed characters (combining marks stay with their base letter)."""
    import re, unicodedata
    out = []
    for tok in title_tokens(t):
        txt = re.sub(r"<[^>]+>", "", tok); cs = []
        for ch in txt:
            if cs and unicodedata.combining(ch): cs[-1] += ch
            else: cs.append(ch)
        out.append(cs)
    return out

def type_schedule(t, start=.1, fast=.05, calm=.072, nfast=3, seed=11):
    """Keystroke times for the headline: [(time, kind)] kind in {'key','space'}; chars -> list of times per typed char."""
    import random
    rnd = random.Random(seed); ev = []; ct = []; x = start
    words = title_chars(t)
    for w, cs in enumerate(words):
        for ch in cs:
            ct.append(round(x, 3)); ev.append((round(x, 3), "key"))
            dt = fast if w < nfast else calm
            x += dt * rnd.uniform(.82, 1.18)
            if w >= nfast and ch in PUNCT: x += .12
        if w < len(words) - 1:
            ev.append((round(x, 3), "space"))
            x += (fast * 1.2) if w < nfast - 1 else (.13 if w == nfast - 1 else .1)
    return ct, ev

def cta_chars(txt):
    """Typed characters of a CTA line (combining marks stay with their base letter); spaces are their own items."""
    import unicodedata
    cs = []
    for ch in txt:
        if cs and unicodedata.combining(ch) and cs[-1] != " ": cs[-1] += ch
        else: cs.append(ch)
    return cs

def timeline(spec):
    """Shared timing for animation (JS) and typing sound (audio).
    Headline: first word pops in fast, the rest types in calmly; a pause (the cover lives in it); subtitle; chart rows
    one by one with a natural cadence; footer + note. Row spacing is solved so the last motion lands near TARGET."""
    import re
    TARGET = 15.0
    nw = len(title_tokens(spec["title"]))
    b = spec["body"]; ty = b["type"]
    if ty == "bignum": n = 1 + bool(b.get("label")) + bool(b.get("note"))
    elif ty == "dots": n = 2                                                      # count + dots, then the label
    elif ty == "myth": n = 3                                                      # myth, fact number, fact line
    else: n = len(b.get("rows", b.get("items", [1])))
    L = {"top": [0.0, .25], "kick": [0.0, .25], "cFade": .05}
    L["cAt"], L["keys"] = type_schedule(spec["title"])
    nf = sum(len(c) for c in title_chars(spec["title"])[:3])
    L["fastEnd"] = round(L["cAt"][min(nf, len(L["cAt"])) - 1], 3)               # last key of the first three words
    L["tEnd"] = round(L["cAt"][-1] + L["cFade"] + .02, 3)                       # headline fully typed
    L["cover"] = round(L["tEnd"] + .3, 3)                                       # teaser cover: headline only
    gap = .9
    hasSub, hasNote = bool(spec.get("sub")), bool(spec.get("note"))
    L["sub"] = [L["tEnd"] + gap, L["tEnd"] + gap + .6]
    b0 = (L["sub"][1] + .35) if hasSub else (L["tEnd"] + gap)
    L["rin"] = .4                                                                # row entrance
    L["cnt"] = {"bignum": 2.8, "cards": .5, "vbars": 1.2, "dots": 2.8, "split": 2.6, "calendar": .8, "trend": .3, "myth": 2.0}.get(ty, 1.3)          # growth / count duration
    noteDur = 1.8 if hasNote else 0
    tail = (.4 + noteDur) if hasNote else .8                                     # after rowsEnd
    budget = TARGET - tail - b0 - L["cnt"] - L["rin"] * .6
    lo, hi = {"vbars": (.7, 1.8), "cards": (1.0, 2.4), "bignum": (1.0, 2.6),
              "funnel": (1.3, 2.2), "dots": (3.3, 3.6), "split": (2.4, 3.2), "calendar": (.12, .6), "trend": (.4, 1.2), "myth": (2.3, 2.8)}.get(ty, (.9, 2.2))
    if ty == "bignum":   # the count first, then label, then the small note line
        stag = min(hi, max(lo, (TARGET - tail - b0 - L["rin"] - L["cnt"] - .3 - L["rin"]) / max(1, n - 1))) if n > 1 else 0
        if spec.get("cta") and n > 1: stag = L["rin"] + .15      # with a CTA: each line comes right after the one before
        L["rowAt"] = [round(b0, 3)] + [round(b0 + L["rin"] + L["cnt"] + .3 + k * stag, 3) for k in range(n - 1)]
        L["rowsEnd"] = round(max(b0 + L["rin"] * .6 + L["cnt"], L["rowAt"][-1] + L["rin"]), 3)
    else:
        stag = min(hi, max(lo, budget / (n - 1))) if n > 1 else 0
        L["rowAt"] = [round(b0 + i * stag, 3) for i in range(n)]
        L["rowsEnd"] = round(L["rowAt"][-1] + L["rin"] * .6 + L["cnt"], 3)
    L["b0"] = round(b0, 3); L["stag"] = round(stag, 3); L["n"] = n; L["nw"] = nw; L["type"] = ty
    L["foot"] = [round(L["rowsEnd"] + .2, 3), round(L["rowsEnd"] + .8, 3)]
    L["note"] = [round(L["rowsEnd"] + .4, 3), round(L["rowsEnd"] + .4 + noteDur, 3)] if hasNote else [0, 0]
    L["glow"] = L["rowsEnd"]
    L["ctaAt"] = []
    if spec.get("cta"):   # CTA box: appears right after the note (or the rows); its text and the email are TYPED letter by letter
        import random
        c0 = (L["note"][1] + .1) if hasNote else (L["rowsEnd"] + .1)
        rnd = random.Random(23); x = c0 + .35
        for line, dt in ((spec["cta"]["text"], .055), (spec["cta"]["email"], .05)):
            for ch in cta_chars(line):
                if ch == " ":
                    L["keys"].append((round(x, 3), "space")); x += .09; continue
                L["ctaAt"].append(round(x, 3)); L["keys"].append((round(x, 3), "key"))
                x += dt * rnd.uniform(.82, 1.18) + (.12 if ch in PUNCT else 0)
            x += .25
        L["cta"] = [round(c0, 3), round(c0 + .35, 3), round(x - .25, 3)]
        L["foot"] = [round(min(L["foot"][0], c0), 3), round(min(L["foot"][1], c0 + .6), 3)]
    else: L["cta"] = [0, 0, 0]
    L["hasSub"] = hasSub; L["hasNote"] = hasNote
    L["last"] = round(max(L["foot"][1], L["note"][1], L["cta"][2]), 3)
    L["vals"] = [r[1] for r in b.get("rows", [])] if ty in ("hbars", "vbars", "funnel") else \
                ([b["value"]] if ty in ("bignum", "dots") else [x["value"] for x in b["items"]] if ty == "split" else [0, b["value"]] if ty == "myth" else [])
    return L

def duration(spec, L=None):
    L = L or timeline(spec)
    return float(spec.get("duration") or round(L["last"] + 1.0, 2))

def cover_time(L, D):
    """Teaser cover: the big headline is complete and still; nothing below it (subtitle/chart/note/footer) is visible yet."""
    return round(min(L["cover"], D - 0.5), 2)

def typing_audio(L, D, path, sr=44100, seed=7):
    """Typewriter / keyboard sound effect synced to the text animation (no music)."""
    import numpy as np, wave
    rng = np.random.default_rng(seed); N = int(D * sr); out = np.zeros(N)
    title_chars_cache = [0] * L["nw"]
    def click(t, amp=1.0, bright=1.0):
        i = int(t * sr)
        if i >= N: return
        ln = int(.045 * sr); tt = np.arange(ln) / sr
        nz = rng.standard_normal(ln); nz = np.diff(nz, prepend=0) * bright + nz * (1 - bright) * .4
        env = np.exp(-tt / .006); body = np.sin(2 * np.pi * rng.uniform(140, 220) * tt) * np.exp(-tt / .012) * .5
        tick = np.sin(2 * np.pi * rng.uniform(2600, 3600) * tt) * np.exp(-tt / .003) * .35
        x = (nz * env * .55 + body + tick) * amp * rng.uniform(.7, 1.0)
        e = min(N, i + ln); out[i:e] += x[:e - i]
    def burst(a, b, rate, amp=1.0, bright=1.0):
        t = a
        while t < b:
            click(t, amp, bright); t += max(.025, rng.normal(1 / rate, .25 / rate))
    def bell(t):
        i = int(t * sr); ln = int(.9 * sr); tt = np.arange(ln) / sr
        x = (np.sin(2 * np.pi * 2093 * tt) + .4 * np.sin(2 * np.pi * 4186 * tt)) * np.exp(-tt / .25) * .22
        e = min(N, i + ln); out[i:e] += x[:e - i]
    # reference level: the previous mix's headline sounds (only used so the lower elements keep their old loudness)
    ref = out.copy(); out_below_start = out
    def headline_old(buf):
        nonlocal out
        keep = out; out = buf
        burst(L["kick"][0], L["kick"][1], 22, .6)
        t0 = .1
        for k in range(len(title_chars_cache)):
            a = t0 + (0 if k == 0 else .45 + (k - 1) * .4)
            if k == 0: burst(a, a + .18, 34, 1.0)
            else: burst(a, a + .22, 20, .85); click(a + .3, .5, .4)
        click(L["tEnd"] - .02, 1.2, .3); bell(L["tEnd"] + .02)
        out = keep
    if L["hasSub"]: burst(L["sub"][0], L["sub"][1] - .05, 20, .55)
    for k in range(L["n"]):
        a = L["rowAt"][k]; burst(a, a + .16, 22, .65)                    # a row arrives
        counted = (L["type"] in ("hbars", "vbars", "funnel", "split") and k < len(L["vals"])) or \
                  (L["type"] in ("bignum", "dots") and k == 0) or (L["type"] == "myth" and k == 1)
        if counted:
            v = L["vals"][k]; steps = min(14, max(4, int(abs(v)))); c0 = a + L["rin"] * .6
            for j in range(steps):                                    # ticks follow the eased count
                x = (j + 1) / steps
                f = (x / 4) ** (1 / 3) if x < .5 else 1 - ((2 - 2 * x) ** (1 / 3)) / 2   # inverse ease-in-out-cubic
                click(c0 + L["cnt"] * f * .98, .3, 1.0)
    burst(L["foot"][0], L["foot"][1], 16, .4)
    if L["hasNote"]: burst(L["note"][0], L["note"][1], 14, .6)
    ref = out.copy(); headline_old(ref)
    pk = np.max(np.abs(ref)) or 1; out = out / pk * .85                 # lower elements: same level as before
    # soft, slightly muted keyboard for the big headline: press + short release, varied per key; space bar heavier
    kb = np.zeros(N); krng = np.random.default_rng(seed + 101)
    def lp(x, a):                                                       # one-pole low-pass (muting)
        y = np.empty_like(x); s = 0.0
        for i, v in enumerate(x): s += a * (v - s); y[i] = s
        return y
    def key(t, amp, space=False):
        i = int(t * sr)
        if i >= N: return
        ln = int(.09 * sr); tt = np.arange(ln) / sr
        nz = krng.standard_normal(ln)
        hi = lp(nz, krng.uniform(.28, .38) if not space else .16)       # muted click
        press = hi * np.exp(-tt / (.0035 if not space else .006))
        f0 = krng.uniform(260, 380) if not space else krng.uniform(120, 170)
        thock = np.sin(2 * np.pi * f0 * tt) * np.exp(-tt / (.010 if not space else .022)) * (.55 if not space else .9)
        rel_d = int(krng.uniform(.045, .07) * sr)                       # key release, quieter
        rel = np.zeros(ln); r = lp(krng.standard_normal(ln - rel_d), .4) * np.exp(-tt[:ln - rel_d] / .0025) * .35
        rel[rel_d:] = r
        x = (press + thock + rel) * amp * krng.uniform(.78, 1.0)
        e = min(N, i + ln); kb[i:e] += x[:e - i]
    for (t0, kind) in L["keys"]:
        key(t0, 1.0, kind == "space")
    kpk = np.max(np.abs(kb)) or 1; kb = kb / kpk * .40                  # quieter than the old headline sounds
    out = out + kb
    tot = np.max(np.abs(out))
    if tot > .5: out = out / tot * .5                                   # overall peak <= -6 dB
    fade = int(.3 * sr); out[-fade:] *= np.linspace(1, 0, fade)
    pcm = np.int16(np.stack([out, out], 1) * 32767)
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())


def title_html(t):
    """Every typed character in its own inline span (shaping/joining is kept across inline spans of the same font);
    untyped characters are transparent, so the layout never moves while typing."""
    import re, unicodedata
    words = []
    for tok in title_tokens(t):
        parts = re.split(r"(<[^>]+>)", tok); html = []; in_em = False
        for pt in parts:
            if not pt: continue
            if pt.startswith("<"):
                if pt.startswith("<em"): in_em = True
                elif pt.startswith("</em"): in_em = False
                html.append(pt); continue
            for ch in pt:
                if html and unicodedata.combining(ch) and html[-1].endswith("</span>") and 'class="c"' in html[-1]:
                    html[-1] = html[-1][:-7] + ch + "</span>"
                else:
                    html.append(f'<span class="c"{" data-m=1" if in_em else ""}>{H.escape(ch)}</span>')
        words.append('<span class="w">' + "".join(html) + "</span>")
    return " ".join(words)

def body_html(b):
    t = b["type"]
    if t == "hbars":
        mx = max(v for _, v in b["rows"]); suf = b.get("suffix", "")
        hl = set(b.get("highlight", [0]))
        rows = []
        for i, (lab, v) in enumerate(b["rows"]):
            dec = 1 if isinstance(v, float) and v != int(v) else 0
            rows.append(f'<div class="hrow{" hl" if i in hl else ""}" data-in data-i="{i}"><div class="lab">{H.escape(lab)}</div>'
                        f'<div class="trk"><div class="fil" data-grow="{100*v/mx:.2f}" data-i="{i}"></div></div>'
                        f'<div class="val" data-count="{v}" data-dec="{dec}" data-suf="{suf}" data-i="{i}">0</div></div>')
        return "".join(rows)
    if t == "vbars":
        mx = max(v for _, v in b["rows"]); hl = set(b.get("highlight", []))
        if not hl: hl = {max(range(len(b["rows"])), key=lambda i: b["rows"][i][1])}
        cols = [f'<div class="vcol{" hl" if i in hl else ""}" data-in data-i="{i}"><div class="v" data-count="{v}" data-i="{i}">0</div>'
                f'<div class="bar" data-axis="height" data-grow="{85*v/mx:.2f}" data-i="{i}"></div><div class="l">{H.escape(l)}</div></div>'
                for i, (l, v) in enumerate(b["rows"])]
        return f'<div class="vwrap">{"".join(cols)}</div>'
    if t == "bignum":
        dec = b.get("dec", 0); k = 1
        sz = f' style="font-size:{int(b["size"])}px"' if b.get("size") else ""
        out = (f'<div class="big"{sz} data-in data-i="0" data-count="{b["value"]}" data-dec="{dec}" '
               f'data-pre="{b.get("prefix","")}" data-suf="{b.get("suffix","")}">0</div>')
        if b.get("label"): out += f'<div class="bigl" data-in data-i="{k}">{b["label"]}</div>'; k += 1
        if b.get("note"): out += f'<div class="bign" data-in data-i="{k}">{b["note"]}</div>'
        return out
    if t == "cards":
        return '<div class="cards">' + "".join(
            f'<div class="card" data-in data-i="{i}"><div class="cn">{H.escape(n)}</div><div class="cd">{d}</div></div>'
            for i, (n, d) in enumerate(b["items"])) + '</div>'
    num = lambda v: 0 if v == int(v) else 1                              # decimals to show
    if t == "funnel":
        R = b["rows"]; vs = [v for _, v in R]; n = len(R)
        if not 3 <= n <= 5 or any(y > x for x, y in zip(vs, vs[1:])): raise ValueError("funnel: 3-5 steps, never increasing")
        hl = set(b.get("highlight", [n - 1])); h = min(132, (640 - 12 * (n - 1)) // n)
        shade = ["#3A2366", "#53309A", "#6A3BBE", "#7B45DA", "#7B45DA"]; out = []
        for i, (l, v) in enumerate(R):
            w = 100 * v / vs[0]; fits = 554 * w / 100 >= len(f"{v:,}") * 27 + 6   # the number sits beside a bar too narrow for it
            val = f'<span class="fv" data-count="{v}" data-i="{i}">0</span>'
            bg = "" if i in hl else f";background:{shade[i if n < 5 or i < 4 else 3]}"
            out.append(f'<div class="fr{" hl" if i in hl else ""}" data-in data-i="{i}"><div class="t">{H.escape(l)}</div><div class="z">'
                       f'<div class="fs" style="height:{h}px{bg}" data-grow="{w:.2f}" data-i="{i}">{val if fits else ""}</div>{"" if fits else val}</div></div>')
        return f'<div class="fn">{"".join(out)}</div>'
    if t == "dots":
        v = b["value"]
        if v != int(v) or not 1 <= v <= 99: raise ValueError("dots: whole number 1-99 out of 100")
        v = int(v)
        return ('<div class="dw"><div class="dg" data-in data-i="0">' + "".join(f'<i>{f"<u data-lit={i / v:.3f}></u>" if i < v else ""}</i>' for i in range(100)) +
                f'</div><div class="dt"><div class="dn" data-in data-count="{v}" data-i="0">0</div><div class="dl" data-in data-i="1">{b["label"]}</div></div></div>')
    if t == "split":
        if len(b["items"]) != 2: raise ValueError("split: exactly two sides")
        return '<div class="sp">' + "".join(
            f'<div class="sd{" hl" if i == b.get("highlight", 0) else ""}" data-in data-i="{i}"><div class="p">{H.escape(x["name"])}</div><div>'
            f'<div class="q" data-count="{x["value"]}" data-dec="{num(x["value"])}" data-suf="{x.get("suffix", "")}" data-i="{i}">0</div>'
            f'<div class="m">{x.get("text", "")}</div></div></div>' for i, x in enumerate(b["items"])) + '</div>'
    if t == "calendar":
        import datetime as dt
        R = [(dt.date.fromisoformat(d), v) for d, v in b["rows"]]
        if any((y[0] - x[0]).days != 1 for x, y in zip(R, R[1:])): raise ValueError("calendar: days must be consecutive (use 0 for an empty day)")
        lead = (R[0][0].weekday() + 1) % 7; weeks = -(-(lead + len(R)) // 7)
        if weeks > 5: raise ValueError("calendar: max 5 weeks")
        top = max(v for _, v in R); hl = set(b.get("highlight") or [str(d) for d, v in R if v == top][:1])
        rest = [v for d, v in R if str(d) not in hl] or [0]; lo, hi = min(rest), max(rest); h = min(160, (590 - 14 * (weeks - 1)) // weeks)
        def shade(v):
            a = (v - lo) / ((hi - lo) or 1); return "rgb(%d,%d,%d)" % tuple(round(p + (q - p) * a) for p, q in ((44, 123), (26, 69), (79, 218)))
        e = f'<div class="d e" style="height:{h}px"></div>'
        out = "".join(f'<div class="wd">{x}</div>' for x in ("الأحد", "الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت")) + e * lead
        for i, (d, v) in enumerate(R):
            on = str(d) in hl
            out += (f'<div class="d{" hl" if on else ""}" data-in data-i="{i}" style="height:{h}px{"" if on else ";background:" + shade(v)}"><small>{d.day}</small>'
                    f'<b data-count="{v}" data-i="{i}"{" style=font-size:32px" if v > 999 or weeks > 4 else ""}>0</b></div>')
        return f'<div class="cl">{out}{e * (weeks * 7 - lead - len(R))}</div>'
    if t == "trend":
        R = b["rows"]; n = len(R); vs = [v for _, v in R]; suf = b.get("suffix", "")
        if not 4 <= n <= 12: raise ValueError("trend: 4-12 points")
        lo, hi = min(vs), max(vs); ih, il = vs.index(hi), vs.index(lo); dx = 800 / (n - 1)
        P = [(round(850 - i * dx, 1), round(500 - 400 * (v - lo) / ((hi - lo) or 1), 1)) for i, v in enumerate(vs)]
        ln = " ".join(f"{x},{y}" for x, y in P)
        out = ('<div class="tr"><svg viewBox="0 0 900 640" data-draw="800"><defs><linearGradient id="tg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#7B45DA" stop-opacity=".55"/>'
               f'<stop offset="1" stop-color="#7B45DA" stop-opacity="0"/></linearGradient></defs><polygon points="{ln} {P[-1][0]},580 {P[0][0]},580" fill="url(#tg)"/>'
               f'<polyline points="{ln}" fill="none" stroke="#7B45DA" stroke-width="7" stroke-linejoin="round" stroke-linecap="round"/></svg><svg viewBox="0 0 900 640">')
        for i, (x, y) in enumerate(P):
            big = hi != lo and i in (ih, il); c = "#5FD3BF" if big and i == ih else "#C9B0FF" if big else "#F2EEFF"
            below = (big and i == il) or (0 < i < n - 1 and vs[i] < vs[i - 1] and vs[i] < vs[i + 1])
            out += (f'<g data-in data-i="{i}"><circle cx="{x}" cy="{y}" r="{15 if big else 9}" fill="{c}" stroke="#0D0118" stroke-width="5"/>'
                    f'<text x="{x}" y="{y + (56 if below else -28)}" text-anchor="middle" font-family="SG" font-weight="700" font-size="{44 if big else 28}" fill="{c}">{vs[i]:,}{suf}</text>'
                    f'<text x="{x}" y="628" text-anchor="middle" font-family="SG,TS" font-weight="500" font-size="26" fill="#9A8FB5">{H.escape(str(R[i][0]))}</text></g>')
        return out + '</svg></div>'
    if t == "myth":
        v = b["value"]
        return (f'<div class="mf"><div class="my" data-in data-i="0"><div class="h">{b.get("myth_head", "الانطباع")}</div><p data-strike>{b["myth"]}</p></div>'
                f'<div class="fa" data-in data-i="1"><div class="h">{b.get("fact_head", "الواقع بالأرقام")}</div>'
                f'<div class="g" data-count="{v}" data-dec="{num(v)}" data-suf="{b.get("suffix", "")}" data-i="1">0</div><p data-in data-i="2">{b["fact"]}</p></div></div>')
    raise ValueError(t)

def page(spec, ratio, brand):
    h = 1350 if ratio == "45" else 1920
    pad = "84px 90px 70px" if ratio == "45" else "310px 150px 430px 80px"
    css = CSS.replace("B/", brand + "/").replace("HPX", f"{h}px").replace("PAD", pad).replace("H1PX", f'{int(spec["title_size"])}px' if spec.get("title_size") else ("78px" if ratio == "45" else "82px"))
    deco = '<div class="glow"></div><div class="eye"></div>' if ratio == "916" else ""
    sub = f'<p class="sub">{spec["sub"]}</p>' if spec.get("sub") else ""
    note = f'<p class="note">{spec["note"]}</p>' if spec.get("note") else ""
    c = spec.get("cta")
    if c:
        sp = lambda t: "".join(" " if ch == " " else f'<span class="k">{H.escape(ch)}</span>' for ch in cta_chars(t))
        note += f'<div class="cta"><div class="ct">{sp(c["text"])}</div><div class="cm">{sp(c["email"])}</div></div>'
    return f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><style>{css}</style></head><body>{deco}
<div class="post"><div class="top"><div class="brand"><img src="{brand}/eye.png"><span>مرقاب</span></div><div class="handle">@mrqabco</div></div>
<div class="kicker"><i></i>{spec["kicker"]}</div><h1>{title_html(spec["title"])}</h1>{sub}
<div class="body">{body_html(spec["body"])}{note}</div>
<div class="foot"><div class="src">{spec["source"]}</div><div class="tag">monitor data, turn into <b>insight</b></div></div></div>
<script>window.DUR={duration(spec)};window.TL={json.dumps(timeline(spec))};{JS}</script></body></html>"""

COVER_SEC = 0.3   # dedicated cover card shown at the very start of the reel (TikTok/Instagram grid cover)

def cover_page(spec, brand):
    """Cover card 9:16: logo bar on top, the big headline alone, large, vertically centred in the frame
    (inside the 3:4 profile-grid crop), right-aligned; mint <em> word; a short rule under it. No sub/chart/note/footer."""
    css = CSS.replace("B/", brand + "/").replace("HPX", "1920px").replace("PAD", "310px 110px 430px 110px").replace("H1PX", "120px")
    extra = """
.cv{position:absolute;left:110px;right:110px;top:0;bottom:0;display:flex;flex-direction:column;justify-content:center}
.cv h1{margin:0;font-size:120px;line-height:1.24}
.cv .rule{margin-top:46px;height:6px;width:320px;border-radius:3px;background:#5FD3BF;opacity:.85}
"""
    return f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><style>{css}{extra}</style></head><body>
<div class="glow"></div><div class="eye"></div>
<div class="post"><div class="top"><div class="brand"><img src="{brand}/eye.png"><span>مرقاب</span></div><div class="handle">@mrqabco</div></div></div>
<div class="cv"><h1 id="cvh">{spec["title"]}</h1><div class="rule"></div></div>
<script>
(function(){{const h=document.getElementById('cvh');let s=120;
 const fits=()=>{{const r=h.getBoundingClientRect();const lh=parseFloat(getComputedStyle(h).lineHeight);return r.height<=lh*4+2&&h.scrollWidth<=h.clientWidth+2;}};
 while(!fits()&&s>72){{s-=4;h.style.fontSize=s+'px';}}}})();
</script></body></html>"""

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("spec"); ap.add_argument("out"); ap.add_argument("--brand", default=BASE_URL)
    ap.add_argument("--fps", type=int, default=30); a = ap.parse_args()
    spec = json.load(open(a.spec, encoding="utf-8")); os.makedirs(a.out, exist_ok=True)
    brand = a.brand if a.brand.startswith("http") else "file://" + os.path.abspath(a.brand)
    key = spec["key"]; TL = timeline(spec); D = duration(spec, TL)
    from playwright.sync_api import sync_playwright
    tmp = tempfile.mkdtemp()
    with sync_playwright() as p:
        br = p.chromium.launch(args=["--allow-file-access-from-files"], executable_path=shutil.which("google-chrome") or None)
        res = {}
        for ratio in ("45", "916"):
            h = 1350 if ratio == "45" else 1920
            f = os.path.join(tmp, f"{ratio}.html"); open(f, "w", encoding="utf-8").write(page(spec, ratio, brand))
            pg = br.new_page(viewport={"width": 1080, "height": h}); pg.goto("file://" + f); pg.evaluate("document.fonts.ready")
            pg.wait_for_timeout(400)
            over = pg.evaluate("""()=>{const b=document.querySelector('.body');const f=document.querySelector('.foot');
               return {bodyOverflow:b.scrollHeight>b.clientHeight+2, footBottom:f.getBoundingClientRect().bottom}}""")
            res[ratio] = over
            pg.evaluate(f"render({D})")
            suffix = "" if ratio == "45" else "_916"
            pg.screenshot(path=os.path.join(a.out, f"{key}{suffix}.png"))
            if ratio == "916":
                ct = cover_time(TL, D)
                cf = os.path.join(tmp, "cover.html"); open(cf, "w", encoding="utf-8").write(cover_page(spec, brand))
                cp = br.new_page(viewport={"width": 1080, "height": 1920}); cp.goto("file://" + cf)
                cp.evaluate("document.fonts.ready"); cp.wait_for_timeout(500)
                cp.screenshot(path=os.path.join(a.out, f"{key}_cover.png")); cp.close()
                fr = os.path.join(tmp, "fr"); os.makedirs(fr)
                # the cover card fills the first COVER_SEC of the reel (grid cover on TikTok/Instagram); the animation follows
                NC = int(round(COVER_SEC * a.fps))
                for i in range(NC):
                    shutil.copy(os.path.join(a.out, f"{key}_cover.png"), os.path.join(fr, f"{i:04d}.png"))
                n = int(D * a.fps)
                for i in range(n):
                    pg.evaluate(f"render({i / a.fps})"); pg.screenshot(path=os.path.join(fr, f"{i + NC:04d}.png"))
            pg.close()
        br.close()
    out = os.path.join(a.out, f"{key}_reel.mp4")
    wav = os.path.join(tmp, "typing.wav"); typing_audio(TL, D, wav)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(a.fps), "-i", os.path.join(tmp, "fr", "%04d.png"),
                    "-i", wav, "-filter_complex", f"[1:a]adelay={int(round(1000 * COVER_SEC))}:all=1[aa]", "-map", "0:v", "-map", "[aa]",
                    "-t", str(D + COVER_SEC),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
                    "-shortest", "-movflags", "+faststart", out], check=True)
    shutil.rmtree(tmp)
    ct = COVER_SEC / 2                           # middle of the cover card at the start of the reel
    print(json.dumps({"key": key, "layout": res, "cover_ms": int(round(ct * 1000)), "duration": D, "last_motion": TL["last"],
                      "files": [f"{key}.png", f"{key}_916.png", f"{key}_reel.mp4", f"{key}_cover.png"]}, ensure_ascii=False))

if __name__ == "__main__":
    main()
