/* =====================================================================
   Authority（所有 /api/authority/* 只能操作自己保管的物品與自己的場次）
   ===================================================================== */
/* 登錄（POST /api/authority/items）與修改（PUT /api/authority/items/{id}，僅 claiming 可改）共用表單；it 為 AuthorityItemDetail */
function itemModal(it){
  if(it && it.current_status!=='claiming') return handleApiError(new ApiError(409, {message:'只有「招領中」的物品可以修改資料', code:'INVALID_ITEM_STATUS'}));
  const now = localDT(new Date());
  modal(it ? `修改物品資料：${esc(it.item_id)}` : '登記拾獲物', `
    <div class="form-grid">
      <label class="field">物品名稱 *<input name="name" required maxlength="100" value="${esc(it?.name||'')}"><small class="err" data-err="name"></small></label>
      <label class="field">類別 *<select name="type_id" required>${typeOptions(it?.type.type_id||'')}</select><small class="err" data-err="type_id"></small></label>
      <label class="field">實際拾獲時間 *<input type="datetime-local" name="found_time" value="${it ? localDT(it.found_time) : now}" max="${now}" required><small class="err" data-err="found_time"></small></label>
      <label class="field">拾獲建築物 *<select name="found_building_id" required>${bldOptions(it?.found_building.building_id || state.user.building?.building_id)}</select><small class="err" data-err="found_building_id"></small></label>
      <label class="field">樓層<input name="found_floor" maxlength="20" placeholder="1F、B1" value="${esc(it?.found_floor||'')}"><small class="err" data-err="found_floor"></small></label>
    </div>
    <div class="field" style="margin-top:12px">顏色（可複選）${colorChecks('colors', it?.colors||[])}<small class="err" data-err="colors"></small></div>
    <label class="field" style="margin-top:12px">詳細地點描述<input name="location_description" value="${esc(it?.location_description||'')}"><small class="err" data-err="location_description"></small></label>
    <label class="field" style="margin-top:12px">外觀描述<textarea name="description" rows="3">${esc(it?.description||'')}</textarea><small class="err" data-err="description"></small></label>`, async (fd, f)=>{
    if(D(fd.found_time) > new Date()){ showErrors(f, {found_time:'拾獲時間不得晚於現在'}); return false; }
    const body = {name:fd.name.trim(), type_id:fd.type_id, colors:fd._all.getAll('colors'), description:fd.description, found_time:fd.found_time,
      found_building_id:fd.found_building_id, found_floor:fd.found_floor.trim(), location_description:fd.location_description};
    if(it){ await api(`/authority/items/${it.item_id}`, {method:'PUT', body}); toast('已更新物品資料'); return; }
    const n = await api('/authority/items', {method:'POST', body});
    toast(`已登記 ${n.item_id}，狀態為「招領中」`);
  }, it ? '儲存' : '登記');
}

/* 登記領回（POST /api/authority/items/{id}/reclaim）：只有 claiming 可以登記；每件物品最多一筆
   會員出示認領碼時一併填入會員編號與認領碼（兩者同時填或同時留空），領回紀錄會連結到該會員 */
const RECLAIMABLE = ['claiming'];
function reclaimModal(it){
  if(!RECLAIMABLE.includes(it.current_status)) return handleApiError(new ApiError(409, {message:'此物品目前的狀態不能登記領回', code:'INVALID_ITEM_STATUS'}));
  modal(`登記領回：${esc(it.name)}`, `
    <p class="muted small">請現場核對身分與物品特徵後再登記。每件物品只能有一筆成功領回紀錄。</p>
    <div class="form-grid">
      <label class="field">領回者姓名 *<input name="claimant_name" required maxlength="50"><small class="err" data-err="claimant_name"></small></label>
      <label class="field">電話 *<input name="claimant_phone_number" required><small class="err" data-err="claimant_phone_number"></small></label>
      <label class="field">學號（非學生可空）<input name="claimant_student_id" maxlength="9"><small class="err" data-err="claimant_student_id"></small></label>
      <label class="field">證件末四碼<input name="claimant_id_last4" maxlength="4" pattern="[0-9A-Za-z]{4}"><small class="err" data-err="claimant_id_last4"></small></label>
      <label class="field">領回時間 *<input type="datetime-local" name="reclaimed_time" value="${localDT(new Date())}" max="${localDT(new Date())}" required><small class="err" data-err="reclaimed_time"></small></label>
    </div>
    <fieldset class="claim-fields"><legend>會員認領碼（選填）</legend>
      <p class="muted small">領回者是會員並出示認領碼時填寫，這筆紀錄會出現在該會員的找回紀錄。</p>
      <div class="form-grid">
        <label class="field">會員編號<input name="claimant_user_id" placeholder="例如：USER1001" autocomplete="off"><small class="err" data-err="claimant_user_id"></small></label>
        <label class="field">認領碼<input name="claim_code" inputmode="numeric" maxlength="6" placeholder="6 位數字" autocomplete="off"><small class="err" data-err="claim_code"></small></label>
      </div>
    </fieldset>`, async (fd, f)=>{
    const phone = normPhone(fd.claimant_phone_number), err = {};
    if(!/^[0-9]+$/.test(phone)) err.claimant_phone_number = '電話號碼只能包含數字';
    const uid = fd.claimant_user_id.trim(), code = fd.claim_code.trim();
    if(uid && !code) err.claim_code = '請輸入認領碼';
    if(code && !uid) err.claimant_user_id = '請輸入會員編號';
    if(!showErrors(f, err)) return false;
    try {
      const r = await api(`/authority/items/${it.item_id}/reclaim`, {method:'POST', body:{claimant_name:fd.claimant_name.trim(), claimant_phone_number:phone,
        claimant_student_id:fd.claimant_student_id.trim(), claimant_id_last4:fd.claimant_id_last4.trim(), reclaimed_time:fd.reclaimed_time,
        claimant_user_id:uid, claim_code:code}});
      toast(r.reclaimed?.claimant_user_id ? `已登記領回，並連結到會員 ${r.reclaimed.claimant_user_id}` : '已登記領回');
    } catch(e) {
      /* 認領碼不符或過期：422 CLAIM_CODE_INVALID，整筆不寫入 */
      if(e.code==='CLAIM_CODE_INVALID'){ showErrors(f, {claim_code:e.message}); toast(e.message); return false; }
      throw e;
    }
  }, '確認領回');
}

