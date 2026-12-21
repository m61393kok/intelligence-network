import React, { useCallback, useEffect, useState } from 'react';
import { call } from './api';
import { DealSearch } from './DealSearch';
import { DealLists, DealPipeline } from './DealLists';
import { DealOutreach } from './DealOutreach';
import { DealInbox } from './DealInbox';
import { BuyersBoard } from './BuyersBoard';

const TABS = [['search', 'Search'], ['lists', 'Lists & notes'], ['pipeline', 'Pipeline'], ['outreach', 'Sequences & meetings'], ['inbox', 'Inbox']];
const STAGES = ['Prospect', 'Contacted', 'Meeting', 'Due diligence', 'Term sheet', 'Funded', 'Passed'];

export const DealRoom = ({ isAdmin = false, isCompany = true }) => {
  const tabs = [...(isCompany ? TABS : []), ...(isAdmin ? [['buyers', 'Buyers']] : [])];
  const [tab, setTab] = useState(tabs[0][0]);
  const [lists, setLists] = useState([]);
  const loadLists = useCallback(() => { if (isCompany) call('/crm/lists').then((d) => setLists(d.lists)).catch(() => {}); }, [isCompany]);
  useEffect(() => { loadLists(); }, [loadLists]);
  return (
    <section data-testid="deal-room">
      <div className="flex flex-wrap gap-4 mb-6 text-[11px] uppercase tracking-[0.2em]">
        {tabs.map(([k, l]) => (
          <button key={k} type="button" onClick={() => setTab(k)} data-testid={`deal-tab-${k}`}
            className={`pb-1 border-b transition-colors ${tab === k ? 'border-white text-white' : 'border-transparent text-zinc-500 hover:text-white'}`}>{l}</button>
        ))}
      </div>
      {tab === 'search' && <DealSearch lists={lists} reloadLists={loadLists} />}
      {tab === 'lists' && <DealLists lists={lists} reload={loadLists} stages={STAGES} />}
      {tab === 'pipeline' && <DealPipeline />}
      {tab === 'outreach' && <DealOutreach />}
      {tab === 'inbox' && <DealInbox />}
      {tab === 'buyers' && <BuyersBoard />}
    </section>
  );
};
