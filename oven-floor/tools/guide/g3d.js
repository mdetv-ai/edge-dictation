// Build-guide renderer: the same part geometry as viewer.js, with a per-view choice of which part types show,
// which are new in this step (coloured), how much the rest fades, cut planes, and label anchor probing.
// Only used offline to make the guide's pictures; the published 3D page keeps viewer.js.
(function(){
  var canvas=document.getElementById('c');
  var DATA=window.OVEN_PARTS;
  var renderer=new THREE.WebGLRenderer({canvas:canvas,antialias:true,preserveDrawingBuffer:true});
  renderer.localClippingEnabled=true;renderer.setPixelRatio(1);
  var scene=new THREE.Scene();
  var camera=new THREE.PerspectiveCamera(32,1.6,0.01,200);
  scene.add(new THREE.HemisphereLight(0xffffff,0x6f757a,0.62));
  var sun=new THREE.DirectionalLight(0xffffff,0.55);sun.position.set(-6,12,-9);scene.add(sun);
  var fill=new THREE.DirectionalLight(0xffffff,0.3);fill.position.set(10,5,8);scene.add(fill);
  var S=0.001, IN2=0.2;
  var cutX=new THREE.Plane(new THREE.Vector3(1,0,0),100), cutY=new THREE.Plane(new THREE.Vector3(0,0,1),100), cutZ=new THREE.Plane(new THREE.Vector3(0,-1,0),100);
  var CLIP=[cutX,cutY,cutZ];
  function css(n,f){var v=getComputedStyle(document.documentElement).getPropertyValue(n).trim();return v||f||'#888';}
  var MATDEF=DATA.mats, mats={}, solid={}, baseCol={}, caps={}, solidCap={}, CAPK=0.62;
  Object.keys(MATDEF).forEach(function(k){var d=MATDEF[k];
    var o={color:0xffffff,roughness:Math.max(d.rough==null?.7:d.rough,.72),metalness:Math.min(d.metal==null?.1:d.metal,.12),
      clippingPlanes:CLIP,side:d.transparent?THREE.DoubleSide:THREE.FrontSide,transparent:!!d.transparent,opacity:d.opacity||1,depthWrite:!d.transparent};
    mats[k]=new THREE.MeshStandardMaterial(o);solid[k]=new THREE.MeshStandardMaterial(o);
    if(!d.transparent){caps[k]=new THREE.MeshBasicMaterial({color:new THREE.Color(CAPK,CAPK,CAPK),side:THREE.BackSide,clippingPlanes:CLIP});
      solidCap[k]=new THREE.MeshBasicMaterial({color:0xffffff,side:THREE.BackSide,clippingPlanes:CLIP});}});
  var edgeMat=new THREE.LineBasicMaterial({color:0x1c2731,transparent:true,opacity:.3,clippingPlanes:CLIP});
  var NEWCOL=new THREE.Color(css('--new','#e8590c')), NEW2COL=new THREE.Color(css('--new2','#1971c2')), WHITE=new THREE.Color(1,1,1);
  Object.keys(MATDEF).forEach(function(k){baseCol[k]=new THREE.Color(css(MATDEF[k].token,MATDEF[k].fallback));});
  Object.keys(solid).forEach(function(k){solid[k].color.copy(baseCol[k]);if(solidCap[k])solidCap[k].color.copy(baseCol[k]).multiplyScalar(CAPK);});
  scene.background=new THREE.Color(css('--bg','#ffffff'));

  // ---------------------------------------------------------------- geometry (as viewer.js)
  var TYPES=DATA.types, PARTS=DATA.parts, NPH=DATA.phases.length;
  var KEYIX={};TYPES.forEach(function(T,i){KEYIX[T.key]=i;if(T.mk&&KEYIX[T.mk]==null)KEYIX[T.mk]=i;});
  var unitBox=new THREE.BoxGeometry(1,1,1), cylHex=new THREE.CylinderGeometry(1,1,1,6), cylRnd=new THREE.CylinderGeometry(1,1,1,18);
  var buckets={};
  function bucket(mat,geom){var k=mat+'|'+geom;if(!buckets[k])buckets[k]={mat:mat,geom:geom,m:[],owner:[]};return buckets[k];}
  var tmpM=new THREE.Matrix4(), tmpS=new THREE.Vector3(), tmpP=new THREE.Vector3();
  var qX=new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0,0,1),-Math.PI/2);
  var qY=new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1,0,0),Math.PI/2);
  var qZ=new THREE.Quaternion();
  var edgeObjs=[], partBoxes=[], prismMeshes=[];
  PARTS.forEach(function(p,pi){
    var T=TYPES[p.t], mat=T.mat, bb=[1e9,1e9,1e9,-1e9,-1e9,-1e9], E=[];edgeObjs[pi]=[];
    function grow(x0,x1,y0,y1,z0,z1){bb[0]=Math.min(bb[0],x0);bb[1]=Math.min(bb[1],y0);bb[2]=Math.min(bb[2],z0);bb[3]=Math.max(bb[3],x1);bb[4]=Math.max(bb[4],y1);bb[5]=Math.max(bb[5],z1);}
    var b=p.b||[];
    for(var i=0;i<b.length;i+=7){
      var mk=b[i+6]||mat, x0=b[i],x1=b[i+1],y0=b[i+2],y1=b[i+3],z0=b[i+4],z1=b[i+5];
      var B=bucket(mk,'box');
      tmpP.set((x0+x1)/2*S,(z0+z1)/2*S,-(y0+y1)/2*S);tmpS.set(Math.max(x1-x0-IN2,.05)*S,Math.max(z1-z0-IN2,.05)*S,Math.max(y1-y0-IN2,.05)*S);
      tmpM.compose(tmpP,qZ,tmpS);B.m.push(tmpM.clone());B.owner.push(pi);grow(x0,x1,y0,y1,z0,z1);
      if(MATDEF[mk].edges){var X=[x0*S,x1*S],Y=[z0*S,z1*S],Z=[-y1*S,-y0*S];
        for(var a=0;a<2;a++)for(var c=0;c<2;c++){E.push(X[0],Y[a],Z[c],X[1],Y[a],Z[c]);E.push(X[a],Y[0],Z[c],X[a],Y[1],Z[c]);E.push(X[a],Y[c],Z[0],X[a],Y[c],Z[1]);}}
    }
    var c=p.c||[];
    for(var i=0;i<c.length;i+=9){
      var ax=c[i],cx=c[i+1],cy=c[i+2],cz=c[i+3],r=c[i+4],len=c[i+5],seg=c[i+6],mk=c[i+7]||mat,rot=c[i+8]||0;
      var B=bucket(mk,seg===6?'hex':'rnd');
      var q=ax==='x'?qX:(ax==='y'?qY:qZ);
      if(rot){q=q.clone().premultiply(new THREE.Quaternion().setFromAxisAngle(ax==='x'?new THREE.Vector3(1,0,0):(ax==='y'?new THREE.Vector3(0,0,1):new THREE.Vector3(0,1,0)),rot));}
      tmpP.set(cx*S,cz*S,-cy*S);tmpS.set(Math.max(r-IN2/2,.05)*S,Math.max(len-IN2,.05)*S,Math.max(r-IN2/2,.05)*S);tmpM.compose(tmpP,q,tmpS);B.m.push(tmpM.clone());B.owner.push(pi);
      var h=len/2;grow(cx-(ax==='x'?h:r),cx+(ax==='x'?h:r),cy-(ax==='y'?h:r),cy+(ax==='y'?h:r),cz-(ax==='z'?h:r),cz+(ax==='z'?h:r));
    }
    (p.p||[]).forEach(function(pr){
      var sh=new THREE.Shape();pr.poly.forEach(function(pt,k){if(k)sh.lineTo(pt[0]*S,pt[1]*S);else sh.moveTo(pt[0]*S,pt[1]*S);});
      var g=new THREE.ExtrudeGeometry(sh,{depth:(pr.x1-pr.x0)*S,bevelEnabled:false});
      var mm=pr.m||mat, m=new THREE.Mesh(g,solid[mm]);m.rotation.y=Math.PI/2;m.position.set(pr.x0*S,0,0);
      m.userData={owner:pi,mat:mm,base:solid[mm]};scene.add(m);prismMeshes.push(m);
      if(solidCap[mm]){var cm=new THREE.Mesh(g,solidCap[mm]);cm.rotation.y=Math.PI/2;cm.position.copy(m.position);cm.userData={owner:pi,mat:mm,cap:true,base:solidCap[mm]};scene.add(cm);prismMeshes.push(cm);}
      pr.poly.forEach(function(pt){grow(pr.x0,pr.x1,pt[0],pt[0],pt[1],pt[1]);});
      if(MATDEF[mm].edges){var e=new THREE.LineSegments(new THREE.EdgesGeometry(g,20),edgeMat);e.rotation.y=Math.PI/2;e.position.copy(m.position);scene.add(e);edgeObjs[pi].push(e);}
    });
    if(E.length){var g2=new THREE.BufferGeometry();g2.setAttribute('position',new THREE.Float32BufferAttribute(E,3));var l=new THREE.LineSegments(g2,edgeMat);scene.add(l);edgeObjs[pi].push(l);}
    partBoxes.push(bb);
  });
  var inst=[], capInst=[];
  Object.keys(buckets).forEach(function(k){var B=buckets[k];
    var geo=B.geom==='box'?unitBox:(B.geom==='hex'?cylHex:cylRnd);
    var im=new THREE.InstancedMesh(geo,mats[B.mat],B.m.length);
    for(var i=0;i<B.m.length;i++){im.setMatrixAt(i,B.m[i]);im.setColorAt(i,baseCol[B.mat]);}
    im.instanceMatrix.needsUpdate=true;im.userData={owner:B.owner,mat:B.mat,orig:B.m};scene.add(im);inst.push(im);
    if(caps[B.mat]){var cp=new THREE.InstancedMesh(geo,caps[B.mat],B.m.length);cp.instanceMatrix=im.instanceMatrix;cp.instanceColor=im.instanceColor;
      cp.userData={owner:B.owner,mat:B.mat,cap:true};scene.add(cp);capInst.push(cp);}});

  // ---------------------------------------------------------------- state
  var SHOW=null, NEW={}, NEW2={}, HIDE={}, ONLY={}, FADE=0, STAGE=NPH, EDGES=true;
  var ZERO=new THREE.Matrix4().makeScale(0,0,0);
  function tix(k){var i=KEYIX[k];if(i==null)throw new Error('unknown part type '+k);return i;}
  // a set: type index -> true (every part of that type) or a RegExp on the part label ("key" or "key:regex" entries, ORed)
  function setOf(list){var o={}, res={};(list||[]).forEach(function(e){var i=e.indexOf(':'), k=i<0?e:e.slice(0,i), t=tix(k);
      if(i<0){o[t]=true;}else if(o[t]!==true){(res[t]=res[t]||[]).push('(?:'+e.slice(i+1)+')');}});
    Object.keys(res).forEach(function(t){if(o[t]!==true)o[t]=new RegExp(res[t].join('|'));});return o;}
  function inSet(o,pi){var p=PARTS[pi], s=o[p.t];if(s===undefined)return false;if(s===true)return true;return s.test(p.l||'');}
  function vis(pi){var p=PARTS[pi],t=p.t,T=TYPES[t];
    if(inSet(HIDE,pi))return false;
    if(SHOW){if(T.ph!==0&&!inSet(SHOW,pi))return false;}else if(T.ph>STAGE)return false;
    if(ONLY[t]&&!ONLY[t].test(p.l||''))return false;
    return true;}
  function mode(pi){var t=PARTS[pi].t;return inSet(NEW,pi)?'new':(inSet(NEW2,pi)?'new2':(FADE>0&&TYPES[t].ph!==0?'fade':''));}
  function colFor(pi,mk){var m=mode(pi);if(m==='new')return NEWCOL;if(m==='new2')return NEW2COL;if(m==='fade')return baseCol[mk].clone().lerp(WHITE,FADE);return baseCol[mk];}
  var variants={};
  function variant(m,md){if(!md)return m.userData.base;var b=m.userData.base, k=b.uuid+'|'+md+'|'+FADE;
    if(!variants[k]){var c=b.clone();c.clippingPlanes=CLIP;var col=md==='new'?NEWCOL:(md==='new2'?NEW2COL:baseCol[m.userData.mat].clone().lerp(WHITE,FADE));
      c.color=col.clone();if(m.userData.cap)c.color.multiplyScalar(CAPK);variants[k]=c;}
    return variants[k];}
  function refresh(){
    inst.forEach(function(im){var o=im.userData.owner, mk=im.userData.mat;
      for(var i=0;i<o.length;i++){var pi=o[i], v=vis(pi);im.setMatrixAt(i,v?im.userData.orig[i]:ZERO);im.setColorAt(i,colFor(pi,mk));}
      im.instanceMatrix.needsUpdate=true;if(im.instanceColor)im.instanceColor.needsUpdate=true;});
    prismMeshes.forEach(function(m){var pi=m.userData.owner;m.visible=vis(pi);m.material=variant(m,mode(pi));});
    edgeObjs.forEach(function(L,pi){if(!L.length)return;var v=EDGES&&vis(pi);L.forEach(function(e){e.visible=v;});});
  }
  function setCuts(v){
    if(v.cx!=null){var fx=v.cxf?-1:1;cutX.normal.set(fx,0,0);cutX.constant=-fx*v.cx*S;}else{cutX.normal.set(1,0,0);cutX.constant=100;}
    if(v.cy!=null){var fy=v.cyf?-1:1;cutY.normal.set(0,0,fy);cutY.constant=fy*v.cy*S;}else{cutY.normal.set(0,0,1);cutY.constant=100;}
    if(v.cz!=null){cutZ.normal.set(0,-1,0);cutZ.constant=v.cz*S;}else{cutZ.normal.set(0,-1,0);cutZ.constant=100;}
  }
  function kept(pt){return cutX.distanceToPoint(pt)>=-1e-5&&cutY.distanceToPoint(pt)>=-1e-5&&cutZ.distanceToPoint(pt)>=-1e-5;}
  function W(x,y,z){return new THREE.Vector3(x*S,z*S,-y*S);}
  function fitCam(v){var f=v.fit, keys=f.keys?setOf(f.keys):null, re=f.l?new RegExp(f.l):null, bb=[1e9,1e9,1e9,-1e9,-1e9,-1e9], n=0;
    PARTS.forEach(function(p,pi){if(!vis(pi))return;if(keys&&!inSet(keys,pi))return;if(re&&!re.test(p.l||''))return;var b=partBoxes[pi];
      for(var i=0;i<3;i++){bb[i]=Math.min(bb[i],b[i]);bb[i+3]=Math.max(bb[i+3],b[i+3]);}n++;});
    if(f.box){bb=f.box.slice();n=1;}
    if(!n)throw new Error('fit: nothing matches');
    if(f.clip){for(var i=0;i<3;i++){if(f.clip[i]){bb[i]=Math.max(bb[i],f.clip[i][0]);bb[i+3]=Math.min(bb[i+3],f.clip[i][1]);}}}
    var c=W((bb[0]+bb[3])/2,(bb[1]+bb[4])/2,(bb[2]+bb[5])/2), r=0.5*Math.sqrt(Math.pow(bb[3]-bb[0],2)+Math.pow(bb[4]-bb[1],2)+Math.pow(bb[5]-bb[2],2))*S;
    var vf=camera.fov*Math.PI/180, hf=2*Math.atan(Math.tan(vf/2)*camera.aspect), d=r/Math.sin(Math.min(vf,hf)/2)*(f.pad||1.05);
    var a=(f.az||210)*Math.PI/180, e=(f.el||28)*Math.PI/180;
    var dir=new THREE.Vector3(Math.cos(e)*Math.cos(a), Math.sin(e), -Math.cos(e)*Math.sin(a));
    camera.position.copy(c).addScaledVector(dir,d);camera.lookAt(c);
    // tighten: frame the projected box corners, not the bounding sphere
    var cs=[];for(var i=0;i<8;i++)cs.push(W(i&1?bb[3]:bb[0],i&2?bb[4]:bb[1],i&4?bb[5]:bb[2]));
    var pad=(f.pad||1.05), th=Math.tan(vf/2);
    for(var it=0;it<(f.iters||6);it++){camera.updateMatrixWorld();
      var mnx=1e9,mny=1e9,mxx=-1e9,mxy=-1e9;
      cs.forEach(function(q){var r=q.clone().project(camera);mnx=Math.min(mnx,r.x);mxx=Math.max(mxx,r.x);mny=Math.min(mny,r.y);mxy=Math.max(mxy,r.y);});
      var right=new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld,0), up=new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld,1);
      var hh=d*th, hw=hh*camera.aspect;
      c.addScaledVector(right,(mnx+mxx)/2*hw).addScaledVector(up,(mny+mxy)/2*hh);
      var near=0;cs.forEach(function(q){near=Math.max(near,q.clone().sub(c).dot(dir));});
      d=Math.max(d*Math.max((mxx-mnx)/2,(mxy-mny)/2)*pad,near+0.08*r);
      camera.position.copy(c).addScaledVector(dir,d);camera.lookAt(c);}
    return {c:c,d:d};}
  var ray=new THREE.Raycaster();
  function hitAt(ndcx,ndcy){ray.setFromCamera({x:ndcx,y:ndcy},camera);
    var objs=inst.concat(capInst).concat(prismMeshes.filter(function(m){return m.visible;}));
    var hits=ray.intersectObjects(objs,false);
    for(var i=0;i<hits.length;i++){var h=hits[i],o=h.object;if(!kept(h.point))continue;
      var pi=o.isInstancedMesh?o.userData.owner[h.instanceId]:o.userData.owner;if(pi==null||!vis(pi))continue;
      var mk=o.userData.mat;if(mk&&MATDEF[mk].transparent)continue;return {pi:pi,d:h.distance,pt:h.point};}
    return null;}
  function proj(wp,w,h){var q=wp.clone().project(camera);return {x:(q.x+1)/2*w,y:(1-q.y)/2*h,z:q.z,nx:q.x,ny:q.y};}
  function probe(L,w,h){var keys=L.keys?setOf(L.keys):null, re=L.l?new RegExp(L.l):null, out=[], seen=0;
    var cand=[];PARTS.forEach(function(p,pi){if(!vis(pi))return;if(keys&&!inSet(keys,pi))return;if(re&&!re.test(p.l||''))return;cand.push(pi);});
    var step=Math.max(1,Math.floor(cand.length/(L.max||160)));
    var FR=L.fr||[0.5,0.3,0.7,0.15,0.85,0.4,0.6,0.05,0.95];
    for(var pass=0;pass<2&&!out.length;pass++){if(pass){FR=[];for(var q=0.02;q<0.99;q+=0.03)FR.push(+q.toFixed(2));}
    for(var ci=0;ci<cand.length;ci+=step){var pi=cand[ci], b=partBoxes[pi];seen++;
      var ext=[b[3]-b[0],b[4]-b[1],b[5]-b[2]], ax=ext.indexOf(Math.max.apply(null,ext)), got=0;
      for(var fi=0;fi<FR.length&&got<(L.per||1);fi++){var pt=[(b[0]+b[3])/2,(b[1]+b[4])/2,(b[2]+b[5])/2];pt[ax]=b[ax]+ext[ax]*FR[fi];
        if(L.zf!=null)pt[2]=b[2]+ext[2]*L.zf;
        var wp=W(pt[0],pt[1],pt[2]), s=proj(wp,w,h);if(s.z>1||s.x<w*.02||s.x>w*.98||s.y<h*.02||s.y>h*.98)continue;
        var hit=hitAt(s.nx,s.ny);if(!hit)continue;
        if(hit.pi===pi||(L.anyOfType&&PARTS[hit.pi].t===PARTS[pi].t)){out.push({x:+s.x.toFixed(1),y:+s.y.toFixed(1),pi:pi,l:PARTS[pi].l||'',t:TYPES[PARTS[pi].t].key,d:+hit.d.toFixed(4),f:FR[fi]});got++;}}}}
    return {id:L.id,n:cand.length,cands:out};}
  function pointAt(L,w,h){var wp=W(L.at[0],L.at[1],L.at[2]), s=proj(wp,w,h), hit=hitAt(s.nx,s.ny), dist=camera.position.distanceTo(wp);
    return {id:L.id,n:1,cands:[{x:+s.x.toFixed(1),y:+s.y.toFixed(1),vis:!hit||hit.d>=dist-0.004,pi:hit?hit.pi:-1,l:hit?(PARTS[hit.pi].l||''):'',t:hit?TYPES[PARTS[hit.pi].t].key:'',d:hit?+hit.d.toFixed(4):null}]};}
  window.__gTypes=function(){return TYPES.map(function(T,i){return {i:i,key:T.key,mk:T.mk,ph:T.ph,n:T.n,count:T.count};});};
  window.__g=function(v){
    var w=v.w||1600,h=v.h||1000;renderer.setSize(w,h,false);camera.aspect=w/h;camera.fov=v.fov||32;camera.updateProjectionMatrix();
    SHOW=v.show?setOf(v.show):null;NEW=setOf(v.newT);NEW2=setOf(v.new2);HIDE=setOf(v.hideT);FADE=v.fade||0;STAGE=v.stage!=null?v.stage:NPH;EDGES=v.edges!==false;
    ONLY={};Object.keys(v.only||{}).forEach(function(k){ONLY[tix(k)]=new RegExp(v.only[k]);});
    setCuts(v);refresh();
    var fit=null;
    if(v.fit)fit=fitCam(v);else{camera.position.set(v.p[0],v.p[1],v.p[2]);camera.lookAt(new THREE.Vector3(v.t[0],v.t[1],v.t[2]));}
    var d=camera.position.length();camera.near=Math.max(0.002,Math.min(0.15,(fit?fit.d:camera.position.distanceTo(new THREE.Vector3(v.t?v.t[0]:0,v.t?v.t[1]:0,v.t?v.t[2]:0)))/200));
    camera.far=200;camera.updateProjectionMatrix();camera.updateMatrixWorld();
    scene.updateMatrixWorld(true);renderer.render(scene,camera);
    var labels=(v.labels||[]).map(function(L){return L.at?pointAt(L,w,h):probe(L,w,h);});
    var nvis=0;PARTS.forEach(function(p,pi){if(vis(pi))nvis++;});
    return {png:canvas.toDataURL('image/png'),labels:labels,nvis:nvis,cam:{p:camera.position.toArray(),q:camera.quaternion.toArray()}};
  };
  window.__gReady=true;
})();
