import {it,expect} from 'vitest';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {ProviderUsagePanel} from './ui/ProviderUsagePanel';
import type {State} from './ui/types';

const provider={available:true,ordinaryUsageAllowed:true,primary:{usedPercent:52,remainingPercent:48,windowDurationMins:10080,resetsAt:'2026-12-02T20:25:07Z'},secondary:null,limitsById:[{limitId:'otherModel',primary:{usedPercent:25,remainingPercent:75,windowDurationMins:60,resetsAt:'2026-11-29T06:00:00Z'},secondary:null,spendControlReached:false}],credits:{hasCredits:false,unlimited:false,balance:'0'},spendControlReached:false,rateLimitReachedType:null,freeResetAvailableCount:1,observedAt:'2026-11-29T04:59:14Z',retrievalStatus:'fresh' as const,nextRefreshAt:'2026-11-29T05:04:14Z',lastError:null};
const state=(value:State['providerUsage']):State=>({generatedAt:'2026-11-29T05:00:00Z',providerUsage:value});

it('renders actual provider windows next to local-capacity language without implying a token balance',()=>{
 const html=renderToStaticMarkup(React.createElement(ProviderUsagePanel,{data:state(provider)}));
 for(const phrase of ['Codex Provider Usage','52%','48%','10080 minutes','Free full resets available','otherModel','Shared provider subscription windows'])expect(html).toContain(phrase);
 expect(html).not.toContain('private-account');
});
it('labels unavailable and stale observations without turning missing values into zero',()=>{
 const unavailable=renderToStaticMarkup(React.createElement(ProviderUsagePanel,{data:state(undefined)}));
 expect(unavailable).toContain('Provider usage is unavailable');expect(unavailable).not.toContain('0%');
 const stale=renderToStaticMarkup(React.createElement(ProviderUsagePanel,{data:state({...provider,retrievalStatus:'stale',available:false})}));
 expect(stale).toContain('Provider reading is stale');expect(stale).toContain('Unavailable from current observation');
});
