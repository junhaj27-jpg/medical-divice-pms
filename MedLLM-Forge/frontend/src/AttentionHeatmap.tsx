export default function AttentionHeatmap({weights}:{weights:number[][]}){
 const rows=weights.slice(0,64).map(row=>row.slice(0,64)),size=rows.length;
 return <figure><figcaption>실제 attention · 첫 layer / 첫 head · 최대 64 byte tokens</figcaption><svg role="img" aria-label="실측 attention 가중치" viewBox={`0 0 ${size} ${size}`} style={{width:'min(100%,520px)',background:'#111827'}}>{rows.flatMap((row,y)=>row.map((weight,x)=><rect key={`${x}-${y}`} x={x} y={y} width={1} height={1} fill={`rgba(167,139,250,${Math.max(0,Math.min(1,weight))})`}><title>{`Q${y} → K${x}: ${weight.toFixed(6)}`}</title></rect>))}</svg><p>상삼각형은 causal mask로 0입니다. 색 농도는 실제 확률이며 의미적 설명을 보장하지 않습니다.</p></figure>;
}
