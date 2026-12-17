#!/usr/bin/env python3
"""Build the Talkdex static site: every DEF CON talk we know about, indexed by year,
track and topic, with transcripts and derived skills attached where we have them.

Inputs (all local, no network):
  data/defcon/channel-videos.json      id, dur, title for 4,977 talks
  data/defcon/transcripts/<id>.json    metadata for fetched talks
  data/defcon/transcripts/<id>.timed.txt   "[mm:ss] caption text" per line
  skills/*/*/SKILL.md                  skills, linked to talks via source ids

Output: talkdex/ (site root, served by nginx)
  index.html, app.js, style.css
  data/talks.json, data/skills.json, data/transcripts/<id>.txt
  skill/<name>.html

Usage: python3 scripts/build_talkdex.py [--out talkdex]
"""
from __future__ import annotations

import argparse
import html
import json
import os
import pathlib
import re
import shutil

import markdown

PROFILE = pathlib.Path(os.environ.get("TALKDEX_ROOT", "/opt/data/profiles/bug-bounty-hunter"))
DEFCON = PROFILE / "data" / "defcon"
SKILLS = PROFILE / "skills"

# Track names DEF CON actually uses in video titles. Older years carry the speaker in
# this slot instead, which is why a whitelist is needed rather than "field 2".
TRACKS = [
    "Main", "BugBounty", "Panel", "Keynote", "Demo Labs", "Workshops", "Skytalks",
    "Recon", "Adversary", "Aerospace", "Aviation", "ICS", "IoT", "AI", "Crypto",
    "BioHack", "BioHacking", "Policy", "PhysSec", "Maritime", "Wireless", "RF",
    "Packet Capture", "Packet Hacking", "Social Engineering", "Voting", "CSIT",
    "BiC", "CPV", "PHV", "CCV", "Silk", "GameHack", "Blockchain", "Embedded",
    "AppSec", "Cloud", "Data Duplication", "Ham Radio", "Telecom", "Payment",
    "Car Hacking", "Automotive", "Lockpick", "TamU", "Contest", "Musical Hacking",
    "Red Team", "Blue Team", "OSINT", "Privacy", "Law", "Election", "Satellite",
    "Space", "Quantum", "Surveillance", "Hardware", "Reverse Engineering", "Crypto and Privacy",
    "Project Obsidian", "Video Team", "Live Music", "Content", "Closing", "Opening",
]

