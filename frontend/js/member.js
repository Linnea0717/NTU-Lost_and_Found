/* =====================================================================
   Member
   ===================================================================== */
function mProfile(){
  const u = usr(meId());
  const tracks = DB.tracks.filter(t=>t.user_id===u.user_id);
  const sales = DB.sales.filter(s=>s.buyer_user_id===u.user_id);
  const reclaimedCnt = DB.reclaimed.filter(r=>r.claimant_phone_number===u.phone_number).length;
  return `
  <div class="page-head"><div><h2>Profile</h2></div></div>
  <div class="card row" style="gap:28px;align-items:center;padding:26px">
    <div class="avatar">${esc(u.user_name[0])}</div>
    <div style="flex:1;min-width:240px">
      <h2>${esc(u.user_name)}</h2>
      <p class="muted" style="margin:4px 0 14px">${esc(u.user_id)}・一般使用者（Member）</p>
      <dl class="kv"><dt>電子郵件</dt><dd>${esc(u.email)}</dd><dt>電話號碼</dt><dd>${esc(u.phone_number)}</dd></dl>
    </div>
    <button class="btn" id="edit-profile">編輯資料</button>
  </div>
  <div class="grid g4" style="margin-top:16px">
    <a class="stat" href="#/m/tracks" style="text-decoration:none"><div class="l">有效追蹤</div><div class="n">${tracks.filter(t=>t.status==='active').length}</div></a>
    <a class="stat" href="#/m/tracks" style="text-decoration:none"><div class="l">收到的通知</div><div class="n">${DB.notifications.filter(n=>tracks.some(t=>t.track_id===n.track_id)).length}</div></a>
    <a class="stat" href="#/m/orders" style="text-decoration:none"><div class="l">待付款預約</div><div class="n">${sales.filter(s=>s.status==='pending_payment').length}</div></a>
    <div class="stat"><div class="l">曾領回物品</div><div class="n">${reclaimedCnt}</div></div>
  </div>`;
}
bind['m/profile'] = () => {
  $('#edit-profile').onclick = () => { const u = usr(meId());
    modal('編輯個人資料', `<div class="form-grid">
      <label class="field">使用者名稱<input name="user_name" value="${esc(u.user_name)}" required maxlength="20"></label>
      <label class="field">電話號碼<input name="phone_number" value="${esc(u.phone_number)}" required></label>
      <label class="field">電子郵件<input type="email" name="email" value="${esc(u.email)}" required></label></div>`, fd=>{
      if(DB.users.some(x=>x!==u && (x.email===fd.email || x.phone_number===fd.phone_number))){ toast('電話或 Email 已被使用（UNIQUE）'); return false; }
      Object.assign(u,{user_name:fd.user_name, phone_number:fd.phone_number, email:fd.email}); toast('已更新');
    }, '儲存');
  };
};

