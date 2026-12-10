<?php
require_once "loxberry_system.php";
require_once "loxberry_web.php";

$template_title = "Bosch2Lox";
$helplink = "https://wiki.loxberry.de/plugins/bosch2lox/start";
$helptemplate = "";
LBWeb::lbheader($template_title, $helplink, $helptemplate);
?>
<style>
  #b2l { font-family: inherit; max-width: 1100px; }
  #b2l h2 { margin: 22px 0 8px; font-size: 1.25em; border-bottom: 2px solid #6dac20; padding-bottom: 4px; }
  #b2l table { border-collapse: collapse; width: 100%; font-size: .93em; }
  #b2l th, #b2l td { border-bottom: 1px solid #ddd; padding: 5px; text-align: left; vertical-align: middle; }
  #b2l th { background: #f3f3f3; }
  #b2l input[type=text], #b2l input[type=number], #b2l input[type=password], #b2l select, #b2l textarea {
    padding: 5px; border: 1px solid #bbb; border-radius: 4px; width: 100%; box-sizing: border-box; font-size: .95em; }
  #b2l textarea { font-family: monospace; min-height: 70px; }
  #b2l button { padding: 6px 11px; border: 1px solid #6dac20; background: #6dac20; color: #fff; border-radius: 4px;
    cursor: pointer; font-size: .9em; margin: 2px; }
  #b2l button.sec { background: #fff; color: #333; border-color: #999; }
  #b2l .dot { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 4px; }
  #b2l .on { background: #2ecc71; } #b2l .off { background: #bbb; } #b2l .err { background: #e74c3c; }
  #b2l .muted { color: #888; font-size: .85em; }
  #b2l .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 10px; }
  #b2l .grid label { font-size: .85em; color: #555; display: block; margin-bottom: 2px; }
  #b2l pre { background: #222; color: #ddd; padding: 10px; max-height: 320px; overflow: auto; font-size: .8em; white-space: pre-wrap; }
  #b2l code { background: #f2f2f2; padding: 1px 4px; border-radius: 3px; word-break: break-all; }
  #b2l .msg { padding: 8px 12px; border-radius: 4px; margin: 8px 0; display: none; }
  #b2l .msg.ok { background: #e8f6dc; border: 1px solid #6dac20; display: block; }
  #b2l .msg.bad { background: #fdecea; border: 1px solid #c0392b; display: block; }
  #b2l .box { background: #f8f8f8; border: 1px solid #ddd; padding: 10px; border-radius: 4px; margin: 6px 0; }
  #b2l .w { color: #2e7d32; font-weight: bold; }
  #b2l .modes { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 10px; }
  #b2l .pw { display: flex; gap: 4px; align-items: center; }
  #b2l .pw button.eye { margin: 0; padding: 5px 9px; }
  #b2l .steps { background: #f4f9ec; border: 1px solid #b9d98c; border-radius: 4px; padding: 10px 14px; margin: 10px 0; }
  #b2l .steps ol { margin: 6px 0 0 18px; padding: 0; } #b2l .steps li { margin: 4px 0; }
  #b2l .steps .done { color: #2e7d32; } #b2l .steps .todo { color: #555; }
  #b2l .wiz ol { margin: 6px 0 6px 18px; padding: 0; } #b2l .wiz li { margin: 7px 0; }
  #b2l .desc { color: #444; font-size: .9em; }
  #b2l #scantable td:first-child { width: 37%; } #b2l #scantable td:nth-child(3) { white-space: nowrap; }
  #b2l details { margin: 6px 0; } #b2l details summary { cursor: pointer; color: #2e7d32; }
  #b2l .modes h3 { margin: 0 0 6px; font-size: 1.05em; }
</style>

