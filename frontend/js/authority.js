/* =====================================================================
   Authority
   ===================================================================== */
const myItems = () => DB.items.filter(i=>i.authority_id===meId());
const mySessions = () => DB.sessions.filter(s=>s.authority_id===meId());

const localDT = d => { d = new Date(d); return new Date(d.getTime()-d.getTimezoneOffset()*6e4).toISOString().slice(0,16); };
/* 登錄（POST /api/authority/items）與修改（PUT /api/authority/items/{id}，僅 claiming 可改）共用表單 */
function itemModal(it){
  if(it && it.current_status!=='claiming') return handleApiError(new ApiError(409, {message:'只有「招領中」的物品可以修改資料', code:'INVALID_ITEM_STATUS'}));
  modal(it ? `修改物品資料：${esc(it.item_id)}` : '登記拾獲物', `
    <div class="form-grid">
      <label class="field">物品名稱 *<input name="name" required maxlength="100" value="${esc(it?.name||'')}"></label>
      <label class="field">類別 *<select name="type_id" required>${typeOptions(it?.type_id||'')}</select></label>
      <label class="field">實際拾獲時間 *<input type="datetime-local" name="found_time" value="${localDT(it?.found_time||NOW)}" max="${localDT(NOW)}" required></label>
      <label class="field">拾獲建築物 *<select name="found_building_id" required>${bldOptions(it?.found_building_id||authBld(meId()).building_id)}</select></label>
      <label class="field">樓層<input name="found_floor" placeholder="1F、B1" value="${esc(it?.found_floor||'')}"></label>
    </div>
    <div class="field" style="margin-top:12px">顏色（可複選）${colorChecks('colors', it?.colors||[])}</div>
    <label class="field" style="margin-top:12px">詳細地點描述<input name="loc" value="${esc(it?.location_description||'')}"></label>
    <label class="field" style="margin-top:12px">外觀描述<textarea name="desc" rows="3">${esc(it?.description||'')}</textarea></label>`, fd=>{
    const data = {name:fd.name, type_id:fd.type_id, colors:fd._all.getAll('colors'), description:fd.desc, found_time:fd.found_time,
      found_building_id:fd.found_building_id, found_floor:fd.found_floor, location_description:fd.loc};
    if(D(fd.found_time) > NOW){ toast('拾獲時間不得晚於現在'); return false; }
    if(it){ Object.assign(it, data); toast('已更新物品資料'); return; }
    const n = {item_id:nextId(DB.items,'item_id','I'), ...data, record_time:tick().toISOString(), authority_id:meId(), current_status:'claiming'};
    DB.items.push(n); DB.itemStatus.push({item_id:n.item_id, last_update_time:n.record_time, status:'claiming'});
    toast(`已登記 ${n.item_id}，狀態為「招領中」`);
  }, it ? '儲存' : '登記');
}
const newItemModal = () => itemModal();

/* 登記領回（POST /api/authority/items/{id}/reclaim）：只有 claiming 可以登記（組內決定：逾期後不能領回）；每件物品最多一筆 */
const RECLAIMABLE = ['claiming'];
function reclaimModal(it){
  if(!RECLAIMABLE.includes(it.current_status)) return handleApiError(new ApiError(409, {message:'此物品目前的狀態不能登記領回', code:'INVALID_ITEM_STATUS'}));
  modal(`登記領回：${esc(it.name)}`, `
    <p class="muted small">請現場核對身分與物品特徵後再登記。每件物品只能有一筆成功領回紀錄。</p>
    <div class="form-grid">
      <label class="field">領回者姓名 *<input name="claimant_name" required maxlength="50"></label>
      <label class="field">電話 *<input name="claimant_phone_number" required><small class="err" data-err="claimant_phone_number"></small></label>
      <label class="field">學號（非學生可空）<input name="claimant_student_id" maxlength="10"></label>
      <label class="field">證件末四碼<input name="claimant_id_last4" maxlength="4" pattern="[0-9A-Za-z]{4}"></label>
      <label class="field">領回時間 *<input type="datetime-local" name="reclaimed_time" value="${localDT(NOW)}" required></label>
    </div>`, (fd, f)=>{
    const phone = normPhone(fd.claimant_phone_number);
    if(!showErrors(f, /^[0-9]+$/.test(phone) ? {} : {claimant_phone_number:'電話號碼只能包含數字'})) return false;
    DB.reclaimed.push({item_id:it.item_id, claimant_student_id:fd.claimant_student_id||null, claimant_name:fd.claimant_name, claimant_phone_number:phone, claimant_id_last4:fd.claimant_id_last4||null, reclaimed_time:new Date(fd.reclaimed_time).toISOString()});
    setStatus(it,'reclaimed');
    /* 以領回者電話比對帳號，該帳號中符合此物品特徵的追蹤自動設為 found（已找到） */
    const u = DB.users.find(x=>x.phone_number===phone);
    let found = 0;
    if(u) DB.tracks.filter(t=>t.user_id===u.user_id && ['active','paused'].includes(t.status) && (!t.types.length||t.types.includes(it.type_id)) && (!t.colors.length||t.colors.some(c=>it.colors.includes(c)))).forEach(t=>{ t.status='found'; found++; });
    toast(`已登記領回${u?`（比對到會員 ${u.user_name}，${found} 筆追蹤改為已找到）`:''}`);
  }, '確認領回');
}

