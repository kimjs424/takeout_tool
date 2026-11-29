/* ---------- 사진뷰어: 목록 화면 (사람 · 폴더 · 장소 · 이 날의 사진 · 점검) ---------- */
function vCard(cover,round,title,sub,click,extra,face){
  const src=face?`${VB}/vface?id=${face}&s=200`:(cover?vth(cover,360):"");
  return `<div class="vcard" onclick="${click}"><div class="vcv ${round?"rd":""}"><b class="vph">${face?"🙂":"🖼"}</b>${src?`<img loading="lazy" src="${src}" onerror="this.remove()">`:""}</div>
   <div class="vct">${esc(title)}</div><div class="vcs">${sub}</div>${extra||""}</div>`;
}
async function vwPeople(){
  const ps=await vapi("people");
  const fc=VW.st&&VW.st.caps&&VW.st.caps.faces;
  let h=`<div class="vcrumb2">👤 사람 ${ps.length}명 — 이름을 누르면 그 사람이 나온 사진만 봅니다 <button class="btn sm" onclick="vwSetup(true)">⚙ 얼굴 분류 설정</button></div>`;
  if(ps.length)h+='<div class="vcards">'+ps.map(p=>vCard(p.cover,true,p.person,`${p.n.toLocaleString()}장 · ${p.y0}${p.y1!==p.y0?"~"+p.y1:""}년`,`vwPick('person',${ja(p.person)})`,"",p.face)).join("")+"</div>";
  else h+=`<div class="card"><div class="sub" style="line-height:1.8">아직 이름이 붙은 사람이 없습니다.<br>구글 json 에는 구글 포토에서 이름을 붙인 사람만 들어 있습니다.
    ${fc?"아래 [이름 없는 얼굴 묶음]에서 이름을 붙여 주세요.":"json 이 없거나 이름이 없는 사진은 <b>얼굴 분류</b>(⚙ 색인 → 얼굴 분류)로 사람별로 묶을 수 있습니다."}</div></div>`;
  h+='<div id="vfsec"></div>';
  $("vwbody").innerHTML=h;
  vwFaceSection();
}
let vFolders=[];
async function vwFolders(){
  vFolders=await vapi("folders");
  $("vwbody").innerHTML=`<div class="tool"><input class="inp" id="vfq" placeholder="🔍 폴더 이름 검색" oninput="vwFolderList()"><span class="sub" id="vfn"></span></div><div class="card" style="padding:6px 16px"><div id="vflist"></div></div>`;
  vwFolderList();
}
function vwFolderList(){
  const t=($("vfq").value||"").toLowerCase();
  const rs=vFolders.filter(f=>!t||f.folder.toLowerCase().includes(t));
  $("vfn").textContent=rs.length+"개 폴더";
  $("vflist").innerHTML=rs.map(f=>{
    const parts=f.folder.split("/"),d=parts.length-1,nm=parts[d]||f.folder;
    return `<div class="lrow vfr" style="padding-left:${4+d*22}px;cursor:pointer" onclick="vwPick('folder',${ja(f.folder)})">
     <div class="th" style="width:46px;height:46px"><b class="vph" style="font-size:18px">📁</b><img loading="lazy" src="${vth(f.cover,160)}" onerror="this.remove()"></div>
     <div class="main"><div class="name">${esc(nm)}</div><div class="path">${esc(f.folder)}</div></div>
     <div class="sub">${Math.floor(f.d0/10000)}~${Math.floor(f.d1/10000)}년</div><span class="badge">${f.n.toLocaleString()}장</span></div>`}).join("")||'<div class="empty">폴더가 없습니다.</div>';
}
let vPlaces=[];
async function vwPlaces(){
  vPlaces=await vapi("places");vPlaces.forEach(p=>{if(p.name)VW.names[p.pkey]=p.name});
  if(!vPlaces.length){$("vwbody").innerHTML='<div class="card"><h3>📍 장소</h3><div class="sub">위치(GPS) 정보가 있는 사진이 없습니다. 구글 json 의 위치 또는 사진 EXIF 의 GPS 가 있어야 합니다.</div></div>';return}
  $("vwbody").innerHTML=`<div class="tool"><input class="inp" id="vpq" placeholder="🔍 장소 이름 검색" oninput="vwPlaceList()"><span class="sub">사진이 많은 곳 순서 · ✎ 로 이름을 직접 붙이거나 고칠 수 있습니다 (사진 약 5km 단위 묶음)</span></div><div class="vcards" id="vplist"></div>`;
  vwPlaceList();
}
function vwPlaceList(){
  const t=($("vpq").value||"").toLowerCase();
  $("vplist").innerHTML=vPlaces.filter(p=>!t||(p.name||"").toLowerCase().includes(t)).map(p=>
    vCard(p.cover,false,p.name||`이름 없음 (${p.lat.toFixed(2)}, ${p.lon.toFixed(2)})`,
      `${p.n.toLocaleString()}장`+(p.src==="manual"?" · ✎ 직접 지은 이름":""),`vwPick('place','${p.pkey}')`,
      `<button class="btn sm vedit" onclick="event.stopPropagation();vwRename('${p.pkey}')">✎ 이름</button>`)).join("");
}
async function vwRename(key){
  const cur=VW.names[key]||"";const n=prompt("이 장소의 이름 (비우면 이름을 지웁니다)",cur);
  if(n===null)return;
  const r=await post("/api/v/place-name",{key,name:n});
  if(!r.ok){toast(r.error||"저장하지 못했습니다.");return}
  vwPlaces();vwSuggest();
}
async function vwToday(){
  const d=new Date(),md=String(d.getMonth()+1).padStart(2,"0")+String(d.getDate()).padStart(2,"0");
  const rs=await vapi("onthisday",{md});
  if(!rs.length){$("vwbody").innerHTML=`<div class="card"><h3>🕰 이 날의 사진</h3><div class="sub">${d.getMonth()+1}월 ${d.getDate()}일에 찍은 지난 해의 사진이 없습니다.</div></div>`;return}
  const tot=rs.reduce((a,x)=>a+x.n,0);
  $("vwbody").innerHTML=`<div class="vcrumb2">🕰 ${d.getMonth()+1}월 ${d.getDate()}일 — 지난 해의 오늘 (${tot.toLocaleString()}장) <button class="btn sm" onclick="vwPick('md','${md}')">모든 해 한꺼번에 보기</button></div><div class="vcards">`+
    rs.map(x=>vCard(x.cover,false,`${d.getFullYear()-x.y}년 전 (${x.y}년)`,x.n+"장",`VW.F.md='${md}';VW.F.y=${x.y};vwReload()`)).join("")+"</div>";
}
async function vwCheck(){
  const st=await vwStatus();if(!st)return;const n=x=>(x||0).toLocaleString();
  const card=(ico,t,cnt,desc,click)=>`<div class="vcard vchk" onclick="${click}"><div class="vbig">${ico}</div><div class="vct">${t}</div><div class="vcs"><b>${n(cnt)}장</b></div><div class="vcd">${desc}</div></div>`;
  $("vwbody").innerHTML=`<div class="vcrumb2">🧹 정리가 덜 된 사진을 골라 봅니다 — 눌러서 목록 확인</div><div class="vcards">`+
   card("🕒","날짜 불확실",st.nodate,"촬영일을 json·EXIF에서 못 찾아 파일명/수정일로 추정한 사진. 엉뚱한 연도에 보일 수 있습니다. → [🕒 날짜 정보 보완]·[사진·json 정리] 탭","VW.F.nodate=1;vwReload()")+
   card("📄","json 없는 사진",st.nojson,"구글 json 짝이 없는 사진. 위치·사람 정보가 없습니다. → [📂 사진·json 정리] 탭","VW.F.nojson=1;vwReload()")+
   card("📍","위치 없음",st.nogeo,"GPS 가 없는 사진. 지도에 나오지 않습니다.","VW.F.nogeo=1;vwReload()")+
   card("🎞","동영상",st.videos,"동영상만 모아 보기","VW.F.kind='video';vwReload()")+"</div>";
}