<div id="b2l">
  <div id="msg" class="msg"></div>

  <div class="steps" id="guide"><b>Průvodce nastavením</b><ol id="guidelist"><li class="todo">Načítám…</li></ol></div>

  <h2>Stav tepelného čerpadla</h2>
  <div class="muted" id="svc">Načítám…</div>
  <table id="statetable"><tbody></tbody></table>
  <p id="modebtns"></p>
  <div class="pw" style="max-width:420px"><input type="text" id="ec_code" data-role="none" placeholder="Vyhledat kód poruchy, např. 5246">
    <button data-role="none" class="sec" onclick="lookupCode()">Vyhledat</button></div>
  <div id="ec_res"></div>
  <div class="muted">Významy kódů pocházejí z komunitní tabulky (projekt bosch-thermostat-client), české názvy jsou překlad. Není to oficiální dokumentace výrobce.</div>

  <h2>Připojení k IP-Modulu</h2>
  <div class="grid">
    <div><label>IP adresa modulu</label><input type="text" id="d_host" data-role="none" placeholder="192.168.1.50"></div>
    <div><label>Heslo ze štítku modulu (pomlčky se odstraní)</label><div class="pw"><input type="password" id="d_gw" data-role="none" autocomplete="off">
      <button data-role="none" class="sec eye" title="Zobrazit / skrýt heslo" onclick="togglePw('d_gw', this)">&#128065;</button></div></div>
    <div><label>Osobní heslo (nastavené v aplikaci Bosch)</label><div class="pw"><input type="password" id="d_priv" data-role="none" autocomplete="off">
      <button data-role="none" class="sec eye" title="Zobrazit / skrýt heslo" onclick="togglePw('d_priv', this)">&#128065;</button></div></div>
  </div>
  <div class="muted">Hesla se ukládají jen na LoxBerry (config.json, práva 600). Prázdné pole = beze změny, tlačítkem s okem lze uložené heslo zobrazit.<br>
    <b>Heslo ze štítku</b> je vytištěné na štítku IP modulu (čtyři skupiny znaků). <b>Osobní heslo</b> je heslo, které se nastavuje při prvním spárování modulu.
    Pokud jste modul párovali jen přes aplikaci s účtem Bosch ID (např. HomeCom Easy), osobní heslo v modulu není – klikněte na <b>Test připojení</b> a plugin nabídne jeho nastavení.</div>
  <p><button data-role="none" onclick="saveDevice()">Uložit</button>
     <button data-role="none" class="sec" onclick="runTest()">Test připojení</button></p>
  <div id="testres"></div>

  <h2>Průzkum zařízení</h2>
  <div class="muted">Projde celý strom dat modulu (trvá 1–5 minut) a vypíše všechny hodnoty i s vysvětlením, co znamenají. Zapisovatelné jsou zeleně.
    Popisy vycházejí z názvů hodnot a zkušeností komunity, nejsou z dokumentace výrobce. Cesty, které modul místně nezpřístupňuje (HTTP 403), se nezobrazují.</div>
  <p><button data-role="none" onclick="scanStart()">Spustit průzkum</button>
     <button data-role="none" class="sec" onclick="scanStop()">Zastavit</button>
     <button data-role="none" class="sec" onclick="scanLoad()">Zobrazit výsledek</button>
     <a href="ajax.php?path=%2Fapi%2Fscan%2Fresult&download=bosch2lox_scan.json"><button data-role="none" class="sec">Stáhnout JSON</button></a></p>
  <div id="scanstate" class="muted"></div>
  <div style="display:flex; gap:8px; max-width:600px">
    <input type="text" id="scanfilter" data-role="none" placeholder="Filtr (např. cool, suWi, mode)" oninput="scanRender()">
    <label style="white-space:nowrap"><input type="checkbox" id="scanw" data-role="none" onchange="scanRender()"> jen zapisovatelné</label>
  </div>
  <table id="scantable"><thead><tr><th>Cesta</th><th>Význam</th><th>Hodnota</th><th>Povolené hodnoty / rozsah</th><th></th></tr></thead><tbody></tbody></table>

  <h2>Ruční čtení / zápis</h2>
  <div class="grid">
    <div><label>Cesta</label><input type="text" id="r_path" data-role="none" placeholder="/heatingCircuits/hc1/operationMode"></div>
    <div><label>Hodnota (pro zápis)</label><input type="text" id="r_val" data-role="none"></div>
    <div style="align-self:end"><button data-role="none" class="sec" onclick="rawGet()">Číst</button>
      <button data-role="none" onclick="rawSet()">Zapsat</button></div>
  </div>
  <pre id="rawres" style="display:none"></pre>

  <h2>Režimy</h2>
  <div class="muted">Režim je pojmenovaná sada zápisů do čerpadla, kterou Loxone spustí jedním příkazem.
    <b>Zápis</b> = co se pošle do čerpadla (řádek <code>/cesta = hodnota</code>).
    <b>Rozpoznání</b> = podle čeho plugin pozná, že je režim právě aktivní (všechny řádky musí sedět); podle toho se plní hodnota <code>mode_num</code>.
    Režim <i>Automaticky</i> rozpoznání nemá – při automatice se zobrazuje to, co čerpadlo skutečně dělá.</div>
  <p><button data-role="none" onclick="suggestModes()">Navrhnout režimy z průzkumu</button>
    <span class="muted">Vyplní pole níže podle výsledku průzkumu. Nic se neuloží, dokud nekliknete na Uložit.</span></p>
  <div id="suggestnote"></div>
  <div class="modes" id="modes"></div>

  <h2>Sledované hodnoty</h2>
  <div class="muted">Hodnoty, které plugin pravidelně čte a předává do Loxone. Řádek <code>id = /cesta</code>; id (a-z, 0-9, _) je název hodnoty v API a v Loxone.
    Cestu vyberte v průzkumu zařízení. Textové hodnoty se do Loxone převádějí na číslo – pořadí v seznamu povolených hodnot počítané od nuly
    (např. <code>stop, start</code> → 0, 1); legenda je v oddílu Napojení na Loxone.</div>
  <textarea id="points" data-role="none" rows="6"></textarea>

  <h2>Nastavení</h2>
  <div class="grid">
    <div><label>HTTP port (API pro Loxone)</label><input type="number" id="s_port" data-role="none"></div>
    <div><label>Interval dotazování [s]</label><input type="number" id="s_poll" data-role="none"></div>
    <div><label>API klíč (volitelný, ?key=…)</label><input type="text" id="s_key" data-role="none"></div>
    <div><label>Úroveň logu</label><select id="s_log" data-role="none"><option>INFO</option><option>DEBUG</option><option>WARNING</option></select></div>
    <div><label>UDP do Loxone</label><select id="u_en" data-role="none"><option value="1">zapnuto</option><option value="0">vypnuto</option></select></div>
    <div><label>UDP cíl (IP Miniserveru)</label><input type="text" id="u_host" data-role="none"></div>
    <div><label>UDP port</label><input type="number" id="u_port" data-role="none"></div>
    <div><label>UDP prefix</label><input type="text" id="u_prefix" data-role="none"></div>
    <div><label>Text poruchy do Loxone</label><select id="t_en" data-role="none"><option value="1">zapnuto</option><option value="0">vypnuto</option></select></div>
    <div><label>Miniserver (z nastavení LoxBerry)</label><select id="t_ms" data-role="none"></select></div>
    <div><label>Virtuální textový vstup (UUID nebo název)</label><input type="text" id="t_in" data-role="none" placeholder="UUID vstupu z Loxone Configu"></div>
    <div style="align-self:end"><button data-role="none" class="sec" onclick="testText()">Poslat zkušební text</button></div>
  </div>
  <p><button data-role="none" onclick="saveAll()">Uložit režimy, hodnoty a nastavení</button>
     <button data-role="none" class="sec" onclick="restartSvc()">Restart služby</button></p>

  <h2>Napojení na Loxone</h2>
  <div id="loxhelp" class="muted"></div>

  <h2>Log</h2>
  <button data-role="none" class="sec" onclick="loadLog()">Obnovit log</button>
  <pre id="log"></pre>
