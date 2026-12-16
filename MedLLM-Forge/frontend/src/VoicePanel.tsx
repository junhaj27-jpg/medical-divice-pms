import {useEffect,useRef,useState} from 'react';
export default function VoicePanel({apiKey}:{apiKey:string}){
 const [consent,setConsent]=useState(false),[active,setActive]=useState(false),[events,setEvents]=useState<unknown[]>([]);
 const cleanup=useRef<()=>void>(()=>{});
 useEffect(()=>()=>cleanup.current(),[]);
 async function start(){
  if(!consent||!apiKey)return;
  setEvents([]);setActive(true);
  const socket=new WebSocket(`${location.protocol==='https:'?'wss':'ws'}://${location.host}/api/v3/ws/audio`);
  let stream:MediaStream|undefined,context:AudioContext|undefined,node:ScriptProcessorNode|undefined;
  cleanup.current=()=>{node?.disconnect();stream?.getTracks().forEach(track=>track.stop());context?.close();if(socket.readyState===WebSocket.OPEN){socket.send('stop');socket.close();}setActive(false);};
  socket.onopen=()=>{socket.send(JSON.stringify({token:apiKey,consent:true,sample_rate:16000}));};
  socket.onmessage=async event=>{
   const message=JSON.parse(event.data);setEvents(rows=>[...rows,message]);
   if(message.status!=='READY')return;
   try{
    stream=await navigator.mediaDevices.getUserMedia({audio:true});context=new AudioContext();
    const source=context.createMediaStreamSource(stream);node=context.createScriptProcessor(4096,1,1);
    node.onaudioprocess=event=>{
     const samples=event.inputBuffer.getChannelData(0),ratio=context!.sampleRate/16000;
     const pcm=new Int16Array(Math.floor(samples.length/ratio));
     for(let i=0;i<pcm.length;i++){const value=Math.max(-1,Math.min(1,samples[Math.floor(i*ratio)]));pcm[i]=value<0?value*32768:value*32767;}
     if(socket.readyState===WebSocket.OPEN&&socket.bufferedAmount<64000)socket.send(pcm.buffer);
    };
    source.connect(node);node.connect(context.destination);setActive(true);
   }catch(error){setEvents(rows=>[...rows,{error:String(error)}]);cleanup.current();}
  };
  socket.onclose=()=>{node?.disconnect();stream?.getTracks().forEach(track=>track.stop());context?.close();setActive(false);};
  socket.onerror=()=>setEvents(rows=>[...rows,{error:'Local audio connection failed'}]);
 }
 return <section className="panel form"><h2>Voice AI · 로컬 처리</h2><p>16 kHz PCM · VAD · 로컬 STT · PII 마스킹. 오디오는 메모리에서 처리하고 녹음 파일을 저장하지 않습니다. 외부 서버로 자동 전송하지 않습니다.</p><label><input type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)}/>마이크 사용 및 현재 로컬 서버의 일시적 오디오 처리에 동의합니다.</label><div className="actions"><button disabled={!consent||!apiKey||active} onClick={start}>마이크 연결</button><button disabled={!active} onClick={()=>cleanup.current()}>중지</button></div><pre className="v3-result">{JSON.stringify(events,null,2)}</pre><p>브라우저 권한은 연결 시 요청합니다. 승인된 로컬 Whisper 모델이 없으면 시작 전에 차단합니다.</p></section>;
}
