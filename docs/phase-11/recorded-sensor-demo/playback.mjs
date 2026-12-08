// One scheduled callback while playing, none while paused or invalidated.
export class PlaybackLoop{
  constructor(request,cancel,advance,onError){Object.assign(this,{request,cancel,advance,onError,frame:null,previous:null,generation:0});}
  start(){if(this.frame!==null)return;this.previous=null;const generation=++this.generation;this.schedule(generation);}
  schedule(generation){this.frame=this.request(now=>{if(generation!==this.generation)return;this.frame=null;const dt=this.previous===null?0:Math.min(Math.max(0,(now-this.previous)/1000),.25);this.previous=now;
    try{const playing=this.advance(dt);if(generation!==this.generation)return;if(playing)this.schedule(generation);else this.stop();}catch(error){this.stop();this.onError(error);}});}
  stop(){this.generation++;if(this.frame!==null)this.cancel(this.frame);this.frame=null;this.previous=null;}
}
