/* =====================================================================
   Authority
   ===================================================================== */
const myItems = () => DB.items.filter(i=>i.authority_id===meId());
const mySessions = () => DB.sessions.filter(s=>s.authority_id===meId());

function runOverdueCheck(scope){
  let toSale=0, toDiscard=0;
  scope.forEach(it=>{
    const t = typ(it.type_id), r = rule(it.type_id);
    if(it.current_status==='claiming' && NOW > claimDeadline(it)){
      if(t.overdue_action==='sell'){ setStatus(it,'overdue_pending'); toSale++; } else { setStatus(it,'waiting_discard'); toDiscard++; }
    } else if(it.current_status==='overdue_pending' && r && NOW > new Date(D(it.record_time).getTime()+r.max_preserve_days*DAY)){
      setStatus(it,'waiting_discard'); toDiscard++;
    }
  });
  return {toSale, toDiscard};
}

function aDash(){
  const its = myItems(), cnt = s => its.filter(i=>i.current_status===s).length;
  const sids = mySessions().map(s=>s.session_id);
  const pend = DB.sales.filter(s=>sids.includes(s.session_id) && s.status==='pending_payment');
  const overdueClaim = its.filter(i=>i.current_status==='claiming' && NOW > claimDeadline(i));
  const recent = DB.itemStatus.filter(s=>its.some(i=>i.item_id===s.item_id)).sort((a,b)=>D(b.last_update_time)-D(a.last_update_time)).slice(0,8);
  return `
  <div class="page-head"><div><h2>管理總覽</h2><p>${esc(usr(meId()).user_name)}・${esc(authBld(meId()).name)}・今天 ${fmtD(NOW)}</p></div>
    <div class="row"><button class="btn" id="overdue-check">執行逾期檢查</button><button class="btn primary" id="new-item">＋ 登記拾獲物</button></div></div>
  ${overdueClaim.length?`<div class="notice" style="margin-bottom:16px">⚠️ 有 ${overdueClaim.length} 件物品已超過招領期限但仍為「招領中」，請執行逾期檢查。</div>`:''}
  <div class="grid g4">
    <a class="stat" href="#/a/items?status=claiming" style="text-decoration:none"><div class="l">招領中</div><div class="n">${cnt('claiming')}</div></a>
    <a class="stat" href="#/a/pending" style="text-decoration:none"><div class="l">逾期待處理</div><div class="n">${cnt('overdue_pending')}</div></a>
    <a class="stat" href="#/a/discard" style="text-decoration:none"><div class="l">待丟棄</div><div class="n">${cnt('waiting_discard')}</div></a>
    <a class="stat" href="#/a/sales" style="text-decoration:none"><div class="l">待付款交易</div><div class="n">${pend.length}</div></a>
  </div>
  <div class="grid g2" style="margin-top:16px">
    <div class="card"><h3 style="margin-bottom:12px">物品狀態分布</h3>
      ${Object.keys(STATUS).map(s=>`<div class="bar-row"><span>${STATUS[s]}</span><div class="bar"><i style="width:${its.length?cnt(s)/its.length*100:0}%"></i></div><b>${cnt(s)}</b></div>`).join('')}
    </div>
    <div class="card"><h3 style="margin-bottom:12px">最近狀態變更</h3>
      ${recent.map(r=>`<div class="row small" style="padding:5px 0;border-bottom:1px solid var(--line)"><span class="muted">${fmt(r.last_update_time)}</span><a href="#/item/${r.item_id}">${esc(item(r.item_id).name)}</a><span class="spacer"></span>${tag(r.status)}</div>`).join('')}
    </div>
  </div>`;
}
bind['a/dash'] = () => {
  $('#new-item').onclick = newItemModal;
  $('#overdue-check').onclick = () => { const r = runOverdueCheck(myItems()); render(); toast(`逾期檢查完成：${r.toSale} 件進入待處理、${r.toDiscard} 件進入待丟棄`); };
};

