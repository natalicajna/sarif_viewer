from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.db.models.functions import TruncDate, TruncWeek, TruncMonth
from django.core.paginator import Paginator
from datetime import datetime, timedelta

from ..models import Product, SarifFile, Finding
from ..forms import ProductForm
from .base import product_access_required, get_user_accessible_products, get_user_access_level


@login_required
def product_list(request):
    products = get_user_accessible_products(request.user)
    product_data = []
    for product in products:
        findings_qs = Finding.objects.filter(sarif_file__product=product).exclude(status='duplicate')
        total = findings_qs.count()
        severity_counts = findings_qs.values('severity').annotate(count=Count('id'))
        severity_dict = {item['severity']: item['count'] for item in severity_counts if item['severity']}
        order = ['critical', 'high', 'medium', 'low']
        sorted_severity = {}
        for key in order:
            if key in severity_dict:
                sorted_severity[key] = severity_dict[key]
        for key, value in severity_dict.items():
            if key not in sorted_severity:
                sorted_severity[key] = value
        severity_dict = sorted_severity
        status_counts = findings_qs.values('status').annotate(count=Count('id'))
        status_dict = {item['status']: item['count'] for item in status_counts}
        product_data.append({
            'product': product,
            'total': total,
            'severity': severity_dict,
            'status': status_dict,
        })
    return render(request, 'product_list.html', {'product_data': product_data})