/* 欄位標題篩選：點標題旁的漏斗開啟該欄的篩選（參數同 GET /api/items） */
const FUNNEL = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16l-6 7.5V19l-4-2v-4.5z"/></svg>';
const thFilter = (label, keys, q, body) => { const on = keys.some(k=>q[k] && !(k==='status' && q[k]==='all'));
  return `<th><details class="thf${on?' on':''}"><summary>${label}<span class="thf-ico" title="篩選">${FUNNEL}</span></summary>
    <div class="thf-pop">${body}<div class="thf-foot"><button type="button" class="btn sm" data-thf-clear="${keys.join(',')}">清除</button><button class="btn sm primary">套用</button></div></div></details></th>`; };
/* 拾獲物管理（GET /api/authority/items）：分頁；已領回的物品可查看領回紀錄 */
async function aItems(q){
  const {data:rows, meta, error} = await listOrError(()=>api('/authority/items', {query:itemQuery(q)}));
  PAGE.items = rows;
  const f = (lab, el) => `<label class="field">${lab}${el}</label>`;
  return `
  <div class="page-head"><div><h2>拾獲物管理</h2><p>本單位保管的物品${error ? '' : '，'+totalText(meta).replace('符合條件','')}</p></div><button class="btn primary" id="new-item">＋ 登記拾獲物</button></div>
  <div class="thf-bar"><div class="filter-chips">${activeChips(q, '#/a/items')}</div>${Object.keys(q).some(k=>k!=='page'&&q[k])?'<a class="btn sm" href="#/a/items">清除全部</a>':''}</div>
  ${error ? `<div class="empty">${esc(error)}</div>` : `<form id="thf-form" class="table-wrap"><table>
    <thead><tr><th>編號</th>
      ${thFilter('名稱', ['q'], q, f('關鍵字', `<input name="q" value="${esc(q.q||'')}" placeholder="名稱、描述、地點、類別">`))}
      ${thFilter('類別', ['type_id'], q, f('類別', `<select name="type_id">${typeOptions(q.type_id,'全部類別')}</select>`))}
      ${thFilter('顏色', ['color'], q, `<div class="field">顏色（可複選）${colorMulti(qList(q.color))}</div>`)}
      <th>描述</th>
      ${thFilter('拾獲地點', ['building_id','floor'], q, f('拾獲建築物', `<select name="building_id">${bldOptions(q.building_id,'全部建築物')}</select>`) + `<div style="margin-top:10px">${f('樓層', `<select name="floor">${opt('','全部樓層',q.floor)}${floorList().map(x=>opt(x,x,q.floor)).join('')}</select>`)}</div>`)}
      ${thFilter('登記時間', ['sort','found_from','found_to'], q, f('排序', `<select name="sort">${opt('','最新登記',q.sort)}${opt('found_time_desc','最新拾獲',q.sort)}</select>`) + `<div class="thf-stack">${f('拾獲日期（起）', `<input type="date" name="found_from" value="${esc(q.found_from||'')}">`)}${f('拾獲日期（迄）', `<input type="date" name="found_to" value="${esc(q.found_to||'')}">`)}</div>`)}
      ${thFilter('狀態', ['status'], q, f('狀態', `<select name="status">${opt('all','全部狀態',q.status||'all')}${Object.keys(STATUS).map(k=>opt(k,STATUS[k],q.status)).join('')}</select>`))}
      <th></th></tr></thead>
    <tbody>${rows.map(i=>`<tr>
      <td>${i.item_id}</td><td><a href="#/a/item/${i.item_id}">${esc(i.name)}</a></td><td>${esc(i.type.name)}</td>
      <td><div class="row small">${colorChips(i.colors)}</div></td>${descCell(i.description)}
      <td>${esc(i.found_building.name)} ${esc(i.found_floor||'')}</td><td>${fmt(i.record_time)}</td><td>${tag(i.current_status)}</td>
      <td>${RECLAIMABLE.includes(i.current_status)?`<button type="button" class="btn sm primary" data-reclaim="${i.item_id}">登記領回</button>`
        : i.current_status==='reclaimed'?`<button type="button" class="btn sm" data-reclaimed="${i.item_id}">領回紀錄</button>`:''}</td>
    </tr>`).join('') || '<tr><td colspan="9" class="muted">沒有資料</td></tr>'}</tbody>
  </table></form>${pager(meta, '#/a/items', q)}`}`;
}
/* 領回紀錄（AuthorityItemDetail.reclaimed） */
function reclaimedModal(it){
  const r = it.reclaimed;
  if(!r) return toast('找不到領回紀錄');
  $('#modal-root').innerHTML = `<div class="modal-bg"><div class="modal"><h3>領回紀錄：${esc(it.name)}</h3>${reclaimedKv(r)}
    <div class="actions"><button type="button" class="btn primary" data-x>關閉</button></div></div></div>`;
  const bg = $('#modal-root .modal-bg');
  bg.onclick = e => { if(e.target===bg || e.target.hasAttribute('data-x')) $('#modal-root').innerHTML=''; };
}
const reclaimedKv = r => `<dl class="kv"><dt>領回者</dt><dd>${esc(r.claimant_name)}</dd><dt>電話</dt><dd>${esc(r.claimant_phone_number)}</dd>
  <dt>學號</dt><dd>${esc(r.claimant_student_id||'—')}</dd><dt>證件末四碼</dt><dd>${esc(r.claimant_id_last4||'—')}</dd>
  <dt>連結會員</dt><dd>${esc(r.claimant_user_id||'—')}</dd><dt>領回時間</dt><dd>${fmt(r.reclaimed_time)}</dd></dl>`;