/* 物品管理（GET /api/authority/items）：篩選參數同 GET /api/items，分頁 */
/* 欄位標題篩選：點標題旁的漏斗開啟該欄的篩選（參數同 GET /api/items） */
const FUNNEL = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16l-6 7.5V19l-4-2v-4.5z"/></svg>';
const thFilter = (label, keys, q, body) => { const on = keys.some(k=>q[k] && !(k==='status' && q[k]==='all'));
  return `<th><details class="thf${on?' on':''}"><summary>${label}<span class="thf-ico" title="篩選">${FUNNEL}</span></summary>
    <div class="thf-pop">${body}<div class="thf-foot"><button type="button" class="btn sm" data-thf-clear="${keys.join(',')}">清除</button><button class="btn sm primary">套用</button></div></div></details></th>`; };
/* 拾獲物管理（GET /api/authority/items）：分頁；已領回的物品可查看領回紀錄 */
function aItems(q){
  const {rows, meta, error} = paginate(filterItems(myItems(), q), q);
  const f = (lab, el) => `<label class="field">${lab}${el}</label>`;
  return `
  <div class="page-head"><div><h2>拾獲物管理</h2><p>本單位保管的物品，${totalText(meta).replace('符合條件','')}</p></div><button class="btn primary" id="new-item">＋ 登記拾獲物</button></div>
  <div class="thf-bar"><div class="filter-chips">${activeChips(q, '#/a/items')}</div>${Object.keys(q).some(k=>k!=='page'&&q[k])?'<a class="btn sm" href="#/a/items">清除全部</a>':''}</div>
  ${error ? `<div class="empty">${error}</div>` : `<form id="thf-form" class="table-wrap"><table>
    <thead><tr><th>編號</th>
      ${thFilter('名稱', ['q','color'], q, f('關鍵字', `<input name="q" value="${esc(q.q||'')}" placeholder="名稱、描述、地點">`) + `<div class="field" style="margin-top:10px">顏色（可複選）${colorMulti(qList(q.color))}</div>`)}
      ${thFilter('類別', ['type_id'], q, f('類別', `<select name="type_id">${typeOptions(q.type_id,'全部類別')}</select>`))}
      ${thFilter('拾獲地點', ['building_id','floor'], q, f('拾獲建築物', `<select name="building_id">${bldOptions(q.building_id,'全部建築物')}</select>`) + `<div style="margin-top:10px">${f('樓層', `<select name="floor">${opt('','全部樓層',q.floor)}${floorList().map(x=>opt(x,x,q.floor)).join('')}</select>`)}</div>`)}
      ${thFilter('登記時間', ['sort','found_from','found_to'], q, f('排序', `<select name="sort">${opt('','最新登記',q.sort)}${opt('found_time_desc','最新拾獲',q.sort)}</select>`) + `<div class="thf-stack">${f('拾獲日期（起）', `<input type="date" name="found_from" value="${esc(q.found_from||'')}">`)}${f('拾獲日期（迄）', `<input type="date" name="found_to" value="${esc(q.found_to||'')}">`)}</div>`)}
      <th>招領期限</th>
      ${thFilter('狀態', ['status'], q, f('狀態', `<select name="status">${opt('all','全部狀態',q.status||'all')}${Object.keys(STATUS).map(k=>opt(k,STATUS[k],q.status)).join('')}</select>`))}
      <th></th></tr></thead>
    <tbody>${rows.map(i=>`<tr>
      <td>${i.item_id}</td><td><a href="#/a/item/${i.item_id}">${esc(i.name)}</a></td><td>${esc(typ(i.type_id).name)}</td>
      <td>${esc(bld(i.found_building_id).name)} ${esc(i.found_floor||'')}</td><td>${fmt(i.record_time)}</td>
      <td class="${i.current_status==='claiming'&&NOW>claimDeadline(i)?'':'muted'}">${fmtD(claimDeadline(i))}</td><td>${tag(i.current_status)}</td>
      <td>${RECLAIMABLE.includes(i.current_status)?`<button type="button" class="btn sm primary" data-reclaim="${i.item_id}">登記領回</button>`
        : i.current_status==='reclaimed'?`<button type="button" class="btn sm" data-reclaimed="${i.item_id}">領回紀錄</button>`:''}</td>
    </tr>`).join('') || '<tr><td colspan="8" class="muted">沒有資料</td></tr>'}</tbody>
  </table></form>${pager(meta, '#/a/items', q)}`}`;
}
/* 領回紀錄（AuthorityItemDetail.reclaimed） */
function reclaimedModal(it){
  const r = DB.reclaimed.find(x=>x.item_id===it.item_id);
  if(!r) return toast('找不到領回紀錄');
  $('#modal-root').innerHTML = `<div class="modal-bg"><div class="modal"><h3>領回紀錄：${esc(it.name)}</h3>
    <dl class="kv"><dt>領回者</dt><dd>${esc(r.claimant_name)}</dd><dt>電話</dt><dd>${esc(r.claimant_phone_number)}</dd>
      <dt>學號</dt><dd>${esc(r.claimant_student_id||'—')}</dd><dt>證件末四碼</dt><dd>${esc(r.claimant_id_last4||'—')}</dd><dt>領回時間</dt><dd>${fmt(r.reclaimed_time)}</dd></dl>
    <div class="actions"><button type="button" class="btn primary" data-x>關閉</button></div></div></div>`;
  const bg = $('#modal-root .modal-bg');
  bg.onclick = e => { if(e.target===bg || e.target.hasAttribute('data-x')) $('#modal-root').innerHTML=''; };
}
bind['a/items'] = () => {
  $('#new-item').onclick = newItemModal;
  document.querySelectorAll('[data-reclaim]').forEach(b=>b.onclick=()=>reclaimModal(item(b.dataset.reclaim)));
  document.querySelectorAll('[data-reclaimed]').forEach(b=>b.onclick=()=>reclaimedModal(item(b.dataset.reclaimed)));
  const form = $('#thf-form'); if(!form) return;
  /* 套用：把目前網址條件與所有欄位的篩選合併後重新查詢 */
  form.onsubmit = e => { e.preventDefault(); const p = formQuery(form); go('#/a/items' + (p?'?'+p:'')); };
  form.querySelectorAll('[data-thf-clear]').forEach(b=>b.onclick=()=>{
    const p = new URLSearchParams(parseHash().q); b.dataset.thfClear.split(',').forEach(k=>p.delete(k)); p.delete('page'); go('#/a/items' + (p.toString()?'?'+p:'')); });
  bindMsel(form);
  /* 篩選視窗浮在表格外（表格容器可橫向捲動，會裁切一般下拉）：開啟時依標題位置定位，同時只開一個 */
  const pops = form.querySelectorAll('.thf');
  pops.forEach(d=>d.addEventListener('toggle', ()=>{ if(!d.open) return;
    pops.forEach(o=>{ if(o!==d) o.open = false; });
    const r = d.querySelector('summary').getBoundingClientRect(), pop = d.querySelector('.thf-pop');
    pop.style.top = (r.bottom + 6) + 'px'; pop.style.left = Math.max(12, Math.min(r.left, innerWidth - pop.offsetWidth - 12)) + 'px'; }));
};
/* 點表格外或捲動頁面時關閉欄位篩選（全域只註冊一次） */
const closeThf = e => { if(e.type==='scroll' || !e.target.closest('.thf')) document.querySelectorAll('.thf[open]').forEach(d=>d.open = false); };
document.addEventListener('click', closeThf); window.addEventListener('scroll', closeThf, {passive:true});