function trackMatches(t, it){
  if(t.type_id && it.type_id!==t.type_id) return false;
  if(t.buildings.length && !t.buildings.includes(it.found_building_id)) return false;
  if(t.keywords.length && !t.keywords.some(k=>(it.name+it.description).toLowerCase().includes(k.toLowerCase()))) return false;
  if(t.colors.length && !t.colors.some(c=>it.colors.includes(c))) return false;
  return true;
}
function mTracks(){
  const tracks = DB.tracks.filter(t=>t.user_id===meId()).sort((a,b)=>D(b.created_at)-D(a.created_at));
  return `
  <div class="page-head"><div><h2>失物追蹤</h2><p>設定條件後，系統每天 18:00 比對新登記的物品，符合時寄信通知你。</p></div>
    <div class="row"><button class="btn" id="run-match">模擬 18:00 比對</button><button class="btn primary" id="new-track">＋ 建立追蹤</button></div></div>
  ${tracks.length ? `<div class="grid g2">${tracks.map(t=>{
    const ns = DB.notifications.filter(n=>n.track_id===t.track_id).sort((a,b)=>D(b.notify_date)-D(a.notify_date));
    return `<div class="card" style="border-left:5px solid var(--accent)">
      <div class="row"><b>${esc(t.track_id)}</b>${tag(t.status)}<span class="spacer"></span>
        ${t.status!=='expired'?`<button class="btn sm" data-toggle="${t.track_id}">${t.status==='active'?'暫停':'恢復'}</button>`:''}
        <button class="btn sm danger" data-del="${t.track_id}">刪除</button></div>
      <dl class="kv" style="margin-top:12px">
        <dt>類別</dt><dd>${t.type_id?esc(typ(t.type_id).name):'<span class="muted">不限</span>'}</dd>
        <dt>建築物</dt><dd>${t.buildings.length?t.buildings.map(b=>`<span class="chip">${esc(bld(b).name)}</span>`).join(' '):'<span class="muted">不限</span>'}</dd>
        <dt>關鍵字</dt><dd>${t.keywords.length?t.keywords.map(k=>`<span class="chip">${esc(k)}</span>`).join(' '):'<span class="muted">不限</span>'}</dd>
        <dt>顏色</dt><dd>${t.colors.length?colorChips(t.colors):'<span class="muted">不限</span>'}</dd>
        <dt>期間</dt><dd>${fmtD(t.created_at)} – ${fmtD(t.expires_at)}</dd>
      </dl>
      <div style="margin-top:12px;border-top:1px solid var(--line);padding-top:10px">
        <div class="small muted" style="margin-bottom:6px">通知紀錄（${ns.length}）</div>
        ${ns.length?ns.map(n=>`<div class="row small"><span>${fmt(n.notify_date)}</span><a href="#/item/${n.item_id}">${esc(item(n.item_id).name)}</a></div>`).join(''):'<span class="small muted">尚無符合的物品</span>'}
      </div>
    </div>`;}).join('')}</div>` : `<div class="empty">還沒有追蹤條件，按右上角「建立追蹤」開始。</div>`}`;
}
bind['m/tracks'] = () => {
  $('#new-track').onclick = () => {
    const colorList = Object.keys(COLORS);
    modal('建立失物追蹤', `
      <div class="form-grid">
        <label class="field">物品類別<select name="type_id">${typeOptions('','不限類別')}</select></label>
        <label class="field">追蹤天數（隔天起算）<input type="number" name="days" min="1" max="180" value="30" required></label>
      </div>
      <label class="field" style="margin-top:12px">關鍵字（以逗號分隔）<input name="kw" placeholder="例如：摺疊, 小熊吊飾"></label>
      <div class="field" style="margin-top:12px">拾獲建築物（可複選，不選代表不限）<div class="checks">${DB.buildings.map(b=>`<label><input type="checkbox" name="b" value="${b.building_id}">${esc(b.name)}</label>`).join('')}</div></div>
      <div class="field" style="margin-top:12px">顏色（可複選，不選代表不限）<div class="checks">${colorList.map(c=>`<label><input type="checkbox" name="c" value="${c}"><span class="swatch" style="background:${COLORS[c]}"></span>${c}</label>`).join('')}</div></div>`,
    fd=>{
      const created = tick();
      const exp = new Date(created); exp.setHours(0,0,0,0); exp.setDate(exp.getDate()+1+Number(fd.days));
      DB.tracks.push({track_id:nextId(DB.tracks,'track_id','TR'), user_id:meId(), type_id:fd.type_id||null, created_at:created.toISOString(), expires_at:exp.toISOString(), status:'active',
        buildings:fd._all.getAll('b'), keywords:fd.kw.split(/[,，]/).map(s=>s.trim()).filter(Boolean), colors:fd._all.getAll('c')});
      toast('已建立追蹤');
    }, '建立');
  };
  $('#run-match').onclick = () => {
    let mails = 0, n = 0;
    DB.tracks.filter(t=>t.user_id===meId() && t.status==='active').forEach(t=>{
      const hits = DB.items.filter(it=>it.current_status==='claiming' && D(it.record_time) >= D(t.created_at) && trackMatches(t,it)
        && !DB.notifications.some(x=>x.track_id===t.track_id && x.item_id===it.item_id));
      if(hits.length){ mails++; hits.forEach(it=>{ DB.notifications.push({notification_id:nextId(DB.notifications,'notification_id','N'), track_id:t.track_id, item_id:it.item_id, notify_date:tick().toISOString()}); n++; }); }
    });
    render(); toast(mails ? `已寄出 ${mails} 封通知信，共 ${n} 件新物品` : '今天沒有新的符合物品');
  };
  document.querySelectorAll('[data-toggle]').forEach(b=>b.onclick=()=>{ const t=DB.tracks.find(x=>x.track_id===b.dataset.toggle); t.status = t.status==='active'?'paused':'active'; render(); });
  document.querySelectorAll('[data-del]').forEach(b=>b.onclick=()=>modal('刪除追蹤', `<p>確定要刪除 ${esc(b.dataset.del)} 嗎？相關通知紀錄也會一併刪除。</p>`, ()=>{
    DB.tracks = DB.tracks.filter(x=>x.track_id!==b.dataset.del);
    DB.notifications = DB.notifications.filter(x=>x.track_id!==b.dataset.del); toast('已刪除');
  }, '刪除'));
};

