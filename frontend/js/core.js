/* =====================================================================
   共用：查詢函式、標籤、UI 工具、路由、導覽列
   ===================================================================== */
/* ---------------- Lookups & labels ---------------- */
const STATUS = {
  claiming:'招領中', reclaimed:'已領回', overdue_pending:'逾期待處理', waiting_discard:'待丟棄',
  pending_sale:'待販售', selling:'販售中', pending_payment:'待付款', sold:'已售出', discarded:'已丟棄',
};
const SALE_STATUS = {pending_payment:'待付款', completed:'已完成', expired:'已逾期', cancelled:'已取消'};
const TRACK_STATUS = {active:'有效', paused:'暫停', expired:'已到期'};
/* 顏色選項：與 data/db_csv/19_color.csv（color 資料表）一致、依 color_id 排序；串接 API 後改由 GET /api/colors 取得名稱。
   值為色票（swatch）的 CSS background，圖案類（條紋、格紋…）用漸層表示 */
const COLORS = {
  '黑色':'#222', '白色':'#fff', '藍色':'#4A78C2', '銀色':'#C9CCD1', '紅色':'#D25B4F',
  '綠色':'#6BA368', '灰色':'#999', '粉紅色':'#F2A7B8', '咖啡色':'#8A5A3B', '紫色':'#9175C6',
  '黃色':'#F2CF5B', '透明':'#E9F3F7', '金色':'linear-gradient(135deg,#F6DE94,#C9A23F)', '橘色':'#EE9A4D', '藍黑色':'#1F2A44',
  '米色':'#EFE3C8', '條紋':'repeating-linear-gradient(45deg,#4A4A4A 0 2px,#F2F2F2 2px 4px)', '藍綠色':'#2E9C9A',
  '格紋':'repeating-linear-gradient(0deg,rgba(190,60,50,.75) 0 2px,transparent 2px 5px),repeating-linear-gradient(90deg,rgba(190,60,50,.75) 0 2px,#F4EBD9 2px 5px)',
  '卡其色':'#C3B091', '青色':'#3FB8C9',
  '彩色':'conic-gradient(#E85D5D,#F2CF5B,#6BA368,#4A78C2,#9175C6,#E85D5D)',
  '花色':'radial-gradient(circle at 30% 30%,#F2A7B8 0 28%,transparent 30%),radial-gradient(circle at 72% 70%,#F2CF5B 0 26%,#FFF8EE 28%)',
  '迷彩':'radial-gradient(circle at 25% 30%,#4B5A32 0 30%,transparent 32%),radial-gradient(circle at 75% 70%,#7A6A45 0 30%,#8C9A5B 32%)',
  '膚色':'#F1C9A5',
};
const bld = id => DB.buildings.find(b=>b.building_id===id) || {name:'—'};
const typ = id => DB.types.find(t=>t.type_id===id) || {name:'不限', img:'assets/types/TYPE23.png'};
/* 類別圖示：柔和 3D 圖示（assets/types/），自訂類別無圖時退回 emoji */
const ico = t => t.img ? `<img class="ticon" src="${esc(t.img)}" alt="">` : esc(t.icon||'📦');
const OVERDUE = {sell:'販售', discard:'丟棄', donate:'捐贈', return_to_bank:'交還銀行', send_to_police:'送交警局', pending:'待定'};
const overdueOpts = sel => Object.entries(OVERDUE).map(([k,v])=>opt(k,`${v} ${k}`,sel)).join('');
const usr = id => DB.users.find(u=>u.user_id===id) || {user_name:'（已刪除）'};
const item = id => DB.items.find(i=>i.item_id===id);
const sess = id => DB.sessions.find(s=>s.session_id===id);
const authBld = aid => bld((DB.authorities.find(a=>a.user_id===aid)||{}).building_id);
const rule = tid => DB.sellRules.find(r=>r.type_id===tid);