/* 物品管理詳情（AuthorityItemDetail）：物品資訊、狀態歷程、領回紀錄、上架紀錄 */
const preserveDeadline = it => { const r = rule(it.type_id); return r ? new Date(D(it.record_time).getTime() + r.max_preserve_days*DAY) : null; };
function aItem(id){
  const it = item(id);
  if(!it || it.authority_id!==meId()) return `<div class="empty">找不到物品，或此物品不是由你的單位保管。<a href="#/a/items">回拾獲物管理</a></div>`;
  const t = typ(it.type_id);
  const history = DB.itemStatus.filter(s=>s.item_id===id).sort((a,b)=>D(a.last_update_time)-D(b.last_update_time));
  const rec = DB.reclaimed.find(r=>r.item_id===id);
  const listings = DB.sellingItems.filter(x=>x.item_id===id).map(x=>({...x, s:sess(x.session_id)})).sort((a,b)=>D(a.s.start_time)-D(b.s.start_time));
  const pd = preserveDeadline(it);
  return `
  <div class="page-head"><div><h2>${ico(t)} ${esc(it.name)}</h2><p>物品編號 ${esc(it.item_id)}・${STATUS[it.current_status]}</p></div>
    <div class="row">${it.current_status==='claiming'?'<button class="btn" id="edit-item">修改資料</button>':''}${RECLAIMABLE.includes(it.current_status)?'<button class="btn primary" id="reclaim-item">登記領回</button>':it.current_status==='reclaimed'?'<button class="btn" id="reclaimed-item">領回紀錄</button>':''}</div></div>
  <div class="grid g2 detail-grid">
    <div class="card"><h3 class="card-h">物品資訊</h3>
      <dl class="kv">
        <dt>類別</dt><dd>${esc(t.name)}</dd>
        <dt>顏色</dt><dd>${it.colors.length?colorChips(it.colors):'—'}</dd>
        <dt>外觀描述</dt><dd>${esc(it.description||'—')}</dd>
        <dt>拾獲時間</dt><dd>${fmt(it.found_time)}</dd>
        <dt>登記時間</dt><dd>${fmt(it.record_time)}</dd>
        <dt>拾獲地點</dt><dd>${esc(bld(it.found_building_id).name)} ${esc(it.found_floor||'')}<div class="muted small">${esc(it.location_description||'')}</div></dd>
        <dt>招領期限</dt><dd>${fmtD(claimDeadline(it))}</dd>
        <dt>最長保存至</dt><dd>${pd?fmtD(pd):'<span class="muted">—（此類別無販售規則）</span>'}</dd>
        <dt>目前狀態</dt><dd>${tag(it.current_status)}</dd>
      </dl>
    </div>
    <div class="card"><h3 class="card-h">狀態歷程</h3>
      <ol class="status-tl">${history.map((h,i)=>`<li class="${i===history.length-1?'now':''}"><span class="tl-dot" aria-hidden="true"></span>${tag(h.status)}<time>${fmt(h.last_update_time)}</time></li>`).join('')}</ol>
    </div>
    <div class="card"><h3 class="card-h">領回紀錄</h3>
      ${rec ? `<dl class="kv">
        <dt>領回者</dt><dd>${esc(rec.claimant_name)}</dd>
        <dt>電話</dt><dd>${esc(rec.claimant_phone_number)}</dd>
        <dt>學號</dt><dd>${esc(rec.claimant_student_id||'—')}</dd>
        <dt>證件末四碼</dt><dd>${esc(rec.claimant_id_last4||'—')}</dd>
        <dt>領回時間</dt><dd>${fmt(rec.reclaimed_time)}</dd></dl>` : '<p class="muted">尚未領回。</p>'}
    </div>
    <div class="card"><h3 class="card-h">上架紀錄</h3>
      ${listings.length ? `<div class="table-wrap" style="border:none"><table>
        <thead><tr><th>場次</th><th>開放時間</th><th>刊登名稱</th><th>售價</th></tr></thead>
        <tbody>${listings.map(x=>`<tr><td><a href="#/a/session/${x.session_id}">${esc(sessDate(x.s))}</a><div class="muted small">${x.session_id}</div></td>
          <td>${fmt(x.s.start_time)}<div class="muted small">至 ${fmt(x.s.end_time)}</div></td><td>${esc(x.selling_name)}</td><td>NT$ ${x.price}</td></tr>`).join('')}</tbody></table></div>`
        : '<p class="muted">尚未上架過拍賣會。</p>'}
    </div>
  </div>`;
}
bind['a/item'] = (q, _, id) => {
  const it = item(id); if(!it) return;
  $('#edit-item') && ($('#edit-item').onclick = () => itemModal(it));
  $('#reclaim-item') && ($('#reclaim-item').onclick = () => reclaimModal(it));
  $('#reclaimed-item') && ($('#reclaimed-item').onclick = () => reclaimedModal(it));
};