</div>

<script>
var CFG = null, SCAN = null, DETAILS = null, EXTRA = [], MODE_ORDER = ['heating', 'cooling', 'summer', 'auto'];
var MODE_LABEL = {heating: 'Vytápění', cooling: 'Chlazení', summer: 'Trvalé léto', auto: 'Automaticky'};
var MODE_HELP = {heating: 'čerpadlo trvale topí', cooling: 'čerpadlo trvale chladí', summer: 'topení i chlazení vypnuto, teplá voda běží dál',
  auto: 'čerpadlo si mezi topením a létem přepíná samo podle venkovní teploty'};
function mlabel(k, m) { return MODE_LABEL[k] || (m && m.label) || k; }
function api(path, method, body) {
  return fetch('ajax.php?path=' + encodeURIComponent(path), {
    method: method || 'GET', headers: {'Content-Type': 'application/json'},
    body: body ? JSON.stringify(body) : undefined
  }).then(function (r) { return r.text().then(function (t) {
    var j; try { j = JSON.parse(t); } catch (e) { j = {text: t}; }
    if (!r.ok) { throw new Error(j.error || t || r.status); } return j; }); });
}
function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]; }); }
function msg(text, ok) { var m = document.getElementById('msg'); m.className = 'msg ' + (ok ? 'ok' : 'bad'); m.textContent = text;
  clearTimeout(window._mt); window._mt = setTimeout(function () { m.className = 'msg'; }, 9000); }
function $(id) { return document.getElementById(id); }

function rowsToText(rows, sep) { return (rows || []).map(function (r) { return r.path + ' = ' + r.value; }).join('\n'); }
function textToRows(t) { return t.split('\n').map(function (l) { l = l.trim(); if (!l) return null;
  var i = l.indexOf('='); if (i < 0) return {path: l, value: ''}; return {path: l.slice(0, i).trim(), value: l.slice(i + 1).trim()}; })
  .filter(Boolean); }

function loadConfig() {
  return api('/api/config').then(function (c) {
    CFG = c;
    $('d_host').value = c.device.host || '';
    $('d_gw').value = ''; $('d_priv').value = '';
    $('d_gw').placeholder = c.device.gateway_password_set ? 'uloženo' : 'nezadáno';
    $('d_priv').placeholder = c.device.private_password_set ? 'uloženo' : 'nezadáno';
    $('s_port').value = c.http_port; $('s_poll').value = c.poll_interval; $('s_key').value = c.api_key || '';
    $('s_log').value = c.loglevel || 'INFO';
    $('u_en').value = c.udp.enabled ? '1' : '0'; $('u_host').value = c.udp.host || ''; $('u_port').value = c.udp.port || '';
    $('u_prefix').value = c.udp.prefix || 'bosch2lox';
    var lt = c.loxone_text || {}; $('t_en').value = lt.enabled ? '1' : '0'; $('t_in').value = lt.input || '';
    api('/api/miniservers').then(function (r) { $('t_ms').innerHTML = (r.result || []).map(function (m) {
      return '<option value="' + esc(m.no) + '">' + esc(m.no + ' – ' + (m.name || '') + ' (' + m.ip + ')') + '</option>'; }).join('') || '<option value="1">1</option>';
      $('t_ms').value = lt.miniserver || '1'; }).catch(function () {});
    $('points').value = (c.points || []).map(function (p) { return p.id + ' = ' + p.path; }).join('\n');
    var h = '';
    MODE_ORDER.forEach(function (k) { var m = c.modes[k] || {};
      h += '<div class="box"><h3>' + esc(mlabel(k, m)) + ' <span class="muted">(' + k + ', číslo ' + m.num + ')</span></h3>' +
        '<div class="muted">' + esc(MODE_HELP[k] || '') + '</div>' +
        '<label class="muted">Zápis</label><textarea data-role="none" id="mw_' + k + '">' + esc(rowsToText(m.writes)) + '</textarea>' +
        '<label class="muted">Rozpoznání</label><textarea data-role="none" id="mm_' + k + '">' + esc(rowsToText(m.match)) + '</textarea></div>'; });
    $('modes').innerHTML = h;
    loxHelp();
  });
}