const esc = s => String(s ?? '').replace(/[&<>"']/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pad = n => String(n).padStart(2,'0');
const fmt = s => { if(!s) return '—'; const d = new Date(s); return `${d.getFullYear()}/${pad(d.getMonth()+1)}/${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`; };
const fmtD = s => { if(!s) return '—'; const d = new Date(s); return `${d.getFullYear()}/${pad(d.getMonth()+1)}/${pad(d.getDate())}`; };
const tag = s => `<span class="tag${['reclaimed','sold','discarded','cancelled','expired'].includes(s)?' dim':''}">${STATUS[s]||SALE_STATUS[s]||TRACK_STATUS[s]||s}</span>`;
const swatch = c => `<span class="swatch" style="background:${COLORS[c]||'#ccc'}"></span>`;
const colorChips = cs => cs.map(c=>`<span class="chip">${swatch(c)}${esc(c)}</span>`).join(' ');
/* 顏色複選框（登記拾獲物、建立追蹤共用） */
const colorChecks = (name, sel=[]) => `<div class="checks">${Object.keys(COLORS).map(c=>`<label><input type="checkbox" name="${name}" value="${c}"${sel.includes(c)?' checked':''}>${swatch(c)}${c}</label>`).join('')}</div>`;
const nextId = (arr, key, prefix, w=3) => prefix + String(Math.max(0,...arr.map(x=>+String(x[key]).replace(/\D/g,'')))+1).padStart(w,'0');
const sessPhase = s => NOW < D(s.start_time) ? 'upcoming' : NOW > D(s.end_time) ? 'ended' : 'live';
const PHASE = {upcoming:'尚未開始', live:'進行中', ended:'已結束'};
const payDeadline = sale => new Date(D(sale.order_time).getTime() + 7*DAY);
const claimDeadline = it => new Date(D(it.record_time).getTime() + typ(it.type_id).max_claim_days*DAY);

function setStatus(it, s){
  it.current_status = s;
  DB.itemStatus.push({item_id:it.item_id, last_update_time:tick().toISOString(), status:s});
}

/* 取消預約：Member（取消）與 Authority（逾期／取消）共用 */
function cancelSale(s, status){
  s.status = status;
  const it = item(s.item_id);
  setStatus(it, sessPhase(sess(s.session_id))==='live' ? 'selling' : 'overdue_pending');
}


/* ---------------- App state ---------------- */
/* 每個 HTML 頁面在載入 core.js 之前設定 window.APP_ROLE（guest／member／authority／admin） */
const state = { role: window.APP_ROLE || 'guest', me:{member:'U001', authority:'A01', admin:'U900'} };
const ROLE_HOME = {guest:'', member:'m/profile', authority:'a/dash', admin:'ad/dash'};
const ROLE_PREFIX = {m:'member', a:'authority', ad:'admin'};
const meId = () => state.me[state.role];

/* ---------------- UI helpers ---------------- */
const $ = s => document.querySelector(s);
function toast(msg){ const t=$('#toast'); t.textContent=msg; t.hidden=false; clearTimeout(t._h); t._h=setTimeout(()=>t.hidden=true,2600); }
function modal(title, body, onOk, okText='確認'){
  $('#modal-root').innerHTML = `<div class="modal-bg"><form class="modal"><h3>${title}</h3>${body}
    <div class="actions"><button type="button" class="btn" data-x>取消</button><button class="btn primary">${okText}</button></div></form></div>`;
  const bg = $('#modal-root .modal-bg'), f = bg.querySelector('form');
  const close = ()=>$('#modal-root').innerHTML='';
  bg.addEventListener('click', e=>{ if(e.target===bg || e.target.hasAttribute('data-x')) close(); });
  f.addEventListener('submit', e=>{ e.preventDefault(); const fd = Object.fromEntries(new FormData(f)); fd._all = new FormData(f); if(onOk(fd, f) !== false){ close(); render(); } });
  const first = f.querySelector('input,select,textarea'); first && first.focus();
}
const opt = (v,l,sel) => `<option value="${esc(v)}" ${sel==v?'selected':''}>${esc(l)}</option>`;
const bldGroups = () => { const g = new Map(); DB.buildings.forEach(b=>{ const d=b.department||'其他'; if(!g.has(d)) g.set(d,[]); g.get(d).push(b); }); return [...g]; };
const bldOptions = (sel, any) => (any?opt('',any,sel):'') + bldGroups().map(([d,bs])=>`<optgroup label="${esc(d)}">${bs.map(b=>opt(b.building_id,b.name,sel)).join('')}</optgroup>`).join('');
/* 樓層選項：常用樓層＋資料中出現過的樓層，依 B 層→地上樓層排序 */
const floorList = () => { const base = ['B3','B2','B1',...Array.from({length:12},(_,i)=>`${i+1}F`)];
  const all = [...new Set([...base, ...DB.items.map(i=>String(i.found_floor||'').toUpperCase()).filter(Boolean)])];
  const rank = f => /^B(\d+)$/.test(f) ? -Number(f.slice(1)) : /^(\d+)F$/.test(f) ? Number(f.slice(0,-1)) : 999;
  return all.sort((a,b)=>rank(a)-rank(b)); };
const typeOptions = (sel, any) => (any?opt('',any,sel):'') + DB.types.map(t=>opt(t.type_id,t.name,sel)).join('');

/* ---------------- Router ---------------- */
function parseHash(){
  const h = location.hash.replace(/^#\/?/,'');
  const [path, qs] = h.split('?');
  return { parts: path.split('/').filter(Boolean), q: Object.fromEntries(new URLSearchParams(qs||'')) };
}
const go = h => { location.hash = h; };

/* ---------------- 導覽列：每個角色各自的選單 ---------------- */
const PUBLIC_NAV = [['','首頁'],['map','依地點'],['types','依類別'],['items','拾獲物清單'],['sessions','拍賣會']];
const NAV = {
  guest:     PUBLIC_NAV,
  member:    [...PUBLIC_NAV, ['m/tracks','失物追蹤'], ['m/orders','我的預約']],
  authority: [['a/dash','管理總覽'],['a/items','拾獲物'],['a/sales','交易'],['a/sessions','拍賣會'],['a/pending','待處理'],['a/discard','待丟棄']],
  admin:     [['ad/dash','管理總覽'],['ad/users','使用者'],['ad/buildings','建築物'],['ad/types','物品類別'],['ad/rules','販售規則']],
};
const ROLE_LABEL = {member:'Member', authority:'Authority', admin:'Admin'};
const ROLE_TAG = {authority:'官方機構', admin:'系統管理'};
const NAV_ICON = {
  '':'<path d="M3.5 10.5 12 4l8.5 6.5"/><path d="M5.5 9v10.5h13V9"/><path d="M10 19.5v-5h4v5"/>',
  map:'<path d="M12 21s-6.5-6-6.5-11a6.5 6.5 0 0 1 13 0c0 5-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.4"/>',
  types:'<rect x="4" y="4" width="6.5" height="6.5" rx="1.6"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.6"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.6"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.6"/>',
  items:'<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/>',
  sessions:'<path d="M3.5 12.6V4.5a1 1 0 0 1 1-1h8.1a1 1 0 0 1 .7.3l7.3 7.3a1 1 0 0 1 0 1.4l-8.1 8.1a1 1 0 0 1-1.4 0l-7.3-7.3a1 1 0 0 1-.3-.7z"/><circle cx="8.2" cy="8.2" r="1.4"/>',
  'm/tracks':'<path d="M6 16.5V11a6 6 0 0 1 12 0v5.5l1.5 2h-15z"/><path d="M10 20.5a2 2 0 0 0 4 0"/>',
  'm/orders':'<path d="M6 3.5h12v17l-3-2-3 2-3-2-3 2z"/><path d="M9 8.5h6M9 12h6"/>',
  dash:'<rect x="4" y="4" width="7" height="8" rx="1.6"/><rect x="13" y="4" width="7" height="5" rx="1.6"/><rect x="4" y="14" width="7" height="6" rx="1.6"/><rect x="13" y="11" width="7" height="9" rx="1.6"/>',
  box:'<path d="M4 8 12 4l8 4v8l-8 4-8-4z"/><path d="M4 8l8 4 8-4M12 12v8"/>',
  receipt:'<path d="M6 3.5h12v17l-3-2-3 2-3-2-3 2z"/><path d="M9 8.5h6M9 12h6M9 15.5h3"/>',
  clock:'<circle cx="12" cy="12" r="8"/><path d="M12 7.5V12l3 2"/>',
  trash:'<path d="M4.5 7h15M9.5 7V4.5h5V7M6.5 7l1 13h9l1-13"/>',
  users:'<circle cx="9" cy="8.5" r="3.2"/><path d="M3.5 19.5c0-3 2.5-5 5.5-5s5.5 2 5.5 5"/><circle cx="16.5" cy="9.5" r="2.4"/><path d="M15.5 14.6c2.6-.3 5 1.4 5 4.4"/>',
  building:'<path d="M4 20.5h16M6 20.5V9l6-4.5L18 9v11.5"/><path d="M9.5 20.5v-5h5v5M9.5 11.5h1M13.5 11.5h1"/>',
  rules:'<path d="M5 7h9M18 7h1M5 17h3M12 17h7"/><circle cx="16" cy="7" r="2"/><circle cx="10" cy="17" r="2"/>',
  login:'<path d="M14 4.5h4a1.5 1.5 0 0 1 1.5 1.5v12a1.5 1.5 0 0 1-1.5 1.5h-4"/><path d="M4.5 12h10M11 8.5 14.5 12 11 15.5"/>',
  logout:'<path d="M10 4.5H6A1.5 1.5 0 0 0 4.5 6v12A1.5 1.5 0 0 0 6 19.5h4"/><path d="M19.5 12h-10M16 8.5l3.5 3.5-3.5 3.5"/>',
};
const ICON_OF = {'a/dash':'dash','ad/dash':'dash','a/items':'box','a/sales':'receipt','a/sessions':'sessions','a/pending':'clock','a/discard':'trash','ad/users':'users','ad/buildings':'building','ad/types':'types','ad/rules':'rules'};
const navIcon = k => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${NAV_ICON[ICON_OF[k]||k]||''}</svg>`;

function renderChrome(parts){
  const cur = parts.join('/');
  const isOn = h => h==='' ? cur==='' : cur===h || cur.startsWith(h+'/') ||
    (h==='items'&&parts[0]==='item') || (h==='sessions'&&parts[0]==='session') || (h==='a/sessions'&&cur.startsWith('a/session/'));
  $('#mainnav').innerHTML = NAV[state.role].map(([h,l])=>{ const on = isOn(h);
    return `<a href="#/${h}" class="${on?'active':''}"${on?' aria-current="page"':''}>${navIcon(h)}${l}</a>`; }).join('');
  const tag = ROLE_TAG[state.role];
  $('#role-tag').hidden = !tag; $('#role-tag').textContent = tag || '';
  if(state.role==='guest'){
    $('#userbox').innerHTML = `<a class="login-btn ${cur==='login'?'on':''}" href="#/login">${navIcon('login')}登入</a>`;
  } else {
    const u = usr(meId());
    const who = `<span class="uavatar">${esc(u.user_name.slice(0,1))}</span><span class="who"><b>${esc(u.user_name)}</b></span>`;
    $('#userbox').innerHTML = (state.role==='member'
        ? `<a class="user-chip ${cur==='m/profile'?'on':''}" href="#/m/profile" title="個人資料">${who}</a>`
        : `<span class="user-chip">${who}</span>`)
      + `<a class="logout-btn" href="guest.html#/" title="登出">${navIcon('logout')}<span>登出</span></a>`;
  }
}

function render(){
  const {parts, q} = parseHash();
  renderChrome(parts);
  const [p0,p1,p2] = parts;
  const guard = (role, fn) => state.role===role ? fn() : loginWall(role);
  let html;
  switch(p0){
    case undefined:
      if(ROLE_HOME[state.role] && state.role!=='member'){ location.replace('#/' + ROLE_HOME[state.role]); return; }   /* Authority、Admin 進站直接到管理總覽 */
      html = pageHome(); break;
    case 'login': html = state.role==='guest' ? pageLogin() : `<div class="empty">你已登入。<a href="guest.html#/">登出</a></div>`; break;
    case 'map': html = pageMap(); break;
    case 'types': html = pageTypes(); break;
    case 'items': html = pageItems(q); break;
    case 'item': html = pageItem(p1); break;
    case 'sessions': html = pageSessions(); break;
    case 'session': html = p2 ? pageListing(p1, p2) : pageSession(p1); break;
    case 'm': html = guard('member', ()=>({profile:mProfile, tracks:mTracks, orders:()=>mOrders(q)}[p1]||mProfile)()); break;
    case 'a': html = guard('authority', ()=>p1==='session' ? aSession(p2) : ({dash:aDash, items:()=>aItems(q), sales:()=>aSales(q), sessions:aSessions, pending:aPending, discard:aDiscard}[p1]||aDash)()); break;
    case 'ad': html = guard('admin', ()=>({dash:adDash, users:()=>adUsers(q), buildings:adBuildings, types:adTypes, rules:adRules}[p1]||adDash)()); break;
    default: html = `<div class="empty">找不到這個頁面。<a href="#/">回首頁</a></div>`;
  }
  $('#app').innerHTML = html;
  saveDB();
  if(!$('#app [data-wall]')) bind[p0==='m'||p0==='a'||p0==='ad' ? p0+'/'+(p1||'') : p0||'home']?.(q, p1, p2);
}
const bind = {};
window.addEventListener('hashchange', ()=>{ render(); window.scrollTo(0,0); });

function loginWall(role){
  const name = {member:'一般使用者（Member）', authority:'官方機構（Authority）', admin:'系統管理者（Admin）'}[role];
  return `<div class="card" data-wall style="max-width:460px;margin:40px auto;text-align:center">
    <h2 style="margin-bottom:8px">需要登入</h2>
    <p class="muted">此頁面僅限${name}使用。</p>
    <a class="btn primary" href="${state.role==='guest' ? '#/login' : 'guest.html#/login'}">前往登入</a></div>`;
}


/* ---------------- 右下角浮動說明：聲明＋附檔 ---------------- */
const HELP_DOC = {title:'國立臺灣大學校園遺失物處理要點', note:'106.05.16 行政會議修正', href:'assets/docs/ntu-lost-item-rules.pdf'};
const NTU_UNITS_URL = 'https://www.ntu.edu.tw/administration/administration.html';
const HELP_NOTICE = () => `
  <section>
    <p>本平台彙整臺大校內各保管單位公告之拾獲物資訊，供師生查詢與認領參考。拾獲物之保管、認領及逾期處置，均依《${HELP_DOC.title}》及各保管單位規定辦理，實際狀況以保管單位為準。</p>
  </section>
  <section><h4>附檔</h4>
    <a class="help-file" href="${HELP_DOC.href}" target="_blank" rel="noopener">
      <span class="help-file-ico" aria-hidden="true">PDF</span>
      <span class="help-file-name"><b>${HELP_DOC.title}</b><small>${HELP_DOC.note}</small></span>
      <span class="help-file-go" aria-hidden="true">↗</span>
    </a>
  </section>
  <section class="help-contact">
    <p>如有失物相關問題，歡迎洽詢相關處室。</p>
    <a href="${NTU_UNITS_URL}" target="_blank" rel="noopener">臺大行政組織｜各處室聯絡資訊 ↗</a>
  </section>`;

function mountHelp(){
  const root = document.createElement('div');
  root.className = 'help-fab';
  root.innerHTML = `
    <div class="help-panel" id="help-panel" role="dialog" aria-labelledby="help-title" hidden>
      <div class="help-head">
        <h3 id="help-title">聲明</h3>
        <button type="button" class="help-x" aria-label="關閉" data-help-close>×</button>
      </div>
      <div class="help-body">${HELP_NOTICE()}</div>
    </div>
    <button type="button" class="help-btn" aria-controls="help-panel" aria-expanded="false" title="聲明">
      <img src="assets/help-bulb.png" alt="聲明">
    </button>`;
  document.body.appendChild(root);
  const panel = root.querySelector('.help-panel'), btn = root.querySelector('.help-btn');
  const toggle = open => { panel.hidden = !open; btn.setAttribute('aria-expanded', open); root.classList.toggle('open', open); };
  btn.onclick = () => toggle(panel.hidden);
  root.addEventListener('click', e=>{ if(e.target.closest('[data-help-close]')) toggle(false); });
  document.addEventListener('keydown', e=>{ if(e.key==='Escape' && !panel.hidden){ toggle(false); btn.focus(); } });
  document.addEventListener('click', e=>{ if(!panel.hidden && !root.contains(e.target)) toggle(false); });
}

/* 所有腳本載入後再啟動 */
window.addEventListener('DOMContentLoaded', render);
window.addEventListener('DOMContentLoaded', mountHelp);
