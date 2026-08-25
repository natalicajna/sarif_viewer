import os
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.urls import reverse
from django.db.models import Count, Q
from django.core.paginator import Paginator

from ..models import SarifFile, Finding, Product
from ..forms import SarifUploadForm
from ..parsers import parse_sarif
from .base import product_access_required


@login_required
@product_access_required('full')
def upload_sarif(request, product_id=None):
    product = None
    if product_id:
        product = get_object_or_404(Product, id=product_id)

    if request.method == 'POST':
        form = SarifUploadForm(request.POST, request.FILES)
        release = request.POST.get('release', '').strip()

        if not release:
            messages.error(request, 'Укажите номер релиза.')
            return render(request, 'upload.html', {'form': form, 'product': product})

        if product:
            existing_file = SarifFile.objects.filter(product=product, release=release).first()
            if existing_file:
                delete_url = reverse('delete_file', args=[existing_file.id])
                messages.error(request, f'Релиз {release} уже существует. <a href="{delete_url}" class="alert-link">Удалить предыдущий</a>')
                return render(request, 'upload.html', {'form': form, 'product': product})

            max_release = SarifFile.objects.filter(product=product).exclude(release='').values_list('release', flat=True)
            if max_release:
                try:
                    max_release_num = max(int(r) for r in max_release if r.isdigit())
                    if int(release) <= max_release_num:
                        messages.error(request, f'Релиз должен быть больше последнего ({max_release_num}).')
                        return render(request, 'upload.html', {'form': form, 'product': product})
                except ValueError:
                    pass

        if form.is_valid():
            sarif_file = form.save(commit=False)
            if product:
                sarif_file.product = product
            sarif_file.release = release
            sarif_file.save()

            try:
                content = sarif_file.file.read().decode('utf-8')
                parsed_findings = parse_sarif(content)

                existing_findings = Finding.objects.filter(sarif_file__product=product).exclude(sarif_file=sarif_file)
                existing_map = {}
                for f in existing_findings:
                    snippet = f.details.get('properties', {}).get('snippet', '') if f.details else ''
                    key = (f.file_path, f.rule_id, snippet)
                    existing_map[key] = True

                created_count = 0
                duplicate_count = 0

                for finding_data in parsed_findings:
                    file_path = finding_data.get('file_path', '')
                    rule_id = finding_data.get('rule_id', '')
                    snippet = finding_data.get('details', {}).get('properties', {}).get('snippet', '')
                    key = (file_path, rule_id, snippet)
                    status = 'duplicate' if key in existing_map else 'new'

                    Finding.objects.create(
                        sarif_file=sarif_file,
                        rule_id=rule_id,
                        rule_name=finding_data.get('rule_name', ''),
                        severity=finding_data.get('severity', ''),
                        confidence=finding_data.get('confidence', ''),
                        message=finding_data.get('message', ''),
                        file_path=file_path,
                        start_line=finding_data.get('start_line'),
                        details=finding_data.get('details', {}),
                        repo=finding_data.get('repo', ''),
                        status=status,
                    )
                    if status == 'duplicate':
                        duplicate_count += 1
                    else:
                        created_count += 1

                messages.success(request, f'Файл загружен. Новых: {created_count}, дублированных: {duplicate_count}.')
                if product:
                    return redirect('product_detail', product_id=product.id)
                return redirect('file_list')

            except Exception as e:
                sarif_file.delete()
                messages.error(request, f'Ошибка парсинга: {e}')
                return render(request, 'upload.html', {'form': form, 'product': product})
    else:
        form = SarifUploadForm()
        last_release = None
        if product:
            last_file = SarifFile.objects.filter(product=product).exclude(release='').order_by('-uploaded_at').first()
            if last_file:
                last_release = last_file.release

    return render(request, 'upload.html', {'form': form, 'product': product, 'last_release': last_release})


@login_required
def file_list(request):
    files = SarifFile.objects.annotate(findings_count=Count('findings')).order_by('-uploaded_at')
    return render(request, 'file_list.html', {'files': files})


