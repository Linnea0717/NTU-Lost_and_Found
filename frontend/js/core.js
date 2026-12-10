/* =====================================================================
   共用：API 串接、登入狀態、查詢函式、標籤、UI 工具、路由、導覽列
   資料一律由後端 API 取得（docs/api.md）；前端與 API 同源，以相對路徑 /api 呼叫
   ===================================================================== */
/* ---------------- 標籤 ---------------- */
const STATUS = {
  claiming:'招領中', reclaimed:'已領回', overdue_pending:'逾期待處理', waiting_disposal:'待丟棄',
  pending_sale:'待販售', selling:'販售中', pending_payment:'待付款', sold:'已售出', disposed:'已丟棄',
};
const SALE_STATUS = {pending_payment:'待付款', completed:'已完成', expired:'已逾期', cancelled:'已取消'};
const TRACK_STATUS = {active:'有效', paused:'暫停', expired:'已到期', found:'已找到'};
const AVAILABILITY = {available:'可預約', reserved:'已被預約', sold:'已售出'};
const PHASE = {upcoming:'尚未開始', ongoing:'進行中', ended:'已結束'};
const OVERDUE = {sell:'販售', discard:'丟棄', donate:'捐贈', return_to_bank:'交還銀行', send_to_police:'送交警局', pending:'待定'};
/* 顏色色票：名稱取自 GET /api/colors（color 資料表），這裡只對照顯示用的 CSS background，圖案類（條紋、格紋…）用漸層 */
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

/* ---------------- API 串接（docs/api.md 第 0 節）----------------
   - 每個 request 帶 X-Session-Key（12 碼 hex，存在 sessionStorage，未登入也能串成同一個 session）
   - 登入後帶 Authorization: Bearer <JWT>（token 存在 localStorage，有效 7 天）
   - 回應一律為 { success, data, meta } 或 { success:false, message, code, errors } */
const API_BASE = '/api';
const SESSION_KEY = (()=>{ try {
  let k = sessionStorage.getItem('ntu-lf-session-key');
  if(!/^[0-9a-f]{12}$/.test(k||'')){ k = [...crypto.getRandomValues(new Uint8Array(6))].map(b=>b.toString(16).padStart(2,'0')).join(''); sessionStorage.setItem('ntu-lf-session-key', k); }
  return k; } catch(e) { return '000000000000'; } })();
const TOKEN_KEY = 'ntu-lf-token';
const getToken = () => { try { return localStorage.getItem(TOKEN_KEY); } catch(e) { return null; } };
const setToken = t => { try { localStorage.setItem(TOKEN_KEY, t); } catch(e) {} };
const clearToken = () => { try { localStorage.removeItem(TOKEN_KEY); } catch(e) {} };
class ApiError extends Error {
  constructor(status, body){ super(body?.message || (status ? '系統忙碌中，請稍後再試' : '無法連線到伺服器，請確認後端已啟動')); this.status = status; this.code = body?.code || null; this.errors = body?.errors || null; }
}
/* query 的陣列值會展開成重複的 key（例如 type_id=TYPE01&type_id=TYPE02）；form 為 FormData 時走 multipart（上傳照片）
   列表回傳 {data, meta}，其他回傳 data */
