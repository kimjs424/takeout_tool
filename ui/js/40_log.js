/* ---------- 기록 · 복원 ---------- */
let logs=[],lf="all",lim=100,lastF=[];
const isMv=a=>a==="json 이동"||a==="폴더 이동"||a==="복원 · 삭제대기";
const isDt=a=>a==="날짜 변경";
const REST=e=>e.ok&&!e.restored&&!e.purged&&(isMv(e.action)||isDt(e.action)||e.action==="json 복사"||e.action.startsWith("삭제("));
const lcls=a=>isMv(a)?"b-mv":a==="json 복사"?"b-cp":a.startsWith("삭제")?"b-tr":"b-ho";
async function loadTrash(){
  const [t,bk]=await Promise.all([j("/api/trash"),j("/api/backup")]);
  let h=t.windows
   ?`<h3>🗑 삭제 방식</h3><div class="sub">현재 Windows 휴지통을 사용 중입니다. 삭제한 파일은 휴지통에서 직접 복원하세요.</div>`
   :`<h3>🗑 삭제 대기함</h3>
     <div style="display:flex;gap:14px;align-items:center;flex-wrap:wrap">
      <div><b style="font-size:22px">${t.count.toLocaleString()}</b> 개 파일 · <b>${fmt(t.size)}</b>
       <div class="path">${esc(t.path)}</div></div><span class="grow"></span>
      <button class="btn primary" ${t.count?"":"disabled"} onclick="openTrashReview()">🔍 검토 · 복원 · 비우기</button></div>
     <div class="sub" style="margin-top:8px">삭제한 사진·json 은 먼저 이곳으로 옮겨집니다. 정리가 끝나고 확신이 들면 비우세요. 비운 뒤에는 복원할 수 없습니다. (비우기 직전에는 기록·설정을 자동 백업합니다)</div>`;
  if(!t.windows&&t.log_empty&&t.count>0)h+=`<div class="warnbox">⚠ <b>작업 기록이 비어 있는데 삭제 대기함에 파일이 ${t.count.toLocaleString()}개 있습니다.</b><br>
     예전 폴더에서 쓰다가 새 폴더로 옮겨 실행하셨다면, 예전 폴더의 <code>takeout_action_log.jsonl</code> 을 이 프로그램 폴더(<code>${esc(t.base)}</code>)에 복사한 뒤 프로그램을 껐다 켜세요.
     ${t.recoverable?"":"아래 '기록 복구'가 가능하면 그것으로도 되살릴 수 있습니다."}
     ${bk.items.length?`<br>자동 백업 ${bk.items.length}개가 있습니다 — 아래 [🛟 자동 백업]에서 확인하세요. <b>기록을 확인하기 전에는 비우기를 누르지 마세요.</b>`:"<br><b>기록을 확인하기 전에는 비우기를 누르지 마세요.</b>"}</div>`;
  if(!t.windows&&t.recoverable>0)h+=`<div class="warnbox ok">🧩 작업 기록에는 없지만 삭제 대기함의 <b>원위치 장부</b>로 원래 위치를 아는 파일이 <b>${t.recoverable.toLocaleString()}개</b> 있습니다.
     <button class="btn primary needs-idle" onclick="doRebuild(${t.recoverable})">🧩 기록 복구</button> <span class="sub">(복구하면 [작업 묶음]에서 복원할 수 있습니다)</span></div>`;
  if(!t.windows&&t.unknown>0)h+=`<div class="sub" style="margin-top:8px">ℹ 원래 위치를 알 수 없는 파일 ${t.unknown.toLocaleString()}개 — 원위치 장부가 생기기 전(이전 버전)에 삭제됐고 작업 기록에도 없는 파일입니다. 직접 확인해서 살릴 것만 꺼내 쓰세요.</div>`;
  h+=`<h3 style="margin-top:16px">🛟 자동 백업</h3><div class="sub">작업 기록·설정(+사진뷰어 색인)을 <code>${esc(bk.dir)}</code> 에 자동 백업합니다 (켤 때 · 12시간마다 · 삭제 대기함 비우기 직전).
     ${bk.items.length?`마지막 <b>${esc(bk.items[0].ts)}</b> · ${bk.items.length}개 보관`:"아직 백업이 없습니다."}
     <button class="btn sm" onclick="doBackupNow()">지금 백업</button></div>`;
  if(bk.items.length)h+=`<div class="sub" style="margin-top:6px">${bk.items.slice(0,5).map(x=>`${esc(x.ts)} · ${esc(x.why)} · ${fmt(x.size)}`).join("<br>")}<br>
     복구하려면 프로그램을 끈 뒤, 백업 폴더 안의 <code>takeout_action_log.jsonl</code> 등을 프로그램 폴더에 복사하세요.</div>`;
  $("tinfo").innerHTML=h;
}
async function doBackupNow(){const r=await post("/api/backup/now");toast(r.ok?"백업했습니다.":"백업할 파일이 없습니다.");loadTrash()}
async function doRebuild(n){
  if(!await ask("기록 복구",`삭제 대기함의 원위치 장부를 읽어 작업 기록에 <b>${n.toLocaleString()}건</b>을 추가합니다. 파일은 옮기지 않습니다.`,"복구"))return;
  const r=await post("/api/trash/rebuild");if(!r.ok)toast("다른 작업이 진행 중입니다.");pollJob()}