function loadState() {
  api('/api/details').then(function (d) {
    var s = d.state, rows = '';
    $('svc').innerHTML = '<span class="dot ' + (s.online ? (s.auth ? 'on' : 'err') : 'off') + '"></span>' +
      (s.online ? (s.auth ? 'Modul odpovídá, přihlášení OK' : 'Modul odpovídá, přihlášení se nezdařilo') : 'Modul nedostupný') +
      (s.error ? ' – ' + esc(s.error) : '') + ' · verze ' + esc(d.version) +
      (s.last_poll ? ' · poslední čtení ' + new Date(s.last_poll * 1000).toLocaleTimeString() : '');
    DETAILS = d; renderGuide(); if (CFG) loxHelp();
    var label = s.mode ? mlabel(s.mode, d.modes[s.mode]) : 'neznámý';
    rows += '<tr><th style="width:30%">Režim</th><td>' + esc(label) + ' (mode_num = ' + s.mode_num + ')</td></tr>';
    var fl = ['<span class="dot on"></span>bez poruchy', '<span class="dot" style="background:#f39c12"></span>požadována údržba / hlášení', '<span class="dot err"></span>PORUCHA'][s.fault] || '';
    rows += '<tr><th>Poruchy</th><td>' + fl + ' (fault = ' + s.fault + (s.fault_code ? ', kód ' + s.fault_code : '') + ')' +
      (d.faults_decoded || []).map(faultBox).join('') + '</td></tr>';
    (CFG ? CFG.points : []).forEach(function (p) {
      var e = d.point_errors[p.id];
      rows += '<tr><th>' + esc((d.point_desc || {})[p.id] || p.id) + '</th><td>' + (e ? '<span class="muted">' + esc(e) + '</span>' :
        ((d.point_text || {})[p.id] != null ? esc(d.point_text[p.id]) + ' (= ' + esc(s[p.id]) + ')' : esc(s[p.id]))) +
        ' <span class="muted">' + esc(p.id) + ' · ' + esc(p.path) + '</span></td></tr>'; });
    var tb = document.querySelector('#statetable tbody'), opened = {};
    tb.querySelectorAll('details[open]').forEach(function (x) { opened[x.getAttribute('data-k')] = 1; });
    tb.innerHTML = rows;
    tb.querySelectorAll('details').forEach(function (x) { if (opened[x.getAttribute('data-k')]) x.open = true; });
    var b = '';
    MODE_ORDER.forEach(function (k) { var m = d.modes[k]; if (!m) return;
      b += '<button data-role="none" ' + (m.ready ? '' : 'class="sec" title="Režim zatím nemá nastavený zápis"') +
        ' onclick="setMode(\'' + k + '\')">' + esc(mlabel(k, m)) + '</button>'; });
    $('modebtns').innerHTML = b;
  }).catch(function (e) { $('svc').innerHTML = '<span class="dot err"></span>' + esc(e.message); });
}

function faultBox(f) {
  var lvl = {Customer: 'může řešit uživatel', Installer: 'pro servis'}[f.level] || '';
  var h = '<div class="box"><b>' + esc(f.label || f.code) + '</b>' + (f.title ? ' – ' + esc(f.title) : (f.known === false ? ' – neznámý kód' : ''));
  var meta = [];
  if (f.title_en && f.title_en !== f.title) meta.push(esc(f.title_en));
  if (lvl) meta.push(lvl);
  if (f.time) meta.push('od ' + esc(f.time.replace('T', ' ')));
  if (meta.length) h += '<br><span class="muted">' + meta.join(' · ') + '</span>';
  if (f.description) h += '<br><span class="desc">' + esc(f.description) + '</span>';
  if ((f.alternatives || []).length) h += '<details data-k="' + esc(f.label || f.code) + '"><summary>Možné příčiny a postup (' + f.alternatives.length + ', anglicky)</summary><table><thead><tr><th>Příčina</th><th>Postup</th></tr></thead><tbody>' +
    f.alternatives.map(function (a) { return '<tr><td>' + esc(a.reason) + '</td><td>' + esc(a.action) + '</td></tr>'; }).join('') + '</tbody></table></details>';
  if (f.raw) h += '<span class="muted">' + esc(JSON.stringify(f.raw)) + '</span>';
  return h + '</div>';
}
function lookupCode() {
  var c = $('ec_code').value.trim(); if (!c) return;
  api('/api/errorcode/' + encodeURIComponent(c)).then(function (r) { var f = r.result; f.label = String(f.code || c);
    $('ec_res').innerHTML = f.known ? faultBox(f) : '<div class="box">Kód ' + esc(c) + ' v tabulce není.</div>'; }).catch(function (e) { msg(e.message, false); });
}
function testText() { api('/api/loxone_text/test').then(function (r) { msg('Zkušební text: ' + r.result, r.ok); }).catch(function (e) { msg(e.message, false); }); }

