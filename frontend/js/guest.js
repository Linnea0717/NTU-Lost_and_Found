/* =====================================================================
   訪客（Guest）：公開頁面，四個角色頁面都會載入
   首頁、依地點、依類別、拾獲物清單、物品頁、拍賣會
   ===================================================================== */
function pageHome(){
  return `
  <section class="hero home">
    <div class="home-brand">
      <div class="home-heading">
        <h1 class="home-title">NTU Lost &amp; Found<svg class="home-ticks" viewBox="0 0 40 34" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="3.4" stroke-linecap="round"><path d="M6 4 4 13"/><path d="M19 9l-6 8"/><path d="M33 19l-9 4"/></g></svg></h1>
        <p class="home-tagline">選課不一定選得到，但失物一定找得到！</p>
      </div>
      <div class="mascot-wrap" aria-hidden="true">
        <img class="spark s1" src="assets/float-umbrella.png" alt=""><img class="spark s2" src="assets/float-keys.png" alt=""><img class="spark s3" src="assets/float-headphones.png" alt=""><img class="spark s4" src="assets/float-badge.png" alt="">
        <img class="mascot" src="assets/mascot.png" alt="">
      </div>
    </div>
    <form class="home-search" id="home-search" role="search">
      <div class="searchbox">
        <input name="kw" placeholder="輸入物品名稱或特徵，例如：藍色雨傘、學生證" aria-label="查詢拾獲物">
        <button class="btn primary">查詢</button>
      </div>
      <div class="home-filters">
        <label class="hf"><span>類別</span><select name="type">${typeOptions('','全部類別')}</select></label>
        <label class="hf"><span>顏色</span><select name="color">${opt('','全部顏色')}${Object.keys(COLORS).map(c=>opt(c,c)).join('')}</select></label>
        <label class="hf"><span>拾獲時間</span><select name="days">${opt('','不限時間')}${[[1,'今天'],[3,'近 3 天'],[7,'近 7 天'],[30,'近 30 天'],[90,'近 3 個月']].map(([d,l])=>opt(d,l)).join('')}</select></label>
        <label class="hf"><span>拾獲建築物</span><select name="building">${bldOptions('','全部建築物')}</select></label>
        <label class="hf"><span>樓層</span><select name="floor">${opt('','全部樓層')}${floorList().map(f=>opt(f,f)).join('')}</select></label>
      </div>
    </form>
    <nav class="qcards" aria-label="快速查詢">
      <a class="qcard qcard--place" href="#/map">
        <span class="qcard-text">
          <b class="qcard-title">依地點快速查詢</b>
          <span class="qcard-sub">從校園地圖開始，尋找遺失物品。</span>
          <svg class="qcard-arrow" viewBox="0 0 28 14" aria-hidden="true"><path d="M1 7h24M19 1.5 25.5 7 19 12.5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>
        </span>
        <img class="qcard-art" src="assets/home/find-by-place.png" alt="" loading="lazy">
      </a>
      <a class="qcard qcard--item" href="#/types">
        <span class="qcard-text">
          <b class="qcard-title">依物品類別快速查詢</b>
          <span class="qcard-sub">透過分類查詢，找回遺失物品。</span>
          <svg class="qcard-arrow" viewBox="0 0 28 14" aria-hidden="true"><path d="M1 7h24M19 1.5 25.5 7 19 12.5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>
        </span>
        <img class="qcard-art" src="assets/home/find-by-item.png" alt="" loading="lazy">
      </a>
    </nav>
  </section>`;
}
bind.home = () => {
  /* 首頁搜尋：關鍵字＋篩選條件 → 拾獲物清單（拾獲時間換算成起始日期） */
  $('#home-search').onsubmit = e => { e.preventDefault();
    const p = new URLSearchParams();
    for(const [k,v] of new FormData(e.target)){ const val = String(v).trim(); if(!val) continue;
      if(k==='days'){ const d = new Date(NOW.getTime() - (Number(val)-1)*DAY); p.set('from', `${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())}`); }
      else p.set(k, val); }
    go('#/items' + (p.toString() ? '?'+p : ''));
  };
};

