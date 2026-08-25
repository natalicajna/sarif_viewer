from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.db.models import Count

from ..models import Product, Finding


@login_required
def product_release_stats(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    files_qs = product.files.exclude(release='')
    if not files_qs.exists():
        return render(request, 'product_release_stats.html', {'product': product, 'no_releases': True})

    files = sorted(files_qs, key=lambda f: int(f.release) if f.release.isdigit() else 0)
    releases = [f.release for f in files]

    all_severities = Finding.objects.filter(sarif_file__product=product).values_list('severity', flat=True).distinct()
    severity_order = ['critical', 'high', 'medium', 'low', 'info']
    sorted_severities = [s for s in severity_order if s in all_severities]
    for s in all_severities:
        if s not in sorted_severities:
            sorted_severities.append(s)

    release_severity_data = {}
    for f in files:
        rel = f.release
        severity_counts = f.findings.values('severity').annotate(count=Count('id'))
        release_severity_data[rel] = {item['severity']: item['count'] for item in severity_counts}

    severity_rows = []
    for sev in sorted_severities:
        row_data = []
        for idx, rel in enumerate(releases):
            val = release_severity_data.get(rel, {}).get(sev, 0)
            if idx == 0:
                change = None
            else:
                prev_val = release_severity_data.get(releases[idx-1], {}).get(sev, 0)
                change = val - prev_val
            row_data.append({'release': rel, 'value': val, 'change': change})
        severity_rows.append({'severity': sev, 'data': row_data})

    all_repos = Finding.objects.filter(sarif_file__product=product).values_list('repo', flat=True).distinct().order_by('repo')

    release_repo_data = {}
    for f in files:
        rel = f.release
        repo_counts = f.findings.values('repo').annotate(count=Count('id'))
        release_repo_data[rel] = {item['repo']: item['count'] for item in repo_counts}

    repo_rows = []
    for repo in all_repos:
        row_data = []
        for idx, rel in enumerate(releases):
            val = release_repo_data.get(rel, {}).get(repo, 0)
            if idx == 0:
                change = None
            else:
                prev_val = release_repo_data.get(releases[idx-1], {}).get(repo, 0)
                change = val - prev_val
            row_data.append({'release': rel, 'value': val, 'change': change})
        repo_rows.append({'repo': repo, 'data': row_data})

    context = {
        'product': product,
        'releases': releases,
        'severity_rows': severity_rows,
        'repo_rows': repo_rows,
        'no_releases': False,
    }
    return render(request, 'product_release_stats.html', context)