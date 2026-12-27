import test from 'node:test';
import assert from 'node:assert/strict';
import {compose,normalize} from './native-color.mjs';

test('signed multiply rounds negative fractions down and respects matrix order',()=>{
  const a=[255,1,0,0,256,0,0,0,256],b=[256,0,0,-1,257,0,0,0,256];
  assert.deepEqual(compose(a,b),[254,1,0,-1,257,0,0,0,256]);
  assert.notDeepEqual(compose(a,b),compose(b,a));
});

test('row normalization truncates toward zero and restores diagonal',()=>{
  assert.deepEqual(normalize([256,-1,1,0,0,0,100,-50,-49]),
    [128,0,0,0,128,0,511,-511,128]);
});
