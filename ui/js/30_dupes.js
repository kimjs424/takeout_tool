/* ---------- 중복 사진 ---------- */
let dmeta={};let groups=[],byId={},dk="",dp=0,thr=0,thk="exact";let GS=20;
function setTh(k){thk=k;thr=k==="loose"?OPT.dup_loose:k==="strict"?OPT.dup_strict:0;
  $("thx").classList.toggle("on",k==="exact");$("th7").classList.toggle("on",k==="loose");$("th3").classList.toggle("on",k==="strict")}
async function dScan(){
  const r=await post("/api/dupes/start",{threshold:thr,mode:thk==="exact"?"exact":"similar"});
  if(r.error==="pillow")return toast("pillow 설치가 필요합니다:  py -m pip install pillow");
  if(!r.ok)toast("다른 작업이 진행 중입니다.");pollJob()}
async function loadGroups(keep){
  dmeta=await j("/api/dupes/info").catch(()=>({}));
  const gs=(await j("/api/dupes/groups")).map(g=>({...g,members:g.members.filter(m=>m.status!=="삭제됨")})).filter(g=>g.members.length>1);const old={};Object.values(byId).forEach(m=>old[m.id]=m.checked);
  groups=gs;byId={};
  gs.forEach(g=>g.members.forEach(m=>{byId[m.id]=m;
    m.checked=(keep&&(m.id in old))?(old[m.id]&&!m.status):(g.kind==="완전 동일"&&!m.keep&&!m.status)}));
  if(!keep)dp=0;renderDup();loadFolders(false);
}
function dfil(k){dk=k;dp=0;renderDup()}
function dfiltered(){const t=$("dq").value.toLowerCase();
  return groups.filter(g=>(!dk||g.kind===dk)&&(!t||g.members.some(m=>m.path.toLowerCase().includes(t))))}
function renderDup(){
  const ex=groups.filter(g=>g.kind==="완전 동일").length,sm=groups.length-ex;
  $("dchips").innerHTML=[["","전체",groups.length],["완전 동일","완전 동일",ex],["비슷한 사진","비슷한 사진",sm]]
    .map(c=>`<button class="chip ${dk===c[0]?"on":""}" onclick="dfil('${c[0]}')">${c[1]}<b>${c[2]}</b></button>`).join("");
  const f=dfiltered(),tot=Math.max(1,Math.ceil(f.length/GS));if(dp>=tot)dp=tot-1;
  const pg=`<button class="btn sm" onclick="dpg(-1)" ${dp?"":"disabled"}>◀ 이전</button> <b>${dp+1}</b> / ${tot} <button class="btn sm" onclick="dpg(1)" ${dp<tot-1?"":"disabled"}>다음 ▶</button> <span class="sub">(${f.length}그룹)</span>`;
  $("dpg").innerHTML=pg;$("dpg2").innerHTML=f.length?pg:"";
  $("dlist").innerHTML=f.length?f.slice(dp*GS,(dp+1)*GS).map(g=>`
   <div class="grp"><div class="gh"><b>그룹 ${g.id+1}</b>
     <span class="badge ${g.kind==="완전 동일"?"b-tr":"b-ho"}">${g.kind}</span><span class="sub">${g.members.length}장</span>
     <span class="grow"></span>
     <button class="btn sm needs-idle" onclick="grec(${g.id})">⭐ 추천대로</button>
     <button class="btn sm needs-idle" onclick="gclr(${g.id})">모두 유지</button></div>
    <div class="tiles">${g.members.map(m=>`
     <div class="tile ${m.keep?"keep":""} ${m.checked?"del":""} ${m.status?"done":""}">
      <div class="timg" data-p="${esc(m.path)}" onclick="lbp(this)"><img loading="lazy" src="${EB}/thumb?path=${q(m.path)}&s=420">${m.keep?'<span class="rib">★ 추천 유지</span>':""}</div>
      <div class="nm">${esc(m.name)}</div>
      <div class="inf"><b>${m.w}×${m.h}</b> · ${fmt(m.size)}</div>
      <div class="inf">${esc(m.taken||"")}</div>
      <div class="pth" title="${esc(m.dir)}">${esc(m.dir)}</div>
      <div class="inf"><span class="badge ${m.json?"b-ok":"b-no"}">json ${m.json?"있음":"없음"}</span></div>
      ${m.status?`<div class="stt">${esc(m.status)}</div>`
        :`<button class="pick ${m.checked?"x":(m.keep?"k":"")} needs-idle" onclick="dtog(${m.id})">${m.checked?"🗑 삭제 선택됨":(m.keep?"✔ 유지":"유지")}</button>`}
     </div>`).join("")}</div></div>`).join("")
    :`<div class="empty">${groups.length?"조건에 맞는 그룹이 없습니다.":"'검사 시작'을 눌러 중복 사진을 찾아보세요."}</div>`;
  const mb=$("dmore");mb.style.display=dmeta.pending>0?"":"none";
  if(dmeta.pending>0)mb.textContent=`➕ 다음 ${Math.min(dmeta.limit||dmeta.pending,dmeta.pending).toLocaleString()}그룹 불러오기 (남은 ${dmeta.pending.toLocaleString()})`;
  const s=Object.values(byId).filter(m=>m.checked&&!m.status);
  $("dcnt").textContent=s.length;$("dfree").textContent=fmt(s.reduce((a,m)=>a+m.size,0));
  $("dsum").textContent=groups.length?`총 ${groups.length}그룹${dmeta.pending?` (아직 안 만든 그룹 ${dmeta.pending.toLocaleString()}개)`:""}${dmeta.saved_at?` · 검사 ${dmeta.saved_at}${dmeta.threshold!=null?` (기준 ${dmeta.threshold})`:""}`:""} · 사진을 클릭하면 크게 볼 수 있어요. 초록 테두리가 추천 유지, 빨간 테두리가 삭제 선택입니다.`:"";
}
async function dMore(){const r=await post("/api/dupes/more",{});if(!r.ok)toast(r.error||"다른 작업이 진행 중입니다.");pollJob()}
function dpg(d){dp=Math.max(0,dp+d);renderDup();window.scrollTo({top:0,behavior:"smooth"})}
/* 폴더 우선순위 */
let dfold=[],fdirty=false;
async function loadFolders(def){
  const d=await j("/api/dupes/folders"+(def?"?default=1":""));let fs=d.folders;
  if(!def&&fdirty){const pos={};dfold.forEach((f,i)=>pos[f.dir]=i);fs=fs.slice().sort((a,b)=>(pos[a.dir]??1e9)-(pos[b.dir]??1e9))}
  else fdirty=!!def;
  dfold=fs;renderFolders()}
