import {describe,expect,it} from 'vitest';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {ProductManagement} from './ui/ProductManagement';
import type {ProductSnapshot} from './ui/product.types';

const render=(snapshot:ProductSnapshot,initialRequestId?:string)=>renderToStaticMarkup(React.createElement(ProductManagement,{snapshot,csrf:'test-csrf',refresh:async()=>{},initialRequestId}));

describe('simple product journey',()=>{
 it('shows six owner stages and keeps planning administration out of the default view',()=>{
  const html=render({requests:[],manualPackets:[]});
  for(const stage of ['New Request','Awaiting Approval','Queued','In Development','Ready to Test','Completed'])expect(html).toContain(stage);
  expect(html).toContain('Submit request');
  expect(html).not.toContain('Validate implementation permissions');
  expect(html).not.toContain('Prepare manual test packet');
  expect(html).not.toContain('Request deeper orchestrator analysis');
 });
 it('does not offer build before an exact prepared proposal is ready',()=>{
  const request={id:'request-1',title:'Faster draft',status:'plan_ready',preparedBuild:{requestId:'request-1',requestRevision:1,planFingerprint:'a'.repeat(64),proposalFingerprint:'b'.repeat(64),taskIds:['APP-1'],ready:false,reason:'Exact test grant is being prepared.'}};
  const html=render({requests:[request],manualPackets:[]},request.id);
  expect(html).not.toContain('Approve &amp; Build');
  expect(html).toContain('Exact test grant is being prepared.');
 });
 it('offers one primary build action for a ready exact proposal',()=>{
  const request={id:'request-1',title:'Faster draft',status:'plan_ready',preparedBuild:{requestId:'request-1',requestRevision:1,planFingerprint:'a'.repeat(64),proposalFingerprint:'b'.repeat(64),taskIds:['APP-1'],ready:true}};
  const html=render({requests:[request],manualPackets:[]},request.id);
  expect(html.match(/Approve &amp; Build/g)).toHaveLength(1);
  expect(html).toContain('The implementation tasks, exact permissions and dependencies are prepared for one decision.');
 });
});
