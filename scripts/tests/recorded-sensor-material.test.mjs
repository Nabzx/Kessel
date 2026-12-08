import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from '../../assets/vendor/three.module.js';
import {heightField} from '../../js/height-field.js';
import {createMaterialSurface} from '../../docs/phase-11/recorded-sensor-demo/material.mjs';
test('persistent material buffers retain the original physical positions, holes and volumes',()=>{
  const root=new THREE.Group(),update=createMaterialSurface(THREE,root,null,0),mesh=update.mesh;let disposed=0;mesh.geometry.addEventListener('dispose',()=>disposed++);let position,uv,normal;
  const fields=[Array(64).fill(0),Array(64).fill(.6),Array.from({length:64},(_,i)=>i%4?i/100:0),Array(64).fill(0)];
  for(const cells of fields){const expected=heightField(cells),actual=update(cells,1,2);assert.deepEqual(actual.cellVolumes,expected.cellVolumes);assert.equal(actual.volume,expected.volume);
    const p=mesh.geometry.getAttribute('position'),u=mesh.geometry.getAttribute('uv'),n=mesh.geometry.getAttribute('normal');
    assert.deepEqual(p.array,new Float32Array(expected.positions));assert.ok([...n.array].every(Number.isFinite));
    const expectedUV=[];for(let i=0;i<expected.positions.length;i+=3)expectedUV.push(expected.positions[i],-expected.positions[i+2]);assert.deepEqual(u.array,new Float32Array(expectedUV));
    if(position){assert.equal(p,position);assert.equal(u,uv);assert.equal(n,normal);}position=p;uv=u;normal=n;
    assert.equal(mesh.visible,actual.volume>1e-12);assert.deepEqual(mesh.position.toArray(),[1,.008,-2]);
  }
  assert.equal(root.children.length,1);assert.equal(disposed,0);
});
test('changed cell footprints update values without reallocating geometry',()=>{const update=createMaterialSurface(THREE,new THREE.Group(),null,0),cells=Array(64).fill(.2);update(cells,0,0);const geometry=update.mesh.geometry,position=geometry.getAttribute('position');const f=update(cells,2,3,1,.25);assert.equal(update.mesh.geometry,geometry);assert.equal(geometry.getAttribute('position'),position);assert.ok(Math.abs(f.volume-64*.2*.25)<1e-9);});