function renderFolders(){
  const t=$("dfq").value.toLowerCase(),all=dfold.map((f,i)=>({f,i})).filter(x=>!t||x.f.rel.toLowerCase().includes(t)),cap=500;
  $("dfn").textContent=dfold.length?`폴더 ${dfold.length}개`+(all.length>cap?` · 검색 결과 ${all.length}개 중 ${cap}개만 표시`:""):"";
  $("dflist").innerHTML=all.length?all.slice(0,cap).map(({f,i})=>`<div class="frow">
    <input class="inp fno" value="${i+1}" onchange="fMove(${i},(parseInt(this.value)||1)-1)" title="이 폴더의 순서 번호">
    <div class="path" title="${esc(f.dir)}">📁 ${esc(f.rel)}</div><span class="badge">사진 ${f.n}장</span>
    <button class="btn sm" onclick="fMove(${i},0)" ${i?"":"disabled"} title="맨 위로">⤒</button>
    <button class="btn sm" onclick="fMove(${i},${i-1})" ${i?"":"disabled"}>▲</button>
    <button class="btn sm" onclick="fMove(${i},${i+1})" ${i<dfold.length-1?"":"disabled"}>▼</button>
    <button class="btn sm" onclick="fMove(${i},${dfold.length-1})" ${i<dfold.length-1?"":"disabled"} title="맨 아래로">⤓</button></div>`).join("")
    :`<div class="empty" style="padding:24px">${dfold.length?"검색 결과가 없습니다.":"중복 검사를 하면 중복이 발견된 폴더가 여기에 나타납니다."}</div>`}
function fMove(i,k){k=Math.max(0,Math.min(dfold.length-1,k));if(k===i){renderFolders();return}
  const [f]=dfold.splice(i,1);dfold.splice(k,0,f);fdirty=true;renderFolders()}