function mOrders(q){
  const tab = q.tab || 'pending_payment';
  const mine = DB.sales.filter(s=>s.buyer_user_id===meId()).sort((a,b)=>D(b.order_time)-D(a.order_time));
  const list = mine.filter(s=>s.status===tab);
  return `
  <div class="page-head"><div><h2>我的預約與交易</h2><p>預約成立後 7 天內需至保管單位完成付款與取貨。</p></div></div>
  <div class="tabs">${Object.entries(SALE_STATUS).map(([k,l])=>`<button class="${tab===k?'on':''}" data-tab="${k}">${l}<span class="count">${mine.filter(s=>s.status===k).length}</span></button>`).join('')}</div>
  ${list.length ? `<div class="grid">${list.map(s=>{
    const x = DB.sellingItems.find(si=>si.item_id===s.item_id && si.session_id===s.session_id), ss = sess(s.session_id), dl = payDeadline(s);
    const left = Math.ceil((dl-NOW)/DAY);
    return `<div class="card row" style="border-left:5px solid var(--accent);gap:18px">
      <div class="photo" style="width:96px;font-size:34px">${ico(typ(item(s.item_id).type_id))}</div>
      <div style="flex:1;min-width:200px">
        <div class="row"><b>${esc(x.selling_name)}</b>${tag(s.status)}</div>
        <div class="muted small">${esc(ss.title)}・${esc(usr(ss.authority_id).user_name)}</div>
        <div class="small">下單 ${fmt(s.order_time)}${s.status==='pending_payment'?`・<b>付款期限 ${fmt(dl)}（剩 ${left} 天）</b>`:''}${s.pickup_time?`・取貨 ${fmt(s.pickup_time)}`:''}</div>
      </div>
      <span class="price">NT$ ${x.price}</span>
      ${s.status==='pending_payment'?`<button class="btn danger" data-cancel="${s.sale_id}">取消預約</button>`:''}
    </div>`;}).join('')}</div>` : `<div class="empty">沒有「${SALE_STATUS[tab]}」的交易。<a href="#/sessions">逛逛拍賣會</a></div>`}`;
}
bind['m/orders'] = () => {
  document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>go('#/m/orders?tab='+b.dataset.tab));
  document.querySelectorAll('[data-cancel]').forEach(b=>b.onclick=()=>modal('取消預約', '<p>確定要取消這筆預約嗎？取消後物品會重新開放其他人預約。</p>', ()=>{
    cancelSale(DB.sales.find(s=>s.sale_id===b.dataset.cancel), 'cancelled'); toast('已取消預約');
  }, '取消預約'));
};
