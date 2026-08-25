from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import User
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm

from ..models import ProjectAccess, Product
from .base import is_admin


@login_required
def profile(request):
    return render(request, 'profile.html', {'user': request.user})


@login_required
def profile_edit(request):
    if request.method == 'POST':
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        user = request.user
        user.first_name = first_name
        user.last_name = last_name
        user.save()
        messages.success(request, 'Профиль обновлён.')
        return redirect('profile')
    return render(request, 'profile_edit.html', {'user': request.user})


@login_required
def password_change(request):
    if request.method == 'POST':
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, 'Пароль успешно изменён.')
            return redirect('profile')
        messages.error(request, 'Ошибка при смене пароля. Проверьте правильность ввода.')
    else:
        form = PasswordChangeForm(request.user)
    return render(request, 'password_change.html', {'form': form})


@login_required
@user_passes_test(is_admin)
def user_list(request):
    users = User.objects.all().order_by('username')
    return render(request, 'user_list.html', {'users': users})


@login_required
@user_passes_test(is_admin)
def user_detail(request, user_id):
    user_obj = get_object_or_404(User, id=user_id)
    return render(request, 'user_detail.html', {'user_obj': user_obj})


@login_required
@user_passes_test(is_admin)
def user_create(request):
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '').strip()
        if username and password:
            if User.objects.filter(username=username).exists():
                messages.error(request, f'Пользователь {username} уже существует.')
            else:
                user = User.objects.create_user(username=username, password=password)
                messages.success(request, f'Пользователь {username} создан.')
                return redirect('user_detail', user_id=user.id)
        else:
            messages.error(request, 'Заполните все поля.')
    return render(request, 'user_create.html')


@login_required
@user_passes_test(is_admin)
def user_delete(request, user_id):
    user_obj = get_object_or_404(User, id=user_id)
    if user_obj == request.user:
        messages.error(request, 'Нельзя удалить самого себя.')
        return redirect('user_list')
    username = user_obj.username
    user_obj.delete()
    messages.success(request, f'Пользователь {username} удалён.')
    return redirect('user_list')


@login_required
@user_passes_test(is_admin)
def user_reset_password(request, user_id):
    user_obj = get_object_or_404(User, id=user_id)
    if request.method == 'POST':
        new_password = request.POST.get('password', '').strip()
        if new_password:
            user_obj.set_password(new_password)
            user_obj.save()
            messages.success(request, f'Пароль для {user_obj.username} обновлён.')
            return redirect('user_detail', user_id=user_obj.id)
        messages.error(request, 'Введите новый пароль.')
    return render(request, 'user_reset_password.html', {'user': user_obj})


@login_required
@user_passes_test(is_admin)
def user_update(request, user_id):
    user_obj = get_object_or_404(User, id=user_id)
    if request.method == 'POST':
        user_obj.first_name = request.POST.get('first_name', '').strip()
        user_obj.last_name = request.POST.get('last_name', '').strip()
        user_obj.email = request.POST.get('email', '').strip()
        user_obj.save()
        messages.success(request, f'Данные пользователя {user_obj.username} обновлены.')
        return redirect('user_detail', user_id=user_obj.id)
    return render(request, 'user_update.html', {'user_obj': user_obj})


@login_required
@user_passes_test(is_admin)
def user_access_edit(request, user_id):
    user_obj = get_object_or_404(User, id=user_id)
    all_products = Product.objects.all().order_by('name')

    if request.method == 'POST':
        for product in all_products:
            level = request.POST.get(f'access_{product.id}', 'none')
            if level == 'none':
                ProjectAccess.objects.filter(user=user_obj, product=product).delete()
            else:
                ProjectAccess.objects.update_or_create(
                    user=user_obj,
                    product=product,
                    defaults={'access_level': level}
                )
        messages.success(request, f'Права доступа для {user_obj.username} обновлены.')
        return redirect('user_detail', user_id=user_obj.id)

    current_access = {pa.product_id: pa.access_level for pa in ProjectAccess.objects.filter(user=user_obj)}
    return render(request, 'user_access_edit.html', {
        'user_obj': user_obj,
        'all_products': all_products,
        'current_access': current_access,
    })