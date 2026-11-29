/* ---------- 사진뷰어: 지도 (Leaflet — 브라우저가 CDN 에서 받아 그림, 인터넷 필요) ---------- */
const LEAF="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/";
let vMap=null,vLayer=null,vLeafP=null,vMapGen=0,vMapView=null;
function vwLeaflet(){
  if(window.L)return Promise.resolve(true);
  if(vLeafP)return vLeafP;
  vLeafP=new Promise(res=>{
    const l=document.createElement("link");l.rel="stylesheet";l.href=LEAF+"leaflet.css";document.head.appendChild(l);
    const s=document.createElement("script");s.src=LEAF+"leaflet.js";s.onload=()=>res(true);s.onerror=()=>{vLeafP=null;res(false)};document.head.appendChild(s);
  });
  return vLeafP;
}
async function vwMap(){
  $("vwbody").innerHTML=`<div class="vmapw"><div id="vmap" class="vmap"></div><div class="vmapc" id="vmapc"></div></div>
   <div class="vcrumb2" id="vmapn"></div><div id="vwgrid" class="vg"></div><div id="vwsent"></div>`;
  vMap=null;
  if(!await vwLeaflet()){
    $("vmap").innerHTML='<div class="empty">지도를 불러오지 못했습니다 (인터넷 연결이 필요합니다).<br>[📍 장소] 화면에서 지역별로 볼 수 있습니다.</div>';return}
  vMap=L.map("vmap",{zoomControl:true,worldCopyJump:false}).setView(vMapView?vMapView.c:[36.3,127.8],vMapView?vMapView.z:6);
  L.tileLayer(OPT.viewer_map_tiles||"https://tile.openstreetmap.org/{z}/{x}/{y}.png",{maxZoom:19,attribution:"© OpenStreetMap"}).addTo(vMap);
  vLayer=L.layerGroup().addTo(vMap);
  vMap.on("moveend",vwMapRefresh);
  if(!vMapView){   // 처음엔 위치가 있는 사진 전체가 보이도록 (현재 필터 기준)
    const r=await vapi("map",Object.assign({},VW.F,{zoom:3}));
    const pts=r.clusters.map(c=>[c.lat,c.lon]);
    if(pts.length)vMap.fitBounds(pts,{padding:[40,40],maxZoom:12});else vwMapRefresh();
  }else vwMapRefresh();
}
function vwMapBox(){const b=vMap.getBounds();return [b.getSouth(),b.getWest(),b.getNorth(),b.getEast()].map(x=>x.toFixed(5)).join(",")}
async function vwMapRefresh(){
  if(!vMap)return;const g=++vMapGen,z=vMap.getZoom(),bbox=vwMapBox();
  vMapView={c:vMap.getCenter(),z};
  const r=await vapi("map",Object.assign({},VW.F,{zoom:z,bbox}));
  if(g!==vMapGen||!vMap)return;
  vLayer.clearLayers();
  r.clusters.forEach(c=>{
    const ic=L.divIcon({className:"vpin",iconSize:[54,54],iconAnchor:[27,27],
      html:`<div class="vpimg"><img src="${vth(c.id,160)}" onerror="this.remove()">${c.n>1?`<span class="vpn">${c.n>999?(c.n/1000).toFixed(1)+"k":c.n}</span>`:""}</div>`});
    L.marker([c.lat,c.lon],{icon:ic}).on("click",()=>{if(c.n>1&&vMap.getZoom()<18)vMap.setView([c.lat,c.lon],Math.min(18,z+2));else vwMapList()}).addTo(vLayer);
  });
  $("vmapc").textContent=`보이는 범위 사진 ${r.total.toLocaleString()}장`;
  vwMapList(bbox);
}
let vMapT=null;
function vwMapList(bbox){   // 지도에 보이는 범위의 사진을 아래 격자에 (지도를 움직일 때마다 갱신)
  clearTimeout(vMapT);vMapT=setTimeout(()=>{
    if(!vMap)return;
    VW.F.bbox=bbox||vwMapBox();
    VW.gen++;VW.items=[];VW.done=false;VW.busy=false;VW.lastKey=null;
    const g=$("vwgrid");if(!g)return;g.innerHTML="";g.style.setProperty("--vt",VW.size+"px");
    if(VW.io)VW.io.disconnect();
    VW.io=new IntersectionObserver(es=>{if(es[0].isIntersecting)vwMore()},{rootMargin:"700px"});
    vwMore().then(()=>{const n=$("vmapn");if(n)n.textContent=`🗺 지도에 보이는 범위의 사진 ${VW.total.toLocaleString()}장 — 지도를 움직이거나 확대하면 바뀝니다`});
  },250);
}
function vwShowOnMap(id,lat,lon){   // 확대 보기에서 '지도에서 보기'
  vMapView={c:[lat,lon],z:16};delete VW.F.bbox;VW.view="map";vlClose();vwReload();
}