function newItemModal(){
  const local = d => new Date(d.getTime()-d.getTimezoneOffset()*6e4).toISOString().slice(0,16);
  modal('登記拾獲物', `
    <div class="form-grid">
      <label class="field">物品名稱 *<input name="name" required maxlength="100"></label>
      <label class="field">類別 *<select name="type_id" required>${typeOptions('')}</select></label>
      <label class="field">顏色（逗號分隔）<input name="colors" placeholder="藍色, 白色"></label>
      <label class="field">實際拾獲時間 *<input type="datetime-local" name="found_time" value="${local(NOW)}" required></label>
      <label class="field">拾獲建築物 *<select name="found_building_id" required>${bldOptions(authBld(meId()).building_id)}</select></label>
      <label class="field">樓層<input name="found_floor" placeholder="1F、B1"></label>
    </div>
    <label class="field" style="margin-top:12px">詳細地點描述<input name="loc"></label>
    <label class="field" style="margin-top:12px">外觀描述<textarea name="desc" rows="3"></textarea></label>`, fd=>{
    const it = {item_id:nextId(DB.items,'item_id','I'), name:fd.name, type_id:fd.type_id, colors:fd.colors.split(/[,，]/).map(s=>s.trim()).filter(Boolean),
      description:fd.desc, found_time:fd.found_time, record_time:tick().toISOString(), found_building_id:fd.found_building_id, found_floor:fd.found_floor,
      location_description:fd.loc, authority_id:meId(), current_status:'claiming'};
    DB.items.push(it); DB.itemStatus.push({item_id:it.item_id, last_update_time:it.record_time, status:'claiming'});
    toast(`已登記 ${it.item_id}，狀態為「招領中」`);
  }, '登記');
}

function aItems(q){
  const list = filterItems(myItems(), q);
  return `
  <div class="page-head"><div><h2>拾獲物清單</h2><p>本單位保管的物品，共 ${list.length} 件</p></div><button class="btn primary" id="new-item">＋ 登記拾獲物</button></div>
  ${filterBar(q, Object.keys(STATUS), '#/a/items')}
  <div class="table-wrap"><table>
    <thead><tr><th>編號</th><th>名稱</th><th>類別</th><th>拾獲地點</th><th>登記時間</th><th>招領期限</th><th>狀態</th><th></th></tr></thead>
    <tbody>${list.map(i=>`<tr>
      <td>${i.item_id}</td><td><a href="#/item/${i.item_id}">${esc(i.name)}</a></td><td>${esc(typ(i.type_id).name)}</td>
      <td>${esc(bld(i.found_building_id).name)} ${esc(i.found_floor||'')}</td><td>${fmt(i.record_time)}</td>
      <td class="${i.current_status==='claiming'&&NOW>claimDeadline(i)?'':'muted'}">${fmtD(claimDeadline(i))}</td><td>${tag(i.current_status)}</td>
      <td>${['claiming','overdue_pending','waiting_discard'].includes(i.current_status)?`<button class="btn sm primary" data-reclaim="${i.item_id}">登記領回</button>`:''}</td>
    </tr>`).join('') || '<tr><td colspan="8" class="muted">沒有資料</td></tr>'}</tbody>
  </table></div>`;
}
bind['a/items'] = () => {
  bindFilter('#/a/items');
  $('#new-item').onclick = newItemModal;
  document.querySelectorAll('[data-reclaim]').forEach(b=>b.onclick=()=>{
    const it = item(b.dataset.reclaim);
    modal(`登記領回：${esc(it.name)}`, `
      <p class="muted small">請現場核對身分與物品特徵後再登記。每件物品只能有一筆成功領回紀錄。</p>
      <div class="form-grid">
        <label class="field">領回者姓名 *<input name="claimant_name" required maxlength="50"></label>
        <label class="field">電話 *<input name="claimant_phone_number" required></label>
        <label class="field">學號（非學生可空）<input name="claimant_student_id" maxlength="10"></label>
        <label class="field">證件末四碼<input name="claimant_id_last4" maxlength="4" pattern="[0-9A-Za-z]{4}"></label>
      </div>`, fd=>{
      DB.reclaimed.push({item_id:it.item_id, claimant_student_id:fd.claimant_student_id||null, claimant_name:fd.claimant_name, claimant_phone_number:fd.claimant_phone_number, claimant_id_last4:fd.claimant_id_last4||null, reclaimed_time:tick().toISOString()});
      setStatus(it,'reclaimed');
      // 依電話比對使用者，自動停止符合的追蹤
      const u = DB.users.find(x=>x.phone_number===fd.claimant_phone_number);
      let stopped = 0;
      if(u) DB.tracks.filter(t=>t.user_id===u.user_id && t.status!=='expired' && (!t.type_id||t.type_id===it.type_id) && (!t.colors.length||t.colors.some(c=>it.colors.includes(c)))).forEach(t=>{ t.status='expired'; stopped++; });
      toast(`已登記領回${u?`（比對到會員 ${u.user_name}，停止 ${stopped} 筆追蹤）`:''}`);
    }, '確認領回');
  });
};

