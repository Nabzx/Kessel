// Bound both stream size and request lifetime without creating a service.
const reason=signal=>signal.reason||Error('Recorded asset read cancelled');
async function abortable(promise,signal){if(!signal)return promise;signal.throwIfAborted();let listener;try{return await Promise.race([promise,new Promise((_,reject)=>{listener=()=>reject(reason(signal));signal.addEventListener('abort',listener,{once:true});})]);}finally{signal.removeEventListener('abort',listener);}}
export async function readStream(stream,limit,signal){
  if(!Number.isInteger(limit)||limit<=0||!stream?.getReader)throw Error('Readable bounded recording stream required');signal?.throwIfAborted();
  const reader=stream.getReader(),chunks=[];let size=0,complete=false;
  const cancel=()=>{reader.cancel(reason(signal)).catch(()=>{});};signal?.addEventListener('abort',cancel,{once:true});
  try{while(true){const {done,value}=await abortable(reader.read(),signal);signal?.throwIfAborted();if(done){complete=true;break;}size+=value.byteLength;if(size>limit)throw Error('Recording exceeds its byte limit');chunks.push(value);}}
  finally{signal?.removeEventListener('abort',cancel);if(!complete)reader.cancel().catch(()=>{});reader.releaseLock();}
  const result=new Uint8Array(size);let at=0;for(const chunk of chunks){result.set(chunk,at);at+=chunk.length;}return result;
}
export async function readAsset(url,{fetcher=fetch,limit,signal,timeoutMs=15000,timers=globalThis}={}){
  if(!Number.isFinite(timeoutMs)||timeoutMs<=0||timeoutMs>60000)throw Error('Finite recorded read deadline required');signal?.throwIfAborted();
  const controller=new AbortController(),cancel=()=>controller.abort(reason(signal));signal?.addEventListener('abort',cancel,{once:true});
  const timer=timers.setTimeout(()=>controller.abort(Error('Recorded asset read timed out. Retry the recording.')),timeoutMs);
  try{const response=await abortable(fetcher(url,{cache:'no-store',signal:controller.signal}),controller.signal);if(!response.ok)throw Error('Recorded asset unavailable');return await readStream(response.body,limit,controller.signal);}
  finally{timers.clearTimeout(timer);signal?.removeEventListener('abort',cancel);}
}
