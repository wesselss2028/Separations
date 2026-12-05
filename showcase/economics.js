// Economics compares a fixed, common model case and editable budget assumptions.
const economicsMaterials = {
  steel: ['Carbon steel shell', 1],
  lined: ['Lined steel shell', 1.6],
  frp: ['CPVC-lined FRP shell', null],
  stainless: ['316L stainless steel shell', 2.3]
};
const economicsPacking = {
  ceramic: ['25 mm ceramic rings', 1200],
  pp: ['25 mm polypropylene Pall rings', 850],
  metal: ['Metal random packing', 2500]
};
const economicsTrayMaterials = {
  steel: ['Carbon steel trays', 1],
  stainless: ['316L stainless steel trays', 1.8]
};
const economicsInputs = {
  hours: ['Operating hours per year', plantBasis.operatingHours, 0, 8760],
  acidPrice: ['Fresh acid (USD/metric ton of 98 wt% solution)', 146, 0],
  electricity: ['Electricity (USD/kWh)', 0.16, 0],
  disposal: ['Spent-acid handling (USD/US gal)', 6, 0],
  density: ['Spent-acid density (kg/L)', 1.8, 0.01],
  shellRate: ['Carbon steel shell allowance (USD/m²)', 2500, 0],
  frpFactor: ['CPVC-lined FRP cost factor vs. carbon steel', 1.6, 0.01],
  demister: ['Demister allowance per tower (USD)', 2500, 0],
  install: ['Installed cost / purchased cost', 2, 1],
  packingRate: ['Packing (USD/m³)', 1200, 0],
  distributor: ['Distributor and packing support (USD)', 4000, 0],
  packedPower: ['Assumed electrical load per tower (kW)', 31.25, 0],
  trayRate: ['Carbon steel tray assembly (USD/m² per tray)', 2200, 0],
  efficiency: ['Overall tray efficiency (%)', 60, 1, 100],
  trayPower: ['Assumed electrical load per tower (kW)', 31.25, 0]
};
const economicsSelections = {
  packedShell: ['Shell material', economicsMaterials, 'steel'],
  trayShell: ['Shell material', economicsMaterials, 'steel'],
  packing: ['Packing material', economicsPacking, 'ceramic'],
  trayMaterial: ['Tray material', economicsTrayMaterials, 'steel']
};

