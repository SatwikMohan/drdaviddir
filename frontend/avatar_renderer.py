"""Package the original GLTF avatar and Three.js modules into an offline iframe."""

import base64
import json
import mimetypes
import logging
import sys
from functools import lru_cache
from pathlib import Path

# Resolve shared configuration independently of the working directory or IDE launcher.
BACKEND_ROOT = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import config


ASSETS = Path(__file__).resolve().parent / "assets"
MODULES = ASSETS / "New folder (3)"
LOG = logging.getLogger(__name__)


def _assert_exact_case(path: Path, root: Path | None = None) -> None:
    """Catch Linux-only asset failures while testing on case-insensitive Windows."""
    if root is not None and path.is_relative_to(root):
        cursor, parts = root, path.relative_to(root).parts
    else:
        cursor, parts = path.parent, (path.name,)
    for part in parts:
        if part not in {entry.name for entry in cursor.iterdir()}:
            raise FileNotFoundError(f"Avatar asset filename case does not match: {path}")
        cursor = cursor / part


def _is_lfs_pointer(path: Path) -> bool:
    with path.open("rb") as source:
        return source.read(128).startswith(b"version https://git-lfs.github.com/spec/v1")


def resolve_avatar_model(configured_path: str) -> Path:
    """Select a supported model, reporting when the configured asset is absent."""
    requested = Path(configured_path)
    if not requested.is_absolute():
        requested = Path(__file__).resolve().parent / requested
    if requested.suffix.lower() in {".glb", ".gltf"} and requested.is_file():
        return requested
    for candidate in (ASSETS / "David_Penman_Web.glb", ASSETS / "dr-david-original.glb", ASSETS / "scene.gltf"):
        if candidate.is_file():
            LOG.warning("Configured avatar model %s is unavailable or unsupported; using %s", requested, candidate)
            return candidate
    raise FileNotFoundError(
        f"No usable avatar model. Configured path: {requested}. "
        "Place assets/David_Penman_Web.glb under frontend, "
        "or set AVATAR_MODEL_PATH to an existing .glb/.gltf file."
    )


def avatar_asset_manifest(configured_path: str) -> tuple[Path, dict, list[Path]]:
    """Validate local model resources with exact case on Linux at build and run time."""
    path = resolve_avatar_model(configured_path)
    if path.suffix.lower() not in {".glb", ".gltf"}:
        raise ValueError("AVATAR_MODEL_PATH must point to a GLTF or GLB model")
    if not path.is_file() or path.stat().st_size == 0:
        raise FileNotFoundError(f"Avatar model missing or empty: {path}")
    _assert_exact_case(path, Path(__file__).resolve().parent if not Path(configured_path).is_absolute() else None)
    if _is_lfs_pointer(path):
        raise ValueError(f"Avatar model is a Git LFS pointer: {path}")
    model = json.loads(path.read_text(encoding="utf-8")) if path.suffix.lower() == ".gltf" else {}
    resources = []
    for resource in [*model.get("buffers", []), *model.get("images", [])]:
        source = resource.get("uri", "")
        if not source or source.startswith("data:"):
            continue
        resource_path = path.parent / source
        if not resource_path.is_file() or resource_path.stat().st_size == 0:
            raise FileNotFoundError(f"Avatar resource missing or empty: {resource_path}")
        _assert_exact_case(resource_path, path.parent)
        if _is_lfs_pointer(resource_path):
            raise ValueError(f"Avatar resource is a Git LFS pointer: {resource_path}")
        resources.append(resource_path)
    LOG.info("Avatar asset ready: file=%s format=%s bytes=%d resources=%d resource_bytes=%d",
             path.name, path.suffix.lower(), path.stat().st_size, len(resources),
             sum(item.stat().st_size for item in resources))
    return path, model, resources


def _uri(path: Path, mime: str | None = None) -> str:
    kind = mime or mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return f"data:{kind};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"


@lru_cache(maxsize=2)
def model_uri(configured_path: str) -> str:
    path, model, _ = avatar_asset_manifest(configured_path)
    if path.suffix.lower() == ".glb":
        return _uri(path, "model/gltf-binary")
    for resource in [*model.get("buffers", []), *model.get("images", [])]:
        source = resource.get("uri", "")
        if source and not source.startswith("data:"):
            resource["uri"] = _uri(path.parent / source)
    return "data:model/gltf+json;base64," + base64.b64encode(
        json.dumps(model, separators=(",", ":")).encode("utf-8")
    ).decode("ascii")


