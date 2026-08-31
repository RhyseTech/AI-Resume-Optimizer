import json
with open('services/tests/c1_validation_results.json', 'r', encoding='utf-8') as f:
    results = json.load(f)

for name in ['Charan_Resume.pdf', 'Praneethkumar_Resume.pdf']:
    print(f'\n=== {name} ===')
    for e in results[name]['parse_result']['resume_json']['sections']:
        if e['type'] == 'experience':
            for job in e['entries']:
                print(f"  Job: {job['title']} @ {job['organization']}")
                print(f"  Span start: {job['source_span']['start']}, end: {job['source_span']['end']}")
                print(f"  Span text: {repr(job['source_span']['text'][:100])}...")
