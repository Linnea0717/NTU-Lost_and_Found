/* =====================================================================
   Member
   ===================================================================== */
/* Profile：基本資料、認領碼、統計、找回紀錄
   - 追蹤中：GET /api/me/tracks?status=active 的 meta.total
   - 待付款預約：GET /api/me/sales 的 meta.status_counts
   - 找回紀錄：GET /api/me/reclaimed（以認領碼連結到帳號的領回紀錄，分頁） */
async function mProfile(q){
  const [me, tracks, sales, rec] = await Promise.all([
    api('/me'), api('/me/tracks', {query:{status:'active', page_size:1}}), api('/me/sales', {query:{page_size:1}}),
    listOrError(()=>api('/me/reclaimed', {query:{page:q.page, page_size:PAGE_SIZE}})),
  ]);
  state.user = me;
  return `
  <div class="page-head"><div><h2>Profile</h2></div></div>
  ${profileCard(me)}
  <div class="card claim-card">
    <div class="claim-text"><h3>臨櫃認領碼</h3>
      <p class="muted small">到保管單位領回物品時，出示會員編號與認領碼，這筆領回就會記在你的「找回紀錄」，符合的失物追蹤也會自動改為「已找到」。認領碼約 10～20 分鐘內有效。</p></div>
    <div class="claim-out" id="claim-out"><button class="btn primary" data-claim-code>產生認領碼</button></div>
  </div>
  <div class="grid stat-row" style="margin-top:16px">
    <a class="stat" href="#/m/tracks" style="text-decoration:none"><div class="l">追蹤中</div><div class="n">${tracks.meta.total}</div></a>
    <a class="stat" href="#/m/orders" style="text-decoration:none"><div class="l">待付款預約</div><div class="n">${sales.meta.status_counts?.pending_payment||0}</div></a>
    <div class="stat"><div class="l">曾領回物品</div><div class="n">${rec.meta.total}</div></div>
  </div>
  <h3 class="sec-title">找回紀錄</h3>
  ${rec.error ? `<div class="empty">${esc(rec.error)}</div>` : rec.data.length ? `<div class="table-wrap"><table class="item-table">
    <thead><tr><th>物品</th><th>拾獲地點</th><th>保管單位</th><th>領回時間</th></tr></thead>
    <tbody>${rec.data.map(r=>{ const it = r.item; return `<tr data-href="#/item/${it.item_id}">
      <td><a href="#/item/${it.item_id}"><b>${ico(it.type)} ${esc(it.name)}</b></a></td>
      <td>${esc(it.found_building.name)} ${esc(it.found_floor||'')}</td>
      <td>${authLink(it.authority)}</td><td>${fmt(r.reclaimed_time)}</td></tr>`; }).join('')}</tbody></table></div>${pager(rec.meta, '#/m/profile', q)}`
  : `<div class="empty">沒有找回紀錄</div>`}`;
}
/* 認領碼（POST /api/me/claim-code → user_id、claim_code、expires_at）；同一個 10 分鐘區間內重複產生會得到相同的碼 */
async function showClaimCode(btn){
  const c = await api('/me/claim-code', {method:'POST'});
  $('#claim-out').innerHTML = `<dl class="claim-code"><dt>會員編號</dt><dd>${esc(c.user_id)}</dd><dt>認領碼</dt><dd class="claim-num">${esc(c.claim_code)}</dd></dl>
    <p class="muted small claim-exp">有效至 ${fmt(c.expires_at)}</p>`;
}
bind['m/profile'] = () => {
  bindRowLinks();
  bindProfile();
  $('[data-claim-code]').onclick = e => act(e.currentTarget, ()=>showClaimCode());
};