@lru_cache(maxsize=1)
def import_map() -> str:
    def javascript_uri(source: str) -> str:
        return "data:text/javascript;base64," + base64.b64encode(source.encode()).decode("ascii")

    loader = (MODULES / "GLTFLoader.js").read_text(encoding="utf-8").replace(
        "'../utils/BufferGeometryUtils.js'", "'three/BufferGeometryUtils.js'"
    )
    return json.dumps({"imports": {
        "three": javascript_uri((MODULES / "three.module.js").read_text(encoding="utf-8")),
        "avatar/pose": javascript_uri((MODULES / "avatar_pose.js").read_text(encoding="utf-8")),
        "avatar/meshopt": javascript_uri((MODULES / "meshopt_decoder.mjs").read_text(encoding="utf-8")),
        "three/GLTFLoader.js": javascript_uri(loader),
        "three/BufferGeometryUtils.js": javascript_uri(
            (MODULES / "BufferGeometryUtils.js").read_text(encoding="utf-8")
        ),
    }})


def render_script() -> tuple[str, str]:
    """Return import map and renderer script; audio playback remains in visualization."""
    try:
        source = model_uri(config.AVATAR_MODEL_PATH)
        modules = import_map()
        error = ""
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        LOG.exception("Avatar asset preparation failed")
        message = json.dumps(f"3D avatar unavailable. {exc}").replace("</", "<\\/")
        return "{}", f'<script>document.getElementById("modelStatus").textContent={message};</script>'
    script = r'''
<script type="module">
import * as THREE from "three";
import {GLTFLoader} from "three/GLTFLoader.js";
import {MeshoptDecoder} from "avatar/meshopt";
import {applyAPose, disableInvalidMorphTargets} from "avatar/pose";
const host=document.getElementById("avatarScene"),notice=document.getElementById("modelStatus");
const stage=document.getElementById("visual"),audio=document.getElementById("audio");
const modelUri=__MODEL__;
try {
 if(!modelUri)throw Error(__ERROR__||"Avatar model is missing");
 const renderer=new THREE.WebGLRenderer({alpha:true,antialias:true});
 renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,2));
 renderer.outputColorSpace=THREE.SRGBColorSpace;
 host.appendChild(renderer.domElement);
 renderer.domElement.addEventListener("webglcontextlost",event=>{
  event.preventDefault();notice.classList.remove("loaded");
  notice.textContent="3D avatar display was interrupted.";console.error("Avatar WebGL context lost");
 });
 renderer.domElement.addEventListener("webglcontextrestored",()=>{
  renderConfirmed=false;renderFailureLogged=false;loadedAt=performance.now();
  notice.textContent="Restoring 3D avatar...";console.info("Avatar WebGL context restored");
 });
 const scene=new THREE.Scene(),camera=new THREE.PerspectiveCamera(35,1,.01,100);
 scene.add(new THREE.HemisphereLight(0xffffff,0x315442,3.2));
 const key=new THREE.DirectionalLight(0xffffff,2.8);key.position.set(2,3,4);scene.add(key);
 const rim=new THREE.DirectionalLight(0x65ffae,1.2);rim.position.set(-3,1,-3);scene.add(rim);
 let root=null,baseY=0,playbackActive=false;
 const facialTargets=[];
 let loadedAt=0,lastProbe=0,renderConfirmed=false,renderFailureLogged=false;
 let center=new THREE.Vector3(),halfWidth=1,halfHeight=1,halfDepth=.3,context=null,analyser=null,samples=null,spectrum=null,mouth=0,speechPeak=.025;
 let previousSpectrum=null,articulation=0,roundness=0,width=0,closure=0;
 function resize(){
  const width=Math.max(1,host.clientWidth),height=Math.max(1,host.clientHeight);
  renderer.setSize(width,height,false);camera.aspect=width/height;
  const tangent=Math.tan(THREE.MathUtils.degToRad(camera.fov)/2);
  // Hold a head-to-upper-chest framing even on narrow screens; shoulders may crop.
  const distance=Math.max(halfHeight/tangent,
   Math.min(halfWidth/(tangent*camera.aspect),halfHeight/tangent*1.12))*1.05+halfDepth;
  camera.position.set(center.x,center.y,center.z+distance);
  camera.lookAt(center);camera.updateProjectionMatrix();
 }
 new ResizeObserver(resize).observe(host);
 function lightenSkin(root){
  const skinMaterials=new Set(["Penman_Head_BC_UV_Original_Lip_Layout_2048_Mat","MI_PenmanV13_Body_CoveredFeet"]);
  const tinted=new Map();
  root.traverse(node=>{
   if(!node.isMesh)return;
   const materials=Array.isArray(node.material)?node.material:[node.material];
   const updated=materials.map(material=>{
    if(!material||!skinMaterials.has(material.name)||!material.map?.image)return material;
    if(tinted.has(material))return tinted.get(material);
    const image=material.map.image,canvas=document.createElement("canvas");
    canvas.width=image.width;canvas.height=image.height;
    const ctx=canvas.getContext("2d");ctx.drawImage(image,0,0);
    ctx.fillStyle="rgba(255,230,218,0.24)";ctx.fillRect(0,0,canvas.width,canvas.height);
    const copy=material.clone(),map=material.map.clone();map.image=canvas;map.needsUpdate=true;
    copy.map=map;tinted.set(material,copy);return copy;
   });
   node.material=Array.isArray(node.material)?updated:updated[0];
  });
 }
 new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).load(modelUri,gltf=>{
  root=gltf.scene;
  lightenSkin(root);
  disableInvalidMorphTargets(root);
  if(__APOSE__){
   const pose=applyAPose(root,__ARMANGLE__);
   if(!pose.applied)console.warn("Avatar A-pose unavailable:",pose.reason);
  }
  root.updateMatrixWorld(true);
  root.traverse(node=>{if(node.isSkinnedMesh)node.updateMatrixWorld(true)});
  root.traverse(node=>{
   if(!node.isMesh||!node.morphTargetInfluences)return;
   node.morphTargetInfluences.fill(0);
   const dictionary=node.morphTargetDictionary||{};
   if(Object.keys(dictionary).some(name=>name==="jawOpen"||name==="aa"))facialTargets.push({node,dictionary});
  });
  const box=new THREE.Box3().setFromObject(root);
  if(box.isEmpty()){notice.textContent="3D avatar has no visible geometry";console.error("Avatar model has no visible geometry");return}
  const size=box.getSize(new THREE.Vector3()),origin=box.getCenter(new THREE.Vector3());
  root.scale.setScalar(2.4/Math.max(size.x,size.y,size.z,.001));
  root.position.copy(origin.multiplyScalar(-root.scale.x));baseY=root.position.y;scene.add(root);
  const fitted=new THREE.Box3().setFromObject(root);
  center=fitted.getCenter(new THREE.Vector3());
  const fittedSize=fitted.getSize(new THREE.Vector3());
  center.y=fitted.max.y-fittedSize.y*__HEAD__;
  halfWidth=fittedSize.x*__WIDTH__;halfHeight=fittedSize.y*__HEIGHT__;halfDepth=fittedSize.z*.15;
  resize();loadedAt=performance.now();
 },undefined,error=>{notice.textContent="3D avatar could not load. Check browser console.";console.error("Avatar GLTF load failed",error)});
 async function prepareAudioGraph(){
  try{
   if(!context){context=new AudioContext();analyser=context.createAnalyser();analyser.fftSize=1024;
    samples=new Float32Array(analyser.fftSize);spectrum=new Uint8Array(analyser.frequencyBinCount);
    previousSpectrum=new Uint8Array(analyser.frequencyBinCount);
    const source=context.createMediaElementSource(audio);
    source.connect(analyser);analyser.connect(context.destination)}
   if(context.state==="suspended")await context.resume();
  }catch(error){console.warn("Audio analysis unavailable; mouth stays neutral",error)}
 }
 const speechNames=["aa","jawOpen","mouthFunnel","mouthPucker","mouthStretchLeft","mouthStretchRight","mouthClose","mouthLowerDownLeft","mouthLowerDownRight","mouthUpperUpLeft","mouthUpperUpRight"];
 function setFace(name,value){for(const {node,dictionary} of facialTargets){const index=dictionary[name];if(index!==undefined)node.morphTargetInfluences[index]=Math.max(0,Math.min(1,value))}}
 const expressionValues=new Map();
 function easeFace(name,target,delta,speed=7){const current=expressionValues.get(name)||0;
  const value=current+(target-current)*(1-Math.exp(-Math.min(delta,.1)*speed));
  expressionValues.set(name,value);setFace(name,value)}
 function resetMouth(){mouth=0;articulation=0;roundness=0;width=0;closure=0;
  previousSpectrum?.fill(0);for(const name of speechNames)setFace(name,0)}
 function stopMouth(){playbackActive=false;speechPeak=.025;resetMouth()}
 audio.addEventListener("playing",()=>{playbackActive=true});
 for(const event of ["pause","ended","emptied","error","waiting","seeking","loadstart"])
  audio.addEventListener(event,stopMouth);
 document.addEventListener("visibilitychange",resetMouth);
 window.prepareAvatarAudio=prepareAudioGraph;
 audio.addEventListener("play",prepareAudioGraph);
 if(!audio.paused)prepareAudioGraph();
 const clock=new THREE.Clock();let lastState="",stateChangedAt=0;
 function frame(now){
  requestAnimationFrame(frame);const delta=clock.getDelta(),time=now/1000,state=stage.dataset.state;
  if(state!==lastState){lastState=state;stateChangedAt=time}
  const stateAge=time-stateChangedAt;
  if(root){
   const thought=state==="processing"?Math.sin(Math.min(stateAge/1.2,1)*Math.PI/2):0;
   const nod=state==="listening"&&stateAge<.7?Math.sin(Math.PI*stateAge/.7)*.028:0;
   const turn=thought*.018*Math.sin(time*.43)+(state==="speaking"?.022*Math.sin(time*.48):0);
   const targetX=nod+thought*.014+(state==="speaking"?.006*Math.sin(time*1.7):0);
   const settle=1-Math.exp(-Math.min(delta,.1)*5);
   root.rotation.y+=(turn-root.rotation.y)*settle;
   root.rotation.x+=(targetX-root.rotation.x)*settle;
   root.rotation.z+=((state==="speaking"&&stage.dataset.delivery==="warm"?-.009:0)-root.rotation.z)*settle;
   root.position.y=baseY+Math.sin(time*(state==="listening"?1.8:1.1))*.013;
  }
  // Eye contact, slight thought glances and nonuniform blinks track the turn state.
  const blinkPhase=(time+.28*Math.sin(time*.61))%4.3;
  const blink=blinkPhase<.16?Math.sin(Math.PI*blinkPhase/.16):0;
  setFace("eyeBlinkLeft",blink);setFace("eyeBlinkRight",blink*.97);
  const glance=state==="processing"&&stateAge>.6?Math.max(0,Math.sin(time*1.2))*.11:0;
  const audienceGaze=state==="speaking"?.075*Math.sin(time*.48):0;
  easeFace("eyeLookInLeft",glance+Math.max(0,audienceGaze),delta);
  easeFace("eyeLookOutRight",glance+Math.max(0,audienceGaze),delta);
  easeFace("eyeLookOutLeft",Math.max(0,-audienceGaze),delta);
  easeFace("eyeLookInRight",Math.max(0,-audienceGaze),delta);
  easeFace("eyeLookDownLeft",state==="processing"?glance*.35:0,delta);
  easeFace("eyeLookDownRight",state==="processing"?glance*.35:0,delta);
  const smile=state==="speaking"?0:state==="listening"?.075:state==="idle"?.04:.025;
  easeFace("mouthSmileLeft",smile,delta);easeFace("mouthSmileRight",smile*.95,delta);
  easeFace("browInnerUp",state==="listening"?.16:state==="processing"?.075:.025,delta);
  easeFace("browOuterUpLeft",state==="listening"?.06:0,delta);
  easeFace("browOuterUpRight",state==="listening"?.055:0,delta);
  easeFace("eyeSquintLeft",state==="speaking"?.045:0,delta);
  easeFace("eyeSquintRight",state==="speaking"?.04:0,delta);
  let energy=0,rounded=0,wide=0,consonant=0;
  const speaking=playbackActive&&!audio.paused&&!audio.ended&&!audio.seeking&&
   audio.readyState>=3&&!document.hidden&&analyser&&context?.state==="running";
  if(speaking){
   analyser.getFloatTimeDomainData(samples);let sum=0;
   for(const sample of samples)sum+=sample*sample;
   const rms=Math.sqrt(sum/samples.length);
   // Normalize quiet TTS against its recent peak instead of discarding it at .025 RMS.
   // A fixed floor prevents silence/background hiss from becoming a full mouth opening.
   speechPeak=Math.max(.025,rms,speechPeak*Math.exp(-Math.min(delta,.1)*.7));
   energy=rms<=.0025?0:Math.min(1,(rms-.0025)/(speechPeak-.0025));
   analyser.getByteFrequencyData(spectrum);
   // Speech bands and spectral change distinguish open vowels from narrow vowels
   // and consonant onsets. These are acoustic estimates, not phoneme alignment.
   let bass=0,mid=0,treble=0,flux=0;
   for(let i=2;i<7;i++)bass+=spectrum[i];
   for(let i=7;i<30;i++)mid+=spectrum[i];
   for(let i=30;i<110;i++)treble+=spectrum[i];
   for(let i=3;i<90;i++)flux+=Math.max(0,spectrum[i]-previousSpectrum[i]);
   previousSpectrum.set(spectrum);
   bass/=5;mid/=23;treble/=80;
   const total=bass+mid+treble+1;
   rounded=Math.min(1,Math.max(0,(bass/total-.28)*2.5));
   wide=Math.min(1,Math.max(0,(mid/total-.28)*2.2));
   consonant=Math.min(1,(treble/total)*1.8+flux/650);
  }
  // Audio-reactive opening only: this does not infer phonemes.
  if(!speaking)resetMouth();
  else {
   const follow=(current,target,speed)=>current+(target-current)*(1-Math.exp(-Math.min(delta,.1)*speed));
   articulation=follow(articulation,energy,energy>articulation?25:20);
   roundness=follow(roundness,rounded,16);width=follow(width,wide,17);
   // Briefly bring the lips together at weak, noisy transitions instead of
   // keeping the jaw open for the entire sentence.
   closure=follow(closure,energy<.22&&consonant>.28?consonant*.65:0,25);
   mouth=follow(mouth,articulation*(1-.48*consonant)*(1-.75*closure),22);
   const open=mouth*.48;
   setFace("aa",open);setFace("jawOpen",open);
   setFace("mouthFunnel",articulation*roundness*.4);
   setFace("mouthPucker",articulation*roundness*.25);
   setFace("mouthStretchLeft",articulation*width*.15);
   setFace("mouthStretchRight",articulation*width*.15);
   setFace("mouthLowerDownLeft",open*.12);setFace("mouthLowerDownRight",open*.12);
   setFace("mouthUpperUpLeft",open*.08);setFace("mouthUpperUpRight",open*.08);
   setFace("mouthClose",closure*.45);
  }
  renderer.render(scene,camera);
  if(root&&!renderConfirmed&&now-lastProbe>250){
   lastProbe=now;
   const gl=renderer.getContext(),pixel=new Uint8Array(4),canvas=renderer.domElement;
   let visible=false;
   for(let y=0;y<8&&!visible;y++)for(let x=0;x<8;x++){
    gl.readPixels(Math.floor((x+.5)*canvas.width/8),Math.floor((y+.5)*canvas.height/8),
      1,1,gl.RGBA,gl.UNSIGNED_BYTE,pixel);
    if(pixel[3]>0){visible=true;break}
   }
   if(visible){renderConfirmed=true;notice.classList.add("loaded")}
   else if(now-loadedAt>2500&&!renderFailureLogged){
    renderFailureLogged=true;notice.textContent="3D avatar loaded but could not render. Check browser console.";
    console.error("Avatar produced no visible WebGL pixels",{drawCalls:renderer.info.render.calls,
      triangles:renderer.info.render.triangles,glError:gl.getError()});
   }
  }
 }
 requestAnimationFrame(frame);
}catch(error){notice.textContent="3D avatar renderer unavailable. Check browser console.";console.error("Avatar renderer failed",error)}
</script>'''
    return modules, script.replace("__MODEL__", json.dumps(source)).replace("__ERROR__", json.dumps(error)).replace("__HEAD__", str(config.AVATAR_HEAD_FRACTION)).replace("__WIDTH__", str(config.AVATAR_WIDTH_FRACTION)).replace("__HEIGHT__", str(config.AVATAR_HEIGHT_FRACTION)).replace("__APOSE__", json.dumps(config.AVATAR_A_POSE)).replace("__ARMANGLE__", json.dumps(config.AVATAR_ARM_LOWERING_DEGREES))