let batches=[],lbatch="",bshow=30;
async function loadLog(){
  [batches,logs]=await Promise.all([j("/api/batches"),j("/api/log"+(lbatch?"?batch="+q(lbatch):""))]);
  renderLog()}
function showBatch(id){lbatch=id;lf="all";lim=OPT.ui_log_step;loadLog()}
function renderLog(){
  const bl=batches.slice(0,bshow);
  $("batches").innerHTML=bl.length?bl.map(b=>`<div class="brow"><div><b>${esc(tt(b.label))}</b> <span class="sub">${esc(b.ts)}</span></div>
     <div class="sub">${b.leg?`이전 로그 ${b.leg}건 (복원 불가 · 참고용)`:`이동 ${b.mv} · 복사 ${b.cp} · 삭제 ${b.dl}`}${b.fail?` · <span style="color:var(--red)">실패 ${b.fail}</span>`:""}</div>
     <span class="grow"></span>
     <button class="btn sm" onclick='showBatch("${b.id}")'>🔍 항목 보기</button>
     ${b.rest?`<button class="btn sm needs-idle" onclick='doRestoreBatch("${b.id}",${b.rest})'>↩ 전체 복원 (${b.rest})</button>`:`<span class="sub">복원할 항목 없음 (이미 복원했거나 기록만 남은 묶음)</span>`}</div>`).join("")
     +(batches.length>bshow?`<button class="btn more" onclick="bshow+=30;renderLog()">작업 묶음 더 보기 (${batches.length-bshow}개 남음)</button>`:"")
    :`<div class="empty">아직 기록이 없습니다.</div>`;
  $("lbf").innerHTML=lbatch?`<span class="badge b-mv">묶음 ${esc(lbatch)} 만 보는 중</span> <button class="btn sm" onclick="showBatch('')">✕ 해제</button>`:"";
  const c={all:logs.length,mv:0,cp:0,del:0,rs:0,old:0,fail:0};
  logs.forEach(e=>{if(e.legacy)c.old++;if(isMv(e.action))c.mv++;else if(e.action==="json 복사")c.cp++;else if(e.action.startsWith("삭제"))c.del++;else if(e.action.startsWith("복원"))c.rs++;if(!e.ok)c.fail++});
  $("lchips").innerHTML=[["all","전체"],["mv","이동"],["cp","복사"],["del","삭제"],["rs","복원 기록"],["old","이전 로그"],["fail","실패"]]
    .map(x=>`<button class="chip ${lf===x[0]?"on":""}" onclick="lfil('${x[0]}')">${x[1]}<b>${c[x[0]]}</b></button>`).join("");
  const t=$("lq").value.toLowerCase();
  const f=logs.filter(e=>(lf==="all"||(lf==="mv"&&isMv(e.action))||(lf==="cp"&&e.action==="json 복사")||(lf==="del"&&e.action.startsWith("삭제"))||(lf==="rs"&&e.action.startsWith("복원"))||(lf==="old"&&e.legacy)||(lf==="fail"&&!e.ok))
    &&(!t||(e.src+e.dst+e.trash).toLowerCase().includes(t)));
  lastF=f;$("lrn").textContent=f.filter(REST).length;
  $("llist").innerHTML=f.length?f.slice(0,lim).map(e=>`<div class="lrow">
    <span class="badge ${lcls(e.action)}">${esc(tt(e.action))}</span>
    <div class="main"><div class="name">${esc(base(e.src||e.dst))}</div>
     <div class="path">${esc(e.src)}${e.dst?" → "+esc(e.dst):""}${e.trash&&!e.trash.startsWith("(")?" → 삭제 대기함":""}</div>
     ${(!e.ok||e.msg)?`<div class="path" style="color:${e.ok?"var(--sub)":"var(--red)"}">${esc(e.msg)}</div>`:""}</div>
    <div class="when">${esc(e.ts)}</div>
    <div style="min-width:84px;text-align:right">${e.restored?'<span class="badge b-ok">복원됨</span>':e.purged?'<span class="badge">영구삭제</span>'
      :REST(e)?`<button class="btn sm needs-idle" onclick='doRestore(["${e.id}"],"이 항목")'>↩ 복원</button>`:""}</div></div>`).join("")
    +(f.length>lim?`<button class="btn more" onclick="lim+=OPT.ui_log_step*2;renderLog()">더 보기 (${f.length-lim}건 남음)</button>`:"")
    :`<div class="empty">표시할 기록이 없습니다.</div>`;
}
function lfil(k){lf=k;lim=OPT.ui_log_step;renderLog()}
function restoreFiltered(){
  const ids=lastF.filter(REST).map(e=>e.id);
  if(!ids.length)return toast("복원할 항목이 없습니다. 위의 필터(이동·삭제 등)나 검색으로 목록을 좁혀 보세요.");
  doRestore(ids,"지금 보이는 목록")}