function aSales(q){
  const tab = q.tab || 'pending_payment';
  const sids = mySessions().map(s=>s.session_id);
  const all = DB.sales.filter(s=>sids.includes(s.session_id)).sort((a,b)=>D(b.order_time)-D(a.order_time));
  const list = all.filter(s=>s.status===tab);
  return `
  <div class="page-head"><div><h2>交易清單</h2><p>本單位所屬拍賣場次的預約與交易紀錄</p></div></div>
  <div class="tabs">${Object.entries(SALE_STATUS).map(([k,l])=>`<button class="${tab===k?'on':''}" data-tab="${k}">${l}<span class="count">${all.filter(s=>s.status===k).length}</span></button>`).join('')}</div>
  <div class="table-wrap"><table>
    <thead><tr><th>交易</th><th>商品</th><th>場次</th><th>購買者</th><th>價格</th><th>下單時間</th><th>付款期限</th><th>取貨</th><th></th></tr></thead>
    <tbody>${list.map(s=>{ const x = DB.sellingItems.find(si=>si.item_id===s.item_id&&si.session_id===s.session_id); const b = usr(s.buyer_user_id);
      return `<tr><td>${s.sale_id}</td><td>${esc(x.selling_name)}</td><td>${esc(sessLabel(sess(s.session_id)))}</td>
      <td>${esc(b.user_name)}<div class="muted small">${esc(b.phone_number||'')}</div></td><td>NT$ ${x.price}</td><td>${fmt(s.order_time)}</td>
      <td>${s.status==='pending_payment'?fmt(payDeadline(s)):'—'}</td><td>${fmt(s.pickup_time)}</td>
      <td class="row" style="flex-wrap:nowrap">${s.status==='pending_payment'?`<button class="btn sm primary" data-pay="${s.sale_id}">確認付款</button><button class="btn sm danger" data-acancel="${s.sale_id}">取消</button>`:''}
        ${s.status==='completed'&&!s.pickup_time?`<button class="btn sm" data-pickup="${s.sale_id}">記錄取貨</button>`:''}</td></tr>`;}).join('') || '<tr><td colspan="9" class="muted">沒有資料</td></tr>'}</tbody>
  </table></div>`;
}
bind['a/sales'] = () => {
  const S = id => DB.sales.find(s=>s.sale_id===id);
  document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>go('#/a/sales?tab='+b.dataset.tab));
  document.querySelectorAll('[data-pay]').forEach(b=>b.onclick=()=>modal('確認付款', '<p>確認已收到款項？交易將標記為「已完成」、物品更新為「已售出」。</p>', ()=>{ const s=S(b.dataset.pay); s.status='completed'; setStatus(item(s.item_id),'sold'); toast('交易完成'); }));
  document.querySelectorAll('[data-pickup]').forEach(b=>b.onclick=()=>{ S(b.dataset.pickup).pickup_time = tick().toISOString(); render(); toast('已記錄取貨時間'); });
  document.querySelectorAll('[data-acancel]').forEach(b=>b.onclick=()=>modal('取消交易', '<p>確定取消此筆預約？</p>', ()=>{ cancelSale(S(b.dataset.acancel),'cancelled'); toast('已取消'); }));
};

