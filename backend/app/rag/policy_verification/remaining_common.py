import json,re
from collections import Counter,defaultdict
from pathlib import Path
from bs4 import BeautifulSoup
from .common_validator import (OUTPUT_ROOT, discover_documents, calculate_hash, normalize_text, generate_id, save_json, build_summary, validate_source_url, expand_html_table, ANSWER_VALIDATION_RULES)

def text(node): return node.get_text(' ',strip=True)

def run(airline):
    docs=discover_documents(airline); pending=[]; errors=[]; candidates=[]; counts=Counter()
    domain={'Star_Air':'starair.in','Fly91':'fly91.in','SpiceJet':'spicejet.com','Vistara':'airindia.com'}[airline]
    for d in docs:
        p=Path(d['path']); print('READ:',p.name)
        try:
            if p.suffix.lower()!='.html':
                pending.append(dict(filename=p.name,reason='PDF_TABLE_AND_SCOPE_REVIEW',file_hash=d['file_hash'],retrieval_eligible=False));continue
            s=BeautifulSoup(p.read_bytes(),'html.parser')
            for tag in s.select('script,style,noscript'):tag.decompose()
            canonical=s.select_one('link[rel=canonical]'); meta=s.select_one('meta[name=candidate_source_url]')
            url=canonical.get('href','') if canonical else meta.get('content','') if meta else ''
            status='snapshot_canonical' if canonical else 'candidate_unverified'
            if url.startswith('http://'):url='https://'+url[7:];status='candidate_unverified'
            def hold(reason,**kw):pending.append(dict(filename=p.name,reason=reason,retrieval_eligible=False,**kw))
            def add(q,node,scope='source_specific',category=None,layer='source_evidence',answer=None,**kw):
                a=answer or text(node)
                if not a or not q:return
                if not validate_source_url(url,[domain]):hold('SOURCE_URL_UNVERIFIED',question=q,answer=a);return
                tables=[expand_html_table(t) for t in node.select('table')]
                if tables:kw['table_grids']=tables
                ref=dict(filename=p.name,source_url=url,file_hash=d['file_hash'],source_text=text(node),source_verification=status,**kw)
                conditions=['Saved snapshot; confirm current booking terms','Scope: '+scope,'Preserve fare, route, date, units and exceptions; do not infer missing table cells']
                candidates.append(dict(record_id=generate_id(airline,p.name,q,a,scope),airline=airline,category=category or d['category'],question=q,answer=a,conditions=conditions,travel_scope=scope,text=f'Airline: {airline}\nScope: {scope}\nQuestion: {q}\nAnswer: {a}',source_references=[ref],retrieval_layer=layer,retrieval_eligible=True,development_retrieval_eligible=True,production_retrieval_eligible=False,definitive_answer_eligible=False,requires_answer_validation=True))
            if airline=='Star_Air':
                if 'Section_' in p.name: add(s.title.get_text(strip=True),s.main)
                elif 'Fare_Rules' in p.name:
                    tab=s.select_one('#Ftab1-pane'); tables=tab.select('table'); rows=[[text(c) for c in r.find_all(['td','th'],recursive=False)] for r in tables[0].select('tr')]
                    if rows[1]==['Regular','Flexi','Comfort','Regular','Flexi'] and 'New Policy effective from 16th SEP 26' in text(tab):
                        for i,fee in [(16,'Change'),(17,'Change'),(19,'Cancellation'),(20,'Cancellation')]:
                            row=rows[i][-6:]; assert len(row)==6 and 'Hrs' in row[0]
                            for j,fare in enumerate(['Economy Regular','Economy Flexi','Economy Comfort','Business Regular','Business Flexi']):
                                add(f'{fee} fee for {fare}, {row[0]} before departure?',tab,'source_specific','cancellation_refund','structured_policy',answer=f'Effective 16 September 2026; {fare}; {row[0]} before departure: {row[j+1]}. Per passenger per sector; applicable fare difference, taxes and other charges additional.',raw_row=row,table_index=1)
                    hold('OLDER_FARE_TABLE_CONFLICT_AND_FOOTNOTES',tables=[expand_html_table(t) for t in tables]);counts['fare_tables_preserved']+=len(tables)
                elif 'Travel_FAQs' in p.name:
                    for item in s.select('.accordion-item'):
                        q=item.select_one('.accordion-header');a=item.select_one('.accordion-body')
                        if q and a:add(text(q),a)
                else:
                    for tab in s.select('.tab-pane'):
                        h=tab.find(['h1','h2','h3','h4','h5']);q=text(h) if h else p.stem+' '+str(tab.get('id'))
                        if not text(tab):continue
                        if tab.select('table'):hold('TABLE_SCOPE_REVIEW',section=q,rows=[expand_html_table(t) for t in tab.select('table')]);continue
                        if 'Cancellation_Refund' in p.name and tab.get('id') in ['Ftab3-pane','Ftab4-pane','Ftab5-pane','Ftab9-pane','Ftab17-pane']:continue
                        add(q,tab)
            elif airline=='Fly91':
                node=s.article or s.main
                if node is None:hold('LAYOUT_REVIEW');continue
                q=text(s.h1) if s.h1 else p.stem
                if node.select('table'):
                    hold('TABLE_SCOPE_REVIEW',section=q,rows=[expand_html_table(t) for t in node.select('table')])
                    if 'Baggage_Allowance' in p.name:
                        rows=[[text(c) for c in r.find_all(['td','th'],recursive=False)] for r in node.select('table')[0].select('tr')]
                        for row in rows:
                            if len(row)==3 and row[0] in ['Adult','Child','Infant']:
                                add('Free baggage allowance for '+row[0]+'?',node,'source_specific','baggage','structured_policy',answer=f'{row[0]}: cabin {row[1]}; checked {row[2]}. Per passenger per sector.',raw_row=row)
                    # Keep table-bearing article as review evidence only, not a flattened answer.
                    continue
                add(q,node)
            elif airline=='SpiceJet':
                if 'Recovered' not in p.name:hold('LEGACY_PAGE_REVIEW');continue
                scope_meta=s.select_one('meta[name=travel_type]');scope=scope_meta.get('content','').lower() if scope_meta else ''
                if scope not in ['domestic','international','interline']:hold('SCOPE_UNKNOWN');continue
                for h in s.select('main h2.acc_trigger2'):
                    a=h.find_next_sibling('div',class_='acc_container2')
                    if not a:continue
                    q=text(h)
                    if a.select('table'):hold('FAQ_TABLE_CONTEXT_REVIEW',question=q,scope=scope,rows=[expand_html_table(t) for t in a.select('table')],source_text=text(a));continue
                    cat='baggage' if 'baggage' in q.lower() else 'checkin' if 'check-in' in q.lower() else d['category']
                    add(q,a,scope,cat)
                if scope=='interline':hold('INTERLINE_TABLE_REVIEW',rows=[expand_html_table(t) for t in s.main.select('table')])
            counts['documents_processed']+=1
        except Exception as e:errors.append(dict(filename=p.name,error=str(e)))
    if airline=='Vistara':pending.append(dict(reason='HISTORICAL_AIRLINE_NO_CURRENT_POLICY_DATA',retrieval_eligible=False))
    groups=defaultdict(list)
    for r in candidates:groups[(r['category'],r['travel_scope'],normalize_text(r['question']))].append(r)
    records=[]
    for g in groups.values():
        if len({normalize_text(r['answer']) for r in g})>1:pending.append(dict(reason='SAME_QUESTION_DIFFERENT_ANSWERS',records=g,retrieval_eligible=False));continue
        r=g[0]
        for other in g[1:]:r['source_references'].extend(other['source_references'])
        records.append(r)
    tests=[dict(test_id=generate_id('TEST',r['record_id']),airline=airline,category=r['category'],question=r['question'],expected_answer=r['answer'],expected_record_ids=[r['record_id']],expected_source_urls=[x['source_url'] for x in r['source_references']],execution_status='NOT_RUN',requires_citation=True) for r in records]
    unchanged=all(calculate_hash(d['path'])==d['file_hash'] for d in docs)
    summary=build_summary(airline,docs,records,pending,errors);summary.update(processing_counts=dict(counts),retrieval_layers=dict(Counter(r['retrieval_layer'] for r in records)),original_documents_unchanged=unchanged,qa_test_cases=len(tests),rag_tests_executed=0)
    out=OUTPUT_ROOT/airline; prefix=airline.lower()
    save_json(out/(prefix+'_verified_policies.json'),dict(airline=airline,dataset_type='DEVELOPMENT_RAG_DATASET',total_records=len(records),records=records,answer_validation_rules=ANSWER_VALIDATION_RULES,semantic_verification_completed=False,production_ready=False))
    save_json(out/(prefix+'_unresolved_policies.json'),dict(airline=airline,total_records=len(pending),records=pending))
    save_json(out/(prefix+'_qa_tests.json'),dict(airline=airline,test_cases=tests));save_json(out/(prefix+'_verification_summary.json'),summary)
    print(json.dumps(summary,indent=2));return summary
