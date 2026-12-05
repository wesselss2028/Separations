// Shared equipment artwork for the simulator cutaways.
function equipmentDefs(id) {
  return `<linearGradient id="${id}-steel"><stop stop-color="#94a6b5"/><stop offset=".35" stop-color="#f4f7fa"/><stop offset=".7" stop-color="#d1dce5"/><stop offset="1" stop-color="#93a5b6"/></linearGradient>
  <pattern id="${id}-packing" width="9" height="9" patternUnits="userSpaceOnUse"><rect width="9" height="9" fill="#e2e9ef"/><path d="M0 0l9 9M0 9l9-9" stroke="#98a9b6" stroke-width=".7"/></pattern>`;
}
function vesselShell(id, x, y, width, height) {
  const bottom = y + height;
  return `<g stroke="#516474" stroke-width="1.1"><path d="M${x+width*.18} ${bottom-5}v12h8v-12M${x+width*.72} ${bottom-5}v12h8v-12" fill="#9caebd"/>
  <rect x="${x}" y="${y}" width="${width}" height="${height}" rx="${Math.min(width*.28,18)}" fill="url(#${id}-steel)"/>
  <path d="M${x} ${y+17}h${width}M${x} ${bottom-17}h${width}" fill="none"/></g>`;
}
function acidCooler(id, x, y) {
  return `<g transform="translate(${x} ${y})" stroke="#516474"><rect x="-34" y="-15" width="68" height="30" rx="11" fill="url(#${id}-steel)"/>
  <path d="M-24 -8H20q5 0 5 4t-5 4h-40q-5 0-5 4t5 4h44" fill="none" stroke="#3976a2" stroke-width="1.8"/></g>`;
}

// Gas flow uses dry chlorine as the conserved carrier. Acid flows are total solution.
function streamDiagram(isTray, x, r) {
  const absorbed = isTray ? r.transferred : r.flows.absorbed;
  const inletWater = isTray ? x.gas * r.inlet : r.flows.waterIn;
  const outletWater = isTray ? x.gas * r.out : r.flows.waterOut;
  const mixed = isTray ? x.fresh + x.recycle : r.flows.mixed;
  const bottom = isTray ? mixed + absorbed : r.flows.bottom;
  const purge = isTray ? bottom - x.recycle : r.flows.purge;
  const bottomStrength = isTray ? r.strengths.at(-1) : 100 * r.w_acid[0];
  const topStrength = isTray ? 100 / (1 + r.xt) : 100 * r.w_acid.at(-1);
  const line = (kind, d) => '<path d="'+d+'" fill="none" stroke="'+streams[kind][1]+'" stroke-width="3" marker-end="url(#flow-'+kind+')"/>';
  const label = (x,y,title,value) => txt(x,y,title)+txt(x,y+18,value);
  const rate = value => display(value)+' kg/h';
  const markers = Object.entries(streams).map(([key,[,color]]) =>
    '<marker id="flow-'+key+'" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="3" markerHeight="3" orient="auto"><path fill="'+color+'" d="M0 0L10 5L0 10Z"/></marker>').join('');
  return '<section class="panel streammap"><h2>Stream flows</h2><svg role="img" aria-label="Countercurrent tower showing gas flow and acid recycle and purge" viewBox="0 0 830 310"><defs>'+markers+equipmentDefs('loop')+'</defs>'+
    vesselShell('loop',277,56,106,180)+
    '<rect x="286" y="115" width="88" height="79" fill="'+(isTray?'#e9eff3':'url(#loop-packing)')+'" stroke="#8798a6"/>'+
    (isTray?Array.from({length:r.stages.length},(_,i)=>'<path d="M287 '+(119+70*(i+.5)/r.stages.length)+'h86" stroke="#657888"/>').join(''):'')+
    '<path d="M287 82h86M287 99h86" stroke="#657888"/>'+
    line('g','M32 206H305V34H420')+line('v','M32 214H318V152H337')+
    line('v','M317 120V42H420')+line('w','M337 152H349V250H510')+
    line('a','M746 42H550')+line('a','M510 42H365V94')+line('a','M365 103V242H520')+
    line('a','M520 242V168')+line('a','M520 135V53')+line('a','M520 242H668')+
    line('w','M528 235V167')+line('w','M528 135V53')+line('w','M529 250H668')+
    acidCooler('loop',520,152)+
    '<rect x="496" y="30" width="54" height="24" rx="3" fill="#edf2f6" stroke="#516474"/>'+txt(507,46,'Mixer')+
    label(27,150,'Wet gas → tower',rate(x.gas)+' dry Cl₂')+txt(27,185,rate(inletWater)+' water vapor')+
    label(35,27,'Gas → compressor',rate(x.gas)+' Cl₂ + '+rate(outletWater)+' water')+
    label(392,79,'Mixed acid → distributor',rate(mixed)+' · '+display(topStrength)+' wt%')+
    label(607,17,'Fresh acid',rate(x.fresh)+' · '+display(x.strength)+' wt%')+
    label(567,143,'Recycle through acid cooler',rate(x.recycle)+' · '+display(bottomStrength)+' wt%')+
    label(389,184,'Water absorbed into acid',rate(absorbed))+
    label(279,275,'Sump → splitter',rate(bottom)+' · '+display(bottomStrength)+' wt%')+
    label(636,274,'Purge → neutralization',rate(purge)+' solution')+'</svg>'+
    '<small class="flowkey">Green · chlorine  |  Blue · water vapor  |  Rust · acid  |  Purple · water absorbed into acid</small></section>';
}
function trayBars(r, x) {
  return '<h3>Water absorbed by tray</h3><div class="stagebars">'+r.stages.map((stage,i)=>{
    const amount=x.gas*(stage.entering-stage.leaving);
    const share=r.transferred>0?100*amount/r.transferred:0;
    return '<button type="button" data-stage="'+(i+1)+'" aria-pressed="'+(inspectedTray===i+1)+'"><span>Tray '+(i+1)+'</span><i style="width:'+Math.max(0,Math.min(100,share))+'%"></i><span>'+display(amount)+' kg/h · '+display(share)+'%</span></button>';
  }).join('')+'</div>';
}
