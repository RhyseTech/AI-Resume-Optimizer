import json
with open('services/tests/c1_validation_results.json', 'r', encoding='utf-8') as f:
    results = json.load(f)

for name, data in results.items():
    print(f"\n=== {name} ===")
    if data['parse_result'] and data['parse_result'].get('resume_json'):
        rj = data['parse_result']['resume_json']
        print(f"Confidence: {rj.get('parse_confidence')}")
        for sec in rj.get('sections', []):
            if sec['type'] == 'experience':
                print(f"  Experience ({len(sec['entries'])}):")
                for e in sec['entries']:
                    title = e.get('title')
                    org = e.get('organization')
                    print(f"    - {title} @ {org}")
