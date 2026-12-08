import {heightField} from '../../../js/height-field.js';
// The fixed 8 x 8 topology keeps geometry/attribute ownership across frames.
export function createMaterialSurface(THREE,root,map,colour){
  const geometry=new THREE.BufferGeometry(),mesh=new THREE.Mesh(geometry,new THREE.MeshStandardMaterial({map,color:colour,roughness:1}));root.add(mesh);mesh.receiveShadow=mesh.castShadow=true;
  const update=(cells,x,y,dx=.5,dy=.5)=>{
    const field=heightField(cells,8,8,dx,dy);let position=geometry.getAttribute('position'),uv=geometry.getAttribute('uv');
    if(!position){position=new THREE.Float32BufferAttribute(new Float32Array(field.positions.length),3);uv=new THREE.Float32BufferAttribute(new Float32Array(field.positions.length/3*2),2);geometry.setAttribute('position',position);geometry.setAttribute('uv',uv);}
    if(position.array.length!==field.positions.length)throw Error('Recorded material topology differs');
    position.array.set(field.positions);for(let i=0,j=0;i<field.positions.length;i+=3){uv.array[j++]=field.positions[i];uv.array[j++]=-field.positions[i+2];}
    position.needsUpdate=uv.needsUpdate=true;geometry.computeVertexNormals();mesh.visible=field.volume>1e-12;mesh.position.set(x,.008,-y);return field;
  };
  update.mesh=mesh;return update;
}
