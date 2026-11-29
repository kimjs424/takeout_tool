/* ---------- 사진뷰어: 화면 선택 · 일괄 삭제 대기함 ---------- */
/* [☑ 선택]을 켜면 사진을 눌러 고를 수 있고(Shift+클릭 범위, Ctrl+A 화면의 사진 모두, 더블클릭 확대),
   [현재 조건 전체]는 화면에 안 보이는 사진까지 서버가 같은 조건으로 계산해 한꺼번에 삭제 대기함으로 보냅니다(일부 제외 가능). */
const SEL={on:false,ids:new Set(),all:null,ex:new Set(),last:-1};
const selIs=id=>SEL.all?!SEL.ex.has(id):SEL.ids.has(id);
const selCount=()=>SEL.all?Math.max(0,SEL.all.total-SEL.ex.size):SEL.ids.size;
const selCanAll=()=>!!VW.selFilter&&Object.keys(VW.selFilter).length>0&&VW.total>0;
const selTiles=()=>[...document.querySelectorAll("#vwgrid .vt")];

function vwSelMode(force){
  SEL.on=force!==undefined?force:!SEL.on;
  document.body.classList.toggle("vsel",SEL.on);
  const b=$("vwselbtn");if(b)b.classList.toggle("primary",SEL.on);
  if(!SEL.on)vwSelReset();
  vwSelMark();vwSelBar();
}
function vwSelReset(){SEL.ids.clear();SEL.all=null;SEL.ex.clear();SEL.last=-1;vwSelMark();vwSelBar()}
function vwSelForget(pid){     /* 확대 보기에서 삭제된 사진 정리 */
  SEL.ids.delete(pid);
  if(SEL.all){SEL.ex.delete(pid);SEL.all.total=Math.max(0,SEL.all.total-1)}
  vwSelBar();
}
function vwSelMark(){
  selTiles().forEach(t=>{const id=+t.dataset.id;t.classList.toggle("sel",SEL.on&&!!id&&selIs(id))});
}
function vwSelVisible(){
  SEL.all=null;SEL.ex.clear();selTiles().forEach(t=>{const id=+t.dataset.id;if(id)SEL.ids.add(id)});
  vwSelMark();vwSelBar();
}
function vwSelAll(){
  if(!selCanAll())return;
  SEL.all={filter:Object.assign({},VW.selFilter),total:VW.total};SEL.ids.clear();SEL.ex.clear();
  vwSelMark();vwSelBar();
}
function vwSelBar(){
  const el=$("vwselbar");if(!el)return;
  if(!SEL.on){el.style.display="none";el.innerHTML="";return}
  const n=selCount(),vis=selTiles().length;let h="";
  if(n)h+=`<b>✔ ${n.toLocaleString()}장 선택됨</b>`+(SEL.all?` <span class="sub">(조건에 맞는 전체${SEL.ex.size?`에서 ${SEL.ex.size.toLocaleString()}장 제외`:""} · 화면에 안 보이는 사진 포함)</span>`:"");
  else h+=`<b>☑ 선택 모드</b> <span class="sub">사진을 눌러 고르세요 · Shift+클릭 범위 · Ctrl+A 화면의 사진 모두 · 더블클릭 확대 · Esc 끝내기</span>`;
  h+=`<span class="grow"></span>`;
  h+=`<button class="btn sm" id="selvis" onclick="vwSelVisible()" ${vis?"":"disabled"}>화면의 ${vis.toLocaleString()}장 모두</button>`;
  h+=selCanAll()?`<button class="btn sm" id="selall" onclick="vwSelAll()">현재 조건 전체 ${VW.total.toLocaleString()}장</button>`
    :`<button class="btn sm" id="selall" disabled title="연도·폴더·사람 같은 조건을 먼저 고르면 그 조건의 전체를 한 번에 선택할 수 있습니다">현재 조건 전체</button>`;
  h+=`<button class="btn sm" id="selclr" onclick="vwSelReset()" ${n?"":"disabled"}>선택 해제</button>`;
  h+=`<button class="btn sm danger needs-idle" id="seldel" onclick="vwSelDelete()" ${n?"":"disabled"}>🗑 삭제 대기함으로 보내기</button>`;
  h+=`<button class="btn sm" onclick="vwSelMode(false)">끝내기</button>`;
  el.style.display="flex";el.innerHTML=h;
}
async function vwSelDelete(){
  const n=selCount();if(!n)return;
  let sample="";
  if(!SEL.all){const names=VW.items.filter(it=>SEL.ids.has(it.id)).slice(0,4).map(it=>esc(it.name));
    sample=`<div class="sub" style="margin-top:8px">${names.join(" · ")}${n>names.length?` 외 ${(n-names.length).toLocaleString()}장`:""}</div>`}
  else sample=`<div class="sub" style="margin-top:8px">현재 조건에 맞는 사진 전체(화면에 안 보이는 사진 포함)${SEL.ex.size?`에서 ${SEL.ex.size.toLocaleString()}장을 뺀 나머지`:""}입니다.</div>`;
  const ok=await ask("삭제 대기함으로 보내기",`<b>${n.toLocaleString()}장</b>을 삭제 대기함으로 옮깁니다. (짝이 되는 json 포함)<br>지워지는 것이 아니라 <b>[작업기록·복원]</b> 탭에서 되돌릴 수 있습니다.${sample}`,`${n.toLocaleString()}장 삭제 대기함으로`,true);
  if(!ok)return;
  if(n>=1000&&!await ask("한 번 더 확인합니다",`정말 <b>${n.toLocaleString()}장</b>을 삭제 대기함으로 보낼까요?<br><span class="sub">시간이 걸릴 수 있고, 진행 중에도 [⏹ 중지]할 수 있습니다.</span>`,"네, 보냅니다",true))return;
  const body=SEL.all?{filter:SEL.all.filter,exclude:[...SEL.ex],expect:n}:{ids:[...SEL.ids]};
  const r=await post("/api/v/trash-bulk",body);
  if(!r.ok){toast(r.error||"삭제 대기함으로 보내지 못했습니다.");return}
  toast(`${r.count.toLocaleString()}장을 삭제 대기함으로 보내는 중입니다. 위쪽 진행 바를 확인하세요.`);
}
async function vwTrashStop(){await post("/api/v/trash-stop");toast("지금 처리 중인 묶음까지만 하고 멈춥니다.")}