const itemDetail = id => api(`/authority/items/${encodeURIComponent(id)}`);
bind['a/items'] = () => {
  $('#new-item').onclick = () => itemModal();
  document.querySelectorAll('[data-reclaim]').forEach(b=>b.onclick=()=>reclaimModal(PAGE.items.find(i=>i.item_id===b.dataset.reclaim)));
  document.querySelectorAll('[data-reclaimed]').forEach(b=>b.onclick=()=>act(b, async ()=>reclaimedModal(await itemDetail(b.dataset.reclaimed))));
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

/* 物品管理詳情（GET /api/authority/items/{id} → AuthorityItemDetail）：物品資訊、狀態歷程、領回紀錄、上架紀錄 */
async function aItem(id){
  const it = await itemDetail(id);
  PAGE.item = it;
  const history = it.status_history;
  return `
  <div class="page-head"><div><h2>${ico(it.type)} ${esc(it.name)}</h2><p>物品編號 ${esc(it.item_id)}・${STATUS[it.current_status]}</p></div>
    <div class="row">${it.current_status==='claiming'?'<button class="btn" id="edit-item">修改資料</button>':''}${RECLAIMABLE.includes(it.current_status)?'<button class="btn primary" id="reclaim-item">登記領回</button>':''}</div></div>
  <div class="grid g2 detail-grid">
    <div class="card"><h3 class="card-h">物品資訊</h3>
      <dl class="kv">
        <dt>類別</dt><dd>${esc(it.type.name)}</dd>
        <dt>顏色</dt><dd>${it.colors.length?colorChips(it.colors):'—'}</dd>
        <dt>外觀描述</dt><dd>${esc(it.description||'—')}</dd>
        <dt>拾獲時間</dt><dd>${fmt(it.found_time)}</dd>
        <dt>登記時間</dt><dd>${fmt(it.record_time)}</dd>
        <dt>拾獲地點</dt><dd>${esc(it.found_building.name)} ${esc(it.found_floor||'')}<div class="muted small">${esc(it.location_description||'')}</div></dd>
        <dt>招領期限</dt><dd>${fmtD(it.claim_deadline)}</dd>
        <dt>最長保存至</dt><dd>${it.preserve_deadline?fmtD(it.preserve_deadline):'<span class="muted">—（此類別無販售規則）</span>'}</dd>
        <dt>目前狀態</dt><dd>${tag(it.current_status)}</dd>
      </dl>
    </div>
    <div class="card"><h3 class="card-h">狀態歷程</h3>
      <ol class="status-tl">${history.map((h,i)=>`<li class="${i===history.length-1?'now':''}"><span class="tl-dot" aria-hidden="true"></span>${tag(h.status)}<time>${fmt(h.last_update_time)}</time></li>`).join('')}</ol>
    </div>
    <div class="card"><h3 class="card-h">領回紀錄</h3>
      ${it.reclaimed ? reclaimedKv(it.reclaimed) : '<p class="muted">尚未領回。</p>'}
    </div>
    <div class="card"><h3 class="card-h">上架紀錄</h3>
      ${it.listings.length ? `<div class="table-wrap" style="border:none"><table>
        <thead><tr><th>場次</th><th>開放時間</th><th>刊登名稱</th><th>售價</th></tr></thead>
        <tbody>${it.listings.map(x=>`<tr><td><a href="#/a/session/${x.session_id}">${esc(sessDate(x))}</a><div class="muted small">${x.session_id}</div></td>
          <td>${fmt(x.start_time)}<div class="muted small">至 ${fmt(x.end_time)}</div></td><td>${esc(x.selling_name)}</td><td>NT$ ${x.price}</td></tr>`).join('')}</tbody></table></div>`
        : '<p class="muted">尚未上架過拍賣會。</p>'}
    </div>
  </div>`;
}
bind['a/item'] = () => {
  const it = PAGE.item;
  $('#edit-item') && ($('#edit-item').onclick = () => itemModal(it));
  $('#reclaim-item') && ($('#reclaim-item').onclick = () => reclaimModal(it));
};

/* 交易清單（GET /api/authority/sales?status=，分頁；分頁籤數字用 meta.status_counts）
   確認付款（confirm-payment）、登記取貨（pickup）；Authority 不能取消交易，未付款由排程逾期處理 */
async function aSales(q){
  const tab = q.tab || 'pending_payment';
  const {data:list, meta} = await api('/authority/sales', {query:{status:tab, page:q.page, page_size:PAGE_SIZE}});
  const counts = meta.status_counts || {};
  return `
  <div class="page-head"><div><h2>交易清單</h2><p>本單位所屬拍賣場次的預約與交易紀錄</p></div></div>
  <div class="tabs">${Object.entries(SALE_STATUS).map(([k,l])=>`<button class="${tab===k?'on':''}" data-tab="${k}">${l}<span class="count">${counts[k]||0}</span></button>`).join('')}</div>
  <div class="table-wrap"><table>
    <thead><tr><th>交易</th><th>商品</th><th>場次</th><th>購買者</th><th>價格</th><th>下單時間</th><th>付款期限</th><th>取貨</th><th></th></tr></thead>
    <tbody>${list.map(s=>{ const b = s.buyer;
      return `<tr><td>${s.sale_id}</td><td><a href="#/a/item/${s.item_id}">${esc(s.selling_name)}</a></td><td><a href="#/a/session/${s.session.session_id}">${esc(sessDate(s.session))}</a></td>
      <td>${esc(b.user_name)}<div class="muted small">${esc(b.phone_number||'')}</div></td><td>NT$ ${s.price}</td><td>${fmt(s.order_time)}</td>
      <td>${s.status==='pending_payment'?fmt(s.payment_deadline):'—'}</td><td>${fmt(s.pickup_time)}</td>
      <td class="row" style="flex-wrap:nowrap">${s.status==='pending_payment' ? (D(s.payment_deadline) > Date.now() ? `<button class="btn sm primary" data-pay="${s.sale_id}">確認付款</button>` : '<span class="muted small">已超過付款期限，待系統轉為逾期</span>') : ''}
        ${s.status==='completed'&&!s.pickup_time?`<button class="btn sm" data-pickup="${s.sale_id}">記錄取貨</button>`:''}</td></tr>`;}).join('') || '<tr><td colspan="9" class="muted">沒有資料</td></tr>'}</tbody>
  </table></div>${pager(meta, '#/a/sales', q)}`;
}
bind['a/sales'] = () => {
  document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>go('#/a/sales?tab='+b.dataset.tab));
  document.querySelectorAll('[data-pay]').forEach(b=>b.onclick=()=>modal('確認付款', '<p>確認已收到款項？交易將標記為「已完成」、物品更新為「已售出」。</p>', async ()=>{
    await api(`/authority/sales/${b.dataset.pay}/confirm-payment`, {method:'POST'}); toast('交易完成'); }));
  document.querySelectorAll('[data-pickup]').forEach(b=>b.onclick=()=>act(b, async ()=>{
    await api(`/authority/sales/${b.dataset.pickup}/pickup`, {method:'POST'}); toast('已記錄取貨時間'); render(); }));
};