function setMode(k) {
  if (!confirm('Přepnout tepelné čerpadlo do režimu „' + mlabel(k) + '“?')) return;
  api('/api/mode/' + k).then(function (r) { msg('Režim ' + k + ' odeslán (' + r.result.written + ' zápis/y)', true); setTimeout(loadState, 3000); })
    .catch(function (e) { msg('Přepnutí se nezdařilo: ' + e.message, false); });
}

var SECRETS = null;
function togglePw(id, btn) {
  var el = $(id);
  if (el.type === 'text') { el.type = 'password'; btn.style.opacity = 1; return; }
  var show = function () { el.type = 'text'; btn.style.opacity = .6; };
  if (el.value) { show(); return; }
  var load = SECRETS ? Promise.resolve(SECRETS) : api('/api/secrets').then(function (s) { SECRETS = s; return s; });
  load.then(function (s) { var v = id === 'd_gw' ? s.gateway_password : s.private_password;
    if (v) el.value = v; show(); }).catch(function (e) { msg(e.message, false); });
}

function setUserPw() {
  var pw = $('newpw').value.trim();
  if (!/^[A-Za-z0-9]{8,32}$/.test(pw)) { msg('Heslo: 8–32 znaků, jen písmena a číslice', false); return; }
  if (!confirm('Uložit toto osobní heslo přímo do IP-Modulu? Stejné heslo pak případně použij i v aplikaci Bosch.')) return;
  api('/api/userpassword', 'POST', {password: pw}).then(function () { SECRETS = null; msg('Osobní heslo uloženo do modulu i do pluginu', true);
    return loadConfig(); }).then(function () { setTimeout(runTest, 2500); }).catch(function (e) { msg('Nastavení hesla se nezdařilo: ' + e.message, false); });
}

function saveDevice() {
  var dev = {host: $('d_host').value.trim()};
  if ($('d_gw').value) dev.gateway_password = $('d_gw').value;
  if ($('d_priv').value) dev.private_password = $('d_priv').value;
  api('/api/config', 'POST', {device: dev}).then(function () { SECRETS = null; msg('Uloženo', true); return loadConfig(); })
    .then(function () { setTimeout(loadState, 1500); }).catch(function (e) { msg(e.message, false); });
}

function runTest() {
  $('testres').innerHTML = '<span class="muted">Testuji…</span>';
  api('/api/test').then(function (r) { var t = r.result, h = '<div class="box">';
    h += '<b>' + esc(t.hint) + '</b><br>';
    h += 'Dostupnost: ' + (t.reachable ? 'ano' : 'ne') + ' · /gateway/uuid HTTP ' + esc(t.uuid_http) +
      ' · dešifrování s uloženými hesly: ' + (t.auth ? 'OK' : 'NE');
    if (t.auth_empty_private !== null) h += ' · s prázdným osobním heslem: ' + (t.auth_empty_private ? 'OK' : 'NE');
    if (!t.auth && t.auth_empty_private) h += '<div style="margin-top:8px"><b>V modulu není nastavené osobní heslo</b> (spárováno jen přes cloud). ' +
      'Můžeš ho nastavit přímo odsud (8–32 písmen/číslic, bez speciálních znaků):<div class="pw" style="max-width:420px; margin-top:4px">' +
      '<input type="text" id="newpw" data-role="none" autocomplete="off" placeholder="nové osobní heslo">' +
      '<button data-role="none" onclick="setUserPw()">Nastavit v modulu</button></div></div>';
    h += '<br><span class="muted">Kořenové cesty: ' + Object.keys(t.roots).map(function (k) { return esc(k) + ' ' + esc(t.roots[k]); }).join(' · ') + '</span></div>';
    $('testres').innerHTML = h; }).catch(function (e) { $('testres').innerHTML = '<div class="box">' + esc(e.message) + '</div>'; });
}

function scanStart() { api('/api/scan/start').then(function () { scanPoll(); }).catch(function (e) { msg(e.message, false); }); }
function scanStop() { api('/api/scan/stop').then(function () { msg('Průzkum zastaven', true); }); }
function scanPoll() {
  api('/api/scan').then(function (r) { var s = r.result;
    $('scanstate').textContent = s.running ? ('Probíhá… prošlo ' + s.visited + ', ve frontě ' + s.pending + ' – ' + s.current)
      : (s.finished ? 'Hotovo.' : '');
    if (s.running) setTimeout(scanPoll, 2000); else if (s.finished) scanLoad(); });
}
function scanLoad() { api('/api/scan/result').then(function (r) { SCAN = r;
  var errs = Object.keys(r.errors || {}).length;
  renderGuide();
  $('scanstate').textContent = (r.leaves || []).length + ' hodnot, ' + errs + ' nepřístupných cest' + (r.finished ? ' (' + new Date(r.finished * 1000).toLocaleString() + ')' : '');
  scanRender(); }); }