function aSales(q){
  const tab = q.tab || 'pending_payment';
  const sids = mySessions().map(s=>s.session_id);
  const all = DB.sales.filter(s=>sids.includes(s.session_id)).sort((a,b)=>D(b.order_time)-D(a.order_time));
  const list = all.filter(s=>s.status===tab);
  return `
  <div class="page-head"><div><h2>交易清單</h2><p>本單位所屬拍賣場次的預約與交易紀錄</p></div><button class="btn" id="expire-check">檢查付款逾期</button></div>
  <div class="tabs">${Object.entries(SALE_STATUS).map(([k,l])=>`<button class="${tab===k?'on':''}" data-tab="${k}">${l}<span class="count">${all.filter(s=>s.status===k).length}</span></button>`).join('')}</div>
  <div class="table-wrap"><table>
    <thead><tr><th>交易</th><th>商品</th><th>場次</th><th>購買者</th><th>價格</th><th>下單時間</th><th>付款期限</th><th>取貨</th><th></th></tr></thead>
    <tbody>${list.map(s=>{ const x = DB.sellingItems.find(si=>si.item_id===s.item_id&&si.session_id===s.session_id); const b = usr(s.buyer_user_id);
      return `<tr><td>${s.sale_id}</td><td>${esc(x.selling_name)}</td><td>${esc(sess(s.session_id).title)}</td>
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
  $('#expire-check').onclick = () => { let n=0; const sids = mySessions().map(s=>s.session_id);
    DB.sales.filter(s=>sids.includes(s.session_id) && s.status==='pending_payment' && NOW>payDeadline(s)).forEach(s=>{ cancelSale(s,'expired'); n++; });
    render(); toast(n?`${n} 筆交易已逾期取消`:'沒有逾期交易'); };
};

function aSessions(){
  return `
  <div class="page-head"><div><h2>拍賣會清單</h2><p>只能管理本帳號建立的場次。場次開始後刊登資訊將鎖定。</p></div><button class="btn primary" id="new-session">＋ 建立場次</button></div>
  <div class="table-wrap"><table>
    <thead><tr><th>場次</th><th>名稱</th><th>開始</th><th>結束</th><th>狀態</th><th>商品數</th><th>已售出</th><th></th></tr></thead>
    <tbody>${mySessions().map(s=>{ const its = DB.sellingItems.filter(x=>x.session_id===s.session_id);
      const sold = DB.sales.filter(x=>x.session_id===s.session_id && x.status==='completed').length;
      return `<tr><td>${s.session_id}</td><td>${esc(s.title)}</td><td>${fmt(s.start_time)}</td><td>${fmt(s.end_time)}</td>
      <td><span class="tag ${sessPhase(s)==='ended'?'dim':''}">${PHASE[sessPhase(s)]}</span></td><td>${its.length}</td><td>${sold}</td>
      <td><a class="btn sm" href="#/a/session/${s.session_id}">管理</a></td></tr>`;}).join('') || '<tr><td colspan="8" class="muted">尚未建立場次</td></tr>'}</tbody>
  </table></div>`;
}
bind['a/sessions'] = () => {
  $('#new-session').onclick = () => modal('建立販售場次', `
    <label class="field">場次名稱<input name="title" required placeholder="例如：12 月雨具拍賣"></label>
    <div class="form-grid" style="margin-top:12px">
      <label class="field">開始時間<input type="datetime-local" name="start" required value="2026-11-24T20:00"></label>
      <label class="field">結束時間<input type="datetime-local" name="end" required value="2026-12-01T20:00"></label>
    </div>`, fd=>{
    if(D(fd.end) <= D(fd.start)){ toast('結束時間必須晚於開始時間'); return false; }
    const id = nextId(DB.sessions,'session_id','S');
    DB.sessions.push({session_id:id, authority_id:meId(), title:fd.title, start_time:fd.start, end_time:fd.end});
    toast('已建立場次'); setTimeout(()=>go('#/a/session/'+id));
  }, '建立');
};

