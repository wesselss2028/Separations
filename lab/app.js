const main=document.querySelector('main');
const pages={'overview':'Overview','industry':'Industry context','simulator':'Simulator','theory':'Theory','workflow':'AI workflow','media':'Video & slides','code':'Code','references':'References'};
const $=id=>document.getElementById(id);
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const link=(url,label)=>'<a class="btn" href="'+url+'">'+label+'</a>';
const title=(name,sub='')=>'<h1>'+name+'</h1><p>'+sub+'</p>';
const cards=items=>'<div class="grid">'+items.map(([h,p])=>'<article><h3>'+h+'</h3><p>'+p+'</p></article>').join('')+'</div>';
const stories={
 Water:['Enter with the feed','Water vapor arrives with the wet chlorine at the lower gas inlet.','Cross the gas–liquid interface','Some water leaves the rising gas and enters the acid film. The local moisture driving force determines the direction of transfer.','Leave in the liquid','Absorbed water travels with the diluted acid. Water carried in the purge reaches neutralization and then wastewater treatment.'],
 Chlorine:['Enter below the packing','Wet chlorine enters the lower side of the tower.','Rise through the bed','Chlorine rises through the open spaces while the acid film moves downward.','Check the outlet','The overhead gas carries residual water. Compare its predicted moisture with the course limit of less than 150 mg/kg.'],
 Acid:['Mix and distribute','Cooled return acid mixes with fresh acid before entering the top distributor.','Wet the packing','Acid flows down the packing and takes up water. Its concentration falls along its path.','Split at the sump','Return acid passes through the cooler and mixer. A portion of the bottom acid goes to neutralization. The resulting wastewater goes to treatment.']
};
const colors={Water:'#82c9ff',Chlorine:'#a8dd80',Acid:'#ffa596'};
const paths={Chlorine:['M45 216 H230','M230 216 V56','M230 56 V30 H389'],Acid:['M528 110 H330 V70 H261','M261 70 V238','M261 238 V264 H494 V110 H330'],Water:['M45 225 H213','M213 225 V164 Q216 147 260 147','M260 147 V264 H410 V309 H458']};
let stream='Water',step=0;
const reference = DATA.cases.find(([m,p]) => m==='Process' && p.T_g_in_C===15 && p.R_LG===8)[2];
const rate = n => n.toLocaleString('en-US',{maximumFractionDigits:n<1?4:1});
function streamDetails(f, freshStrength=98) {
  const rows = [
    ['Wet gas feed', f.dry+f.waterIn, rate(f.waterIn)+' kg/h water'],
    ['Overhead gas', f.dry+f.waterOut, rate(f.waterOut)+' kg/h water'],
    ['Fresh acid solution', f.fresh, 'To mixer'],
    ['Mixed acid solution', f.mixed, 'To top distributor'],
    ['Bottom acid solution', f.bottom, 'To recycle / purge split'],
    ['Recycle acid solution', f.recycle, 'Through cooler to mixer'],
    ['Spent-acid purge', f.purge, rate(f.purgeWater)+' kg/h water in purge']
  ];
  const freshWater=f.fresh*(1-freshStrength/100);
  const gasLoss=f.waterIn-f.waterOut;
  const liquidGain=f.purgeWater-freshWater;
  return '<details><summary>Stream flow rates · kg/h</summary><div style="overflow-x:auto"><table><thead><tr><th>Stream</th><th>Total kg/h</th><th>Composition or destination</th></tr></thead><tbody>'+rows.map(([n,v,d])=>'<tr><td>'+n+'</td><td>'+rate(v)+'</td><td>'+d+'</td></tr>').join('')+'</tbody></table></div><h4>Overall water balance · kg/h</h4><dl>'+[
    ['Fresh-feed water',freshWater],['Gas water lost (feed − overhead)',gasLoss],
    ['Net liquid water gained (purge − fresh)',liquidGain],['Closure (gas loss − liquid gain)',gasLoss-liquidGain]
  ].map(([label,value])=>'<div><dt>'+label+'</dt><dd>'+sig(value)+'</dd></div>').join('')+'</dl><p>Neutralized wastewater goes to treatment. Its total flow depends on the neutralizing reagent and any dilution water, which are outside the tower balance.</p></details>';
}
function diagram(active=stream,stage=step,r=reference,selection=null){
const f=r.flows;
const tracks=Object.entries(paths).map(([name,items])=>items.map((d,i)=>'<path class="track '+(name===active&&i===stage?'flow':'')+'" d="'+d+'" fill="none" stroke="'+colors[name]+'" stroke-width="'+(name===active?4:2)+'" opacity="'+(name===active?1:.54)+'" marker-end="url(#'+name+')"/>').join('')).join('');
return '<svg id="tower" viewBox="0 0 620 405" role="img" aria-label="Wet chlorine enters the tower near the bottom and exits overhead. Acid enters at the top. The sump connects to the cooler, mixer and purge branch."><defs>'+Object.keys(colors).map(k=>'<marker id="'+k+'" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="3" markerHeight="3" orient="auto"><path d="M0 0L10 5L0 10" fill="'+colors[k]+'"/></marker>').join('')+'<pattern id="pack" width="13" height="13" patternUnits="userSpaceOnUse"><path d="m0 0 13 13m0-13L0 13" stroke="#728879" stroke-width=".8"/></pattern><linearGradient id="steel"><stop stop-color="#364e43"/><stop offset=".4" stop-color="#56705c"/><stop offset=".8" stop-color="#263a31"/><stop offset="1" stop-color="#52675b"/></linearGradient></defs><rect x="194" y="49" width="100" height="208" rx="33" fill="url(#steel)" stroke="#b4c8b4" stroke-width="2"/><rect x="201" y="88" width="86" height="112" fill="url(#pack)" stroke="#8da594"/><path d="M202 78h84M202 207h84M205 258v13m77-13v13" stroke="#abb8ac" stroke-width="3"/>'+tracks+(selection===null?'':'<g id="bed-picker"><rect x="201" y="88" width="86" height="112" fill="transparent"/><path d="M195 '+(200-112*selection)+'h98" stroke="white" stroke-width="3" pointer-events="none"/></g>')+'<g fill="#192b23" stroke="#dcb9a8" stroke-width="2"><circle cx="494" cy="184" r="17"/><path d="m481 187 8-9 8 12 8-9" fill="none"/><circle cx="348" cy="110" r="11"/><path d="m341 104 14 12m0-12-14 12"/></g><text x="43" y="202">Wet chlorine</text><text x="306" y="22">Dried gas</text><text x="455" y="99">Fresh acid</text><text x="336" y="145">Mixer</text><text x="516" y="188">Cooler</text><text x="350" y="254">Acid recycle</text><path d="M410 264V309H458" fill="none" stroke="#ffa596" stroke-width="3" marker-end="url(#Acid)"/><rect x="458" y="295" width="121" height="28" rx="5" fill="#293b33" stroke="#ffa596"/><text x="464" y="314">Neutralization</text><path d="M518 323v23" stroke="#82c9ff" marker-end="url(#Water)"/><text x="456" y="366">Water treatment</text><text x="38" y="247">'+rate(f.dry+f.waterIn)+' kg/h</text><text x="308" y="52">'+rate(f.dry+f.waterOut)+' kg/h</text><text x="455" y="81">'+rate(f.fresh)+' kg/h</text><text x="342" y="234">'+rate(f.recycle)+' kg/h</text><text x="225" y="306">Purge '+rate(f.purge)+' kg/h</text><path d="M216 125q19 -9 43 0m-43 24q19 -9 43 0m-43 24q19 -9 43 0" class="flow" stroke="#82c9ff" fill="none"/><g fill="#82c9ff"><path d="m254 120 8 5-8 3zm0 24 8 5-8 3zm0 24 8 5-8 3z"/></g><text x="6" y="99">Water absorbed</text><text x="6" y="118">'+rate(f.absorbed)+' kg/h</text><text x="53" y="155">Packed bed</text><path d="M137 151h54" stroke="#afc3b6"/>'+ (r.stream_temps?
  '<text x="38" y="269">'+r.stream_temps.feed.toFixed(1)+' °C · '+r.P_kPa[0].toFixed(2)+' kPa</text><text x="308" y="70">'+r.T_C.at(-1).toFixed(1)+' °C · '+r.P_kPa.at(-1).toFixed(2)+' kPa</text>'+
  '<text x="455" y="62">'+r.stream_temps.fresh.toFixed(2)+' °C</text>'+
  '<text x="12" y="55">Mixed inlet '+r.stream_temps.mixed.toFixed(2)+' °C</text><path d="M150 58 L194 72" stroke="#afc3b6" fill="none"/>'+
  '<text x="360" y="134">Cooled return '+r.stream_temps.cooled.toFixed(2)+' °C</text>'+
  '<text x="342" y="216">Return '+r.stream_temps.bottom.toFixed(2)+' °C</text>'+
  '<text x="225" y="325">Bottom / purge '+r.stream_temps.bottom.toFixed(2)+' °C</text>'+
  '<text x="10" y="391">Gas pressures are absolute. Liquid-line pressures are unmodeled.</text>':'')+'</svg>'}