/* 사진 누르기: 선택 모드에서는 확대하지 않고 선택/해제 (캡처 단계에서 가로채 기존 클릭 동작을 막음) */
document.addEventListener("click",e=>{
  if(!SEL.on)return;
  const t=e.target.closest&&e.target.closest("#vwgrid .vt");if(!t)return;
  e.preventDefault();e.stopPropagation();
  const tiles=selTiles(),k=tiles.indexOf(t),id=+t.dataset.id;if(!id)return;
  if(e.shiftKey&&SEL.last>=0&&SEL.last<tiles.length){
    const a=Math.min(SEL.last,k),b=Math.max(SEL.last,k);
    for(let i=a;i<=b;i++){const x=+tiles[i].dataset.id;if(!x)continue;if(SEL.all)SEL.ex.delete(x);else SEL.ids.add(x)}
  }else if(SEL.all){SEL.ex.has(id)?SEL.ex.delete(id):SEL.ex.add(id)}
  else{SEL.ids.has(id)?SEL.ids.delete(id):SEL.ids.add(id)}
  SEL.last=k;vwSelMark();vwSelBar();
},true);
document.addEventListener("dblclick",e=>{
  if(!SEL.on)return;
  const t=e.target.closest&&e.target.closest("#vwgrid .vt");if(!t)return;
  e.preventDefault();e.stopPropagation();vlOpen(selTiles().indexOf(t));
},true);
document.addEventListener("keydown",e=>{
  if(!SEL.on||!$("p-vw").classList.contains("on"))return;
  if($("vl")&&$("vl").classList.contains("show"))return;
  if($("modal").classList.contains("show"))return;
  if(["INPUT","SELECT","TEXTAREA"].includes(e.target.tagName))return;
  if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="a"){e.preventDefault();vwSelVisible()}
  else if(e.key==="Delete"&&selCount()){e.preventDefault();vwSelDelete()}
  else if(e.key==="Escape"){if(selCount())vwSelReset();else vwSelMode(false)}
});