function aSession(id){
  const s = sess(id);
  if(!s || s.authority_id!==meId()) return `<div class="empty">找不到場次，或此場次不屬於你的帳號。</div>`;
  const ph = sessPhase(s), locked = ph!=='upcoming';
  const listed = DB.sellingItems.filter(x=>x.session_id===id);
  const eligible = myItems().filter(i=>i.current_status==='overdue_pending' && typ(i.type_id).overdue_action==='sell' && !listed.some(x=>x.item_id===i.item_id));
  return `
  <div class="crumb"><a href="#/a/sessions">拍賣會清單</a> / ${s.session_id}</div>
  <div class="page-head"><div><h2>${esc(s.title)}</h2><p>${fmt(s.start_time)} – ${fmt(s.end_time)}</p></div><span class="tag">${PHASE[ph]}</span></div>
  ${locked?`<div class="notice" style="margin-bottom:16px">🔒 場次已${ph==='live'?'開始':'結束'}，無法新增物品或修改刊登資訊。</div>`:''}
  <h3 style="margin-bottom:10px">已上架商品（${listed.length}）</h3>
  <div class="table-wrap" style="margin-bottom:24px"><table>
    <thead><tr><th>物品</th><th>展示名稱</th><th>照片 URL</th><th>售價</th><th>物品狀態</th><th></th></tr></thead>
    <tbody>${listed.map(x=>{ const it=item(x.item_id); return `<tr>
      <td><a href="#/item/${it.item_id}">${it.item_id}</a> ${esc(it.name)}</td>
      <td>${locked?esc(x.selling_name):`<input data-f="selling_name" data-i="${x.item_id}" value="${esc(x.selling_name)}">`}</td>
      <td>${locked?esc(x.photo_url||'—'):`<input data-f="photo_url" data-i="${x.item_id}" value="${esc(x.photo_url)}" placeholder="https://">`}</td>
      <td>${locked?'NT$ '+x.price:`<input type="number" min="0" data-f="price" data-i="${x.item_id}" value="${x.price}">`}</td>
      <td>${tag(it.current_status)}</td>
      <td>${locked?'':`<button class="btn sm danger" data-unlist="${x.item_id}">下架</button>`}</td></tr>`;}).join('') || '<tr><td colspan="6" class="muted">尚無商品</td></tr>'}</tbody>
  </table></div>
  ${locked?'':`<h3 style="margin-bottom:10px">可加入的逾期物品（${eligible.length}）</h3>
  <div class="grid g3">${eligible.map(i=>`<div class="card" style="border-left:5px solid var(--accent)">
    <div class="row"><b>${ico(typ(i.type_id))} ${esc(i.name)}</b><span class="spacer"></span>${tag(i.current_status)}</div>
    <div class="muted small" style="margin:4px 0 10px">${i.item_id}・登記 ${fmtD(i.record_time)}</div>
    <button class="btn sm primary" data-list="${i.item_id}">加入場次</button></div>`).join('') || '<div class="empty">目前沒有符合販售條件的物品</div>'}</div>`}`;
}
bind['a/session'] = (q, _, id) => {
  document.querySelectorAll('[data-f]').forEach(inp=>inp.onchange=()=>{
    const x = DB.sellingItems.find(s=>s.session_id===id && s.item_id===inp.dataset.i);
    if(inp.dataset.f==='photo_url' && !inp.value.trim()){ inp.value = x.photo_url; toast('販售商品必須有照片'); return; }
    x[inp.dataset.f] = inp.dataset.f==='price' ? Number(inp.value) : inp.value; toast('已儲存');
  });
  document.querySelectorAll('[data-unlist]').forEach(b=>b.onclick=()=>{
    DB.sellingItems = DB.sellingItems.filter(x=>!(x.session_id===id && x.item_id===b.dataset.unlist));
    const it = item(b.dataset.unlist);
    if(!DB.sellingItems.some(x=>x.item_id===it.item_id && sessPhase(sess(x.session_id))!=='ended')) setStatus(it,'overdue_pending');
    render();
  });
  document.querySelectorAll('[data-list]').forEach(b=>b.onclick=()=>{
    const it = item(b.dataset.list);
    modal(`加入場次：${esc(it.name)}`, `<div class="form-grid">
      <label class="field">展示名稱 *<input name="selling_name" value="${esc(it.name)}" required></label>
      <label class="field">固定售價（NT$）*<input type="number" min="0" name="price" required></label></div>
      <label class="field" style="margin-top:12px">商品照片 URL *<input type="url" name="photo_url" placeholder="https://" required></label>`, fd=>{
      DB.sellingItems.push({item_id:it.item_id, session_id:id, selling_name:fd.selling_name, photo_url:fd.photo_url, price:Number(fd.price)});
      setStatus(it,'pending_sale'); toast('已加入場次，物品狀態為「待販售」');
    }, '加入');
  });
};

