// Both absorber views share input, status and profile rendering.
const referenceCase=DATA.cases.find(([mode,p])=>mode==='Process'&&p.T_g_in_C===15&&p.R_LG===8)[2];
const packedInitial={gas:5000,wet:100,temp:15,pressure:125,strength:98,
  fresh:referenceCase.flows.fresh,recycle:referenceCase.flows.recycle,
  shell:4,diam:.8,bed:1,packing:'raschig_25_ceramic'};
const packed={...packedInitial};
const packings={raschig_25_ceramic:'25 mm ceramic rings',pall_25_pp:'25 mm PP Pall rings',pall_38_pp:'38 mm PP Pall rings',pall_50_pp:'50 mm PP Pall rings'};
let paused=window.matchMedia('(prefers-reduced-motion: reduce)').matches;
let worker=null,busy=false,queued=null,revision=0;
const display=v=>Number(v).toLocaleString('en-US',{maximumSignificantDigits:4});
function dryness(value){
 const gap=DATA.threshold-value;
 const state=gap===0?'At limit':gap>0?'✓ Meets spec':'✕ Above spec';
 return '<span class="dry '+(gap>0?'pass':'miss')+'"><b>'+state+'</b> · '+(gap===0?'requires <150 mg/kg':display(Math.abs(gap))+' mg/kg '+(gap>0?'below':'above')+' limit')+'</span>';
}
function profile(title,unit,values,positions,isTray,color,log=false){
 const lo=Math.min(...values),hi=Math.max(...values),scale=log?Math.log10:v=>v;
 const elevation=!isTray||elevationAxis;
 const x=i=>elevation?49+145*positions[i]/(isTray?tray.shell:packed.shell):49+145*(positions[i]-positions[0])/(positions.at(-1)-positions[0]||1);
 const y=v=>hi===lo?54:85-63*(scale(v)-scale(lo))/(scale(hi)-scale(lo));
 const points=values.map((v,i)=>x(i)+','+y(v)).join(' ');
 const ticks=positions.map((p,i)=>((isTray&&!elevation&&positions.length<=8)||i===0||i===positions.length-1)?'<text text-anchor="middle" x="'+x(i)+'" y="102">'+display(p)+'</text>':'').join('');
 return '<section class="mini"><h3>'+title+'</h3><small>'+unit+'</small><svg viewBox="0 0 209 126" aria-label="'+title+' by '+(elevation?'shell elevation':isTray?'tray number':'packed height')+'"><path d="M49 22H194M49 54H194M49 85H194" stroke="#e1e7df" fill="none"/><text x="1" y="25">'+display(hi)+'</text>'+(hi===lo?'':'<text x="1" y="87">'+display(lo)+'</text>')+'<polyline points="'+points+'" fill="none" stroke="'+color+'" stroke-width="2"/>'+(isTray?values.map((v,i)=>'<circle cx="'+x(i)+'" cy="'+y(v)+'" r="2.3" fill="'+color+'"/>').join(''):'')+ticks+'<text x="116" text-anchor="middle" y="122">'+(elevation?'Elevation from base (m)':isTray?'Tray number':'Packed height (m)')+'</text></svg></section>';
}
function tower(isTray,x,r,n){
 const internals=isTray?Array.from({length:n},(_,i)=>{
 const y=115+188*(i-(n-1)/2)*x.spacing/x.shell;
 const band=Math.min(16,188*x.spacing/x.shell);
 return '<g class="stagepick" role="button" tabindex="0" data-stage="'+(i+1)+'" aria-label="Inspect tray '+(i+1)+'"><rect x="80" y="'+(y-band)+'" width="76" height="'+band+'" fill="'+(inspectedTray===i+1?'#d9bce9':'transparent')+'"/><path d="M85 '+y+'h64v7" stroke="#994520" fill="none"/>'+txt(106,y-2,String(i+1))+
 '<circle class="bubble" cx="95" cy="'+(y-2)+'" r="2.6" fill="#217746"/><circle class="bubble delay" cx="101" cy="'+(y-4)+'" r="2" fill="#2484a4"/></g>'}).join(''):
 '<rect x="85" y="'+(115-94*x.bed/x.shell)+'" width="66" height="'+(188*x.bed/x.shell)+'" fill="url(#tower-packing)" stroke="#8596a4"/>';
 const scale=Math.min(188/x.shell,86/x.diam);
 const transform='translate(119 115) scale('+x.diam*scale/86+' '+x.shell*scale/188+') translate(-119 -115)';
 const mixed=isTray?100/(1+r.xt):100*r.w_acid.at(-1),bottom=isTray?r.strengths.at(-1):100*r.w_acid[0];
 return '<svg class="tower" viewBox="0 0 290 233" role="img" aria-label="Gas rises; water transfers into descending acid"><defs>'+equipmentDefs('tower')+'</defs><g transform="'+transform+'">'+vesselShell('tower',76,21,86,188)+'<path d="M85 40h68" stroke="#657888" stroke-dasharray="3 2"/><path d="M95 52h56m-48 0v5m12-5v5m12-5v5m12-5v5" stroke="#a04c28"/>'+internals+
 '<path class="trace" d="M17 193H94V15H45" stroke="#207649"/><path class="trace" d="M19 200H90V128H110" stroke="#2086ae"/><path class="trace" d="M110 128H145V206H194" stroke="#76489a"/><path class="trace" d="M243 47H154V200H195" stroke="#a24f28"/></g>'+
 txt(12,14,'Dry gas ↑')+txt(4,222,'Wet gas ↑')+txt(175,33,'Mixed acid ↓')+txt(177,68,display(mixed)+' wt%')+txt(178,183,'Bottom acid')+txt(188,223,display(bottom)+' wt%')+'</svg><small class="flowkey">Green: chlorine · Blue: vapor · Purple: absorbed water · Rust: acid</small>';
}
function packedMoistureChart(values, elevations, title, logarithmic, color){
 const ppm=values.map(value=>value*1e6);
 const data=ppm.map(value=>logarithmic?Math.log10(Math.max(value,Number.MIN_VALUE)):value);
 const min=Math.min(...data),max=Math.max(...data);
 const padding=(max-min)*.06 || Math.max(Math.abs(max)*.05,.000001);
 const low=logarithmic?Math.floor(min):Math.max(0,min-padding);
 const high=logarithmic?Math.max(Math.ceil(max),low+1):max+padding;
 const divisions=logarithmic?Math.min(6,high-low):4;
 const first=elevations[0],last=elevations.at(-1);
 const x=z=>64+310*(z-first)/(last-first||1);
 const y=value=>126-102*(value-low)/(high-low||1);
 const format=value=>Number(value.toPrecision(5)).toString();
 const ticks=Array.from({length:divisions+1},(_,i)=>{
   const fraction=i/divisions;
   const raw=low+(high-low)*fraction;
   const tick=logarithmic?Math.round(raw):raw;
   return '<path d="M64 '+y(tick)+'H374" stroke="#dce5eb"/><text x="58" y="'+(y(tick)+4)+'" text-anchor="end">'+
     (logarithmic?'10<tspan baseline-shift="super" font-size="9">'+tick+'</tspan>':format(tick))+'</text>';
 }).join('');
 const elevationTicks=[first,(first+last)/2,last].map(z=>
   '<path d="M'+x(z)+' 126v4" stroke="#718391"/><text x="'+x(z)+'" y="145" text-anchor="middle">'+format(z)+'</text>').join('');
 const points=data.map((value,i)=>x(elevations[i])+','+y(value)).join(' ');
 return '<section class="packed-moisture-chart"><h3>'+title+'</h3><small>ppm by mole · '+(logarithmic?'log scale':'linear scale')+'</small>'+
   '<svg viewBox="0 0 396 170" role="img" aria-label="'+title+' versus elevation from base">'+ticks+
   '<path d="M64 24V126H374" fill="none" stroke="#718391"/>'+elevationTicks+
   '<polyline points="'+points+'" fill="none" stroke="'+color+'" stroke-width="2.5"/>'+
   '<text x="219" y="165" text-anchor="middle">Elevation from base (m)</text></svg></section>';
}
function moisturePlot(r,x){
 const elevations=r.z_m.map(z=>z+(x.shell-x.bed)/2);
 return packedMoistureChart(r.y_w,elevations,'Actual gas moisture',true,'#1681a1')+
   packedMoistureChart(r.y_star,elevations,'Equilibrium moisture',false,'#a24f28');
}
function notice(message){const el=document.getElementById('ws-result');if(el)el.innerHTML='<p class="panel" role="status">'+message+'</p>'}
let inspectedTray=0, elevationAxis=false, fitStages=false;
function trayGeometry(x,n){
 const span=(n-1)*x.spacing, clearance=(x.shell-span)/2;
 const scale=Math.min(245/x.shell,105/x.diam);
 const width=x.diam*scale,height=x.shell*scale,left=100-width/2,top=15;
 const area=Math.PI*x.diam**2/4;
 return '<details open><summary>Tray geometry</summary><svg style="max-height:190px;width:100%" viewBox="0 0 350 280" role="img" aria-label="Scaled shell and tray elevations"><rect x="'+left+'" y="'+top+'" width="'+width+'" height="'+height+'" rx="4" fill="#edf4ef" stroke="#537466"/>'+Array.from({length:n},(_,i)=>{const y=top+(clearance+i*x.spacing)*scale;return '<path d="M'+left+' '+y+'h'+width+'" stroke="#a4512e"><title>Tray '+(i+1)+'</title></path>'}).join('')+txt(168,48,'Shell '+display(x.shell)+' m')+txt(168,80,'Diameter '+display(x.diam)+' m')+txt(168,112,'Tray span '+display(span)+' m')+txt(168,144,'Spacing '+display(x.spacing)+' m')+'</svg><small>Trays centered for display. Cross-section '+display(area)+' m² · Dry gas mass flux '+display(x.gas/area)+' kg/(m²·h). At fixed ideal-stage count, vessel dimensions affect fit and loading; composition follows the stage balances.</small></details>';
}
function comparison(isTray, ppm, absorbed){
 const baseline = isTray ? trayCase(trayDefaults, trayDefaults.stages) : referenceCase;
 const baseMoisture = isTray ? 1e6*baseline.out/(1+baseline.out) : baseline.ppm_mass_out;
 const baseAbsorbed = isTray ? baseline.transferred : baseline.W_trans_kg_h;
 const delta = value => (value > 0 ? '+' : '') + display(value);
 return '<section class="compare"><h3>Compared with the reference case</h3><p>Outlet moisture <b>'+delta(ppm-baseMoisture)+' mg/kg</b> · Water absorbed <b>'+delta(absorbed-baseAbsorbed)+' kg/h</b></p></section>';
}
function drawCase(isTray,x,r,n){
 if(isTray&&inspectedTray>n)inspectedTray=0;
 const positions=isTray?r.strengths.map((_,i)=>elevationAxis?(x.shell+(n-1)*x.spacing)/2-i*x.spacing:i+1):r.z_m.map(z=>z+(x.shell-x.bed)/2);
 const gas=isTray?r.strengths.map((_,i)=>{const y=r.steps[2*i+1][1];return 1e6*y/(1+y)}):r.y_w.map(y=>1e6*y);
 const drive=isTray?r.strengths.map((_,i)=>r.steps[2*i+2][1]-r.steps[2*i+1][1]):r.driving_force_ppm;
 const ppm=isTray?1e6*r.out/(1+r.out):r.ppm_mass_out;
 const el=document.getElementById('ws-result');if(!el)return;
 el.innerHTML='<div class="statusbar" role="status"><b>Outlet moisture · '+display(ppm)+' mg/kg</b><span>Course target &lt;150 mg water/kg wet gas</span>'+dryness(ppm)+'<span>'+display(isTray?r.transferred:r.W_trans_kg_h)+' kg/h water absorbed</span></div>'+
 '<div class="pair"><section class="panel"><div class="row"><h2>'+ (isTray?'Tray section':'Packed section')+'</h2><button id="motion">'+(paused?'Play flow':'Pause flow')+'</button></div>'+tower(isTray,x,r,n)+'</section><section class="panel"><h2>'+(isTray?'McCabe–Thiele stepping':'Moisture through the bed')+'</h2>'+(isTray?'<label>Inspect stage <select id="inspect-stage"><option value="0">All '+n+' stages</option>'+r.stages.map((_,i)=>'<option value="'+(i+1)+'" '+(inspectedTray===i+1?'selected':'')+'>Tray '+(i+1)+'</option>').join('')+'</select></label><div id="stage-plot">'+stepsPlot(r,inspectedTray)+'</div>':moisturePlot(r,x))+(isTray?'<p class="plotnote">Green shows passing streams from the stage balance. Rust shows gas in equilibrium with the liquid. Each step is one ideal, isothermal tray. Tray 1 is at the top.</p>'+trayBars(r,x): '')+'</section></div>'+
 (isTray?'<label>Profile horizontal axis <select id="profile-axis"><option>Tray number</option><option '+(elevationAxis?'selected':'')+'>Elevation from base (m)</option></select></label>':'')+'<div class="profiles">'+profile('Gas moisture',isTray?'Leaving gas · mg/kg':'Gas · ppm by mole',gas,positions,isTray,'#167d9d')+
 profile(isTray?'Contact driving force':'Local driving force',isTray?'Y entering − Y* · kg/kg':'y − y* · ppm by mole',drive,positions,isTray,'#784999')+
 profile('Acid strength','Liquid · wt% acid',isTray?r.strengths:r.w_acid.map(v=>100*v),positions,isTray,'#a4512e')+
 profile('Temperature',isTray?'Isothermal assumption · °C':'Model temperature · °C',isTray?positions.map(()=>x.temp):r.T_C,positions,isTray,'#20784f')+'</div>'+
 '<small>'+(isTray?'Tray 1 is at the top. '+n+' ideal stages. '+((n-1)*x.spacing>=x.shell?'Tray span leaves no room for both end sections.':'Unoccupied shell height: '+display(x.shell-(n-1)*x.spacing)+' m.'):'Profiles show the bed centered in the shell. 0 m is the vessel base. Unpacked shell height: '+display(x.shell-x.bed)+' m. Pressure drop: '+display(r.delta_P_Pa)+' Pa. Cooler duty: '+display(r.Q_cool_W/1000)+' kW.')+' Cross-section: '+display(Math.PI*x.diam*x.diam/4)+' m².</small>';
 el.querySelector('.statusbar').insertAdjacentHTML('afterend',comparison(isTray,ppm,isTray?r.transferred:r.W_trans_kg_h));
 el.insertAdjacentHTML('beforeend',streamDiagram(isTray,x,r));
 if(isTray){document.getElementById('profile-axis').onchange=e=>{elevationAxis=e.target.selectedIndex===1;drawCase(true,x,r,n)};el.insertAdjacentHTML('beforeend',trayGeometry(x,n));function selectTray(number,focus){
 inspectedTray=number;
 drawCase(true,x,r,n);
 document.querySelector(focus)?.focus({preventScroll:true});
 }
 document.getElementById('inspect-stage').onchange=e=>selectTray(Number(e.target.value),'#inspect-stage');
 el.querySelectorAll('[data-stage]').forEach(node=>{
 const select=()=>selectTray(Number(node.dataset.stage),node.tagName.toLowerCase()+'[data-stage="'+node.dataset.stage+'"]');
 node.onclick=select;
 if(node.classList.contains('stagepick'))node.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();select()}};
 });
 }
 delete el.dataset.pending;
 el.classList.toggle('paused',paused);
 document.getElementById('motion').onclick=e=>{paused=!paused;el.classList.toggle('paused',paused);e.target.textContent=paused?'Play flow':'Pause flow'};
}
const recentPacked = new Map();
function packedKey(x){
 const {shell, ...solverInputs} = x;
 return JSON.stringify(solverInputs);
}
function sendPacked(){
 if(busy||!queued)return;
 if(!worker)worker=new Worker('../lab/inlet-worker.js');
 const job=queued;queued=null;busy=true;
 function finish(data){busy=false;if(data.result){recentPacked.set(job.key,data.result);if(recentPacked.size>16)recentPacked.delete(recentPacked.keys().next().value)}if(location.hash==='#packed'&&revision===job.version){
 if(data.result)drawCase(false,job.x,data.result);else notice('Packed case unavailable. '+String(data.error||'Check the inputs or connection.').replace(/[<>&]/g,''))}
 sendPacked()}
 worker.onmessage=e=>finish(e.data);worker.onerror=()=>{worker.terminate();worker=null;finish({error:'Could not load the packed model. Check your connection and edit a setpoint to retry.'})};
 const x=job.x;const pv=.61121*Math.exp((18.678-x.temp/234.5)*x.temp/(257.14+x.temp))*x.wet/100;
 worker.postMessage({wet:x.gas*(1+18.015/70.906*pv/(x.pressure-pv)),humidity:x.wet,temperature:x.temp,pressure:x.pressure,strength:x.strength,fresh:x.fresh,recycle:x.recycle,Z_m:x.bed,D_m:x.diam,packing:x.packing});
}
function refresh(isTray){
 const form=document.getElementById('ws-inputs');revision++;queued=null;
 if(!form.checkValidity()){const bad=form.querySelector(':invalid');notice(bad.labels[0].textContent+' requires a value from '+bad.min+' to '+bad.max+'.');return}
 const x=isTray?tray:packed;
 for(const [k,v] of new FormData(form))if(k!=='mode')x[k]=k==='packing'?v:Number(v);
 if(!isTray&&x.shell<x.bed){notice('Packed height exceeds shell height. Adjust either height to calculate this case.');return}
 if(isTray){
 const fitted=Math.min(12,Math.ceil(x.shell/x.spacing));
 const fits=n=>(n-1)*x.spacing<x.shell;
 if(!design&&!fitStages&&!fits(x.stages)){notice('Trays do not fit. The tray span is '+display((x.stages-1)*x.spacing)+' m in a '+display(x.shell)+' m shell. Reduce the stage count or spacing, or increase shell height.');return}
 for(let n=design?1:fitStages?fitted:x.stages;n<=12&&fits(n);n++){const r=trayCase(x,n);if(!r){notice('No absorption solution within the model’s liquid-property range.');return}if(!design||1e6*r.out/(1+r.out)<x.target){drawCase(true,x,r,n);return}}
 notice('The selected target is not reached by the ideal stages that fit this shell (maximum 12).');return}
 if(Object.keys(packedInitial).every(k=>k==='shell'||x[k]===packedInitial[k])){drawCase(false,x,referenceCase);return}
 const key=packedKey(x);
 if(recentPacked.has(key)){drawCase(false,x,recentPacked.get(key));return}
 const last=document.querySelector('#ws-result .statusbar');
 if(last){
   last.parentElement.dataset.pending='true';
   last.innerHTML='<b>Updating packed-bed model…</b><span>Diagram and profiles show the previous solved case.</span>';
 }else notice('Calculating… Updating packed-bed profiles and outlet moisture.');
 queued={version:revision,x:{...x},key};sendPacked();
}
function lab(isTray){
 if(!isTray&&!worker){try{worker=new Worker('../lab/inlet-worker.js');worker.onerror=()=>{worker.terminate();worker=null}}catch{worker=null}}
 const x=isTray?tray:packed, defs=Object.fromEntries(fields.map(([k,...v])=>[k,v]));
 function input(k){
 if(k==='packing')return '<label>Packing type<select name="packing">'+Object.entries(packings).map(([key,label])=>'<option value="'+key+'" '+(key===x.packing?'selected':'')+'>'+label+'</option>').join('')+'</select></label>';
 const [label,min,max]=defs[k]||['Packed height (m)',.4,3];
 return '<label>'+label+'<input type="number" name="'+k+'" value="'+x[k]+'" min="'+(!isTray&&k==='recycle'?1:min)+'" max="'+max+'" step="'+(k==='stages'?1:'any')+'" required></label>';
 }
 const groups=[['Gas feed',['gas','wet','temp','pressure']],['Acid loop',['fresh','strength','recycle']],['Geometry',isTray?['shell','diam','spacing',...(design?['target']:fitStages?[]:['stages'])]:['shell','diam','bed','packing']]];
 const experiments=isTray?
 [['4 ideal stages','stages',4],['Remove one tray','stages',3],['Fit trays to shell','fit',0]]:
 [['1 m bed','bed',1],['Halve the bed','bed',0.5],['Raise shell to 6 m','shell',6]];
 view.innerHTML='<section class="lab-banner"><small>Interactive process simulator</small><h1>'+(isTray?'Tray absorber':'Packed absorber')+'</h1><p>'+(isTray?'Change the stage count and follow water from the feed to each equilibrium stage.':'Explore how packing and contact height shape the outlet moisture.')+'</p></section><section class="launch"><div><h2>Run an experiment</h2><small>Each experiment starts from the reference case.</small></div><div class="run-buttons">'+experiments.map(([label],i)=>'<button type="button" data-run="'+i+'">'+label+'</button>').join('')+'</div></section><div class="workspace"><form class="panel" id="ws-inputs"><h2>Operating conditions</h2>'+
 '<div class="case-tools"><button type="button" id="case-reset">Reset to '+(isTray?'four-stage':'reference')+' case</button><button type="button" id="case-link">Copy case link</button></div>'+(isTray?'<label>Calculation<select name="mode"><option value="out">Predict outlet</option><option value="geometry" '+(fitStages?'selected':'')+'>Use stages that fit shell</option><option value="count" '+(design?'selected':'')+'>Find ideal stages</option></select></label>':'')+
 groups.map(([title,keys])=>'<details><summary>'+title+'</summary><div class="controls">'+keys.map(input).join('')+'</div>'+(title==='Geometry'?'<p class="groupnote">'+(isTray?'At fixed stage count, spacing changes elevation and diameter changes loading. Fit mode sets stage count from shell height and spacing.':'Shell height sets bed elevation. Packed height sets contact length. Diameter changes gas loading.')+'</p>':'')+'</details>').join('')+'</form><div id="ws-result"></div></div>'+
 '<details><summary>Model assumptions and detailed tools</summary><p>'+(isTray?'Isothermal ideal stages use the packed model’s EPA Table 1a approximation for water equilibrium. Total solution vapour pressure approximates water partial pressure. Tray efficiency and hydraulic capacity are outside this model. X and Y are solute-free mass ratios. Use stages that fit shell fills available spacing with up to 12 ideal stages and splits remaining clearance between the ends.':'The packed column uses the existing Python model and solved reference case. Adjusted inputs require the browser Python runtime. Shell height describes the vessel; transfer is calculated over the packed height.')+' The course dryness specification is strictly below 150 mg water/kg wet outlet gas. <a href="../#simulator">Original detailed simulator</a>.</p></details>';
 document.querySelectorAll('[data-run]').forEach(button=>{
 button.onclick=()=>{
 const [,key,value]=experiments[Number(button.dataset.run)];
 Object.assign(x,isTray?trayDefaults:packedInitial);
 if(isTray){design=false;fitStages=key==='fit';inspectedTray=0;elevationAxis=false}
 if(key!=='fit')x[key]=value;
 lab(isTray);
 };
 });
 const form=document.getElementById('ws-inputs');form.onsubmit=e=>e.preventDefault();
 form.oninput=e=>{if(e.target.name==='mode'){fitStages=e.target.value==='geometry';design=e.target.value==='count';lab(true)}else refresh(isTray)};
 document.getElementById('case-reset').onclick=()=>{
 Object.assign(x,isTray?trayDefaults:packedInitial);
 if(isTray){design=false;fitStages=false;inspectedTray=0;elevationAxis=false}
 lab(isTray);
 };
 document.getElementById('case-link').onclick=async e=>{
 if(!form.reportValidity())return;
 const url=new URL(location.href);
 url.search=new URLSearchParams({...x,case:isTray?'tray':'packed',mode:fitStages?'geometry':design?'count':'out',inspect:inspectedTray,axis:elevationAxis?'height':'stage'});
 try{await navigator.clipboard.writeText(url.href);e.target.textContent='Case link copied'}catch{window.prompt('Copy this case link',url.href)}
 };
 refresh(isTray);
}

function restoreSharedCase(){
 const params=new URLSearchParams(location.search);
 const kind=params.get('case');
 if(!['packed','tray'].includes(kind)||location.hash!=='#'+kind)return;
 const isTray=kind==='tray', destination=isTray?tray:packed;
 for(const key of Object.keys(destination)){
   if(!params.has(key))continue;
   if(key==='packing'){
     if(Object.hasOwn(packings,params.get(key)))destination[key]=params.get(key);
     continue;
   }
   const bounds=fields.find(field=>field[0]===key)||['bed','Packed height',.4,3];
   const value=Number(params.get(key));
   if(Number.isFinite(value)&&value>=bounds[2]&&value<=bounds[3]&&(key!=='stages'||Number.isInteger(value)))destination[key]=value;
 }
 if(isTray){
   design=params.get('mode')==='count';
   fitStages=params.get('mode')==='geometry';
   const stage=Number(params.get('inspect'));
   inspectedTray=Number.isInteger(stage)&&stage>=0&&stage<=12?stage:0;
   elevationAxis=params.get('axis')==='height';
 }
}
restoreSharedCase();