async function api(path, {method='GET', query, body, form}={}){
  const url = new URL(API_BASE + path, location.origin);
  if(query) Object.entries(query).forEach(([k,v])=>[].concat(v).forEach(x=>{ if(x!=='' && x!=null) url.searchParams.append(k, x); }));
  const headers = {'X-Session-Key': SESSION_KEY}, token = getToken();
  if(token) headers.Authorization = 'Bearer ' + token;
  let payload;
  if(form) payload = form;
  else if(body !== undefined){ headers['Content-Type'] = 'application/json'; payload = JSON.stringify(body); }
  let res;
  try { res = await fetch(url, {method, headers, body:payload}); } catch(e) { throw new ApiError(0, null); }
  const json = await res.json().catch(()=>null);
  if(!res.ok || !json?.success) throw new ApiError(res.status, json);
  return json.meta ? {data:json.data, meta:json.meta} : json.data;
}
/* 錯誤顯示：message 直接給使用者看；422 的 errors 顯示在欄位下方；409（狀態衝突）重新取得畫面資料；401 回登入頁 */
function handleApiError(err, form){
  if(!(err instanceof ApiError)){ console.error(err); toast('發生錯誤，請重新整理頁面'); return; }
  if(err.status === 401 && state.role !== 'guest'){ clearToken(); toast('登入已過期，請重新登入'); setTimeout(()=>location.href = 'guest.html#/login', 800); return; }
  if(err.errors && form) showErrors(form, Object.fromEntries(Object.entries(err.errors).map(([k,v])=>[k, [].concat(v).join('、')])));
  toast(err.message);
  if(err.status === 409) render();
}
/* 欄位驗證錯誤顯示在各欄位下方（對應 422 的 errors；欄位需有 <small class="err" data-err="欄位名">） */
function showErrors(form, errors){
  form.querySelectorAll('[data-err]').forEach(el=>{ const m = errors[el.dataset.err]; el.textContent = m || ''; el.closest('.field')?.classList.toggle('has-err', !!m); });
  const first = Object.keys(errors).find(k=>form.querySelector(`[data-err="${k}"]`)); if(first) form.querySelector(`[name="${first}"]`)?.focus();
  return !Object.keys(errors).length;
}
const normPhone = s => String(s||'').replace(/[-\s]/g,'');   /* 電話先移除 - 與空白再驗證（API 第 2 節） */

/* ---------------- 基礎資料（GET /api/buildings、/api/types、/api/colors）：啟動時抓一次，存在 REF ---------------- */
const REF = {buildings:[], types:[], colors:[]};
async function loadRef(){
  const [buildings, types, colors] = await Promise.all([api('/buildings'), api('/types'), api('/colors')]);
  Object.assign(REF, {buildings, types, colors});
}
const reloadTypes = async () => { REF.types = await api('/types'); };
const bld = id => REF.buildings.find(b=>b.building_id===id) || {name:'—'};
const typ = id => REF.types.find(t=>t.type_id===id) || {type_id:id, name:'—'};
/* 類別圖示：柔和 3D 圖示（assets/types/{type_id}.png），只有原本的 23 類有圖，其他類別用預設圖 */
const TYPE_IMG = /^TYPE(0[1-9]|1\d|2[0-3])$/;
const ico = t => `<img class="ticon" src="assets/types/${TYPE_IMG.test(t?.type_id||'') ? t.type_id : 'TYPE23'}.png" alt="">`;
/* 保管單位名稱連到保管單位詳情頁（GET /api/authorities/{authority_id}）；a 為 AuthorityRef 或 UserRef */
const authLink = a => a ? `<a class="auth-link" href="#/authority/${esc(a.user_id)}">${esc(a.user_name)}</a>` : '—';

