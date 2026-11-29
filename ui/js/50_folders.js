/* ---------- 폴더설정 ---------- */
let sitems=[],sok=true,fbcur="";
async function loadSettings(){const s=await j("/api/settings");$("sroot").value=s.root;sitems=s.items;sok=s.exists;renderSet()}
async function sPreview(){const v=$("sroot").value.trim();if(!v)return;const s=await j("/api/settings?root="+q(v));sitems=s.items;sok=s.exists;renderSet()}
function renderSet(){
  $("sinfo").innerHTML=sok?"✔ 폴더를 찾았습니다.":'<span style="color:var(--red)">⚠ 폴더를 찾을 수 없습니다. 경로를 확인하거나 [찾아보기]로 선택하세요.</span>';
  $("slist").innerHTML=sitems.length?sitems.map((it,i)=>`<div class="row" style="cursor:default;${it.on?"":"opacity:.6"}">
    <div class="tgl ${it.on?"on":""}" style="cursor:pointer" onclick="sTog(${i})">✓</div>
    <div class="main"><div class="name">${esc(it.name)}</div>${it.exists?"":'<div class="path" style="color:var(--red)">이 폴더 안에 없는 이름입니다 (저장하면 제외됩니다)</div>'}</div>
    <span class="badge">${it.on?sitems.slice(0,i+1).filter(x=>x.on).length+"번째":"제외"}</span>
    <button class="btn sm" onclick="sMove(${i},-1)" ${i?"":"disabled"}>▲</button>
    <button class="btn sm" onclick="sMove(${i},1)" ${i<sitems.length-1?"":"disabled"}>▼</button></div>`).join("")
    :`<div class="empty">이 폴더 안에 하위 폴더가 없습니다.</div>`;
}
function sTog(i){sitems[i].on=!sitems[i].on;renderSet()}
function sMove(i,d){const k=i+d;if(k<0||k>=sitems.length)return;[sitems[i],sitems[k]]=[sitems[k],sitems[i]];renderSet()}
async function sSave(){
  const root=$("sroot").value.trim(),order=sitems.filter(x=>x.on&&x.exists).map(x=>x.name);
  if(!root)return toast("사진 폴더를 입력하세요.");
  if(!order.length)return toast("검사할 폴더를 하나 이상 선택하세요.");
  const ok=await ask("이 설정으로 다시 스캔할까요?",
   `<div class="path" style="font-size:13px">${esc(root)}</div><ol>${order.map(n=>`<li>${esc(n)}</li>`).join("")}</ol>
    <div class="sub">현재 화면의 목록과 중복 검사 결과는 초기화됩니다. 이미 처리한 작업 기록은 그대로 남습니다.</div>`,"저장 후 스캔");
  if(!ok)return;
  const r=await post("/api/settings",{root,order});
  if(!r.ok)return toast(r.error||"저장하지 못했습니다.");
  plan=[];groups=[];byId={};renderPlan();renderDup();
  await rescan();show("json");
}
let fbTarget={id:"sroot",cb:null};
async function openBrowse(){fbTarget={id:"sroot",cb:()=>sPreview()};$("fb").classList.add("show");await fbGo($("sroot").value.trim())}
async function mvBrowse(id){fbTarget={id,cb:null};$("fb").classList.add("show");await fbGo($(id).value.trim())}
async function fbGo(p){
  const d=await j("/api/browse?path="+q(p));fbcur=d.path;
  $("fbpath").textContent=d.path||"내 컴퓨터";$("fbok").disabled=!d.path;
  $("fblist").innerHTML=(d.parent!==null?`<div class="fbi" data-p="${esc(d.parent)}">⬆ 위 폴더로</div>`:"")+
    (d.dirs.length?d.dirs.map(x=>`<div class="fbi" data-p="${esc(x.path)}">📁 ${esc(x.name)}</div>`).join(""):`<div class="empty" style="padding:20px">하위 폴더가 없습니다.</div>`);
}
$("fblist").onclick=e=>{const t=e.target.closest(".fbi");if(t)fbGo(t.dataset.p)};
$("fbok").onclick=()=>{$(fbTarget.id).value=fbcur;$("fb").classList.remove("show");if(fbTarget.cb)fbTarget.cb()};
async function initSettings(){
  const s=await j("/api/settings");
  if(!s.exists||!s.items.some(x=>x.on&&x.exists)){show("set");toast("먼저 사진 폴더와 확인 순서를 지정해 주세요.")}
}

