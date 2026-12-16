"""IndiGo saved-source development dataset; no network or model calls."""
from collections import Counter, defaultdict
from pathlib import Path
import json
import re
from bs4 import BeautifulSoup
from .common_validator import (DATA_ROOT, OUTPUT_ROOT, discover_documents,
    calculate_hash, generate_id, load_json, save_json, normalize_text,
    validate_source_url, build_summary, ANSWER_VALIDATION_RULES,
    expand_html_table, extract_document)

AIRLINE = 'IndiGo'
OUTPUT = OUTPUT_ROOT / AIRLINE

def note_normalize(text):
    return re.sub(r"\s+", "", normalize_text(text).translate(str.maketrans("−–—‑", "----")))

def verify_indigo():
    docs = discover_documents(AIRLINE)
    records, pending, errors, tests = [], [], [], []
    counts = Counter()
    candidates = []
    def add(doc, url, question, answer, locator, layer='source_evidence'):
        conditions = ['Saved source snapshot; confirm current ticket terms',
                      'Preserve route, fare, cabin and exceptions in evidence']
        scope = locator.get('travel_scope', 'source_specific')
        if scope != 'source_specific': conditions.append('Source tab: ' + scope)
        candidates.append(dict(record_id=generate_id(AIRLINE,doc['filename'],locator,question),
            airline=AIRLINE, category=doc['category'], question=question, answer=answer,
            conditions=conditions, travel_scope=scope,
            text=f'Airline: IndiGo\nQuestion: {question}\nAnswer: {answer}',
            source_references=[dict(filename=doc['filename'],source_url=url,
                file_hash=doc['file_hash'],source_text=answer,**locator)],
            retrieval_layer=layer, retrieval_eligible=True, development_retrieval_eligible=True,
            production_retrieval_eligible=False, definitive_answer_eligible=False,
            requires_answer_validation=True))
    for doc in docs:
        path=Path(doc['path']); print('READ:',path.name,flush=True)
        try:
            if path.suffix.lower()=='.pdf':
                source=extract_document(path)
                ds=next(load_json(p) for p in (DATA_ROOT/'structured_tariffs'/AIRLINE).glob('*.json') if load_json(p).get('filename')==path.name)
                url=ds['source_url']
                if ds['file_hash']!=doc['file_hash'] or not validate_source_url(url,['goindigo.in']):
                    raise ValueError('Tariff hash or URL mismatch')
                for group in ('fare_records','airport_taxes','fuel_charges','rejected_rows','unclassified_pages'):
                    for entry in ds.get(group,[]):
                        pending.append(dict(filename=path.name,group=group,original_record=entry,reason='TARIFF_ROW_AND_SCOPE_REVIEW',retrieval_eligible=False))
                        counts[group+'_preserved']+=1
                for note in ds['policy_notes']:
                    page=note['page_number']; text=note['text']; actual=source['pages'][page-1]['text']
                    if note_normalize(text) in note_normalize(actual):
                        add(doc,url,f"What does the saved published tariff note {note['note_number']} state (not a current fee quote)?",text,{'page_number':page,'note_number':note['note_number'],'travel_scope':'published_tariff_snapshot'})
                        counts['tariff_notes_matched']+=1
                    else:
                        pending.append(dict(filename=path.name,original_record=note,reason='NOTE_TEXT_MISMATCH',retrieval_eligible=False))
                counts['documents_processed']+=1
                continue
            soup=BeautifulSoup(path.read_bytes(),'html.parser'); canonical=soup.find('link',rel='canonical'); url=canonical.get('href') if canonical else None
            if not validate_source_url(url,['goindigo.in']): raise ValueError('Missing official canonical URL')
            for tag in soup.select('script,style,noscript,svg,nav,header,footer'): tag.decompose()
            heading=soup.find('h1'); title=heading.get_text(' ',strip=True) if heading else path.stem
            root=heading.find_parent(class_='right') if heading else None
            # FAQ markup is independent of the surrounding navigation.
            for i,item in enumerate(soup.select('.accordion-item'),1):
                q=item.select_one('.accordion-item--header-title'); a=item.select_one('.accordion-item--body-content')
                if not q or not a: continue
                question=q.get_text(' ',strip=True); answer=a.get_text('\n',strip=True)
                panel=item.find_parent(attrs={'role':'tabpanel'})
                tab=soup.find(id=panel.get('aria-labelledby')) if panel and panel.get('aria-labelledby') else None
                if panel and not tab and panel.get('id'):
                    tab=soup.find(attrs={'aria-controls':panel['id']})
                scope=tab.get_text(' ',strip=True).lower() if tab else 'source_specific'
                if scope not in ('domestic','international','codeshare'): scope='source_specific'
                if path.name == 'IndiGo_FAQ_Codeshare.html': scope='codeshare'
                if path.name == 'IndiGo_FAQ_Infants.html' and normalize_text(question)=='what is the baggage allowance for infant?':
                    pending.append(dict(filename=path.name,question=question,answer=answer,reason='LINK_ONLY_FAQ',retrieval_eligible=False)); continue
                if not question or not answer: continue
                if a.find('table'):
                    pending.append(dict(filename=path.name,question=question,answer=answer,reason='FAQ_TABLE_CONTEXT_REVIEW',retrieval_eligible=False)); continue
                # Promote only manually inspected, complete non-table FAQ answers.
                reviewed = {
                    'IndiGo_Cancellation_Refund.html': ('Till when can I cancel/ refund my booking online?', 'What is the procedure to cancel my flight?'),
                    'IndiGo_Refund_Policy.html': ('Can a refund be obtained on an Itinerary cancellation?', 'How can a refund for a cancelled ticket be obtained?', 'How can I obtain a refund for a ticket booked through a travel agency?', 'Can a refund be obtained in case I am unable to travel?'),
                    'IndiGo_Plan_B.html': ('1) What is Plan B?', '2) When can I choose Plan B?', '3) Do I have to pay extra for Plan B?', '9) How many days does it take to process the refund?'),
                    'IndiGo_FAQ_Infants.html': ('What is the age group of an infant?', 'Do I need to book a separate seat for an Infant?', 'What if I don\'t have a valid proof for the infant\'s age?'),
                    'IndiGo_FAQ_Unaccompanied_Minor.html': ('By what time must an Unaccompanied Minor report at the airport?', 'Do I need to fill any form for my child’s travel with IndiGo?', 'By what time unaccompanied minor service can be added?'),
                    'IndiGo_Checkin_Options.html': ('What is Kiosk Check-in?', 'What is Mobile Check-in?'),
                    'IndiGo_Airport_Checkin_Requirements.html': ('What are the check-in options available for Stretch customers?',),
                }
                layer='structured_policy' if question in reviewed.get(path.name, ()) else 'source_evidence'
                if path.name == 'IndiGo_Baggage_Policy.html' and scope=='domestic' and 'Hand Baggage' in question and '7 (seven) kg' in answer:
                    layer='structured_policy'
                if scope != 'source_specific':
                    question=f'{scope.title()} travel: {question}'
                add(doc,url,question,answer,{'section':title,'faq_index':i,'travel_scope':scope},layer); counts['faq_pairs']+=1
                if layer=='structured_policy': counts['reviewed_faq_claims']+=1
            # Reviewed domestic fee sections: retain complete source context, not isolated prices.
            if path.name == 'IndiGo_Fees_and_Charges.html':
                for item in soup.select('.accordion-item'):
                    q=item.select_one('.accordion-item--header-title')
                    a=item.select_one('.accordion-item--body-content')
                    panel=item.find_parent(attrs={'role':'tabpanel'})
                    tab=soup.find(id=panel.get('aria-labelledby')) if panel else None
                    if not q or not a or not tab or normalize_text(tab.get_text(' ',strip=True))!='domestic': continue
                    heading_text=q.get_text(' ',strip=True)
                    if normalize_text(heading_text) not in ('baggage charges','changes and cancellation'): continue
                    answer=a.get_text('\n',strip=True)
                    grids=[expand_html_table(t) for t in a.select('table')]
                    add(doc,url,'Domestic IndiGo '+heading_text+' (saved fee schedule; check fare and booking terms)',answer,{'section':heading_text,'travel_scope':'domestic','table_grids':grids})
                    counts['reviewed_fee_contexts']+=1
            if path.name == 'IndiGo_Baggage.html':
                text=soup.get_text(' ',strip=True)
                match=re.search(r'Infant Baggage Allowance\s+(.*?)\s+Baggage allowance for International Connecting Flights',text,re.I)
                if match:
                    evidence=match.group(1)
                    if all(normalize_text(x) in normalize_text(evidence) for x in ['Domestic Travel','International Travel','7 kgs','115 cms','Check In Baggage: NIL','One stroller or baby pram per infant']):
                        add(doc,url,'What is the infant baggage allowance on IndiGo-operated flights (not partner codeshare)?',evidence,{'section':'Infant Baggage Allowance','travel_scope':'indigo_operated'},'structured_policy')
                        counts['infant_baggage_contexts']+=1
            # Preserve full table grids, including spans and tab labels, outside retrieval.
            for i,table in enumerate(soup.select('table'),1):
                panel=table.find_parent(attrs={'role':'tabpanel'}); label=None
                if panel and panel.get('id'):
                    tab=soup.find(attrs={'aria-controls':panel['id']}); label=tab.get_text(' ',strip=True) if tab else None
                pending.append(dict(filename=path.name,source_url=url,table_index=i,tab_label=label,rows=expand_html_table(table),reason='HTML_TABLE_HEADER_SCOPE_REVIEW',retrieval_eligible=False)); counts['html_tables_preserved']+=1
            if root and not root.find('table'):
                # Remove FAQs already extracted; retain remaining complete policy prose.
                for item in root.select('.accordion-item'): item.decompose()
                text=root.get_text('\n',strip=True)
                if len(text)>100:
                    add(doc,url,f'What does IndiGo say about {title}?',text,{'section':title}); counts['prose_contexts']+=1
            elif not root:
                pending.append(dict(filename=path.name,source_url=url,reason='NONSTANDARD_PAGE_LAYOUT_REVIEW',retrieval_eligible=False))
            counts['documents_processed']+=1
        except Exception as exc:
            errors.append(dict(filename=path.name,error=str(exc)))
    groups=defaultdict(list)
    for r in candidates: groups[(normalize_text(r['question']),r['category'],r['travel_scope'])].append(r)
    for group in groups.values():
        if len({normalize_text(r['answer']) for r in group})>1:
            pending.append(dict(reason='SAME_QUESTION_DIFFERENT_ANSWERS',records=group,retrieval_eligible=False)); counts['conflict_groups']+=1; continue
        r=next((x for x in group if x['retrieval_layer']=='structured_policy'),group[0])
        for other in group:
            if other is not r: r['source_references'].extend(other['source_references'])
        records.append(r)
    for r in records:
        tests.append(dict(test_id=generate_id('TEST',r['record_id']),airline=AIRLINE,category=r['category'],question=r['question'],expected_answer=r['answer'],expected_record_ids=[r['record_id']],expected_source_urls=[x['source_url'] for x in r['source_references']],execution_status='NOT_RUN',requires_citation=True))
    unchanged=all(calculate_hash(d['path'])==d['file_hash'] for d in docs)
    assert unchanged
    summary=build_summary(AIRLINE,docs,records,pending,errors)
    summary.update(processing_counts=dict(counts),retrieval_layers=dict(Counter(r['retrieval_layer'] for r in records)),original_documents_unchanged=unchanged,qa_test_cases=len(tests),rag_tests_executed=0)
    save_json(OUTPUT/'indigo_verified_policies.json',dict(airline=AIRLINE,dataset_type='DEVELOPMENT_RAG_DATASET',total_records=len(records),records=records,answer_validation_rules=ANSWER_VALIDATION_RULES,semantic_verification_completed=False,production_ready=False))
    save_json(OUTPUT/'indigo_unresolved_policies.json',dict(airline=AIRLINE,total_records=len(pending),records=pending))
    save_json(OUTPUT/'indigo_qa_tests.json',dict(airline=AIRLINE,test_cases=tests))
    save_json(OUTPUT/'indigo_verification_summary.json',summary)
    print(json.dumps(summary,indent=2)); return summary

if __name__=='__main__':
    verify_indigo()
