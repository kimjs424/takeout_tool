/* ---------- json 없는 사진: 날짜 규칙으로 촬영일 json 만들기 ---------- */
let dtMkS=null,dtMkFix=false;
function dtMkSel(d){return dtMkS||d.defaults}
async function dtRowsMKJ(){
  const n=Math.min(OPT.ui_plan_page||40,30);
  const first=await j(`/api/date/mkjson?s=&p=0&n=1`),sel=dtMkSel(first);
  const d=await j(`/api/date/mkjson?s=${q(sel.join(","))}&p=${dtp}&n=${n}`),c=d.counts,tot=Math.max(1,Math.ceil(d.total/n));
  const g=$("dtg9");g.style.display="";
  const srcs=Object.keys(c.by).filter(k=>c.by[k]);
  g.innerHTML=`<div class="sub" style="line-height:1.8;margin-bottom:8px"><b>📝 json 없는 사진</b> — 구글 json 이 붙어 있지 않은 사진입니다. 위 확인 때 쓴 규칙(촬영 날짜 찾는 순서 → EXIF → 파일명 → '못 찾았을 때 대신')으로 구한 날짜를
    <b>사진명.supplemental-metadata.json</b> 으로 만들어 줍니다. 사진뷰어·날짜 도구가 이 날짜를 구글 json 처럼 읽습니다. 사진 파일 안의 EXIF 는 바꾸지 않고, 이미 json 이 있으면 건드리지 않으며,
    [작업기록·복원]에서 되돌리면 만든 json 이 삭제됩니다.<br>
    <b>어떤 출처의 날짜로 만들지</b> 고르세요 (믿을 만한 순서). 추정 출처는 틀릴 수 있어 처음엔 꺼 둡니다.</div>
   <div class="tool" style="margin:0 0 8px;flex-wrap:wrap">${srcs.length?srcs.map(k=>`<label class="oc" title="${esc(d.note[k]||"")}"><input type="checkbox" ${sel.includes(k)?"checked":""} onchange="dtMkTog('${esc(k)}',this.checked)"> ${esc(k)} <b>${c.by[k].toLocaleString()}</b></label>`).join(""):`<span class="sub">날짜를 정한 json 없는 사진이 없습니다.</span>`}</div>
   <div class="sub" style="font-size:11.5px;line-height:1.7;margin-bottom:8px">${sel.map(k=>`· <b>${esc(k)}</b>: ${esc(d.note[k]||"")}`).join("<br>")}</div>
   ${c.none?`<div class="sub" style="margin-bottom:8px">날짜를 못 찾은 <b>${c.none.toLocaleString()}</b>개는 만들 수 없습니다 — 위쪽 '못 찾았을 때 대신'(기존 파일 날짜 · 폴더 연도)이나 '파일 이름의 날짜도 사용'을 바꾼 뒤 [확인]을 다시 누르면 추정 날짜로 만들 수 있습니다.${c.odd?` (날짜가 1990년 이전·미래라 건너뛴 ${c.odd.toLocaleString()}개 포함 안 됨)`:""}</div>`:""}
   <div class="tool" style="margin:0"><label class="oc"><input type="checkbox" id="dtmkfix" ${dtMkFix?"checked":""} onchange="dtMkFix=this.checked"> 만든 뒤 파일 날짜(위쪽에서 체크한 파일 수정·파일 만든 날짜)도 촬영 날짜로 맞추기</label><span class="grow"></span>
    <button class="btn primary needs-idle" onclick="dtMkAll()" ${d.total?"":"disabled"}>📝 선택한 출처 ${d.total.toLocaleString()}개 json 만들기</button></div>`;
  $("dtlist").innerHTML=`<div class="dtr dth dtrp"><div>사진</div><div>파일</div><div>만들 촬영 날짜 (출처)</div><div>파일 수정 날짜</div><div>처리</div></div>`+
   (d.rows.length?d.rows.map(r=>`<div class="dtr dtrp"><div>${dtThumb(r.p)}</div><div class="nm" title="${esc(r.p)}">${esc(base(r.p))}<div class="sub" style="font-size:11px">${esc(dir(r.p))}</div>
      <button class="btn sm" onclick="dtReveal(this)" data-p="${esc(r.p)}">📂 폴더에서 보기</button></div>
      <div><b>${dts(r.t)}</b> <span class="badge">${esc(r.s)}</span><div class="sub" style="font-size:11px">${esc(r.jn)}</div></div>
      <div>${dts(r.m)}</div>
      <div><button class="btn sm primary needs-idle" onclick="dtMkOne(this)" data-p="${esc(r.p)}">이 사진 json 만들기</button></div></div>`).join(""):`<div class="empty" style="padding:24px">해당하는 파일이 없습니다. 위에서 출처를 선택하세요.</div>`);
  $("dtpg").innerHTML=d.total>n?`<button class="btn sm" onclick="dtPg(-1)" ${dtp?"":"disabled"}>◀ 이전</button> <b>${dtp+1}</b> / ${tot} <button class="btn sm" onclick="dtPg(1)" ${dtp<tot-1?"":"disabled"}>다음 ▶</button>`:""}
async function dtMkTog(k,on){
  const d=await j(`/api/date/mkjson?s=&p=0&n=1`),s=new Set(dtMkSel(d));on?s.add(k):s.delete(k);dtMkS=[...s];dtp=0;dtRowsMKJ()}
async function dtMkOne(el){
  const o=dtMC(),r=await post("/api/date/mkjson",{items:[el.dataset.p],fixfile:dtMkFix,m:o.m,c:o.c});
  if(!r.ok)return toast(r.error||"만들지 못했습니다.");
  if(r.fail)toast("json 을 만들지 못했습니다. 작업기록을 확인하세요.");else if(!r.made)toast("이미 json 이 있어 건너뛰었습니다.");
  loadDate(false)}
async function dtMkAll(){
  const d=await j(`/api/date/mkjson?s=&p=0&n=1`),sel=dtMkSel(d),o=dtMC();
  const t=await j(`/api/date/mkjson?s=${q(sel.join(","))}&p=0&n=1`);if(!t.total)return;
  if(dtMkFix&&!o.m&&!o.c)return toast("위쪽에서 바꿀 날짜(파일 수정·파일 만든 날짜)를 하나 이상 선택하세요.");
  const est=sel.filter(k=>k!=="EXIF"&&k!=="파일명");
  const ok=await ask("촬영일 json 을 만들까요?",
   `<ul><li>대상: json 이 없는 사진 <b>${t.total.toLocaleString()}</b>개 (출처: ${sel.map(esc).join(", ")})</li>
    <li>사진명.supplemental-metadata.json 을 사진 옆에 만듭니다 (이미 json 이 있으면 건너뜀)</li>
    ${dtMkFix?`<li>만든 뒤 파일 날짜(${[o.m?"파일 수정 날짜":"",o.c?"파일 만든 날짜":""].filter(Boolean).join(", ")})도 촬영 날짜로 맞춥니다</li>`:""}
    ${est.length?`<li class="bad">추정 출처(${est.map(esc).join(", ")})가 포함돼 있어 날짜가 틀릴 수 있습니다.</li>`:""}</ul>
    <div class="sub">사진 파일 안은 바뀌지 않으며, [작업기록·복원]에서 만든 json 을 되돌릴 수 있습니다.</div>`,"만들기");
  if(!ok)return;
  const r=await post("/api/date/mkjson",{all:true,src:sel,fixfile:dtMkFix,m:o.m,c:o.c});
  if(!r.ok)return toast(r.error||"시작하지 못했습니다.");pollJob()}