function itemCard(it){
  const t = typ(it.type_id);
  return `<a class="item-card" href="#/item/${it.item_id}">
    <div class="top"><span class="name">${ico(t)} ${esc(it.name)}</span>${tag(it.current_status)}</div>
    <div class="meta">📍 ${esc(bld(it.found_building_id).name)} ${esc(it.found_floor||'')}・${esc(it.location_description||'')}</div>
    <div class="meta">🕒 拾獲 ${fmt(it.found_time)}</div>
    <div class="row small">${colorChips(it.colors)}<span class="spacer"></span><span class="muted">保管：${esc(usr(it.authority_id).user_name)}</span></div>
  </a>`;
}

/* 地圖圖例：對應 assets/ntu-map.webp 的配色 */
const MAP_LEGEND = [['#F7C9CB','行政單位'],['#F9C08C','教學館／圖書館'],['#FBE39A','系所與研究單位'],['#CFEBDD','學生活動中心／餐廳'],['#D9CCE6','學生宿舍'],['#E1EDCB','草地／農場']];
const campusLegend = () => `<div class="campus-legend">${MAP_LEGEND.map(([c,l])=>`<span><i style="background:${c}"></i>${l}</span>`).join('')}</div>`;
/* 地圖文字層（底圖沒有文字）：座標為 1515×1038 */
const MAP_LABELS = [   /* [文字, x, y, 旋轉角度, 樣式]：x、y 為道路中心線上的點 */
  ['新生南路',414,301,-80,'road'],['辛亥路',950,150,0,'road'],['辛亥路',1289,264,44,'road'],['基隆路',1012,648,-46,'road'],
  ['羅斯福路',508,753,52,'road'],['舟山路',761,606,-25,'lane'],['長興街',1285,586,40,'lane'],['椰林大道',600,490,0,'lane'],
  ['醉月湖',665,345,0,'water'],['運動場',488,250,0,'place'],['大門',338,520,0,'gate'],
];
/* 地標建築：在地圖上直接標名稱 */
const LANDMARKS = {BD014:'總圖書館', BD006:'普通教學館', BD011:'共同教學館', BD001:'綜合體育館', BD003:'新生教學館', BD013:'活大', BD025:'二活', BD301:'社科院'};
const campusLabels = () => `<svg class="campus-labels" viewBox="0 0 1515 1038" aria-hidden="true">${MAP_LABELS.map(([t,x,y,r,k])=>`<text class="ml-${k}" x="${x}" y="${y}" transform="rotate(${r} ${x} ${y})">${t}</text>`).join('')}</svg>`;
function pageMap(){
  const cnt = id => DB.items.filter(i=>i.found_building_id===id && i.current_status==='claiming').length;
  const total = DB.buildings.reduce((n,b)=>n+cnt(b.building_id),0);
  const pins = DB.buildings.filter(b=>b.x!=null).map(b=>{ const n=cnt(b.building_id);
    return `<a class="bpin ${n?'has':''}" data-b="${b.building_id}" style="left:${b.x}%;top:${b.y}%" href="#/items?building=${b.building_id}&status=claiming" aria-label="${esc(b.name)}，招領中 ${n} 件">
      ${n?`<span class="bpin-n">${n}</span>`:'<span class="bpin-dot"></span>'}<span class="bpin-tip">${esc(b.name)}${n?`・${n} 件`:''}</span></a>`; }).join('');
  const active = DB.buildings.filter(b=>cnt(b.building_id)).sort((a,b)=>cnt(b.building_id)-cnt(a.building_id));
  const groups = (active.length ? [['目前有招領物品', active]] : []).concat(bldGroups());
  const marks = Object.entries(LANDMARKS).map(([id,label])=>{ const b = bld(id); if(b.x==null) return '';
    return `<span class="blandmark ${cnt(id)?'below':''}" style="left:${b.x}%;top:${b.y}%">${esc(label)}</span>`; }).join('');
  const list = groups.map(([d,bs])=>`<div class="bgroup"><div class="bgroup-h">${esc(d)}</div>${bs.map(b=>{ const n=cnt(b.building_id);
    return `<a class="brow ${n?'':'zero'}" data-b="${b.building_id}" data-name="${esc(b.name)}" href="#/items?building=${b.building_id}&status=claiming"><span>${esc(b.name)}${b.x==null?'<span class="brow-off" title="地圖上未標示">・未標示</span>':''}</span><span class="brow-n">${n}</span></a>`; }).join('')}</div>`).join('');
  return `
  <div class="page-head"><div><h2>依地點快速查詢</h2><p>點選地圖上的標記或右側建築物，查看在該處拾獲、仍在招領中的物品。</p></div></div>
  <div class="campus">
    <div class="campus-map-wrap"><div class="campus-map" id="campus-map">
      <img src="assets/ntu-map.webp" alt="臺大校園 Q 版地圖" draggable="false">
      ${campusLabels()}
      ${marks}
      ${pins}
    </div></div>
    <aside class="campus-side">
      <input class="campus-search" id="bsearch" type="search" placeholder="搜尋建築物，例如：總圖、管一" aria-label="搜尋建築物">
      <label class="campus-toggle"><input type="checkbox" id="ball"> 在地圖上顯示所有建築</label>
      <div class="campus-list" id="blist">${list}<p class="muted small" id="bempty" hidden>找不到符合的建築物</p></div>
    </aside>
  </div>
  ${campusLegend()}
  <p class="muted small" style="margin-top:6px">標記數字為該建築物目前「招領中」的物品數，共 ${total} 件。地圖為示意，位置參考國立臺灣大學校園地圖。</p>`;
}
bind['map'] = () => {
  const map = $('#campus-map');
  $('#ball').onchange = e => map.classList.toggle('show-all', e.target.checked);
  $('#bsearch').oninput = e => { const k = e.target.value.trim().toLowerCase(); let any=false;
    document.querySelectorAll('#blist .brow').forEach(r=>{ const on = !k || r.dataset.name.toLowerCase().includes(k); r.hidden=!on; any ||= on; });
    document.querySelectorAll('#blist .bgroup').forEach(g=>g.hidden=![...g.querySelectorAll('.brow')].some(r=>!r.hidden));
    $('#bempty').hidden = any; };
  const hl = (id,on) => { const p = map.querySelector(`.bpin[data-b="${id}"]`); if(p){ p.classList.toggle('hl',on); if(on) p.scrollIntoView({block:'nearest',inline:'nearest'}); } };
  document.querySelectorAll('#blist .brow').forEach(r=>{ r.onmouseenter=r.onfocus=()=>hl(r.dataset.b,true); r.onmouseleave=r.onblur=()=>hl(r.dataset.b,false); });
};