function scanRender() {
  if (!SCAN) return; var f = $('scanfilter').value.toLowerCase(), w = $('scanw').checked, h = '';
  (SCAN.leaves || []).forEach(function (l) {
    if (w && !l.writeable) return;
    var js = JSON.stringify(l).toLowerCase(); if (f && js.indexOf(f) < 0) return;
    var rng = l.allowedValues ? l.allowedValues.join(', ') : ((l.minValue != null) ? (l.minValue + ' … ' + l.maxValue + ' ' + (l.unitOfMeasure || '')) : '');
    var val = (typeof l.value === 'object') ? JSON.stringify(l.value).slice(0, 120) : l.value;
    h += '<tr><td><code class="' + (l.writeable ? 'w' : '') + '">' + esc(l.id) + '</code></td><td class="desc">' + esc(l.desc || '') + '</td><td>' + esc(val) + ' ' + esc(l.unitOfMeasure || '') +
      '</td><td class="muted">' + esc(rng) + '</td><td><button data-role="none" class="sec" onclick="pick(\'' + esc(l.id) + '\')">Použít</button></td></tr>'; });
  document.querySelector('#scantable tbody').innerHTML = h || '<tr><td colspan="5" class="muted">Nic nenalezeno</td></tr>';
}
function pick(p) { $('r_path').value = p; $('r_path').scrollIntoView({behavior: 'smooth', block: 'center'}); }

function rawGet() { api('/api/get?path=' + encodeURIComponent($('r_path').value.trim())).then(function (r) {
  $('rawres').style.display = 'block'; $('rawres').textContent = JSON.stringify(r.result, null, 2); }).catch(function (e) { msg(e.message, false); }); }
function rawSet() {
  if (!confirm('Opravdu zapsat ' + $('r_val').value + ' do ' + $('r_path').value + '?')) return;
  api('/api/set?path=' + encodeURIComponent($('r_path').value.trim()) + '&value=' + encodeURIComponent($('r_val').value.trim()))
    .then(function () { msg('Zapsáno', true); rawGet(); }).catch(function (e) { msg('Zápis se nezdařil: ' + e.message, false); }); }

function suggestModes() {
  api('/api/suggest').then(function (r) { var g = r.result, n = '';
    if (g.notes.indexOf('no_scan') >= 0) n = 'Nejdřív spusťte Průzkum zařízení.';
    else if (g.notes.indexOf('no_switch') >= 0) n = 'V průzkumu není zapisovatelná hodnota suWiSwitchMode – toto zařízení přepínání režimu po síti nenabízí, nebo ho místně nezpřístupňuje. Režimy lze vyplnit ručně.';
    else { MODE_ORDER.forEach(function (k) { var m = g.modes[k] || {writes: [], match: []};
        $('mw_' + k).value = rowsToText(m.writes); $('mm_' + k).value = rowsToText(m.match); });
      n = 'Režimy jsou předvyplněné' + (g.notes.indexOf('no_cooling') >= 0 ? ' (zařízení nenabízí chlazení)' : '') + '. Zkontrolujte je a klikněte na „Uložit režimy, hodnoty a nastavení“.'; }
    if (g.points.length && confirm('Předvyplnit i sledované hodnoty (' + g.points.map(function (p) { return p.id; }).join(', ') + ')?'))
      $('points').value = g.points.map(function (p) { return p.id + ' = ' + p.path; }).join('\n');
    $('suggestnote').innerHTML = '<div class="box">' + esc(n) + '</div>';
  }).catch(function (e) { msg(e.message, false); });
}

function renderGuide() {
  if (!DETAILS || !CFG) return;
  var s = DETAILS.state, ready = MODE_ORDER.some(function (k) { return (DETAILS.modes[k] || {}).ready; });
  var scanned = SCAN && (SCAN.leaves || []).length > 0;
  var steps = [
    [s.auth == 1, 'Připojení: zadejte IP adresu modulu a hesla, klikněte na Uložit a Test připojení.'],
    [scanned, 'Průzkum zařízení: klikněte na Spustit průzkum a počkejte na výsledek.'],
    [ready, 'Režimy: klikněte na Navrhnout režimy z průzkumu, zkontrolujte je a uložte.'],
    [null, 'Loxone: postupujte podle oddílu Napojení na Loxone (dvě šablony k importu).']];
  $('guidelist').innerHTML = steps.map(function (x) { return '<li class="' + (x[0] ? 'done' : 'todo') + '">' +
    (x[0] ? '✔ ' : '') + esc(x[1]) + '</li>'; }).join('');
}

