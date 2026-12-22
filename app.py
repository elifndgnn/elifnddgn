import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="Maintenance Tracker", layout="wide")

components.html(
    """<script>
    const doc = window.parent.document;
    doc.documentElement.lang = "en";
    doc.documentElement.setAttribute("translate", "no");
    doc.body.classList.add("notranslate");
    </script>""",
    height=0,
)import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="Maintenance Tracker", layout="wide")

PAGE = r'''<!doctype html>
<html lang="en" translate="no">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="google" content="notranslate">
<title>Imaging Device Maintenance Tracker</title>
<style>
:root{box-sizing:border-box;color-scheme:dark;padding:env(safe-area-inset-top,0) 0 env(safe-area-inset-bottom,0)}
*{box-sizing:inherit}
body{margin:0;padding:16px;background:#0b1528;color:#e6f1ff;font:14px system-ui,sans-serif}
main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:16px;max-width:1200px;margin:auto}
section{background:#112240;border:1px solid #1e3a5f;border-radius:8px;padding:14px;min-width:0}
h1{font-size:22px;max-width:1200px;margin:0 auto 16px}h2{font-size:15px}
label{display:block;margin:8px 0 2px;color:#a8c7fa}
input,select,button{width:100%;padding:8px;border-radius:6px;border:1px solid #2a558c;background:#152b4f;color:#e6f1ff;font:inherit}
button{margin-top:12px;background:#2563eb;cursor:pointer}
dl{display:grid;grid-template-columns:1fr auto;gap:6px}dd{margin:0;font-weight:700}
svg{width:100%;height:auto;fill:#a8c7fa;font-size:11px}
.scroll{max-height:260px;overflow:auto}table{width:100%;border-collapse:collapse}
td,th{padding:4px;text-align:left;border-bottom:1px solid #1e3a5f}
#msg{color:#fbbf24}
</style>
</head>
<body>
<h1>Imaging Device Maintenance Tracker</h1>
<main>
<section>
<label for="dev">Device</label><select id="dev"></select>
<label for="last">Last maintenance date</label><input id="last" type="date">
<label for="daily">Daily operating hours</label><input id="daily" type="number" min="0.1" max="24" step="any">
<label for="total">Total operating hours</label><input id="total" type="number" min="1" step="any">
<label for="fail">Failures to date</label><input id="fail" type="number" min="0" step="1">
<label for="target">Target reliability (%)</label><input id="target" type="number" min="50" max="99" value="90">
<label for="beta">Weibull β (1 = constant failure rate)</label><input id="beta" type="number" min="0.5" max="5" step="0.1" value="1">
<label><input id="use" type="checkbox" style="width:auto"> Shorten the interval to meet the reliability target</label>
<button id="run">Run simulation</button>
<p id="msg">Fill in all fields, then run the simulation.</p>
<dl id="kpi"></dl>
</section>
<section>
<h2>Reliability simulation (%)</h2><svg id="line" viewBox="0 0 600 240"></svg>
<h2>Quarterly technician workload (man-hours)</h2><svg id="bar" viewBox="0 0 600 180"></svg>
<h2>Maintenance table: past 2 years and next 2 years</h2><div class="scroll"><table id="tab"></table></div>
</section>
</main>
<script>
const DEVICES=[["Siemens SOMATOM go.Top (CT)",180,8],["GE SIGNA Explorer (MRI)",90,6],["Philips DigitalDiagnost (X-Ray)",180,3],["Siemens MAMMOMAT (Mammography)",180,3],["GE LOGIQ E10 (Ultrasound)",180,2],["GE OEC Elite (C-Arm)",180,4]];
const $=id=>document.getElementById(id), DAY=864e5;
const fmt=d=>new Date(d*DAY).toLocaleDateString("en-GB",{timeZone:"UTC"});
const now=new Date(), today=Date.UTC(now.getFullYear(),now.getMonth(),now.getDate())/DAY;
$("dev").innerHTML=DEVICES.map((d,i)=>`<option value="${i}">${d[0]}</option>`).join("");
$("last").max=new Date(today*DAY).toISOString().slice(0,10);
let timer=0;
function gamma(z){
  const c=[676.5203681218851,-1259.1392167224028,771.32342877765313,-176.61502916214059,12.507343278686905,-.13857109526572012,9.9843695780195716e-6,1.5056327351493116e-7];
  z-=1;let x=.99999999999980993;c.forEach((v,i)=>x+=v/(z+i+1));
  const t=z+7.5;return Math.sqrt(2*Math.PI)*t**(z+.5)*Math.exp(-t)*x;
}
const text=(x,y,s,a="middle")=>`<text x="${x}" y="${y}" text-anchor="${a}">${s}</text>`;
$("run").onclick=()=>{
  cancelAnimationFrame(timer);
  const ids=["last","daily","total","fail","target","beta"];
  if(ids.some(i=>$(i).value===""||!$(i).checkValidity())){$("msg").textContent="Please complete every field with a valid value.";return}
  const [,interval,mh]=DEVICES[$("dev").value];
  const last=$("last").valueAsNumber/DAY, daily=+$("daily").value, total=+$("total").value;
  const fail=+$("fail").value, target=+$("target").value, beta=+$("beta").value;
  const mtbf=fail?total/fail:null, eta=mtbf&&mtbf/gamma(1+1/beta);
  const rel=h=>100*Math.exp(-((h/eta)**beta));
  let cycle=interval, short=false, advice="";
  if(eta){
    const p=Math.floor(eta*(-Math.log(target/100))**(1/beta)/daily);
    if(p<interval){
      if($("use").checked){cycle=Math.max(7,p);short=p<7}
      else advice=`Advice only: reaching ${target}% reliability needs maintenance every ${p} days or less. The schedule follows the OEM interval.`;
    }
  }
  const ev=[[last,"Completed"]], end=today+730;
  for(let d=last-cycle;d>=today-730;d-=cycle)ev.unshift([d,"Completed"]);
  let due=last+cycle;
  if(due<today){ev.push([due,"Overdue"]);due=today}
  for(;due<=end;due+=cycle)ev.push([due,"Planned"]);
  const next=last+cycle, left=next-today;
  $("msg").textContent=[advice,left<0?`Maintenance is ${-left} days overdue. The projection assumes it is done today.`:"",short?"Target cannot be met with the 7-day minimum interval.":"",eta?"":"No failures recorded: reliability cannot be estimated, so the OEM interval is used."].join(" ");
  $("kpi").innerHTML=[["MTBF (hours)",mtbf?Math.round(mtbf):"Insufficient data"],["Failure rate FRn (per hour)",(fail/total).toFixed(6)],["Component reliability CR today",eta?rel((today-last)*daily).toFixed(1)+"%":"Insufficient data"],["30-day reliability",eta?rel(30*daily).toFixed(1)+"%":"Insufficient data"],["Maintenance interval",cycle+" days"],["Next maintenance",fmt(next)]].map(([k,v])=>`<dt>${k}</dt><dd>${v}</dd>`).join("");
  let prev;
  $("tab").innerHTML="<tr><th>Date</th><th>Status</th><th>Source</th><th>CR at that date</th><th>Man-hours</th></tr>"+ev.map(([d,s])=>{
    const gap=prev===undefined?cycle:d-prev;
    if(s!=="Overdue")prev=d;
    const source=d===last?"Your entry":d<last?"Assumed from interval":"Calculated";
    return `<tr><td>${fmt(d)}</td><td>${s}</td><td>${source}</td><td>${eta?rel(gap*daily).toFixed(1)+"%":"-"}</td><td>${mh}</td></tr>`;
  }).join("");

  const resets=new Set(ev.filter(e=>e[1]!=="Overdue").map(e=>e[0])), pts=[];
  for(let d=last,age=0;d<=end;d++){age=resets.has(d)?0:age+daily;if(eta)pts.push([d,rel(age)])}
  const X=d=>35+(d-last)/(end-last)*550, Y=v=>210-v*1.9;
  const q={};
  ev.forEach(([d,s])=>{const t=new Date(d*DAY),k=t.getUTCFullYear()+" Q"+(Math.floor(t.getUTCMonth()/3)+1);
    q[k]=q[k]||{Completed:0,Overdue:0,Planned:0};q[k][s]+=mh});
  const keys=Object.keys(q), top=Math.max(...keys.map(k=>q[k].Completed+q[k].Overdue+q[k].Planned));
  const colors={Completed:"#38bdf8",Overdue:"#f87171",Planned:"#4ade80"};
  const start=performance.now();
  (function draw(time){
    const f=Math.min(1,Math.max(0,(time-start)/3000));
    if(eta){
      const shown=pts.slice(0,Math.max(1,Math.round(pts.length*f))), [d,v]=shown[shown.length-1];
      $("line").innerHTML=[0,50,100].map(n=>text(28,Y(n)+4,n,"end")+`<path d="M35 ${Y(n)}H585" stroke="#1e3a5f"/>`).join("")
        +`<path d="M35 ${Y(target)}H585" stroke="#fbbf24" stroke-dasharray="4"/><path d="M${X(today)} 20V210" stroke="#f87171" stroke-dasharray="4"/>`
        +`<polyline fill="none" stroke="#38bdf8" stroke-width="2" points="${shown.map(p=>X(p[0])+","+Y(p[1])).join(" ")}"/>`
        +`<circle cx="${X(d)}" cy="${Y(v)}" r="5" fill="#fbbf24"/>`
        +text(Math.min(X(d),560),Y(v)-9,v.toFixed(1)+"%")+text(35,230,fmt(last),"start")+text(585,230,fmt(end),"end");
    }else $("line").innerHTML=text(300,120,"Insufficient failure data");
    const w=550/keys.length;
    $("bar").innerHTML=keys.map((k,i)=>{let y=155;
      return Object.keys(colors).map(s=>{const h=q[k][s]/top*130*f;y-=h;
        return `<rect x="${35+i*w+3}" y="${y}" width="${Math.min(w-6,50)}" height="${h}" fill="${colors[s]}"><title>${k} ${s}: ${q[k][s]}</title></rect>`}).join("")
        +text(35+i*w+Math.min(w,56)/2,170,keys.length>8?k.slice(2):k)
        +text(35+i*w+Math.min(w,56)/2,y-4,f===1?q[k].Completed+q[k].Overdue+q[k].Planned:"")}).join("");
    if(f<1)timer=requestAnimationFrame(draw);
  })(start);
};
</script>
</body>
</html>
'''

components.html(PAGE, height=1100, scrolling=True)
