// Dispose only this viewer's reachable resources, once even when shared by rigs.
export class SceneDisposal{
  constructor(){this.seen=new WeakSet();}
  release(root,renderer){const counts={geometry:0,material:0,texture:0,target:0,renderer:0,errors:0};
    const dispose=(value,kind)=>{if(!value||typeof value.dispose!=='function'||this.seen.has(value))return;this.seen.add(value);try{value.dispose();counts[kind]++;}catch{counts.errors++;}};
    root?.traverse(node=>{dispose(node.geometry,'geometry');const materials=Array.isArray(node.material)?node.material:[node.material];for(const material of materials){if(!material)continue;for(const value of Object.values(material))if(value?.isTexture)dispose(value,'texture');dispose(material,'material');}dispose(node.shadow?.map,'target');dispose(node.shadow?.mapPass,'target');});
    dispose(renderer,'renderer');return counts;
  }
}
