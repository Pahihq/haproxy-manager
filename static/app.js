'use strict';

const countryDisplayNames = new Intl.DisplayNames(['ru'], {type: 'region'});
const countryCodes = ('AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV BW BY BZ CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO FR GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE JM JO JP KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO RS RU RW SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN TO TR TT TV TW TZ UA UG UM US UY UZ VA VC VE VG VI VN VU WF WS XK YE YT ZA ZM ZW').split(' ');
const regionalIndicatorStart = 0x1f1e6;
const countryList = countryCodes.map(code=>({
  code,
  label:countryDisplayNames.of(code),
  flag:String.fromCodePoint(...[...code].map(letter=>regionalIndicatorStart+letter.charCodeAt(0)-65)),
})).sort((a,b)=>a.label.localeCompare(b.label,'ru'));
const countriesByCode = new Map(countryList.map(country=>[country.code,country]));
const countriesByFlag = new Map(countryList.map(country=>[country.flag,country]));

function readRouteName(name){
  const value=String(name??'');
  const flag=Array.from(value).slice(0,2).join('');
  const country=countriesByFlag.get(flag);
  if(!country||!value.startsWith(flag+' '))return {label:value};
  return {label:value.slice(flag.length+1),country};
}

function storeRouteName(label,code){
  const country=countriesByCode.get(code);
  const title=label.trim()||country?.label||'';
  return country?country.flag+' '+title:title;
}