function pageTypes(){
  return `
  <div class="page-head"><div><h2>依物品類別快速查詢</h2><p>選擇物品類別，查看目前招領中的物品。</p></div></div>
  <div class="grid type-grid">${DB.types.map(t=>{
    const n = DB.items.filter(i=>i.type_id===t.type_id && i.current_status==='claiming').length;
    return `<a class="type-card" href="#/items?type=${t.type_id}&status=claiming"><div class="ico">${ico(t)}</div><b>${esc(t.name)}</b><span class="muted small">招領中 ${n} 件</span></a>`;
  }).join('')}</div>`;
}

function filterItems(list, q){
  return list.filter(i=>{
    if(q.kw){ const k=q.kw.toLowerCase(); if(!(i.name+i.description+i.location_description+typ(i.type_id).name).toLowerCase().includes(k)) return false; }
    if(q.type && i.type_id!==q.type) return false;
    if(q.building && i.found_building_id!==q.building) return false;
    if(q.color && !i.colors.includes(q.color)) return false;
    if(q.floor && String(i.found_floor||'').toUpperCase()!==q.floor.toUpperCase()) return false;
    if(q.status && i.current_status!==q.status) return false;
    if(q.from && D(i.found_time) < D(q.from)) return false;
    if(q.to && D(i.found_time) > D(q.to+'T23:59')) return false;
    return true;
  }).sort((a,b)=>D(b.found_time)-D(a.found_time));
}
/* 線框圖：一排「目前篩選條件」＋「查詢框」，進階條件收在可展開區塊 */
function filterBar(q, statuses, base){
  const colors = [...new Set(DB.items.flatMap(i=>i.colors))];
  const adv = ['type','building','floor','color','status','from','to'].some(k=>q[k]);
  return `<form id="filter" class="filter-wrap">
    <div class="filter-row">
      <div class="filter-chips">${activeChips(q, base)}</div>
      <div class="filter-search">
        <input name="kw" value="${esc(q.kw||'')}" placeholder="查詢：名稱、描述、地點" aria-label="關鍵字查詢">
        <button class="btn primary sm">查詢</button>
      </div>
    </div>
    <details class="filter-more" ${adv?'open':''}>
      <summary>進階篩選</summary>
    <div class="form-grid">
      <label class="field">類別<select name="type">${typeOptions(q.type,'全部類別')}</select></label>
      <label class="field">拾獲建築物<select name="building">${bldOptions(q.building,'全部建築物')}</select></label>
      <label class="field">樓層<select name="floor">${opt('','全部樓層',q.floor)}${floorList().map(f=>opt(f,f,q.floor)).join('')}</select></label>
      <label class="field">顏色<select name="color">${opt('','全部顏色',q.color)}${colors.map(c=>opt(c,c,q.color)).join('')}</select></label>
      <label class="field">狀態<select name="status">${opt('','全部狀態',q.status)}${statuses.map(s=>opt(s,STATUS[s],q.status)).join('')}</select></label>
      <label class="field">拾獲日期（起）<input type="date" name="from" value="${esc(q.from||'')}"></label>
      <label class="field">拾獲日期（迄）<input type="date" name="to" value="${esc(q.to||'')}"></label>
    </div>
    <div class="row" style="margin-top:12px"><button class="btn primary">套用篩選</button><button type="button" class="btn" id="clear-filter">清除全部</button></div>
    </details>
  </form>`;
}
function activeChips(q, base){
  const L = {kw:v=>`關鍵字：${v}`, type:v=>`類別：${typ(v).name}`, building:v=>`建築：${bld(v).name}`, floor:v=>`樓層：${v}`, color:v=>`顏色：${v}`, status:v=>`狀態：${STATUS[v]}`, from:v=>`自 ${v}`, to:v=>`至 ${v}`};
  const cs = Object.entries(q).filter(([k,v])=>v && L[k]);
  const without = k => { const p = new URLSearchParams(q); p.delete(k); return base + (p.toString()?'?'+p:''); };
  return cs.length ? cs.map(([k,v])=>`<a class="chip chip-x" href="${without(k)}" title="移除此條件">${esc(L[k](v))}<span aria-hidden="true">×</span></a>`).join(' ') : '<span class="muted small">全部物品（未設定篩選條件）</span>';
}
function bindFilter(base){
  const f = $('#filter'); if(!f) return;
  f.onsubmit = e => { e.preventDefault(); const p = new URLSearchParams(); for(const [k,v] of new FormData(f)) if(v) p.set(k,v); go(base + (p.toString()?'?'+p:'')); };
  $('#clear-filter').onclick = () => go(base);
}

