import json

def parse_sarif(file_content):
    data = json.loads(file_content)
    findings = []

    for run in data.get('runs', []):
        results = run.get('results', [])
        # карта правил для получения названий
        rules_map = {}
        for rule in run.get('tool', {}).get('driver', {}).get('rules', []):
            rules_map[rule.get('id')] = rule.get('name', rule.get('id'))

        for result in results:
            # извлечение локации
            locations = result.get('locations', [])
            if locations:
                physical = locations[0].get('physicalLocation', {})
                file_uri = physical.get('artifactLocation', {}).get('uri', '')
                start_line = physical.get('region', {}).get('startLine')
            else:
                file_uri = ''
                start_line = None

            rule_id = result.get('ruleId', '')
            rule_name = rules_map.get(rule_id, rule_id)
            message = result.get('message', {}).get('text', '')

            # извлечение свойств
            properties = result.get('properties', {})
            severity = properties.get('severity', '')
            confidence = properties.get('confidence', '')

            repo = file_uri.split('/')[0] if file_uri else ''

            findings.append({
                'rule_id': rule_id,
                'rule_name': rule_name,
                'severity': severity,
                'confidence': confidence,
                'message': message,
                'file_path': file_uri,
                'start_line': start_line,
                'details': result,
                'repo': repo,
            })

    return findings