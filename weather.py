"""
Atmos - Live Weather & Air Quality Dashboard (single file)
Run:  python weather_app.py     (missing packages are installed automatically)
"""
import subprocess
import sys


def ensure(module, package):
    try:
        __import__(module)
    except ImportError:
        print(f"Installing {package} (first run only)...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", package])


ensure("flask", "Flask")
ensure("requests", "requests")

import os
import threading
import webbrowser
from datetime import datetime, timezone

import requests
from flask import Flask, Response, jsonify, request

app = Flask(__name__)

PAGE = r"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Atmos · 7-day weather &amp; air quality</title>
<style>
:root{--bg:#10141c;--side:#0b0e14;--card:#1b212c;--line:#2b3342;--text:#e6ecf4;--mute:#8d9bb0;--link:#4aa3ff;--ok:#5cd6c0}
[data-theme=light]{--bg:#eef2f7;--side:#fff;--card:#fff;--line:#d5dde8;--text:#16212e;--mute:#5b6b7e;--link:#0a64c8;--ok:#0b8f7c}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:14px/1.5 "Segoe UI",system-ui,Roboto,sans-serif}
#fx{position:fixed;inset:0;overflow:hidden;pointer-events:none;opacity:.5}
.drop,.flake{position:absolute;top:-20px;animation:fall linear infinite}
.drop{width:2px;height:16px;background:linear-gradient(transparent,#7fb4e8)}
.flake{width:5px;height:5px;border-radius:50%;background:#fff}
@keyframes fall{to{transform:translateY(110vh)}}
#side{position:fixed;left:0;top:0;bottom:0;width:200px;background:var(--side);border-right:1px solid var(--line);padding:18px 12px;display:flex;flex-direction:column;gap:4px;z-index:5}
.brand{font-size:1.4rem;font-weight:700;padding:0 8px 14px}
#side a,#side button{display:block;width:100%;text-align:left;padding:9px 10px;border-radius:8px;color:var(--text);text-decoration:none;background:none;border:0;font:inherit;cursor:pointer}
#side a:hover,#side button:hover{background:var(--card)}
.sp{flex:1}
.page{margin-left:200px;padding:16px 20px 40px;position:relative;max-width:1300px}
.search{display:flex;gap:8px;max-width:620px}
input{flex:1;min-width:0;padding:11px 14px;border-radius:10px;border:1px solid var(--line);background:var(--card);color:var(--text);font-size:1rem}
.btn{padding:0 16px;border-radius:10px;border:1px solid var(--line);background:var(--card);color:var(--text);cursor:pointer;font-size:1rem}
#go{background:var(--link);color:#fff;border-color:transparent}
:focus-visible{outline:2px solid var(--link);outline-offset:2px}
#status{margin:12px 0;min-height:22px;color:var(--mute)}
#status.err{color:#fff;background:#c0392b;padding:10px 14px;border-radius:10px}
h1{font-size:1.6rem;margin:6px 0 12px}h2{font-size:1.15rem;margin:26px 0 10px}h4{margin:0 0 8px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px;margin-bottom:12px}
.muted{color:var(--mute)}
.cols{display:grid;grid-template-columns:minmax(0,1fr) 340px;gap:16px}
.hero{display:flex;justify-content:space-between;align-items:center;gap:10px}
.temp{font-size:4.5rem;font-weight:300;line-height:1}.temp small{font-size:1.4rem;color:var(--mute)}
.big{font-size:5rem;animation:float 5s ease-in-out infinite}
@keyframes float{50%{transform:translateY(-8px)}}
.tabs{display:grid;grid-template-columns:repeat(7,minmax(86px,1fr));gap:8px;overflow-x:auto;margin-bottom:12px}
.tab{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:8px 6px;text-align:center;cursor:pointer;color:var(--text);font:inherit;transition:border-color .2s,transform .2s}
.tab:hover{transform:translateY(-2px)}.tab.on{border-color:var(--link);box-shadow:0 0 0 1px var(--link)}
.tab .i{font-size:1.7rem}.tab b{display:block}.tab small{color:var(--mute);display:block}
.bar{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px}
.sw button{padding:4px 12px;border:1px solid var(--line);background:none;color:var(--text);cursor:pointer}
.sw button:first-child{border-radius:8px 0 0 8px}.sw button:last-child{border-radius:0 8px 8px 0}.sw .on{background:var(--link);color:#fff;border-color:var(--link)}
.scroll{overflow-x:auto}table{border-collapse:separate;border-spacing:3px;width:100%;min-width:560px;text-align:center}
th{font-weight:500;color:var(--mute);text-align:left;white-space:nowrap;padding-right:8px;font-size:.8rem}
td{padding:4px 2px;border-radius:6px}td.t{color:#111;font-weight:700}td.ic{font-size:1.8rem}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:10px}
.tile{background:var(--bg);border:1px solid var(--line);border-radius:10px;padding:10px}
.tile .l{color:var(--mute);font-size:.8rem}.tile .v{font-size:1.2rem;font-weight:600}.tile .s{font-size:.75rem;color:var(--mute)}
.aqi{display:inline-block;min-width:96px;text-align:center;padding:10px;border-radius:12px;color:#111;font-weight:700}.aqi b{display:block;font-size:2.2rem;line-height:1}
.pl{display:grid;grid-template-columns:1fr auto;gap:4px 10px;margin-top:12px}.pl span:nth-child(even){text-align:right;font-weight:600}
.sun{display:flex;gap:22px;flex-wrap:wrap}
.cv{position:relative;height:210px}
.foot{text-align:center;margin-top:24px;color:var(--mute)}
@media(max-width:1000px){.cols{grid-template-columns:1fr}}
@media(max-width:800px){#side{position:static;width:auto;flex-direction:row;overflow-x:auto;padding:8px}.brand{padding:6px 10px}#side a,#side button{width:auto;white-space:nowrap}.sp{display:none}.page{margin:0;padding:12px}.tabs{grid-template-columns:repeat(7,90px)}}
#map{height:360px;position:relative;z-index:0}.mapcard{padding:0;overflow:hidden}.maphint{padding:8px 14px;color:var(--mute);font-size:.85rem}
.pin{background:var(--card);color:var(--text);border:2px solid var(--link);border-radius:18px;padding:3px 10px;font-weight:700;white-space:nowrap;text-align:center;box-shadow:0 2px 8px #0006}
.ins{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0}.ins:empty{margin:0}
.chip{padding:6px 12px;border-radius:20px;border:1px solid var(--line);background:var(--card);color:var(--text);font:inherit;font-size:.85rem}
button.chip{cursor:pointer}.chip.warn{border-color:#fb923c}.chip.bad{border-color:#ef4444}.chip.ok{border-color:#4ade80}
.scale{position:relative;height:8px;border-radius:4px;margin:16px 0 6px;background:linear-gradient(90deg,#4ade80 0,#facc15 17%,#fb923c 34%,#ef4444 50%,#a855f7 67%,#9f1239 100%)}
.scale i{position:absolute;top:-4px;width:4px;height:16px;background:var(--text);border-radius:2px;transform:translateX(-2px)}
.dl{flex-basis:100%;height:6px;border-radius:3px;background:var(--line);overflow:hidden}.dl i{display:block;height:100%;background:linear-gradient(90deg,#ffb454,#ff7a59)}
.glance{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px;margin-bottom:12px}
.gl{margin:0}.gl .muted{font-size:.82rem}.gv{font-size:1.9rem;font-weight:600;line-height:1.2}.gv small{font-size:.9rem;font-weight:500;color:var(--mute)}.gl svg{margin-top:8px;display:block}
.ax{display:flex;justify-content:space-between;font-size:.7rem;color:var(--mute)}
.dgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px;margin-bottom:12px}.dgrid .card{margin:0}
#ov td,#ov th{padding:6px 4px;white-space:nowrap}#ov tr.on th{color:var(--link)!important}#ov tr[data-i]:hover td{filter:brightness(1.15)}
.up{color:#ff8a3d}.dn{color:#4aa3ff}td.t .up{color:#a33300}td.t .dn{color:#08357a}
.tl{margin:10px 0 0;padding-left:18px;color:var(--mute)}.tl li{margin:3px 0}.tl b{color:var(--text)}
#trend th,#trend td{padding:6px 8px;text-align:left;white-space:nowrap}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style>
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">
<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>
</head>
<body>
<div id="fx" aria-hidden="true"></div>
<nav id="side">
  <div class="brand">Atmos</div>
  <a href="#top">7-day weather</a><a href="#now">Right now</a><a href="#meteo">Meteogram</a><a href="#air">Air quality</a>
  <div class="sp"></div>
  <button id="ref">⟳ Refresh</button><button id="loc">◎ My location</button><button id="theme">☾ Theme</button>
</nav>
<div class="page" id="top">
  <div class="search">
    <input id="q" type="search" placeholder="Search a city, e.g. Bengaluru" aria-label="City name" autocomplete="off">
    <button class="btn" id="go">Search</button>
  </div>
  <div id="recent" class="ins"></div>
  <div id="status" role="status"></div>
  <main id="view" hidden>
    <h1 id="title"></h1>
    <div class="cols"><div>
      <div class="card hero" id="hero"></div>
      <div id="ins" class="ins"></div>
      <h2 style="margin-top:6px">Today at a glance <small class="muted" style="font-weight:400">· dashed line = now</small></h2>
      <div class="glance" id="glance"></div>
      <div class="card mapcard"><div id="map"></div><div class="maphint">Search a place above, or click anywhere on the map to see its full weather and air quality.</div></div>
      <div class="tabs" id="tabs"></div>
      <div class="card"><div class="bar"><h4 id="dlabel" style="margin:0"></h4><div class="sw" id="sw"><button data-s="3">3h</button><button data-s="1">1h</button></div></div><div class="scroll"><table id="tbl"></table></div></div>
      <div class="card"><h4>7-day overview <span class="muted" style="font-weight:400">· click a day</span></h4><div class="scroll"><table id="ov"></table></div></div>
      <div class="card"><h4>How conditions rise and fall · <span id="ttl" class="muted" style="font-weight:400"></span></h4><div class="scroll"><table id="trend"></table></div><ul class="tl" id="tl"></ul></div>
      <h2 id="dtitle" style="margin-top:0"></h2>
      <div class="dgrid">
        <div class="card"><h4>Precipitation (mm) &amp; probability (%)</h4><div class="cv"><canvas id="d1"></canvas></div></div>
        <div class="card"><h4>Wind &amp; gusts (km/h)</h4><div class="cv"><canvas id="d2"></canvas></div></div>
        <div class="card"><h4>Humidity (%)</h4><div class="cv"><canvas id="d3"></canvas></div></div>
        <div class="card"><h4>Air quality (US AQI)</h4><div class="cv"><canvas id="d4"></canvas></div><p id="d4n" class="muted" style="margin:6px 0 0"></p></div>
      </div>
      <div class="card" style="margin-top:12px"><h4>Weather report</h4><p id="report"></p><div class="sun" id="sun"></div></div>
      <h2 id="meteo">Meteogram · next 5 days</h2>
      <div class="card"><h4>Temperature (°C)</h4><div class="cv"><canvas id="c1"></canvas></div></div>
      <div class="card"><h4>Precipitation (mm) &amp; rain probability (%)</h4><div class="cv"><canvas id="c2"></canvas></div></div>
      <div class="card"><h4>Wind &amp; gusts (km/h)</h4><div class="cv"><canvas id="c3"></canvas></div></div>
      <div class="card"><h4>Pressure (hPa)</h4><div class="cv"><canvas id="c4"></canvas></div></div>
    </div><div>
      <h2 id="air" style="margin-top:0">Air quality</h2><div class="card" id="aq"></div>
      <h2 id="now">Right now</h2><div class="card"><div class="grid" id="grid"></div></div>
    </div></div>
    <p class="foot" id="updated"></p>
  </main>
</div>
<script>
const $=s=>document.querySelector(s),NA="Not available";
let DATA=null,DAY=0,STEP=3,charts=[],MAP=null,PIN=null,KEEP=false;
const esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const tzLabel=()=>{const o=DATA.utc_offset,a=DATA.tz_abbr||"";if(o==null)return DATA.timezone;const m=Math.abs(o)/60,
  off=`UTC${o<0?"-":"+"}${Math.floor(m/60)}${m%60?":"+String(m%60).padStart(2,"0"):""}`;return /^[A-Z]{2,5}$/.test(a)?`${a} (${off})`:off};
function daylight(d){const sr=new Date(d.sunrise),ss=new Date(d.sunset);if(isNaN(sr)||isNaN(ss))return"";
  const len=(ss-sr)/6e4,p=DAY===0?Math.max(0,Math.min(1,(new Date(DATA.current.time)-sr)/(ss-sr))):null;
  return `<span>Daylight <b>${Math.floor(len/60)}h ${String(Math.round(len%60)).padStart(2,"0")}m</b></span>`+(p==null?"":`<div class="dl" title="Daylight elapsed"><i style="width:${p*100}%"></i></div>`)}
function spark(vals,now,color,bars){
  const v=vals.map(x=>x??0),mx=Math.max(...v,1e-9),mn=bars?0:Math.min(...v),sp=(mx-mn)||1,W=200,H=44,n=v.length,x=i=>i*W/(n-1||1),y=a=>H-3-(a-mn)/sp*(H-8);
  const g=bars?v.map((a,i)=>`<rect x="${i*W/n+1}" y="${y(a)}" width="${W/n-2}" height="${H-3-y(a)}" fill="${color}" rx="1"/>`).join(""):
    `<polyline fill="none" stroke="${color}" stroke-width="2" points="${v.map((a,i)=>x(i)+","+y(a)).join(" ")}"/>`;
  const nx=bars?(now+.5)*W/n:x(now);
  return `<svg viewBox="0 0 ${W} ${H}" width="100%" height="${H}" preserveAspectRatio="none">${g}<line x1="${nx}" x2="${nx}" y1="0" y2="${H}" stroke="currentColor" stroke-dasharray="2 2" opacity=".6"/></svg><div class="ax"><span>00h</span><span>12h</span><span>23h</span></div>`}
function renderGlance(){
  const c=DATA.current,day=c.time.slice(0,10),T=DATA.hourly.filter(h=>h.time.startsWith(day)),now=Math.min(+c.time.slice(11,13),T.length-1),a=DATA.air;
  const col=k=>T.map(h=>h[k]),nn=k=>col(k).filter(x=>x!=null),mx=k=>{const x=nn(k);return x.length?Math.max(...x):null},mn=k=>{const x=nn(k);return x.length?Math.min(...x):null};
  const at=(k,v)=>v==null?NA:hm(T.find(h=>h[k]===v)?.time),gust=mx("gust"),rm=mx("rain");
  const P=(t,big,sub,sv)=>`<div class="card gl"><div class="muted">${t}</div><div class="gv">${big}</div><div class="muted">${sub}</div>${sv}</div>`;
  let aq=P("🌿 Air quality",NA,"Not available for this location","");
  if(a){const L=AQL.find(l=>a.us_aqi<=l[0]),hv=(a.hourly||[]).map(h=>h.aqi),ok=hv.filter(x=>x!=null);
    aq=P("🌿 Air quality",`<span style="color:${L[2]}">${Math.round(a.us_aqi)}</span> <small>${L[1]}</small>`,
      ok.length?`Today ${Math.round(Math.min(...ok))} – ${Math.round(Math.max(...ok))} US AQI · PM2.5 ${fmt(a.pm2_5," µg/m³",1)}`:`PM2.5 ${fmt(a.pm2_5," µg/m³",1)}`,hv.length>1?spark(hv,now,L[2]):"")}
  $("#glance").innerHTML=[
    P("💧 Precipitation",fmt(c.rain_today," mm",1),`Today total · now ${fmt(c.precipitation," mm",1)} · max chance ${fmt(mx("pop"),"%")}${rm>0?` · heaviest at ${at("rain",rm)}`:""}`,spark(col("rain"),now,"#4aa3ff",true)),
    P("💨 Wind",fmt(c.wind_speed_10m," km/h"),`From ${compass(c.wind_direction_10m)} · gusts up to ${fmt(gust," km/h")} at ${at("gust",gust)}`,spark(col("wind"),now,"#5aa9ff")),
    P("💦 Humidity",fmt(c.relative_humidity_2m,"%"),`Today ${fmt(mn("hum"),"%")} – ${fmt(mx("hum"),"%")}`,spark(col("hum"),now,"#5cd6c0")),aq].join("")}
function renderIns(){
  const c=DATA.current,a=DATA.air,H=DATA.hourly.slice(DATA.now_index,DATA.now_index+24),mx=k=>Math.max(...H.map(h=>h[k]??-Infinity)),o=[],f=c.apparent_temperature;
  if(f>=40)o.push(["🥵",`Extreme heat: feels like ${Math.round(f)}°C. Avoid outdoor exertion.`,"bad"]);
  else if(f>=35)o.push(["🌡️",`Hot: feels like ${Math.round(f)}°C. Stay hydrated.`,"warn"]);
  else if(f<=0)o.push(["🥶",`Freezing: feels like ${Math.round(f)}°C. Dress warmly.`,"warn"]);
  if(mx("pop")>=60)o.push(["☔",`Rain likely in the next 24 h (up to ${mx("pop")}%). Carry an umbrella.`,"warn"]);
  if(mx("gust")>=50)o.push(["💨",`Strong gusts up to ${Math.round(mx("gust"))} km/h in the next 24 h.`,"warn"]);
  if((c.uv_max??0)>=8)o.push(["🕶️",`UV index peaks at ${fmt(c.uv_max,"",1)} today. Use sun protection.`,"warn"]);
  if(c.visibility_m!=null&&c.visibility_m<2000)o.push(["🌫️",`Low visibility (${(c.visibility_m/1000).toFixed(1)} km). Take care when travelling.`,"warn"]);
  if(a&&a.us_aqi>100)o.push(["😷",`Air quality is ${AQL.find(l=>a.us_aqi<=l[0])[1].toLowerCase()} (AQI ${Math.round(a.us_aqi)}).`,a.us_aqi>150?"bad":"warn"]);
  if(!o.length)o.push(["✅","No weather concerns in the next 24 hours.","ok"]);
  $("#ins").innerHTML=o.map(x=>`<span class="chip ${x[2]}">${x[0]} ${esc(x[1])}</span>`).join("");
}
const aqc=v=>v==null?"transparent":AQL.find(l=>v<=l[0])[2];
const dayAq=date=>(DATA.air_hourly||[]).filter(x=>x.time.startsWith(date)&&x.aqi!=null).map(x=>x.aqi);
function renderOv(){
  const avg=a=>a.length?a.reduce((x,y)=>x+y,0)/a.length:null;
  $("#ov").innerHTML="<tr><th>Day</th><th></th><th>Precipitation</th><th>Max wind</th><th>Humidity</th><th>Air quality (AQI)</th><th>UV</th></tr>"+DATA.daily.map((d,i)=>{
    const hh=DATA.hourly.filter(h=>h.time.startsWith(d.date)),aq=dayAq(d.date),g=Math.max(...hh.map(h=>h.gust??h.wind??0)),
      hu=avg(hh.map(h=>h.hum).filter(v=>v!=null)),am=aq.length?Math.max(...aq):null,aa=avg(aq);
    return `<tr data-i="${i}" class="${i===DAY?"on":""}" style="cursor:pointer"><th style="color:var(--text)">${i?wd(d.date,{weekday:"short",day:"numeric"}):"Today"}</th><td>${wmo(d.code)[1]}</td>
      <td>${fmt(d.rain," mm",1)} <small class="muted">· up to ${fmt(d.pop,"%")}</small></td><td>${fmt(g," km/h")}</td><td>${fmt(hu,"%")}</td>`+
      (aa==null?`<td class="muted">${NA}</td>`:`<td class="t" style="background:${aqc(am)}">avg ${Math.round(aa)} · max ${Math.round(am)}</td>`)+`<td>${fmt(d.uv,"",1)}</td></tr>`}).join("");
}
function renderTrend(){
  const d=DATA.daily[DAY],H=DATA.hourly.filter(h=>h.time.startsWith(d.date)),aqm={};(DATA.air_hourly||[]).forEach(x=>aqm[x.time]=x);
  $("#ttl").textContent=wd(d.date,{weekday:"long",day:"numeric",month:"long"});
  const M=[["Temperature °C",h=>h.temp,1],["Feels like °C",h=>h.feels,1],["Humidity %",h=>h.hum,0],["Wind km/h",h=>h.wind,0],["Rain chance %",h=>h.pop,0],
    ["Rain mm (total)",h=>h.rain,1,1],["Pressure hPa",h=>h.pressure,1],["US AQI",h=>aqm[h.time]?.aqi,0]];
  const P=[["Night",0,6],["Morning",6,12],["Afternoon",12,18],["Evening",18,24]],lines=[];
  $("#trend").innerHTML=`<tr><th>Metric</th>${P.map(p=>`<th>${p[0]}<br><small class="muted">${p[1]}:00–${p[2]}:00</small></th>`).join("")}<th>Peak</th><th>Lowest</th></tr>`+
  M.map(([n,g,dp,sum])=>{
    const vals=P.map(([,a,b])=>{const v=H.filter(h=>{const x=+h.time.slice(11,13);return x>=a&&x<b}).map(g).filter(v=>v!=null);
      return v.length?v.reduce((x,y)=>x+y,0)/(sum?1:v.length):null});
    const pts=H.map(h=>[g(h),h.time.slice(11,16)]).filter(x=>x[0]!=null);
    let mx=null,mn=null;if(pts.length){mx=pts.reduce((m,x)=>x[0]>m[0]?x:m);mn=pts.reduce((m,x)=>x[0]<m[0]?x:m);
      if(!sum&&n!=="Feels like °C"&&mx[0]!==mn[0]){const f=pts[0],l=pts[pts.length-1];
        lines.push(`<li><b>${n}</b>: ${f[0].toFixed(dp)} at ${f[1]} → ${mx[0]>f[0]?`rises to <b>${mx[0].toFixed(dp)}</b> at ${mx[1]}`:`stays near ${f[0].toFixed(dp)}`}${mx[0]>l[0]?`, then falls`:""} → <b>${mn[1]>mx[1]&&mn[0]<l[0]?mn[0].toFixed(dp)+` low at ${mn[1]}`:l[0].toFixed(dp)+` at ${l[1]}`}</b></li>`)}}
    const cells=vals.map((v,i)=>{if(v==null)return"<td>–</td>";const x=i&&vals[i-1]!=null?v-vals[i-1]:0,sg=Math.abs(x)>=Math.pow(10,-dp)/2;
      return `<td>${v.toFixed(dp)} ${sg?`<small class="${x>0?"up":"dn"}">${x>0?"▲":"▼"}${Math.abs(x).toFixed(dp)}</small>`:""}</td>`}).join("");
    return `<tr><th style="color:var(--text)">${n}</th>${cells}<td>${mx?`${mx[0].toFixed(dp)} <small class="muted">at ${mx[1]}</small>`:"–"}</td><td>${mn?`${mn[0].toFixed(dp)} <small class="muted">at ${mn[1]}</small>`:"–"}</td></tr>`}).join("");
  $("#tl").innerHTML=lines.join("");
}
let dcharts=[];
function drawDay(){
  if(!DATA)return;dcharts.forEach(c=>c.destroy());dcharts=[];
  const d=DATA.daily[DAY];$("#dtitle").textContent="Hour by hour · "+wd(d.date,{weekday:"long",day:"numeric",month:"long"});
  if(!window.Chart)return;
  const H=DATA.hourly.filter(h=>h.time.startsWith(d.date)),lb=H.map(h=>h.time.slice(11,13)+":00"),aqm={};(DATA.air_hourly||[]).forEach(x=>aqm[x.time]=x);
  const aq=H.map(h=>aqm[h.time]?.aqi??null),txt=getComputedStyle(document.documentElement).getPropertyValue("--mute").trim(),gr="rgba(128,128,128,.2)";
  $("#d4n").textContent=aq.some(v=>v!=null)?"":"Hourly air quality is not available for this day.";
  const base=(x={})=>({responsive:true,maintainAspectRatio:false,interaction:{mode:"index",intersect:false},plugins:{legend:{labels:{color:txt}}},
    scales:{x:{ticks:{color:txt,maxTicksLimit:12},grid:{color:gr}},y:{ticks:{color:txt},grid:{color:gr}},...x}});
  const mk=(id,cfg)=>dcharts.push(new Chart($(id),cfg));
  mk("#d1",{data:{labels:lb,datasets:[{type:"bar",label:"Rain mm",data:H.map(h=>h.rain),backgroundColor:"#4aa3ff",yAxisID:"y"},
    {type:"line",label:"Probability %",data:H.map(h=>h.pop),borderColor:"#5cd6c0",tension:.3,pointRadius:0,yAxisID:"y1"}]},
    options:base({y1:{position:"right",min:0,max:100,ticks:{color:txt},grid:{display:false}}})});
  mk("#d2",{type:"line",data:{labels:lb,datasets:[{label:"Wind",data:H.map(h=>h.wind),borderColor:"#5aa9ff",tension:.4,pointRadius:0},
    {label:"Gusts",data:H.map(h=>h.gust),borderColor:"#c084fc",tension:.4,pointRadius:0}]},options:base()});
  mk("#d3",{type:"line",data:{labels:lb,datasets:[{label:"Humidity %",data:H.map(h=>h.hum),borderColor:"#38bdf8",backgroundColor:"#38bdf833",fill:true,tension:.4,pointRadius:0}]},
    options:base({y:{min:0,max:100,ticks:{color:txt},grid:{color:gr}}})});
  mk("#d4",{type:"bar",data:{labels:lb,datasets:[{label:"US AQI",data:aq,backgroundColor:aq.map(aqc)}]},options:base()});
}
function recent(){try{return JSON.parse(localStorage.getItem("recent")||"[]")}catch(e){return[]}}
function saveRecent(n){try{localStorage.setItem("recent",JSON.stringify([n,...recent().filter(x=>x!==n)].slice(0,6)))}catch(e){}renderRecent()}
function renderRecent(){$("#recent").innerHTML=recent().map(n=>`<button class="chip" data-c="${esc(n)}">🕘 ${esc(n)}</button>`).join("")}
async function nameFor(j){try{const r=await fetch(`https://nominatim.openstreetmap.org/reverse?format=jsonv2&zoom=10&lat=${j.lat}&lon=${j.lon}`),a=(await r.json()).address||{};
  const n=a.city||a.town||a.village||a.suburb||a.county||a.state_district;if(n)j.place={name:n,region:a.state||null,country:a.country||null}}catch(e){}}
function updateMap(){
  if(!window.L){$("#map").innerHTML='<p class="muted" style="padding:14px">The map could not load. Check your internet connection.</p>';return}
  const {lat,lon,current:c,place}=DATA,[lab,ic]=wmo(c.weather_code,c.is_day);
  if(!MAP){MAP=L.map("map").setView([lat,lon],10);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",{maxZoom:18,attribution:"© OpenStreetMap contributors"}).addTo(MAP);
    MAP.on("click",e=>{KEEP=true;load({lat:e.latlng.lat,lon:e.latlng.lng})})}
  MAP.invalidateSize();MAP.setView([lat,lon],KEEP?MAP.getZoom():10);KEEP=false;
  if(PIN)PIN.remove();
  PIN=L.marker([lat,lon],{icon:L.divIcon({className:"",html:`<div class="pin">${ic} ${fmt(c.temperature_2m,"°")}</div>`,iconSize:[80,34],iconAnchor:[40,17]})}).addTo(MAP)
    .bindPopup(`<b>${esc([place.name,place.country].filter(Boolean).join(", "))}</b><br>${lab} · feels like ${fmt(c.apparent_temperature,"°")}<br>Humidity ${fmt(c.relative_humidity_2m,"%")} · Wind ${fmt(c.wind_speed_10m," km/h")}`);
}
const WMO={0:["Clear sky","☀️","clear"],1:["Mainly clear","🌤️","clear"],2:["Partly cloudy","⛅","cloud"],3:["Overcast","☁️","cloud"],45:["Fog","🌫️","fog"],48:["Rime fog","🌫️","fog"],51:["Light drizzle","🌦️","rain"],53:["Drizzle","🌦️","rain"],55:["Heavy drizzle","🌧️","rain"],56:["Freezing drizzle","🌧️","rain"],57:["Freezing drizzle","🌧️","rain"],61:["Light rain","🌦️","rain"],63:["Rain","🌧️","rain"],65:["Heavy rain","🌧️","rain"],66:["Freezing rain","🌧️","rain"],67:["Freezing rain","🌧️","rain"],71:["Light snow","🌨️","snow"],73:["Snow","🌨️","snow"],75:["Heavy snow","❄️","snow"],77:["Snow grains","❄️","snow"],80:["Rain showers","🌦️","rain"],81:["Rain showers","🌧️","rain"],82:["Violent showers","⛈️","storm"],85:["Snow showers","🌨️","snow"],86:["Snow showers","❄️","snow"],95:["Thunderstorm","⛈️","storm"],96:["Thunderstorm, hail","⛈️","storm"],99:["Thunderstorm, hail","⛈️","storm"]};
const wmo=(c,day=1)=>{const w=WMO[c]||["Unknown","🌡️","cloud"];return[w[0],(c<=1&&!day)?"🌙":w[1],w[2]]};
const AQL=[[50,"Good","#4ade80","Air quality is good. Enjoy outdoor activities."],[100,"Moderate","#facc15","Acceptable. Unusually sensitive people should limit long outdoor exertion."],[150,"Unhealthy for Sensitive Groups","#fb923c","Children, older adults and people with asthma or heart disease should reduce outdoor exertion."],[200,"Unhealthy","#ef4444","Everyone should limit prolonged outdoor exertion; sensitive groups should stay indoors."],[300,"Very Unhealthy","#a855f7","Avoid outdoor activity. Keep windows closed and use an air purifier if you have one."],[Infinity,"Hazardous","#9f1239","Stay indoors. Wear an N95 mask if you must go out."]];
const fmt=(v,u="",d=0)=>v==null?NA:`${Number(v).toFixed(d)}${u}`;
const compass=g=>g==null?"":["N","NNE","NE","ENE","E","ESE","SE","SSE","S","SSW","SW","WSW","W","WNW","NW","NNW"][Math.round(g/22.5)%16];
const hm=i=>i?i.slice(11,16):NA;
const uvl=u=>u==null?"":u<3?"low":u<6?"moderate":u<8?"high":u<11?"very high":"extreme";
const wd=(iso,o)=>new Date(iso+(iso.length<11?"T12:00":"")).toLocaleDateString(undefined,o);
const tile=(l,v,s="")=>`<div class="tile"><div class="l">${l}</div><div class="v">${v}</div><div class="s">${s}</div></div>`;
const tcol=t=>t==null?"transparent":`hsl(${Math.max(0,Math.min(220,60-(t-21)*7))} 85% 60%)`;
const status=(m,e=false)=>{const s=$("#status");s.textContent=m;s.className=e?"err":""};

async function load(p){
  status("Fetching live weather…");$("#go").disabled=true;
  try{const r=await fetch("/api/weather?"+new URLSearchParams(p)),j=await r.json();
    if(!r.ok)throw new Error(j.error||"Request failed.");DATA=j;DAY=0;DATA.bycoords=p.lat!=null;if(j.place.name==="Your location")await nameFor(j);render();if(p.city)saveRecent(j.place.name);status("");
  }catch(e){status(e instanceof TypeError?"Cannot reach the server. Check your connection.":e.message,true)}
  finally{$("#go").disabled=false}
}
function search(){const q=$("#q").value.trim();q?load({city:q}):status("Type a city name first.",true)}
function locate(fb){
  if(!navigator.geolocation)return fb?load({city:fb}):status("Geolocation is not supported by this browser.",true);
  status("Finding your location…");
  navigator.geolocation.getCurrentPosition(p=>load({lat:p.coords.latitude,lon:p.coords.longitude}),
    ()=>fb?load({city:fb}):status("Location access was denied. Search for a city instead.",true),{timeout:10000});
}
function setFx(k){
  const fx=$("#fx");fx.innerHTML="";const n={rain:70,storm:110,snow:50}[k];if(!n)return;
  const c=k==="snow"?"flake":"drop";
  for(let i=0;i<n;i++){const e=document.createElement("div");e.className=c;e.style.left=Math.random()*100+"%";
    e.style.animationDuration=(c==="drop"?.6+Math.random()*.6:4+Math.random()*5)+"s";e.style.animationDelay=-Math.random()*6+"s";fx.appendChild(e)}
}
function render(){
  const {place,current:c,daily}=DATA,[lab,ic,kind]=wmo(c.weather_code,c.is_day);setFx(kind);
  $("#view").hidden=false;
  $("#title").textContent="Weather for "+[place.name,place.region,place.country].filter(Boolean).join(", ");
  $("#hero").innerHTML=`<div><div class="temp">${fmt(c.temperature_2m)}<small>°C</small></div><div style="font-size:1.2rem">${lab}</div>
    <div class="muted">Feels like ${fmt(c.apparent_temperature,"°")} · High ${fmt(c.temp_max,"°")} · Low ${fmt(c.temp_min,"°")}</div>
    <div class="muted">${tzLabel()} · ${new Date(c.time).toLocaleString(undefined,{weekday:"long",hour:"2-digit",minute:"2-digit"})} local · ${DATA.lat.toFixed(2)}, ${DATA.lon.toFixed(2)}</div></div><div class="big">${ic}</div>`;
  $("#tabs").innerHTML=daily.map((d,i)=>`<button class="tab" data-i="${i}"><b>${i?wd(d.date,{weekday:"short"}):"Today"}</b><small>${wd(d.date,{day:"numeric",month:"short"})}</small>
    <div class="i">${wmo(d.code)[1]}</div><b>${fmt(d.max,"°")} / ${fmt(d.min,"°")}</b><small>${fmt(d.rain," mm",1)}</small></button>`).join("");
  const vis=c.visibility_m==null?NA:c.visibility_m>=1000?(c.visibility_m/1000).toFixed(1)+" km":Math.round(c.visibility_m)+" m";
  $("#grid").innerHTML=[tile("Feels like",fmt(c.apparent_temperature,"°C",1)),tile("Min / Max",`${fmt(c.temp_min,"°")} / ${fmt(c.temp_max,"°")}`),
    tile("Humidity",fmt(c.relative_humidity_2m,"%")),tile("Dew point",fmt(c.dew_point,"°C",1)),tile("Pressure",fmt(c.pressure_msl," hPa")),
    tile("Wind",fmt(c.wind_speed_10m," km/h",1),`from ${compass(c.wind_direction_10m)} (${fmt(c.wind_direction_10m,"°")})`),tile("Wind gusts",fmt(c.wind_gusts_10m," km/h",1)),
    tile("Visibility",vis),tile("Cloud cover",fmt(c.cloud_cover,"%")),tile("UV index",fmt(c.uv_index,"",1),uvl(c.uv_index)),
    tile("Precipitation",fmt(c.precipitation," mm",1),`Today ${fmt(c.rain_today," mm",1)}`),tile("Rain probability",fmt(c.rain_probability,"%"),"This hour")].join("");
  const a=DATA.air;
  if(a){const L=AQL.find(l=>a.us_aqi<=l[0]);
    const P=[["PM2.5",a.pm2_5,"µg/m³"],["PM10",a.pm10,"µg/m³"],["Carbon monoxide (CO)",a.carbon_monoxide,"µg/m³"],["Carbon dioxide (CO₂)",a.carbon_dioxide,"ppm"],["Nitrogen dioxide (NO₂)",a.nitrogen_dioxide,"µg/m³"],["Sulphur dioxide (SO₂)",a.sulphur_dioxide,"µg/m³"],["Ozone (O₃)",a.ozone,"µg/m³"]];
    $("#aq").innerHTML=`<div style="display:flex;gap:14px;align-items:center"><div class="aqi" style="background:${L[2]}"><b>${Math.round(a.us_aqi)}</b>US AQI</div><div><b style="font-size:1.1rem">${L[1]}</b><div class="muted">${L[3]}</div></div></div>
      <div class="scale" title="US AQI scale 0-300+"><i style="left:${Math.min(a.us_aqi,300)/3}%"></i></div><div class="pl">${P.map(p=>`<span>${p[0]}</span><span>${p[1]==null?NA:p[1].toFixed(1)+" "+p[2]}</span>`).join("")}</div>`;
  }else $("#aq").innerHTML=`<span class="muted">Air quality data is not available for this location right now.</span>`;
  $("#updated").textContent=`Last updated ${new Date(DATA.fetched_at).toLocaleString()} · Data: Open-Meteo`;
  renderDay();drawCharts();updateMap();renderIns();renderGlance();
}
function renderDay(){
  const d=DATA.daily[DAY],all=DATA.hourly.filter(h=>h.time.startsWith(d.date)),hrs=all.filter(h=>+h.time.slice(11,13)%STEP===0);
  document.querySelectorAll(".tab").forEach(t=>t.classList.toggle("on",+t.dataset.i===DAY));
  document.querySelectorAll("#sw button").forEach(b=>b.classList.toggle("on",+b.dataset.s===STEP));
  $("#dlabel").textContent=wd(d.date,{weekday:"long",day:"numeric",month:"long"});
  const row=(l,f,st)=>`<tr><th>${l}</th>${hrs.map(h=>`<td ${st?`class="t" style="background:${st(h)}"`:""}>${f(h)}</td>`).join("")}</tr>`;
  const aqm={};(DATA.air_hourly||[]).forEach(x=>aqm[x.time]=x);
  const trend=(h,g,dp=0)=>{const p=DATA.hourly[DATA.hourly.indexOf(h)-STEP];if(!p)return"";const a=g(h),b=g(p);if(a==null||b==null)return"";
    const x=a-b;if(Math.abs(x)<Math.pow(10,-dp)/2)return"";return `<br><small class="${x>0?"up":"dn"}">${x>0?"▲":"▼"}${Math.abs(x).toFixed(dp)}</small>`};
  const arrow=h=>h.dir==null?"":`<span style="display:inline-block;transform:rotate(${h.dir+90}deg)">➤</span> `;
  $("#tbl").innerHTML=`<tr><th></th>${hrs.map(h=>`<td class="muted">${hm(h.time)}</td>`).join("")}</tr>`+
    `<tr><th></th>${hrs.map(h=>`<td class="ic" title="${wmo(h.code,h.is_day)[0]}">${wmo(h.code,h.is_day)[1]}</td>`).join("")}</tr>`+
    row("Temp °C",h=>fmt(h.temp)+trend(h,x=>x.temp,1),h=>tcol(h.temp))+row("Feels like °C",h=>fmt(h.feels)+trend(h,x=>x.feels,1),h=>tcol(h.feels))+
    row("Wind km/h",h=>arrow(h)+fmt(h.wind)+"–"+fmt(h.gust)+trend(h,x=>x.wind))+row("Rain mm",h=>(h.rain>0?fmt(h.rain,"",1):"–")+trend(h,x=>x.rain,1))+
    row("Rain prob. %",h=>fmt(h.pop,"%")+trend(h,x=>x.pop))+row("Humidity %",h=>fmt(h.hum,"%")+trend(h,x=>x.hum))+
    row("Pressure hPa",h=>fmt(h.pressure)+trend(h,x=>x.pressure,1))+row("UV index",h=>fmt(h.uv,"",1)+trend(h,x=>x.uv,1))+
    row("US AQI",h=>(aqm[h.time]?.aqi==null?"–":Math.round(aqm[h.time].aqi))+trend(h,x=>aqm[x.time]?.aqi),h=>aqc(aqm[h.time]?.aqi))+
    row("PM2.5 µg/m³",h=>fmt(aqm[h.time]?.pm25,"",1)+trend(h,x=>aqm[x.time]?.pm25,1));
  const gi=all.reduce((m,h)=>(h.gust??h.wind??0)>(m.gust??m.wind??0)?h:m,all[0]),mg=gi.gust??gi.wind;
  $("#report").textContent=`${wd(d.date,{weekday:"long"})}: ${wmo(d.code)[0].toLowerCase()}. Temperatures range from ${fmt(d.min)}°C to ${fmt(d.max)}°C. `+
    (d.rain>0?`About ${d.rain.toFixed(1)} mm of precipitation is expected, with up to ${fmt(d.pop)}% probability. `:"No significant precipitation is expected. ")+
    `UV index peaks at ${fmt(d.uv,"",1)} (${uvl(d.uv)}). Winds reach ${fmt(mg)} km/h, mainly from ${compass(gi.dir)}.`;
  $("#sun").innerHTML=`<span>▲ Sunrise <b>${hm(d.sunrise)}</b></span><span>▼ Sunset <b>${hm(d.sunset)}</b></span><span>Timezone <b>${tzLabel()}</b></span>${daylight(d)}`;
  renderOv();renderTrend();drawDay();
}
function drawCharts(){
  charts.forEach(c=>c.destroy());charts=[];if(!window.Chart||!DATA)return;
  const txt=getComputedStyle(document.documentElement).getPropertyValue("--mute").trim(),gr="rgba(128,128,128,.2)";
  const H=DATA.hourly.slice(DATA.now_index,DATA.now_index+120),lb=H.map(h=>wd(h.time.slice(0,10),{weekday:"short"})+" "+h.time.slice(11,13)+"h");
  const base=(x={})=>({responsive:true,maintainAspectRatio:false,interaction:{mode:"index",intersect:false},plugins:{legend:{labels:{color:txt}}},
    scales:{x:{ticks:{color:txt,maxTicksLimit:10},grid:{color:gr}},y:{ticks:{color:txt},grid:{color:gr}},...x}});
  const mk=(id,cfg)=>charts.push(new Chart($(id),cfg));
  mk("#c1",{type:"line",data:{labels:lb,datasets:[{label:"Temp °C",data:H.map(h=>h.temp),borderColor:"#ffb454",backgroundColor:"#ffb45433",fill:true,tension:.4,pointRadius:0},
    {label:"Feels like °C",data:H.map(h=>h.feels),borderColor:"#ff7a59",borderDash:[4,3],tension:.4,pointRadius:0}]},options:base()});
  mk("#c2",{data:{labels:lb,datasets:[{type:"bar",label:"Rain mm",data:H.map(h=>h.rain),backgroundColor:"#4aa3ff",yAxisID:"y"},
    {type:"line",label:"Probability %",data:H.map(h=>h.pop),borderColor:"#5cd6c0",tension:.3,pointRadius:0,yAxisID:"y1"}]},
    options:base({y1:{position:"right",min:0,max:100,ticks:{color:txt},grid:{display:false}}})});
  mk("#c3",{type:"line",data:{labels:lb,datasets:[{label:"Wind",data:H.map(h=>h.wind),borderColor:"#5aa9ff",tension:.4,pointRadius:0},
    {label:"Gusts",data:H.map(h=>h.gust),borderColor:"#c084fc",tension:.4,pointRadius:0}]},options:base()});
  mk("#c4",{type:"line",data:{labels:lb,datasets:[{label:"hPa",data:H.map(h=>h.pressure),borderColor:"#5cd6c0",tension:.4,pointRadius:0}]},options:base()});
}
function setTheme(t){document.documentElement.dataset.theme=t;localStorage.setItem("theme",t);drawCharts();drawDay()}
$("#go").onclick=search;
$("#q").addEventListener("keydown",e=>e.key==="Enter"&&search());
$("#loc").onclick=()=>locate();
$("#theme").onclick=()=>setTheme(document.documentElement.dataset.theme==="dark"?"light":"dark");
$("#tabs").onclick=e=>{const t=e.target.closest(".tab");if(t){DAY=+t.dataset.i;renderDay()}};
$("#ov").onclick=e=>{const t=e.target.closest("tr[data-i]");if(t){DAY=+t.dataset.i;renderDay()}};
$("#sw").onclick=e=>{const b=e.target.closest("button");if(b){STEP=+b.dataset.s;renderDay()}};
setTheme(localStorage.getItem("theme")||(matchMedia("(prefers-color-scheme: light)").matches?"light":"dark"));
setInterval(()=>DATA&&load(DATA.bycoords?{lat:DATA.lat,lon:DATA.lon}:{city:DATA.place.name}),600000);
$("#ref").onclick=()=>DATA?load(DATA.bycoords?{lat:DATA.lat,lon:DATA.lon}:{city:DATA.place.name}):locate("Bengaluru");
$("#recent").onclick=e=>{const b=e.target.closest("button");if(b){$("#q").value=b.dataset.c;load({city:b.dataset.c})}};
renderRecent();
locate("Bengaluru");
</script>
</body>
</html>
"""

GEO = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST = "https://api.open-meteo.com/v1/forecast"
AIR = "https://air-quality-api.open-meteo.com/v1/air-quality"


class ApiError(Exception):
    def __init__(self, message, status=502):
        super().__init__(message)
        self.message, self.status = message, status


def fetch(url, params):
    try:
        r = requests.get(url, params=params, timeout=10)
        r.raise_for_status()
        return r.json()
    except requests.Timeout:
        raise ApiError("The weather service timed out. Try again in a moment.", 504)
    except (requests.RequestException, ValueError):
        raise ApiError("The weather service is unavailable. Try again later.")


def pick(arr, i):
    return arr[i] if arr and i < len(arr) else None


@app.route("/")
def index():
    return Response(PAGE, mimetype="text/html")


@app.route("/api/weather")
def weather():
    city = request.args.get("city", "").strip()
    if city:
        if len(city) > 100:
            raise ApiError("City name is too long.", 400)
        found = fetch(GEO, {"name": city, "count": 1, "language": "en"}).get("results")
        if not found:
            raise ApiError(f"No city named \"{city}\" was found. Check the spelling.", 404)
        p = found[0]
        lat, lon = p["latitude"], p["longitude"]
        place = {"name": p["name"], "region": p.get("admin1"), "country": p.get("country")}
    else:
        try:
            lat, lon = float(request.args["lat"]), float(request.args["lon"])
        except (KeyError, ValueError):
            raise ApiError("Enter a city name or allow location access.", 400)
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ApiError("Coordinates are out of range.", 400)
        place = {"name": "Your location", "region": None, "country": None}

    f = fetch(FORECAST, {
        "latitude": lat, "longitude": lon, "timezone": "auto", "forecast_days": 7,
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,"
                   "cloud_cover,pressure_msl,wind_speed_10m,wind_direction_10m,wind_gusts_10m,is_day",
        "hourly": "temperature_2m,precipitation_probability,precipitation,weather_code,visibility,"
                  "dew_point_2m,pressure_msl,uv_index,is_day,apparent_temperature,relative_humidity_2m,"
                  "wind_speed_10m,wind_direction_10m,wind_gusts_10m",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,sunrise,sunset,uv_index_max,"
                 "precipitation_sum,precipitation_probability_max",
    })
    c, h, d = f["current"], f["hourly"], f["daily"]
    try:
        i = h["time"].index(c["time"][:13] + ":00")
    except ValueError:
        i = 0

    current = {
        **{k: c.get(k) for k in ("temperature_2m", "apparent_temperature", "relative_humidity_2m", "precipitation",
                                 "weather_code", "cloud_cover", "pressure_msl", "wind_speed_10m",
                                 "wind_direction_10m", "wind_gusts_10m", "is_day")},
        "time": c["time"],
        "temp_min": pick(d["temperature_2m_min"], 0), "temp_max": pick(d["temperature_2m_max"], 0),
        "sunrise": pick(d["sunrise"], 0), "sunset": pick(d["sunset"], 0),
        "visibility_m": pick(h["visibility"], i), "dew_point": pick(h["dew_point_2m"], i),
        "uv_index": pick(h["uv_index"], i), "uv_max": pick(d["uv_index_max"], 0),
        "rain_probability": pick(h["precipitation_probability"], i),
        "rain_today": pick(d["precipitation_sum"], 0),
    }
    hourly = [{"time": h["time"][j], "temp": h["temperature_2m"][j], "feels": pick(h["apparent_temperature"], j),
               "code": h["weather_code"][j], "pop": pick(h["precipitation_probability"], j),
               "rain": pick(h["precipitation"], j), "wind": pick(h["wind_speed_10m"], j),
               "dir": pick(h["wind_direction_10m"], j), "gust": pick(h["wind_gusts_10m"], j),
               "hum": pick(h["relative_humidity_2m"], j), "pressure": pick(h["pressure_msl"], j),
               "uv": pick(h["uv_index"], j), "is_day": pick(h["is_day"], j)}
              for j in range(len(h["time"]))]
    daily = [{"date": d["time"][j], "code": d["weather_code"][j], "max": d["temperature_2m_max"][j],
              "min": d["temperature_2m_min"][j], "rain": d["precipitation_sum"][j],
              "pop": pick(d["precipitation_probability_max"], j), "uv": pick(d["uv_index_max"], j),
              "sunrise": pick(d["sunrise"], j), "sunset": pick(d["sunset"], j)}
             for j in range(len(d["time"]))]

    air, air_hourly = None, []
    try:
        aj = fetch(AIR, {"latitude": lat, "longitude": lon, "timezone": "auto", "forecast_days": 7,
                         "current": "us_aqi,pm2_5,pm10,carbon_monoxide,carbon_dioxide,"
                                    "nitrogen_dioxide,sulphur_dioxide,ozone",
                         "hourly": "us_aqi,pm2_5,pm10"})
        if aj["current"].get("us_aqi") is not None:
            air = aj["current"]
        ah = aj.get("hourly") or {}
        air_hourly = [{"time": t, "aqi": pick(ah.get("us_aqi"), j), "pm25": pick(ah.get("pm2_5"), j),
                       "pm10": pick(ah.get("pm10"), j)} for j, t in enumerate(ah.get("time", []))]
    except (ApiError, KeyError):
        air, air_hourly = None, []  # weather still works without air quality

    return jsonify({
        "place": place, "lat": f.get("latitude", lat), "lon": f.get("longitude", lon),
        "timezone": f.get("timezone"), "tz_abbr": f.get("timezone_abbreviation"),
        "utc_offset": f.get("utc_offset_seconds"), "current": current, "hourly": hourly, "daily": daily, "air": air, "air_hourly": air_hourly,
        "now_index": i, "fetched_at": datetime.now(timezone.utc).isoformat(),
    })


@app.errorhandler(ApiError)
def api_error(e):
    return jsonify({"error": e.message}), e.status


@app.errorhandler(404)
def not_found(_):
    return jsonify({"error": "Not found."}), 404


@app.errorhandler(Exception)
def unexpected(e):
    app.logger.exception(e)
    return jsonify({"error": "Something went wrong on the server."}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    threading.Timer(1.2, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()
    print(f"Atmos running at http://127.0.0.1:{port}  (Ctrl+C to stop)")
    app.run(host="127.0.0.1", port=port, debug=False)