# Ordered topic rules: first match wins the primary topic, every match is listed.
TOPICS: list[tuple[str, str]] = [
    ("bug-bounty", r"bug ?bount|bounty|hackerone|bugcrowd|intigriti|yeswehack"),
    ("ai", r"\bai\b|\bllm\b|prompt inject|machine learning|neural|\bagents?\b|\bmcp\b|chatgpt|deepfake|\bmodel\b|language model|openclaw|gpt|claude"),
    ("api", r"\bapis?\b|graphql|rest\b|grpc|oauth|\bjwt\b|\bsaml\b|\bsso\b|idor|bola|authori[sz]ation|access control"),
    ("web", r"\bwebs?\b|browser|javascript|\bxss\b|csrf|\bsqli\b|cookies?|\bdom\b|\bhttps?\b|frontend|websocket|samesite|\bcors\b|cache|smuggl|templat"),
    ("cloud", r"\bcloud\b|\baws\b|\bazure\b|\bgcp\b|kubernetes|\bk8s\b|serverless|\bs3\b|\biam\b|terraform|docker|containers?|lambda"),
    ("supply-chain", r"supply chain|dependenc|\bnpm\b|\bpypi\b|packages?\b|ci/cd|cicd|build system|repositor|github|\bgit\b|ecosystem"),
    ("identity", r"kerberos|active directory|authentication|password|biometric|\bmfa\b|2fa|fido|smartcard|passkey|\bldap\b|\bsso\b|\bsim\b|credential"),
    ("mobile", r"\bandroid\b|\bios\b|iphone|mobile app|\bapps?\b store|bluetooth"),
    ("network", r"\bdns\b|\btcp\b|\bip\b|\bbgp\b|routing|prox(y|ies)|\bvpn\b|\btls\b|\bssl\b|packets?|firewall|\bnat\b|ipv6|\bwifi\b|wpa|upnp|bgp|\brouter"),
    ("wireless", r"\brf\b|radio|\bsdr\b|wireless|cellular|\b4g\b|\b5g\b|\blte\b|antenna|zigbee|lorawan|rfid|\bnfc\b|\bgps\b|bluetooth|\bsim\b|baseband|modem"),
    ("hardware", r"hardware|firmware|chip|silicon|\bpcb\b|jtag|uart|glitch|side channel|\bfpga\b|\busb\b|badge|\buefi\b|bios|printer|3d print|\bics\b chip|die shot|logic analy"),
    ("iot", r"\biot\b|smart home|smart device|cameras?|thermostat|sensors?|smart ?(tv|bulb|lock)|ring doorbell|home assistant"),
    ("ics-ot", r"\bics\b|\bot\b|scada|\bplc\b|modbus|industrial|power grid|utilit(y|ies)|nuclear|substation|pipeline"),
    ("automotive", r"\bcars?\b|vehicles?|automotive|tesla|\bcan ?bus\b|\bobd\b|autopilot|ev charger|car hacking"),
    ("aviation-space", r"aviation|aircraft|airlines?|aerospace|satellites?|spacecraft|rockets?|drones?|\buavs?\b|maritime|ships?\b|vessels?|\bads-?b\b"),
    ("crypto", r"crypto|encrypt|cipher|elliptic|\brsa\b|zero knowledge|signatures?|random number|\bprngs?\b|hash(es|ing)?\b|elliptic curve|post.quantum"),
    ("blockchain", r"blockchain|bitcoin|ethereum|smart contracts?|\bdefi\b|\bnfts?\b|wallets?|web3|cryptocurrenc"),
    ("malware", r"malware|ransomware|rootkits?|botnets?|\bc2\b|command and control|implants?|backdoors?|\bworms?\b|trojans?|spyware|stealer|rat\b"),
    ("reverse-engineering", r"reverse engineer|disassembl|decompil|binary analysis|emulat|fuzz|ghidra|ida pro|debugg"),
    ("red-team", r"red team|penetration test|pentest|exploit|offensive|attack simulation|c2 framework|post.exploit|payload"),
    ("privacy-policy", r"privacy|surveillance|\bpolicy\b|\blaws?\b|legal|gdpr|regulat|censor|journalis|court|warrant|government"),
    ("osint", r"osint|open.source intel|recon|doxx|social media intel|attribution|geolocat"),
    ("social-engineering", r"social engineering|phishing|pretext|vishing|human hacking|scam"),
    ("physical", r"lockpick|\blocks?\b|physical security|badge clon|door lock|door badge|safe crack|safecrack|alarm system|key ?card|hotel"),
    ("bio", r"biohack|medical|dna\b|genom|health|implants?|prosthe|wearable|pacemaker"),
    ("election", r"election|voting machine|ballot|voting system"),
    ("quantum", r"quantum"),
    ("automotive-adjacent", r"gokart|go.kart|racing"),
    ("culture", r"\bfilms?\b|\bmusic\b|\barts?\b|\bdocumentar|\bcontest|\bcreative\b|\bpoetry\b|\bcomedy\b|\bhistory\b|\blore\b"),
    ("community", r"career|community|next generation|diversity|mental health|burnout|hiring|conference|def con history|panel"),
]

# Second pass only when nothing above matched: keeps "general" small without pretending
# a talk is about a topic its title never mentions.
FALLBACK = r"attack|exploit|\bhack|pwn|break|own\b|crack|bypass|steal|leak|vulnerab|zero.day|0day|threat"

TRACK_RX = re.compile(r"^(?:" + "|".join(re.escape(t) for t in sorted(TRACKS, key=len, reverse=True)) + r")", re.I)
YEAR_RX = re.compile(r"DEF\s*CON\s*(\d{1,2})\b", re.I)


