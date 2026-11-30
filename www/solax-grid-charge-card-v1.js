/* SolaX Grid Charge Card 1.0.0 – native Lovelace, no external card dependency. */
class SolaxGridChargeCard extends HTMLElement {
  constructor() { super(); this.attachShadow({mode: 'open'}); }
  setConfig(config) { this._config = config; }
  getCardSize() { return 9; }
  set hass(hass) {
    this._hass = hass;
    if (!this.shadowRoot.activeElement || this.shadowRoot.activeElement.tagName === 'BUTTON') this.render();
  }
  state(id) { return this._hass?.states?.[id]?.state; }
  number(key) {
    const raw = this.state('input_number.solax_netzladung_' + key);
    const n = Number(raw);
    return raw != null && raw !== '' && Number.isFinite(n) ? n : null;
  }
  escape(s) { return String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
  async service(domain, service, entity_id, data = {}) {
    this._error = '';
    try {
      await this._hass.callService(domain, service, {entity_id, ...data});
    } catch (e) {
      this._error = e.message || String(e);
    }
    this.render();
  }
  battery(value) {
    const n = Math.max(0, Math.min(100, value ?? 0));
    let cells = '';
    for (let i=0;i<10;i++) {
      cells += `<rect x="${24+i*68}" y="25" width="58" height="78" rx="7" fill="var(--slot)"/>`;
      const fraction = Math.max(0,Math.min(1,(n-i*10)/10));
      if (fraction) cells += `<rect x="${24+i*68}" y="25" width="${58*fraction}" height="78" rx="${fraction===1?7:2}" fill="var(--battery)"/>`;
    }
    return `<svg viewBox="0 0 754 130" role="img" aria-label="Ziel-Ladestand ${n} Prozent"><rect x="10" y="10" width="702" height="108" rx="17" fill="none" stroke="var(--cyan)" stroke-width="3.5"/>${cells}<rect x="721" y="43" width="17" height="40" rx="5" fill="var(--cyan)"/><text x="360" y="80" text-anchor="middle" fill="#f5fbff" font-family="Arial,sans-serif" font-weight="700" font-size="35" style="paint-order:stroke;stroke:#072a44;stroke-width:2px">${value==null?'–':n+'%'}</text></svg>`;
  }
  slider(key, label, min, max, step, unit) {
    const n = this.number(key);
    const value = n ?? min;
    const text = n == null ? '–' : (unit==='kW' ? (n/1000).toLocaleString('de-AT',{minimumFractionDigits:1,maximumFractionDigits:1}) : n.toLocaleString('de-AT')) + ' ' + unit;
    return `<label class="slider-label" for="${key}"><span>${label}</span><strong id="value-${key}">${text}</strong></label><input id="${key}" data-key="${key}" class="slider" type="range" min="${min}" max="${max}" step="${step}" value="${value}" ${n==null?'disabled':''} aria-label="${label}">`;
  }
  render() {
    if (!this._hass) return;
    const detailsOpen = this.shadowRoot.querySelector('details')?.open || false;
    const release = this.state('input_boolean.solax_netzladung_freigabe');
    const active = this.state('input_boolean.solax_netzladung_aktiv') === 'on';
    const fault = this.state('input_boolean.solax_netzladung_fehler') === 'on';
    const ready = this.state('input_boolean.solax_netzladung_eingerichtet') === 'on';
    const available = ['on','off'].includes(release) && ready;
    const badge = fault ? 'STÖRUNG' : active ? 'AKTIV' : release==='on' ? 'BEREIT' : 'OFF';
    let status = this.state('input_text.solax_netzladung_status');
    if (!ready) status = 'Package fehlt oder Initialisierung noch nicht abgeschlossen';
    if (status==='unknown' || status==='unavailable') status = 'Warte auf Status';
    this.shadowRoot.innerHTML = `
    <style>
      :host { --cyan:var(--primary-color,#00cfff); --accent:var(--accent-color,#42d7ff); --text:var(--primary-text-color,#f5fbff); --muted:var(--secondary-text-color,#9edcff); --bg:var(--card-background-color,#072a44); --slot:var(--input-disabled-fill-color,#183b50); --battery:var(--primary-color,#00cfff); display:block; }
      * {box-sizing:border-box} ha-card { display:block; color:var(--text); background:var(--bg); border:1px solid var(--ha-card-border-color,rgba(0,205,255,.45)); border-radius:var(--ha-card-border-radius,18px); padding:26px 20px 20px; font-family:var(--paper-font-body1_-_font-family,Arial,sans-serif); box-shadow:none; }
      header {display:flex;align-items:center;gap:13px} header ha-icon {color:var(--accent);width:30px;height:30px;flex-shrink:0} h2 {margin:0;color:var(--accent);font-size:21px;font-weight:600} .subtitle {font-size:14px;color:var(--muted);margin:8px 0 0} .badge {margin-left:auto; border-radius:12px;padding:4px 8px;background:var(--slot);font-size:11px;font-weight:700;white-space:nowrap} .badge.active {color:#69f0ae} .badge.fault {color:#ffab40}
      .release {display:flex;align-items:center;gap:11px;padding:23px 0 26px;font-size:17px;border-bottom:1px solid var(--divider-color,rgba(0,205,255,.18));margin-bottom:29px} input[type=checkbox] {accent-color:var(--cyan);width:22px;height:22px;margin:0;cursor:pointer}
      .slider-label {display:flex;justify-content:space-between;gap:12px;color:var(--accent);font-size:16px;margin:23px 0 16px} strong {white-space:nowrap} .slider {display:block; width:100%; margin:0; height:25px; accent-color:var(--accent);cursor:pointer; -webkit-appearance:none;appearance:none;background:var(--slot);border-radius:20px;}
      .slider::-webkit-slider-thumb {appearance:none;width:22px;height:22px;border-radius:50%;background:#f5fbff;box-shadow:0 0 0 1px rgba(0,0,0,.12)} .slider::-moz-range-thumb {border:0;width:22px;height:22px;border-radius:50%;background:#f5fbff}
      input:focus-visible {outline:2px solid var(--accent);outline-offset:4px} input:disabled {opacity:.4;cursor:not-allowed} .battery {background:var(--primary-background-color,#031627);border-radius:9px;margin:23px 0 20px;padding:18px 14px 14px} svg {display:block;width:100%;height:auto} .caption {text-align:center;color:var(--muted);font-size:13px;margin-top:15px}
      .times {display:grid;grid-template-columns:1fr 1fr;gap:14px} .time-label {display:flex;flex-direction:column;gap:6px;color:var(--muted);font-size:14px} input[type=time] {width:100%;min-width:0;border:1px solid var(--outline-color,rgba(0,205,255,.25));border-radius:24px;padding:9px 14px;background:var(--input-fill-color,#0a2c45);color:var(--text);font:inherit;font-size:16px;color-scheme:dark}
      details {margin-top:24px;color:var(--accent);font-size:14px} summary {cursor:pointer;line-height:1.5} .hint {color:var(--muted);font-size:12px;line-height:1.5;margin:12px 0 0} .status {border-top:1px solid var(--divider-color,rgba(0,205,255,.18));margin-top:20px;padding-top:13px;font-size:13px;color:var(--muted);line-height:1.6} .error {color:#ffab40} .live {display:flex;justify-content:space-between;gap:12px;font-size:12px;color:var(--muted);margin-top:10px}
      @media(max-width:400px){ha-card{padding:20px 15px}h2{font-size:18px}.subtitle{font-size:12px}.release{font-size:15px}.slider-label{font-size:14px}.battery{padding:12px 7px}.times{gap:10px}.badge{font-size:10px}}
    </style>
    <ha-card>
      <header><ha-icon icon="mdi:battery-charging-outline"></ha-icon><div><h2>SolaX Netzladung</h2><p class="subtitle">Smart Battery Grid Control</p></div><span class="badge ${fault?'fault':active?'active':''}">${badge}</span></header>
      <label class="release"><input id="release" type="checkbox" ${release==='on'?'checked':''} ${available?'':'disabled'}>Netzladung freigeben</label>
      ${this.slider('leistung','Maximale Ladeleistung',0,3000,100,'kW')}
      ${this.slider('start_soc','Ladestart unter SoC',1,99,1,'%')}
      ${this.slider('ziel_soc','Ziel-SoC',2,100,1,'%')}
      <div class="battery"><div id="battery">${this.battery(this.number('ziel_soc'))}</div><div class="caption">Eingestellter Ziel-Ladestand</div></div>
      <div class="times">${[['beginn','Ladebeginn'],['ende','Ladeende']].map(([key,label])=>{const t=this.state('input_datetime.solax_netzladung_'+key);return `<label class="time-label">${label}<input id="${key}" type="time" value="${/^\d{2}:\d{2}:\d{2}$/.test(t)?t.slice(0,5):''}" ${available?'':'disabled'}></label>`}).join('')}</div>
      <details ${detailsOpen?'open':''}><summary>Netzbezugsbegrenzung &amp; Lastmanagement</summary>${this.slider('netzlimit','Netzbezugsgrenze',1000,15000,100,'kW')}<p class="hint">SolaX-Ladung reduziert sich bei steigender Haus- oder Tesla-Last. 300 W Regelreserve. Verbraucher und EVCC werden nicht geschaltet; kurze Überschreitungen sind möglich.</p></details>
      <div class="status" role="status">${this.escape(status)}${this._error?`<div class="error">${this.escape(this._error)}</div>`:''}</div>
      <div class="live"><span>Ist-SoC: ${this.liveNumber('sensor.solax_m_battery_capacity_2','%')}</span><span>Netzbezug: ${this.gridValue()}</span></div>
    </ha-card>`;
    this.shadowRoot.querySelector('#release').addEventListener('change', e=>this.service('input_boolean',e.target.checked?'turn_on':'turn_off','input_boolean.solax_netzladung_freigabe'));
    for (const input of this.shadowRoot.querySelectorAll('[data-key]')) {
      input.addEventListener('input', e=>{
        const key=e.target.dataset.key, n=Number(e.target.value);
        this.shadowRoot.querySelector('#value-'+key).textContent = key==='leistung'||key==='netzlimit' ? (n/1000).toLocaleString('de-AT',{minimumFractionDigits:1,maximumFractionDigits:1})+' kW' : n+' %';
        if(key==='ziel_soc') this.shadowRoot.querySelector('#battery').innerHTML=this.battery(n);
      });
      input.addEventListener('change',e=>this.service('input_number','set_value','input_number.solax_netzladung_'+e.target.dataset.key,{value:Number(e.target.value)}));
    }
    for (const key of ['beginn','ende']) this.shadowRoot.querySelector('#'+key).addEventListener('change',e=>{
      if(e.target.value) this.service('input_datetime','set_datetime','input_datetime.solax_netzladung_'+key,{time:e.target.value+':00'});
    });
  }
  liveNumber(id,unit) { const s=this.state(id); return s!=null && s!=='' && Number.isFinite(Number(s)) ? this.escape(Number(s).toLocaleString('de-AT'))+' '+unit : '–'; }
  gridValue() { const s=this.state('sensor.solax_m_measured_power'); return s!=null && s!=='' && Number.isFinite(Number(s)) ? (Math.max(0,-Number(s))/1000).toLocaleString('de-AT',{minimumFractionDigits:1,maximumFractionDigits:1})+' kW' : '–'; }
}
if (!customElements.get('solax-grid-charge-card')) customElements.define('solax-grid-charge-card',SolaxGridChargeCard);
window.customCards=window.customCards||[];
if (!window.customCards.some(c=>c.type==='solax-grid-charge-card')) window.customCards.push({type:'solax-grid-charge-card',name:'SolaX Netzladung – Blue Glass',description:'Zeitfenster, Start-SoC, Ziel-SoC und Ladeleistung.'});
