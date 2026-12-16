import {ResponsiveContainer,LineChart,Line,XAxis,YAxis,Tooltip,CartesianGrid} from 'recharts';
export default function V4ChartsExtra({result}:{result:any}){
 const timeline=result?.timeline||[];
 const gpu=timeline.flatMap((row:any)=>(row.gpu_utilization_samples||[]).map((sample:any)=>({...sample,iteration:row.iteration})));
 const completed=(result?.results||[]).filter((row:any)=>row.status==='COMPLETED'&&typeof row.completed_at_s==='number');
 const elapsed=result?.summary?.elapsed_s||0;
 const bins=completed.length&&elapsed>0?Array.from({length:Math.min(1000,Math.ceil(elapsed))},(_,index)=>{const duration=Math.min(1,elapsed-index);return {time:index,requests_per_second:completed.filter((row:any)=>Math.floor(row.completed_at_s)===index).length/duration};}):[];
 const rates=(result?.namespaces||[]).filter((row:any)=>typeof row.hit_rate==='number').map((row:any)=>({...row,percent:row.hit_rate*100}));
 return <>{bins.length>0&&<section className="panel form"><h2>Throughput · 실제 완료 요청/관찰 시간</h2><ResponsiveContainer width="100%" height={230}><LineChart data={bins}><CartesianGrid stroke="#30374c"/><XAxis dataKey="time" unit=" s"/><YAxis unit=" req/s"/><Tooltip/><Line type="stepAfter" dataKey="requests_per_second" stroke="#45b8a5"/></LineChart></ResponsiveContainer><p>1초 구간의 실제 완료 요청 수를 관찰된 구간 길이로 나눕니다. 마지막 구간은 실제 측정 시간만 사용합니다.</p></section>}
 {timeline.length>0&&<section className="panel form"><h2>GPU Utilization Heatmap</h2>{gpu.length?<><div className="gpu-heatmap">{gpu.map((sample:any,index:number)=><div key={index} style={{background:`rgba(69,184,165,${Math.max(0,Math.min(1,sample.utilization_percent/100))})`}} title={`NVML physical GPU ${sample.nvml_index}, iteration ${sample.iteration}`}><span>GPU {sample.nvml_index}</span><strong>{sample.utilization_percent}%</strong><small>반복 {sample.iteration}</small></div>)}</div><p>NVML physical index 기준의 시스템 사용률입니다. 모델 단독 사용률이나 CUDA 논리 index로 해석하지 않습니다.</p></>:<p className="badge">미지원 또는 미측정 · 실제 GPU 표본 없음</p>}</section>}
 {rates.length>0&&<section className="panel form"><h2>Cache Hit Rate · 관측 scope별 %</h2><ResponsiveContainer width="100%" height={220}><LineChart data={rates}><XAxis dataKey="namespace_hash" hide/><YAxis domain={[0,100]} unit="%"/><Tooltip/><Line dataKey="percent" stroke="#45b8a5"/></LineChart></ResponsiveContainer><p>현재 프로세스가 보관하는 인증된 사용자 scope의 관측값입니다.</p></section>}</>;
}