/* 拍賣會：場次清單（GET /api/authority/sessions）＋逾期物品（GET /api/authority/overdue?list=sellable，含已安排場次的物品） */
/* 場次狀態標籤：進行中用實心綠色標籤（後台不加動畫） */
const phaseTag = ph => `<span class="tag ${ph==='ongoing'?'tag-live':ph==='ended'?'dim':''}">${PHASE[ph]}</span>`;
async function aSessions(q){
  const [{data:sessions}, all] = await Promise.all([
    api('/authority/sessions', {query:{page_size:100}}),
    fetchOverdueAll(),
  ]);
  /* 只列類別可上架（sell、pending）且未超過保存期限的物品；API 沒有依類別篩選的參數，因此取回全部後在前端分頁 */
  const sell = all.filter(i=>SELLABLE.includes(i.overdue_action) && !isExpired(i)), page = Math.max(1, Number(q.page)||1);
  const overdue = sell.slice((page-1)*PAGE_SIZE, page*PAGE_SIZE), meta = {page, page_size:PAGE_SIZE, total:sell.length};
  PAGE.sessions = sessions; PAGE.overdue = overdue;
  return `
  <div class="page-head"><div><h2>拍賣會清單</h2><p>只能管理本帳號建立的場次。場次開始後刊登資訊將鎖定。</p></div><button class="btn primary" id="new-session">＋ 建立場次</button></div>
  <div class="table-wrap"><table>
    <thead><tr><th>場次</th><th>開始</th><th>結束</th><th>狀態</th><th>商品數</th><th>已售出</th><th></th></tr></thead>
    <tbody>${sessions.map(s=>`<tr class="${s.phase==='ongoing'?'sess-row-live':''}"><td><b>${esc(sessDate(s))}</b><div class="muted small">${s.session_id}</div></td><td>${fmt(s.start_time)}</td><td>${fmt(s.end_time)}</td>
      <td>${phaseTag(s.phase)}</td><td>${s.item_count}</td><td>${s.sold_count}</td>
      <td><a class="btn sm" href="#/a/session/${s.session_id}">${s.phase==='upcoming'?'管理':'查看'}</a></td></tr>`).join('') || '<tr><td colspan="7" class="muted">尚未建立場次</td></tr>'}</tbody>
  </table></div>
  <h3 class="sec-title">販售物品（${meta.total}）</h3>
  <p class="muted small" style="margin:-4px 0 12px">已超過招領期限、類別可販售的物品；同一件物品可以同時安排在多個場次，超過最長保存期限仍未售出將轉為待丟棄。</p>
  <div class="od-grid">${overdue.map(i=>overdueCard(i)).join('') || '<div class="empty">目前沒有販售物品</div>'}</div>
  ${pager(meta, '#/a/sessions', q)}`;
}
bind['a/sessions'] = () => {
  $('#new-session').onclick = () => sessionModal();
  document.querySelectorAll('[data-list]').forEach(b=>b.onclick=()=>listModal(PAGE.overdue.find(i=>i.item_id===b.dataset.list)));
};
/* 建立（POST /api/authority/sessions）與修改（PUT .../{id}，僅開始前）共用：start_time、end_time（不含時區視為臺北時間） */
function sessionModal(s){
  if(s && s.phase!=='upcoming') return handleApiError(new ApiError(409, {message:'場次已開始，無法修改', code:'SESSION_LOCKED'}));
  const t0 = new Date(Date.now() + DAY); t0.setHours(12,0,0,0);
  modal(s ? '修改場次時間' : '建立販售場次', `
    <div class="form-grid">
      <label class="field">開始時間<input type="datetime-local" name="start_time" required value="${localDT(s ? s.start_time : t0)}"><small class="err" data-err="start_time"></small></label>
      <label class="field">結束時間<input type="datetime-local" name="end_time" required value="${localDT(s ? s.end_time : t0.getTime() + 7*DAY)}"><small class="err" data-err="end_time"></small></label>
    </div>`, async (fd, f)=>{
    const err = {};
    if(D(fd.start_time) <= new Date()) err.start_time = '開始時間必須晚於現在';
    if(D(fd.end_time) <= D(fd.start_time)) err.end_time = '結束時間必須晚於開始時間';
    if(!showErrors(f, err)) return false;
    const body = {start_time:fd.start_time, end_time:fd.end_time};
    if(s){ await api(`/authority/sessions/${s.session_id}`, {method:'PUT', body}); toast('已更新場次時間'); return; }
    const n = await api('/authority/sessions', {method:'POST', body});
    toast('已建立場次'); setTimeout(()=>go('#/a/session/'+n.session_id));
  }, s ? '儲存' : '建立');
}