function economicsPage() {
  const packedCase = packedInitial;
  const {annualTonnes,parallelTrains} = plantBasis;
  const trayInputs = {...trayDefaults, ...packedCase, stages: trayDefaults.stages};
  const tray = trayCase(trayInputs, trayInputs.stages);
  if (!tray) {
    view.innerHTML = '<h1>Economics</h1><p>The matched tray case could not be calculated.</p>';
    return;
  }

  const area = Math.PI * packedCase.diam ** 2 / 4;
  const shellArea = Math.PI * packedCase.diam * packedCase.shell + 2 * area;
  const trayPpm = 1e6 * tray.out / (1 + tray.out);
  const usd = value => value.toLocaleString('en-US', {style:'currency', currency:'USD', maximumFractionDigits:0});
  const unitCost = value => value.toLocaleString('en-US', {style:'currency', currency:'USD', minimumFractionDigits:2});
  const input = key => {
    const [label,value,min,max] = economicsInputs[key];
    return `<label>${label}<input type="number" name="${key}" value="${value}" min="${min}" ${max===undefined?'':`max="${max}"`} step="any" required></label>`;
  };
  const select = key => {
    const [label,options,initial] = economicsSelections[key];
    return `<label>${label}<select name="${key}">${Object.entries(options).map(([value,[name,factor]])=>
      `<option value="${value}" ${value===initial?'selected':''}>${name}${key==='packing'?'':factor===null?' (editable factor)':` (×${factor})`}</option>`).join('')}</select></label>`;
  };
  const assumptions = ['hours','acidPrice','electricity','disposal','density','shellRate','frpFactor','demister','install'];
  const feed = packedCase.gas.toLocaleString('en-US');
  view.innerHTML = `
    <section class="lab-banner">
      <h1>Absorber economics</h1>
      <p>Compare the cost of a packed tower and a tray tower at the same chlorine drying duty.</p>
    </section>
    <section class="panel economics-basis" aria-label="Comparison basis">
      <h2>${annualTonnes.toLocaleString('en-US')} metric tonnes per year</h2>
      <p><strong>${parallelTrains} parallel towers per alternative</strong> · ${(packedCase.gas * parallelTrains).toLocaleString('en-US')} kg/h plant dry chlorine flow · ${plantBasis.operatingHours.toLocaleString('en-US')} operating h/yr at baseline</p>
      <p><strong>Per tower</strong> · ${feed} kg/h dry chlorine · ${packedCase.wet}% inlet saturation · ${packedCase.temp} °C · ${packedCase.pressure} kPa abs. · outlet target &lt;${centrifugalMoistureLimit} ppmw</p>
      <p>Both cases use ${packedCase.strength} wt% fresh acid at ${display(packedCase.fresh)} kg/h, recycle ${display(packedCase.recycle)} kg/h, and use a ${packedCase.shell} m tall, ${display(packedCase.diam)} m diameter shell. The plant totals are ${display(packedCase.fresh*parallelTrains)} kg/h fresh acid and ${display(packedCase.recycle*parallelTrains)} kg/h recycle. The reference acid-to-gas ratios are held constant for this illustrative scale-up.</p>
    </section>
    <form id="economics-form">
      <section class="panel">
        <h2>Shared cost assumptions</h2>
        <div class="economics-fields">${assumptions.map(input).join('')}</div>
      </section>
      <p id="economics-error" role="status" hidden>Enter a valid value in each highlighted cost field. The totals will update when all inputs are valid.</p>
      <div class="economics-columns">
        <section class="panel economics-tower economics-packed">
          <h2>Packed-bed absorber</h2>
          <p>${packedCase.bed} m bed · ${display(area * packedCase.bed)} m³ packing · reference model uses ceramic rings</p>
          <p><strong>${display(referenceCase.ppm_mass_out)} ppmw</strong> predicted outlet moisture · ${dryness(referenceCase.ppm_mass_out)}</p>
          <div class="economics-fields">${select('packedShell')}${select('packing')}${input('packingRate')}${input('distributor')}${input('packedPower')}</div>
          <div id="packed-economics"></div>
        </section>
        <section class="panel economics-tower economics-tray">
          <h2>Tray absorber</h2>
          <p>${trayInputs.stages} ideal stages · ${trayInputs.spacing} m tray spacing</p>
          <p><strong>${display(trayPpm)} ppmw</strong> predicted outlet moisture · ${dryness(trayPpm)}</p>
          <div class="economics-fields">${select('trayShell')}${select('trayMaterial')}${input('trayRate')}${input('efficiency')}${input('trayPower')}</div>
          <div id="tray-economics"></div>
        </section>
      </div>
    </form>
    <details class="economics-method">
      <summary>Cost basis and sources</summary>
      <p>Material factors, equipment unit costs, the installation multiplier, spent-acid density and electrical loads are editable classroom assumptions. Material options illustrate cost sensitivity. Actual material suitability and installed pricing require a separate engineering and supplier review.</p>
      <p>Approximate shell area includes the cylinder and two flat head areas. Purchased equipment cost adds the shell, internals and demister. Installed CAPEX multiplies purchased cost by the installation factor. This scope covers the tower assembly. If physical trays exceed the available shell span, installed CAPEX is withheld until the assumed efficiency gives a count that fits. The height check uses tray span only.</p>
      <p>Annual operating cost includes purchased acid, handling the purge stream, and assumed electrical load. Spent acid is converted from kg to US gallons using the entered density and 3.785411784 L/US gal. Electrical loads are user assumptions for pumps and cooling auxiliaries. The tray model is isothermal and does not calculate cooler power. Plant CAPEX multiplies the installed tower-assembly cost by the number of identical towers. Annual costs use all towers and the entered operating hours.</p>
      <ul>
        <li><a href="https://www.intratec.us/solutions/primary-commodity-prices/commodity/sulfuric-acid-prices">Intratec sulfuric acid pricing</a> gives a May 2026 U.S. import benchmark of USD 146/metric ton. Pricing the 98 wt% solution at that value is a teaching assumption.</li>
        <li><a href="https://www.hazardouswastedisposal.com/hazardous-waste-blog/hazardous-waste-disposal-cost">Hazardous waste disposal guide</a> gives USD 4–8/US gal for common acids. The page starts at USD 6/US gal as an illustrative off-site handling cost.</li>
        <li><a href="https://www.electricchoice.com/electricity-prices-by-state/texas/">Electric Choice Texas electricity context</a>. The comparison uses the assigned USD 0.16/kWh and 8,000 hours/year.</li>
        <li><a href="https://rpscomposites.com/wp-content/uploads/2024/03/Tanks-and-Vessels-Nov-2022.pdf">RPS Composites</a> shows a CPVC-lined chlorine drying tower. The liner is the wetted barrier and the FRP provides structural backing. The default cost factor is an editable classroom assumption.</li>
        <li><a href="https://cbe.statler.wvu.edu/files/d/e595cb51-82d7-4c97-bee7-ead8ac4522ca/mtbe-d.pdf#page=8">WVU equipment costing example</a> illustrates the shell-plus-internals breakdown.</li>
      </ul>
    </details>`;

  const form = document.getElementById('economics-form');
  const packedResults = document.getElementById('packed-economics');
  const trayResults = document.getElementById('tray-economics');
  form.onsubmit = event => event.preventDefault();
  function update() {
    const valid = form.checkValidity();
    document.getElementById('economics-error').hidden = valid;
    packedResults.hidden = trayResults.hidden = !valid;
    if (!valid) return;
    const value = name => form.elements[name].valueAsNumber;
    const option = name => form.elements[name].value;
    const hours = value('hours');
    const acid = hours * parallelTrains * packedCase.fresh / 1000 * value('acidPrice');
    function results(shell, internals, hardware, purge, power, fitNote, fits) {
      const demister = value('demister');
      const purchased = shell + internals + (hardware ?? 0) + demister;
      const installed = purchased * value('install');
      const handling = hours * parallelTrains * purge / value('density') / 3.785411784 * value('disposal');
      const electricity = hours * parallelTrains * power * value('electricity');
      const annual = acid + handling + electricity;
      const production = packedCase.gas * parallelTrains * hours / 1000;
      const rows = [
        ['Vessel shell', usd(shell)],
        [hardware===null ? 'Tray assemblies' : 'Packing', usd(internals)],
        hardware===null ? ['Tray supports and downcomers','Included in trays'] : ['Distributor and packing support', usd(hardware)],
        ['Demister', usd(demister)],
        ['Purchased equipment', usd(purchased)],
        ['Installation allowance', fits ? usd(installed - purchased) : 'Tray span exceeds shell'],
        ['Installed CAPEX per tower', fits ? usd(installed) : 'Tray span exceeds shell'],
        ['Installed tower CAPEX · plant total', fits ? usd(installed * parallelTrains) : 'Tray span exceeds shell'],
        ['Annual chlorine production (metric t)', production.toLocaleString('en-US',{maximumFractionDigits:0})],
        ['Fresh acid / year · plant total', usd(acid)],
        ['Spent acid handling / year', usd(handling)],
        ['Electricity / year', usd(electricity)],
        ['Total operating cost / year', usd(annual)],
        ['Operating cost / metric ton chlorine', production ? unitCost(annual/production) : 'No annual production']
      ];
      const segments = [['Shell', shell], ['Internals', internals + (hardware ?? 0) + demister], ['Installation', installed - purchased]];
      const chart = fits && installed > 0 ? '<figure class="economics-breakdown"><figcaption>Installed CAPEX breakdown per tower</figcaption><div class="economics-bar" aria-hidden="true">' +
        segments.map(([,cost])=>'<span style="width:'+100*cost/installed+'%"></span>').join('') +
        '</div><ul>'+segments.map(([label,cost])=>'<li>'+label+' · '+usd(cost)+'</li>').join('')+'</ul></figure>' : '';
      return fitNote + chart + '<table class="economics-results"><caption>Tower equipment and annual plant costs (USD)</caption><tbody>' +
        rows.map(([label,cost])=>'<tr><th scope="row">'+label+'</th><td>'+cost+'</td></tr>').join('') + '</tbody></table>';
    }
    const shellCost = name => shellArea * value('shellRate') * (economicsMaterials[option(name)][1] ?? value('frpFactor'));
    const packedShell = shellCost('packedShell');
    const trayShell = shellCost('trayShell');
    const physicalTrays = Math.ceil(trayInputs.stages * 100 / value('efficiency'));
    const traySpan = (physicalTrays - 1) * trayInputs.spacing;
    const fits = traySpan < trayInputs.shell;
    const fitNote = '<p class="economics-tray-fit"><strong>'+physicalTrays+' physical trays</strong> · '+display(traySpan)+' m tray span'+(fits?'':' · exceeds available shell space')+'</p>';
    packedResults.innerHTML = results(packedShell, area*packedCase.bed*value('packingRate'), value('distributor'),
      referenceCase.flows.purge, value('packedPower'), '<p class="economics-tray-fit"><strong>'+display(area*packedCase.bed)+' m³ packing</strong> · includes distributor and support</p>', true);
    trayResults.innerHTML = results(trayShell, area*physicalTrays*value('trayRate')*economicsTrayMaterials[option('trayMaterial')][1], null,
      trayInputs.fresh+tray.transferred, value('trayPower'), fitNote, fits);
  }
  form.oninput = event => {
    if (event.target.name === 'packing') form.elements.packingRate.value = economicsPacking[event.target.value][1];
    update();
  };
  update();
}