function pageItems(q){
  const list = filterItems(DB.items, q);
  return `
  <div class="page-head"><div><h2>拾獲物清單</h2><p>共 ${list.length} 件符合條件</p></div></div>
  ${filterBar(q, Object.keys(STATUS), '#/items')}
  ${list.length ? `<div class="table-wrap"><table class="item-table">
    <thead><tr><th>物品</th><th>拾獲地點</th><th>拾獲時間</th><th>狀態</th></tr></thead>
    <tbody>${list.map(i=>`<tr data-href="#/item/${i.item_id}">
      <td><a href="#/item/${i.item_id}"><b>${ico(typ(i.type_id))} ${esc(i.name)}</b></a><div class="row small" style="margin-top:4px">${colorChips(i.colors)}</div></td>
      <td>${esc(bld(i.found_building_id).name)} ${esc(i.found_floor||'')}<div class="muted small">${esc(i.location_description||'')}</div></td>
      <td>${fmt(i.found_time)}</td>
      <td>${tag(i.current_status)}</td>
    </tr>`).join('')}</tbody></table></div>`
  : `<div class="empty">沒有符合條件的物品。<a href="#/login">登入</a>後可以建立「失物追蹤」，有新物品時寄信通知你。</div>`}`;
}
bind.items = () => {
  bindFilter('#/items');
  document.querySelectorAll('.item-table tr[data-href]').forEach(tr=>tr.onclick = e => { if(!e.target.closest('a')) go(tr.dataset.href); });
};

