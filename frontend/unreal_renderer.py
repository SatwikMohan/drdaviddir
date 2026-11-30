"""Browser viewport and facial-control sender for an Unreal Pixel Streaming app."""

import json
from urllib.parse import urlparse


def render_script(stream_url: str) -> tuple[str, str]:
    parsed = urlparse(stream_url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("UNREAL_PIXEL_STREAMING_URL must be an HTTP(S) URL")
    url = json.dumps(stream_url).replace("<", "\\u003c")
    return "{}", """<script>
(() => {
 const host=document.getElementById('avatarScene');
 const notice=document.getElementById('modelStatus');
 const frame=document.createElement('iframe');
 frame.title='Unreal avatar';frame.allow='autoplay; fullscreen';
 frame.style.cssText='border:0;width:100%;height:100%;display:block';
 frame.src=__URL__;host.appendChild(frame);
 frame.addEventListener('load',()=>{notice.classList.add('loaded')});
 const stage=document.getElementById('visual'),audio=document.getElementById('audio');
 let context,analyser,samples,source,socket,lastBlink=0;
 const connect=()=>{
  socket=new WebSocket((location.protocol==='https:'?'wss://':'ws://')+location.host+'/avatar-control?role=browser');
  socket.onclose=()=>setTimeout(connect,1500);
 };connect();
 window.prepareAvatarAudio=async()=>{
  if(!context){context=new AudioContext();source=context.createMediaElementSource(audio);analyser=context.createAnalyser();analyser.fftSize=1024;samples=new Uint8Array(analyser.fftSize);source.connect(analyser);analyser.connect(context.destination)}
  if(context.state==='suspended')await context.resume();
 };
 let previous=0;
 function tick(now){
  requestAnimationFrame(tick);
  if(now-previous<50)return;previous=now;
  const state=stage.dataset.state;
  let mouth=0;
  if(analyser&&!audio.paused&&!audio.ended&&context.state==='running'){
   analyser.getByteTimeDomainData(samples);
   let energy=0;for(const sample of samples){const value=(sample-128)/128;energy+=value*value}
   mouth=Math.min(1,Math.max(0,(Math.sqrt(energy/samples.length)-.012)*7));
  }
  const blink=(now-lastBlink>3600&&now-lastBlink<3770)?1:0;
  if(now-lastBlink>=3770)lastBlink=now;
  const morphs={jawOpen:mouth,mouthFunnel:mouth*.22,mouthSmileLeft:state==='listening'?.075:.04,
   mouthSmileRight:state==='listening'?.075:.04,eyeBlinkLeft:blink,eyeBlinkRight:blink,
   browInnerUp:state==='listening'?.16:state==='processing'?.075:.025};
  if(socket?.readyState===WebSocket.OPEN)socket.send(JSON.stringify({type:'face',state,morphs}));
 }
 requestAnimationFrame(tick);
})();
</script>""".replace("__URL__", url)