/* 場次管理（GET /api/authority/sessions/{id}）＋可加入的逾期物品（GET /api/authority/overdue?list=sellable&session_id=） */
async function aSession(id){
  const s = await api(`/authority/sessions/${encodeURIComponent(id)}`), ph = s.phase, locked = ph!=='upcoming';
  const eligible = locked ? [] : (await api('/authority/overdue', {query:{list:'sellable', session_id:id, page_size:100}})).data;
  PAGE.session = s; PAGE.overdue = eligible;
  const listed = s.items;
  return `
  <div class="page-head"><div><h2 class="title-tag">${esc(sessLabel(s))}${phaseTag(ph)}</h2><p>${fmt(s.start_time)} – ${fmt(s.end_time)}</p></div>
    <div class="row">${locked?'':'<button class="btn" id="edit-session">修改時間</button><button class="btn danger" id="delete-session">刪除場次</button>'}</div></div>
  ${locked?`<div class="lock-note" role="note">
    <span class="lock-ico" aria-hidden="true"><svg viewBox="0 0 24 24"><rect x="5" y="10.5" width="14" height="10" rx="2.5"/><path d="M8.5 10.5V8a3.5 3.5 0 0 1 7 0v2.5"/><circle cx="12" cy="15.5" r="1.4"/></svg></span>
    <div><b>場次已${ph==='ongoing'?'開始':'結束'}</b><span>無法新增物品或修改刊登資訊。</span></div></div>`:''}
  <h3 style="margin-bottom:10px">已上架商品（${listed.length}）</h3>
  <div class="table-wrap" style="margin-bottom:24px"><table>
    <thead><tr><th>物品</th><th>展示名稱</th><th>照片</th><th>售價</th><th>此場次</th><th></th></tr></thead>
    <tbody>${listed.map(x=>`<tr data-row="${x.item_id}">
      <td><a href="#/a/item/${x.item_id}">${x.item_id}</a><div class="muted small">${esc(x.type.name)}</div></td>
      <td>${locked?esc(x.selling_name):`<input data-f="selling_name" maxlength="100" value="${esc(x.selling_name)}">`}</td>
      <td><div class="ph-cell">${x.photo_url?`<img class="ph-thumb" src="${esc(x.photo_url)}" alt="">`:'<span class="err-text small">尚未上傳（必填）</span>'}
        ${locked?'':`<label class="btn sm ph-up">${x.photo_url?'更換':'上傳'}<input type="file" accept="image/jpeg,image/png,image/webp" data-photo="${x.item_id}" hidden></label>`}</div></td>
      <td>${locked?'NT$ '+x.price:`<input type="number" min="0" step="1" data-f="price" value="${x.price}">`}</td>
      <td>${x.availability==='available' ? '<span class="tag">可預約</span>' : tag(x.availability==='sold'?'sold':'pending_payment')}</td>
      <td>${locked?'':`<button class="btn sm danger" data-unlist="${x.item_id}">下架</button>`}</td></tr>`).join('') || '<tr><td colspan="6" class="muted">尚無商品</td></tr>'}</tbody>
  </table></div>
  ${locked?'':`<h3 class="sec-title">可加入的逾期物品（${eligible.length}）</h3>
  <p class="muted small" style="margin:-4px 0 12px">同一件物品可以同時安排在多個場次；被預約後，其他場次會自動隱藏。保存期限早於此場次開始時間的物品不能加入。</p>
  <div class="od-grid">${eligible.map(i=>overdueCard(i)).join('') || '<div class="empty">目前沒有符合販售條件的物品</div>'}</div>`}`;
}
/* 照片檢查與縮圖：jpg／png／webp、5 MB 以內；縮到長邊 800px 的 JPEG 再上傳（後端依檔案內容判斷類型） */
function processPhoto(f){
  return new Promise((ok, fail)=>{
    if(!['image/jpeg','image/png','image/webp'].includes(f.type)) return fail(new Error('照片只接受 jpg、png、webp'));
    if(f.size > 5*1024*1024) return fail(new Error('照片大小上限為 5 MB'));
    const img = new Image(), url = URL.createObjectURL(f);
    img.onload = () => { const k = Math.min(1, 800/Math.max(img.width, img.height)), c = document.createElement('canvas');
      c.width = Math.round(img.width*k); c.height = Math.round(img.height*k);
      c.getContext('2d').drawImage(img, 0, 0, c.width, c.height); URL.revokeObjectURL(url);
      c.toBlob(b => b ? ok(b) : fail(new Error('無法處理這張照片')), 'image/jpeg', .82); };
    img.onerror = () => fail(new Error('無法讀取這張照片'));
    img.src = url;
  });
}
/* 上傳照片（PUT /api/authority/sessions/{id}/items/{item_id}/photo，multipart 欄位 photo）；後端上傳到 R2 並回傳 photo_url */
const uploadPhoto = (sid, iid, blob) => { const fd = new FormData(); fd.append('photo', blob, 'photo.jpg'); return api(`/authority/sessions/${sid}/items/${iid}/photo`, {method:'PUT', form:fd}); };
bind['a/session'] = () => {
  const ss = PAGE.session, id = ss.session_id;
  $('#edit-session') && ($('#edit-session').onclick = () => sessionModal(ss));
  /* 刪除場次（DELETE /api/authority/sessions/{id}，僅開始前）：已上架的物品依其他場次重新判斷狀態 */
  $('#delete-session') && ($('#delete-session').onclick = () => modal('刪除場次', `<p>確定要刪除「${esc(sessLabel(ss))}」嗎？已上架的 ${ss.items.length} 件物品若沒有其他場次，會回到「逾期待處理」。</p>`, async ()=>{
    await api(`/authority/sessions/${id}`, {method:'DELETE'});
    toast('已刪除場次'); setTimeout(()=>go('#/a/sessions'));
  }, '刪除'));
  /* 修改刊登名稱與價格（PUT .../items/{item_id}：selling_name、price 都要送） */
  document.querySelectorAll('[data-f]').forEach(inp=>inp.onchange=()=>{
    const row = inp.closest('[data-row]'), name = row.querySelector('[data-f="selling_name"]').value.trim(), price = row.querySelector('[data-f="price"]').value;
    if(!name || !/^\d+$/.test(price)) return toast(!name ? '請輸入展示名稱' : '售價須為 0 以上的整數');
    act(null, async ()=>{ await api(`/authority/sessions/${id}/items/${row.dataset.row}`, {method:'PUT', body:{selling_name:name, price:Number(price)}}); toast('已儲存'); });
  });
  document.querySelectorAll('[data-photo]').forEach(inp=>inp.onchange=()=>{
    const f = inp.files[0]; if(!f) return;
    act(inp.closest('label'), async ()=>{ let blob;
      try { blob = await processPhoto(f); } catch(e) { inp.value=''; return toast(e.message); }
      await uploadPhoto(id, inp.dataset.photo, blob); toast('照片已上傳'); render(); });
  });
  /* 下架（DELETE .../items/{item_id}） */
  document.querySelectorAll('[data-unlist]').forEach(b=>b.onclick=()=>act(b, async ()=>{
    await api(`/authority/sessions/${id}/items/${b.dataset.unlist}`, {method:'DELETE'}); toast('已下架'); render(); }));
  document.querySelectorAll('[data-list]').forEach(b=>b.onclick=()=>listModal(PAGE.overdue.find(i=>i.item_id===b.dataset.list), id));
};