function saveAll() {
  var modes = {};
  MODE_ORDER.forEach(function (k) { modes[k] = {writes: textToRows($('mw_' + k).value), match: textToRows($('mm_' + k).value)}; });
  var pts = $('points').value.split('\n').map(function (l) { l = l.trim(); if (!l) return null; var i = l.indexOf('=');
    return {id: l.slice(0, i).trim(), path: l.slice(i + 1).trim()}; }).filter(Boolean);
  var body = {http_port: +$('s_port').value, poll_interval: +$('s_poll').value, api_key: $('s_key').value, loglevel: $('s_log').value,
    udp: {enabled: $('u_en').value === '1', host: $('u_host').value, port: +$('u_port').value || 0, prefix: $('u_prefix').value},
    loxone_text: {enabled: $('t_en').value === '1', miniserver: $('t_ms').value || '1', input: $('t_in').value.trim()},
    points: pts, modes: modes};
  var portChanged = CFG && body.http_port !== CFG.http_port;
  api('/api/config', 'POST', body).then(function () { msg('Uloženo' + (portChanged ? ' – restartuji kvůli změně portu' : ''), true);
    if (portChanged) restartSvc(); return loadConfig(); }).then(function () { setTimeout(loadState, 2000); })
    .catch(function (e) { msg(e.message, false); });
}
function restartSvc() { fetch('ajax.php?action=restart').then(function (r) { return r.json(); })
  .then(function (j) { msg('Služba: ' + j.output, true); setTimeout(function () { loadConfig().then(loadState); }, 2500); }); }
