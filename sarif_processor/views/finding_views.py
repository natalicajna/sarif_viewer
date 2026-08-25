import json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.core.paginator import Paginator
from django.db.models import Count

from ..models import Finding, Comment


@login_required
def findings_list(request, file_id):
    sarif_file = get_object_or_404(SarifFile, id=file_id)
    findings_qs = sarif_file.findings.all().order_by('id')

    repos = request.GET.getlist('repo')
    rules = request.GET.getlist('rule')
    severities = request.GET.getlist('severity')
    statuses = request.GET.getlist('status')

    if repos:
        findings_qs = findings_qs.filter(repo__in=repos)
    if rules:
        findings_qs = findings_qs.filter(rule_name__in=rules)
    if severities:
        findings_qs = findings_qs.filter(severity__in=severities)
    if statuses:
        findings_qs = findings_qs.filter(status__in=statuses)

    paginator = Paginator(findings_qs, 50)
    page_number = request.GET.get('page')
    findings = paginator.get_page(page_number)

    all_repos = sarif_file.findings.values_list('repo', flat=True).distinct().order_by('repo')
    all_rules = sarif_file.findings.values_list('rule_name', flat=True).distinct().order_by('rule_name')
    all_severities = sarif_file.findings.values_list('severity', flat=True).distinct().order_by('severity')
    status_choices = Finding.STATUS_CHOICES

    context = {
        'file_name': sarif_file.file.name,
        'file_id': sarif_file.id,
        'findings': findings,
        'all_repos': all_repos,
        'all_rules': all_rules,
        'all_severities': all_severities,
        'selected_repos': repos,
        'selected_rules': rules,
        'selected_severities': severities,
        'selected_statuses': statuses,
        'status_choices': status_choices,
    }
    return render(request, 'findings_list.html', context)


@login_required
def change_status(request, finding_id, status):
    finding = get_object_or_404(Finding, id=finding_id)
    if status in dict(Finding.STATUS_CHOICES):
        finding.status = status
        finding.save()
        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({
                'success': True,
                'status_display': finding.get_status_display(),
                'status_class': {
                    'new': 'secondary',
                    'confirmed': 'success',
                    'false_positive': 'danger'
                }.get(finding.status, 'secondary')
            })
        messages.success(request, f'Статус изменён на "{finding.get_status_display()}"')
        return redirect('findings_list', file_id=finding.sarif_file.id)
    else:
        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({'success': False, 'error': 'Invalid status'}, status=400)
        messages.error(request, 'Некорректный статус')
        return redirect('findings_list', file_id=finding.sarif_file.id)


@login_required
def finding_detail(request, finding_id):
    finding = get_object_or_404(Finding, id=finding_id)
    return render(request, 'finding_detail.html', {'finding': finding})


@login_required
def finding_detail_json(request, finding_id):
    finding = get_object_or_404(Finding, id=finding_id)
    details = finding.details or {}
    properties = details.get('properties', {})

    recommendation = properties.get('recommendation', '')
    snippet = properties.get('snippet', '')
    fixed_code = properties.get('fixedCode', '')
    rule_description = properties.get('title', '')
    clean_message = finding.get_clean_message()

    data = {
        'id': finding.id,
        'rule_name': finding.rule_name,
        'rule_id': finding.rule_id,
        'severity': finding.severity,
        'confidence': finding.confidence,
        'file_path': finding.file_path,
        'start_line': finding.start_line,
        'status': finding.status,
        'status_display': finding.get_status_display(),
        'status_class': {
            'new': 'secondary',
            'confirmed': 'success',
            'false_positive': 'danger'
        }.get(finding.status, 'secondary'),
        'created_at': finding.created_at.strftime('%d.%m.%Y %H:%M'),
        'message': clean_message,
        'recommendation': recommendation,
        'rule_description': rule_description,
        'snippet': snippet,
        'fixed_code': fixed_code,
    }
    return JsonResponse(data)


@login_required
def comment_list(request, finding_id):
    finding = get_object_or_404(Finding, id=finding_id)
    comments = finding.comments.all().order_by('created_at')
    data = [{
        'id': c.id,
        'author': c.author,
        'text': c.text,
        'created_at': c.created_at.strftime('%d.%m.%Y %H:%M'),
        'updated_at': c.updated_at.strftime('%d.%m.%Y %H:%M'),
    } for c in comments]
    return JsonResponse(data, safe=False)


@login_required
def comment_create(request, finding_id):
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    data = json.loads(request.body)

    if request.user.is_authenticated:
        if request.user.first_name or request.user.last_name:
            author = f"{request.user.first_name} {request.user.last_name}".strip()
        else:
            author = request.user.username
    else:
        author = data.get('author', '').strip()

    text = data.get('text', '').strip()
    if not author or not text:
        return JsonResponse({'error': 'Author and text are required'}, status=400)

    finding = get_object_or_404(Finding, id=finding_id)
    comment = Comment.objects.create(finding=finding, author=author, text=text)
    return JsonResponse({
        'id': comment.id,
        'author': comment.author,
        'text': comment.text,
        'created_at': comment.created_at.strftime('%d.%m.%Y %H:%M'),
        'updated_at': comment.updated_at.strftime('%d.%m.%Y %H:%M'),
    }, status=201)


@login_required
def comment_edit(request, comment_id):
    if request.method != 'PUT':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    comment = get_object_or_404(Comment, id=comment_id)
    data = json.loads(request.body)
    text = data.get('text', '').strip()
    if not text:
        return JsonResponse({'error': 'Text is required'}, status=400)
    comment.text = text
    comment.save()
    return JsonResponse({
        'id': comment.id,
        'author': comment.author,
        'text': comment.text,
        'created_at': comment.created_at.strftime('%d.%m.%Y %H:%M'),
        'updated_at': comment.updated_at.strftime('%d.%m.%Y %H:%M'),
    })


@login_required
def comment_delete(request, comment_id):
    if request.method != 'DELETE':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    comment = get_object_or_404(Comment, id=comment_id)
    comment.delete()
    return JsonResponse({'success': True})