/* 拍賣會：場次清單＋逾期物品（GET /api/authority/overdue?list=sellable，含已安排場次的物品） */
/* 場次狀態標籤：進行中用實心綠色標籤（後台不加動畫） */
const phaseTag = ph => `<span class="tag ${ph==='ongoing'?'tag-live':ph==='ended'?'dim':''}">${PHASE[ph]}</span>`;
function aSessions(){
  const overdue = myItems().filter(i=>SALE_FLOW.includes(i.current_status))
    .sort((a,b)=>(preserveDeadline(a)||Infinity)-(preserveDeadline(b)||Infinity));
  return `
  <div class="page-head"><div><h2>拍賣會清單</h2><p>只能管理本帳號建立的場次。場次開始後刊登資訊將鎖定。</p></div><button class="btn primary" id="new-session">＋ 建立場次</button></div>
  <div class="table-wrap"><table>
    <thead><tr><th>場次</th><th>開始</th><th>結束</th><th>狀態</th><th>商品數</th><th>已售出</th><th></th></tr></thead>
    <tbody>${mySessions().map(s=>{ const its = DB.sellingItems.filter(x=>x.session_id===s.session_id);
      const sold = DB.sales.filter(x=>x.session_id===s.session_id && x.status==='completed').length;
      return `<tr class="${sessPhase(s)==='ongoing'?'sess-row-live':''}"><td><b>${esc(sessDate(s))}</b><div class="muted small">${s.session_id}</div></td><td>${fmt(s.start_time)}</td><td>${fmt(s.end_time)}</td>
      <td>${phaseTag(sessPhase(s))}</td><td>${its.length}</td><td>${sold}</td>
      <td><a class="btn sm" href="#/a/session/${s.session_id}">${sessPhase(s)==='upcoming'?'管理':'查看'}</a></td></tr>`;}).join('') || '<tr><td colspan="7" class="muted">尚未建立場次</td></tr>'}</tbody>
  </table></div>
  <h3 class="sec-title">逾期物品（${overdue.length}）</h3>
  <p class="muted small" style="margin:-4px 0 12px">已超過招領期限、等待上架販售；同一件物品可以同時安排在多個場次，超過最長保存期限仍未售出將轉為待丟棄。</p>
  <div class="od-grid">${overdue.map(i=>overdueCard(i)).join('') || '<div class="empty">目前沒有逾期物品</div>'}</div>`;
}
bind['a/sessions'] = () => {
  $('#new-session').onclick = () => sessionModal();
  document.querySelectorAll('[data-list]').forEach(b=>b.onclick=()=>listModal(item(b.dataset.list)));
};
/* 建立（POST /api/authority/sessions）與修改（PUT .../{id}，僅開始前）共用：start_time、end_time */
function sessionModal(s){
  if(s && sessPhase(s)!=='upcoming') return handleApiError(new ApiError(409, {message:'場次已開始，無法修改', code:'SESSION_LOCKED'}));
  modal(s ? '修改場次時間' : '建立販售場次', `
    <div class="form-grid">
      <label class="field">開始時間<input type="datetime-local" name="start" required value="${s ? localDT(s.start_time) : '2026-11-24T20:00'}"><small class="err" data-err="start"></small></label>
      <label class="field">結束時間<input type="datetime-local" name="end" required value="${s ? localDT(s.end_time) : '2026-12-01T20:00'}"><small class="err" data-err="end"></small></label>
    </div>`, (fd, f)=>{
    const err = {};
    if(D(fd.start) <= NOW) err.start = '開始時間必須晚於現在';
    if(D(fd.end) <= D(fd.start)) err.end = '結束時間必須晚於開始時間';
    if(!showErrors(f, err)) return false;
    if(s){ Object.assign(s, {start_time:fd.start, end_time:fd.end}); toast('已更新場次時間'); return; }
    const id = nextId(DB.sessions,'session_id','S');
    DB.sessions.push({session_id:id, authority_id:meId(), start_time:fd.start, end_time:fd.end});
    toast('已建立場次'); setTimeout(()=>go('#/a/session/'+id));
  }, s ? '儲存' : '建立');
}