function aPending(){
  const list = myItems().filter(i=>i.current_status==='overdue_pending');
  return `
  <div class="page-head"><div><h2>待處理物品清單</h2><p>已超過招領期限、可安排上架販售的物品。超過最長保存期限仍未售出將轉為待丟棄。</p></div>
    <div class="row"><button class="btn" id="overdue-check">執行逾期檢查</button><a class="btn primary" href="#/a/sessions">安排販售場次</a></div></div>
  <div class="table-wrap"><table>
    <thead><tr><th>編號</th><th>名稱</th><th>類別</th><th>登記時間</th><th>招領期限</th><th>最長保存至</th><th>剩餘</th></tr></thead>
    <tbody>${list.map(i=>{ const r = rule(i.type_id); const lim = r ? new Date(D(i.record_time).getTime()+r.max_preserve_days*DAY) : null; const left = lim?Math.ceil((lim-NOW)/DAY):null;
      return `<tr><td>${i.item_id}</td><td><a href="#/item/${i.item_id}">${esc(i.name)}</a></td><td>${esc(typ(i.type_id).name)}</td><td>${fmtD(i.record_time)}</td>
      <td>${fmtD(claimDeadline(i))}</td><td>${fmtD(lim)}</td><td>${left===null?'—':left<0?'<b style="color:var(--danger)">已超過</b>':left+' 天'}</td></tr>`;}).join('') || '<tr><td colspan="7" class="muted">沒有待處理物品</td></tr>'}</tbody>
  </table></div>`;
}
bind['a/pending'] = () => { $('#overdue-check').onclick = () => { const r = runOverdueCheck(myItems()); render(); toast(`逾期檢查完成：${r.toSale} 件進入待處理、${r.toDiscard} 件進入待丟棄`); }; };

function aDiscard(){
  const list = myItems().filter(i=>i.current_status==='waiting_discard');
  return `
  <div class="page-head"><div><h2>待丟棄物品清單</h2><p>實際丟棄後請按「確認已丟棄」，讓系統紀錄與現場一致。</p></div></div>
  <div class="table-wrap"><table>
    <thead><tr><th>編號</th><th>名稱</th><th>類別</th><th>逾期處理</th><th>登記時間</th><th>進入待丟棄</th><th></th></tr></thead>
    <tbody>${list.map(i=>{ const since = DB.itemStatus.filter(s=>s.item_id===i.item_id && s.status==='waiting_discard').pop();
      return `<tr><td>${i.item_id}</td><td><a href="#/item/${i.item_id}">${esc(i.name)}</a></td><td>${esc(typ(i.type_id).name)}</td>
      <td>${typ(i.type_id).overdue_action==='sell'?'超過保存期限':'類別規定'+(OVERDUE[typ(i.type_id).overdue_action]||'丟棄')}</td><td>${fmtD(i.record_time)}</td><td>${fmt(since&&since.last_update_time)}</td>
      <td><button class="btn sm primary" data-discard="${i.item_id}">確認已丟棄</button></td></tr>`;}).join('') || '<tr><td colspan="7" class="muted">沒有待丟棄物品</td></tr>'}</tbody>
  </table></div>`;
}
bind['a/discard'] = () => document.querySelectorAll('[data-discard]').forEach(b=>b.onclick=()=>modal('確認已丟棄', `<p>確認「${esc(item(b.dataset.discard).name)}」已實際丟棄？此操作為最終處理。</p>`, ()=>{ setStatus(item(b.dataset.discard),'discarded'); toast('已登記為「已丟棄」'); }));