function overview(){
main.innerHTML='<div class="hero"><div><div class="ey">SEPARATIONS / ABSORPTION</div><h1>Chlorine<br>drying tower</h1><p>Trace three streams through a countercurrent absorber. Then change the process and see how much water leaves with the chlorine.</p>'+link('#simulator','Explore the simulator')+'</div><div class="panel drawing">'+diagram()+streamDetails(reference.flows)+'</div></div><section class="section"><h2>Follow a stream</h2><div class="grid three">'+Object.keys(stories).map(k=>'<button class="pathbutton" aria-pressed="'+(k===stream)+'" data-stream="'+k+'"><strong>Follow the '+k.toLowerCase()+'</strong><small>'+({Water:'From vapor to liquid film',Chlorine:'From wet feed to dried gas',Acid:'Through the recycle loop'})[k]+'</small></button>').join('')+'</div><article class="section" aria-live="polite"><span class="pill">'+stream+' · '+(step+1)+' / 3</span><h3>'+stories[stream][step*2]+'</h3><p class="story">'+stories[stream][step*2+1]+'</p><button id="next">'+(step===2?'Replay path':'Next step')+'</button></article></section>';
main.querySelectorAll('[data-stream]').forEach(b=>b.onclick=()=>{stream=b.dataset.stream;step=0;overview()});$('next').onclick=()=>{step=(step+1)%3;overview()}}
const defaults={Process:{T_g_in_C:15,R_LG:8},Geometry:{Z_m:1,D_m:0.8,packing:'raschig_25_ceramic'}};
let mode='Process',params=structuredClone(defaults),point=25,frozen=null;
const defaultColumnHeight=4; // Illustrative overall height in metres.
let columnHeight=defaultColumnHeight;
const labels={columnHeight:'Overall column height (m)',T_g_in_C:'Inlet gas temperature (°C)',R_LG:'Liquid / dry gas (kg/kg)',Z_m:'Packed bed height (m)',D_m:'Tower diameter (m)',packing:'Packing material'};
const packing={raschig_25_ceramic:'25 mm ceramic Raschig rings',pall_25_pp:'25 mm polypropylene Pall rings',pall_38_pp:'38 mm polypropylene Pall rings',pall_50_pp:'50 mm polypropylene Pall rings'};
function current(){if(mode==="Process" && inletResult)return inletResult;return DATA.cases.find(([m,p])=>m===mode&&Object.entries(params[mode]).every(([k,v])=>p[k]===v))[2]}
const chartDefs=[['Gas moisture','y_w',1e6,'ppm mol'],['Moisture driving force','driving_force_ppm',1,'ppm mol'],['Acid strength','w_acid',100,'% mass'],['Temperature','T_C',1,'°C']];
function sig(value) {
  return Number(value).toLocaleString('en-US',{maximumSignificantDigits:3});
}
let logMoisture=true;
function caseSettings(){
  const custom=mode==='Process' && inletValues;
  return {...defaults.Geometry,columnHeight:mode==='Geometry'?columnHeight:defaultColumnHeight,...(mode==='Geometry'?params.Geometry:{}),
    ...(custom?inletValues:mode==='Process'?params.Process:defaults.Process)};
}
function caseName(){
  return mode+' · '+$('preset').selectedOptions[0].textContent;
}
function comparison(r){
  if(!frozen)return '';
  const now=caseSettings(),before=frozen.settings;
  const show=(k,v)=>v===undefined?'—':packing[v]??(typeof v==='number'?sig(v):v);
  const changes=[...new Set([...Object.keys(before),...Object.keys(now)])].filter(k=>before[k]!==now[k])
    .map(k=>'<li>'+(labels[k]??inletFields[k][0])+' · '+show(k,before[k])+' → '+show(k,now[k])+'</li>').join('');
  const delta=(v,u)=>(v>0?'+':'')+sig(v)+' '+u;
  return '<section class="panel section"><h3>Compared with '+esc(frozen.name)+'</h3>'+
    (changes?'<ul>'+changes+'</ul>':'<p>Same input settings.</p>')+
    '<p>Change in outlet moisture: '+delta(r.ppm_mass_out-frozen.ppm_mass_out,'mg/kg')+
    ' · Change in water absorbed: '+delta(r.W_trans_kg_h-frozen.W_trans_kg_h,'kg/h')+'</p></section>';
}
function chart(r,[name,key,factor,unit]){
let lines=[[r[key],colors[key==='w_acid'?'Acid':'Water']]],z=r.z_m;if(key==='y_w')lines.push([r.y_star,colors.Acid]);if(frozen)lines.push([frozen[key],'#b6b8ac',true]);
let vals=lines.flatMap(l=>l[0]),lo=Math.min(...vals),hi=Math.max(...vals),xmax=Math.max(z.at(-1),frozen?.z_m.at(-1)||0);
const moisture=key==='y_w', logarithmic=moisture && logMoisture && lo>0;
const transform=logarithmic?Math.log10:v=>v;
const x=v=>48+230*v/xmax,y=v=>89-70*(transform(v)-transform(lo))/(transform(hi)-transform(lo)||1);
const legend=(moisture?'<p><b style="color:'+colors.Water+'">Actual gas moisture</b> · <b style="color:'+colors.Acid+'">Equilibrium moisture</b></p><p>At this height (ppm by mole): actual '+sig(r.y_w[point]*1e6)+', equilibrium '+sig(r.y_star[point]*1e6)+', difference '+sig((r.y_w[point]-r.y_star[point])*1e6)+'.</p><label>Moisture scale <select id="moisture-scale"><option value="linear">Linear</option><option value="log" '+(logarithmic?'selected':'')+(lo<=0?' disabled':'')+'>Logarithmic</option></select></label>':'')+
(frozen?'<small>Dashed: '+esc(frozen.name)+'</small>':'');
return '<article class="chart"><h3>'+name+'</h3><span class="pill">'+(r[key][point]*factor).toLocaleString(undefined,{maximumFractionDigits:3})+' '+unit+'</span><svg viewBox="0 0 300 118" data-chart aria-label="'+name+' by packed height"><path d="M48 16V90H280" fill="none" stroke="#739180"/>'+lines.map(([a,c,f])=>'<polyline points="'+a.map((v,i)=>x((f?frozen.z_m:z)[i])+','+y(v)).join(' ')+'" fill="none" stroke="'+c+'" stroke-width="2" '+(f?'stroke-dasharray="4 3"':'')+'/>').join('')+'<path d="M'+x(z[point])+' 14V91" stroke="#dde5cc" stroke-dasharray="2 3"/><circle cx="'+x(z[point])+'" cy="'+y(r[key][point])+'" r="4" fill="#fff"/><text x="2" y="20">'+(hi*factor).toPrecision(2)+'</text><text x="2" y="90">'+(lo*factor).toPrecision(2)+'</text><text x="48" y="112">0</text><text x="110" y="112">Height (m)</text><text x="255" y="112">'+xmax+'</text></svg>'+legend+'</article>'}
const inletFields = {
  wet: ['Wet chlorine feed (kg/h, including water)', 1000, 12000],
  humidity: ['Inlet moisture (% of saturation)', 1, 100],
  temperature: ['Wet chlorine inlet temperature (°C)', 10, 30],
  pressure: ['Wet chlorine inlet pressure (kPa absolute)', 110, 160],
  strength: ['Fresh acid strength (wt% H₂SO₄)', 85, 98.5],
  fresh: ['Fresh acid solution feed (kg/h)', 100, 10000],
  recycle: ['Recycle acid solution flow (kg/h)', 5000, 80000]
};
let inletValues=null, inletResult=null, inletWorker=null, generation=0;
function clearInlets(){
  generation++; inletValues=null; inletResult=null;
}
function inletControls(r){
  const f=r.flows || reference.flows;
  const initial=inletValues || {wet:f.dry+f.waterIn,humidity:100,
    temperature:params.Process.T_g_in_C,pressure:125,strength:98,fresh:f.fresh,recycle:f.recycle};
  return '<details id="inlets" '+(inletValues?'open':'')+'><summary>Wet chlorine & acid inlets</summary><form id="inlet-form">'+
    Object.entries(inletFields).map(([k,[name,min,max]])=>
      '<label>'+name+'<input name="'+k+'" type="number" min="'+min+'" max="'+max+'" step="any" required value="'+Number(initial[k].toFixed(4))+'"></label>').join('')+
    '<p>100% moisture means saturated at the selected inlet temperature and pressure. Fresh and recycle acid mix at the tower inlet.</p><button>Calculate inlet case</button></form></details>';
}
function calculateInlets(values){
  const request=++generation;
  inletValues=values;
  inletResult={error:'Calculating inlet case',message:'Loading or running the Python model…'};
  simulator();
  if (!inletWorker) inletWorker=new Worker('lab/inlet-worker.js');
  const worker=inletWorker;
  // Each response belongs to the oldest unresolved request on this worker.
  worker.pending ||= [];
  worker.pending.push(request);
  worker.onmessage=({data})=>{
    if(worker.pending.shift()!==generation)return;
    inletResult=data.result || {error:'Inlet case unavailable',message:data.error};
    if(mode==='Process' && $('results'))simulator();
  };
  worker.onerror=()=>{
    worker.terminate(); inletWorker=null;
    if(!inletValues)return;
    inletResult={error:'Inlet model unavailable',message:'Check your connection and calculate again.'};
    if(mode==='Process' && $('results'))simulator();
  };
}
function selectedPreset(){
  if((mode==='Geometry' && columnHeight!==defaultColumnHeight)||(mode==='Process' && inletValues))return 'custom';
  const p=params[mode],base=defaults[mode];
  const changed={...base,...(mode==='Process'?{T_g_in_C:25}:{Z_m:.45})};
  const equals=other=>Object.keys(base).every(k=>p[k]===other[k]);
  return equals(base)?'base':equals(changed)?'change':'custom';
}