const esc = s => String(s ?? '').replace(/[&<>"']/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pad = n => String(n).padStart(2,'0');
const fmt = s => { if(!s) return '—'; const d = new Date(s); return `${d.getFullYear()}/${pad(d.getMonth()+1)}/${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`; };
const fmtD = s => { if(!s) return '—'; const d = new Date(s); return `${d.getFullYear()}/${pad(d.getMonth()+1)}/${pad(d.getDate())}`; };
const tag = s => `<span class="tag${['reclaimed','sold','disposed','cancelled','expired'].includes(s)?' dim':''}">${STATUS[s]||SALE_STATUS[s]||TRACK_STATUS[s]||s}</span>`;
const swatch = c => `<span class="swatch" style="background:${COLORS[c]||'#ccc'}"></span>`;
/* 列表的描述欄：過長時以刪節號截斷，滑鼠移上去顯示全文；沒有描述顯示 — */
const descCell = d => d ? `<td class="desc-cell" title="${esc(d)}">${esc(d)}</td>` : '<td class="muted">—</td>';
const colorChips = cs => (cs||[]).map(c=>`<span class="chip">${swatch(c)}${esc(c)}</span>`).join(' ');
/* 顏色多選下拉（首頁、拾獲物清單的篩選）：網址參數以逗號分隔，例如 color=黑色,白色；呼叫 API 時轉成重複的 color= 參數 */
const MULTI_KEYS = ['color'];
const qList = v => String(v||'').split(',').filter(Boolean);
const mselLabel = (sel, all) => sel.length ? sel.join('、') : all;
const colorMulti = (sel=[]) => `<details class="msel" data-all="全部顏色">
  <summary><span class="msel-val">${esc(mselLabel(sel,'全部顏色'))}</span></summary>
  <div class="msel-pop">${colorChecks('color', sel)}<div class="msel-foot"><button type="button" class="btn sm" data-msel-clear>清除</button><button type="button" class="btn sm primary" data-msel-done>完成</button></div></div>
</details>`;
function bindMsel(root){
  root.querySelectorAll('.msel').forEach(d=>{
    const sync = () => { const sel = [...d.querySelectorAll('input:checked')].map(i=>i.value);
      d.querySelector('.msel-val').textContent = mselLabel(sel, d.dataset.all); d.classList.toggle('has', sel.length>0); };
    d.addEventListener('change', sync);
    d.querySelector('[data-msel-clear]').onclick = () => { d.querySelectorAll('input').forEach(i=>i.checked=false); sync(); d.dispatchEvent(new Event('change',{bubbles:true})); };
    d.querySelector('[data-msel-done]').onclick = () => d.open = false;
    sync();
  });
}
document.addEventListener('click', e=>{ document.querySelectorAll('.msel[open]').forEach(d=>{ if(!d.contains(e.target)) d.open=false; }); });
/* 篩選表單 → 網址參數（多選欄位以逗號合併） */
function formQuery(form){
  const p = new URLSearchParams(), fd = new FormData(form);
  for(const k of new Set(fd.keys())){
    const v = MULTI_KEYS.includes(k) ? fd.getAll(k).join(',') : String(fd.get(k)).trim();
    if(v) p.set(k, v);
  }
  return p.toString();
}
/* 網址參數 → GET /api/items 等列表的 query（顏色展開成陣列） */
const itemQuery = (q, extra={}) => ({q:q.q, type_id:q.type_id, building_id:q.building_id, floor:q.floor, color:qList(q.color), status:q.status,
  found_from:q.found_from, found_to:q.found_to, sort:q.sort, page:q.page, page_size:PAGE_SIZE, ...extra});
const colorChecks = (name, sel=[]) => `<div class="checks">${REF.colors.map(c=>`<label><input type="checkbox" name="${name}" value="${esc(c)}"${sel.includes(c)?' checked':''}>${swatch(c)}${esc(c)}</label>`).join('')}</div>`;
/* 場次名稱：API／DB 沒有 title，以「保管單位＋開始日期」顯示，例如「總圖一樓服務台 11/15 場」 */
const sessDate = s => { const d = D(s.start_time); return `${d.getMonth()+1}/${d.getDate()} 場`; };
const sessLabel = (s, a=s.authority) => `${a ? a.user_name + ' ' : ''}${sessDate(s)}`;
/* datetime-local 的值（API：不含時區的時間視為臺北時間） */
const localDT = d => { d = new Date(d); return new Date(d.getTime()-d.getTimezoneOffset()*6e4).toISOString().slice(0,16); };

/* ---------------- 分頁（offset；每頁 20 筆、最多前 1000 筆，API 第 0 節「分頁」）---------------- */
const PAGE_SIZE = 20, PAGE_CAP = 1000;
const totalText = (meta, unit='件') => meta.total_capped ? `${PAGE_CAP}+ 筆，只顯示前 ${PAGE_CAP} 筆，請增加篩選條件` : `共 ${meta.total} ${unit}符合條件`;
function pager(meta, base, q){
  const pages = Math.max(1, Math.ceil(meta.total/meta.page_size)); if(pages <= 1) return '';
  const link = n => { const p = new URLSearchParams(q); n > 1 ? p.set('page', n) : p.delete('page'); return base + (p.toString() ? '?'+p : ''); };
  const nums = [...new Set([1, meta.page-1, meta.page, meta.page+1, pages])].filter(n=>n>=1 && n<=pages).sort((a,b)=>a-b);
  let prev = 0, html = '';
  nums.forEach(n=>{ if(n-prev > 1) html += '<span class="pg-gap">…</span>'; html += n===meta.page ? `<span class="pg-n on" aria-current="page">${n}</span>` : `<a class="pg-n" href="${link(n)}">${n}</a>`; prev = n; });
  return `<nav class="pager" aria-label="分頁">${meta.page>1?`<a class="pg-n" href="${link(meta.page-1)}" aria-label="上一頁">‹</a>`:''}${html}${meta.page<pages?`<a class="pg-n" href="${link(meta.page+1)}" aria-label="下一頁">›</a>`:''}</nav>`;
}
/* 列表 API 的錯誤（例如 422 PAGE_LIMIT_EXCEEDED）顯示在列表位置，不讓整頁失敗 */
const listOrError = async (fn) => { try { return await fn(); } catch(err) { if(err instanceof ApiError && err.status===422) return {data:[], meta:{page:1, page_size:PAGE_SIZE, total:0}, error:err.message}; throw err; } };

/* ---------------- App state ---------------- */
/* 每個 HTML 頁面在載入 core.js 之前設定 window.APP_ROLE（guest／member／authority／admin）
   登入後 POST /api/auth/login 回傳 token 與 user（Me）；重新整理時以 GET /api/me 還原登入狀態 */
const ROLE_PAGE = {member:'member.html#/', authority:'authority.html#/a/items', admin:'admin.html#/ad/dash'};
const state = { role: window.APP_ROLE || 'guest', user:null };
const ROLE_HOME = {guest:'', member:'m/profile', authority:'a/items', admin:'ad/dash'};
const meId = () => state.user?.user_id;
/* 登入或註冊成功：存 token，轉到該角色的頁面 */
const finishLogin = d => { setToken(d.token); location.href = ROLE_PAGE[d.user.role]; };

/* ---------------- UI helpers ---------------- */
const $ = s => document.querySelector(s);
/* 顯示時間依字數加長（每字 0.25 秒，至少 4 秒），長一點的訊息也來得及看完 */
function toast(msg){ const t=$('#toast'); t.textContent=msg; t.hidden=false; clearTimeout(t._h); t._h=setTimeout(()=>t.hidden=true, Math.max(4000, String(msg).length*250)); }
/* 對話框：onOk(fd, form) 可回傳 Promise；回傳 false 時不關閉；丟出 ApiError 時把錯誤顯示在表單上、不關閉（409 除外）。
   成功後關閉並重新取得畫面資料 */
function modal(title, body, onOk, okText='確認'){
  $('#modal-root').innerHTML = `<div class="modal-bg"><form class="modal"><h3>${title}</h3>${body}
    <div class="actions"><button type="button" class="btn" data-x>取消</button><button class="btn primary">${okText}</button></div></form></div>`;
  const bg = $('#modal-root .modal-bg'), f = bg.querySelector('form'), ok = f.querySelector('.actions .primary');
  const close = ()=>$('#modal-root').innerHTML='';
  bg.addEventListener('click', e=>{ if(e.target===bg || e.target.hasAttribute('data-x')) close(); });
  f.addEventListener('submit', async e=>{ e.preventDefault(); if(ok.disabled) return;
    const fd = Object.fromEntries(new FormData(f)); fd._all = new FormData(f);
    ok.disabled = true;
    try { if(await onOk(fd, f) !== false){ close(); render(); } }
    catch(err){ if(err instanceof ApiError && err.status===409) close(); handleApiError(err, f); }   /* 409 狀態已變：關閉對話框並重新取得畫面 */
    finally { ok.disabled = false; } });
  const first = f.querySelector('input:not([type=hidden]),select,textarea'); first && first.focus();
  return f;
}
/* 按鈕操作：執行期間停用按鈕，失敗時顯示錯誤 */
async function act(btn, fn){ if(btn) btn.disabled = true; try { await fn(); } catch(err) { handleApiError(err); } finally { if(btn && btn.isConnected) btn.disabled = false; } }
const opt = (v,l,sel) => `<option value="${esc(v)}" ${sel==v?'selected':''}>${esc(l)}</option>`;
const bldGroups = () => { const g = new Map(); REF.buildings.forEach(b=>{ const d=b.department||'其他'; if(!g.has(d)) g.set(d,[]); g.get(d).push(b); }); return [...g]; };
const bldOptions = (sel, any) => (any?opt('',any,sel):'') + bldGroups().map(([d,bs])=>`<optgroup label="${esc(d)}">${bs.map(b=>opt(b.building_id,b.name,sel)).join('')}</optgroup>`).join('');
/* 樓層選項：常用樓層（API 的 floor 為不分大小寫的完全比對） */
const FLOORS = ['B3','B2','B1',...Array.from({length:12},(_,i)=>`${i+1}F`)];
const floorList = () => FLOORS;
const typeOptions = (sel, any) => (any?opt('',any,sel):'') + REF.types.map(t=>opt(t.type_id,t.name,sel)).join('');

/* ---------------- Router ---------------- */
function parseHash(){
  const h = location.hash.replace(/^#\/?/,'');
  const [path, qs] = h.split('?');
  return { parts: path.split('/').filter(Boolean), q: Object.fromEntries(new URLSearchParams(qs||'')) };
}
const go = h => { location.hash = h; };

/* ---------------- 導覽列：每個角色各自的選單 ---------------- */
const PUBLIC_NAV = [['','首頁'],['map','依地點搜尋'],['types','依類別搜尋'],['items','拾獲物清單'],['sessions','拍賣會']];
const NAV = {
  guest:     PUBLIC_NAV,
  member:    [...PUBLIC_NAV, ['m/tracks','失物追蹤'], ['m/orders','我的預約']],
  authority: [['','首頁'],['a/items','拾獲物管理'],['a/sessions','拍賣會'],['a/sales','交易'],['a/pending','逾期待處理'],['a/discard','待丟棄']],
  admin:     [['','首頁'],['ad/dash','管理總覽'],['ad/rules','保存天數'],['ad/users','使用者管理']],
};
const ROLE_LABEL = {member:'Member', authority:'Authority', admin:'Admin'};
const PROFILE_OF = {member:'m/profile', authority:'a/profile', admin:'ad/profile'};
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
  hourglass:'<path d="M7 3.5h10M7 20.5h10M8 3.5c0 4.5 8 4.5 8 8.5s-8 4-8 8.5M16 3.5c0 4.5-8 4.5-8 8.5"/>',
  trash:'<path d="M4.5 7h15M9.5 7V4.5h5V7M6.5 7l1 13h9l1-13"/>',
  users:'<circle cx="9" cy="8.5" r="3.2"/><path d="M3.5 19.5c0-3 2.5-5 5.5-5s5.5 2 5.5 5"/><circle cx="16.5" cy="9.5" r="2.4"/><path d="M15.5 14.6c2.6-.3 5 1.4 5 4.4"/>',
  building:'<path d="M4 20.5h16M6 20.5V9l6-4.5L18 9v11.5"/><path d="M9.5 20.5v-5h5v5M9.5 11.5h1M13.5 11.5h1"/>',
  rules:'<path d="M5 7h9M18 7h1M5 17h3M12 17h7"/><circle cx="16" cy="7" r="2"/><circle cx="10" cy="17" r="2"/>',
  login:'<path d="M14 4.5h4a1.5 1.5 0 0 1 1.5 1.5v12a1.5 1.5 0 0 1-1.5 1.5h-4"/><path d="M4.5 12h10M11 8.5 14.5 12 11 15.5"/>',
  logout:'<path d="M10 4.5H6A1.5 1.5 0 0 0 4.5 6v12A1.5 1.5 0 0 0 6 19.5h4"/><path d="M19.5 12h-10M16 8.5l3.5 3.5-3.5 3.5"/>',
};
const ICON_OF = {'ad/dash':'dash','a/items':'box','a/sales':'receipt','a/sessions':'sessions','a/discard':'trash','a/pending':'hourglass','ad/users':'users','ad/rules':'rules'};
const navIcon = k => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${NAV_ICON[ICON_OF[k]||k]||''}</svg>`;

function renderChrome(parts){
  const cur = parts.join('/');
  const isOn = h => h==='' ? cur==='' : cur===h || cur.startsWith(h+'/') ||
    (h==='items'&&parts[0]==='item') || (h==='sessions'&&parts[0]==='session') || (h==='a/sessions'&&cur.startsWith('a/session/')) || (h==='a/items'&&cur.startsWith('a/item/'));
  $('#mainnav').innerHTML = NAV[state.role].map(([h,l])=>{ const on = isOn(h);
    return `<a href="#/${h}" class="${on?'active':''}"${on?' aria-current="page"':''}>${navIcon(h)}${l}</a>`; }).join('');
  const tag = ROLE_TAG[state.role];
  $('#role-tag').hidden = !tag; $('#role-tag').textContent = tag || '';
  if(state.role==='guest'){
    $('#userbox').innerHTML = `<a class="signup-btn ${cur==='register'?'on':''}" href="#/register">註冊</a><a class="login-btn ${cur==='login'?'on':''}" href="#/login">${navIcon('login')}登入</a>`;
  } else {
    const u = state.user;
    const who = `<span class="uavatar">${esc(u.user_name.slice(0,1))}</span><span class="who"><b>${esc(u.user_name)}</b></span>`;
    $('#userbox').innerHTML = `<a class="user-chip ${cur===PROFILE_OF[state.role]?'on':''}" href="#/${PROFILE_OF[state.role]}" title="個人資料">${who}</a>`
      + `<a class="logout-btn" href="guest.html#/" title="登出" data-logout>${navIcon('logout')}<span>登出</span></a>`;
  }
}

/* 頁面函式為 async（先呼叫 API 再回傳 HTML）；換頁很快時，只顯示最後一次的結果 */
let renderSeq = 0;
async function render(){
  if(state.redirecting) return;
  const seq = ++renderSeq;
  const {parts, q} = parseHash();
  renderChrome(parts);
  const [p0,p1,p2] = parts;
  const guard = (role, fn) => state.role===role ? fn() : loginWall(role);
  const loading = setTimeout(()=>{ if(seq===renderSeq) $('#app').classList.add('is-loading'); }, 150);
  let html;
  try {
    switch(p0){
      case undefined: html = pageHome(); break;
      case 'login': html = state.role==='guest' ? pageLogin() : `<div class="empty">你已登入。<a href="guest.html#/" data-logout>登出</a></div>`; break;
      case 'register': html = state.role==='guest' ? pageRegister() : `<div class="empty">你已登入。<a href="guest.html#/" data-logout>登出</a></div>`; break;
      case 'map': html = await pageMap(); break;
      case 'types': html = await pageTypes(); break;
      case 'items': html = await pageItems(q); break;
      case 'item': html = await pageItem(p1); break;
      case 'authority': html = await pageAuthority(p1); break;
      case 'sessions': html = await pageSessions(); break;
      case 'session': html = await (p2 ? pageListing(p1, p2) : pageSession(p1)); break;
      case 'm': html = await guard('member', ()=>({profile:()=>mProfile(q), tracks:()=>mTracks(q), orders:()=>mOrders(q)}[p1]||(()=>mProfile(q)))()); break;
      case 'a': html = await guard('authority', ()=>p1==='session' ? aSession(p2) : p1==='item' ? aItem(p2) : ({profile:pageMyProfile, items:()=>aItems(q), sales:()=>aSales(q), sessions:()=>aSessions(q), discard:()=>aDiscard(q), pending:()=>aPending(q)}[p1]||(()=>aItems(q)))()); break;
      case 'ad': html = await guard('admin', ()=>({profile:pageMyProfile, dash:()=>adDash(q), rules:adRules, users:()=>adUsers(q)}[p1]||(()=>adDash(q)))()); break;
      default: html = `<div class="empty">找不到這個頁面。<a href="#/">回首頁</a></div>`;
    }
  } catch(err) {
    if(seq !== renderSeq) return;
    if(err instanceof ApiError && err.status===401 && state.role!=='guest'){ handleApiError(err); return; }
    if(!(err instanceof ApiError)) console.error(err);
    html = `<div class="empty">${esc(err instanceof ApiError ? err.message : '頁面載入失敗，請重新整理')}。<a href="#/${ROLE_HOME[state.role]}">回首頁</a></div>`;
  } finally { clearTimeout(loading); }
  if(seq !== renderSeq) return;
  $('#app').classList.remove('is-loading');
  $('#app').innerHTML = html;
  if(!$('#app [data-wall]')) bind[p0==='m'||p0==='a'||p0==='ad' ? p0+'/'+(p1||'') : p0||'home']?.(q, p1, p2);
}
const bind = {};
/* 頁面函式取得的資料，給該頁的 bind 使用（例如按鈕要用的物品資料） */
const PAGE = {};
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
/* FAQ：點問題展開答案 */
const HELP_FAQ = [
  ['東西不見了，要去哪裡找？', '在首頁輸入名稱或特徵，或從「依地點搜尋」「依類別搜尋」「拾獲物清單」用類別、顏色、日期篩選，查看各保管單位登記的拾獲物。'],
  ['清單上找不到我的東西怎麼辦？', '可能還沒有人撿到或登記。登入後建立「失物追蹤」，之後有符合條件的拾獲物登記時，系統會寄信通知你。'],
  ['找到了，要怎麼領回？', '在物品頁確認保管單位，攜帶學生證或身分證件前往，並說明物品特徵（顏色、品牌、內容物等）以便核對。'],
  ['撿到別人的東西該怎麼辦？', '拾獲物品後，請送交就近的行政單位，由管理人員統一保管並於本平台登記，方便失主查詢相關資訊及前往認領。為保障物品安全與個人隱私，請勿自行留存拾獲物品，或於網路上公開他人的證件及個人資料。'],
  ['什麼是拍賣會？', '超過招領期限的部分物品會在拍賣會以固定價格上架。登入後於開賣時間內預約，並在 7 天內至保管單位付款取貨。'],
  ['一定要註冊才能使用嗎？', '查詢拾獲物不需要登入；建立失物追蹤與預約拍賣品需要註冊一般會員帳號。'],
];
const HELP_GUIDE = () => `<div class="faq">${HELP_FAQ.map(([q,a],i)=>`<details class="faq-item"${i===0?' open':''}>
  <summary><span class="faq-q" aria-hidden="true">Q</span><span>${q}</span></summary><p>${a}</p></details>`).join('')}</div>`;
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
    <div class="help-panel" id="help-panel" role="dialog" aria-label="FAQ 與聲明" hidden>
      <div class="help-head">
        <div class="help-tabs" role="tablist" aria-label="說明">
          <button type="button" role="tab" data-help-tab="guide" aria-selected="true">FAQ</button>
          <button type="button" role="tab" data-help-tab="notice" aria-selected="false">聲明</button>
        </div>
        <button type="button" class="help-x" aria-label="關閉" data-help-close>×</button>
      </div>
      <div class="help-body" role="tabpanel"></div>
    </div>
    <button type="button" class="help-btn" aria-controls="help-panel" aria-expanded="false" title="FAQ 與聲明">
      <img src="assets/help-bulb.png" alt="FAQ 與聲明">
    </button>`;
  document.body.appendChild(root);
  const panel = root.querySelector('.help-panel'), btn = root.querySelector('.help-btn'), body = root.querySelector('.help-body');
  const show = tab => {
    root.querySelectorAll('[data-help-tab]').forEach(b=>b.setAttribute('aria-selected', b.dataset.helpTab===tab));
    body.innerHTML = tab==='notice' ? HELP_NOTICE() : HELP_GUIDE(); body.scrollTop = 0;
  };
  show('guide');
  const toggle = open => { panel.hidden = !open; btn.setAttribute('aria-expanded', open); root.classList.toggle('open', open); };
  btn.onclick = () => toggle(panel.hidden);
  root.addEventListener('click', e=>{
    const t = e.target.closest('[data-help-tab]'); if(t) show(t.dataset.helpTab);
    if(e.target.closest('[data-help-close]')) toggle(false);
  });
  document.addEventListener('keydown', e=>{ if(e.key==='Escape' && !panel.hidden){ toggle(false); btn.focus(); } });
  document.addEventListener('click', e=>{ if(!panel.hidden && !root.contains(e.target)) toggle(false); });
}

/* 登出（POST /api/auth/logout 只確認 token 有效，前端丟棄 token 即可） */
document.addEventListener('click', e=>{ if(e.target.closest('[data-logout]')){ if(getToken()) api('/auth/logout', {method:'POST'}).catch(()=>{}); clearToken(); } });

/* 啟動：抓基礎資料；Member／Authority／Admin 頁面以 GET /api/me 還原登入狀態，角色不符或未登入時回登入頁 */
async function boot(){
  try {
    const me = state.role !== 'guest' && getToken() ? api('/me').catch(err=>{ if(err.status===401) return null; throw err; }) : null;
    const [u] = await Promise.all([me, loadRef()]);
    if(state.role !== 'guest'){
      if(!u || u.role !== state.role){ state.redirecting = true; if(!u) clearToken(); location.replace(u ? ROLE_PAGE[u.role] : 'guest.html#/login'); return; }
      state.user = u;
    }
  } catch(err) {
    $('#app').innerHTML = `<div class="empty">${esc(err.message || '無法連線到伺服器')}。請確認後端已啟動後重新整理頁面。</div>`;
    return;
  }
  render();
}

/* 所有腳本載入後再啟動 */
window.addEventListener('DOMContentLoaded', boot);
window.addEventListener('DOMContentLoaded', mountHelp);
