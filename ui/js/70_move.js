/* ---------- 폴더 이동 ---------- */
let mvm="parent",mvDone=false;
function mvMode(m){mvm=m;$("mmp").classList.toggle("on",m==="parent");$("mms").classList.toggle("on",m==="single");$("mmu").classList.toggle("on",m==="undated");
  $("mvhelp").textContent=m==="parent"
   ?"출발·도착 '상위 폴더'를 고르면, 그 안의 하위 폴더 이름에 들어 있는 연도(예: 2010년의 사진 ↔ Photos from 2010)끼리 자동으로 짝을 맞춥니다."
   :m==="undated"
   ?"출발 폴더 안에서 이름에 연도가 없는 폴더의 사진을, 사진의 날짜(① 촬영 ② 수정 ③ 만든 순서)에서 나온 연도의 폴더로 나눠 옮깁니다. 도착은 연도 폴더들이 들어 있는 상위 폴더입니다. 이름에 연도가 있는 폴더의 사진은 건드리지 않습니다."
   :"출발 폴더 하나의 파일을 도착 폴더 하나로 옮깁니다. 연도와 상관없이 고른 두 폴더끼리 이동합니다.";
  $("mvcreatew").style.display=m==="single"?"none":"";$("mvbasesw").style.display=m==="undated"?"":"none"}
function mvDefaults(){
  if(!$("mvjson")||!oSch.length)return;
  const sel=(id,k)=>{const it=oSch.find(x=>x.key===k);if(it)$(id).innerHTML=it.options.map(o=>`<option value="${esc(o)}" ${o===OPT[k]?"selected":""}>${esc(tt(o))}</option>`).join("")};
  sel("mvsame","move_same");sel("mvdiff","move_diff");
  $("mvjson").checked=!!OPT.move_json;$("mvrec").checked=!!OPT.move_recursive;$("mvcreate").checked=!!OPT.move_create;
}
function mvSwap(){const a=$("mvsrc").value;$("mvsrc").value=$("mvdst").value;$("mvdst").value=a}
async function mvPreview(){
  const bases=["taken","mtime","ctime"].filter((_,i)=>$("mvb"+(i+1)).checked);
  const r=await post("/api/move/plan",{mode:mvm,bases,src:$("mvsrc").value,dst:$("mvdst").value,json:$("mvjson").checked,
    recursive:$("mvrec").checked,create:$("mvcreate").checked,same:$("mvsame").value,diff:$("mvdiff").value});
  if(!r.ok)return toast(r.error||"계획을 만들지 못했습니다.");pollJob()}
async function loadMove(first){
  const d=await j("/api/move/plan");
  if(first&&d.last){if(!$("mvsrc").value)$("mvsrc").value=d.last.src||"";if(!$("mvdst").value)$("mvdst").value=d.last.dst||"";
    if(!mvDone){mvMode(["single","undated"].includes(d.last.mode)?d.last.mode:"parent");mvDone=true}}
  if(!mvDone){mvMode("parent");mvDone=true}
  const ps=d.pairs;$("mvres").style.display=ps.length?"":"none";if(!ps.length)return;
  $("mvlist").innerHTML=ps.map(p=>{
    const ok=p.status==="ok",done=p.status==="done",have=p.move+p.numbered+p.trash>0;
    const stat=ok?`📦 이동 <b>${p.move.toLocaleString()}</b>장`+(p.jsons?` (+json ${p.jsons.toLocaleString()})`:"")+` · 약 ${fmt(p.bytes)}`
        +(p.numbered?` · 이름 바꿔 이동 <b>${p.numbered.toLocaleString()}</b>`:"")+(p.same-p.trash?` · 같은 내용 건너뜀 ${(p.same-p.trash).toLocaleString()}`:"")
        +(p.trash?` · 같은 내용 원본 삭제 대기함 ${p.trash.toLocaleString()}`:"")+(p.conflict?` · 이름 겹쳐 건너뜀 ${p.conflict.toLocaleString()}`:"")
        :`<span style="color:var(--${done?"green":"sub"})">${esc(done?"✔ 이동 완료":p.note)}</span>`;
    return `<div class="mvr"><input type="checkbox" class="mvck" data-i="${p.i}" ${ok&&have?"checked":"disabled"}>
     <div class="grow"><div><b>${esc(p.label)}</b> ${ok&&p.note?`<span class="badge b-ho">${esc(p.note)}</span>`:""}</div>
     <div class="path" style="font-size:12px">${esc(p.src||"(없음)")} → ${esc(p.dst||"(없음)")}</div>
     <div class="mvs">${stat}</div><div id="mvd${p.i}"></div></div>
     ${ok?`<button class="btn sm" onclick="mvDetail(${p.i})">자세히</button>`:""}</div>`}).join("");
  mvSum()}
function mvSum(){const n=document.querySelectorAll(".mvck:checked").length;$("mvsum").textContent=n?`${n}개 선택됨`:""}
document.addEventListener("change",e=>{if(e.target.classList&&e.target.classList.contains("mvck"))mvSum()});
async function mvDetail(i){
  const box=$("mvd"+i);if(box.innerHTML){box.innerHTML="";return}
  const d=await j("/api/move/rows?i="+i);
  box.innerHTML=d.rows.length?`<div class="mvd">${d.rows.map(r=>`<div><b>${esc(r.kind)} · ${esc(r.action)}</b><br>${esc(r.src)}${r.dst?"<br>→ "+esc(r.dst):""}</div>`).join("")}</div>
    <div class="sub">(이름이 겹쳐 처리가 달라지는 항목 위주로 최대 300건 표시 · 그냥 '이동'인 파일은 생략)</div>`
    :`<div class="sub">특별히 확인할 항목이 없습니다. 모두 그냥 이동합니다.</div>`}
async function mvApply(){
  const idx=[...document.querySelectorAll(".mvck:checked")].map(e=>+e.dataset.i);
  if(!idx.length)return toast("이동할 항목을 선택하세요.");
  const d=await j("/api/move/plan"),sel=d.pairs.filter(p=>idx.includes(p.i));
  const mv=sel.reduce((a,p)=>a+p.move+p.numbered,0),tr=sel.reduce((a,p)=>a+p.trash,0),by=sel.reduce((a,p)=>a+p.bytes,0);
  const ok=await ask("선택한 항목을 이동할까요?",
   `<ul><li>${sel.length}개 (${esc(sel.slice(0,6).map(p=>p.label).join(", "))}${sel.length>6?" …":""})</li><li>사진 <b>${mv.toLocaleString()}</b>장 이동 (약 ${fmt(by)}) · json 포함</li>
    ${tr?`<li>같은 내용인 원본 <b>${tr.toLocaleString()}</b>장은 삭제 대기함으로 이동</li>`:""}</ul>
    <div class="sub">덮어쓰지 않으며, 작업 기록에 남아 [작업기록·복원]에서 되돌릴 수 있습니다. 다른 드라이브로 옮기면 시간이 걸립니다.</div>`,"이동");
  if(!ok)return;
  const r=await post("/api/move/apply",{pairs:idx});if(!r.ok)toast(r.error||"시작하지 못했습니다.");pollJob()}