function aSession(id){
  const s = sess(id);
  if(!s || s.authority_id!==meId()) return `<div class="empty">找不到場次，或此場次不屬於你的帳號。</div>`;
  const ph = sessPhase(s), locked = ph!=='upcoming';
  const listed = DB.sellingItems.filter(x=>x.session_id===id);
  const eligible = myItems().filter(i=>SALE_FLOW.includes(i.current_status) && typ(i.type_id).overdue_action==='sell' && !listed.some(x=>x.item_id===i.item_id));
  return `
  <div class="page-head"><div><h2 class="title-tag">${esc(sessLabel(s))}${phaseTag(ph)}</h2><p>${fmt(s.start_time)} – ${fmt(s.end_time)}</p></div>
    <div class="row">${locked?'':'<button class="btn" id="edit-session">修改時間</button><button class="btn danger" id="delete-session">刪除場次</button>'}</div></div>
  ${locked?`<div class="lock-note" role="note">
    <span class="lock-ico" aria-hidden="true"><svg viewBox="0 0 24 24"><rect x="5" y="10.5" width="14" height="10" rx="2.5"/><path d="M8.5 10.5V8a3.5 3.5 0 0 1 7 0v2.5"/><circle cx="12" cy="15.5" r="1.4"/></svg></span>
    <div><b>場次已${ph==='ongoing'?'開始':'結束'}</b><span>無法新增物品或修改刊登資訊。</span></div></div>`:''}
  <h3 style="margin-bottom:10px">已上架商品（${listed.length}）</h3>
  <div class="table-wrap" style="margin-bottom:24px"><table>
    <thead><tr><th>物品</th><th>展示名稱</th><th>照片</th><th>售價</th><th>物品狀態</th><th></th></tr></thead>
    <tbody>${listed.map(x=>{ const it=item(x.item_id); return `<tr>
      <td><a href="#/a/item/${it.item_id}">${it.item_id}</a> ${esc(it.name)}</td>
      <td>${locked?esc(x.selling_name):`<input data-f="selling_name" data-i="${x.item_id}" value="${esc(x.selling_name)}">`}</td>
      <td><div class="ph-cell">${x.photo_url?`<img class="ph-thumb" src="${esc(x.photo_url)}" alt="">`:'<span class="err-text small">尚未上傳（必填）</span>'}
        ${locked?'':`<label class="btn sm ph-up">${x.photo_url?'更換':'上傳'}<input type="file" accept="image/jpeg,image/png,image/webp" data-photo="${x.item_id}" hidden></label>`}</div></td>
      <td>${locked?'NT$ '+x.price:`<input type="number" min="0" data-f="price" data-i="${x.item_id}" value="${x.price}">`}</td>
      <td>${tag(it.current_status)}</td>
      <td>${locked?'':`<button class="btn sm danger" data-unlist="${x.item_id}">下架</button>`}</td></tr>`;}).join('') || '<tr><td colspan="6" class="muted">尚無商品</td></tr>'}</tbody>
  </table></div>
  ${locked?'':`<h3 class="sec-title">可加入的逾期物品（${eligible.length}）</h3>
  <p class="muted small" style="margin:-4px 0 12px">同一件物品可以同時安排在多個場次；被預約後，其他場次會自動隱藏。</p>
  <div class="od-grid">${eligible.map(i=>overdueCard(i)).join('') || '<div class="empty">目前沒有符合販售條件的物品</div>'}</div>`}`;
}
/* 商品照片（PUT /api/authority/sessions/{id}/items/{item_id}/photo，multipart 欄位 photo）。
   規格：jpg／png／webp、5 MB 以內；示範環境縮圖後存成 data URL，代替後端上傳到 R2 回傳的 photo_url */