def parse_title(title: str) -> dict:
    parts = [p.strip() for p in title.split(" - ")]
    year, track = None, ""
    if title.startswith("DCSG1") or title.startswith("DEF CON SG1"):
        # DEF CON Singapore 1: no year in the title; upload dates on the channel put it in 2026.
        year, track = 2026, "DCSG"
    if "DEF CON Safe Mode" in title:
        year = 2020  # the virtual year, titled without a number
    m = YEAR_RX.search(title)
    if m:
        n = int(m.group(1))
        if 3 <= n <= 34:
            year = n + 1992
    if not track:
        for p in parts[1:3]:
            if TRACK_RX.match(p) and len(p) < 40:
                track = TRACK_RX.match(p).group(0)
                break
    speaker = ""
    if len(parts) >= 3:
        cand = parts[-1]
        if 2 < len(cand) < 60 and not re.search(r"\b(the|and|how|why|what|your|with)\b", cand, re.I):
            speaker = cand
    head = re.sub(r"^DEF\s*CON\s*\d{1,2}\s*-+\s*", "", title, flags=re.I)
    head = re.sub(r"^(DCSG1?|DEF CON SG1)\s*-+\s*", "", head, flags=re.I).strip()
    segs = [x.strip() for x in re.split(r"\s+-\s+", head) if x.strip()]
    if segs and TRACK_RX.match(segs[0]) and len(segs[0]) < 40:
        segs = segs[1:]
    if len(segs) > 1 and speaker and segs[-1] == speaker:
        segs = segs[:-1]
    clean = re.sub(r"\s{2,}", " ", " - ".join(segs)).strip()
    return {"year": year, "track": track, "speaker": speaker, "name": clean or title}


def topics_for(title: str, track: str) -> list[str]:
    hay = f"{track} {title}".lower()
    hits = [slug for slug, rx in TOPICS if re.search(rx, hay)]
    if not hits and re.search(FALLBACK, hay):
        hits = ["offense"]
    return hits[:4]


