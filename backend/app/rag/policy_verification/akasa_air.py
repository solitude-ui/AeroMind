# AeroMind: Akasa Air source-grounded development dataset
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from bs4 import BeautifulSoup
from .common_validator import (OUTPUT_ROOT, discover_documents, calculate_hash,
    normalize_text, generate_id, save_json, build_summary, validate_source_url,
    expand_html_table, ANSWER_VALIDATION_RULES)

AIRLINE = 'Akasa_Air'
OUTPUT = OUTPUT_ROOT / AIRLINE

def plain(html):
    s = BeautifulSoup(html or '', 'html.parser')
    for tag in s.select('script,style'): tag.decompose()
    return s.get_text(' ', strip=True)

def walk(obj):
    if isinstance(obj, dict):
        yield obj
        for value in obj.values(): yield from walk(value)
    elif isinstance(obj, list):
        for value in obj: yield from walk(value)

def verify_akasa_air():
    docs = discover_documents(AIRLINE)
    if not docs: raise RuntimeError('No Akasa Air documents found')
    candidates, pending, errors = [], [], []
    counts = Counter()
    for doc in docs:
        path = Path(doc['path'])
        print('READ:', path.name)
        try:
            soup = BeautifulSoup(path.read_bytes(), 'html.parser')
            canonical = soup.select_one('link[rel=canonical]')
            url = canonical.get('href','') if canonical else ''
            if not validate_source_url(url, ['akasaair.com']): raise ValueError('Invalid canonical URL')
            main = soup.main
            if not main: raise ValueError('Missing main content')
            story = json.loads(soup.select_one('#__NEXT_DATA__').text)['props']['pageProps']['story']
            def add(question, answer, scope, section, layer='source_evidence', category=None, **extra):
                if not answer.strip(): return
                conditions = ['Saved official-site snapshot; confirm current booking terms', 'Scope: '+scope, 'Preserve all source exceptions and fare conditions']
                ref = dict(filename=path.name, source_url=url, file_hash=doc['file_hash'], source_text=answer, section=section, published_at=story.get('published_at'), **extra)
                candidates.append(dict(record_id=generate_id(AIRLINE,scope,section,question,answer), airline=AIRLINE, category=category or doc['category'], question=question, answer=answer, conditions=conditions, travel_scope=scope, text=f'Airline: {AIRLINE}\nScope: {scope}\nQuestion: {question}\nAnswer: {answer}', source_references=[ref], retrieval_layer=layer, retrieval_eligible=True, development_retrieval_eligible=True, production_retrieval_eligible=False, definitive_answer_eligible=False, requires_answer_validation=True))
            # Both carriage snapshots contain both tabs; use only the first tab of each.
            if 'Conditions_of_Carriage' in path.name:
                scope = 'international' if 'International' in path.name else 'domestic'
                tabs = main.select('.tab-content[style]')
                if len(tabs)!=2: raise ValueError('Unexpected carriage tab layout')
                tab = tabs[0]
                # Confirm the first tab's distinctive section title before assigning scope.
                text = tab.get_text(' ',strip=True)
                marker = '5. BOOKINGS - GENERAL PROVISIONS, CHANGES, CANCELLATIONS AND REFUND' if scope=='international' else '5. Bookings - General Provisions, Changes and Cancellations'
                if marker not in text: raise ValueError('Carriage tab scope mismatch')
                heading = 'Introduction'; block=[]
                def flush():
                    if not block: return
                    number = heading.split('.')[0].strip()
                    category = 'baggage' if number=='11' else 'checkin' if number=='8' else 'cancellation_refund' if number in ('4','5','6','17') else 'travel_faqs'
                    add(f'Akasa Air {scope} Conditions of Carriage: {heading}', '\n'.join(block), scope, heading, category=category, tab_index=1)
                    counts['carriage_sections']+=1
                for node in tab.find_all(['p','li','table']):
                    if node.find_parent('table') or (node.name=='p' and node.find_parent('li')): continue
                    t=node.get_text(' ',strip=True)
                    if not t: continue
                    if node.name=='table':
                        pending.append(dict(filename=path.name,reason='CARRIAGE_TABLE_SCOPE_REVIEW',travel_scope=scope,section=heading,rows=expand_html_table(node),retrieval_eligible=False));continue
                    if re.match(r'^\d+\s*\.\s*[A-Za-z]',t) and len(t)<100 and not re.match(r'^\d+\s*\.\s*\d',t):
                        flush();heading=t;block=[]
                    else: block.append(t)
                flush()
            else:
                # Recover collapsed FAQ answers from the saved page's own embedded CMS data.
                for obj in walk(story['content']):
                    if obj.get('component')=='collapsPanel':
                        q=plain(obj.get('header','')); htmls=[x['content'] for x in walk(obj.get('body',[])) if x.get('plugin')=='wysiwyg-tinymce' and isinstance(x.get('content'),str)]
                    elif obj.get('component')=='accordion':
                        q=plain(obj.get('accordionHeading',''));htmls=[obj.get('accordionDescription','')]
                    else: continue
                    q=re.sub(r'^\s*\d+\.\s*','',q)
                    a='\n'.join(plain(h) for h in htmls).strip()
                    if not q or not a: continue
                    if any(BeautifulSoup(h,'html.parser').find('table') for h in htmls):
                        pending.append(dict(filename=path.name,reason='FAQ_TABLE_CONTEXT_REVIEW',question=q,answer=a,retrieval_eligible=False));continue
                    scope='loyalty' if path.name=='Akasa_Air_Travel_FAQs.html' else 'source_specific'
                    add(q,a,scope,'Embedded FAQ',cms_uid=obj.get('_uid'));counts['faq_pairs']+=1
                # Preserve prose separately, without flattening table cells into answers.
                if path.name!='Akasa_Air_Travel_FAQs.html':
                    for i,editor in enumerate(main.select('.rich-editor, .textEditorStoryblok'),1):
                        if editor.find('table'): continue
                        t=editor.get_text(' ',strip=True)
                        if len(t)>60:
                            add(f'Akasa Air {path.stem}: source section {i}',t,'source_specific',f'Prose {i}');counts['prose_contexts']+=1
                tables=main.select('table')
                # Preserve all grids; exact row interpretation is only enabled for reviewed layouts.
                for i,table in enumerate(tables):
                    pending.append(dict(filename=path.name,reason='TABLE_FULL_CONTEXT_RETAINED',table_index=i+1,rows=expand_html_table(table),retrieval_eligible=False))
                    counts['tables_preserved']+=1
                if 'Cancellation_Refund' in path.name:
                    alltext=main.get_text(' ',strip=True)
                    effective='Effective for bookings made from 27th Oct 2026 onwards.'
                    if effective not in alltext: raise ValueError('Fee effective date mismatch')
                    route='Domestic'
                    for i,table in enumerate(tables):
                        rows=[[c.get_text(' ',strip=True) for c in r.find_all(['td','th'],recursive=False)] for r in table.select('tr')]
                        if i%2==0 and i>0:
                            route=table.find_previous('p').get_text(' ',strip=True)
                        if len(rows)<3 or rows[1]!=['','Saver','Flexi'] or rows[0][0]!='Time' or not (route=='Domestic' or re.fullmatch(r'Ex-India to .+|.+ to India',route)):
                            counts['fee_tables_quarantined']+=1;continue
                        fee=rows[0][1]
                        for row in rows[2:]:
                            if len(row)!=3 or not all(row) or not re.search(r'hours',row[0]):
                                pending.append(dict(filename=path.name,reason='AMBIGUOUS_FEE_ROW',route=route,row=row,retrieval_eligible=False));continue
                            for col,fare in [(1,'Saver'),(2,'Flexi')]:
                                answer=f'{effective} {route}; {fare}; {row[0]} before departure; {fee}: {row[col]}'
                                add(f'What is the {fee} for {route}, {fare}, {row[0]} before departure?',answer,'domestic' if route=='Domestic' else 'international',f'Fee table {i+1}', 'structured_policy',table_index=i+1,raw_row=row,headers=rows[:2],route=route,effective_date='2026-10-27');counts['fee_claims']+=1
                if 'Baggage' in path.name:
                    # Source contains overlapping international allowance labels; do not infer Hanoi allowance.
                    t=main.get_text(' ',strip=True)
                    claims=[('What is the domestic checked baggage allowance?', 'Domestic 1 piece 15 kgs','domestic'),('What is the domestic student fare baggage allowance?','Eligible guests who have purchased student fare can carry one piece / bag up to 25 kg on domestic flights only.','domestic'),('When can excess baggage be pre-purchased?','You can pre-purchase additional baggage allowance online up to two hours before your flight departs and enjoy discounted rates.','source_specific')]
                    for q,a,scope in claims:
                        if normalize_text(a) in normalize_text(t):add(q,a,scope,'Baggage source','structured_policy');counts['baggage_claims']+=1
                    pending.append(dict(filename=path.name,reason='INTERNATIONAL_ALLOWANCE_OVERLAP',detail='International except Phuket versus Phuket & Hanoi row; confirm route-specific allowance',retrieval_eligible=False))
                    if tables:
                        rows=[[c.get_text(' ',strip=True) for c in r.find_all(['td','th'],recursive=False)] for r in tables[0].select('tr')]
                        if len(rows)>2 and rows[1]==['3 kgs','5 kgs','10 kgs','15 kgs','20 kgs','30 kgs','Per kg'] and rows[2][0]=='Domestic' and len(rows[2])==8:
                            for j,weight in enumerate(rows[1],1):
                                method='Airport' if j==7 else 'Pre-book'
                                add(f'Domestic excess baggage {method} charge for {weight}?',f'Domestic; {method}; {weight}: {rows[2][j]}. Pre-booked excess baggage is non-transferable and purchased per sector; check source refund and add-on conditions.','domestic','Excess baggage table 1','structured_policy',raw_row=rows[2],headers=rows[:2]);counts['baggage_claims']+=1
            counts['documents_processed']+=1
        except Exception as exc:
            errors.append(dict(filename=path.name,error=str(exc)))
    groups=defaultdict(list)
    for r in candidates: groups[(r['category'],r['travel_scope'],normalize_text(r['question']))].append(r)
    records=[]
    for group in groups.values():
        if len({normalize_text(r['answer']) for r in group})>1:
            pending.append(dict(reason='SAME_QUESTION_DIFFERENT_ANSWERS',records=group,retrieval_eligible=False));continue
        r=group[0]
        for other in group[1:]:r['source_references'].extend(other['source_references'])
        records.append(r)
    tests=[dict(test_id=generate_id('TEST',r['record_id']),airline=AIRLINE,category=r['category'],question=r['question'],expected_answer=r['answer'],expected_record_ids=[r['record_id']],expected_source_urls=[x['source_url'] for x in r['source_references']],execution_status='NOT_RUN',requires_citation=True) for r in records]
    unchanged=all(calculate_hash(d['path'])==d['file_hash'] for d in docs)
    assert unchanged
    summary=build_summary(AIRLINE,docs,records,pending,errors)
    summary.update(processing_counts=dict(counts),retrieval_layers=dict(Counter(r['retrieval_layer'] for r in records)),original_documents_unchanged=unchanged,qa_test_cases=len(tests),rag_tests_executed=0)
    save_json(OUTPUT/'akasa_air_verified_policies.json',dict(airline=AIRLINE,dataset_type='DEVELOPMENT_RAG_DATASET',total_records=len(records),records=records,answer_validation_rules=ANSWER_VALIDATION_RULES,semantic_verification_completed=False,production_ready=False))
    save_json(OUTPUT/'akasa_air_unresolved_policies.json',dict(airline=AIRLINE,total_records=len(pending),records=pending))
    save_json(OUTPUT/'akasa_air_qa_tests.json',dict(airline=AIRLINE,test_cases=tests))
    save_json(OUTPUT/'akasa_air_verification_summary.json',summary)
    print(json.dumps(summary,indent=2));return summary

if __name__=='__main__': verify_akasa_air()