function pageItem(id){
  const it = item(id);
  if(!it) return `<div class="empty">找不到物品 ${esc(id)}</div>`;
  const t = typ(it.type_id), a = usr(it.authority_id), ab = authBld(it.authority_id);
  const hist = DB.itemStatus.filter(s=>s.item_id===id).sort((x,y)=>D(x.last_update_time)-D(y.last_update_time));
  const listing = DB.sellingItems.filter(s=>s.item_id===id).map(s=>({...s, s:sess(s.session_id)})).filter(x=>sessPhase(x.s)!=='ended');
  return `
  <div class="crumb"><a href="#/items">拾獲物清單</a> / ${esc(it.item_id)}</div>
  <div class="page-head"><div><h2>${ico(t)} ${esc(it.name)}</h2><p>物品編號 ${esc(it.item_id)}</p></div>${tag(it.current_status)}</div>
  <div class="grid g2">
    <div class="card">
      <h3 style="margin-bottom:12px">物品資訊</h3>
      <dl class="kv">
        <dt>類別</dt><dd>${esc(t.name)}</dd>
        <dt>顏色</dt><dd>${colorChips(it.colors)}</dd>
        <dt>外觀描述</dt><dd>${esc(it.description||'—')}</dd>
        <dt>拾獲時間</dt><dd>${fmt(it.found_time)}</dd>
        <dt>登記時間</dt><dd>${fmt(it.record_time)}</dd>
        <dt>拾獲地點</dt><dd>${esc(bld(it.found_building_id).name)} ${esc(it.found_floor||'')}<br><span class="muted">${esc(it.location_description||'')}</span></dd>
        <dt>招領期限</dt><dd>${fmtD(claimDeadline(it))}（${t.max_claim_days} 天）</dd>
      </dl>
    </div>
    <div class="grid" style="align-content:start">
      <div class="card">
        <h3 style="margin-bottom:10px">保管單位</h3>
        <dl class="kv"><dt>單位</dt><dd>${esc(a.user_name)}</dd><dt>位置</dt><dd>${esc(ab.name)}</dd><dt>電話</dt><dd>${esc(a.phone_number)}</dd></dl>
        ${it.current_status==='claiming' ? `<div class="notice" style="margin-top:14px">📌 <b>如何認領：</b>請攜帶身分證件親自前往「${esc(a.user_name)}」，由管理人員現場核對身分與物品特徵後領回。</div>`:''}
        ${listing.length ? `<div class="notice" style="margin-top:14px">🛒 此物品已安排於 ${listing.map(x=>`<a href="#/session/${x.session_id}">${esc(x.s.title)}</a>`).join('、')} 販售。</div>`:''}
      </div>
      <div class="card">
        <h3 style="margin-bottom:12px">狀態紀錄</h3>
        <ul class="timeline">${hist.map(h=>`<li><b>${STATUS[h.status]}</b><div class="muted small">${fmt(h.last_update_time)}</div></li>`).join('')}</ul>
      </div>
    </div>
  </div>`;
}

