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
      mGalv=mat('--galv',{metalness:.35,roughness:.45}), mWool=mat('--wool',{roughness:.95}),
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
  var LAYER={frame:['Frame','--steel'],tray:['Bottom tray','--galv'],supports:['Blocks, rail supports, wall strip','--board'],wool:['Floor rockwool','--wool'],top:['Floor skin + rails','--accent'],oven:['Oven, ducts, doors','--galv'],outer:['Outer insulation','--wool'],rack:['Example racks','--ink']};
  var EXP={frame:0,tray:1,supports:2,wool:3,top:4,oven:5.4,outer:6.4,rack:4};
  order.forEach(function(k){var g=new THREE.Group();layers[k]=g;scene.add(g);});

  var N={
    hb:['125×125 H-beam (yours)','Lies on the slab under each side wall. The purlins sit on it, so wall weight goes straight down into the concrete.'],
    pfc:['125 PFC bearer','One under each rail line, on the slab. Wheel loads go straight down through it, so the purlins never have to bend.'],
    pur:['C100 purlin','Across the width at about 580 mm centres, on the cold side under the tray. Leave these uninsulated.'],
    web:['Web block','A short piece of RHS inside the purlin under each rail, so the thin purlin web cannot crush.'],
    tray:['Bottom tray, 2 mm galv','The cold underside of the insulation box. Everything above it is the warm side.'],
    blk:['Rail insulating block, 150 × 150 × 144','Calcium silicate or glass-mica board. Sits in a steel cup on the purlin and under a steel saddle on the rail support, so it only ever takes squash load and nothing is screwed into it.'],
    cup:['Block cup / saddle','Folded 3 mm steel trays that locate the block top and bottom with nothing fixed through it. Two lugs on the saddle guide the rail support so it can slide lengthwise.'],
    rhs:['75×50 RHS rail support','Spans block to block under each rail. Sits loose between the saddle lugs and is pinned at the first block only, so it can grow about 20 mm toward the back.'],
    strip:['Continuous insulating strip','Runs unbroken under all four walls and across the doorway, 114 wide × 190 high. The wall panels sit straight on it.'],
    fb:['150×10 flat bar','Under the wall strip, on the cold side. Carries the wall load between purlins so the thin tray does not have to.'],
    post:['Door post base','Steel stub under each door post, bolted to the frame, with a 25 mm insulating pad. The heavy insulated doors hang off these, not off the brick.'],
    wool:['Floor rockwool, 200 mm','Two 100 mm layers with staggered joints, filling everything between blocks and strips out to the platform edge.'],
    pan:['Floor skin pan, 2.5–3 mm galv','Loose-laid lengthwise pans between the rails. The edges tuck under the rail base plates and are free to slide, so the floor cannot buckle when it heats up.'],
    base:['Rail base plate, 100×10','Bolted to the rail support through the gap between pans. Holds the pan edges down without clamping them.'],
    vrail:['V rail (guide rail)','One per rack lane. The V-groove wheels on this side steer the rack. Stops at the door line with a 15 mm angled joint.'],
    frail:['Flat rail','One per rack lane. Plain wheels run on it and can drift sideways a few millimetres, so the rack does not bind as it heats and widens.'],
    orail:['Outside rail (cold)','Carries on from the door line across the apron to your runway. Separate from the hot rails inside, so heat does not conduct out and the hot rails can grow.'],
    stool:['Apron rail stool','Plain steel packer under the outside rail. No insulation needed out here.'],
    stop:['Rail end stop','Bolted to the rail itself, so it moves back with the rail as it grows.'],
    panel:['Oven wall / roof panel (RDM)','The existing 50 mm panels, about 1 m wide. They stand on the insulating strip.'],
    duct:['RDM side air duct (approx.)','The supplied ducts stand on the floor along both walls. Size and position are approximate here. Take them from RDM.'],
    door:['Door leaf','Shown open. Needs the extra 200 mm as well, and trimming to clear the rails.'],
    burner:['Burner box','On the roof, 5.3–6.8 m from the doors. Insulate around it too.'],
    fan:['Fan (approx.)','Motors must stay outside the new insulation.'],
    outer:['Outer insulation, 200 mm','Your added rockwool and cladding. Stands on the edge of the floor insulation so the wrap is continuous.'],
    rack:['Example cantilever rack','Not your real rack. V-groove wheels on one side, plain wheels on the other, all with high-temperature bearings.'],
    slab:['Concrete slab','Existing floor.']
  };
  function reg(layer,mesh,key,edges){mesh.userData={name:N[key][0],note:N[key][1]};layers[layer].add(mesh);
    if(edges!==false&&!mesh.material.transparent){var e=new THREE.LineSegments(new THREE.EdgesGeometry(mesh.geometry,30),edgeMat);e.position.copy(mesh.position);e.rotation.copy(mesh.rotation);e.raycast=function(){};layers[layer].add(e);}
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

  var VR=[-200,200], FR=[-1200,1200], RAILS=[-1200,-200,200,1200];
  var WALL=1925, EDGE=2175, X0=-700, X1=11300, XI=-200; // XI: front edge of the insulated box
  var slab=new THREE.Mesh(new THREE.BoxGeometry(15,0.15,7),mSlab);slab.position.set(5.3,-0.077,0);slab.userData={name:N.slab[0],note:N.slab[1]};scene.add(slab);

  // ---- frame (cold side)
  [-WALL,WALL].forEach(function(c){alongX('frame',I(125,125,6.5,9),X0,X1,0,c,mSteel,'hb');});
  RAILS.forEach(function(c){alongX('frame',PFC(65,125,4.7,7.5,c>0),X0,X1,0,c,mSteel,'pfc');});
  var blkX=[];for(var i=0;i<20;i++)blkX.push(Math.round(110+(10790-110)/19*i));
  var pur=[-675,-175,-82.5,-31.5].concat(blkX,[11017.5,11068.5,11274]);
  var cp=CP(51,100,3,15);
  pur.forEach(function(x){alongZ('frame',cp,-EDGE,EDGE,125,x-25.5,mPur,'pur');
    if(x===-675||x===-175||blkX.indexOf(x)>=0)RAILS.forEach(function(c){B('frame',x-20,x+20,128,222,c-20,c+20,mSteel,'web',false);});});
  // ---- tray
  B('tray',XI,X1,225,227,-EDGE,EDGE,mGalv,'tray');
  var zb=227, zt=zb+200; // zt = top of insulation = underside of floor skin
  // ---- supports
  RAILS.forEach(function(c){
    blkX.forEach(function(m){
      B('supports',m-81,m+81,zb,zb+3,c-81,c+81,mSteel,'cup',false);
      [[-81,-78],[78,81]].forEach(function(e){B('supports',m+e[0],m+e[1],zb,zb+43,c-81,c+81,mSteel,'cup',false);B('supports',m-81,m+81,zb,zb+43,c+e[0],c+e[1],mSteel,'cup',false);
        B('supports',m+e[0],m+e[1],zb+107,zb+150,c-81,c+81,mSteel,'cup',false);B('supports',m-81,m+81,zb+107,zb+150,c+e[0],c+e[1],mSteel,'cup',false);});
      B('supports',m-75,m+75,zb+3,zb+147,c-75,c+75,mBlk,'blk');
      B('supports',m-81,m+81,zb+147,zb+150,c-81,c+81,mSteel,'cup',false);
      [-1,1].forEach(function(sg){B('supports',m-50,m+50,zb+150,zb+190,c+sg*39.5,c+sg*42.5,mSteel,'cup',false);});
    });
    alongX('supports',RHS(75,50,3),12,10900,zb+150,c,mSteel,'rhs');
    // cold side: apron stools + outside rail support
    [-675,-175].forEach(function(m){B('supports',m-37.5,m+37.5,225,zb+150,c-37.5,c+37.5,mSteel,'stool');});
    alongX('supports',RHS(75,50,3),X0,-126,zb+150,c,mSteel,'stool');
  });
  // continuous wall strip + flat bar: sides, rear, front (across the doorway too)
  [[-1950,-1836,-1950,-1800],[1836,1950,1800,1950]].forEach(function(a){
    B('supports',-114,11100,zb,zb+10,a[2],a[3],mSteel,'fb');B('supports',-114,11100,zb+10,zt,a[0],a[1],mBlk,'strip');});
  B('supports',10986,11100,zb,zb+10,-1836,1836,mSteel,'fb');B('supports',10986,11100,zb+10,zt,-1836,1836,mBlk,'strip');
  B('supports',-132,18,zb,zb+10,-1800,1800,mSteel,'fb');B('supports',-114,0,zb+10,zt,-1836,1836,mBlk,'strip');
  [-1550,1550].forEach(function(z){B('supports',-100,0,zb,zb+25,z-50,z+50,mBlk,'post',false);B('supports',-100,0,zb+25,zt+2,z-50,z+50,mSteel,'post');});
  // ---- floor rockwool (inside the strip) + edge fill under the outer insulation
  [[-1836,-1275],[-1125,-275],[-125,125],[275,1125],[1275,1836]].forEach(function(r){B('wool',0,10986,zb,zt,r[0],r[1],mWool,'wool');});
  RAILS.forEach(function(c){for(var j=0;j<blkX.length-1;j++){B('wool',blkX[j]+81,blkX[j+1]-81,zb,zb+150,c-75,c+75,mWool,'wool',false);}
    B('wool',0,10986,zb+150,zt,c-75,c-37.5,mWool,'wool',false);B('wool',0,10986,zb+150,zt,c+37.5,c+75,mWool,'wool',false);});
  [[-EDGE+3,-1950],[1950,EDGE-3]].forEach(function(r){B('wool',XI,X1,zb,zt,r[0],r[1],mWool,'wool');});
  B('wool',11100,X1,zb,zt,-1950,1950,mWool,'wool');B('wool',XI,-114,zb,zt,-1950,1950,mWool,'wool');
  // ---- floor skin: loose pans between rails, rail base plates, V + flat rails (hot, inside only)
  [[-1897,-1242.5],[-1157.5,-242.5],[-157.5,157.5],[242.5,1157.5],[1242.5,1897]].forEach(function(r){B('top',-100,11046,zt,zt+3,r[0],r[1],mGalv,'pan');});
  RAILS.forEach(function(c){B('top',12,10900,zt+4,zt+14,c-50,c+50,mSteel,'base');B('top',10790,10890,zt+14,zt+89,c-37,c+37,mSteel,'stop');});
  VR.forEach(function(c){alongX('top',TRI(),12,10900,zt+14,c,mRail,'vrail');});
  FR.forEach(function(c){B('top',12,10900,zt+14,zt+39,c-25,c+25,mRail,'frail');});
  // cold side: outside rails + apron deck
  RAILS.forEach(function(c){B('top',X0,-3,zt+4,zt+14,c-50,c+50,mSteel,'orail');});
  VR.forEach(function(c){alongX('top',TRI(),X0,-3,zt+14,c,mRail,'orail');});
  FR.forEach(function(c){B('top',X0,-3,zt+14,zt+39,c-25,c+25,mRail,'orail');});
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
      var w=new THREE.Mesh(new THREE.CylinderGeometry(62*S,62*S,44*S,28),mRack);w.rotation.x=Math.PI/2;w.position.set(x*S,(z===zv?yv:cy)*S,z*S);reg('rack',w,'rack',false);});});
    [zv,zf].forEach(function(z){B('rack',xc-1050,xc+1050,cy+40,cy+120,z-40,z+40,mRack,'rack');});
    [xc-900,xc+900].forEach(function(x){B('rack',x-40,x+40,cy+40,cy+120,Math.min(zv,zf)-40,Math.max(zv,zf)+40,mRack,'rack');});
    [xc-650,xc+650].forEach(function(x){B('rack',x-50,x+50,cy+120,yw+2200,lane-50,lane+50,mRack,'rack');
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
    floor:function(){preset(0.45,0,FLOOR,[-3.8,4.4,7.8,3.5,0.3,0],['Floor only','Oven hidden. Frame, tray, blocks, rockwool, then the floor skin and rails.']);},
    slice:function(){preset(0,cutAt(4096),ALL,[1.0,1.5,2.6,4.1,0.3,0.4],['Slice across','Cut through the whole oven on a purlin line. Drag "Cut away" to move the cut.']);},
    rail:function(){preset(0,cutAt(2351),BARE,[1.35,0.78,1.72,2.35,0.3,0.72],['Rail close-up','Wheel load path: rail, base plate, RHS, insulating block in its steel cup, tray, purlin, bearer, slab. V rail on the left, flat rail on the right.']);},
    wall:function(){preset(0,cutAt(2351),ALL,[1.25,1.05,3.05,2.35,0.45,1.95],['Wall base close-up','The wall panel sits on the insulating strip. The outer insulation stands on the edge of the floor rockwool.']);},
    door:function(){preset(0,0,['frame','tray','supports','wool','top','oven'],[-2.6,1.5,2.2,0.1,0.35,0.55],['Door threshold','The hot rails and floor skin stop at the door line. Separate cold rails carry on across the apron.']);}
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

  function resize(){var w=stage.clientWidth,h=stage.clientHeight;if(!w||!h)return;renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();}
  new ResizeObserver(resize).observe(stage);resize();
  var reduce=window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  (function loop(){requestAnimationFrame(loop);
    exC+=reduce?(exT-exC):(exT-exC)*0.15;
    order.forEach(function(k){layers[k].position.y=exC*EXP[k]*0.55;});
    controls.update();renderer.render(scene,camera);})();
})();