function loxHelp() {
  var base = 'http://' + location.hostname + ':' + CFG.http_port, key = CFG.api_key ? '?key=' + CFG.api_key : '', h = '<div class="wiz">';
  var ready = MODE_ORDER.filter(function (k) { return ((CFG.modes[k] || {}).writes || []).length; });
  h += '<p><b>A) Přepínání režimu z Loxone (virtuální výstup)</b></p><ol>' +
    '<li>Stáhněte šablonu: <a href="ajax.php?path=%2Fapi%2Floxone%2Fvo.xml&download=VO_Bosch2Lox.xml"><button data-role="none" class="sec">VO_Bosch2Lox.xml</button></a></li>' +
    '<li>V Loxone Configu označte ve stromu periferií <i>Virtuální výstupy</i>, nahoře zvolte <i>Předdefinovaná zařízení → Importovat šablonu</i> a vyberte stažený soubor.</li>' +
    '<li>Znovu otevřete <i>Předdefinovaná zařízení</i> a vložte „Bosch tepelné čerpadlo“. Vznikne virtuální výstup s příkazy:' +
    '<table><thead><tr><th>Příkaz</th><th>Co udělá</th><th>Adresa</th></tr></thead><tbody>' +
    (ready.length ? ready : MODE_ORDER).map(function (k) { return '<tr><td>' + esc(mlabel(k)) + '</td><td class="desc">' + esc(MODE_HELP[k]) +
      '</td><td><code>' + esc(base) + '/api/mode/' + k + esc(key) + '</code></td></tr>'; }).join('') + '</tbody></table>' +
    (ready.length ? '' : '<span class="muted">Režimy zatím nejsou nastavené – šablona je obsahuje všechny, ale fungovat budou až po nastavení v oddílu Režimy.</span>') + '</li>' +
    '<li>Příkaz se odešle při náběžné hraně (impulzu) na vstupu výstupu. Zapojte na něj tlačítko nebo logiku; příkazy pro různé režimy nesmí být sepnuté současně.</li></ol>';
  h += '<p><b>B) Stav čerpadla v Loxone (virtuální HTTP vstup)</b></p><ol>' +
    '<li>Stáhněte šablonu: <a href="ajax.php?path=%2Fapi%2Floxone%2Fvi.xml&download=VI_Bosch2Lox.xml"><button data-role="none" class="sec">VI_Bosch2Lox.xml</button></a></li>' +
    '<li>V Loxone Configu označte <i>Virtuální vstupy</i>, zvolte <i>Předdefinovaná zařízení → Importovat šablonu</i> a pak šablonu vložte stejně jako u výstupu.</li>' +
    '<li>Vzniknou tyto vstupy (čtou se z <code>' + esc(base) + '/api/status</code>):' +
    '<table><thead><tr><th>Hodnota</th><th>Význam</th><th>Rozpoznání příkazem</th></tr></thead><tbody>' +
    '<tr><td>mode_num</td><td class="desc">aktuální režim: 1 vytápění, 2 chlazení, 3 trvalé léto, 0 neznámý</td><td><code>"mode_num":\\v</code></td></tr>' +
    '<tr><td>online</td><td class="desc">1 = IP modul odpovídá v síti</td><td><code>"online":\\v</code></td></tr>' +
    '<tr><td>auth</td><td class="desc">1 = přihlášení k modulu funguje (hesla sedí)</td><td><code>"auth":\\v</code></td></tr>' +
    '<tr><td>fault</td><td class="desc">poruchy čerpadla: 0 = v pořádku, 1 = požadována údržba / hlášení, 2 = porucha</td><td><code>"fault":\\v</code></td></tr>' +
    '<tr><td>fault_code</td><td class="desc">číselný kód první aktivní poruchy (0 = žádná); význam je v návodu k čerpadlu</td><td><code>"fault_code":\\v</code></td></tr>' +
    (CFG.points || []).map(function (p) { var lg = ((DETAILS || {}).point_legend || {})[p.id];
      return '<tr><td>' + esc(p.id) + '</td><td class="desc">' + esc(((DETAILS || {}).point_desc || {})[p.id] || p.path) +
      (lg ? '<br><i>čísla: ' + esc(lg.map(function (v, i) { return i + ' = ' + v; }).join(', ')) + '</i>' : '') +
      '</td><td><code>"' + esc(p.id) + '":\\v</code></td></tr>'; }).join('') + '</tbody></table></li>' +
    '<li>Pro zobrazení v aplikaci zapojte <i>mode_num</i> do bloku Stav (1 = Vytápění, 2 = Chlazení, 3 = Léto) a <i>auth</i> = 0 použijte jako hlášení ztráty spojení.</li>' +
    '<li>Hlášení poruch: na vstup <i>fault</i> zapojte blok „Větší než“ (hodnota 0) a v jeho vlastnostech vyplňte zprávu při zapnutí – Loxone pošle notifikaci, jakmile čerpadlo ohlásí poruchu.</li></ol>';
  h += '<p><b>D) Text poruchy</b> – Loxone neumí z HTTP vstupu přečíst text, proto ho plugin umí poslat sám: v Loxone Configu vytvořte ' +
    '<i>virtuální textový vstup</i>, v Nastavení pluginu zapněte „Text poruchy do Loxone“, vyberte Miniserver a zadejte UUID (nebo jednoduchý název bez mezer a lomítek) vstupu. ' +
    'Plugin pošle např. <code>A01-5246 Poplach Z1: elektrický dotop E2 …</code>, bez poruchy <code>-</code>. Použije přihlášení k Miniserveru uložené v LoxBerry. ' +
    'Stejný text je i v <code>/api/status</code> jako <code>fault_text</code>.' +
    ((DETAILS || {}).text_status ? ' Poslední odeslání: ' + esc(DETAILS.text_status) + '.' : '') + '</p>';
  h += '<p><b>Další příkazy</b> – libovolnou zapisovatelnou hodnotu z průzkumu lze nastavit příkazem <code>' + esc(base) +
    '/api/set?path=&lt;cesta&gt;&amp;value=&lt;hodnota&gt;' + esc(key ? '&key=' + CFG.api_key : '') + '</code>.' +
    (EXTRA.length ? ' Šablona výstupu už obsahuje:<table><tbody>' + EXTRA.map(function (c) { return '<tr><td>' + esc(c.title) + (c.analog ? '<br><i>analogový příkaz: &lt;v&gt; = hodnota vstupu (' + esc(c.min + '–' + c.max) + '), mimo rozsah plugin ořízne</i>' : '') + '</td><td><code>' + esc(base + c.url) + '</code></td></tr>'; }).join('') + '</tbody></table>' +
      '<p><b>E) Teplá voda</b> – režimy TV (Vypnuto / Komfort / Eco / Eco+) zapojte na rádiová tlačítka; stav <code>dhw_mode</code> je poloha v seznamu režimu (0 Off, 1 low = Komfort, 2 high = Eco, 3 vlastní program, 4 eco = Eco+). ' +
      'Analogové příkazy (teplota a délka jednorázového ohřevu, teploty režimů) napojte na virtuální vstup nebo blok Analogový; Loxone je pošle při každé změně hodnoty. Hodnota se pak objeví ve stavech <code>dhw_charge_setpoint</code>, <code>dhw_charge_duration</code> a <code>dhw_level_*</code>.</p>' : '') + '</p>';
  h += '<p><b>C) Volitelně UDP</b> – je-li v Nastavení zapnuté, plugin posílá změny jako <code>' + esc(CFG.udp.prefix || 'bosch2lox') +
    '/&lt;hodnota&gt;=&lt;číslo&gt;</code>. Rozpoznání ve virtuálním UDP vstupu např. <code>' + esc(CFG.udp.prefix || 'bosch2lox') + '/mode_num=\\v</code>. HTTP vstup pak není potřeba.</p></div>';
  $('loxhelp').innerHTML = h;
}
function loadLog() { api('/api/log?lines=200').then(function (r) { $('log').textContent = r.text || ''; $('log').scrollTop = 1e9; }); }

api('/api/commands').then(function (r) { EXTRA = r.result || []; if (CFG) loxHelp(); }).catch(function () {});
api('/api/scan/result').then(function (r) { if ((r.leaves || []).length) { SCAN = r; scanRender(); renderGuide(); } }).catch(function () {});
loadConfig().then(loadState).then(loadLog).catch(function (e) { $('svc').innerHTML = '<span class="dot err"></span>' + esc(e.message); });
setInterval(loadState, 20000);
</script>
<?php
LBWeb::lbfooter();
?>