/* 失物追蹤說明（依 LostAndFound_report 1.1.3）：卡片，每張用列點 */
const TRACK_TIPS = [
  ['設定條件', ['可指定物品類別、拾獲建築物、顏色與關鍵字']],
  ['比對與通知', ['系統每天 18:00 比對當天新登記的拾獲物', '符合的物品整合成一封信，寄到你帳號的電子郵件']],
  ['追蹤期間', ['從建立日的隔天起算，期間內可隨時暫停或恢復']],
]
function trackSteps(){
  return `<section class="track-guide" aria-label="失物追蹤說明">
    <ol class="tg-cards">${TRACK_TIPS.map(([t, pts], i)=>`<li class="tg-card">
      <h4><span class="tg-num">${i+1}</span>${t}</h4>
      <ul>${pts.map(x=>`<li>${x}</li>`).join('')}</ul></li>`).join('')}</ol>
  </section>`;
}
/* 追蹤列表（GET /api/me/tracks，分頁）：通知紀錄用 recent_notifications（最近 5 筆），超過時可查看全部 */
async function mTracks(q){
  const {data:tracks, meta} = await api('/me/tracks', {query:{page:q.page, page_size:PAGE_SIZE}});
  PAGE.tracks = tracks;
  const any = '<span class="tk-any">不限</span>';
  return `
  <div class="page-head"><div><h2>失物追蹤</h2><p>在<a href="#/items">拾獲物清單</a>上沒有看到你的東西？可能還沒有人撿到或登記。建立追蹤後，之後有符合條件的拾獲物登記時，系統會寄信通知你。</p></div>
    <div class="row"><button class="btn primary" id="new-track">＋ 建立追蹤</button></div></div>
  ${trackSteps()}
  ${tracks.length ? `<div class="table-wrap"><table class="item-table track-table">
    <thead><tr><th>追蹤</th><th>類別</th><th>建築物</th><th>關鍵字</th><th>顏色</th><th>期間</th><th>通知紀錄</th><th>狀態</th><th></th></tr></thead>
    <tbody>${tracks.map(t=>{ const ns = t.recent_notifications;
      return `<tr>
      <td><span class="tk-id">${esc(t.track_id)}</span></td>
      <td>${t.types.length?`<div class="row small">${t.types.map(x=>`<span class="chip">${esc(x.name)}</span>`).join('')}</div>`:any}</td>
      <td>${t.buildings.length?`<div class="row small">${t.buildings.map(b=>`<span class="chip tk-bld">${esc(b.name)}</span>`).join('')}</div>`:any}</td>
      <td>${t.keywords.length?`<div class="row small">${t.keywords.map(k=>`<span class="chip tk-kw">#${esc(k)}</span>`).join('')}</div>`:any}</td>
      <td>${t.colors.length?`<div class="row small">${colorChips(t.colors)}</div>`:any}</td>
      <td>${fmtD(t.created_at)}<div class="muted small">至 ${fmtD(t.expires_at)}</div></td>
      <td>${ns.length?ns.map(n=>`<div><a href="#/item/${n.item.item_id}">${esc(n.item.name)}</a><div class="muted small">${fmt(n.notify_date)}</div></div>`).join('')
        + (t.notified_count > ns.length ? `<button type="button" class="link-btn small" data-notes="${t.track_id}">查看全部 ${t.notified_count} 筆</button>` : '') : '<span class="tk-any">尚無</span>'}</td>
      <td>${tag(t.status)}</td>
      <td><div class="row" style="flex-wrap:nowrap">${['active','paused'].includes(t.status)?`<button class="btn sm" data-edit="${t.track_id}">編輯</button><button class="btn sm" data-toggle="${t.track_id}">${t.status==='active'?'暫停':'恢復'}</button>`:''}<button class="btn sm danger" data-del="${t.track_id}">刪除</button></div></td>
    </tr>`;}).join('')}</tbody></table></div>${pager(meta, '#/m/tracks', q)}` : `<div class="empty">還沒有追蹤條件，按右上角「建立追蹤」開始。</div>`}`;
}
/* 修改時的追蹤天數：建立日（臺北時間）隔天起算，到期日 00:00（API 第 5 節） */
const trackDays = t => { const c = new Date(t.created_at); c.setHours(0,0,0,0); return Math.round((D(t.expires_at) - c)/DAY) - 1; };
/* 建立（POST /api/me/tracks）與修改（PUT /api/me/tracks/{id}）共用表單；修改後 expires_at 仍以原 created_at 計算 */
function trackModal(t){
  if(t && !['active','paused'].includes(t.status)) return handleApiError(new ApiError(409, {message:'已到期或已找到的追蹤不可修改', code:'TRACK_EXPIRED'}));
  const selT = (t?.types||[]).map(x=>x.type_id), selB = (t?.buildings||[]).map(x=>x.building_id);
  const ck = (name, v, label, sel) => `<label><input type="checkbox" name="${name}" value="${esc(v)}"${sel.includes(v)?' checked':''}>${esc(label)}</label>`;
  modal(t ? `修改追蹤條件：${esc(t.track_id)}` : '建立失物追蹤', `
    <div class="form-grid">
      <label class="field">追蹤天數（建立日隔天起算）<input type="number" name="duration_days" min="1" max="180" value="${t ? trackDays(t) : 30}" required><small class="err" data-err="duration_days"></small></label>
    </div>
    ${t ? '<p class="muted small" style="margin:8px 0 0">已通知過的物品會保留在通知紀錄中；新條件只用於之後新登記的物品。</p>' : ''}
    <div class="field" style="margin-top:12px">物品類別（可複選，不選代表不限）<div class="checks">${REF.types.map(x=>ck('t', x.type_id, x.name, selT)).join('')}</div><small class="err" data-err="type_ids"></small></div>
    <label class="field" style="margin-top:12px">關鍵字（以逗號分隔）<input name="kw" value="${esc((t?.keywords||[]).join(', '))}" placeholder="例如：摺疊, 小熊吊飾"><small class="err" data-err="keywords"></small></label>
    <div class="field" style="margin-top:12px">拾獲建築物（可複選，不選代表不限）<div class="checks">${REF.buildings.map(x=>ck('b', x.building_id, x.name, selB)).join('')}</div><small class="err" data-err="building_ids"></small></div>
    <div class="field" style="margin-top:12px">顏色（可複選，不選代表不限）${colorChecks('c', t?.colors||[])}<small class="err" data-err="colors"></small></div>`,
  async fd=>{
    const body = {type_ids:fd._all.getAll('t'), building_ids:fd._all.getAll('b'), keywords:fd.kw.split(/[,，]/).map(x=>x.trim()).filter(Boolean), colors:fd._all.getAll('c'), duration_days:Number(fd.duration_days)};
    if(t){ await api(`/me/tracks/${t.track_id}`, {method:'PUT', body}); toast('已更新追蹤條件'); }
    else { await api('/me/tracks', {method:'POST', body}); toast('已建立追蹤'); }
  }, t ? '儲存' : '建立');
}
/* 完整通知紀錄（GET /api/me/tracks/{id}/notifications，依 notify_date 新到舊） */
async function notesModal(id){
  const {data, meta} = await api(`/me/tracks/${id}/notifications`, {query:{page_size:100}});
  $('#modal-root').innerHTML = `<div class="modal-bg"><div class="modal"><h3>通知紀錄：${esc(id)}</h3>
    <p class="muted small">共 ${meta.total} 筆${meta.total>data.length?`，顯示最近 ${data.length} 筆`:''}</p>
    <div class="table-wrap" style="max-height:50vh;overflow:auto"><table><thead><tr><th>物品</th><th>拾獲地點</th><th>通知時間</th></tr></thead>
    <tbody>${data.map(n=>`<tr><td><a href="#/item/${n.item.item_id}" data-x>${ico(n.item.type)} ${esc(n.item.name)}</a></td><td>${esc(n.item.found_building.name)}</td><td>${fmt(n.notify_date)}</td></tr>`).join('')}</tbody></table></div>
    <div class="actions"><button type="button" class="btn primary" data-x>關閉</button></div></div></div>`;
  const bg = $('#modal-root .modal-bg');
  bg.onclick = e => { if(e.target===bg || e.target.closest('[data-x]')) $('#modal-root').innerHTML=''; };
}
bind['m/tracks'] = () => {
  const T = id => PAGE.tracks.find(x=>x.track_id===id);
  $('#new-track').onclick = () => trackModal();
  document.querySelectorAll('[data-edit]').forEach(b=>b.onclick=()=>trackModal(T(b.dataset.edit)));
  document.querySelectorAll('[data-notes]').forEach(b=>b.onclick=()=>act(b, ()=>notesModal(b.dataset.notes)));
  /* 暫停或恢復（PUT /api/me/tracks/{id}/status） */
  document.querySelectorAll('[data-toggle]').forEach(b=>b.onclick=()=>act(b, async ()=>{ const t = T(b.dataset.toggle);
    await api(`/me/tracks/${t.track_id}/status`, {method:'PUT', body:{status: t.status==='active'?'paused':'active'}}); render(); }));
  /* 刪除（DELETE /api/me/tracks/{id}）：通知紀錄一併刪除 */
  document.querySelectorAll('[data-del]').forEach(b=>b.onclick=()=>modal('刪除追蹤', `<p>確定要刪除 ${esc(b.dataset.del)} 嗎？相關通知紀錄也會一併刪除。</p>`, async ()=>{
    await api(`/me/tracks/${b.dataset.del}`, {method:'DELETE'}); toast('已刪除');
  }, '刪除'));
};

