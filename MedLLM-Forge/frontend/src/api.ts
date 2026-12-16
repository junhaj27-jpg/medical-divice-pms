export async function api(path:string, key:string, options:RequestInit={}) { return requestVersion('v1',path,key,options); }
export async function apiV2(path:string,key:string,options:RequestInit={}) { return requestVersion('v2',path,key,options); }
export async function apiV3(path:string,key:string,options:RequestInit={}) { return requestVersion('v3',path,key,options); }
async function requestVersion(version:string,path:string,key:string,options:RequestInit={}) {
  const response=await fetch('/api/'+version+path,{...options,headers:{Authorization:'Bearer '+key,...(options.body instanceof FormData?{}:{'Content-Type':'application/json'}),...options.headers}});
  if(!response.ok) {const body=await response.json().catch(()=>({detail:response.statusText})); throw new Error(typeof body.detail==='string'?body.detail:JSON.stringify(body.detail));}
  return response.json();
}
export function formatBytes(n:number|null|undefined) {return n==null?'미측정':(n/1024**3).toFixed(1)+' GB';}
