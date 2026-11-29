/* ---------- 사진·json 정리 ---------- */
let plan=[],pf="",pp=0;let PS=40;
const isDup=a=>a.startsWith("json 중복(");
const isChk=a=>a.startsWith("json 중복(정보");
const ACT=r=>r.action==="json 이동"||r.action==="json 복사"||r.action.startsWith("휴지통")||isDup(r.action);
const bcls=a=>a==="json 이동"?"b-mv":a==="json 복사"?"b-cp":a.startsWith("휴지통")||isDup(a)?"b-tr":"b-ho";
async function loadPlan(keep){
  const rows=(await j("/api/plan")).filter(r=>r.status!=="완료");const old={};plan.forEach(r=>old[r.id]=r.checked);
  plan=rows.map(r=>({...r,checked:(keep&&(r.id in old))?(old[r.id]&&!r.status):(ACT(r)&&!r.status&&!isChk(r.action))}));
  if(!keep)pp=0;renderPlan();
}
function pfil(a){pf=a;pp=0;renderPlan()}
function pfiltered(){const t=$("pq").value.toLowerCase();
  return plan.filter(r=>(!pf||r.action===pf)&&(!t||(r.image+r.json+r.title).toLowerCase().includes(t)))}
function renderPlan(){
  const cnt={};plan.forEach(r=>cnt[r.action]=(cnt[r.action]||0)+1);
  const mv=cnt["json 이동"]||0,cp=cnt["json 복사"]||0,tr=cnt["휴지통(예정)"]||0,dj=cnt["json 중복(삭제 예정)"]||0,dk=cnt["json 중복(정보가 다름·확인)"]||0;
  const other=plan.length-mv-cp-tr-dj-dk;
  $("pstats").innerHTML=
   `<div class="stat mv" onclick="pfil('json 이동')"><div class="n">${mv}</div><div class="l">📦 json 이동</div></div>
    <div class="stat cp" onclick="pfil('json 복사')"><div class="n">${cp}</div><div class="l">📄 json 복사</div></div>
    <div class="stat tr" onclick="pfil('휴지통(예정)')"><div class="n">${tr}</div><div class="l">🗑 삭제 예정 json</div></div>
    <div class="stat tr" onclick="pfil('json 중복(삭제 예정)')"><div class="n">${dj}</div><div class="l">🗂 같은 사진의 중복 json</div></div>
    <div class="stat ho" onclick="pfil('json 중복(정보가 다름·확인)')"><div class="n">${dk}</div><div class="l">⚠ 정보가 다른 중복 json (직접 선택)</div></div>
    <div class="stat ho" onclick="pfil('')"><div class="n">${other}</div><div class="l">👀 확인 필요·참고</div></div>`;
  const acts=Object.keys(cnt);
  $("pchips").innerHTML=`<button class="chip ${pf?"":"on"}" onclick="pfil('')">전체<b>${plan.length}</b></button>`+
    acts.map(a=>`<button class="chip ${pf===a?"on":""}" data-a="${esc(a)}" onclick="pfil(this.dataset.a)">${esc(a)}<b>${cnt[a]}</b></button>`).join("");
  const f=pfiltered(),tot=Math.max(1,Math.ceil(f.length/PS));if(pp>=tot)pp=tot-1;
  $("ppg").innerHTML=`<button class="btn sm" onclick="ppg(-1)">◀</button> <b>${pp+1}</b> / ${tot} <button class="btn sm" onclick="ppg(1)">▶</button> <span class="sub">(${f.length}건)</span>`;
  $("plist").innerHTML=f.length?f.slice(pp*PS,(pp+1)*PS).map(r=>{
    const main=r.image||r.json,act=ACT(r)&&!r.status;
    const th=r.image?`<div class="th${/\.(mp4|mov|m4v|3gp|avi|mkv|mpg|mpeg|wmv)$/i.test(r.image)?" vid":""}" data-p="${esc(r.image)}" onclick="event.stopPropagation();lbp(this)">${/\.(mp4|mov|m4v|3gp|avi|mkv|mpg|mpeg|wmv)$/i.test(r.image)?"🎞":"🖼"}<img loading="lazy" src="${EB}/thumb?path=${q(r.image)}&s=200" onerror="this.style.display='none'"></div>`
      :`<div class="th">${r.action.startsWith("휴지통")?"🗑":"📄"}</div>`;
    const where=(r.action==="json 이동"||r.action==="json 복사")
      ?`<div class="path">json 위치: ${esc(dir(r.json))}<br>→ 가져갈 곳: ${esc(dir(r.dest))}</div>`:r.action.startsWith("json 중복")?`<div class="path">삭제할 json: <b>${esc(base(r.json))}</b><br>남길 json: ${esc(base(r.dest))}</div>`
      :`<div class="path">${esc(dir(main))}</div>`;
    return `<div class="row ${r.checked?"sel":""} ${r.status?"done":""}" ${act?`onclick="ptog(${r.id})"`:""}>
      <div class="tgl ${act?(r.checked?"on":""):"off"}">✓</div>${th}
      <div class="main"><div class="name">${esc(base(main))}</div>${where}
       <div class="path">${esc(r.title)} ${esc(r.taken)}</div></div>
      <div class="state"><span class="badge ${bcls(r.action)}">${esc(r.action)}</span>${r.status?`<div class="st">${esc(r.status)}</div>`:""}</div></div>`}).join("")
    :`<div class="empty">표시할 항목이 없습니다.</div>`;
  pcnt();
}
function pcnt(){$("pcnt").textContent=plan.filter(r=>r.checked&&ACT(r)&&!r.status).length}
function ptog(id){const r=plan.find(x=>x.id===id);if(r&&ACT(r)&&!r.status){r.checked=!r.checked;renderPlan()}}
function ppg(d){pp=Math.max(0,pp+d);renderPlan()}
function pAll(v){pfiltered().forEach(r=>{if(ACT(r)&&!r.status)r.checked=v});renderPlan()}
async function rescan(){const r=await post("/api/rescan");if(!r.ok)toast("다른 작업이 진행 중입니다.");pollJob()}
async function pApply(){
  const sel=plan.filter(r=>r.checked&&ACT(r)&&!r.status);
  if(!sel.length)return toast("선택된 항목이 없습니다.");
  const mv=sel.filter(r=>r.action==="json 이동").length,cp=sel.filter(r=>r.action==="json 복사").length,dj=sel.filter(r=>isDup(r.action)&&!isChk(r.action)).length,dk=sel.filter(r=>isChk(r.action)).length,tr=sel.length-mv-cp-dj-dk;
  const ok=await ask("선택한 작업을 적용할까요?",
   `<ul><li>json 이동 <b>${mv}</b>건</li><li>json 복사 <b>${cp}</b>건</li><li>같은 사진의 중복 json 삭제(삭제 대기함으로 이동) <b>${dj}</b>건</li><li>정보가 다른 중복 json 삭제(삭제 대기함으로 이동) <b>${dk}</b>건</li><li>사진 없는 json 삭제(삭제 대기함으로 이동) <b>${tr}</b>건</li></ul>
    <div class="sub">모든 작업은 기록되며, '작업기록·복원' 탭에서 되돌릴 수 있습니다.</div>`,"적용",tr+dj+dk>0);
  if(!ok)return;
  const r=await post("/api/apply",{ids:sel.map(r=>r.id)});if(!r.ok)toast("다른 작업이 진행 중입니다.");pollJob();
}