@login_required
def file_detail(request, file_id):
    sarif_file = get_object_or_404(SarifFile, id=file_id)
    all_findings = sarif_file.findings.all()
    total = all_findings.count()
    total_processed = all_findings.exclude(status='new').count()
    processed_percent = round(total_processed / total * 100, 1) if total > 0 else 0

    confirmed = all_findings.filter(status='confirmed').count()
    closed = all_findings.filter(status='closed').count()
    false_positive = all_findings.filter(status='false_positive').count()
    true_positive = confirmed + closed
    confirmed = true_positive
    true_positive_percent = round(confirmed / total_processed * 100, 1) if total_processed > 0 else 0

    repos_count = all_findings.values_list('repo', flat=True).distinct().count()

    chart_data_qs = all_findings.exclude(status__in=['false_positive', 'closed']).values('severity').annotate(count=Count('id'))
    chart_labels = [item['severity'] or 'unknown' for item in chart_data_qs]
    chart_counts = [item['count'] for item in chart_data_qs]

    open_findings = all_findings.exclude(status__in=['false_positive', 'closed'])
    top_rules_qs = open_findings.values('rule_id').annotate(count=Count('id')).order_by('-count')[:5]
    top_rules = []
    for item in top_rules_qs:
        rule_id = item['rule_id']
        display_name = rule_id.split('/')[-1] if '/' in rule_id else rule_id
        top_rules.append({'rule_id': rule_id, 'display_name': display_name, 'count': item['count']})

    statuses = ['new', 'confirmed', 'false_positive', 'duplicate', 'closed']
    severity_set = set(all_findings.values_list('severity', flat=True).distinct())
    severity_status = {}
    for sev in severity_set:
        sev_dict = {}
        for st in statuses:
            sev_dict[st] = all_findings.filter(severity=sev, status=st).count()
        severity_status[sev] = sev_dict

    severity_order = ['critical', 'high', 'medium', 'low']
    sorted_severities = [s for s in severity_order if s in severity_status]
    for sev in severity_status.keys():
        if sev not in sorted_severities:
            sorted_severities.append(sev)
    severity_status_sorted = {sev: severity_status[sev] for sev in sorted_severities}

    findings_qs = all_findings.order_by('id')
    repos = request.GET.getlist('repo')
    rules = request.GET.getlist('rule')
    severities_filter = request.GET.getlist('severity')
    statuses_filter = request.GET.getlist('status')

    if repos:
        findings_qs = findings_qs.filter(repo__in=repos)
    if rules:
        findings_qs = findings_qs.filter(rule_name__in=rules)
    if severities_filter:
        findings_qs = findings_qs.filter(severity__in=severities_filter)
    if statuses_filter:
        findings_qs = findings_qs.filter(status__in=statuses_filter)

    paginator = Paginator(findings_qs, 50)
    page_number = request.GET.get('page')
    findings = paginator.get_page(page_number)

    all_repos = all_findings.values_list('repo', flat=True).distinct().order_by('repo')
    all_rules = all_findings.values_list('rule_name', flat=True).distinct().order_by('rule_name')
    all_severities = all_findings.values_list('severity', flat=True).distinct().order_by('severity')
    status_choices = Finding.STATUS_CHOICES

    context = {
        'file': sarif_file,
        'total': total,
        'total_processed': total_processed,
        'processed_percent': processed_percent,
        'confirmed': confirmed,
        'false_positive': false_positive,
        'true_positive_percent': true_positive_percent,
        'repos_count': repos_count,
        'chart_labels': chart_labels,
        'chart_counts': chart_counts,
        'top_rules': top_rules,
        'severity_status': severity_status_sorted,
        'statuses': statuses,
        'severities': sorted_severities,
        'findings': findings,
        'all_repos': all_repos,
        'all_rules': all_rules,
        'all_severities': all_severities,
        'status_choices': status_choices,
        'selected_repos': repos,
        'selected_rules': rules,
        'selected_severities': severities_filter,
        'selected_statuses': statuses_filter,
    }
    return render(request, 'file_detail.html', context)


@login_required
def delete_file(request, file_id):
    file_obj = get_object_or_404(SarifFile, id=file_id)
    if file_obj.file and file_obj.file.path:
        if os.path.isfile(file_obj.file.path):
            os.remove(file_obj.file.path)
    file_obj.delete()
    messages.success(request, f'Файл "{file_obj.file.name}" успешно удалён.')
    return redirect('file_list')