function processPhoto(f){
  return new Promise((ok, fail)=>{
    if(!['image/jpeg','image/png','image/webp'].includes(f.type)) return fail(new Error('照片只接受 jpg、png、webp'));
    if(f.size > 5*1024*1024) return fail(new Error('照片大小上限為 5 MB'));
    const img = new Image(), url = URL.createObjectURL(f);
    img.onload = () => { const k = Math.min(1, 800/Math.max(img.width, img.height)), c = document.createElement('canvas');
      c.width = Math.round(img.width*k); c.height = Math.round(img.height*k);
      c.getContext('2d').drawImage(img, 0, 0, c.width, c.height); URL.revokeObjectURL(url); ok(c.toDataURL('image/jpeg', .82)); };
    img.onerror = () => fail(new Error('無法讀取這張照片'));
    img.src = url;
  });
}
bind['a/session'] = (q, _, id) => {
  const ss = sess(id);
  $('#edit-session') && ($('#edit-session').onclick = () => sessionModal(ss));
  /* 刪除場次（DELETE /api/authority/sessions/{id}，僅開始前）：已上架的物品回到 overdue_pending */
  $('#delete-session') && ($('#delete-session').onclick = () => modal('刪除場次', `<p>確定要刪除「${esc(sessLabel(ss))}」嗎？已上架的 ${DB.sellingItems.filter(x=>x.session_id===id).length} 件物品若沒有其他場次，會回到「逾期待處理」。</p>`, ()=>{
    const its = DB.sellingItems.filter(x=>x.session_id===id).map(x=>item(x.item_id));
    DB.sellingItems = DB.sellingItems.filter(x=>x.session_id!==id);
    DB.sessions = DB.sessions.filter(x=>x.session_id!==id);
    its.forEach(syncSaleStatus);
    toast('已刪除場次'); setTimeout(()=>go('#/a/sessions'));
  }, '刪除'));
  document.querySelectorAll('[data-f]').forEach(inp=>inp.onchange=()=>{
    const x = DB.sellingItems.find(s=>s.session_id===id && s.item_id===inp.dataset.i);
    x[inp.dataset.f] = inp.dataset.f==='price' ? Number(inp.value) : inp.value; toast('已儲存');
  });
  /* 上傳照片（PUT /api/authority/sessions/{id}/items/{item_id}/photo，multipart 欄位 photo）。
     規格：jpg／png／webp、5 MB 以內；示範環境縮圖後存成 data URL，代替後端上傳到 R2 回傳的 photo_url */
  document.querySelectorAll('[data-photo]').forEach(inp=>inp.onchange=()=>{
    const f = inp.files[0]; if(!f) return;
    processPhoto(f).then(url=>{ DB.sellingItems.find(s=>s.session_id===id && s.item_id===inp.dataset.photo).photo_url = url; render(); toast('照片已上傳'); }).catch(e=>toast(e.message));
  });
  document.querySelectorAll('[data-unlist]').forEach(b=>b.onclick=()=>{
    DB.sellingItems = DB.sellingItems.filter(x=>!(x.session_id===id && x.item_id===b.dataset.unlist));
    const it = item(b.dataset.unlist);
    syncSaleStatus(it);
    render();
  });
  document.querySelectorAll('[data-list]').forEach(b=>b.onclick=()=>listModal(item(b.dataset.list), id));
};