/* 已超過保存期限、仍是 overdue_pending 的物品：排程 overdue_items（每日 00:00）會轉為 waiting_disposal，
   前端先把它們移到「待丟棄」頁，不再出現在販售物品與逾期待處理 */
/* 可上架的類別處理方式：sell 販售、pending 待定（由 Authority 逐件決定上架或不販售） */
const SELLABLE = ['sell', 'pending'];
const isExpired = i => i.current_status==='overdue_pending' && i.preserve_deadline && D(i.preserve_deadline) <= Date.now();
/* 取回所有逾期物品（GET /api/authority/overdue?list=sellable，每頁上限 100，最多 1000 筆） */
async function fetchOverdueAll(){
  const out = [];
  for(let page=1; page<=PAGE_CAP/100; page++){
    const {data, meta} = await api('/authority/overdue', {query:{list:'sellable', page, page_size:100}});
    out.push(...data);
    if(out.length >= Math.min(meta.total, PAGE_CAP) || !data.length) break;
  }
  return out;
}

/* 逾期物品卡片（拍賣會頁、場次管理頁共用）；i 為 OverdueItem（含 overdue_action、preserve_deadline、active_sessions） */
function overdueCard(i){
  const lim = i.preserve_deadline, left = lim ? Math.ceil((D(lim)-Date.now())/DAY) : null, ss = i.active_sessions||[], sellable = SELLABLE.includes(i.overdue_action);
  return `<div class="od-card">
    <div class="od-top"><span class="od-ico">${ico(i.type)}</span>
      <div class="od-name"><a href="#/a/item/${i.item_id}">${esc(i.name)}</a><span>${i.item_id}・${esc(i.type.name)}</span></div></div>
    <div class="od-meta">
      ${left===null ? '' : `<span class="${left<0?'over':left<=14?'soon':''}"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/></svg>${left<0?'已超過保存期限':`剩 ${left} 天`}</span>`}
      ${ss.length ? `<span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3.5 12.6V4.5a1 1 0 0 1 1-1h8.1a1 1 0 0 1 .7.3l7.3 7.3a1 1 0 0 1 0 1.4l-8.1 8.1a1 1 0 0 1-1.4 0l-7.3-7.3a1 1 0 0 1-.3-.7z"/><circle cx="8.2" cy="8.2" r="1.4"/></svg>已在 ${ss.length} 個場次</span>` : ''}
    </div>
    ${sellable ? `<button type="button" class="btn sm primary od-btn" data-list="${i.item_id}">加入場次</button>` : '<span class="od-no">此類別不可上架</span>'}
  </div>`;
}
/* 加入場次（POST /api/authority/sessions/{id}/items：item_id、selling_name、price），接著上傳照片（前端規定必傳）
   從場次頁加入時已知場次；從拍賣會頁加入時讓使用者選擇尚未開始、尚未上架此物品、且在保存期限前開始的場次 */
function listModal(it, sid){
  const inSess = (it.active_sessions||[]).map(s=>s.session_id);
  const choices = (PAGE.sessions||[]).filter(s=>s.phase==='upcoming' && !inSess.includes(s.session_id) && (!it.preserve_deadline || D(s.start_time) < D(it.preserve_deadline)))
    .sort((a,b)=>D(a.start_time)-D(b.start_time));
  if(!sid && !choices.length) return toast('沒有可加入的場次，請先建立在保存期限前開始的場次');
  let photo = null, busy = false;
  modal(`加入場次：${esc(it.name)}`, `
    ${sid ? '' : `<label class="field" style="margin-bottom:12px">場次 *<select name="session_id" required>${choices.map(s=>opt(s.session_id, `${sessDate(s)}（${fmt(s.start_time)} 開始）`)).join('')}</select></label>`}
    <div class="form-grid">
      <label class="field">展示名稱 *<input name="selling_name" value="${esc(it.name)}" maxlength="100" required><small class="err" data-err="selling_name"></small></label>
      <label class="field">售價（NT$）*<input type="number" min="0" step="1" name="price" required><small class="err" data-err="price"></small></label></div>
    <div class="field" style="margin-top:12px">商品照片 *
      <div class="photo-pick"><span class="photo-prev" id="photo-prev">${ico(it.type)}</span>
        <div><label class="btn sm">選擇照片<input type="file" accept="image/jpeg,image/png,image/webp" id="photo-file" hidden></label>
        <p class="muted small" style="margin:6px 0 0">必傳；jpg、png、webp，5 MB 以內。</p><small class="err" data-err="photo"></small></div></div></div>`, async (fd, f)=>{
    if(busy){ toast('照片處理中，請稍候'); return false; }
    if(!showErrors(f, photo ? {} : {photo:'請上傳商品照片'})) return false;
    const target = sid || fd.session_id;
    await api(`/authority/sessions/${target}/items`, {method:'POST', body:{item_id:it.item_id, selling_name:fd.selling_name.trim(), price:Number(fd.price)}});
    /* 上架成功後上傳照片；照片失敗時商品仍在場次中，可到場次頁重新上傳 */
    try { await uploadPhoto(target, it.item_id, photo); toast('已加入場次'); }
    catch(e) { toast(`已加入場次，但照片上傳失敗：${e.message}。請到場次頁重新上傳`); }
  }, '加入');
  $('#photo-file').onchange = e => { const file = e.target.files[0]; if(!file) return; busy = true;
    processPhoto(file).then(b=>{ photo = b; $('#photo-prev').innerHTML = `<img src="${URL.createObjectURL(b)}" alt="">`; }).catch(err=>{ e.target.value=''; toast(err.message); }).finally(()=>busy=false); };
}

/* 逾期待處理（GET /api/authority/overdue?list=overdue_pending → OverdueItem）：尚未安排販售、也未決定處置的物品
   - 加入場次：sell、pending 都可以，沿用拍賣會頁的 listModal（需要尚未開始的場次 PAGE.sessions）
   - 不販售：只限 pending，POST /api/authority/items/{id}/send-to-disposal → waiting_disposal
   已超過保存期限的物品不能再加入場次，等排程（每日 00:00）轉入待丟棄 */
async function aPending(q){
  const [{data:list, meta}, {data:sessions}] = await Promise.all([
    api('/authority/overdue', {query:{list:'overdue_pending', page:q.page, page_size:PAGE_SIZE}}),
    api('/authority/sessions', {query:{phase:'upcoming', page_size:100}}),
  ]);
  PAGE.pending = list; PAGE.sessions = sessions; PAGE.overdue = list;
  const leftCell = i => { if(!i.preserve_deadline) return '<span class="muted">—</span>';
    const left = Math.ceil((D(i.preserve_deadline)-Date.now())/DAY);
    if(left <= 0) return '<b style="color:var(--danger)">已到期</b>';
    return left<=14 ? `<b style="color:${left<=3?'var(--danger)':'#A8670C'}">${left} 天</b>` : `${left} 天`; };
  const acts = i => isExpired(i) ? '<span class="muted small">今晚 00:00 轉入待丟棄</span>' : `<div class="pend-acts">
      ${SELLABLE.includes(i.overdue_action) ? `<button type="button" class="btn sm primary" data-list="${i.item_id}">加入場次</button>` : ''}
      ${i.overdue_action==='pending' ? `<button type="button" class="btn sm" data-decline="${i.item_id}">不販售</button>` : ''}</div>`;
  return `
  <div class="page-head"><div><h2>逾期待處理物品</h2><p>已超過招領期限、尚未安排販售的物品。類別處理方式為「待定」的物品（例如「其他」類）請逐件決定：加入場次販售，或選擇不販售轉入「待丟棄」。超過保存期限仍未處理的物品，系統會在當天 00:00 轉入「待丟棄」。</p></div>
    <div class="row"><a class="btn" href="#/a/sessions">前往拍賣會</a></div></div>
  <div class="table-wrap"><table>
    <thead><tr><th>編號</th><th>名稱</th><th>類別</th><th>處理方式</th><th>逾期日</th><th>保存期限</th><th>剩餘</th><th></th></tr></thead>
    <tbody>${list.map(i=>`<tr><td>${i.item_id}</td><td><a href="#/a/item/${i.item_id}">${esc(i.name)}</a></td><td>${esc(i.type.name)}</td>
      <td>${i.overdue_action==='pending' ? '<span class="tag tag-soon">待定</span>' : esc(OVERDUE[i.overdue_action]||i.overdue_action)}</td>
      <td>${fmtD(i.claim_deadline)}</td><td>${i.preserve_deadline ? fmtD(i.preserve_deadline) : '—'}</td><td>${leftCell(i)}</td>
      <td>${acts(i)}</td></tr>`).join('') || '<tr><td colspan="8" class="muted">沒有逾期待處理物品</td></tr>'}</tbody>
  </table></div>${pager(meta, '#/a/pending', q)}`;
}
bind['a/pending'] = () => {
  document.querySelectorAll('[data-list]').forEach(b=>b.onclick=()=>listModal(PAGE.pending.find(i=>i.item_id===b.dataset.list)));
  document.querySelectorAll('[data-decline]').forEach(b=>b.onclick=()=>{ const it = PAGE.pending.find(i=>i.item_id===b.dataset.decline);
    modal('不販售', `<p>確定「${esc(it.name)}」不販售？物品將轉入「待丟棄」，實際丟棄後請到待丟棄頁確認。</p>`, async ()=>{
      await api(`/authority/items/${it.item_id}/send-to-disposal`, {method:'POST'}); toast('已轉入待丟棄'); }, '不販售'); });
};

/* 待丟棄（GET /api/authority/overdue?list=disposal → DisposalItem，依 waiting_since 由早到晚）；確認已丟棄：POST /api/authority/items/{id}/dispose */
/* 實際的處置方式：sell、pending 沒賣出（或決定不販售）一律丟棄，其他依類別規定 */
const DISPOSAL = {discard:'丟棄', donate:'捐贈', return_to_bank:'交還銀行', send_to_police:'送交警局'};
const disposalOf = a => DISPOSAL[a] || '丟棄';
async function aDiscard(q){
  const page = Math.max(1, Number(q.page)||1);
  const [{data:list, meta}, expired] = await Promise.all([
    api('/authority/overdue', {query:{list:'disposal', page:q.page, page_size:PAGE_SIZE}}),
    page===1 ? fetchOverdueAll().then(a=>a.filter(isExpired)) : [],
  ]);
  PAGE.discard = list;
  /* 已超過保存期限、系統尚未轉為待丟棄的物品排在最前面；後端只接受 waiting_disposal 登記處置，所以先不提供按鈕 */
  const expRows = expired.map(i=>`<tr class="row-exp"><td>${i.item_id}</td><td><a href="#/a/item/${i.item_id}">${esc(i.name)}</a></td><td>${esc(i.type.name)}</td>
      <td>丟棄</td><td>${fmtD(i.record_time)}</td><td>${fmtD(i.preserve_deadline)}<div class="muted small">保存期限</div></td>
      <td><span class="muted small">每日 00:00 系統轉入後<br>即可確認處置</span></td></tr>`).join('');
  return `
  <div class="page-head"><div><h2>待丟棄物品清單</h2><p>依逾期處理方式實際丟棄、捐贈、交還銀行或送交警局後，請按對應的確認按鈕，讓系統紀錄與現場一致。</p></div></div>
  <div class="table-wrap"><table>
    <thead><tr><th>編號</th><th>名稱</th><th>類別</th><th>逾期處理</th><th>登記時間</th><th>進入待丟棄</th><th></th></tr></thead>
    <tbody>${expRows}${list.map(i=>`<tr><td>${i.item_id}</td><td><a href="#/a/item/${i.item_id}">${esc(i.name)}</a></td><td>${esc(i.type.name)}</td>
      <td>${disposalOf(i.overdue_action)}</td><td>${fmtD(i.record_time)}</td><td>${fmt(i.waiting_since)}</td>
      <td><button class="btn sm primary" data-discard="${i.item_id}">確認已${disposalOf(i.overdue_action)}</button></td></tr>`).join('') || (expRows ? '' : '<tr><td colspan="7" class="muted">沒有待丟棄物品</td></tr>')}</tbody>
  </table></div>${pager(meta, '#/a/discard', q)}`;
}
bind['a/discard'] = () => document.querySelectorAll('[data-discard]').forEach(b=>b.onclick=()=>{ const it = PAGE.discard.find(i=>i.item_id===b.dataset.discard);
  const act = disposalOf(it.overdue_action);
  modal(`確認已${act}`, `<p>確認「${esc(it.name)}」已實際${act}？此操作為最終處理。</p>`, async ()=>{
    await api(`/authority/items/${it.item_id}/dispose`, {method:'POST'}); toast(`已登記為「已${act}」`); }, `確認已${act}`); });