function fSortName(){dfold.sort((a,b)=>a.rel.localeCompare(b.rel,"ko"));fdirty=true;renderFolders()}
async function dFolderApply(select){
  if(!dfold.length)return toast("먼저 중복 검사를 해서 폴더 목록을 만들어 주세요.");
  const r=await post("/api/dupes/folder-order",{order:dfold.map(f=>f.dir)});
  if(!r.ok)return toast(r.error||"저장하지 못했습니다.");
  fdirty=false;await loadGroups(true);
  if(!select)return toast("폴더 순서를 저장했습니다. 각 그룹의 '추천 유지'가 이 순서로 바뀌었습니다.");
  const [n,g,t]=dBatchPick();
  toast(n?`폴더 순서대로 ${g}그룹에서 ${n}장을 삭제 대상으로 선택했습니다 (남은 그룹 ${t-g}개). 확인 후 [선택 삭제]를 눌러 주세요.`:"삭제 대상으로 선택할 사진이 없습니다.")}
function dtog(id){const m=byId[id];if(m&&!m.status){m.checked=!m.checked;renderDup()}}
function grec(id){groups.find(g=>g.id===id).members.forEach(m=>{if(!m.status)m.checked=!m.keep});renderDup()}
function gclr(id){groups.find(g=>g.id===id).members.forEach(m=>m.checked=false);renderDup()}
function dBatchPick(){ /* 현재 목록의 앞 N그룹에서 '유지 1장 빼고' 삭제 선택. 0이면 목록 전체 */
  const n=OPT.dup_batch||0,f=dfiltered(),gs=n>0?f.slice(0,n):f;
  if(n>0)Object.values(byId).forEach(m=>m.checked=false);
  let c=0;gs.forEach(g=>g.members.forEach(m=>{if(!m.status){m.checked=!m.keep;if(m.checked)c++}}));
  dp=0;renderDup();return [c,gs.length,f.length]}
function dRecAll(){const [c,g,t]=dBatchPick();
  toast(c?`${g}그룹에서 ${c}장을 삭제 대상으로 선택했습니다 (남은 그룹 ${t-g}개). 확인 후 [선택 삭제]를 눌러 주세요.`:"선택할 사진이 없습니다.")}
function dClrAll(){Object.values(byId).forEach(m=>m.checked=false);renderDup()}
async function dApply(){
  const sel=Object.values(byId).filter(m=>m.checked&&!m.status);
  if(!sel.length)return toast("선택된 사진이 없습니다.");
  /* 한 그룹의 사진이 전부 삭제로 선택된 경우: 막지 않고 경고 후 '그래도 삭제'를 확인받음 */
  const allG=groups.filter(g=>{const live=g.members.filter(m=>!m.status);return live.length&&live.every(m=>m.checked)});
  const tot=sel.reduce((a,m)=>a+m.size,0);
  let ok;
  if(allG.length){
    const ex=allG.slice(0,8).map(g=>"그룹 "+(g.id+1)).join(", ")+(allG.length>8?` 외 ${allG.length-8}개`:"");
    ok=await ask("⚠ 한 장도 남기지 않는 그룹이 있습니다",
     `<ul><li>해당 그룹 <b>${allG.length}</b>개 (${ex})</li>
      <li>이 그룹들은 <b>사진이 전부 삭제</b>되어 같은 사진이 하나도 남지 않습니다.</li>
      <li>삭제 대상은 모두 <b>${sel.length}</b>장 (약 ${fmt(tot)}) · 연결된 json 도 함께 정리</li></ul>
      <div class="sub">영구 삭제가 아니라 <b>삭제 대기함</b>로 이동하며, '작업기록·복원' 탭에서 되돌릴 수 있습니다. 그래도 삭제할까요?</div>`,"그래도 삭제",true);
  }else{
    ok=await ask("선택한 사진을 삭제할까요?",
     `<ul><li>사진 <b>${sel.length}</b>장 (약 ${fmt(tot)})</li><li>연결된 json 도 함께 정리</li></ul>
      <div class="sub">영구 삭제가 아니라 <b>삭제 대기함</b>로 이동하며, '작업기록·복원' 탭에서 되돌릴 수 있습니다.</div>`,"삭제",true);
  }
  if(!ok)return;
  const r=await post("/api/dupes/apply",{ids:sel.map(m=>m.id),allow_all:allG.length>0});if(!r.ok)toast("다른 작업이 진행 중입니다.");pollJob();
}