@login_required
@product_access_required('readonly')
def product_detail(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    user_access_level = get_user_access_level(request.user, product)

    files = product.files.annotate(
        findings_count=Count('findings'),
        unique_repos=Count('findings__repo', distinct=True),
        duplicate_count=Count('findings', filter=Q(findings__status='duplicate')),
        non_duplicate_count=Count('findings', filter=~Q(findings__status='duplicate')),
        critical_count=Count('findings', filter=Q(findings__severity='critical')),
        high_count=Count('findings', filter=Q(findings__severity='high')),
    ).order_by('-uploaded_at')

    all_findings = Finding.objects.filter(sarif_file__product=product).exclude(status='duplicate')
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

    open_findings = all_findings.exclude(status__in=['false_positive', 'duplicate', 'closed'])
    top_rules_qs = open_findings.values('rule_id').annotate(count=Count('id')).order_by('-count')[:5]
    top_rules = []
    for item in top_rules_qs:
        rule_id = item['rule_id']
        display_name = rule_id.split('/')[-1] if '/' in rule_id else rule_id
        top_rules.append({'rule_id': rule_id, 'display_name': display_name, 'count': item['count']})

    top_repos_qs = open_findings.values('repo').annotate(count=Count('id')).order_by('-count')[:5]
    top_repos = []
    for item in top_repos_qs:
        top_repos.append({'repo': item['repo'] or 'unknown', 'count': item['count']})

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

    # График обработки
    period = request.GET.get('period', 'days')
    range_choice = request.GET.get('range', 'last30')
    if period == 'weeks':
        trunc_func = TruncWeek
        date_format = '%Y-%m-%d'
    elif period == 'months':
        trunc_func = TruncMonth
        date_format = '%Y-%m'
    else:
        trunc_func = TruncDate
        date_format = '%Y-%m-%d'

    now = datetime.now().date()
    if range_choice == 'last30':
        start_date = now - timedelta(days=30)
    elif range_choice == 'last90':
        start_date = now - timedelta(days=90)
    else:
        start_date = None

    qs = all_findings
    if start_date:
        qs = qs.filter(created_at__date__gte=start_date)

    processed_qs = qs.exclude(status='new').annotate(date=trunc_func('updated_at')).values('date').annotate(count=Count('id')).order_by('date')
    confirmed_qs = qs.filter(status='confirmed').annotate(date=trunc_func('updated_at')).values('date').annotate(count=Count('id')).order_by('date')

    processed_dict = {item['date']: item['count'] for item in processed_qs}
    confirmed_dict = {item['date']: item['count'] for item in confirmed_qs}
    all_dates = sorted(set(processed_dict.keys()) | set(confirmed_dict.keys()))
    chart_dates = [d.strftime(date_format) for d in all_dates]
    chart_processed = [processed_dict.get(d, 0) for d in all_dates]
    chart_confirmed = [confirmed_dict.get(d, 0) for d in all_dates]

    # Находки с фильтрацией
    findings_qs = all_findings.order_by('id')
    repos = request.GET.getlist('repo')
    rules = request.GET.getlist('rule')
    severities_filter = request.GET.getlist('severity')
    statuses_filter = request.GET.getlist('status')
    releases = request.GET.getlist('release')

    if repos:
        findings_qs = findings_qs.filter(repo__in=repos)
    if rules:
        findings_qs = findings_qs.filter(rule_name__in=rules)
    if severities_filter:
        findings_qs = findings_qs.filter(severity__in=severities_filter)
    if statuses_filter:
        findings_qs = findings_qs.filter(status__in=statuses_filter)
    if releases:
        findings_qs = findings_qs.filter(sarif_file__release__in=releases)

    paginator = Paginator(findings_qs, 50)
    page_number = request.GET.get('page')
    findings = paginator.get_page(page_number)

    all_repos = all_findings.values_list('repo', flat=True).distinct().order_by('repo')
    all_rules = all_findings.values_list('rule_name', flat=True).distinct().order_by('rule_name')
    all_severities = all_findings.values_list('severity', flat=True).distinct().order_by('severity')
    all_releases = all_findings.values_list('sarif_file__release', flat=True).distinct().order_by('sarif_file__release')
    status_choices = Finding.STATUS_CHOICES

    context = {
        'product': product,
        'user_access_level': user_access_level,
        'files': files,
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
        'top_repos': top_repos,
        'severity_status': severity_status_sorted,
        'statuses': statuses,
        'severities': sorted_severities,
        'chart_dates': chart_dates,
        'chart_processed': chart_processed,
        'chart_confirmed': chart_confirmed,
        'findings': findings,
        'all_repos': all_repos,
        'all_rules': all_rules,
        'all_severities': all_severities,
        'all_releases': all_releases,
        'status_choices': status_choices,
        'selected_repos': repos,
        'selected_rules': rules,
        'selected_severities': severities_filter,
        'selected_statuses': statuses_filter,
        'selected_releases': releases,
    }
    return render(request, 'product_detail.html', context)


@login_required
def product_create(request):
    if request.method == 'POST':
        form = ProductForm(request.POST)
        if form.is_valid():
            product = form.save(commit=False)
            product.owner = request.user
            product.save()
            messages.success(request, f'Продукт "{product.name}" создан.')
            return redirect('product_detail', product_id=product.id)
    else:
        form = ProductForm()
    return render(request, 'product_edit.html', {'form': form, 'product': None})


@login_required
@product_access_required('full')
def product_edit(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    if request.method == 'POST':
        form = ProductForm(request.POST, instance=product)
        if form.is_valid():
            form.save()
            messages.success(request, f'Продукт "{product.name}" успешно обновлён.')
            return redirect('product_detail', product_id=product.id)
    else:
        form = ProductForm(instance=product)
    return render(request, 'product_edit.html', {'form': form, 'product': product})


@login_required
@product_access_required('full')
def product_delete(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    if request.method == 'POST':
        product_name = product.name
        product.delete()
        messages.success(request, f'Продукт "{product_name}" удалён.')
        return redirect('product_list')
    return render(request, 'product_confirm_delete.html', {'product': product})


@login_required
@product_access_required('readonly')
def product_findings(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    user_access_level = get_user_access_level(request.user, product)

    all_findings = Finding.objects.filter(sarif_file__product=product).exclude(status='duplicate')
    findings_qs = all_findings.order_by('id')

    repos = request.GET.getlist('repo')
    rules = request.GET.getlist('rule')
    severities = request.GET.getlist('severity')
    statuses = request.GET.getlist('status')
    releases = request.GET.getlist('release')

    if repos:
        findings_qs = findings_qs.filter(repo__in=repos)
    if rules:
        findings_qs = findings_qs.filter(rule_name__in=rules)
    if severities:
        findings_qs = findings_qs.filter(severity__in=severities)
    if statuses:
        findings_qs = findings_qs.filter(status__in=statuses)
    if releases:
        findings_qs = findings_qs.filter(sarif_file__release__in=releases)

    paginator = Paginator(findings_qs, 50)
    page_number = request.GET.get('page')
    findings = paginator.get_page(page_number)

    all_repos = all_findings.values_list('repo', flat=True).distinct().order_by('repo')
    all_rules = all_findings.values_list('rule_name', flat=True).distinct().order_by('rule_name')
    all_severities = all_findings.values_list('severity', flat=True).distinct().order_by('severity')
    all_releases = all_findings.values_list('sarif_file__release', flat=True).distinct().order_by('sarif_file__release')
    status_choices = Finding.STATUS_CHOICES

    context = {
        'product': product,
        'user_access_level': user_access_level,
        'findings': findings,
        'all_repos': all_repos,
        'all_rules': all_rules,
        'all_severities': all_severities,
        'all_releases': all_releases,
        'status_choices': status_choices,
        'selected_repos': repos,
        'selected_rules': rules,
        'selected_severities': severities,
        'selected_statuses': statuses,
        'selected_releases': releases,
    }
    return render(request, 'includes/_product_findings.html', context)