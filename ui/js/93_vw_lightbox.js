/* ---------- 사진뷰어: 확대 보기 (←/→ 이동 · F 즐겨찾기 · I 정보 · 스페이스 슬라이드쇼 · Esc 닫기) ---------- */
const VL={i:-1,info:true,play:null,det:null,gen:0,busy:false};
const VL_IMG=/\.(jpe?g|png|gif|webp|bmp)$/i;
function vlEnsure(){
  if($("vl"))return;
  const d=document.createElement("div");d.id="vl";d.className="vl";
  d.innerHTML=`<div class="vlm" id="vlm"></div><div class="vls" id="vls"></div>
   <button class="vlb vlx" onclick="vlClose()" title="닫기 (Esc)">✕</button>
   <button class="vlb vlp" onclick="vlGo(-1)" title="이전 (←)">‹</button><button class="vlb vln" onclick="vlGo(1)" title="다음 (→)">›</button>
   <div class="vlt"><button class="vlb sm" id="vlfav" onclick="vlFav()" title="즐겨찾기 (F)">☆</button>
    <button class="vlb sm" onclick="vlInfo()" title="정보 (I)">ℹ</button>
    <button class="vlb sm" id="vlplay" onclick="vlPlay()" title="슬라이드쇼 (스페이스)">▶</button>
    <button class="vlb sm" onclick="vlTrash()" title="삭제 대기함으로 보내기 (Delete) — 작업기록·복원에서 되돌릴 수 있음">🗑</button></div>`;
  document.body.appendChild(d);
  document.addEventListener("keydown",e=>{
    if(!$("vl").classList.contains("show")||e.target.tagName==="INPUT"||$("modal").classList.contains("show"))return;
    if(e.key==="Escape"){vlClose();e.stopImmediatePropagation()}
    else if(e.key==="ArrowRight")vlGo(1);else if(e.key==="ArrowLeft")vlGo(-1);
    else if(e.key==="f"||e.key==="F")vlFav();else if(e.key==="i"||e.key==="I")vlInfo();
    else if(e.key===" "){e.preventDefault();vlPlay()}
    else if(e.key==="Delete")vlTrash();
  },true);
  $("vlm").addEventListener("click",e=>{if(e.target.id==="vlm")vlClose()});
}
function vlOpen(i){vlEnsure();VL.i=i;$("vl").classList.add("show");document.body.style.overflow="hidden";vlShow()}
function vlClose(){if(!$("vl"))return;vlStop();$("vl").classList.remove("show");$("vlm").innerHTML="";document.body.style.overflow=""}
function vlGo(d){
  const n=VW.items.length;let i=VL.i+d;
  if(i<0)return;
  if(i>=n){if(!VW.done){vwMore().then(()=>{if(VL.i+d<VW.items.length)vlGo(d)});return}vlStop();return}
  VL.i=i;vlShow();
  if(i>=n-6)vwMore();
}
function vlSrc(it){
  if(it.kind==="video")return `<video controls autoplay src="${VB}/vraw?id=${it.id}"></video>`;
  return `<img src="${VL_IMG.test(it.name)?VB+"/vraw?id="+it.id:vth(it.id,1600)}" alt="">`;
}
async function vlShow(){
  const it=VW.items[VL.i];if(!it)return;const g=++VL.gen;
  $("vlm").innerHTML=vlSrc(it);
  $("vlfav").textContent=it.fav?"★":"☆";
  const nx=VW.items[VL.i+1];if(nx&&nx.kind==="photo"){const im=new Image();im.src=VL_IMG.test(nx.name)?VB+"/vraw?id="+nx.id:vth(nx.id,1600)}
  let d;try{d=await vapi("photo",{id:it.id})}catch(e){return}
  if(g!==VL.gen)return;VL.det=d;vlInfoRender();
}
function vlInfoRender(){
  const s=$("vls"),d=VL.det;s.style.display=VL.info&&d?"block":"none";if(!d)return;
  const row=(k,v)=>v?`<div class="vir"><span>${k}</span><div>${v}</div></div>`:"";
  const dt=new Date(d.taken*1000),dts=dt.getFullYear()+"."+String(dt.getMonth()+1).padStart(2,"0")+"."+String(dt.getDate()).padStart(2,"0")+" "+String(dt.getHours()).padStart(2,"0")+":"+String(dt.getMinutes()).padStart(2,"0");
  const src={json:"구글 json",exif:"사진 EXIF","파일명":"파일 이름 (추정)",mtime:"파일 수정일 (추정)"}[d.dsrc]||d.dsrc;
  const geo=d.lat!=null?`<a href="#" onclick="vwShowOnMap(${d.id},${d.lat},${d.lon});return false">📍 지도에서 보기</a> <span class="sub">${d.lat.toFixed(4)}, ${d.lon.toFixed(4)}</span>`:"";
  s.innerHTML=`<div class="vin">${esc(d.name)}</div>`+
    row("날짜",esc(dts)+` <span class="sub">(${esc(src)})</span>`)+row("장소",d.place?esc(d.place)+"<br>"+geo:geo)+
    row("사람",d.people.map(p=>`<a href="#" onclick="vlClose();VW.F={person:${ja(p)}};VW.view='people';vwReload();return false">${esc(p)}</a>`).join(", "))+
    row("키워드",d.tags.map(t=>`<a href="#" onclick="vlClose();VW.F={tag:${ja(t)}};VW.view='date';vwReload();return false">${esc(t)}</a>`).join(", "))+
    row("제목·설명",esc([d.title&&d.title!==d.name?d.title:"",d.descr].filter(Boolean).join(" — ")))+
    row("크기",(d.w?d.w+"×"+d.h+" · ":"")+fmt(d.size))+row("폴더",esc(d.folder))+
    `<div class="vir"><button class="btn sm" onclick="vlReveal()">📂 탐색기에서 열기</button> <button class="btn sm" onclick="vlDay()">📅 이 날 사진</button></div>`;
}
function vlInfo(){VL.info=!VL.info;vlInfoRender()}
async function vlFav(){
  const it=VW.items[VL.i];if(!it)return;
  const r=await post("/api/v/fav",{id:it.id,on:!it.fav});if(!r.ok){toast(r.error||"실패");return}
  it.fav=r.fav;$("vlfav").textContent=it.fav?"★":"☆";
  vwRefreshFavMark(VL.i);
}
function vwRefreshFavMark(i){   // 격자의 별 표시를 바로 갱신 (타일 순서 = 사진 순서)
  const tiles=[...document.querySelectorAll("#vwgrid .vt")],t=tiles[i];if(!t)return;
  const it=VW.items[i],has=t.querySelector(".vf");
  if(it.fav&&!has)t.insertAdjacentHTML("beforeend",'<span class="vf">★</span>');else if(!it.fav&&has)has.remove();
}
async function vlReveal(){const it=VW.items[VL.i];const r=await post("/api/v/reveal",{id:it.id});if(!r.ok)toast(r.error||"열지 못했습니다.")}
function vlDay(){const d=VL.det;if(!d)return;vlClose();VW.F={y:d.y,m:d.m,d:d.d};VW.view="date";vwReload()}
function vlPlay(){if(VL.play)return vlStop();VL.play=setInterval(()=>vlGo(1),3500);$("vlplay").textContent="⏸"}
async function vlTrash(){
  const it=VW.items[VL.i];if(!it||VL.busy)return;
  vlStop();
  $("modal").style.zIndex=90;      // 확대 보기(65) 위에 확인 창을 띄움
  const ok=await ask("삭제 대기함으로 보내기",`<b>${esc(it.name)}</b> 사진을 삭제 대기함으로 옮깁니다.<br>지워지는 것이 아니라 <b>[작업기록·복원]</b> 탭에서 되돌릴 수 있습니다.`,"삭제 대기함으로 보내기",true);
  $("modal").style.zIndex="";
  if(!ok)return;
  VL.busy=true;let r;
  try{r=await post("/api/v/trash",{ids:[it.id]})}catch(e){r=null}finally{VL.busy=false}
  if(!r||!(r.ids||[]).includes(it.id)){toast((r&&(r.error||(r.failed&&r.failed[0]&&r.failed[0].msg)))||"삭제 대기함으로 보내지 못했습니다.");return}
  const before=vwRemovePhoto(it.id,VL.i);
  toast("삭제 대기함으로 보냈습니다 — [작업기록·복원]에서 되돌릴 수 있어요");
  if(!VW.items.length){vlClose();return}
  VL.i=Math.min(VL.i-before,VW.items.length-1);vlShow();
}
/* 목록·격자에서 사진을 뺀다 (얼굴 목록처럼 한 사진이 여러 칸이면 모두). 돌려주는 값: 현재 위치보다 앞에서 빠진 칸 수 */
function vwRemovePhoto(pid,cur){
  const tiles=[...document.querySelectorAll("#vwgrid .vt")];let before=0;
  for(let k=VW.items.length-1;k>=0;k--){
    if(VW.items[k].id!==pid)continue;
    VW.items.splice(k,1);VW.total=Math.max(0,(VW.total||0)-1);if(k<cur)before++;
    const t=tiles[k];if(!t)continue;
    const pv=t.previousElementSibling,nx=t.nextElementSibling;t.remove();
    if(pv&&pv.classList.contains("vh")&&(!nx||nx.classList.contains("vh")))pv.remove();   // 빈 날짜 머리글 제거
  }
  document.querySelectorAll("#vwgrid .vt").forEach((el,k)=>el.setAttribute("onclick","vlOpen("+k+")"));   // 칸 번호 다시 매김
  if(typeof vwSelForget==="function")vwSelForget(pid);
  vwCount();return before;
}
function vlStop(){if(VL.play){clearInterval(VL.play);VL.play=null}const b=$("vlplay");if(b)b.textContent="▶"}