/* 逾期物品卡片（拍賣會頁、場次管理頁共用） */
const activeSessionsOf = i => DB.sellingItems.filter(x=>x.item_id===i.item_id && sess(x.session_id) && sessPhase(sess(x.session_id))!=='ended').map(x=>sess(x.session_id));
function overdueCard(i, {showSessions=false}={}){
  const t = typ(i.type_id), lim = preserveDeadline(i), left = lim ? Math.ceil((lim-NOW)/DAY) : null, ss = activeSessionsOf(i), sellable = t.overdue_action==='sell';
  return `<div class="od-card">
    <div class="od-top"><span class="od-ico">${ico(t)}</span>
      <div class="od-name"><a href="#/a/item/${i.item_id}">${esc(i.name)}</a><span>${i.item_id}・${esc(t.name)}</span></div></div>
    <div class="od-meta">
      ${left===null ? '' : `<span class="${left<0?'over':left<=14?'soon':''}"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/></svg>${left<0?'已超過保存期限':`剩 ${left} 天`}</span>`}
      ${ss.length ? `<span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3.5 12.6V4.5a1 1 0 0 1 1-1h8.1a1 1 0 0 1 .7.3l7.3 7.3a1 1 0 0 1 0 1.4l-8.1 8.1a1 1 0 0 1-1.4 0l-7.3-7.3a1 1 0 0 1-.3-.7z"/><circle cx="8.2" cy="8.2" r="1.4"/></svg>已在 ${ss.length} 個場次</span>` : ''}
    </div>
    ${showSessions && ss.length ? `<div class="od-sessions">${ss.map(x=>`<a class="chip ses-chip" href="#/a/session/${x.session_id}">${esc(sessDate(x))}</a>`).join('')}</div>` : ''}
    ${sellable ? `<button type="button" class="btn sm primary od-btn" data-list="${i.item_id}">加入場次</button>` : '<span class="od-no">此類別不可上架</span>'}
  </div>`;
}
/* 加入場次（POST /api/authority/sessions/{id}/items：item_id、selling_name、price；照片必傳）
   從場次頁加入時已知場次；從拍賣會頁加入時讓使用者選擇尚未開始、且尚未上架此物品的場次 */
function listModal(it, sid){
  const choices = mySessions().filter(s=>sessPhase(s)==='upcoming' && !DB.sellingItems.some(x=>x.item_id===it.item_id && x.session_id===s.session_id))
    .sort((a,b)=>D(a.start_time)-D(b.start_time));
  if(!sid && !choices.length) return toast('沒有可加入的場次，請先建立尚未開始的場次');
  let photo = null, busy = false;
  modal(`加入場次：${esc(it.name)}`, `
    ${sid ? '' : `<label class="field" style="margin-bottom:12px">場次 *<select name="session_id" required>${choices.map(s=>opt(s.session_id, `${sessDate(s)}（${fmt(s.start_time)} 開始）`)).join('')}</select></label>`}
    <div class="form-grid">
      <label class="field">展示名稱 *<input name="selling_name" value="${esc(it.name)}" required></label>
      <label class="field">售價（NT$）*<input type="number" min="0" name="price" required></label></div>
    <div class="field" style="margin-top:12px">商品照片 *
      <div class="photo-pick"><span class="photo-prev" id="photo-prev">${ico(typ(it.type_id))}</span>
        <div><label class="btn sm">選擇照片<input type="file" accept="image/jpeg,image/png,image/webp" id="photo-file" hidden></label>
        <p class="muted small" style="margin:6px 0 0">必傳；jpg、png、webp，5 MB 以內。</p><small class="err" data-err="photo"></small></div></div></div>`, (fd, f)=>{
    if(busy){ toast('照片處理中，請稍候'); return false; }
    if(!showErrors(f, photo ? {} : {photo:'請上傳商品照片'})) return false;
    const target = sid || fd.session_id;
    DB.sellingItems.push({item_id:it.item_id, session_id:target, selling_name:fd.selling_name, photo_url:photo, price:Number(fd.price)});
    syncSaleStatus(it); toast(`已加入 ${sessDate(sess(target))}`);
  }, '加入');
  $('#photo-file').onchange = e => { const f = e.target.files[0]; if(!f) return; busy = true;
    processPhoto(f).then(url=>{ photo = url; $('#photo-prev').innerHTML = `<img src="${url}" alt="">`; }).catch(err=>{ e.target.value=''; toast(err.message); }).finally(()=>busy=false); };
}

function aDiscard(){
  const list = myItems().filter(i=>i.current_status==='waiting_disposal');
  return `
  <div class="page-head"><div><h2>待丟棄物品清單</h2><p>實際丟棄後請按「確認已丟棄」，讓系統紀錄與現場一致。</p></div></div>
  <div class="table-wrap"><table>
    <thead><tr><th>編號</th><th>名稱</th><th>類別</th><th>逾期處理</th><th>登記時間</th><th>進入待丟棄</th><th></th></tr></thead>
    <tbody>${list.map(i=>{ const since = DB.itemStatus.filter(s=>s.item_id===i.item_id && s.status==='waiting_disposal').pop();
      return `<tr><td>${i.item_id}</td><td><a href="#/a/item/${i.item_id}">${esc(i.name)}</a></td><td>${esc(typ(i.type_id).name)}</td>
      <td>${typ(i.type_id).overdue_action==='sell'?'超過保存期限':'類別規定'+(OVERDUE[typ(i.type_id).overdue_action]||'丟棄')}</td><td>${fmtD(i.record_time)}</td><td>${fmt(since&&since.last_update_time)}</td>
      <td><button class="btn sm primary" data-discard="${i.item_id}">確認已丟棄</button></td></tr>`;}).join('') || '<tr><td colspan="7" class="muted">沒有待丟棄物品</td></tr>'}</tbody>
  </table></div>`;
}
bind['a/discard'] = () => document.querySelectorAll('[data-discard]').forEach(b=>b.onclick=()=>modal('確認已丟棄', `<p>確認「${esc(item(b.dataset.discard).name)}」已實際丟棄？此操作為最終處理。</p>`, ()=>{ setStatus(item(b.dataset.discard),'disposed'); toast('已登記為「已丟棄」'); }));
