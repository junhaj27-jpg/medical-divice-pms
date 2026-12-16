import {useState} from 'react';
import {Search,ChevronDown,ChevronRight} from 'lucide-react';

const groups:Record<string,string[]>={
 'Inference Lab':['Custom Inference Engine','Token Visualizer','Traffic Replay','Memory Leak Analysis','Semantic Cache','Hybrid Inference'],
 'Model Research':['Compression Lab','Long Context Lab','Attention Analysis','Source Code Analyzer','Open Source Improvement'],
 'Quality Engineering':['RAG Failure Analysis','Regression Dashboard','Fault Tolerance','Experiment Comparison'],
 'Reports':['Experiment History','Performance Reports','Technical Reports','Portfolio Export'],
 'AI Workspace':['Overview','AI Playground','RAG Studio','Voice AI','Multimodal AI','Agent Workflow'],
 'Model Engineering':['Model Registry','Mini Transformer','Attention Lab','Fine-tuning Studio','Multi-LoRA','Knowledge Distillation','Reinforcement Learning'],
 'Inference Engineering':['Serving Inspector','GPU Scheduler','Dynamic Batching','KV Cache Simulator','Kernel Lab','Model Router','Auto Optimization','Benchmark Lab'],
 'Quality & Evaluation':['Evaluation','Golden Regression','Model Drift','Feedback Review','Prompt Registry','Retraining'],
 'Infrastructure':['GPU Monitor','Distributed Computing','Deployment Manager','Kubernetes','Observability','PyTorch Profiler','Cost Analytics','Incident Analysis','System Logs','Settings'],
 'Developer Tools':['API & SDK','Research Lab','Reports']
};
export default function GroupedNav({page,onSelect}:{page:string;onSelect:(page:string)=>void}){
 const [search,setSearch]=useState('');
 const [collapsed,setCollapsed]=useState<Record<string,boolean>>({});
 return <><div className="nav-search"><Search size={15}/><input aria-label="메뉴 검색" placeholder="메뉴 검색" value={search} onChange={e=>setSearch(e.target.value)}/></div><nav aria-label="Engineering navigation">{Object.entries(groups).map(([group,names])=>{
  const matching=names.filter(name=>name.toLowerCase().includes(search.toLowerCase())||group.toLowerCase().includes(search.toLowerCase()));
  if(!matching.length)return null;
  const closed=collapsed[group]&&!search;
  return <div key={group}><button className="nav-group" aria-expanded={!closed} onClick={()=>setCollapsed({...collapsed,[group]:!collapsed[group]})}>{closed?<ChevronRight size={14}/>:<ChevronDown size={14}/>}<span>{group}</span></button>{!closed&&matching.map(name=><button key={name} className={page===name?'selected':''} onClick={()=>onSelect(name)}>{name}{page===name&&<span className="nav-dot"/>}</button>)}</div>;
 })}</nav></>;
}