def classify(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        meta = parse_title(r["title"])
        tp = topics_for(r["title"], meta["track"])
        out.append({
            "id": r["id"], "title": r["title"], "name": meta["name"],
            "year": meta["year"], "track": meta["track"], "speaker": meta["speaker"],
            "dur": r["dur"], "topics": tp or ["general"],
            "url": f"https://www.youtube.com/watch?v={r['id']}",
            "transcript": False, "words": 0, "skill": None,
        })
    return out


def attach_transcripts(talks: list[dict]) -> None:
    by_id = {t["id"]: t for t in talks}
    tdir = DEFCON / "transcripts"
    if not tdir.exists():
        return
    for jf in sorted(tdir.glob("*.json")):
        vid = jf.stem
        if vid not in by_id:
            continue
        try:
            m = json.loads(jf.read_text())
        except Exception:
            continue
        by_id[vid]["transcript"] = (tdir / f"{vid}.timed.txt").exists()
        by_id[vid]["words"] = m.get("words", 0)
        if m.get("title") and not by_id[vid]["speaker"]:
            by_id[vid]["title"] = m["title"]


def attach_skills(talks: list[dict]) -> list[dict]:
    """Skills declare the talks they came from via `source` frontmatter (video ids)."""
    by_id = {t["id"]: t for t in talks}
    found = []
    for md in sorted(SKILLS.glob("*/*/SKILL.md")):
        text = md.read_text(encoding="utf-8", errors="replace")
        m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
        if not m:
            continue
        front, body = m.group(1), m.group(2)
        name = re.search(r"^name:\s*(.+)$", front, re.M)
        desc = re.search(r'^description:\s*"?([^"\n]+)"?$', front, re.M)
        src = re.search(r"^source:\s*(.+)$", front, re.M)
        if not src:
            continue  # not derived from a talk, keep the site to the talk corpus
        ids = re.findall(r"[A-Za-z0-9_-]{11}", src.group(1))
        for vid in ids:
            if vid in by_id:
                by_id[vid]["skill"] = md.parent.name
        found.append({
            "slug": md.parent.name,
            "name": name.group(1).strip() if name else md.parent.name,
            "description": desc.group(1).strip() if desc else "",
            "category": md.parent.parent.name,
            "talks": [i for i in ids if i in by_id],
            "words": len(body.split()),
            "html": markdown.markdown(body, extensions=["tables", "fenced_code", "sane_lists"]),
        })
    return found


CSS = """
:root{--bg:#08090a;--panel:#0f1113;--line:#22262b;--fg:#e8e6e1;--dim:#8b949e;
--hazard:#ffc400;--red:#ff3b30;--green:#39ff88;--mono:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.5 var(--mono)}
a{color:var(--hazard);text-decoration:none}a:hover{text-decoration:underline}
header{border-bottom:1px solid var(--line);padding:18px 22px 0;position:sticky;top:0;background:rgba(8,9,10,.96);backdrop-filter:blur(6px);z-index:20}
.brand{display:flex;align-items:baseline;gap:14px;flex-wrap:wrap}
h1{font-size:30px;letter-spacing:.34em;margin:0;font-weight:800;text-transform:uppercase}
h1 span{color:var(--hazard)}
.tag{color:var(--dim);font-size:11px;letter-spacing:.18em;text-transform:uppercase}
.stripe{height:5px;margin:14px -22px 0;background:repeating-linear-gradient(135deg,var(--hazard) 0 12px,#0b0b0b 12px 24px)}
.bar{display:flex;gap:10px;padding:12px 0;align-items:center;flex-wrap:wrap}
input[type=search]{background:#0b0d0f;border:1px solid var(--line);color:var(--fg);font:13px var(--mono);padding:9px 12px;min-width:280px;flex:1;max-width:460px}
input[type=search]:focus{outline:1px solid var(--hazard);border-color:var(--hazard)}
.count{color:var(--dim);font-size:12px}
.tog{display:inline-flex;align-items:center;gap:6px;color:var(--fg);font-size:12px;cursor:pointer;white-space:nowrap}
.tog input{accent-color:var(--hazard)}
.wrap{display:grid;grid-template-columns:250px 1fr;gap:0;min-height:calc(100vh - 130px)}
aside{border-right:1px solid var(--line);padding:16px;position:sticky;top:130px;align-self:start;max-height:calc(100vh - 130px);overflow:auto}
aside h3{font-size:10px;letter-spacing:.2em;text-transform:uppercase;color:var(--dim);margin:18px 0 8px}
aside h3:first-child{margin-top:0}
.chip{display:flex;justify-content:space-between;gap:8px;padding:4px 7px;cursor:pointer;color:var(--dim);font-size:12px;border-left:2px solid transparent}
.chip:hover{background:#12151a;color:var(--fg)}
.chip.on{border-left-color:var(--hazard);color:var(--hazard);background:#14110a}
.chip b{font-weight:400;opacity:.55}
main{padding:14px 22px 60px;min-width:0}
table.list{width:100%;border-collapse:collapse}
table.list th{text-align:left;font-size:10px;letter-spacing:.16em;text-transform:uppercase;color:var(--dim);border-bottom:1px solid var(--line);padding:6px 8px;position:sticky;top:129px;background:var(--bg)}
table.list td{border-bottom:1px solid #16191d;padding:7px 8px;vertical-align:top}
tr.row:hover{background:#0d1013;cursor:pointer}
.yr{color:var(--hazard);white-space:nowrap}
.tt{color:var(--fg)}
.tt em{color:var(--dim);font-style:normal;font-size:12px}
.badge{display:inline-block;border:1px solid var(--line);color:var(--dim);font-size:10px;padding:1px 5px;margin-right:4px;text-transform:uppercase;letter-spacing:.06em}
.badge.t{border-color:#1d5c3a;color:var(--green)}
.badge.s{border-color:#5c4a12;color:var(--hazard)}
.dur{color:var(--dim);white-space:nowrap;text-align:right}
.drawer{position:fixed;inset:0 0 0 auto;width:min(760px,100%);background:#0b0d0f;border-left:1px solid var(--line);padding:22px;overflow:auto;transform:translateX(102%);transition:transform .18s ease;z-index:40;box-shadow:-30px 0 60px #000}
.drawer.open{transform:none}
.drawer h2{margin:6px 0 4px;font-size:19px;line-height:1.3;letter-spacing:.01em}
.drawer .meta{color:var(--dim);font-size:12px;margin-bottom:14px}
.btn{display:inline-block;border:1px solid var(--line);padding:7px 11px;color:var(--fg);font-size:12px;margin:0 8px 8px 0;cursor:pointer;background:#111417}
.btn:hover{border-color:var(--hazard);color:var(--hazard);text-decoration:none}
.x{position:absolute;top:14px;right:18px;color:var(--dim);cursor:pointer;font-size:20px}
pre.tx{white-space:pre-wrap;font-size:12.5px;line-height:1.75;color:#cfd3d8}
pre.tx a{color:#5a6470}
pre.tx a:hover{color:var(--hazard)}
.big{font-size:12px;color:var(--dim);padding:40px 0}
.skill{padding:26px;max-width:900px}
.skill h1,.skill h2,.skill h3{letter-spacing:.02em}
.skill h2{border-top:1px solid var(--line);padding-top:18px;margin-top:28px;font-size:16px;color:var(--hazard)}
.skill h3{font-size:13px;color:var(--fg)}
.skill table{border-collapse:collapse;margin:12px 0;font-size:12.5px}
.skill td,.skill th{border:1px solid var(--line);padding:6px 9px;vertical-align:top;text-align:left}
.skill th{background:#111417;color:var(--dim);font-size:10px;letter-spacing:.12em;text-transform:uppercase}
.skill code{background:#14181c;padding:1px 4px;font-size:12px}
.skill pre{background:#111417;border:1px solid var(--line);padding:12px;overflow:auto;font-size:12px}
.skill blockquote{border-left:2px solid var(--hazard);margin:12px 0;padding:2px 14px;color:var(--dim)}
footer{border-top:1px solid var(--line);color:#5a6470;font-size:11px;padding:14px 22px;display:flex;gap:18px;flex-wrap:wrap}
@media(max-width:860px){.wrap{grid-template-columns:1fr}aside{position:static;max-height:240px;overflow:auto;border-right:0;border-bottom:1px solid var(--line);columns:2;column-gap:14px}table.list th{position:static}.dur{display:none}}
"""

APP_JS = """
const S = {q:'', year:'', track:'', topic:'', shown:300, onlyT:false};
let DATA = null;
const $ = s => document.querySelector(s);
const esc = s => String(s==null?'':s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const mmss = n => { const m=Math.floor(n/60), s=n%60; return `${String(m).padStart(2,'0')}:${String(s).padStart(2,'0')}`; };
const norm = s => (s||'').toLowerCase().replace(/[^a-z0-9]/g,'');

function counts(key){
  const m = new Map();
  for (const t of DATA.talks) {
    const v = key === 'topic' ? t.topics : [t[key]];
    for (const x of v) if (x) m.set(x, (m.get(x)||0)+1);
  }
  return [...m.entries()].sort((a,b) => key==='year' ? b[0]-a[0] : b[1]-a[1] || String(a[0]).localeCompare(b[0]));
}
function rail(){
  const mk = (key, label) => {
    const rows = counts(key).map(([k,n]) =>
      `<div class="chip${S[key]===k?' on':''}" data-k="${key}" data-v="${esc(k)}"><span>${esc(k)}</span><b>${n}</b></div>`).join('');
    return `<h3>${label}</h3>${rows}`;
  };
  $('#rail').innerHTML = mk('year','Year') + mk('track','Track') + mk('topic','Topic');
  $('#rail').querySelectorAll('.chip').forEach(c => c.onclick = () => {
    const k = c.dataset.k, v = c.dataset.v;
    S[k] = (S[k] === v) ? '' : v; S.shown = 300; render(); rail();
  });
}
function match(t){
  if (S.onlyT && !t.transcript) return false;
  if (S.year && String(t.year) !== S.year) return false;
  if (S.track && t.track !== S.track) return false;
  if (S.topic && !t.topics.includes(S.topic)) return false;
  if (S.q) {
    const h = (t.title+' '+t.track+' '+t.topics.join(' ')+' '+(t.speaker||'')).toLowerCase();
    if (!S.q.toLowerCase().split(/\\s+/).every(w => h.includes(w))) return false;
  }
  return true;
}
function render(){
  const rows = DATA.talks.filter(match);
  const shown = rows.slice(0, S.shown);
  const total = DATA.talks.length;
  $('#count').textContent = S.onlyT
    ? `${rows.length.toLocaleString()} transcribed talks${S.year||S.track||S.topic||S.q?' matching':''} of ${total.toLocaleString()}`
    : `${rows.length.toLocaleString()} talks` + (rows.length>S.shown ? ` (showing ${S.shown})` : '');
  const tr = shown.map(t => `<tr class="row" data-id="${t.id}">
    <td class="yr">${t.year||'?'}</td>
    <td class="tt">${t.transcript?'<span class="badge t">txt</span>':''}${t.skill?'<span class="badge s">skill</span>':''}${esc(t.name)} ${t.speaker?`<em>${esc(t.speaker)}</em>`:''}</td>
    <td>${t.track?`<span class="badge">${esc(t.track)}</span>`:''}${t.topics.filter(x=>norm(x)!==norm(t.track)).slice(0,2).map(x=>`<span class="badge">${esc(x)}</span>`).join('')}</td>
    <td class="dur">${mmss(t.dur)}</td></tr>`).join('');
  $('#rows').innerHTML = tr || '<tr><td colspan="4" class="big">nothing matches</td></tr>';
  $('#more').style.display = rows.length > S.shown ? 'inline-block' : 'none';
  $('#rows').querySelectorAll('tr').forEach(r => r.onclick = () => open(r.dataset.id));
}
async function open(id){
  const t = DATA.talks.find(x => x.id === id); if (!t) return;
  const d = $('#drawer');
  d.innerHTML = `<span class="x" onclick="closeD()">x</span><div class="meta">${t.year||'?'} &middot; ${esc(t.track||'no track')} &middot; ${mmss(t.dur)} &middot; ${esc(t.topics.join(', '))}</div>
    <h2>${esc(t.name)}</h2><div class="meta">${esc(t.speaker||'')}</div>
    <a class="btn" href="${t.url}" target="_blank" rel="noopener">open on youtube</a>
    ${t.skill?`<a class="btn" href="skill/${esc(t.skill)}.html">derived skill</a>`:''}
    <div id="tx" class="meta">${t.transcript?'loading transcript...':'no transcript published for this talk.'}</div>`;
  d.classList.add('open');
  if (t.transcript) {
    const r = await fetch(`data/transcripts/${t.id}.txt`);
    const txt = await r.text();
    $('#tx').outerHTML = `<pre class="tx">${txt.split('\\n').map(l => {
      const m = l.match(/^\\[(\\d\\d):(\\d\\d)\\]\\s*(.*)$/);
      if (!m) return esc(l);
      const sec = +m[1]*60 + +m[2];
      return `<a href="${t.url}&t=${sec}s" target="_blank" rel="noopener">[${m[1]}:${m[2]}]</a> ${esc(m[3])}`;
    }).join('\\n')}</pre>`;
  }
}
function closeD(){ $('#drawer').classList.remove('open'); }
document.addEventListener('keydown', e => { if (e.key === 'Escape') closeD(); });
async function boot(){
  DATA = await (await fetch('data/talks.json')).json();
  const s = DATA.stats;
  $('#stats').textContent = `${s.talks.toLocaleString()} talks / ${s.hours.toLocaleString()}h / ${s.transcripts} transcribed / ${s.skills} skills`;
  if (DATA.stats.transcripts > 0) {
    // private build: default to the talks we have actually read
    S.onlyT = true;
    $('#togWrap').style.display = '';
    $('#onlyt').checked = true;
    $('#onlyt').onchange = e => { S.onlyT = e.target.checked; S.shown = 300; render(); };
  }
  rail(); render();
  $('#q').oninput = e => { S.q = e.target.value; S.shown = 300; render(); };
  $('#more').onclick = () => { S.shown += 500; render(); };
  const h = location.hash.replace('#',''); if (h) open(h);
}
boot();
"""

INDEX = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Talkdex</title><link rel="stylesheet" href="style.css"></head>
<body>
<header>
  <div class="brand"><h1>Talk<span>dex</span></h1>
    <div class="tag">def con talk archive, indexed, transcribed, turned into hunting skills</div>
    <div class="tag" id="stats" style="margin-left:auto"></div></div>
  <div class="bar">
    <input id="q" type="search" placeholder="search 4977 talks: graphql, cache poisoning, satellite, kerberos..." autocomplete="off">
    <label class="tog" id="togWrap" style="display:none"><input type="checkbox" id="onlyt"> transcribed only</label>
    <span class="count" id="count"></span>
    <button class="btn" id="more" style="display:none">load more</button>
    <a class="btn" href="skills.html">skills</a>
  </div>
  <div class="stripe"></div>
</header>
<div class="wrap"><aside id="rail"></aside><main>
  <table class="list"><thead><tr><th>year</th><th>talk</th><th>track / topic</th><th class="dur">length</th></tr></thead>
  <tbody id="rows"></tbody></table>
</main></div>
<footer><span>internal build, not public</span><span>no video is hosted here; every row links to the official upload</span>
<span>transcripts are youtube auto captions and can mishear names</span>
<span>__MCPFOOTER__</span></footer>
<div class="drawer" id="drawer"></div>
<script src="app.js"></script></body></html>
"""

SKILLS_HTML = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Talkdex skills</title><link rel="stylesheet" href="../style.css"></head><body>
<header><div class="brand"><h1>Talk<span>dex</span></h1><div class="tag">skills derived from talks</div>
<div class="tag" style="margin-left:auto"><a href="../index.html">back to talks</a></div></div><div class="stripe"></div></header>
<div class="skill">{body}</div></body></html>"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(PROFILE / "talkdex"))
    a = ap.parse_args()
    out = pathlib.Path(a.out)

    raw = json.loads((DEFCON / "channel-videos.json").read_text())
    talks = classify(raw)
    attach_transcripts(talks)
    skills = attach_skills(talks)

    tdir = out / "data" / "transcripts"
    if tdir.exists():
        shutil.rmtree(tdir)
    tdir.mkdir(parents=True)
    copied = 0
    for t in talks:
        if not t["transcript"]:
            continue
        src = DEFCON / "transcripts" / f"{t['id']}.timed.txt"
        if src.exists():
            shutil.copy2(src, tdir / f"{t['id']}.txt")
            copied += 1

    stats = {
        "talks": len(talks),
        "hours": round(sum(t["dur"] for t in talks) / 3600),
        "transcripts": copied,
        "skills": len(skills),
    }
    (out / "data").mkdir(parents=True, exist_ok=True)
    (out / "data" / "talks.json").write_text(json.dumps({"stats": stats, "talks": talks}))
    (out / "data" / "skills.json").write_text(json.dumps(skills))
    mcp_line = ('MCP: <a href="http://10.21.0.1:8040/mcp">talkdex-mcp</a> serves search / get_skill / '
                'checks, read-only' if stats["transcripts"] else
                'MCP server runs beside the private instance')
    (out / "index.html").write_text(INDEX.replace("__MCPFOOTER__", mcp_line))
    (out / "app.js").write_text(APP_JS)
    (out / "style.css").write_text(CSS)

    # skills index + one page per skill
    sk = out / "skill"
    sk.mkdir(exist_ok=True)
    cards = []
    for s in skills:
        (sk / f"{s['slug']}.html").write_text(SKILLS_HTML.format(body=s["html"]))
        cards.append(f"<h2><a href='skill/{s['slug']}.html'>{html.escape(s['name'])}</a></h2>"
                     f"<p>{html.escape(s['description'])}</p>"
                     f"<p class='meta'>{s['words']} words &middot; {len(s['talks'])} source talks &middot; {s['category']}</p>")
    body = ("<h1>Skills</h1>"
            "<p class='meta'>Same content is served to agents over MCP at "
            "http://10.21.0.1:8040/mcp: search(tech, klass), get_skill(name), checks(tech). "
            "Read-only by design, nothing there executes a scan.</p>"
            + ("".join(cards) if cards else "<p>none yet</p>"))
    (out / "skills.html").write_text(SKILLS_HTML.format(body=body))

    print(json.dumps({"out": str(out), "stats": stats, "skills": [s["slug"] for s in skills]}))


if __name__ == "__main__":
    main()