function pageSessions(){
  const groups = ['live','upcoming','ended'];
  return `
  <div class="page-head"><div><h2>拍賣會列表</h2><p>逾期未領物品以固定價格定時開放，先搶先得。預約後須於 7 天內付款取貨。</p></div></div>
  ${groups.map(g=>{
    const ss = DB.sessions.filter(s=>sessPhase(s)===g);
    if(!ss.length) return '';
    return `<h3 style="margin:22px 0 12px">${PHASE[g]}</h3><div class="grid g3">${ss.map(sessionCard).join('')}</div>`;
  }).join('')}`;
}
function sessionCard(s){
  const n = DB.sellingItems.filter(x=>x.session_id===s.session_id).length;
  const ph = sessPhase(s);
  return `<a class="item-card" href="#/session/${s.session_id}">
    <div class="top"><span class="name">${esc(s.title)}</span><span class="tag ${ph==='ended'?'dim':''}">${PHASE[ph]}</span></div>
    <div class="meta">🏛 ${esc(usr(s.authority_id).user_name)}（${esc(authBld(s.authority_id).name)}）</div>
    <div class="meta">🕒 ${fmt(s.start_time)} – ${fmt(s.end_time)}</div>
    <div class="meta">📦 ${n} 件商品</div>
  </a>`;
}
function pageSession(id){
  const s = sess(id);
  if(!s) return `<div class="empty">找不到場次</div>`;
  const ph = sessPhase(s);
  // 已在其他場次被預約 / 售出的物品要隱藏
  const list = DB.sellingItems.filter(x=>x.session_id===id).filter(x=>{
    const active = DB.sales.find(sa=>sa.item_id===x.item_id && ['pending_payment','completed'].includes(sa.status));
    return !active || active.session_id===id;
  });
  return `
  <div class="crumb"><a href="#/sessions">拍賣會列表</a> / ${esc(s.session_id)}</div>
  <div class="page-head"><div><h2>${esc(s.title)}</h2><p>${esc(usr(s.authority_id).user_name)}・${fmt(s.start_time)} – ${fmt(s.end_time)}</p></div><span class="tag">${PHASE[ph]}</span></div>
  ${ph==='upcoming'?`<div class="notice" style="margin-bottom:16px">⏰ 本場次將於 <b>${fmt(s.start_time)}</b> 開放預約，開始前僅能瀏覽商品。</div>`:''}
  ${ph==='ended'?`<div class="notice" style="margin-bottom:16px">本場次已結束。已成立的預約仍可在付款期限內完成交易。</div>`:''}
  ${state.role==='guest' && ph==='live'?`<div class="notice" style="margin-bottom:16px"><a href="#/login">登入 Member 帳號</a>後才能預約購買。</div>`:''}
  <div class="grid g4">${list.map(x=>{
    const it = item(x.item_id);
    const sale = DB.sales.find(sa=>sa.item_id===x.item_id && sa.session_id===id && ['pending_payment','completed'].includes(sa.status));
    const canBuy = ph==='live' && it.current_status==='selling' && state.role==='member';
    const label = sale ? (sale.status==='completed'?'已售出':'已被預約') : ph==='upcoming' ? '尚未開賣' : ph==='ended' ? '場次已結束' : it.current_status!=='selling' ? '不可預約' : state.role!=='member' ? '登入後預約' : '立即預約';
    return `<div class="card" style="border-left:5px solid var(--accent);display:flex;flex-direction:column;gap:8px">
      <div class="photo">${x.photo_url?`<img src="${esc(x.photo_url)}" alt="">`:ico(typ(it.type_id))}</div>
      <b>${esc(x.selling_name)}</b>
      <span class="muted small">${esc(it.description||'')}</span>
      <div class="row"><span class="price">NT$ ${x.price}</span><span class="spacer"></span><a class="small" href="#/item/${it.item_id}">物品資訊</a></div>
      <button class="btn ${canBuy?'primary':''}" ${canBuy?`data-reserve="${x.item_id}"`:'disabled'}>${label}</button>
    </div>`;
  }).join('') || '<div class="empty">此場次尚無商品</div>'}</div>`;
}
bind.session = (q, id) => {
  document.querySelectorAll('[data-reserve]').forEach(b=>b.onclick=()=>{
    const it = item(b.dataset.reserve), x = DB.sellingItems.find(s=>s.item_id===it.item_id && s.session_id===id);
    modal('確認預約購買', `<p><b>${esc(x.selling_name)}</b>　NT$ ${x.price}</p>
      <p class="muted small">預約成立後物品將為你保留，請於 <b>${fmt(new Date(NOW.getTime()+7*DAY))}</b> 前至「${esc(usr(sess(id).authority_id).user_name)}」完成付款與取貨，逾期將自動取消。</p>`, ()=>{
      if(it.current_status!=='selling'){ toast('手腳慢了一步，此物品已被預約'); return; }
      DB.sales.push({sale_id:nextId(DB.sales,'sale_id','SA'), item_id:it.item_id, session_id:id, buyer_user_id:meId(), order_time:tick().toISOString(), pickup_time:null, status:'pending_payment'});
      setStatus(it,'pending_payment');
      toast('預約成功！可在「我的預約與交易」查看');
    }, '確認預約');
  });
};

/* ---------------- 登入（示範）：選擇示範帳號後進入對應角色頁面 ---------------- */
function pageLogin(){
  const acct = [
    ['U001', '一般使用者', '查詢失物、建立失物追蹤、預約拍賣品', 'member.html#/'],
    ['A01',  '官方機構',   '登記拾獲物、處理領回、管理拍賣場次', 'authority.html#/a/dash'],
    ['U900', '系統管理者', '管理使用者、建築物、物品類別與規則', 'admin.html#/ad/dash'],
  ];
  return `
  <div class="login-wrap">
    <div class="page-head"><div><h2>登入</h2><p>示範環境：選擇一個帳號登入。</p></div></div>
    <div class="login-list">${acct.map(([id,role,desc,href])=>{ const u = usr(id);
      return `<a class="login-card" href="${href}"><span class="uavatar lg">${esc(u.user_name.slice(0,1))}</span>
        <span class="login-info"><b>${esc(u.user_name)}</b><span class="muted small">${role}・${esc(u.email)}</span><span class="small">${desc}</span></span>
        <span class="login-go" aria-hidden="true">→</span></a>`; }).join('')}</div>
  </div>`;
}