/* 我的預約與交易（GET /api/me/sales?status=，分頁；分頁籤數字用 meta.status_counts） */
async function mOrders(q){
  const tab = q.tab || 'pending_payment';
  const {data:list, meta} = await api('/me/sales', {query:{status:tab, page:q.page, page_size:PAGE_SIZE}});
  const counts = meta.status_counts || {};
  return `
  <div class="page-head"><div><h2>我的預約與交易</h2><p>預約成立後 7 天內需至保管單位完成付款與取貨。</p></div></div>
  <div class="tabs">${Object.entries(SALE_STATUS).map(([k,l])=>`<button class="${tab===k?'on':''}" data-tab="${k}">${l}<span class="count">${counts[k]||0}</span></button>`).join('')}</div>
  ${list.length ? `<div class="grid">${list.map(s=>{
    const left = (D(s.payment_deadline)-Date.now())/DAY;
    return `<div class="card row" style="border-left:5px solid var(--accent);gap:18px">
      <div class="photo ord-photo" style="width:96px;font-size:34px">${salePhoto(s, s.type)}</div>
      <div style="flex:1;min-width:200px">
        <div class="row"><b class="ord-name">${esc(s.selling_name)}</b>${tag(s.status)}</div>
        <dl class="ord-kv">
          <dt>販售場次</dt><dd><a href="#/session/${s.session.session_id}">${esc(sessLabel(s.session, s.authority))}</a></dd>
          <dt>付款取貨</dt><dd>${authLink(s.authority)}</dd>
          <dt>下單時間</dt><dd>${fmt(s.order_time)}</dd>
          ${s.status==='pending_payment'?`<dt>付款期限</dt><dd><b>${fmt(s.payment_deadline)}</b>${left>0?`<span class="ord-left">剩 ${Math.ceil(left)} 天</span>`:''}</dd>`:''}
          ${s.pickup_time?`<dt>取貨時間</dt><dd>${fmt(s.pickup_time)}</dd>`:''}
        </dl>
      </div>
      <span class="price">NT$ ${s.price}</span>
      ${s.status==='pending_payment' ? (left > 0 ? `<button class="btn danger" data-cancel="${s.sale_id}">取消預約</button>` : '<span class="muted small">已超過付款期限</span>') : ''}
    </div>`;}).join('')}</div>${pager(meta, '#/m/orders', q)}` : `<div class="empty">沒有「${SALE_STATUS[tab]}」的交易。</div>`}`;
}
bind['m/orders'] = () => {
  document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>go('#/m/orders?tab='+b.dataset.tab));
  /* 取消預約（POST /api/me/sales/{id}/cancel，僅 pending_payment） */
  document.querySelectorAll('[data-cancel]').forEach(b=>b.onclick=()=>modal('取消預約', '<p>確定要取消這筆預約嗎？取消後物品會重新開放其他人預約。</p>', async ()=>{
    await api(`/me/sales/${b.dataset.cancel}/cancel`, {method:'POST'}); toast('已取消預約');
  }, '取消預約'));
};
