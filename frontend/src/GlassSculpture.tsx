import {useEffect,useRef,useState} from 'react';
import * as THREE from 'three';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';
import {useTheme} from './Theme';

// An original rounded, twisted, three-dimensional ribbon mesh, not an image.
function ribbonGeometry(){
 const segments=232, sides=20, positions:number[]=[],indices:number[]=[];
 for(let i=0;i<=segments;i++){
  const f=i/segments, t=f*Math.PI*4.15-.65, radius=1.64+.14*Math.sin(t*.75), y=(f-.5)*3.75;
  const center=new THREE.Vector3(radius*Math.cos(t),y,radius*Math.sin(t));
  const radial=new THREE.Vector3(Math.cos(t),0,Math.sin(t));
  const tangent=new THREE.Vector3(-radius*Math.sin(t),3.75/(Math.PI*4.15),radius*Math.cos(t)).normalize();
  const up=new THREE.Vector3().crossVectors(tangent,radial).normalize();
  const twist=.48*Math.sin(t*.78)+.38;
  const a=up.clone().multiplyScalar(Math.cos(twist)).addScaledVector(radial,Math.sin(twist));
  const b=radial.clone().multiplyScalar(Math.cos(twist)).addScaledVector(up,-Math.sin(twist));
  const taper=.72+.28*Math.sin(Math.PI*f);const power=(v:number)=>Math.sign(v)*Math.pow(Math.abs(v),.45);
  for(let j=0;j<sides;j++){const angle=j/sides*Math.PI*2;const p=center.clone().addScaledVector(a,.37*taper*power(Math.cos(angle))).addScaledVector(b,.085*taper*power(Math.sin(angle)));positions.push(p.x,p.y,p.z);}
 }
 for(let i=0;i<segments;i++)for(let j=0;j<sides;j++){const a=i*sides+j,b=i*sides+(j+1)%sides,c=(i+1)*sides+j,d=(i+1)*sides+(j+1)%sides;indices.push(a,c,b,b,c,d);}
 for(let j=1;j<sides-1;j++){indices.push(0,j,j+1);const end=segments*sides;indices.push(end,end+j+1,end+j);}
 const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(positions,3));g.setIndex(indices);g.computeVertexNormals();return g;
}
export default function GlassSculpture({variant="hero"}:{variant?:"hero"|"workspace"}){
 const mount=useRef<HTMLDivElement>(null);const [status,setStatus]=useState<'loading'|'live'|'fallback'>('loading');const {dark}=useTheme();
 useEffect(()=>{
  const element=mount.current;if(!element)return;const host:HTMLDivElement=element;
  const reduced=window.matchMedia('(prefers-reduced-motion: reduce)'),mobile=window.matchMedia('(max-width: 650px)');
  let cleanup=()=>{},disposed=false;
  function init(){
   cleanup();setStatus('loading');
   if(reduced.matches||mobile.matches){setStatus('fallback');return;}
   let renderer:THREE.WebGLRenderer|undefined,environment:THREE.WebGLRenderTarget|undefined,pmrem:THREE.PMREMGenerator|undefined,room:RoomEnvironment|undefined,frame=0,observer:ResizeObserver|undefined,visibleObserver:IntersectionObserver|undefined;
   const scene=new THREE.Scene();let visible=true;let pointerX=0,pointerY=0;let last=0;let software=false;let dirty=true;
   const stop=()=>{cancelAnimationFrame(frame);observer?.disconnect();visibleObserver?.disconnect();host.removeEventListener('pointermove',pointer);host.removeEventListener('pointerleave',reset);document.removeEventListener('visibilitychange',visibility);renderer?.domElement.removeEventListener('webglcontextlost',lost);scene.traverse(o=>{if(o instanceof THREE.Mesh){o.geometry.dispose();const ms=Array.isArray(o.material)?o.material:[o.material];ms.forEach(m=>m.dispose());}});environment?.dispose();pmrem?.dispose();room?.dispose();renderer?.dispose();renderer?.domElement.remove();};
   function pointer(e:PointerEvent){const r=host.getBoundingClientRect();pointerX=(e.clientX-r.left)/r.width-.5;pointerY=(e.clientY-r.top)/r.height-.5;dirty=true;}
   function reset(){pointerX=pointerY=0;dirty=true;}
   function visibility(){last=performance.now();}
   function lost(e:Event){e.preventDefault();stop();setStatus('fallback');}
   cleanup=stop;
   try{
    renderer=new THREE.WebGLRenderer({alpha:true,antialias:true,powerPreference:'low-power'});
    renderer.setPixelRatio(Math.min(devicePixelRatio,1.25));renderer.transmissionResolutionScale=variant==="workspace"?.35:.5;renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=dark?1.05:1.0;renderer.setClearColor(0x000000,0);const gl=renderer.getContext(),info=gl.getExtension("WEBGL_debug_renderer_info");software=info?String(gl.getParameter(info.UNMASKED_RENDERER_WEBGL)).toLowerCase().includes("swiftshader"):false;
    renderer.domElement.setAttribute('aria-hidden','true');host.append(renderer.domElement);renderer.domElement.addEventListener('webglcontextlost',lost);
    room=new RoomEnvironment();pmrem=new THREE.PMREMGenerator(renderer);environment=pmrem.fromScene(room,.03);scene.environment=environment.texture;scene.environmentIntensity=1.0;
    const camera=new THREE.PerspectiveCamera(35,1,.1,50);camera.position.set(0,0,8.9);
    // The backdrop is rendered inside WebGL, so transmission samples the actual scene.
    const backdrop=new THREE.Mesh(new THREE.PlaneGeometry(22,15),new THREE.ShaderMaterial({uniforms:{deep:{value:new THREE.Color(dark?0x091a3b:0xd3e6f9)},cobalt:{value:new THREE.Color(dark?0x245cd0:0xa6c9ff)}},vertexShader:`varying vec2 vUv; void main(){vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,fragmentShader:`uniform vec3 deep;uniform vec3 cobalt;varying vec2 vUv;void main(){float glow=exp(-7.*length((vUv-vec2(.42,.56))*vec2(1.,1.4)));gl_FragColor=vec4(mix(deep,cobalt,glow*.85),1.); #include <colorspace_fragment>
}`.replace(' #include','\n#include')}));backdrop.position.z=-3.5;scene.add(backdrop);
    const group=new THREE.Group();scene.add(group);group.rotation.set(-.17,-.38,-.23);
    const sphere=new THREE.Mesh(new THREE.SphereGeometry(1.12,72,48),new THREE.MeshPhysicalMaterial({color:dark?0x123cfa:0x246bff,metalness:.82,roughness:.075,clearcoat:1,clearcoatRoughness:.04,envMapIntensity:.82}));sphere.position.y=.08;group.add(sphere);
    const ribbon=new THREE.Mesh(ribbonGeometry(),new THREE.MeshPhysicalMaterial({color:0xffffff,metalness:0,roughness:.035,transmission:1,thickness:.32,ior:1.46,dispersion:.20,clearcoat:1,clearcoatRoughness:.04,attenuationColor:new THREE.Color(0xb2dfff),attenuationDistance:2,side:THREE.FrontSide,envMapIntensity:.95}));group.add(ribbon);
    // Floating crystal fragments are fully shaded transmissive meshes, not CSS sprites.
    const orbit=new THREE.Group();group.add(orbit);
    const crystalMaterial=new THREE.MeshPhysicalMaterial({color:dark?0xc6ebff:0xf3fbff,roughness:.075,transmission:.96,thickness:.4,ior:1.47,metalness:0,clearcoat:1,dispersion:.16,attenuationColor:new THREE.Color(0x98ceff),attenuationDistance:1.5});
    [[-2.25,1.4,-.35,.34],[2.08,1.3,.45,.24],[2.35,-1.22,-.2,.33],[-1.9,-1.6,.32,.17]].forEach(([x,y,z,scale],i)=>{
     const crystal=new THREE.Mesh(new THREE.OctahedronGeometry(scale,0),crystalMaterial);crystal.position.set(x,y,z);crystal.rotation.set(.35+i,.5+i*.8,.17+i*.2);crystal.scale.y=1.65;orbit.add(crystal);
    });
    if(variant==='workspace'){group.scale.setScalar(.83);group.rotation.z=-.45;}

    const key=new THREE.DirectionalLight(0xc8f0ff,2.2);key.position.set(-4,6,5);scene.add(key);
    const blue=new THREE.PointLight(0x4a6cff,14,20,2);blue.position.set(4,-2,2);scene.add(blue);
    const rim=new THREE.DirectionalLight(0xffffff,1.6);rim.position.set(3,4,-6);scene.add(rim);
    const resize=()=>{const w=host.clientWidth,h=host.clientHeight;if(!w||!h||!renderer)return;renderer.setPixelRatio(Math.min(devicePixelRatio,1.25,Math.sqrt(520000/(w*h))));renderer.setSize(w,h,false);camera.aspect=w/h;camera.position.z=camera.aspect<1?11:variant==="workspace"?8.6:8.9;camera.updateProjectionMatrix();dirty=true;};
    observer=new ResizeObserver(resize);observer.observe(host);resize();
    visibleObserver=new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;});visibleObserver.observe(host);
    host.addEventListener('pointermove',pointer);host.addEventListener('pointerleave',reset);document.addEventListener('visibilitychange',visibility);
    renderer.render(scene,camera);dirty=false;setStatus('live');
    const tick=(now:number)=>{if(disposed||!renderer)return;frame=requestAnimationFrame(tick);if(!visible||document.hidden||now-last<(software?180:40)||(software&&!dirty))return;last=now;if(software){group.rotation.y=-.38+pointerX*.6;group.rotation.x=-.17+pointerY*.35;dirty=false;renderer.render(scene,camera);return;}group.rotation.y+=((-.38+pointerX*.6+Math.sin(now*.0005)*.13)-group.rotation.y)*.045;group.rotation.x+=((-.17+pointerY*.35)-group.rotation.x)*.05;group.position.y=Math.sin(now*.001)*.08;orbit.rotation.y=Math.sin(now*.00045)*.14;renderer.render(scene,camera);};frame=requestAnimationFrame(tick);
   }catch{stop();setStatus('fallback');}
  }
  init();reduced.addEventListener('change',init);mobile.addEventListener('change',init);
  return()=>{disposed=true;cleanup();reduced.removeEventListener('change',init);mobile.removeEventListener('change',init);};
 },[dark,variant]);
 return <div className="sculpture" data-renderer={status} aria-hidden="true"><div className="sculpture-fallback" hidden={status==='live'}><div className="fallback-orb"/><div className="fallback-ribbon r-one"/><div className="fallback-ribbon r-two"/><div className="fallback-ribbon r-three"/></div><div className="sculpture-canvas" ref={mount}/></div>;
}
