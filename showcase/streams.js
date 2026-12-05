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
  return '<section class="panel streammap"><h2>Stream flows</h2><svg role="img" aria-label="Gas, water and acid mass flows around the tower and recycle loop" viewBox="0 0 830 275"><defs>'+markers+'</defs>'+
    '<rect x="291" y="54" width="110" height="161" rx="21" fill="#edf4ea" stroke="#69917a"/>'+
    line('g','M30 162H322V41H455')+line('v','M30 173H332V51H455')+
    line('v','M332 132H347')+line('w','M349 132H363V212H453')+
    line('a','M695 20V50H388V200H514')+
    line('a','M514 200H590V50H535')+line('a','M514 200V249H638')+
    label(27,115,'Wet gas → tower',rate(x.gas)+' dry Cl₂')+txt(27,149,rate(inletWater)+' water vapor')+
    label(295,15,'Gas → compressor',rate(x.gas)+' Cl₂ + '+rate(outletWater)+' water')+
    label(452,73,'Mixed acid → distributor',rate(mixed)+' · '+display(topStrength)+' wt%')+
    label(605,15,'Fresh acid ↓',rate(x.fresh)+' · '+display(x.strength)+' wt%')+
    label(607,111,'Recycle → cooler → mixer',rate(x.recycle)+' · '+display(bottomStrength)+' wt%')+
    label(408,157,'Water → liquid',rate(absorbed))+
    label(279,235,'Sump → splitter',rate(bottom)+' · '+display(bottomStrength)+' wt%')+
    label(640,230,'Purge → neutralization',rate(purge)+' solution')+
    txt(640,267,'Then wastewater treatment')+'</svg></section>';
}
function trayBars(r, x) {
  return '<h3>Water absorbed by tray</h3><div class="stagebars">'+r.stages.map((stage,i)=>{
    const amount=x.gas*(stage.entering-stage.leaving);
    const share=r.transferred>0?100*amount/r.transferred:0;
    return '<button type="button" data-stage="'+(i+1)+'" aria-pressed="'+(inspectedTray===i+1)+'"><span>Tray '+(i+1)+'</span><i style="width:'+Math.max(0,Math.min(100,share))+'%"></i><span>'+display(amount)+' kg/h · '+display(share)+'%</span></button>';
  }).join('')+'</div>';
}
function packedInspection(r,x){
  const entry=(index)=>'Elevation '+display((x.shell-x.bed)/2+r.z_m[index])+' m · Gas '+display(1e6*r.y_w[index])+' ppm mol · Equilibrium '+display(1e6*r.y_star[index])+' ppm mol · Acid '+display(100*r.w_acid[index])+' wt%';
  const box=document.getElementById('packed-inspect');
  box.innerHTML='<label>Inspect bed elevation<input type="range" min="0" max="'+(r.z_m.length-1)+'" value="0" step="1"></label><output>'+entry(0)+'</output>';
  box.querySelector('input').oninput=e=>box.querySelector('output').textContent=entry(Number(e.target.value));
}
