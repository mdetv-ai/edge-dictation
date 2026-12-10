(function(){
  var stage=document.getElementById('v3d-stage'), canvas=document.getElementById('v3d-canvas');
  var info=document.getElementById('v3d-info'), wrap=document.getElementById('v3d');
  function fail(){document.getElementById('v3d-fallback').hidden=false;canvas.hidden=true;info.hidden=true;}
  if(!window.THREE||!THREE.OrbitControls){fail();return;}
  var renderer;
  try{renderer=new THREE.WebGLRenderer({canvas:canvas,antialias:true});}catch(e){fail();return;}
  renderer.localClippingEnabled=true;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,2));
  var scene=new THREE.Scene();
  var camera=new THREE.PerspectiveCamera(32,1.6,0.05,200);
  var controls=new THREE.OrbitControls(camera,canvas);
  controls.enableDamping=true;controls.dampingFactor=0.08;controls.target.set(5.2,0.6,0);
  camera.position.set(-7,8.6,13.8);
  scene.add(new THREE.HemisphereLight(0xffffff,0x6f757a,0.55));
  var sun=new THREE.DirectionalLight(0xffffff,0.55);sun.position.set(-6,12,9);scene.add(sun);
  var fill=new THREE.DirectionalLight(0xffffff,0.25);fill.position.set(10,5,-8);scene.add(fill);

  var cut=new THREE.Plane(new THREE.Vector3(1,0,0),0.9);
  function css(n){return getComputedStyle(document.documentElement).getPropertyValue(n).trim()||'#888';}
  var mats=[];
  function mat(token,o){var m=new THREE.MeshStandardMaterial(Object.assign({roughness:.7,metalness:.15,clippingPlanes:[cut],side:THREE.DoubleSide},o||{}));m.userData.token=token;mats.push(m);return m;}
  var mSteel=mat('--steel',{metalness:.35,roughness:.5}), mPur=mat('--steel2',{metalness:.3,roughness:.5}),
      mGalv=mat('--galv',{metalness:.35,roughness:.45}), mWool=mat('--wool',{roughness:.95}), mSoft=mat('--woolline',{roughness:1}),
      mBlk=mat('--board',{roughness:.9}), mRail=mat('--accent',{roughness:.5}),
      mPanel=mat('--galv',{transparent:true,opacity:.26,depthWrite:false}),
      mDuct=mat('--steel2',{transparent:true,opacity:.3,depthWrite:false}),
      mOuter=mat('--wool',{transparent:true,opacity:.2,depthWrite:false}),
      mRack=mat('--ink',{roughness:.6}), mSlab=mat('--slab',{roughness:1});
  var edgeMat=new THREE.LineBasicMaterial({color:0x1c2731,transparent:true,opacity:.32,clippingPlanes:[cut]});
  function applyColors(){mats.forEach(function(m){m.color.set(css(m.userData.token));});scene.background=new THREE.Color(css('--card'));edgeMat.color.set(css('--ink'));}
  applyColors();
  try{window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change',applyColors);}catch(e){}
  new MutationObserver(applyColors).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});

  var S=0.001, layers={}, order=['frame','tray','supports','wool','top','oven','outer','rack'];
  var LAYER={frame:['Base frame','--steel'],tray:['1.2 sheet','--galv'],supports:['Purlin frame','--steel2'],wool:['Floor rockwool','--wool'],top:['Floor skin + rails','--accent'],oven:['Oven, ducts, doors','--galv'],outer:['Outer insulation','--wool'],rack:['Example racks','--ink']};
  var EXP={frame:0,tray:1,supports:2,wool:3,top:4,oven:5.4,outer:6.4,rack:4};
  order.forEach(function(k){var g=new THREE.Group();layers[k]=g;scene.add(g);});

  var N={
    hb:['125×125 I-beam (yours)','Lies on the slab along each long side. The outside of the base frame.'],
    pfc:['125 PFC cross member','Hot-rolled channel between the two I-beams every 600 mm, sitting on the slab. Everything above bears on these.'],
    tray:['1.2 mm galv sheet','Covers the base frame. It is the underside of the insulation box and keeps the rockwool in. It carries no wheel load.'],
    lp:['Rail purlin, C200 × 2.4','Runs the full 12 m with its web directly under the rail, so wheel load goes straight down the web into the PFCs. One tight bolt near the door; slotted holes elsewhere so it can grow.'],
    wp:['Wall purlin, C200 × 1.9','Runs under each side wall. The wall panel sits on its top flange.'],
    ep:['Edge purlin, C200 × 1.9','Closes the side of the insulation box, flush with the outside of the I-beam.'],
    nog:['Noggin, C200 × 1.9','Short cross pieces between the long purlins: under the front and rear walls, and closing the two ends of the box.'],
    post:['Door post','Lands on the front wall noggin. Position and stiffening to be confirmed with RDM.'],
    wool:['Floor rockwool, 200 mm','Two 100 mm layers of rigid slab with staggered joints, cut square between the purlins. The inside of each C is packed with soft stone-wool roll first.'],
    pan:['Floor pan, 3 mm galv','Loose-laid lengthwise pans between the rails. The edges tuck under the rail base plates and are free to slide, so the floor cannot buckle when it heats up.'],
    base:['Rail base plate, 100×10','Bolted to the rail purlin top flange through the gap between pans. Holds the pan edges down without clamping them.'],
    vrail:['V rail','Two per rack. Inverted 50 × 50 × 6 angle on a base plate. Stops at the door line with a 15 mm angled joint.'],
    orail:['Outside rail (cold)','Carries on from the door line across the apron to your runway. Separate from the hot rails inside, so heat does not conduct out and the hot rails can grow.'],
    stool:['Apron rail stool','Plain steel packer under the outside rail. No insulation needed out here.'],
    stop:['Rail end stop','Bolted to the rail itself, so it moves back with the rail as it grows.'],
    panel:['Oven wall / roof panel (RDM)','The existing 50 mm panels, about 1 m wide. They stand on the wall purlins and noggins.'],
    duct:['RDM side air duct (approx.)','The supplied ducts stand on the floor along both walls. Size and position are approximate here. Take them from RDM.'],
    door:['Door leaf','Shown open. Needs the extra 200 mm as well, and trimming to clear the rails.'],
    burner:['Burner box','On the roof, 5.3–6.8 m from the doors. Insulate around it too.'],
    fan:['Fan (approx.)','Motors must stay outside the new insulation.'],
    outer:['Outer insulation, 200 mm','Your added rockwool and cladding. Stands on the edge of the floor insulation so the wrap is continuous.'],
    rack:['Example cantilever rack','Not your real rack. V-groove wheels on both rails, with high-temperature bearings and a little side float on one side.'],
    soft:['Soft stone-wool roll','Unfaced loft-type roll, folded double and pushed inside every purlin and noggin past the lips, before the rigid slab goes down.'],
    chq:['Apron chequer plate, 6 mm','Infill between the rail purlins in front of the doors. Drops onto two rows of apron noggins.'],
    slab:['Concrete slab','Existing floor.']
  };
  function reg(layer,mesh,key,edges){mesh.userData={name:N[key][0],note:N[key][1],key:key};layers[layer].add(mesh);
    if(edges!==false&&!mesh.material.transparent){var e=new THREE.LineSegments(new THREE.EdgesGeometry(mesh.geometry,30),edgeMat);e.position.copy(mesh.position);e.rotation.copy(mesh.rotation);e.raycast=function(){};e.userData={key:key,edge:true};layers[layer].add(e);}
    return mesh;}
  // box in mm: x along oven (door line = 0), y up, z across
  function B(layer,x0,x1,y0,y1,z0,z1,m,key,edges){
    var mesh=new THREE.Mesh(new THREE.BoxGeometry((x1-x0)*S,(y1-y0)*S,(z1-z0)*S),m);
    mesh.position.set((x0+x1)/2*S,(y0+y1)/2*S,(z0+z1)/2*S);return reg(layer,mesh,key,edges);}
  function shape(pts,hole){var s=new THREE.Shape();pts.forEach(function(p,i){if(i)s.lineTo(p[0]*S,p[1]*S);else s.moveTo(p[0]*S,p[1]*S);});
    if(hole){var h=new THREE.Path();hole.forEach(function(p,i){if(i)h.lineTo(p[0]*S,p[1]*S);else h.moveTo(p[0]*S,p[1]*S);});s.holes.push(h);}return s;}
  // profile (u across, v up) extruded along x from x0 to x1, centred at z=zc, base at y=y0
  function alongX(layer,sh,x0,x1,y0,zc,m,key){var g=new THREE.ExtrudeGeometry(sh,{depth:(x1-x0)*S,bevelEnabled:false});
    var mesh=new THREE.Mesh(g,m);mesh.rotation.y=Math.PI/2;mesh.position.set(x0*S,y0*S,zc*S);return reg(layer,mesh,key);}
  // profile (u along x, v up) extruded along z from z0 to z1, at x=xc
  function alongZ(layer,sh,z0,z1,y0,xc,m,key){var g=new THREE.ExtrudeGeometry(sh,{depth:(z1-z0)*S,bevelEnabled:false});
    var mesh=new THREE.Mesh(g,m);mesh.position.set(xc*S,y0*S,z0*S);return reg(layer,mesh,key);}
  function I(w,h,tw,tf){var a=w/2,b=tw/2;return shape([[-a,0],[a,0],[a,tf],[b,tf],[b,h-tf],[a,h-tf],[a,h],[-a,h],[-a,h-tf],[-b,h-tf],[-b,tf],[-a,tf]]);}
  function PFC(w,h,tw,tf,flip){var a=w/2,d=flip?-1:1;return shape([[-a*d,0],[a*d,0],[a*d,tf],[(-a+tw)*d,tf],[(-a+tw)*d,h-tf],[a*d,h-tf],[a*d,h],[-a*d,h]]);}
  function CP(b,h,t,lip){return shape([[0,0],[b,0],[b,lip],[b-t,lip],[b-t,t],[t,t],[t,h-t],[b-t,h-t],[b-t,h-lip],[b,h-lip],[b,h],[0,h]]);}
  function RHS(w,h,t){var a=w/2;return shape([[-a,0],[a,0],[a,h],[-a,h]],[[-a+t,t],[-a+t,h-t],[a-t,h-t],[a-t,t]]);}
  function TRI(){return shape([[-35,0],[35,0],[0,35]]);}

  var VR=[-1200,-200,200,1200], FR=[], RAILS=[-1200,-200,200,1200];
  var EDGE=2175, X0=-700, X1=11300, XI=-200, BEAMC=2112.5;
  var slab=new THREE.Mesh(new THREE.BoxGeometry(15,0.15,7),mSlab);slab.position.set(5.3,-0.077,0);slab.userData={name:N.slab[0],note:N.slab[1]};scene.add(slab);
  function C200(d){var b=76*d,t=4*d,l=20;return shape([[0,0],[b,0],[b,l],[b-t,l],[b-t,4],[t,4],[t,199],[b-t,199],[b-t,203-l],[b,203-l],[b,203],[0,203]]);}
  // ---- base frame: I-beams along the sides, PFC cross members every 600
  [-BEAMC,BEAMC].forEach(function(c){alongX('frame',I(125,125,6.5,9),X0,X1,0,c,mSteel,'hb');});
  for(var i=0;i<21;i++){var px=X0+600*i, d=i<20?1:-1;
    alongZ('frame',shape([[0,0],[65*d,0],[65*d,7.5],[4.7*d,7.5],[4.7*d,117.5],[65*d,117.5],[65*d,125],[0,125]]),-2045,2045,0,px,mPur,'pfc');}
  // ---- 1.2 sheet
  B('tray',X0,X1,125,127,-EDGE,EDGE,mGalv,'tray');
  var zb=127, zt=zb+203;
  // ---- purlin frame
  var LONG=[[-EDGE,1,XI,'ep'],[-1950,1,XI,'wp'],[-1200,-1,X0,'lp'],[-200,-1,X0,'lp'],[200,1,X0,'lp'],[1200,1,X0,'lp'],[1950,-1,XI,'wp'],[EDGE,-1,XI,'ep']];
  LONG.forEach(function(l){alongX('supports',C200(-l[1]),l[2],X1,zb,l[0],mSteel,l[3]);});
  var WEBS=LONG.map(function(l){return l[0];});
  [[X0,1,2,5],[-450,1,2,5],[XI,1,0,7],[0,1,1,6],[11100,-1,1,6],[X1,-1,0,7]].forEach(function(n){
    for(var j=n[2];j<n[3];j++){alongZ('supports',C200(n[1]),WEBS[j]+4,WEBS[j+1]-4,zb,n[0],mPur,'nog');}});
  // ---- rockwool between the purlins
  var DIRS=LONG.map(function(l){return l[1];});
  for(var j=0;j<7;j++){var a=WEBS[j]+(DIRS[j]>0?78:4), b=WEBS[j+1]-(DIRS[j+1]<0?78:4);B('wool',XI+6,X1-6,zb,zt-1,a,b,mWool,'wool');}
  LONG.forEach(function(l){var a=l[0]+l[1]*4, b=l[0]+l[1]*74;B('wool',XI+6,X1-6,zb+4,zt-4,Math.min(a,b),Math.max(a,b),mSoft,'soft',false);});
  // ---- floor skin: loose pans, rail base plates and V rails (hot, inside only)
  [[-1897,-1242.5],[-1157.5,-242.5],[-157.5,157.5],[242.5,1157.5],[1242.5,1897]].forEach(function(r){B('top',-100,11046,zt,zt+3,r[0],r[1],mGalv,'pan');});
  RAILS.forEach(function(c){B('top',12,10900,zt+4,zt+14,c-60,c+60,mSteel,'base');B('top',10790,10890,zt+14,zt+89,c-37,c+37,mSteel,'stop');
    B('top',X0,-3,zt+4,zt+14,c-60,c+60,mSteel,'orail');});
  [[-1140,-260],[-140,140],[260,1140]].forEach(function(r){B('top',X0,XI,zt,zt+6,r[0],r[1],mPur,'chq');});
  VR.forEach(function(c){alongX('top',TRI(),12,10900,zt+14,c,mRail,'vrail');alongX('top',TRI(),X0,-3,zt+14,c,mRail,'orail');});
  FR.forEach(function(c){B('top',12,10900,zt+14,zt+39,c-25,c+25,mRail,'frail');B('top',X0,-3,zt+14,zt+39,c-25,c+25,mRail,'orail');});
  // ---- oven (translucent): walls in 1 m panels, roof, ducts, doors, burner box
  var yw=zt+3, H=2500;
  [-1,1].forEach(function(sg){var a=sg>0?[1900,1950]:[-1950,-1900];
    B('oven',0,11100,yw,yw+H,a[0],a[1],mPanel,'panel');
    for(var x=1000;x<11100;x+=1000){B('oven',x-4,x+4,yw,yw+H,a[0]-1,a[1]+1,mSteel,'panel',false);}
    var st=sg>0?[1500,1950]:[-1950,-1500];B('oven',0,50,yw,yw+H,st[0],st[1],mPanel,'panel');
    var du=sg>0?[1655,1900]:[-1900,-1655];B('oven',300,10800,yw,yw+1700,du[0],du[1],mDuct,'duct');
    var d=sg>0?[1500,1750]:[-1750,-1500];B('oven',-1750,-250,yw+60,yw+H-20,d[0],d[1],mPanel,'door');
    B('oven',-100,0,yw,yw+H,sg*1550-50,sg*1550+50,mSteel,'post');});
  B('oven',11050,11100,yw,yw+H,-1900,1900,mPanel,'panel');
  B('oven',0,11100,yw+H,yw+H+100,-1950,1950,mPanel,'panel');
  B('oven',5300,6800,yw+H+100,yw+H+1000,-1950,1950,mPanel,'burner');
  [-1,1].forEach(function(sg){B('oven',5850,6250,yw+H+350,yw+H+750,sg*1950,sg*2400,mPur,'fan');});
  // ---- outer insulation
  [-1,1].forEach(function(sg){var a=sg>0?[1950,2150]:[-2150,-1950];B('outer',-200,11300,yw,yw+H+100,a[0],a[1],mOuter,'outer');
    var st=sg>0?[1600,1950]:[-1950,-1600];B('outer',-200,0,yw,yw+H+100,st[0],st[1],mOuter,'outer');});
  B('outer',11100,11300,yw,yw+H+100,-1950,1950,mOuter,'outer');
  B('outer',-200,11300,yw+H+100,yw+H+300,-2150,2150,mOuter,'outer');
  // ---- example racks: one inside, one half out through the doors
  function rack(xc,lane){
    var zv=lane>0?200:-200, zf=lane>0?1200:-1200, yv=zt+49+44, cy=zt+39+62;
    [xc-850,xc+850].forEach(function(x){[zv,zf].forEach(function(z){
      var w=new THREE.Mesh(new THREE.CylinderGeometry(62*S,62*S,44*S,28),mRack);w.rotation.x=Math.PI/2;w.position.set(x*S,yv*S,z*S);reg('rack',w,'rack',false);});});
    [zv,zf].forEach(function(z){B('rack',xc-1050,xc+1050,yv+40,yv+120,z-40,z+40,mRack,'rack');});
    [xc-900,xc+900].forEach(function(x){B('rack',x-40,x+40,yv+40,yv+120,Math.min(zv,zf)-40,Math.max(zv,zf)+40,mRack,'rack');});
    [xc-650,xc+650].forEach(function(x){B('rack',x-50,x+50,yv+120,yw+2200,lane-50,lane+50,mRack,'rack');
      [700,1200,1700,2150].forEach(function(y){B('rack',x-30,x+30,yw+y,yw+y+50,lane-600,lane+600,mRack,'rack');});});
  }
  rack(3200,700);rack(300,-700);

  // ---- controls
  var visible={};order.forEach(function(k){visible[k]=true;});
  var chips=document.getElementById('v3d-layers');
  order.forEach(function(k){var b=document.createElement('button');b.type='button';b.className='v3d-chip';b.id='v3d-l-'+k;b.setAttribute('aria-pressed','true');
    b.innerHTML='<i style="background:var('+LAYER[k][1]+')"></i>'+LAYER[k][0];
    b.addEventListener('click',function(){visible[k]=!visible[k];sync();});chips.appendChild(b);});
  var ex=document.getElementById('v3d-explode'), cu=document.getElementById('v3d-cut');
  var exT=+ex.value, exC=exT;
  var CMIN=X0-200, CMAX=11400;
  function sync(){order.forEach(function(k){layers[k].visible=visible[k];document.getElementById('v3d-l-'+k).setAttribute('aria-pressed',String(visible[k]));});
    cut.constant=-(CMIN+(+cu.value)*(CMAX-CMIN))*S;}
  ex.addEventListener('input',function(){exT=+ex.value;});
  cu.addEventListener('input',sync);
  function cutAt(x){return (x-CMIN)/(CMAX-CMIN);}
  function show(text){info.innerHTML='<b>'+text[0]+'</b><span>'+text[1]+'</span>';}
  function preset(e,c,vis,cam,text){ex.value=e;exT=e;cu.value=c;order.forEach(function(k){visible[k]=vis.indexOf(k)>=0;});sync();
    camera.position.set(cam[0],cam[1],cam[2]);controls.target.set(cam[3],cam[4],cam[5]);if(text)show(text);}
  var ALL=order.slice(), FLOOR=['frame','tray','supports','wool','top','rack'], BARE=['frame','tray','supports','wool','top'];
  var P={
    apart:function(){preset(0.6,0,ALL,[-7,8.6,13.8,5.2,0.6,0],['Pulled apart','Each layer lifted off the one below. Tap any part to see what it is.']);},
    built:function(){preset(0,0,ALL,[-6.5,5.2,10.5,5.2,1.2,0],['Built','Everything in place. The oven and outer insulation are see-through.']);},
    floor:function(){preset(0.45,0,FLOOR,[-3.8,4.4,7.8,3.5,0.3,0],['Floor only','Oven hidden. Base frame, sheet, purlin frame, rockwool, then the floor pans and rails.']);},
    slice:function(){preset(0,cutAt(4250),ALL,[1.0,1.5,2.6,4.1,0.3,0.4],['Slice across','Cut through the whole oven. Drag "Cut away" to move the cut.']);},
    rail:function(){preset(0,cutAt(2500),BARE,[1.55,0.68,1.72,2.5,0.22,0.72],['Rail close-up','Wheel load path: rail, base plate, purlin web, PFC cross member, slab. All four rails are V rails.']);},
    wall:function(){preset(0,cutAt(2500),ALL,[1.4,0.95,3.05,2.5,0.35,1.95],['Wall base close-up','The wall panel sits on the wall purlin. The outer insulation stands on the rockwool between the wall purlin and the edge purlin.']);},
    door:function(){preset(0,0,['frame','tray','supports','wool','top','oven'],[-2.6,1.5,2.2,0.1,0.35,0.55],['Door threshold','The rail purlins run straight through. Only the rails are cut at the door line, with a 15 mm gap.']);}
  };
  Object.keys(P).forEach(function(k){var b=document.getElementById('v3d-p-'+k);if(b)b.addEventListener('click',P[k]);});
  var mx=document.getElementById('v3d-max');
  if(mx)mx.addEventListener('click',function(){var on=wrap.classList.toggle('v3d-full');mx.textContent=on?'Close full screen':'Full screen';document.documentElement.style.overflow=on?'hidden':'';resize();});
  sync();

  var ray=new THREE.Raycaster(), down=null;
  canvas.addEventListener('pointerdown',function(e){down=[e.clientX,e.clientY];});
  canvas.addEventListener('pointerup',function(e){
    if(!down||Math.hypot(e.clientX-down[0],e.clientY-down[1])>6)return;
    var r=canvas.getBoundingClientRect();
    ray.setFromCamera({x:((e.clientX-r.left)/r.width)*2-1,y:-((e.clientY-r.top)/r.height)*2+1},camera);
    var objs=[];scene.traverse(function(o){if(o.isMesh&&o.userData.name&&(!o.parent||o.parent.visible))objs.push(o);});
    var hits=ray.intersectObjects(objs,false).filter(function(h){return cut.distanceToPoint(h.point)>=-1e-4;});
    var solid=hits.filter(function(h){return !h.object.material.transparent;});
    var h=(hits[0]&&hits[0].object.material.transparent&&solid[0]&&solid[0].distance-hits[0].distance<4)?solid[0]:hits[0];
    if(h)show([h.object.userData.name,h.object.userData.note]);
  });

  window.__v3dStage=function(show,fresh,cam){
    ex.value=0;exT=0;exC=0;
    order.forEach(function(k){layers[k].visible=true;});
    scene.traverse(function(o){var k=o.userData&&o.userData.key;if(!k)return;
      o.visible=show.indexOf(k)>=0;
      if(o.isMesh&&!o.userData.edge){if(!o.userData.orig)o.userData.orig=o.material;
        if(fresh.indexOf(k)>=0){if(!o.userData.hi){var m=o.userData.orig.clone();m.emissive=new THREE.Color(css('--accent'));m.emissiveIntensity=0.16;o.userData.hi=m;}o.material=o.userData.hi;}
        else o.material=o.userData.orig;}});
    cut.constant=-((cam.cut!=null?cam.cut:-1500))*S;
    camera.position.set(cam.p[0],cam.p[1],cam.p[2]);controls.target.set(cam.t[0],cam.t[1],cam.t[2]);controls.update();
    order.forEach(function(k){layers[k].position.y=0;});renderer.render(scene,camera);return true;};
  function resize(){var w=stage.clientWidth,h=stage.clientHeight;if(!w||!h)return;renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();}
  new ResizeObserver(resize).observe(stage);resize();
  var reduce=window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  (function loop(){requestAnimationFrame(loop);
    exC+=reduce?(exT-exC):(exT-exC)*0.15;
    order.forEach(function(k){layers[k].position.y=exC*EXP[k]*0.55;});
    controls.update();renderer.render(scene,camera);})();
})();