;
'use strict';
const $=s=>document.querySelector(s);
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const paths={overview:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',routes:'M4 7h15m-4-4 4 4-4 4 M20 17H5m4-4-4 4 4 4',server:'M4 3h16v7H4z M4 14h16v7H4z M7 6.5h.01 M7 17.5h.01 M12 6.5h5 M12 17.5h5',history:'M3 11a9 9 0 1 1 2 7 M3 4v7h7 M12 7v5l3 2',book:'M3 4h6a3 3 0 0 1 3 3v14a4 4 0 0 0-4-2H3z M21 4h-6a3 3 0 0 0-3 3v14a4 4 0 0 1 4-2h5z',settings:'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8 M12 2v3 M12 19v3 M2 12h3 M19 12h3 M5 5l2 2 M17 17l2 2 M5 19l2-2 M17 7l2-2',plus:'M12 5v14 M5 12h14',refresh:'M20 7v5h-5 M4 17v-5h5 M5 8a8 8 0 0 1 13-3l2 3 M19 16a8 8 0 0 1-13 3l-2-3',close:'M6 6l12 12 M18 6 6 18',logout:'M9 5H4v14h5 M10 12h11 M17 8l4 4-4 4',sun:'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8 M12 2v2 M12 20v2 M2 12h2 M20 12h2 M5 5l1.5 1.5 M17.5 17.5 19 19 M5 19l1.5-1.5 M17.5 6.5 19 5',moon:'M20 14a8 8 0 0 1-10-10 8 8 0 1 0 10 10',menu:'M4 6h16 M4 12h16 M4 18h16',info:'M12 11v6 M12 7h.01 M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18',check:'M5 12l4 4L19 6',arrow:'M5 12h14 M13 6l6 6-6 6',download:'M12 3v12 M7 10l5 5 5-5 M4 17v4h16v-4',upload:'M12 17V5 M7 10l5-5 5 5 M4 17v4h16v-4',activity:'M2 12h5l3-8 4 16 3-8h5',search:'M10 3a7 7 0 1 0 0 14 7 7 0 0 0 0-14 M15 15l6 6',shield:'M12 2 3 6v6c0 5 9 9 9 9s9-4 9-9V6z M8 12l3 3 5-6',copy:'M8 8h13v13H8z M4 16H2V2h14v2'};
const icon=(name,cls='')=>`<svg class="icon ${cls}" viewBox="0 0 24 24" aria-hidden="true"><path d="${paths[name]||paths.info}"/></svg>`;
const nav=[['overview','Обзор','overview'],['monitor','Мониторинг','activity'],['routes','Направления','routes'],['hosts','Серверы-релеи','server'],['history','Журнал','history'],['docs','Документация','book'],['settings','Доступ','settings']];
const titles={monitor:['Мониторинг серверов','Загрузка, память, диски и состояние каждого релейного сервера.'],overview:['Обзор сети','Состояние релеев и трафик направлений.'],routes:['Направления','Маршруты трафика, состояние нод и лимиты скорости.'],hosts:['Серверы-релеи','Подключение релеев и применение конфигурации.'],history:['Журнал изменений','Что изменилось в сети и к какой конфигурации можно вернуться.'],docs:['Как пользоваться панелью','Короткие инструкции — от первого подключения до ограничения скорости.'],settings:['Доступ и безопасность','Токены API, ключ SSH и пароль администратора.']};
let csrf='',data={hosts:[],routes:[],history:[],series:[],node_series:[]},view='overview',hostFilter='',routeSearch='',rangeHours=24,trafficMode='download',selectedNodes=null,docId='start',docSearch='',polling=false,toastTimer,hoverTime=null;
let keyboardMode=false;
let protocolFilter='',historyFilter='';
const selectedRoutes=new Set();
const notificationButton=document.createElement('button');
notificationButton.type='button';
notificationButton.id='notifications';
notificationButton.className='icon-button notification-button';
$('#theme-toggle').before(notificationButton);
const proto=r=>r.protocol||'tcp';
const protoLabel=p=>({tcp:'TCP',udp:'UDP',websocket:'WS / WSS'}[p]||'TCP');
const protocolDescription={tcp:'Передаёт TCP-соединение без изменения данных. TLS и Reality остаются на ноде.',udp:'Передаёт UDP-датаграммы отдельным сервисом. Один входной UDP-порт ведёт на одну ноду.',websocket:'Прозрачно передаёт готовый WebSocket / WSS. Путь, Host и TLS настраиваются в клиенте и на ноде.'};
const COLORS=['--c0','--c1','--c2','--c3','--c4','--c5'];
function bytes(value){let n=Number(value)||0,i=0;const u=['Б','КиБ','МиБ','ГиБ','ТиБ'];while(n>=1024&&i<4){n/=1024;i++}return `${n.toLocaleString('ru-RU',{maximumFractionDigits:i?1:0})} ${u[i]}`}
function mbps(value){return ((Number(value)||0)*8/1e6).toLocaleString('ru-RU',{maximumFractionDigits:1})}
function num(value){return (Number(value)||0).toLocaleString('ru-RU')}
function stamp(ts,full=false){return new Date(ts*1000).toLocaleString('ru-RU',{timeZone:'UTC',...(full?{day:'2-digit',month:'2-digit'}:{}),hour:'2-digit',minute:'2-digit'})}
function hostName(id){return data.hosts.find(h=>h.id===id)?.name||'Удалённый сервер'}
function online(h){return h&&h.status==='online'&&(data.demo||data.now-h.last_seen<90)}
function pending(h){return h&&h.revision!==h.applied_revision}
function isLive(r){const h=data.hosts.find(h=>h.id===r.host_id);return online(h)&&r.live&&(data.demo||data.now-r.live.ts<90)}
function toast(message){$('#toast').textContent=message;$('#toast').hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('#toast').hidden=true,6500)}
async function api(path,payload){const response=await fetch('/api/'+path,{method:payload===undefined?'GET':'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:payload===undefined?undefined:JSON.stringify(payload)});let result;try{result=await response.json()}catch{throw Error('Сервер не ответил. Обновите страницу или повторите действие.')}if(!response.ok){if(response.status===401&&path!=='login')showLogin();throw Error(result.error||'Не удалось выполнить действие')}return result}
function showLogin(){
  closeDialog();
  selectedRoutes.clear();
  $('#app').hidden=true;
  $('#login').hidden=false;
  $('.skip-link').hidden=true;
  document.title='Вход — WOW HAProxy';
  if(matchMedia('(pointer: fine)').matches)$('#login-form [name=username]').focus();
}
async function enter(){const s=await api('session');const passkeys=s.passkeys&&supportsPasskeys;$('#passkey-login').hidden=!passkeys;$('#passkey-register').hidden=!passkeys;if(!s.authenticated)return showLogin();csrf=s.csrf;$('#login').hidden=true;$('#app').hidden=false;$('.skip-link').hidden=false;$('#content').innerHTML='<div class="loading-state">Получаем состояние сети…<div class="loading-placeholder"></div><div class="loading-placeholder wide"></div></div>';await refresh()}
async function refresh(){if(polling)return;polling=true;$('#refresh').disabled=true;try{data=await api('state?hours='+rangeHours);render();$('#updated').textContent='Обновлено в '+new Date().toLocaleTimeString('ru-RU',{hour:'2-digit',minute:'2-digit'})}catch(e){toast(e.message)}finally{polling=false;$('#refresh').disabled=false}}
function routeStatus(r){if(!r.enabled)return '<span class="status neutral">Отключено</span>';if(pending(data.hosts.find(h=>h.id===r.host_id)))return '<span class="status warning">Не применено</span>';if(!isLive(r))return '<span class="status neutral">Ожидаем данные</span>';if(proto(r)==='udp')return r.live.health==='READY'?'<span class="status">UDP-сервис готов</span>':'<span class="status danger">Нужна проверка</span>';return String(r.live.health).startsWith('UP')?'<span class="status">Работает</span>':'<span class="status danger">Нода недоступна</span>'}
function hostStatus(h){return online(h)?'<span class="status">В сети</span>':`<span class="status ${h.status==='unknown'?'neutral':'danger'}">${h.status==='unknown'?'Не подключён':'Нет связи'}</span>`}
function limitText(r){const u=r.upload_mbps||0,d=r.download_mbps||0;if(!u&&!d)return 'Без лимита';if(u===d)return `${num(d)} Мбит/с<small>в каждую сторону</small>`;return `${d?num(d):'∞'} / ${u?num(u):'∞'} Мбит/с<small>клиенту / от клиента</small>`}
function summary(){const today=data.totals?.today??data.routes.reduce((s,r)=>s+(r.today||0),0),month=data.totals?.month??0;const rate=data.routes.reduce((s,r)=>s+(isLive(r)?r.live.rate_in+r.live.rate_out:0),0);const sessions=data.routes.reduce((s,r)=>s+(isLive(r)?r.live.sessions:0),0);return `<section class="summary-strip" aria-label="Сводка сети"><div class="summary-item"><span class="summary-label">${icon('download')}Трафик сегодня</span><div class="summary-value">${bytes(today)}</div><small class="summary-note">Загрузка и отправка вместе</small></div><div class="summary-item"><span class="summary-label">${icon('history')}За текущий месяц</span><div class="summary-value">${bytes(month)}</div><small class="summary-note">С первого числа, по UTC</small></div><div class="summary-item"><span class="summary-label">${icon('activity')}Скорость сейчас</span><div class="summary-value">${mbps(rate)}<span class="unit">Мбит/с</span></div><small class="summary-note">${num(sessions)} активных соединений</small></div><div class="summary-item"><span class="summary-label">${icon('server')}Релеи в сети</span><div class="summary-value">${data.hosts.filter(online).length}<span class="unit">из ${data.hosts.length}</span></div><small class="summary-note positive">${data.routes.length} направлений настроено</small></div></section>`}
function relaySnapshot(){
  const rows=data.hosts.map(host=>{
    const routeCount=data.routes.filter(route=>route.host_id===host.id).length;
    return `<li><span class="relay-list-icon">${icon('server')}</span>
      <div class="relay-list-name"><strong>${esc(host.name)}</strong><small>Направления: ${num(routeCount)}</small></div>
      ${hostStatus(host)}</li>`;
  }).join('');
  return `<section class="panel relay-snapshot" aria-labelledby="relays-heading">
    <div class="panel-head"><h2 id="relays-heading">Состояние релеев</h2></div>
    ${rows?`<ul class="relay-list">${rows}</ul>`:'<div class="empty">Добавьте релей, чтобы видеть его состояние.</div>'}
    <div class="relay-snapshot-footer"><button class="link-button" data-view="hosts">Все серверы ${icon('arrow')}</button></div>
  </section>`;
}
function pendingNotice(){
  const hosts=data.hosts.filter(pending);
  if(!hosts.length)return '';
  const only=hosts.length===1?hosts[0]:null;
  return `<div class="status-note"><div>${icon('info')}<p><strong>Изменения ещё не применены</strong>
    <small>${hosts.map(h=>esc(h.name)).join(', ')} · Сохранение обновляет черновик. Применение обновляет релей.</small></p></div>
    <span class="pending-actions">${only?
      `<button data-action="apply" data-id="${esc(only.id)}">Применить на ${esc(only.name)}${icon('arrow')}</button>`:
      `<button data-action="view-hosts">Выбрать сервер</button><button class="primary" data-action="apply-pending-hosts">Применить на всех (${hosts.length})</button>`}</span></div>`;
}
function confirmApplyPendingHosts(){
  const hosts=data.hosts.filter(pending);
  if(!hosts.length)return;
  const remaining=new Map(hosts.map(host=>[host.id,host]));
  let applied=0;
  confirmAction('Применить изменения на всех релеях?',
    hosts.map(host=>host.name).join(', ')+'. Панель последовательно проверит и применит черновики. При ошибке она продолжит со следующим релеем.',
    async()=>{
      const state=await api('state?hours='+rangeHours);
      const currentHosts=new Map(state.hosts.map(host=>[host.id,host]));
      const errors=[];
      for(const [id,expected] of remaining){
        const current=currentHosts.get(id);
        if(!current||current.revision!==expected.revision){
          errors.push(expected.name+' — черновик изменился. Откройте подтверждение заново.');
          continue;
        }
        try{
          if(pending(current))await api('hosts/apply',{id});
          remaining.delete(id);
          applied++;
        }catch(error){
          errors.push(expected.name+' — '+error.message);
        }
      }
      if(errors.length){
        await refresh();
        throw Error('Применено: '+applied+' из '+hosts.length+'. '+errors.join(' '));
      }
      toast('Конфигурация применена на '+applied+' из '+hosts.length+' релеев');
    },'Применить на всех');
}
function chartNodes(){const valid=new Set(data.routes.map(r=>r.id));return data.routes.filter(r=>r.enabled&&(!selectedNodes||selectedNodes.has(r.id))).map(r=>({...r,color:Math.max(0,data.routes.findIndex(x=>x.id===r.id))%COLORS.length,points:data.node_series.find(s=>s.route_id===r.id)?.points||[]})).filter(r=>valid.has(r.id))}
function pointRate(p){if(!p)return 0;return trafficMode==='download'?p.rate_out:trafficMode==='upload'?p.rate_in:p.rate_in+p.rate_out}
function chartWidth(){
  const contentWidth=$('#content')?.clientWidth||960;
  return Math.max(265,contentWidth-(innerWidth>=1200?310:0)-32);
}
function chartModel(){const nodes=chartNodes(),end=data.now,start=end-rangeHours*3600;const max=Math.max(0,...nodes.flatMap(r=>r.points.map(p=>pointRate(p)*8/1e6)));const top=max?Math.ceil(max*1.15/(max>20?5:1))*(max>20?5:1):5;return {nodes,end,start,top:Math.max(top,1),width:chartWidth(),height:220,left:42,right:12,bottom:25,plotHeight:174}}
function drawChart(){const model=chartModel(),{nodes,start,end,top,left,right,plotHeight,width}=model;const x=ts=>left+(ts-start)/(end-start)*(width-left-right),y=v=>12+plotHeight-v/top*plotHeight;let svg='';for(let i=0;i<5;i++){const value=top-i*top/4,py=y(value);svg+=`<line class="chart-grid" x1="${left}" x2="${width-12}" y1="${py}" y2="${py}"/><text class="chart-axis-text" x="30" y="${py+3}" text-anchor="end">${value.toLocaleString('ru-RU',{maximumFractionDigits:1})}</text>`}for(let i=0;i<5;i++){const ts=start+i*(end-start)/4;const label=rangeHours===168?new Date(ts*1000).toLocaleDateString('ru-RU',{timeZone:'UTC',day:'2-digit',month:'2-digit'}):stamp(ts);svg+=`<text class="chart-axis-text" x="${x(ts)}" y="210" text-anchor="${i===0?'start':i===4?'end':'middle'}">${esc(label)}</text>`}for(const r of nodes){let d='',last=null;for(const p of r.points){if(p.ts<start||p.ts>end)continue;const px=x(p.ts),py=y(pointRate(p)*8/1e6),command=last!==null&&p.ts-last<=data.bucket_seconds*1.8?'L':'M';d+=`${command}${px.toFixed(1)},${py.toFixed(1)} `;last=p.ts}svg+=`<path class="chart-path" stroke="var(${COLORS[r.color]})" d="${d}"/><circle class="chart-dot" data-dot="${r.id}" r="4" fill="var(${COLORS[r.color]})" visibility="hidden"/>`}svg+='<line id="chart-cursor" class="chart-crosshair" y1="12" y2="186" visibility="hidden"/>';const hasPoints=nodes.some(r=>r.points.length);return `<section class="panel chart-panel"><div class="panel-head"><div><h2>Трафик по нодам</h2><p>Каждая линия — отдельная нода назначения</p></div><div class="chart-toolbar"><select id="traffic-mode" class="chart-direction" aria-label="Направление трафика"><option value="download" ${trafficMode==='download'?'selected':''}>Клиентам ↓</option><option value="upload" ${trafficMode==='upload'?'selected':''}>От клиентов ↑</option><option value="total" ${trafficMode==='total'?'selected':''}>Всего ↕</option></select><div class="segmented" role="group" aria-label="Период графика">${[[1,'1 ч'],[6,'6 ч'],[24,'24 ч'],[168,'7 дней']].map(([hours,label])=>`<button data-action="range" data-hours="${hours}" class="${rangeHours===hours?'active':''}" aria-pressed="${rangeHours===hours}">${label}</button>`).join('')}</div></div></div><div class="chart">${hasPoints?`<div class="chart-canvas" id="chart-canvas" tabindex="0" role="group" aria-label="График трафика по нодам. Стрелки влево и вправо выбирают время."><svg viewBox="0 0 ${width} 220" preserveAspectRatio="none" role="img" aria-label="Скорость выбранных нод в мегабитах в секунду">${svg}</svg></div>`:'<div class="chart-empty"><strong>Пока нет данных для графика</strong><span>Выберите ноды в легенде или дождитесь первого сбора статистики.</span></div>'}</div><div class="chart-bottom"><div class="chart-legend" aria-label="Ноды на графике">${data.routes.map((r,i)=>`<button class="legend-button" data-action="toggle-node" data-id="${r.id}" aria-pressed="${!selectedNodes||selectedNodes.has(r.id)}"><span class="swatch node-color-${i%COLORS.length}"></span>${esc(r.name)}</button>`).join('')}</div><span class="chart-units">Скорость, Мбит/с · UTC</span></div><p class="chart-guidance">Нажмите название ноды, чтобы скрыть или показать линию.</p><div id="chart-inspector" class="chart-inspector" aria-live="polite"><span>${innerWidth<=760?"Коснитесь графика, чтобы сравнить ноды в выбранный момент":"Наведите на график, чтобы сравнить ноды в один момент времени"}</span></div></section>`}
function updateInspect(ts){const model=chartModel();const bucket=data.bucket_seconds||300;ts=Math.floor(ts/bucket)*bucket;ts=Math.max(model.start,Math.min(ts,model.end));hoverTime=ts;const x=model.left+(ts-model.start)/(model.end-model.start)*(model.width-model.left-model.right),cursor=$('#chart-cursor');if(cursor){cursor.setAttribute('x1',x);cursor.setAttribute('x2',x);cursor.setAttribute('visibility','visible')}const values=model.nodes.map(r=>{let p=r.points.find(p=>Math.abs(p.ts-ts)<bucket*.7);const dot=$(`[data-dot="${r.id}"]`);if(dot){dot.setAttribute('visibility',p?'visible':'hidden');if(p){dot.setAttribute('cx',x);dot.setAttribute('cy',12+model.plotHeight-pointRate(p)*8/1e6/model.top*model.plotHeight)}}return `<span class="inspect-item"><span class="swatch node-color-${r.color}"></span>${esc(r.name)} <strong>${p?mbps(pointRate(p))+' Мбит/с':'нет данных'}</strong></span>`});$('#chart-inspector').innerHTML=`<strong>${stamp(ts,true)} UTC</strong>${values.join('')}`}
function bindChart(){const el=$('#chart-canvas');if(!el)return;const inspect=e=>{const r=el.getBoundingClientRect(),m=chartModel(),x=(e.clientX-r.left)/r.width*m.width;updateInspect(m.start+(x-m.left)/(m.width-m.left-m.right)*(m.end-m.start))};el.addEventListener('pointermove',inspect);el.addEventListener('pointerdown',inspect);el.addEventListener('keydown',e=>{if(!['ArrowLeft','ArrowRight'].includes(e.key))return;e.preventDefault();updateInspect((hoverTime||data.now)+(e.key==='ArrowRight'?1:-1)*(data.bucket_seconds||300))});el.addEventListener('focus',()=>updateInspect(hoverTime||data.now))}
function filteredRoutes(){
  const query=routeSearch.trim().toLowerCase();
  return data.routes.filter(r=>(!hostFilter||r.host_id===hostFilter)&&(!protocolFilter||proto(r)===protocolFilter)&&
    [r.name,readRouteName(r.name).country?.label,r.upstream,hostName(r.host_id)].join(' ').toLowerCase().includes(query));
}
function syncRouteSelection(){
  const controls=$('#route-selection');
  if(!controls)return;
  const inputs=[...document.querySelectorAll('input[data-select-route]')];
  const visibleCount=inputs.filter(input=>input.checked).length;
  const selectVisible=$('#select-visible-routes');
  selectVisible.disabled=inputs.length===0;
  selectVisible.checked=visibleCount>0&&visibleCount===inputs.length;
  selectVisible.indeterminate=visibleCount>0&&visibleCount<inputs.length;
  $('#route-results').textContent='Показано '+inputs.length+' из '+data.routes.length;
  $('#route-selection-count').textContent='Выбрано: '+selectedRoutes.size;
  $('#delete-selected-routes').disabled=selectedRoutes.size===0;
  $('#clear-selected-routes').disabled=selectedRoutes.size===0;
}
function confirmSelectedRoutes(){
  const routes=data.routes.filter(r=>selectedRoutes.has(r.id));
  if(!routes.length)return;
  const remaining=new Map(routes.map(r=>[r.id,r.name]));
  let deleted=0;
  confirmAction('Удалить выбранные направления?',
    routes.map(r=>r.name).join(', ')+'. Удаление изменит черновик. Для обновления релеев отдельно примените изменения.',
    async()=>{
      const failures=[];
      for(const [id,name] of remaining){
        try{
          await api('routes/delete',{id});
          remaining.delete(id);
          selectedRoutes.delete(id);
          deleted++;
        }catch(error){
          failures.push(name+' — '+error.message);
        }
      }
      if(failures.length){
        await refresh();
        throw Error('Удалено: '+deleted+'. Ошибки: '+failures.join('; '));
      }
      toast('Удалено из черновика: '+deleted);
    },'Удалить ('+routes.length+')');
}
function routeIdentity(route){
  const {country,label}=readRouteName(route.name);
  return `<span class="node-avatar ${country?'country-flag':''}" ${country?`role="img" aria-label="${esc(country.label)}" title="${esc(country.label)}"`:'aria-hidden="true"'}>${country?country.flag:icon('routes')}</span>
    <div><strong>${esc(label)}</strong><span class="endpoint" title="${esc(route.upstream)}:${route.upstream_port}">${esc(route.upstream)}:${route.upstream_port}</span></div>`;
}
function routeTable(routes,selectable=false){if(!routes.length)return `<div class="empty"><strong>${data.routes.length?'Подходящих направлений нет':'Добавьте первое направление'}</strong>${data.routes.length?'Попробуйте другое название или выберите все серверы.':'Выберите релей, укажите ноду и протокол — TCP, UDP или WS/WSS.'}<br><button data-action="new-route">${icon('plus')}Добавить направление</button></div>`;return `<div class="table-scroll"><table class="direction-table"><thead><tr><th>Нода назначения</th><th>Релей / протокол</th><th>Состояние</th><th>Трафик сегодня</th><th>Скорость</th><th>Общая полоса</th><th></th></tr></thead><tbody>${routes.map(r=>`<tr><td><div class="node-heading">${selectable?`<input type="checkbox" class="route-checkbox" data-select-route="${esc(r.id)}" aria-label="Выбрать направление ${esc(r.name)}" ${selectedRoutes.has(r.id)?'checked':''}>`:''}${routeIdentity(r)}</div></td><td><span class="mobile-cell-label">Релей</span>${esc(hostName(r.host_id))}<small><span class="protocol">${protoLabel(proto(r))}</span> · порт ${r.listen_port}</small></td><td><span class="mobile-cell-label">Состояние</span>${routeStatus(r)}</td><td><span class="mobile-cell-label">Сегодня</span>${bytes(r.today)}<small>↑ ${bytes(r.i)} · ↓ ${bytes(r.o)}</small></td><td><span class="mobile-cell-label">Скорость сейчас</span>${mbps(isLive(r)?r.live.rate_in+r.live.rate_out:0)} Мбит/с<small>${num(isLive(r)?r.live.sessions:0)} соединений</small></td><td><span class="mobile-cell-label">Общая полоса</span><span class="limit-value">${limitText(r)}</span></td><td><button class="table-action" data-action="edit-route" data-id="${r.id}">Изменить ${icon('arrow')}</button></td></tr>`).join('')}</tbody></table></div>`}
function routesPanel(overview=false){
  if(overview)return `<section class="panel routes-panel"><div class="panel-head"><h2>Направления</h2>
    <button class="link-button" data-action="view-routes">Все направления ${icon('arrow')}</button></div>${routeTable(data.routes)}</section>`;
  const rows=filteredRoutes();
  return `<section class="panel routes-panel" aria-label="Список направлений">
    <div class="route-filters">
      <label class="filter-field">Поиск<span class="filter-input">${icon('search')}<input id="route-search" class="search-input" type="search" value="${esc(routeSearch)}" placeholder="Нода, домен или страна…"></span></label>
      <label class="filter-field">Релей<select id="host-filter" class="select-inline"><option value="">Все релеи</option>${data.hosts.map(h=>`<option value="${esc(h.id)}" ${h.id===hostFilter?'selected':''}>${esc(h.name)}</option>`).join('')}</select></label>
      <label class="filter-field">Протокол<select id="protocol-filter" class="select-inline"><option value="">Все протоколы</option>${['tcp','udp','websocket'].map(value=>`<option value="${value}" ${value===protocolFilter?'selected':''}>${protoLabel(value)}</option>`).join('')}</select></label>
    </div>
    <div id="route-selection" class="route-selection">
      <label><input id="select-visible-routes" type="checkbox" class="route-checkbox"> Выбрать показанные</label>
      <span id="route-results" class="result-count"></span><span id="route-selection-count" role="status"></span>
      <button id="clear-selected-routes" data-action="clear-selected-routes">Снять выбор</button>
      <button id="delete-selected-routes" class="danger" data-action="delete-selected-routes">Удалить выбранные</button>
    </div><div id="routes-table">${routeTable(rows,true)}</div></section>`;
}

function hostsPanel(){
  if(!data.hosts.length)return `<section class="panel empty"><strong>Добавьте первый релей</strong>
    Релей принимает подключения и передаёт их на ноды.<br><button class="primary" data-action="new-host">${icon('plus')}Добавить релей</button></section>`;
  return `<div class="server-list">${data.hosts.map(h=>{
    const routes=data.routes.filter(r=>r.host_id===h.id);
    const protocols=[...new Set(routes.map(r=>protoLabel(proto(r))))];
    return `<article class="server">
      <div class="server-top"><div class="server-identity"><span class="section-icon">${icon('server')}</span>
        <div><h2>${esc(h.name)}</h2><span class="mono">${esc(h.ssh_user)}@${esc(h.address)}:${h.ssh_port}</span></div></div>
        ${hostStatus(h)}</div>
      <dl class="server-facts"><div><dt>Направления</dt><dd>${routes.length} ${protocols.length?`<small>${protocols.join(' / ')}</small>`:''}</dd></div>
        <div><dt>Конфигурация</dt><dd>${pending(h)?'<span class="status warning">Есть черновик</span>':'<span class="status">Применена</span>'}</dd></div>
        <div><dt>Последняя связь</dt><dd>${h.last_seen?stamp(h.last_seen,true)+' UTC':'Нет данных'}</dd></div>
      </dl>
      ${resourceMini(h)}
      ${h.error?`<p class="server-error">${esc(h.error)}</p>`:''}
      <div class="server-actions">
        <button class="${pending(h)?'primary':''}" data-action="apply" data-id="${esc(h.id)}">${icon('check')}Применить</button>
        <button data-action="monitor-host" data-id="${esc(h.id)}">${icon('activity')}Мониторинг</button>
        <button data-action="probe" data-id="${esc(h.id)}">Проверить ноды</button>
        <button data-action="preview" data-id="${esc(h.id)}">Конфигурация</button>
        <button class="quiet" data-action="edit-host" data-id="${esc(h.id)}">${icon('settings')}Настройки</button>
        ${!online(h)?`<button class="danger quiet" data-action="detach-host" data-id="${esc(h.id)}">Исключить из панели</button>`:''}
      </div>
    </article>`;
  }).join('')}</div>`;
}

function historyPanel(){
  const names={apply:'Применение',rollback:'Восстановление',route:'Направление',host:'Сервер',install:'Установка',delete:'Удаление',error:'Ошибка',password:'Пароль'};
  const byDay=new Map();
  const entries=data.history.filter(event=>!historyFilter||event.action===historyFilter);
  for(const event of entries){
    const day=new Date(event.ts*1000).toLocaleDateString('ru-RU',{timeZone:'UTC',day:'numeric',month:'long',year:'numeric'});
    if(!byDay.has(day))byDay.set(day,[]);
    byDay.get(day).push(event);
  }
  return `<section class="panel history-panel">
    <div class="panel-head"><div><h2>Лента изменений</h2><p>Последние 50 операций · UTC</p></div>
      <label class="filter-field">Тип события<select id="history-filter">
        <option value="">Все события</option>${Object.entries(names).map(([key,label])=>`<option value="${key}" ${key===historyFilter?'selected':''}>${label}</option>`).join('')}
      </select></label>
    </div>
    ${byDay.size?[...byDay].map(([day,events])=>`<section class="history-day"><h3>${esc(day)}</h3><ol>
      ${events.map(event=>`<li><time datetime="${new Date(event.ts*1000).toISOString()}">${stamp(event.ts)}</time>
        <span class="section-icon ${event.action==='error'?'event-error':''}">${icon(event.action==='apply'?'check':event.action==='rollback'?'history':'info')}</span>
        <div class="history-body"><strong>${esc(names[event.action]||event.action)}</strong><span>${esc(event.host_id?hostName(event.host_id):'Панель')}</span>
        <p>${esc(event.message)}</p></div>
        ${event.restorable&&data.hosts.some(h=>h.id===event.host_id)?`<button data-action="rollback" data-id="${esc(event.host_id)}" data-version="${esc(event.id)}">Восстановить</button>`:''}</li>`).join('')}
      </ol></section>`).join(''):'<div class="empty"><strong>'+ (data.history.length?'Нет событий этого типа':'Журнал пока пуст')+'</strong></div>'}
  </section>`;
}

function docsPanel(){const docs=window.RELAY_HELP||[],matches=docs.filter(d=>[d.title,d.summary,...d.sections.flat()].join(' ').toLowerCase().includes(docSearch.toLowerCase()));const doc=docs.find(d=>d.id===docId)||docs[0];if(!doc)return '<div class="panel empty">Документация не загрузилась. Обновите страницу.</div>';const index=docs.indexOf(doc),next=docs[index+1];return `<div class="docs-layout"><div class="docs-menu"><h2>Темы</h2><div class="docs-search">${icon('search')}<input id="doc-search" type="search" value="${esc(docSearch)}" placeholder="Найти ответ" aria-label="Поиск по документации"></div><nav class="docs-links" aria-label="Темы документации">${matches.map(d=>`<button class="doc-link ${d.id===doc.id?'active':''}" data-action="doc" data-doc="${d.id}" ${d.id===doc.id?'aria-current="page"':''}>${esc(d.title)}</button>`).join('')||'<p class="muted">По этому запросу ничего не найдено.</p>'}</nav></div><article class="docs-article" aria-label="Статья справки"><header><h2>${esc(doc.title)}</h2><p class="docs-intro">${esc(doc.summary)}</p></header>${doc.sections.map(([title,text])=>`<section><h3>${esc(title)}</h3><p>${esc(text)}</p></section>`).join('')}<div class="docs-next"><span>${next?'Следующая тема':''}</span>${next?`<button class="link-button" data-action="doc" data-doc="${next.id}">${esc(next.title)}${icon('arrow')}</button>`:''}</div></article></div>`}
function settingsPanel(){
  return `<div class="access-layout"><section class="panel settings-section api-access">
    <header class="settings-head"><span class="section-icon">${icon('routes')}</span><div><h2>Токены API</h2>
    <p>Доступ к направлениям, конфигурации и мониторингу для скриптов и интеграций.</p></div></header>
    <form id="api-token-form">
      <label>Название токена<input name="name" maxlength="100" placeholder="Например, мониторинг" required></label>
      <button type="submit" class="primary">${icon('plus')}Создать токен</button>
      <p class="form-error" role="alert"></p>
    </form>
    <div class="api-actions">
      <button type="button" data-action="list-tokens">Показать токены</button>
      <button type="button" data-action="api-docs">${icon('book')}Документация API</button>
    </div>
  </section><div class="access-secondary">
    <section class="panel settings-section">
      <header class="settings-head"><span class="section-icon">${icon('server')}</span><div><h2>Ключ SSH</h2>
      <p>Публичный ключ для подключения панели к релеям.</p></div></header>
      <pre>${esc(data.public_key||'Публичный ключ недоступен')}</pre>
      <div class="api-actions"><button data-action="copy-key" ${!data.public_key?'disabled':''}>${icon('copy')}Копировать ключ</button>
      <button class="link-button" data-action="open-doc" data-doc="hosts">Как подключить релей ${icon('arrow')}</button></div>
    </section>
    <section class="panel settings-section">
      <header class="settings-head"><span class="section-icon">${icon('shield')}</span><div><h2>Пароль администратора</h2>
      <p>Используйте от 14 символов. Смена пароля завершит остальные сеансы.</p></div></header>
      <form id="password-form"><input type="hidden" name="username" autocomplete="username" value="admin">
        <label>Новый пароль<input type="password" name="password" minlength="14" maxlength="1024" autocomplete="new-password" required></label>
        <p class="form-error" role="alert"></p><button class="primary">Сменить пароль</button>
      </form>
    </section>
  </div></div>`;
}

function currentNotifications(){
  const alerts=[];
  const hosts=new Map(data.hosts.map(h=>[h.id,h]));
  for(const h of data.hosts){
    if(h.status!=='unknown'&&!online(h))alerts.push(['Нет связи с релеем',h.name,'danger']);
    if(pending(h))alerts.push(['Изменения ожидают применения',h.name,'warning']);
  }
  for(const r of data.routes){
    const h=hosts.get(r.host_id);
    if(!r.enabled||!h||pending(h)||!isLive(r)||!r.live.health)continue;
    const healthy=proto(r)==='udp'?r.live.health==='READY':String(r.live.health).startsWith('UP');
    if(!healthy)alerts.push([proto(r)==='udp'?'Нужна проверка UDP-сервиса':'Нода недоступна',r.name,'danger']);
  }
  return alerts;
}
function renderNotifications(){
  const count=currentNotifications().length;
  notificationButton.setAttribute('aria-label',count?'Уведомления: '+count:'Уведомления');
  notificationButton.title='Уведомления';
  notificationButton.innerHTML='<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9m-8 12a2 2 0 0 0 4 0"/></svg>'+
    (count?`<span class="notification-count" aria-hidden="true">${count}</span>`:'');
}
notificationButton.addEventListener('click',()=>{
  const alerts=currentNotifications();
  dialog('Уведомления',alerts.length?`<ul class="notification-list">${alerts.map(([title,name,level])=>
    `<li><strong class="status ${level}">${esc(title)}</strong><span>${esc(name)}</span></li>`).join('')}</ul>`:
    '<p class="muted">Активных уведомлений нет.</p>');
});
function incidentsPanel(){
  const alerts=currentNotifications();
  const rows=alerts.slice(0,5).map(([title,name,level])=>`<li>
    <span class="incident-mark ${level}">${icon('info')}</span>
    <div><strong>${esc(name)}</strong><small>${esc(title)}</small></div>
    </li>`).join('');
  return `<section class="panel incidents-panel">
    <div class="panel-head"><h2>Требуют внимания</h2><span class="incident-count">${alerts.length}</span></div>
    ${rows?`<ul class="incident-list">${rows}</ul>`:'<div class="empty"><strong>Активных уведомлений нет</strong></div>'}
    <div class="relay-snapshot-footer"><button class="link-button" data-action="open-notifications">Все уведомления ${icon('arrow')}</button></div>
  </section>`;
}
function render(){
  const routeIds=new Set(data.routes.map(r=>r.id));
  for(const id of selectedRoutes)if(!routeIds.has(id))selectedRoutes.delete(id);
  renderNotifications();

  const [title,description]=titles[view];
  const resourcesExpanded=$('.relay-resources')?.open;
  $('#page-title').textContent=title;
  $('#page-description').textContent=description;
  $('#crumb-title').textContent=nav.find(([id])=>id===view)?.[1]||'Обзор';
  $('#demo-banner').hidden=!data.demo;
  $('#navigation').innerHTML=nav.map(([key,label,glyph])=>{
    const active=view===key;
    const count=key==='hosts'?data.hosts.length:key==='routes'?data.routes.length:null;
    return `<button class="nav-button ${active?'active':''}" data-view="${key}" ${active?'aria-current="page"':''}>
      ${icon(glyph)}<span>${label}</span>${count===null?'':`<span class="nav-count">${count}</span>`}</button>`;
  }).join('');
  $('.heading-actions').hidden=!['overview','routes','hosts'].includes(view);
  $('#add-host').hidden=view==='routes';
  $('#add-host').classList.toggle('primary',view==='hosts');
  $('#add-route').hidden=view==='hosts';
  document.title=title+' — WOW HAProxy';

  const pages={
    overview:()=>summary()+
      `<div class="overview-grid">${drawChart()}${incidentsPanel()}</div>`+pendingNotice()+
      `<div class="overview-lower">${routesPanel(true)}${relaySnapshot()}</div>`+
      (data.hosts.length?`<details class="relay-resources" ${resourcesExpanded?'open':''}>
        <summary>Ресурсы всех релеев</summary>${resourcesOverview()}</details>`:''),
    routes:()=>pendingNotice()+routesPanel()+
      `<div class="hint-row">${icon('info')}<span>Сохранение создаёт черновик. Нажмите «Применить», чтобы обновить сервер.
      <button class="link-button" data-action="open-doc" data-doc="apply">Подробнее</button></span></div>`,
    hosts:()=>pendingNotice()+hostsPanel(),
    monitor:monitoringPanel,
    history:historyPanel,
    docs:docsPanel,
    settings:settingsPanel
  };
  $('#content').innerHTML=pages[view]();
  syncRouteSelection();
  bindChart();
  syncSidebar();
}
function syncSidebar(){const mobile=innerWidth<=760,open=document.body.classList.contains('menu-open');$('#sidebar').inert=mobile&&!open;$('#sidebar').setAttribute('aria-hidden',String(mobile&&!open));$('.app-main').inert=mobile&&open;$('#mobile-menu').setAttribute('aria-expanded',String(mobile&&open))}
function setMenu(open,restore=false){document.body.classList.toggle('menu-open',open);syncSidebar();if(open)$('#sidebar .nav-button.active')?.focus();else if(restore)$('#mobile-menu').focus()}
function showView(v){view=v;setMenu(false);render();$('#page-title').focus({preventScroll:true});window.scrollTo(0,0)}
function dialog(title,body,subtitle=''){const el=$('#dialog');el.dataset.layout=body.startsWith('<form')?'editor':'detail';$('#dialog-title').textContent=title;$('#dialog-subtitle').textContent=subtitle;$('#dialog-body').innerHTML=body;if(!el.open)el.showModal();el.scrollTop=0}
function closeDialog(){$('#dialog').close()}
$('#dialog').addEventListener('close',()=>$('#new-api-token')?.remove());
function formFooter(id, type) {
  const detach = id && type === 'host' && !online(data.hosts.find(host => host.id === id));
  const action = detach ? 'detach-host' : 'delete-' + type;
  const label = detach ? 'Исключить из панели' : type === 'host' ? 'Удалить сервер' : 'Удалить направление';
  return `<p class="form-error" role="alert"></p><div class="form-actions">
    ${id ? `<button type="button" class="danger quiet" data-action="${action}" data-id="${esc(id)}">${label}</button>` : ''}
    <button type="button" data-action="cancel">Отмена</button>
    <button class="primary" type="submit">${icon('check')}Сохранить</button>
  </div>`;
}
function hostForm(id){const h=data.hosts.find(x=>x.id===id)||{name:'',address:'',ssh_user:'root',ssh_port:22,adopt:false};dialog(id?'Настройки сервера':'Добавить сервер-релей',`<form id="host-form" data-id="${id||''}"><div class="form-section"><h3>Подключение к серверу</h3><p class="section-note">Укажите машину, которая будет принимать трафик клиентов. Нода назначения настраивается отдельно.</p><label>Понятное название<input name="name" value="${esc(h.name)}" placeholder="Например, Relay A · Москва" maxlength="100" required></label><label>IP или домен релея<input name="address" value="${esc(h.address)}" placeholder="relay.example.com" required></label><div class="form-row"><label>SSH-пользователь<input name="ssh_user" value="${esc(h.ssh_user)}" required autocomplete="off"></label><label>SSH-порт<input name="ssh_port" type="number" min="1" max="65535" value="${h.ssh_port}" required></label></div></div><div class="form-section"><label class="checkbox"><input name="install_agent" type="checkbox" ${id?'':'checked'}>Установить агент и HAProxy по SSH</label><label>Одноразовый SSH-пароль<input name="bootstrap_password" type="password" autocomplete="new-password" maxlength="1024"><small>Для первого подключения. Не сохраняется. Без пароля используется SSH-ключ панели. Нужен Python 3; для пользователя кроме root — sudo без пароля.</small></label></div><div class="callout"><strong>Доступ по ключу</strong><p>${data.demo?'На стенде подключение к реальному серверу не выполняется.':'При установке агент передаётся на сервер, а ключ панели ограничивается IP панели и командами агента. Существующий HAProxy-конфиг сохраняется.'}</p></div><details class="form-advanced"><summary>Уже настроенный HAProxy</summary><label class="checkbox"><input name="adopt" type="checkbox" ${h.adopt?'checked':''}>Разрешить замену существующей конфигурации</label><p class="section-note">Панель сохранит резервную копию. Разрешайте замену только на сервере, которым хотите управлять из этой панели.</p></details>${id?`<div class="form-section"><button type="button" data-action="install" data-id="${id}">${icon('server')}Подготовить HAProxy на сервере</button></div>`:''}${formFooter(id,'host')}</form>`,'Сервер-релей')}
function routeForm(id){if(!data.hosts.length){toast('Сначала добавьте сервер-релей');return hostForm()}const r=data.routes.find(r=>r.id===id)||{name:'',host_id:hostFilter||data.hosts[0].id,protocol:'tcp',listen_port:443,upstream:'',upstream_port:443,sni:'',enabled:true,upload_mbps:0,download_mbps:0};const {country,label}=readRouteName(r.name);const unlimited=!r.upload_mbps&&!r.download_mbps,same=r.upload_mbps===r.download_mbps;dialog(id?'Изменить направление':'Новое направление',`<form id="route-form" data-id="${id||''}"><div class="form-section"><h3>Направление и сервер</h3><div class="form-row route-identity-fields">
  <label>Страна<select name="country"><option value="">Не выбрана</option>${countryList.map(entry=>`<option value="${entry.code}" ${country?.code===entry.code?'selected':''}>${entry.flag} ${esc(entry.label)}</option>`).join('')}</select></label>
  <label>Название направления<input name="name" value="${esc(label)}" placeholder="Например, Германия · Node B" maxlength="${country?95:100}" required></label>
</div><label>Сервер-релей<select name="host_id" aria-label="Сервер-релей" ${id?'disabled':''}>${data.hosts.map(h=>`<option value="${h.id}" ${h.id===r.host_id?'selected':''}>${esc(h.name)} — ${esc(h.address)}</option>`).join('')}</select><small>Сервер, к которому будут подключаться клиенты.</small></label><label>Протокол</label><div class="protocol-picker" role="radiogroup" aria-label="Протокол направления">${[['tcp','TCP'],['udp','UDP'],['websocket','WS / WSS']].map(([value,label])=>`<label><input type="radio" name="protocol" value="${value}" ${proto(r)===value?'checked':''}>${label}</label>`).join('')}</div><p id="protocol-description" class="protocol-description">${protocolDescription[proto(r)]}</p><label>Домен или IP ноды<input name="upstream" aria-label="Домен или IP ноды" value="${esc(r.upstream)}" placeholder="node.example.com" required><small>Релей будет отправлять трафик на этот адрес.</small></label><div class="form-row"><label>Порт на релейном сервере<input name="listen_port" type="number" min="1" max="65535" value="${r.listen_port}" required></label><label>Порт на ноде<input name="upstream_port" type="number" min="1" max="65535" value="${r.upstream_port}" required></label></div></div><div class="form-section bandwidth-group"><h3>${icon('activity')}Лимит скорости</h3><p>Одна полоса для всех клиентов этой ноды. Значение задаётся в Мбит/с.</p><label class="checkbox"><input name="unlimited" type="checkbox" ${unlimited?'checked':''}>Без ограничения скорости</label><div id="limit-fields" ${unlimited?'hidden':''}><label class="checkbox"><input name="same_limit" type="checkbox" ${same?'checked':''}>Одинаковый лимит в обе стороны</label><div id="same-limit-field" ${same?'':'hidden'}><label>Лимит в каждую сторону, Мбит/с<input name="shared_mbps" type="number" min="1" max="100000" step="1" value="${r.download_mbps||r.upload_mbps||''}" placeholder="Например, 200" ${unlimited?'disabled':''}></label></div><div id="separate-limit-fields" class="form-row" ${same?'hidden':''}><label>Клиентам ↓, Мбит/с<input name="download_mbps" type="number" min="0" max="100000" step="1" value="${r.download_mbps||0}" ${unlimited?'disabled':''}></label><label>От клиентов ↑, Мбит/с<input name="upload_mbps" type="number" min="0" max="100000" step="1" value="${r.upload_mbps||0}" ${unlimited?'disabled':''}></label></div></div><p class="protocol-description">200 Мбит/с — это около 23,8 МиБ/с. TCP/WS: новый лимит действует после переподключения уже открытых соединений.</p></div><details id="tls-settings" class="form-advanced" ${proto(r)==='udp'?'hidden':''}><summary>Параметры TLS и SNI</summary><label class="checkbox"><input name="proxy_protocol" type="checkbox" ${r.proxy_protocol?'checked':''}>Передавать реальный IP клиента (PROXY v2)</label><p class="section-note">Включайте для отдельного входа ноды с acceptProxyProtocol. Проверка нод также отправит PROXY-заголовок перед TLS.</p><label>SNI ноды<input name="sni" aria-label="SNI ноды" value="${esc(r.sni)}" placeholder="selfsteal.example.com"><small>Для нескольких TLS-направлений на одном порту укажите разные SNI. Для UDP это поле не используется.</small></label></details><label class="checkbox"><input name="enabled" type="checkbox" ${r.enabled?'checked':''}>Направление включено</label><p class="section-note">После сохранения появится черновик. Его можно проверить и применить отдельно.</p>${formFooter(id,'route')}</form>`,'Нода назначения');syncLimitForm()}
function syncLimitForm(){const f=$('#route-form');if(!f)return;const unlimited=f.elements.unlimited.checked,same=f.elements.same_limit.checked;$('#limit-fields').hidden=unlimited;$('#same-limit-field').hidden=!same;$('#separate-limit-fields').hidden=same;for(const name of ['shared_mbps','download_mbps','upload_mbps']){const input=f.elements[name];input.disabled=unlimited||(same?name!=='shared_mbps':name==='shared_mbps');input.required=!input.disabled}const p=f.elements.protocol.value;$('#protocol-description').textContent=protocolDescription[p];$('#tls-settings').hidden=p==='udp';f.elements.proxy_protocol.disabled=p==='udp'}
function confirmAction(title,description,callback,buttonText='Подтвердить'){dialog(title,`<p class="confirm-copy">${esc(description)}</p>${data.demo?'<div class="callout">Локальный стенд: изменения не отправляются на реальные серверы.</div>':''}<p class="form-error" role="alert"></p><div class="form-actions"><button data-action="cancel">Отмена</button><button id="confirm-operation" class="primary">${esc(buttonText)}</button></div>`,'Проверьте действие');$('#confirm-operation').addEventListener('click',async e=>{const b=e.currentTarget;b.disabled=true;b.textContent='Выполняется…';try{await callback();closeDialog();await refresh()}catch(err){$('#dialog-body .form-error').textContent=err.message;b.disabled=false;b.textContent='Повторить'}})}
async function action(name,id,el){
  if(name==='apply-pending-hosts')return confirmApplyPendingHosts();
  if(name==='open-notifications')return notificationButton.click();
  if(name==='delete-selected-routes')return confirmSelectedRoutes();
  if(name==='clear-selected-routes'){
    selectedRoutes.clear();
    document.querySelectorAll('input[data-select-route]').forEach(input=>{input.checked=false});
    syncRouteSelection();
    $('#select-visible-routes').focus();
    return;
  }
  if(['api-docs','list-tokens','revoke-token','copy-token'].includes(name)){
    return handleApiAction(name,id,el);
  }
  if (name === 'detach-host') {
    const host = data.hosts.find(item => item.id === id);
    if (!host) return;
    const count = data.routes.filter(route => route.host_id === id).length;
    return confirmAction('Исключить сервер «' + host.name + '»?',
      'Панель удалит сервер и его направления (' + count + '). Конфигурация на самом релейном сервере останется действующей, если он вернётся в сеть.',
      async () => {
        await api('hosts/detach', {id});
        toast('Сервер исключён из панели');
      }, 'Исключить из панели');
  }
  const h=data.hosts.find(h=>h.id===id);if(name==='monitor-host'){monitorHost=id;return showView('monitor')}if(name==='resource-metric'){monitorMetric=el.dataset.metric;render();$(`[data-action="resource-metric"][data-metric="${monitorMetric}"]`)?.focus();return}if(name==='new-route')return routeForm();if(name==='new-host')return hostForm();if(name==='edit-route')return routeForm(id);if(name==='edit-host')return hostForm(id);if(name==='cancel')return closeDialog();if(name==='view-hosts')return showView('hosts');if(name==='view-routes')return showView('routes');if(name==='open-doc'){docId=el.dataset.doc;return showView('docs')}if(name==='doc'){docId=el.dataset.doc;render();return}if(name==='range'){rangeHours=Number(el.dataset.hours);hoverTime=null;await refresh();return}if(name==='toggle-node'){selectedNodes=selectedNodes||new Set(data.routes.map(r=>r.id));selectedNodes.has(id)?selectedNodes.delete(id):selectedNodes.add(id);render();$(`[data-action="toggle-node"][data-id="${id}"]`)?.focus();return}if(name==='copy-key'){try{await navigator.clipboard.writeText(data.public_key);toast('Публичный ключ скопирован')}catch{toast('Выделите ключ в поле и скопируйте вручную')}return}if(name==='delete-route')return confirmAction('Удалить направление?','Изменение попадёт в черновик. Работающий сервер изменится только после применения.',async()=>{await api('routes/delete',{id});toast('Направление удалено из черновика')},'Удалить направление');if(name==='delete-host')return confirmAction('Убрать сервер из панели?','Сначала удалите его направления и примените пустую конфигурацию. Установленные сервисы останутся на самом сервере.',async()=>{await api('hosts/delete',{id});toast('Сервер исключён из панели')},'Убрать сервер');if(name==='apply')return confirmAction('Применить изменения на '+h.name+'?', 'Конфигурация пройдёт проверку и будет сохранена с резервной копией. TCP и WS сохранят открытые соединения до переподключения. Обновление UDP перезапускает его отдельный сервис.',async()=>{await api('hosts/apply',{id});toast(data.demo?'Черновик применён только на локальном стенде':'Конфигурация применена на '+h.name)},'Проверить и применить');if(name==='rollback')return confirmAction('Восстановить конфигурацию?','Версия №'+el.dataset.version+' заменит текущие направления и черновик на сервере '+h.name+'.',async()=>{await api('hosts/rollback',{id,version:Number(el.dataset.version)});toast('Предыдущая версия восстановлена')},'Восстановить');if(name==='install')return confirmAction('Подготовить сервер '+h.name+'?', 'Будет установлен HAProxy и включён автозапуск. Для UDP отдельный сервис подготавливается при первом применении UDP-направления.',async()=>{await api('hosts/install',{id});toast(data.demo?'Подготовка показана на локальном стенде':'Сервер подготовлен')},'Подготовить сервер');if(['probe','preview'].includes(name)){el.disabled=true;try{const result=await api('hosts/'+name,{id});if(name==='preview')dialog('Конфигурация сервера',`<p class="section-note">Предпросмотр TCP/WS-конфигурации текущего черновика. UDP обслуживается отдельным сервисом.</p><pre>${esc(result.config)}</pre>`,h.name);else dialog('Проверка нод',result.length?result.map(r=>`<section class="form-section"><h3>${esc(r.name)}</h3><p class="${r.ok?'status':'status danger'}">${r.demo?'Демонстрация проверки':r.ok?'Проверка пройдена':'Не удалось подключиться'}</p><p class="section-note">${r.demo?'На локальном стенде сетевой запрос не выполнялся.':r.ok?`Адреса: ${esc((r.addresses||[]).join(', '))}. ${r.tcp_ms!==undefined?'TCP: '+r.tcp_ms+' мс. ':''}${r.tls?esc(r.tls):''}${r.proxy_protocol?' · PROXY '+esc(r.proxy_protocol):''}`:esc(r.error)}</p></section>`).join(''):'<p class="muted">Сначала добавьте направления на этом сервере.</p>',h.name)}catch(e){toast(e.message)}finally{el.disabled=false}}}
function setTheme(theme){document.documentElement.dataset.theme=theme;localStorage.setItem('wow-haproxy-theme',theme);$('meta[name=theme-color]').content=getComputedStyle(document.documentElement).getPropertyValue('--bg').trim();$('#theme-toggle').innerHTML=icon(theme==='dark'?'sun':'moon');$('#theme-toggle').setAttribute('aria-label',theme==='dark'?'Включить светлую тему':'Включить тёмную тему')}
$('#theme-toggle').addEventListener('click',()=>setTheme(document.documentElement.dataset.theme==='dark'?'light':'dark'));setTheme(localStorage.getItem('wow-haproxy-theme')||'dark');$('#mobile-menu').innerHTML=icon('menu');$('#refresh').innerHTML=icon('refresh');$('#logout').innerHTML=icon('logout');$('#close-dialog').innerHTML=icon('close');$('#sidebar-help-icon').innerHTML=icon('book');$('#demo-icon').innerHTML=icon('shield');$('#add-route').innerHTML=icon('plus')+'Новое направление';$('#add-host').innerHTML=icon('plus')+'Добавить релей';$('#mobile-menu').addEventListener('click',()=>setMenu(!document.body.classList.contains('menu-open')));$('#sidebar-close').innerHTML=icon('close');$('#sidebar-close').addEventListener('click',()=>setMenu(false,true));$('#open-help').addEventListener('click',()=>showView('docs'));$('#footer-help').addEventListener('click',()=>showView('docs'));$('#add-route').addEventListener('click',()=>routeForm());$('#add-host').addEventListener('click',()=>hostForm());$('#close-dialog').addEventListener('click',closeDialog);$('#refresh').addEventListener('click',refresh);$('#logout').addEventListener('click',async()=>{try{await api('logout',{});showLogin()}catch(e){toast(e.message)}});
for (const [id, register] of [['passkey-login', false], ['passkey-register', true]]) {
  const button = $('#' + id);
  button.addEventListener('click', async () => {
    button.disabled = true;
    $('#login-error').textContent = '';
    try {
      const flow = register ? 'register' : 'login';
      await usePasskey((step, payload) => api('passkey/' + flow + '/' + step, payload), register);
      if (register) toast('Ключ доступа добавлен');
      else await enter();
    } catch (error) {
      const message = error.name === 'NotAllowedError' ? 'Действие отменено или ключ доступа недоступен.' : error.message;
      if (register) toast(message);
      else $('#login-error').textContent = message;
    } finally {
      button.disabled = false;
    }
  });
}
$('#login-form').addEventListener('submit',async e=>{e.preventDefault();const f=e.target,b=f.querySelector('button');b.disabled=true;$('#login-error').textContent='';try{const result=await api('login',{username:f.elements.username.value,password:f.elements.password.value});csrf=result.csrf;f.elements.password.value='';await enter()}catch(err){$('#login-error').textContent=err.message}finally{b.disabled=false}});
document.addEventListener('click',e=>{const navButton=e.target.closest('[data-view]');if(navButton){showView(navButton.dataset.view);return}const b=e.target.closest('[data-action]');if(b)action(b.dataset.action,b.dataset.id,b);if(document.body.classList.contains('menu-open')&&!e.target.closest('aside')&&!e.target.closest('#mobile-menu')){setMenu(false,true)}});
document.addEventListener('change',e=>{
  if(e.target.name==='country'&&e.target.form?.id==='route-form'){
    const country=countriesByCode.get(e.target.value);
    const name=e.target.form.elements.name;
    name.maxLength=country?95:100;
    if(country)name.value=country.label;
    return;
  }
  if(e.target.matches('input[data-select-route],#select-visible-routes')){
    const checked=e.target.checked;
    const inputs=e.target.id==='select-visible-routes'?
      document.querySelectorAll('input[data-select-route]'):[e.target];
    for(const input of inputs){
      input.checked=checked;
      if(checked)selectedRoutes.add(input.dataset.selectRoute);
      else selectedRoutes.delete(input.dataset.selectRoute);
    }
    syncRouteSelection();
    return;
  }
  if(e.target.id==='monitor-host'){monitorHost=e.target.value;render();$('#monitor-host')?.focus()}if(e.target.id==='traffic-mode'){trafficMode=e.target.value;hoverTime=null;render()}if(e.target.id==='host-filter'){hostFilter=e.target.value;render();$('#host-filter')?.focus()}
  if(e.target.id==='protocol-filter'){protocolFilter=e.target.value;render();$('#protocol-filter')?.focus()}
  if(e.target.id==='history-filter'){historyFilter=e.target.value;render();$('#history-filter')?.focus()}if(e.target.closest('#route-form')&&['protocol','unlimited','same_limit'].includes(e.target.name))syncLimitForm()});
document.addEventListener('input',e=>{if(e.target.id==='route-search'){routeSearch=e.target.value;$('#routes-table').innerHTML=routeTable(filteredRoutes(),true);syncRouteSelection()}if(e.target.id==='doc-search'){docSearch=e.target.value;const cursor=e.target.selectionStart;$('#content').innerHTML=docsPanel();$('#doc-search').focus();$('#doc-search').setSelectionRange(cursor,cursor)}});
document.addEventListener('submit',async e=>{const f=e.target;if(!['route-form','host-form','password-form'].includes(f.id))return;e.preventDefault();const b=f.querySelector('button.primary'),error=f.querySelector('.form-error');b.disabled=true;error.textContent='';const p=Object.fromEntries(new FormData(f));if(f.dataset.id)p.id=f.dataset.id;try{if(f.id==='host-form'){p.adopt=f.elements.adopt.checked;p.install_agent=f.elements.install_agent.checked;b.textContent=p.install_agent?'Установка…':'Сохранение…';const saved=await api('hosts/save',p);if(saved.installed===false){f.dataset.id=saved.id;f.elements.bootstrap_password.value='';throw Error('Хост сохранён. '+saved.error)}closeDialog();view='hosts';toast(saved.installed?'Агент и HAProxy установлены':'Сервер сохранён')}if(f.id==='route-form'){p.name=storeRouteName(p.name,p.country);delete p.country;p.enabled=f.elements.enabled.checked;p.proxy_protocol=p.protocol!=='udp'&&f.elements.proxy_protocol.checked;if(f.dataset.id)p.host_id=data.routes.find(r=>r.id===f.dataset.id).host_id;if(f.elements.unlimited.checked)p.upload_mbps=p.download_mbps=0;else if(f.elements.same_limit.checked)p.upload_mbps=p.download_mbps=f.elements.shared_mbps.value;if(p.protocol==='udp')p.sni='';delete p.unlimited;delete p.same_limit;delete p.shared_mbps;await api('routes/save',p);closeDialog();toast('Направление сохранено. Примените изменения на сервере.')}if(f.id==='password-form'){await api('password',p);toast('Пароль изменён');f.reset()}await refresh()}catch(err){error.textContent=err.message;error.scrollIntoView({block:'nearest'})}finally{b.disabled=false;if(f.id==='host-form')b.textContent='Сохранить'}});
setInterval(()=>{if(!$('#app').hidden&&!document.hidden&&!$('#dialog').open&&!document.activeElement?.matches('input,select,textarea')&&!(keyboardMode&&document.activeElement?.closest('#content,#navigation'))&&!['docs','settings'].includes(view))refresh()},20000);
enter().catch(e=>{showLogin();$('#login-error').textContent=e.message});

let resizeTimer;window.addEventListener("resize",()=>{clearTimeout(resizeTimer);resizeTimer=setTimeout(()=>{syncSidebar();if(!$("#app").hidden&&!$("#dialog").open)render()},180)});

document.addEventListener('pointerdown',()=>{keyboardMode=false},{capture:true});
document.addEventListener('keydown',e=>{keyboardMode=true;if(e.key==='Escape'&&document.body.classList.contains('menu-open')){e.preventDefault();setMenu(false,true)}});

$('#sidebar .brand').addEventListener('click',e=>{if(e.button!==0||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;e.preventDefault();showView('overview')});

function showTokens(tokens){
  const list=tokens.map(t=>`<li><span>${esc(t.name)}</span><button type="button"
    class="danger" data-action="revoke-token" data-id="${esc(t.id)}">Отозвать</button></li>`).join('');
  dialog('Токены API',list?`<ul class="api-token-list">${list}</ul>`:'<p class="muted">Токенов пока нет.</p>');
}
async function handleApiAction(name,id,button){
  if(button.disabled)return;
  button.disabled=true;
  const label=button.innerHTML;
  if(name!=='copy-token')button.textContent=name==='revoke-token'?'Отзываем…':'Загрузка…';
  try{
    if(name==='api-docs'){
      const {documentation}=await api('docs');
      if(!documentation)throw Error('Сервер не вернул документацию API');
      const text=typeof documentation==='string'?documentation:JSON.stringify(documentation,null,2);
      dialog('Документация API',`<pre class="api-docs">${esc(text)}</pre>`);
    }
    if(name==='list-tokens'){
      const {tokens}=await api('tokens');
      showTokens(tokens);
    }
    if(name==='revoke-token'){
      await api('tokens/revoke',{id});
      const row=button.closest('li');
      const list=row.parentElement;
      row.remove();
      if(!list.children.length)showTokens([]);
      else list.querySelector('button').focus();
      toast('Токен отозван');
    }
    if(name==='copy-token'){
      const token=$('#new-api-token');
      await navigator.clipboard.writeText(token.value);
      toast('Токен скопирован');
    }
  }catch(error){
    if(name==='copy-token'){
      $('#new-api-token').select();
      toast('Скопируйте выделенный токен вручную');
    }else toast(error.message);
  }finally{
    button.innerHTML=label;
    button.disabled=false;
  }
}
document.addEventListener('submit',async e=>{
  const form=e.target;
  if(form.id!=='api-token-form')return;
  e.preventDefault();
  const button=form.querySelector('button[type="submit"]');
  if(button.disabled)return;
  const error=form.querySelector('.form-error');
  const name=form.elements.name.value.trim();
  if(!name){
    error.textContent='Введите название токена';
    form.elements.name.focus();
    return;
  }
  const label=button.innerHTML;
  button.disabled=true;
  button.textContent='Создаём…';
  error.textContent='';
  try{
    const {token}=await api('tokens/create',{name});
    if(!token)throw Error('Сервер не вернул значение токена');
    form.reset();
    dialog('Токен API создан',`<p class="confirm-copy">Скопируйте токен перед закрытием окна. Его значение показывается один раз.</p>
      <label>Токен<input id="new-api-token" type="text" value="${esc(token)}" readonly></label>
      <div class="form-actions"><button type="button" data-action="cancel">Закрыть</button>
      <button type="button" class="primary" data-action="copy-token">${icon('copy')}Копировать токен</button></div>`);
  }catch(err){
    if(form.isConnected)error.textContent=err.message;
    else toast(err.message);
  }finally{
    button.innerHTML=label;
    button.disabled=false;
  }
});