async function doRestore(ids,what){
  const ok=await ask("복원할까요?",`<div>${esc(what)}의 <b>${ids.length}</b>건을 원래 상태로 되돌립니다.</div>
   <ul><li>이동한 json → 원래 폴더로</li><li>복사한 json → 복사본 제거</li><li>삭제한 파일 → 원래 위치로</li></ul>`,"복원");
  if(!ok)return;const r=await post("/api/restore",{ids});if(!r.ok)toast("다른 작업이 진행 중입니다.");pollJob()}
async function doRestoreBatch(id,n){
  const ok=await ask("이 작업 묶음을 복원할까요?",`<div><b>${n.toLocaleString()}</b>건을 원래 상태로 되돌립니다.</div>
   <ul><li>이동한 파일 → 원래 위치로</li><li>복사한 json → 복사본 제거</li><li>삭제한 파일 → 원래 위치로</li></ul>`,"복원");
  if(!ok)return;const r=await post("/api/restore",{batch:id});if(!r.ok)toast("다른 작업이 진행 중입니다.");pollJob()}
async function doPurge(n){
  const ok=await ask("삭제 대기함을 비울까요?",`<div><b>${n.toLocaleString()}</b>개 파일이 <b>영구 삭제</b>됩니다.</div>
   <div class="sub" style="margin-top:8px">이후에는 복원할 수 없습니다.</div>`,"영구 삭제",true);
  if(!ok)return;const r=await post("/api/purge");if(!r.ok)toast("다른 작업이 진행 중입니다.");pollJob()}

