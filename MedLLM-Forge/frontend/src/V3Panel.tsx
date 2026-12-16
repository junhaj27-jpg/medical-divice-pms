import {useEffect,useState} from 'react';
import {apiV3,api} from './api';
import VoicePanel from './VoicePanel';
import AttentionHeatmap from './AttentionHeatmap';
export const v3Menus=['Mini Transformer','Attention Lab','GPU Scheduler','Dynamic Batching','Golden Regression','Multi-LoRA','Prompt Registry','Model Drift','Feedback Review','Kernel Lab','Retraining','Multimodal AI','Voice AI','Kubernetes','API & SDK','Reports'];
const specs:Record<string,{path:string;method:string;input:unknown;description:string}>={
 'Mini Transformer':{path:'/transformer/inspect',method:'GET',input:{},description:'직접 구현한 RoPE · RMSNorm · SwiGLU · GQA 구조입니다. 초기 가중치는 사전 학습 모델이 아닙니다.'},
 'Attention Lab':{path:'/attention/benchmark',method:'POST',input:{lengths:[128,256],repeats:3},description:'동일 head 구성과 동일 가중치에서 manual/SDPA를 비교합니다. CPU 수치를 GPU 성능으로 해석하지 않습니다.'},
 'GPU Scheduler':{path:'/scheduler/status',method:'GET',input:{},description:'기존 jobs/Celery 큐의 예약 메타데이터입니다. GPU 실물 실행은 아직 검증되지 않았습니다.'},
 'Prompt Registry':{path:'/prompts',method:'POST',input:{name:'Synthetic evidence review',kind:'review',content:'Review evidence: {document}',variables:{document:'string'}},description:'변수 타입과 이름을 엄격히 검사하고 수정 시 새 버전을 생성합니다.'},
 'Feedback Review':{path:'/feedback',method:'POST',input:{rating:4,liked:true,corrected_answer:'Synthetic evidence requires review.',source:'synthetic:S1'},description:'피드백은 검토 대기 상태로 저장됩니다. 전문가 승인·PII·품질·중복 검사를 거친 후보만 내보냅니다.'},
 'Model Drift':{path:'/drift/baselines',method:'POST',input:{name:'synthetic-length-baseline',values:Array.from({length:40},(_,i)=>i+1)},description:'PSI/JSD/KS와 EWMA로 분포 변화를 계산합니다. 표본 부족 시 판단을 유보하고 품질 저하와 구분합니다.'}
};
const limitations:Record<string,string>={
 'Dynamic Batching':'실제 Mini Transformer의 패딩·길이별 배칭, 요청 순서, 제한 큐, 개별 타임아웃은 Python 모듈과 테스트로 구현했습니다. 토큰 스트리밍 통합과 vLLM 성능 비교는 미완료입니다.',
 'Golden Regression':'고정 JSON·필드 F1·인용·치명 오류와 P95 회귀 게이트를 구현했습니다. 목표 JSON 98%, F1 90%는 달성 실측값이 아닙니다. 기준 지연이 없으면 승격을 차단합니다.',
 'Multi-LoRA':'Mini Transformer Q/V에 요청별 LoRA를 적용하며 base 가중치를 변경하지 않습니다. CPU 동시 요청 격리 테스트가 있으며 GPU 어댑터 메모리 실측은 미완료입니다.',
 'Kernel Lab':'CPU 참조와 GPU/Triton 경로를 구분합니다. 이 환경은 CUDA GPU가 없습니다.',
 'Retraining':'자동 운영 배포는 비활성입니다. 고정 golden set 누수 방지와 사람의 검토가 필요합니다.',
 'Multimodal AI':'선택적 로컬 OCR/STT 의존성과 모델이 필요합니다. 외부 전송·진단 기능은 없습니다.',
 'Voice AI':'실시간 마이크 입력 통합은 미완료입니다. 녹음과 외부 전송은 기본 비활성입니다.',
 'Kubernetes':'클러스터 배포는 실행하지 않습니다. 운영 Secret과 GPU 노드는 별도 설정이 필요합니다.',
 'API & SDK':'sdk/python의 ForgeClient · AsyncForgeClient는 실제 API, SSE, 시간 제한, 타입 및 예외를 지원합니다. POST 작업은 자동 재시도하지 않습니다.',
 'Reports':'측정 결과와 목표·시뮬레이션·미구현 상태를 별도로 기록합니다. V3_TEST_REPORT와 V3_PERFORMANCE_REPORT를 확인하세요.'
};
export default function V3Panel({page,apiKey}:{page:string;apiKey:string}){
 const spec=specs[page];const [input,setInput]=useState('');const [result,setResult]=useState<any>(null);const [error,setError]=useState('');const [busy,setBusy]=useState(false);
 useEffect(()=>{setInput(JSON.stringify(spec?.input??{},null,2));setResult(null);setError('');},[page]);
 async function run(path=spec?.path,method=spec?.method,payload?:unknown){setBusy(true);setError('');try{setResult(await apiV3(path!,apiKey,{method,body:method==='GET'?undefined:JSON.stringify(payload??JSON.parse(input))}));}catch(e){setError((e as Error).message);}finally{setBusy(false);}}
 if(page==='Voice AI')return <VoicePanel apiKey={apiKey}/>;
 return <><section className="panel form"><span className="badge">V3 · LOCAL ENGINEERING</span><h2>{page}</h2><p>{spec?.description??limitations[page]}</p>{spec&&<>{spec.method!=='GET'&&<textarea aria-label="V3 요청 JSON" rows={10} value={input} onChange={e=>setInput(e.target.value)}/>}<button disabled={!apiKey||busy} onClick={()=>run()}>{busy?'실행 중':'실제 API 실행'}</button></>}{page==='Mini Transformer'&&<button disabled={!apiKey||busy} onClick={()=>run('/transformer/train','POST',{texts:['Synthetic CAPA evidence requires review.','Approval requires expert evidence review.'],steps:20})}>Tiny CPU 학습 작업 생성</button>}{page==='Attention Lab'&&<p>작업 결과는 아래 ID로 조회합니다. FlashAttention은 CUDA에서만 측정할 수 있습니다.</p>}{error&&<div role="alert" className="notice">{error}</div>}</section>{result&&<section className="panel form"><h2>실행 결과</h2>{result.id&&['transformer_train','attention_benchmark'].includes(result.kind)&&<button disabled={busy} onClick={async()=>{setBusy(true);try{setResult(await api('/jobs/'+result.id,apiKey));}catch(e){setError((e as Error).message);}finally{setBusy(false);}}}>작업 상태 조회</button>}{result.kind==='transformer_train'&&result.status==='VERIFIED'&&<button disabled={busy} onClick={()=>run('/transformer/'+result.id+'/generate','POST',{prompt:'Synthetic CAPA review:',max_tokens:16})}>학습 체크포인트로 생성 · Attention 보기</button>}{result.first_layer_first_head_attention&&<AttentionHeatmap weights={result.first_layer_first_head_attention}/>}<pre className="v3-result">{JSON.stringify(result,null,2)}</pre></section>}</>;
}