function heightControl(){
  const bed=params.Geometry.Z_m;
  return '<label>Overall column height (m)<input id="shell-height" type="number" step="any" required min="'+bed+'" value="'+columnHeight+'"></label>'+
    '<div aria-label="Fraction of shell occupied by packing" style="height:.8rem;background:#263b33;border:1px solid #789482"><div style="height:100%;background:#a8dd80;width:'+100*bed/columnHeight+'%"></div></div>'+
    '<small>Packing occupies '+sig(bed)+' m of the '+sig(columnHeight)+' m shell. Unpacked height: '+sig(columnHeight-bed)+' m. Only packed height enters the transfer calculation.</small>';
}
function simulator(){
const r=current(),g=DATA.grid[mode];
main.innerHTML=title('Tower simulator','Where is the moisture driving force largest? Select a height on the tower and compare the four profiles.')+'<div class="row section">'+['Process','Geometry'].map(m=>'<button data-mode="'+m+'" aria-pressed="'+(m===mode)+'">'+m+'</button>').join('')+'</div><div class="lab section"><aside class="panel"><h2>'+mode+'</h2><p>'+(mode==='Geometry'?'Inlet streams stay fixed at the reference values.':'Geometry stays fixed at the reference dimensions.')+'</p><label>Prediction preset<select id="preset"><option value="custom" disabled>Custom case</option><option value="base">Reference case</option><option value="change">'+(mode==='Geometry'?'Shorten the bed':'Warm the inlet')+'</option></select></label><p id="prediction">'+(mode==='Geometry'?'How does a shorter bed change the outlet?':'How does warmer saturated gas change the water load?')+'</p>'+(mode==='Process'&&inletValues?[]:Object.entries(g)).map(([k,values])=>'<label>'+labels[k]+' <strong>'+esc(packing[params[mode][k]]??params[mode][k])+'</strong>'+((k==='packing'||k==='Z_m')?'<select data-k="'+k+'">'+values.map(v=>'<option '+(k==='Z_m'&&v>columnHeight?'disabled ':'')+(v===params[mode][k]?'selected':'')+' value="'+v+'">'+(packing[v]??v)+'</option>').join('')+ (k==='packing'?'<option disabled>Borosilicate glass · data pending</option>':'')+'</select>':'<input type="range" data-k="'+k+'" min="0" max="'+(values.length-1)+'" value="'+values.indexOf(params[mode][k])+'">')+'</label>').join('')+(mode==='Process'?inletControls(r):heightControl())+'<div class="row"><button id="freeze">'+(frozen?'Clear comparison':'Freeze comparison')+'</button><button id="reset">Reset to defaults</button><button id="share">Copy case link</button></div><p class="section">'+link('export/chlorine-drying-tower.html','Full live model')+'</p><small>Guided settings use precomputed Python solutions. The full model solves custom inputs.</small></aside><section id="results"></section></div>';
$('preset').value=selectedPreset();
if($('shell-height'))$('shell-height').onchange=e=>{
  const input=e.target;
  if(!input.reportValidity()){input.value=columnHeight;return}
  columnHeight=input.valueAsNumber;simulator();$('shell-height').focus();
};
if($('inlet-form'))$('inlet-form').onsubmit=e=>{e.preventDefault();calculateInlets(Object.fromEntries([...new FormData(e.target)].map(([k,v])=>[k,Number(v)])))};
$('freeze').disabled=!!r.error;
main.querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>{mode=b.dataset.mode;simulator()});main.querySelectorAll('[data-k]').forEach(el=>el.oninput=()=>{let k=el.dataset.k;if(mode==="Process")clearInlets();params[mode][k]=k==='packing'?el.value:k==='Z_m'?Number(el.value):g[k][+el.value];simulator();main.querySelector('[data-k="'+k+'"]').focus()});$('preset').onchange=e=>{if(!e.target.value)return;if(mode==="Process")clearInlets();params[mode]={...defaults[mode]};if(mode==='Geometry')columnHeight=defaultColumnHeight;if(e.target.value==='change')Object.assign(params[mode],mode==='Geometry'?{Z_m:.45}:{T_g_in_C:25});simulator()};$('freeze').onclick=()=>{frozen=frozen?null:{...r,name:caseName(),settings:caseSettings()};simulator()};$('reset').onclick=()=>{clearInlets();columnHeight=defaultColumnHeight;params=structuredClone(defaults);point=25;frozen=null;history.replaceState(null,'','#simulator');simulator()};$('share').onclick=async()=>{const u=new URL(location.href);u.hash='simulator?'+new URLSearchParams({mode,...params[mode],...(mode==='Geometry'?{columnHeight}:{}),...(mode==="Process"?inletValues:{}),point});history.replaceState(null,'',u);try{await navigator.clipboard.writeText(u.href);$('share').textContent='Copied'}catch{$('share').textContent='Case link in address bar'}};results()}
function results(){const r=current(),out=$('results');if(r.error){out.textContent=r.error+' · '+r.message;return}
const end=r.z_m.length-1;
const passed=r.ppm_mass_out<DATA.threshold;
const outlet='<article><small>Predicted outlet moisture</small><strong>'+sig(r.ppm_mass_out)+'</strong>mg water/kg wet gas<br>'+sig(r.y_w[end]*1e6)+' ppm by mole<p><b>'+(passed?'Meets':'Misses')+'</b> course target &lt;'+DATA.threshold+' mg/kg (full-precision comparison).</p><small>The course applies a liquid-chlorine specification to the outlet gas. <a href="#references">Source</a></small></article>';
out.innerHTML='<div class="kpis">'+outlet+[['Water absorbed',r.W_trans_kg_h,'kg/h'],['Pressure drop',r.delta_P_Pa,'Pa'],['Cooler duty',r.Q_cool_W/1000,'kW']].map(([n,v,u])=>'<article><small>'+n+'</small><strong>'+sig(v)+'</strong>'+u+'</article>').join('')+'</div><small>Illustrative transfer-rate prediction.</small>'+comparison(r)+
  '<section class="panel drawing section"><h3>Select a height in the packed bed</h3>'+diagram('Water',1,r,r.z_m[point]/r.z_m[end])+
  '<label>Profile sampling position · '+sig(r.z_m[point])+' m<input id="height" type="range" min="0" max="'+end+'" value="'+point+'"></label><small>Gas rises from 0 m. Acid enters at the top.</small></section><div class="grid section">'+chartDefs.map(d=>chart(r,d)).join('')+'</div><section class="panel section">'+streamDetails(r.flows,mode==='Process' && inletValues?inletValues.strength:98)+'</section>';
$('height').oninput=e=>{point=+e.target.value;results();$('height').focus()};
$('bed-picker').style.cursor='crosshair';
$('bed-picker').onclick=e=>{
  const local=new DOMPoint(e.clientX,e.clientY).matrixTransform($('tower').getScreenCTM().inverse());
  point=Math.max(0,Math.min(end,Math.round(end*(200-local.y)/112)));
  results();
};
$('moisture-scale').onchange=e=>{logMoisture=e.target.value==='log';results();$('moisture-scale').focus()};
out.querySelectorAll('[data-chart]').forEach(el=>el.onclick=e=>{const b=el.getBoundingClientRect(),ratio=((e.clientX-b.left)*300/b.width-48)/230;point=Math.min(50,Math.max(0,Math.round(50*ratio*Math.max(r.z_m.at(-1),frozen?.z_m.at(-1)||0)/r.z_m.at(-1))));results()})}
// Each disclosure pairs the physical idea with its equation and symbol definitions.
const lesson = [
  ['Absorption', 'Water leaves the rising gas and enters the descending acid film.',
    'ṁwater,absorbed = ṁwater,gas in − ṁwater,gas out',
    'Each ṁ is a water mass flow in kg/h. At steady state the liquid gains the same amount of water that the gas loses.'],
  ['Equilibrium moisture', 'At a given temperature and acid composition, the liquid sets an equilibrium water vapor pressure.',
    'y* = p*w / P',
    'p*w is the equilibrium partial pressure of water over the local solution. P is the local absolute gas pressure, in the same units. Their ratio is the equilibrium water mole fraction.'],
  ['Driving force', 'Compare the actual gas moisture and the equilibrium moisture at the same packed height.',
    'Δy = y − y*',
    'Both values are mole fractions. A positive difference favors absorption. Multiply Δy by one million to read the driving force in ppm by mole on the simulator.'],
  ['Transfer rate', 'The driving force and the wetted packing together determine how rapidly water transfers.',
    'rᵥ = (Kᵧa)(y − y*)',
    'rᵥ is the water transfer rate per packed volume in mol/(m³·s). The volumetric coefficient Kᵧa already includes wetted area. Its correlation is extrapolated for this acid.'],
  ['Contact height', 'Transfer units describe the separation across the packed bed.',
    'Nₒɢ = ∫ dy / (y − y*)     ·     Hₒɢ,eff = Z / Nₒɢ',
    'Integrate from outlet to inlet water mole fraction using local equilibrium along the case. The solver accumulates transfer units over axial steps. Z is packed height in metres, Nₒɢ is dimensionless, and the effective transfer-unit height is in metres.'],
  ['Energy and pressure', 'The cooler removes energy from the return liquid. Pressure falls as gas moves upward through the packing.',
    'Q̇cool = ṁreturn (hbefore − hafter)     ·     ΔP = Pbase − Ptop',
    'With mass flow in kg/s and specific enthalpy in J/kg, positive cooler duty is heat removed in watts. The difference between absolute endpoint pressures gives the packed-bed pressure drop in Pa. The model uses a common local phase temperature.'],
  ['Overall and packed height','The shell contains the packed bed plus space outside the bed.',
    'Hcolumn = Zpacked + Hunpacked     ·     packed fraction = Zpacked / Hcolumn',
    'All heights are in metres. Set the total internal height and packed bed height separately. Transfer and packed-bed pressure drop are calculated across Zpacked. The profile slider selects a measurement location within the packing.'],
  ['Component balances and recycle','At steady state you can check water and sulfuric acid independently around the tower and loop.',
    'F(1 − wF) + W = Q(1 − wB)     ·     FwF = QwB',
    'F and Q are fresh and purge solution mass flows, wF and wB their acid mass fractions, and W is net water absorbed from the gas. Use the same mass-flow units throughout. Recycle stays inside this boundary.'],
  ['Countercurrent contact','Gas and liquid enter at opposite ends of the bed.',
    'y(0) = yin     ·     w(Z) = wM',
    'Measure z upward from the bottom of the packing. Gas feed fixes the inlet water mole fraction at zero height. Mixed acid fixes the acid mass fraction at the top of the packing, z = Z.'],
  ['Column geometry', 'Diameter sets the area available for gas flow. Packed height sets the length of the contact region.',
    'A = πD² / 4     ·     Vpacked = AZ     ·     uɢ = Qɢ / A',
    'D is the internal diameter and Z is the packed height, both in metres. A is the empty cross-sectional area in m². Vpacked is the bulk bed volume in m³, including void space. Qɢ is the local gas volumetric flow in m³/s and uɢ is superficial velocity in m/s. At fixed Qɢ and Z, doubling D quadruples the area and reduces uɢ to one quarter.'],
  ['Degrees of freedom', 'Count the independent specifications needed to determine the unknowns for a chosen boundary.',
    'Degrees of freedom = unknowns − independent equations',
    'Consider the sump splitter with known bottom flow B and composition. The recycle R and purge Q have the same composition as B. Two unknown flow rates and one independent balance, B = R + Q, leave one degree of freedom. Specifying the purge fraction f = Q/B closes the splitter: Q = fB and R = (1 − f)B. For B = 100 kg/h and f = 0.05, Q = 5 kg/h and R = 95 kg/h. The component balances give no additional independent equation at this ideal split. This count applies to the splitter.']
];
function theoryCards() {
  return '<div class="grid" style="align-items:start">'+lesson.map(([name,idea,equation,meaning]) =>
    '<article style="padding:0"><details style="padding:0;border:0"><summary style="cursor:pointer;padding:1rem"><strong>'+esc(name)+'</strong><span style="display:block;margin-top:.5rem">'+esc(idea)+'</span></summary>'+
    '<div style="padding:0 1rem 1rem"><p><b>Equation</b><br><code style="white-space:normal">'+esc(equation)+'</code></p><p>'+esc(meaning)+'</p></div></details></article>'
  ).join('')+'</div>';
}
const log=[['Original MUSE plan','ChatGPT critique 1','Keep the countercurrent diagram and linked profiles. Revisit the saturation calculation, ppm basis and mixed-acid inlet.'],['Revised MUSE plan','ChatGPT critique 2','Keep the single-section scope. Specify mixer energy, transfer-unit integration and limits of the mass-transfer correlation.'],['Worked-case review','ChatGPT recommendation','Use the idealized absorber as a software check. A chlorine-specific reference case needs its own balances, properties and verification.'],['Implementation baseline','Repository evidence','The inherited repository contains a Python model, chlorine-specific case, notebook builder and verification suite. The earlier hypothetical case and the repository case are distinct.'],['Redesign','Sarah · course decisions','Adopt the dark theme, three stream tours, secondary neutralization branch and strict 150 mg/kg criterion.'],['Implementation check','ChatGPT · current revision','Updated the model threshold and added boundary tests. Rebuilt the reference case and generated source listings. Independent fresh-agent approval has not been recorded.']];
const transcript=[
 ['00:00','Wet chlorine enters below the packing. Gas moves upward while concentrated sulfuric acid flows down.'],
 ['00:10','At the gas inlet, the reference temperature is 15 degrees Celsius and the pressure is 125 kilopascals absolute. Mixed acid enters the top at 20 degrees Celsius.'],
 ['00:22','Water transfers into the descending acid film. At the overhead outlet, compare predicted moisture with the course target of less than 150 milligrams per kilogram.'],
 ['00:35','Acid leaves the sump. The return passes through a cooler and mixes with fresh acid. A separate purge goes to neutralization before waste handling.']
];
function code(){main.innerHTML=title('Inside the model','Select a function to read its purpose. The full annotated Python listing opens on a separate page.')+'<div class="row">'+link('lab/source.html','Full annotated model')+link('export/chlorine-drying-tower.html','Open coded simulator')+'</div><div class="section grid"><article><h3>Worked trace</h3><p>Inlet saturation → local equilibrium → column integration → recycle balance → outlet check.</p>'+link('worked_reference_case.pdf','Worked case PDF')+'</article><article><h3>Three failure classes</h3><p>InfeasibleStreamBalance flags inconsistent flows. PropertyOutsideRange flags a property outside its supported domain. SolverDidNotConverge flags an unresolved numerical solution.</p></article></div><section class="section panel"><h2>Function guide</h2><label>Choose a function<select id="func">'+Object.keys(DATA.functions).map(k=>'<option>'+k+'</option>').join('')+'</select></label><p id="purpose"></p><pre id="snippet"></pre><details><summary>All function summaries</summary>'+Object.entries(DATA.functions).map(([k,[d]])=>'<p><b>'+k+'</b> · '+esc(d.split('\n')[0])+'</p>').join('')+'</details></section>';function show(){const [d,s]=DATA.functions[$('func').value];$('purpose').textContent=d;$('snippet').textContent=s.split('\n').filter(l=>!l.trim().startsWith('#')).slice(0,8).join('\n')};$('func').onchange=show;show()}
function render(){
let [page,qs]=(location.hash.slice(1)||'overview').split('?');if(!pages[page])page='overview';
document.querySelector('nav').innerHTML=Object.entries(pages).map(([k,v])=>'<a href="#'+k+'" '+(page===k?'aria-current="page"':'')+'>'+v+'</a>').join('');
if(page==='overview')overview();
if(page==='simulator'){if(qs){const q=new URLSearchParams(qs);mode=q.get('mode')==='Geometry'?'Geometry':'Process';for(const [k,v] of Object.entries(DATA.grid[mode]))params[mode][k]=v.find(x=>String(x)===q.get(k))??defaults[mode][k];if(mode==='Geometry'){const h=Number(q.get('columnHeight'));columnHeight=Number.isFinite(h)&&h>=params.Geometry.Z_m?h:defaultColumnHeight}point=Math.max(0,Math.min(50,parseInt(q.get('point'))||0));if(mode==='Process'){clearInlets();const v=Object.fromEntries(Object.keys(inletFields).map(k=>[k,Number(q.get(k))]));if(Object.entries(v).every(([k,x])=>q.has(k)&&x>=inletFields[k][1]&&x<=inletFields[k][2])){calculateInlets(v);return}}}simulator()}
if(page==='industry')main.innerHTML=title('Industry context','From wet cell gas to a dried product stream.')+cards([['Why chlorine is dried','Wet chlorine from chlor-alkali production is cooled before drying. Moisture control matters to downstream equipment and materials selection.'],['Where chlorine goes','Chlorine is used to make sodium hypochlorite bleach and chemical intermediates, including precursors to PVC.'],['Why circulate acid?','A recirculating liquid wets the packing. Fresh acid and a purge maintain the steady-state acid and water inventories.'],['Spent acid treatment','In this course flowsheet, the purge goes to neutralization, then the neutralized wastewater goes to treatment. The treatment stage lies outside the modeled tower and recycle balances.']])+'<div class="drawing panel section">'+diagram('Acid',2)+'</div>';
if(page==='theory')main.innerHTML=title('Theory','Select a topic to see its equations, symbols, and connection to the simulator.')+theoryCards();
if(page==='workflow')main.innerHTML=title('AI workflow','Decision history reconstructed from the supplied review recap and the repository. Entries distinguish recommendations, course decisions and implementation evidence.')+link('lab/ai-workflow.pptx','AI process & tools · PowerPoint')+'<div class="grid section">'+log.map(([a,b,c])=>'<article><span class="pill">'+b+'</span><h3>'+a+'</h3><p>'+c+'</p></article>').join('')+'</div>';
if(page==='media')main.innerHTML=title('Video & slides','Follow the streams through the reference case, then revisit a step using the transcript.')+'<video controls preload="metadata" poster="lab/poster.png"><source src="lab/walkthrough.mp4" type="video/mp4"><track default kind="captions" srclang="en" label="English" src="lab/captions.vtt"></video><div class="row section">'+link('lab/process.pptx','Process walkthrough · PowerPoint')+link('lab/ai-workflow.pptx','AI process & tools · PowerPoint')+'</div><section class="panel section"><h2>Transcript</h2>'+transcript.map(([t,p])=>'<p><button data-time="'+t+'">'+t+'</button> '+p+'</p>').join('')+'</section>';
if(page==='media')main.querySelectorAll('[data-time]').forEach(b=>b.onclick=()=>{const v=main.querySelector('video');v.currentTime=Number(b.dataset.time.slice(3));v.play()});
if(page==='code')code();
if(page==='references')main.innerHTML=title('References & assumptions','The case is a classroom prediction. Several transport properties and packing parameters rely on teaching assumptions.')+'<div class="row">'+link('worked_reference_case.pdf','Worked case · PDF')+link('worked_reference_case.json','Full precision · JSON')+link('export/chlorine-drying-tower-static.html','Read-only notebook')+'</div><div class="grid section">'+DATA.status.map(([n,s,d])=>'<article><span class="pill">'+esc(s)+'</span><h3>'+esc(n)+'</h3><p>'+esc(d)+'</p></article>').join('')+'</div><article class="section"><h3>Source register</h3><p><a href="https://www.techim.fr/PDF/PPRS-GS-001-ENG_rev7_Plastic_Pall_Ring_spec.pdf">TECHIM plastic Pall rings</a> · 38 and 50 mm ring area, void fraction and packing factor. Both use the inherited polypropylene wetting assumption.</p><p>Additional source details and correlation limits are in the References tab of the read-only notebook.</p><p><a href="https://www.fao.org/fileadmin/user_upload/jecfa_additives/docs/Monograph1/Additive-126.pdf">JECFA chlorine monograph</a> · 150 mg/kg moisture specification for liquid chlorine. The course applies a strict limit to the outlet gas.</p><p><a href="https://www.eurochlor.org/wp-content/uploads/2019/04/CAK_BREF_102014.pdf">European Commission chlor-alkali BREF</a> · Industrial context.</p><p><a href="https://www.hilgenberg-gmbh.de/en/products/packing/raschig-rings">Hilgenberg glass Raschig rings</a> · Third material shown qualitatively. Numerical wetting and hydraulic inputs require verification for this service.</p><a href="https://github.com/wesselss2028/Separations">Original repository</a></article>';
window.scrollTo(0,0)}
window.addEventListener('hashchange',render);render();
