(function(){
  var stage=document.getElementById('v3d-stage'), canvas=document.getElementById('v3d-canvas');
  var info=document.getElementById('v3d-info'), wrap=document.getElementById('v3d');
  function fail(){document.getElementById('v3d-fallback').hidden=false;canvas.hidden=true;info.hidden=true;}
  if(!window.THREE||!THREE.OrbitControls||!window.OVEN_PARTS){fail();return;}
  var DATA=window.OVEN_PARTS;
  var reduce=window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var renderer;
  try{renderer=new THREE.WebGLRenderer({canvas:canvas,antialias:true,preserveDrawingBuffer:true});}catch(e){fail();return;}
  renderer.localClippingEnabled=true;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,2));
  var scene=new THREE.Scene();
  var camera=new THREE.PerspectiveCamera(32,1.6,0.01,200);
  var controls=new THREE.OrbitControls(camera,canvas);
  controls.enableDamping=true;controls.dampingFactor=0.08;
  scene.add(new THREE.HemisphereLight(0xffffff,0x6f757a,0.6));
  var sun=new THREE.DirectionalLight(0xffffff,0.55);sun.position.set(-6,12,-9);scene.add(sun);
  var fill=new THREE.DirectionalLight(0xffffff,0.28);fill.position.set(10,5,8);scene.add(fill);

  var S=0.001, hiMats={}, IN2=0.2;
  // plan (x along, y across, z up) -> world (X=x, Y=z, Z=-y)
  var cutX=new THREE.Plane(new THREE.Vector3(1,0,0),100), cutY=new THREE.Plane(new THREE.Vector3(0,0,1),100), cutZ=new THREE.Plane(new THREE.Vector3(0,-1,0),100);
  var CLIP=[cutX,cutY,cutZ];
  function css(n,f){var v=getComputedStyle(document.documentElement).getPropertyValue(n).trim();return v||f||'#888';}
  var MATDEF=DATA.mats; // key -> {token, fallback, transparent, opacity, metal, rough, edges}
  var mats={}, solid={}, baseCol={}, caps={}, solidCap={};
  var CAPK=0.62; // cut faces show flat and darker, so a section reads as solid steel / wool
  Object.keys(MATDEF).forEach(function(k){var d=MATDEF[k];
    var o={color:0xffffff,roughness:d.rough==null?.7:d.rough,metalness:d.metal==null?.15:d.metal,
      clippingPlanes:CLIP,side:d.transparent?THREE.DoubleSide:THREE.FrontSide,transparent:!!d.transparent,opacity:d.opacity||1,depthWrite:!d.transparent};
    mats[k]=new THREE.MeshStandardMaterial(o);solid[k]=new THREE.MeshStandardMaterial(o);
    if(!d.transparent){caps[k]=new THREE.MeshBasicMaterial({color:new THREE.Color(CAPK,CAPK,CAPK),side:THREE.BackSide,clippingPlanes:CLIP});
      solidCap[k]=new THREE.MeshBasicMaterial({color:0xffffff,side:THREE.BackSide,clippingPlanes:CLIP});}});
  var edgeMat=new THREE.LineBasicMaterial({color:0x1c2731,transparent:true,opacity:.28,clippingPlanes:CLIP});
  var HILITE=new THREE.Color();
  function readColors(){Object.keys(MATDEF).forEach(function(k){baseCol[k]=new THREE.Color(css(MATDEF[k].token,MATDEF[k].fallback));});
    Object.keys(solid).forEach(function(k){solid[k].color.copy(baseCol[k]);if(solidCap[k])solidCap[k].color.copy(baseCol[k]).multiplyScalar(CAPK);});
    HILITE.set(css('--accent','#c4361b'));Object.keys(hiMats||{}).forEach(function(k){hiMats[k].color.copy(HILITE);});edgeMat.color.set(css('--ink','#1c2731'));scene.background=new THREE.Color(css('--card','#fbfcfc'));}
  readColors();

  // ---------------------------------------------------------------- build
  var TYPES=DATA.types, PARTS=DATA.parts; // part: {t: typeIndex, l: label, b:[x0,x1,y0,y1,z0,z1,...], c:[axis,cx,cy,cz,r,len,seg,...], p:[{x0,x1,poly}], m: matKey override per prim? }
  var NPH=DATA.phases.length;
  var phaseGroups=[];for(var i=0;i<=NPH;i++){var g=new THREE.Group();g.userData.phase=i;scene.add(g);phaseGroups.push(g);}
  var unitBox=new THREE.BoxGeometry(1,1,1), cylHex=new THREE.CylinderGeometry(1,1,1,6), cylRnd=new THREE.CylinderGeometry(1,1,1,18);
  var buckets={}; // key: phase|mat|geom -> {inst:[], owner:[]}
  function bucket(ph,mat,geom){var k=ph+'|'+mat+'|'+geom;if(!buckets[k])buckets[k]={ph:ph,mat:mat,geom:geom,m:[],owner:[]};return buckets[k];}
  var tmpM=new THREE.Matrix4(), tmpQ=new THREE.Quaternion(), tmpS=new THREE.Vector3(), tmpP=new THREE.Vector3();
  var qX=new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0,0,1),-Math.PI/2); // world Y -> world X
  var qY=new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1,0,0),Math.PI/2);  // world Y -> world Z
  var qZ=new THREE.Quaternion();
  var edgePos={}; // phase -> []
  var partBoxes=[]; // per part: world AABB [minx..] for framing
  var prismMeshes=[];
  PARTS.forEach(function(p,pi){
    var T=TYPES[p.t], ph=T.ph, mat=T.mat;
    var bb=[1e9,1e9,1e9,-1e9,-1e9,-1e9];
    function grow(x0,x1,y0,y1,z0,z1){bb[0]=Math.min(bb[0],x0);bb[1]=Math.min(bb[1],y0);bb[2]=Math.min(bb[2],z0);bb[3]=Math.max(bb[3],x1);bb[4]=Math.max(bb[4],y1);bb[5]=Math.max(bb[5],z1);}
    var b=p.b||[];
    for(var i=0;i<b.length;i+=7){
      var mk=b[i+6]||mat, x0=b[i],x1=b[i+1],y0=b[i+2],y1=b[i+3],z0=b[i+4],z1=b[i+5];
      var B=bucket(ph,mk,'box');
      tmpP.set((x0+x1)/2*S,(z0+z1)/2*S,-(y0+y1)/2*S);tmpS.set(Math.max(x1-x0-IN2,.05)*S,Math.max(z1-z0-IN2,.05)*S,Math.max(y1-y0-IN2,.05)*S);
      tmpM.compose(tmpP,qZ,tmpS);B.m.push(tmpM.clone());B.owner.push(pi);grow(x0,x1,y0,y1,z0,z1);
      if(MATDEF[mk].edges){var E=edgePos[ph]||(edgePos[ph]=[]);
        var X=[x0*S,x1*S],Y=[z0*S,z1*S],Z=[-y1*S,-y0*S];
        for(var a=0;a<2;a++)for(var c=0;c<2;c++){E.push(X[0],Y[a],Z[c],X[1],Y[a],Z[c]);E.push(X[a],Y[0],Z[c],X[a],Y[1],Z[c]);E.push(X[a],Y[c],Z[0],X[a],Y[c],Z[1]);}}
    }
    var c=p.c||[];
    for(var i=0;i<c.length;i+=9){
      var ax=c[i],cx=c[i+1],cy=c[i+2],cz=c[i+3],r=c[i+4],len=c[i+5],seg=c[i+6],mk=c[i+7]||mat,rot=c[i+8]||0;
      var B=bucket(ph,mk,seg===6?'hex':'rnd');
      var q=ax==='x'?qX:(ax==='y'?qY:qZ);
      if(rot){q=q.clone().premultiply(new THREE.Quaternion().setFromAxisAngle(ax==='x'?new THREE.Vector3(1,0,0):(ax==='y'?new THREE.Vector3(0,0,1):new THREE.Vector3(0,1,0)),rot));}
      tmpP.set(cx*S,cz*S,-cy*S);tmpS.set(Math.max(r-IN2/2,.05)*S,Math.max(len-IN2,.05)*S,Math.max(r-IN2/2,.05)*S);tmpM.compose(tmpP,q,tmpS);B.m.push(tmpM.clone());B.owner.push(pi);
      var h=len/2;grow(cx-(ax==='x'?h:r),cx+(ax==='x'?h:r),cy-(ax==='y'?h:r),cy+(ax==='y'?h:r),cz-(ax==='z'?h:r),cz+(ax==='z'?h:r));
    }
    (p.p||[]).forEach(function(pr){
      var sh=new THREE.Shape();pr.poly.forEach(function(pt,k){if(k)sh.lineTo(pt[0]*S,pt[1]*S);else sh.moveTo(pt[0]*S,pt[1]*S);});
      var g=new THREE.ExtrudeGeometry(sh,{depth:(pr.x1-pr.x0)*S,bevelEnabled:false});
      var m=new THREE.Mesh(g,solid[pr.m||mat]);m.rotation.y=Math.PI/2;m.position.set(pr.x0*S,0,0);
      m.userData.owner=pi;phaseGroups[ph].add(m);prismMeshes.push(m);
      if(solidCap[pr.m||mat]){var cm=new THREE.Mesh(g,solidCap[pr.m||mat]);cm.rotation.y=Math.PI/2;cm.position.copy(m.position);cm.userData.owner=pi;cm.userData.cap=true;phaseGroups[ph].add(cm);prismMeshes.push(cm);}
      pr.poly.forEach(function(pt){grow(pr.x0,pr.x1,pt[0],pt[0],pt[1],pt[1]);});
      if(MATDEF[pr.m||mat].edges){var e=new THREE.LineSegments(new THREE.EdgesGeometry(g,20),edgeMat);e.rotation.y=Math.PI/2;e.position.copy(m.position);e.raycast=function(){};phaseGroups[ph].add(e);}
    });
    partBoxes.push(bb);
  });
  var inst=[], capInst=[];
  Object.keys(buckets).forEach(function(k){var B=buckets[k];
    var geo=B.geom==='box'?unitBox:(B.geom==='hex'?cylHex:cylRnd);
    var im=new THREE.InstancedMesh(geo,mats[B.mat],B.m.length);
    for(var i=0;i<B.m.length;i++){im.setMatrixAt(i,B.m[i]);im.setColorAt(i,baseCol[B.mat]);}
    im.instanceMatrix.needsUpdate=true;im.userData={owner:B.owner,mat:B.mat,orig:B.m};
    phaseGroups[B.ph].add(im);inst.push(im);
    if(caps[B.mat]){var cp=new THREE.InstancedMesh(geo,caps[B.mat],B.m.length);cp.instanceMatrix=im.instanceMatrix;cp.instanceColor=im.instanceColor;
      cp.userData={owner:B.owner,mat:B.mat,cap:true};phaseGroups[B.ph].add(cp);capInst.push(cp);}});
  Object.keys(edgePos).forEach(function(ph){var g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(edgePos[ph],3));
    var l=new THREE.LineSegments(g,edgeMat);l.raycast=function(){};phaseGroups[ph].add(l);});

  // ---------------------------------------------------------------- state
  var stageN=NPH, hiType=-1, isolate=false, explode=0, exC=0, tintK=.12;
  var ZERO=new THREE.Matrix4().makeScale(0,0,0);
  function partVisible(pi){var T=TYPES[PARTS[pi].t];if(T.ph>stageN)return false;if(isolate&&hiType>=0&&PARTS[pi].t!==hiType)return false;if(hidden[T.ph])return false;if(hideT[PARTS[pi].t])return false;return true;}
  var hideT={};
  function typeByMark(m){if(typeof m==='number')return m;for(var i=0;i<TYPES.length;i++)if(TYPES[i].mk===m||TYPES[i].key===m)return i;return -1;}
  var hidden={};
  function refresh(){
    inst.forEach(function(im){var o=im.userData.owner, mk=im.userData.mat;
      for(var i=0;i<o.length;i++){var pi=o[i], vis=partVisible(pi);
        im.setMatrixAt(i,vis?im.userData.orig[i]:ZERO);
        var T=TYPES[PARTS[pi].t];
        var col=baseCol[mk];
        if(hiType>=0&&PARTS[pi].t===hiType)col=HILITE;
        else if(T.ph===stageN&&stageN<NPH)col=baseCol[mk].clone().lerp(HILITE,tintK);
        im.setColorAt(i,col);}
      im.instanceMatrix.needsUpdate=true;if(im.instanceColor)im.instanceColor.needsUpdate=true;});
    prismMeshes.forEach(function(m){m.visible=partVisible(m.userData.owner);if(m.userData.cap)return;
      var hi=hiType>=0&&PARTS[m.userData.owner].t===hiType;m.material=hi?hiMat(m):m.userData.base||(m.userData.base=m.material);});
    phaseGroups.forEach(function(g,i){g.visible=i<=stageN;});
    var lbl=document.getElementById('v3d-stage-lbl');if(lbl)lbl.textContent=stageN>=NPH?'Everything':('Phase '+stageN+': '+DATA.phases[stageN-1]);
  }
  function hiMat(m){var b=m.userData.base||(m.userData.base=m.material);var k=b.uuid;if(!hiMats[k]){hiMats[k]=b.clone();hiMats[k].color=HILITE.clone();hiMats[k].clippingPlanes=CLIP;}return hiMats[k];}

  // ---------------------------------------------------------------- info, picking, measuring
  function fmt(n){return Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g,' ');}
  function showPart(pi){var p=PARTS[pi], T=TYPES[p.t];
    info.innerHTML='<b>'+(T.mk?T.mk+' · ':'')+T.n+'</b><span>'+(p.l?p.l+'. ':'')+T.note+'</span><span class="v3d-qty">In model: '+T.count+(T.list!=null?' · Cutting list: '+T.list:'')+'</span>'+
      '<button type="button" class="v3d-btn v3d-mini" id="v3d-find">Highlight all '+(T.mk||'of these')+'</button>';
    document.getElementById('v3d-find').onclick=function(){selectType(p.t,true);};}
  var measuring=false, mA=null, mLine=null, mDots=[];
  var dotGeo=new THREE.SphereGeometry(0.008,12,8), dotMat=new THREE.MeshBasicMaterial({color:0xd2452a,depthTest:false});
  function clearMeasure(){mA=null;if(mLine){scene.remove(mLine);mLine=null;}mDots.forEach(function(d){scene.remove(d);});mDots=[];}
  function dot(p){var d=new THREE.Mesh(dotGeo,dotMat);d.position.copy(p);d.renderOrder=9;scene.add(d);mDots.push(d);}
  var ray=new THREE.Raycaster(), down=null;
  function pick(e){var r=canvas.getBoundingClientRect();
    ray.setFromCamera({x:((e.clientX-r.left)/r.width)*2-1,y:-((e.clientY-r.top)/r.height)*2+1},camera);
    var objs=inst.concat(capInst,prismMeshes).filter(function(o){return o.parent&&o.parent.visible&&(o.visible!==false);});
    var hits=ray.intersectObjects(objs,false).filter(function(h){return cutX.distanceToPoint(h.point)>=-1e-5&&cutY.distanceToPoint(h.point)>=-1e-5&&cutZ.distanceToPoint(h.point)>=-1e-5;});
    for(var i=0;i<hits.length;i++){var h=hits[i], o=h.object;var pi=o.isInstancedMesh?o.userData.owner[h.instanceId]:o.userData.owner;
      if(pi==null||!partVisible(pi))continue;var mk=o.isInstancedMesh?o.userData.mat:null;
      if(mk&&MATDEF[mk].transparent&&i<hits.length-1)continue;return {pi:pi,point:h.point};}
    return null;}
  canvas.addEventListener('pointerdown',function(e){down=[e.clientX,e.clientY];});
  canvas.addEventListener('pointerup',function(e){
    if(!down||Math.hypot(e.clientX-down[0],e.clientY-down[1])>6)return;
    var h=pick(e);if(!h)return;
    if(measuring){var p=h.point.clone();
      if(!mA||mDots.length>=2){clearMeasure();mA=p;dot(p);info.innerHTML='<b>Measuring</b><span>Now tap the second point.</span>';}
      else{dot(p);var g=new THREE.BufferGeometry().setFromPoints([mA,p]);mLine=new THREE.Line(g,new THREE.LineBasicMaterial({color:0xd2452a,depthTest:false}));mLine.renderOrder=9;scene.add(mLine);
        var dx=(p.x-mA.x)/S, dz=(p.y-mA.y)/S, dy=-(p.z-mA.z)/S, d=Math.sqrt(dx*dx+dy*dy+dz*dz);
        info.innerHTML='<b>'+fmt(d)+' mm</b><span>Along x '+fmt(Math.abs(dx))+' · across y '+fmt(Math.abs(dy))+' · up z '+fmt(Math.abs(dz))+'</span><span class="v3d-qty">Tap two more points to measure again.</span>';mA=null;}
      return;}
    showPart(h.pi);});

  // ---------------------------------------------------------------- parts browser
  var list=document.getElementById('v3d-list'), search=document.getElementById('v3d-search');
  function selectType(t,frame){hiType=(hiType===t&&!frame)?-1:t;refresh();
    Array.prototype.forEach.call(list.querySelectorAll('button'),function(b){b.setAttribute('aria-pressed',String(+b.dataset.t===hiType));});
    if(hiType>=0&&frame)frameType(hiType);
    if(hiType>=0){var T=TYPES[hiType];info.innerHTML='<b>'+(T.mk?T.mk+' · ':'')+T.n+'</b><span>'+T.note+'</span><span class="v3d-qty">In model: '+T.count+(T.list!=null?' · Cutting list: '+T.list:'')+'</span>';}}
  function frameType(t){var bb=[1e9,1e9,1e9,-1e9,-1e9,-1e9];PARTS.forEach(function(p,pi){if(p.t!==t)return;var b=partBoxes[pi];for(var i=0;i<3;i++){bb[i]=Math.min(bb[i],b[i]);bb[i+3]=Math.max(bb[i+3],b[i+3]);}});
    if(TYPES[t].ph>stageN){stageN=NPH;stageIn.value=NPH;refresh();}
    var c=new THREE.Vector3((bb[0]+bb[3])/2*S,(bb[2]+bb[5])/2*S,-(bb[1]+bb[4])/2*S);var size=Math.max(bb[3]-bb[0],bb[4]-bb[1],bb[5]-bb[2])*S;
    var dist=Math.max(size*1.2,0.35);controls.target.copy(c);camera.position.set(c.x-dist*0.65,c.y+dist*0.55,c.z+dist*0.75);}
  function buildList(){var q=(search.value||'').toLowerCase();var html='';var cur=-1;
    TYPES.map(function(T,i){return [T,i];}).sort(function(a,b){return a[0].ph-b[0].ph||(a[0].mk||'zz').localeCompare(b[0].mk||'zz',undefined,{numeric:true});}).forEach(function(r){var T=r[0],i=r[1];
      if(q&&(T.n+' '+(T.mk||'')).toLowerCase().indexOf(q)<0)return;
      if(T.ph!==cur){cur=T.ph;html+='<li class="v3d-lh">'+(cur?('Phase '+cur+' · '+DATA.phases[cur-1]):'Context')+'</li>';}
      var bad=T.list!=null&&T.list!==T.count;
      html+='<li><button type="button" data-t="'+i+'" aria-pressed="'+(i===hiType)+'"><span class="v3d-mk">'+(T.mk||'·')+'</span><span class="v3d-nm">'+T.n+'</span><span class="v3d-ct'+(bad?' bad':'')+'">'+T.count+(T.list!=null?' / '+T.list:'')+'</span></button></li>';});
    list.innerHTML=html;}
  list.addEventListener('click',function(e){var b=e.target.closest('button');if(b)selectType(+b.dataset.t,true);});
  search.addEventListener('input',buildList);

  // ---------------------------------------------------------------- controls
  var stageIn=document.getElementById('v3d-stagein'), exIn=document.getElementById('v3d-explode'), cxIn=document.getElementById('v3d-cutx'), cyIn=document.getElementById('v3d-cuty'), czIn=document.getElementById('v3d-cutz');
  stageIn.max=NPH;stageIn.value=NPH;
  stageIn.addEventListener('input',function(){stageN=+stageIn.value;refresh();});
  exIn.addEventListener('input',function(){explode=+exIn.value;});
  var flipX=1, flipY=1;
  function setCuts(){var x=-1100+(+cxIn.value)*(11700+1100), y=2500-(+cyIn.value)*5000, z=560-(+czIn.value)*560;
    cutX.normal.set(flipX,0,0);cutX.constant=+cxIn.value>0?-flipX*x*S:100;
    cutY.normal.set(0,0,flipY);cutY.constant=+cyIn.value>0?flipY*y*S:100;
    cutZ.constant=+czIn.value>0?z*S:100;
    var lx=document.getElementById('v3d-cutx-l'),ly=document.getElementById('v3d-cuty-l'),lz=document.getElementById('v3d-cutz-l');
    if(lx)lx.textContent=+cxIn.value>0?'x = '+fmt(x):'off';if(ly)ly.textContent=+cyIn.value>0?'y = '+fmt(y):'off';if(lz)lz.textContent=+czIn.value>0?'z = '+fmt(z):'off';}
  function userCut(){flipX=1;flipY=1;setCuts();}
  cxIn.addEventListener('input',userCut);cyIn.addEventListener('input',userCut);czIn.addEventListener('input',userCut);
  var mBtn=document.getElementById('v3d-measure');
  mBtn.addEventListener('click',function(){measuring=!measuring;mBtn.setAttribute('aria-pressed',String(measuring));clearMeasure();
    info.innerHTML=measuring?'<b>Measuring</b><span>Tap two points on the model.</span>':'<b>Tap any part</b><span>to see what it is, its mark and how many there are.</span>';});
  document.getElementById('v3d-clear').addEventListener('click',function(){hiType=-1;isolate=false;hidden={};hideT={};document.getElementById('v3d-iso').setAttribute('aria-pressed','false');refresh();buildList();});
  document.getElementById('v3d-iso').addEventListener('click',function(){isolate=!isolate;this.setAttribute('aria-pressed',String(isolate));refresh();});
  function cutAtX(x){return (x+1100)/(11700+1100);}
  function cutAtY(y){return (2500-y)/5000;}
  function cutAtZ(z){return (560-z)/560;}
  var VIEWS=DATA.views;
  function go(v){if(v.stage!=null){stageN=v.stage;stageIn.value=v.stage;}else{stageN=NPH;stageIn.value=NPH;}
    tintK=v.tint!=null?v.tint:.12;exIn.value=v.ex||0;explode=v.ex||0;cxIn.value=v.cx!=null?cutAtX(v.cx):0;cyIn.value=v.cy!=null?cutAtY(v.cy):0;czIn.value=v.cz!=null?cutAtZ(v.cz):0;
    flipX=v.cxf?-1:1;flipY=v.cyf?-1:1;setCuts();
    camera.position.set(v.p[0],v.p[1],v.p[2]);controls.target.set(v.t[0],v.t[1],v.t[2]);hiType=v.hi!=null?typeByMark(v.hi):-1;isolate=!!v.iso;
    hidden={};(v.hide||[]).forEach(function(ph){hidden[ph]=true;});hideT={};(v.hideT||[]).forEach(function(m){var i=typeByMark(m);if(i>=0)hideT[i]=true;});
    document.getElementById('v3d-iso').setAttribute('aria-pressed',String(isolate));refresh();buildList();if(v.note)info.innerHTML='<b>'+v.name+'</b><span>'+v.note+'</span>';}
  var vrow=document.getElementById('v3d-views');
  VIEWS.forEach(function(v,i){var b=document.createElement('button');b.type='button';b.className='v3d-btn'+(v.close?' v3d-zoom':'');b.textContent=v.name;b.id='v3d-view-'+i;b.addEventListener('click',function(){go(v);});vrow.appendChild(b);});
  var mx=document.getElementById('v3d-max');
  if(mx)mx.addEventListener('click',function(){var on=wrap.classList.toggle('v3d-full');mx.textContent=on?'Close full screen':'Full screen';document.documentElement.style.overflow=on?'hidden':'';resize();});
  function fitNear(){var d=camera.position.distanceTo(controls.target),n=Math.min(Math.max(d/160,0.003),0.15);
    if(Math.abs(n-camera.near)/camera.near>0.15){camera.near=n;camera.far=Math.max(60,d*30);camera.updateProjectionMatrix();}}
  window.__v3dGo=function(i){go(VIEWS[i]);controls.update();fitNear();renderer.render(scene,camera);return true;};
  window.__v3dView=function(v){go(v);controls.update();fitNear();renderer.render(scene,camera);return true;};
  window.__v3dShot=function(v){if(v)go(v);controls.update();fitNear();renderer.render(scene,camera);return canvas.toDataURL('image/png');};
  window.__v3dTypes=function(){return TYPES.map(function(T,i){return {i:i,mk:T.mk,key:T.key,n:T.n,ph:T.ph,count:T.count};});};
  window.__v3dCount=function(){return {parts:PARTS.length,meshes:inst.length,types:TYPES.length};};

  function resize(){var w=stage.clientWidth,h=stage.clientHeight;if(!w||!h)return;renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();}
  new ResizeObserver(resize).observe(stage);resize();
  try{window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change',function(){readColors();refresh();});}catch(e){}
  new MutationObserver(function(){readColors();refresh();}).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});
  // ---------------------------------------------------------------- connection catalogue
  var cl=document.getElementById('v3d-conns');
  function esc(s){return String(s).replace(/(\d) (?=\d{3}(?!\d))/g,'$1\u00a0').replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
  function mm(n){return (Math.round(n*10)/10).toString();}
  if(cl&&DATA.conns){var h='';
    DATA.conns.forEach(function(c,i){
      var rows='';
      if(c.stack){c.stack.forEach(function(r){var ply=c.plies.some(function(p){return p[0]===r[0]&&p[1]===r[1];});rows+='<tr class="'+(ply?'ply':'')+'"><td>'+esc(r[0])+'</td><td>'+mm(r[1])+'</td></tr>';});
        rows+='<tr class="tot"><td>Grip (plies) '+mm(c.grip)+' · used under the head</td><td>'+mm(c.used)+'</td></tr>';
        rows+='<tr><td>Bolt length</td><td>'+c.L+'</td></tr>';
        rows+='<tr class="'+(c.past>=3?'ok':'bad')+'"><td>Thread past the nut</td><td>'+mm(c.past)+'</td></tr>';}
      else{c.plies.forEach(function(r){rows+='<tr class="ply"><td>'+esc(r[0])+'</td><td>'+mm(r[1])+'</td></tr>';});
        if(c.plies.length>1)rows+='<tr class="tot"><td>Total</td><td>'+mm(c.grip)+'</td></tr>';}
      var q=c.qs?esc(c.qs):(c.qty||[]).map(function(r){return (r[0]?r[0]+' ':'')+esc(r[1])+': '+r[2];}).join(' · ');
      h+='<li class="v3d-conn"><div class="v3d-conn-h"><b>'+esc(c.name)+'</b><button type="button" class="v3d-btn v3d-mini" data-c="'+i+'">Show in 3D</button></div>'+
        '<p class="v3d-f">'+esc(c.fastener)+'</p><table class="v3d-stack">'+rows+'</table><p>'+esc(c.check)+'</p>'+
        (c.access&&c.access!=='—'?'<p class="v3d-acc"><b>Access:</b> '+esc(c.access)+'</p>':'')+(q?'<p class="v3d-cq">In the model: '+q+'</p>':'')+'</li>';});
    cl.innerHTML=h;
    cl.addEventListener('click',function(e){var b=e.target.closest('button[data-c]');if(!b)return;var c=DATA.conns[+b.dataset.c];
      go(c.view);try{stage.scrollIntoView({behavior:reduce?'auto':'smooth',block:'center'});}catch(er){stage.scrollIntoView();}});}
  window.__v3dConn=function(i){var c=DATA.conns[i];go(c.view);controls.update();fitNear();renderer.render(scene,camera);return canvas.toDataURL('image/png');};

  buildList();go(VIEWS[0]);
  (function loop(){requestAnimationFrame(loop);
    exC+=reduce?(explode-exC):(explode-exC)*0.15;
    phaseGroups.forEach(function(g,i){g.position.y=exC*Math.max(i-1,0)*0.16;});
    controls.update();fitNear();renderer.render(scene,camera);})();
})();
