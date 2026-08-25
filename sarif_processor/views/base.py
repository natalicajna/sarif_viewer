from functools import wraps
from django.shortcuts import get_object_or_404, redirect
from django.contrib import messages
from ..models import Product, ProjectAccess


def get_user_accessible_products(user):
    """Возвращает список продуктов, доступных пользователю."""
    if user.is_staff:
        return Product.objects.all()
    owned = Product.objects.filter(owner=user)
    accessed = Product.objects.filter(accesses__user=user)
    return (owned | accessed).distinct()


def get_user_access_level(user, product):
    """Возвращает уровень доступа пользователя к продукту."""
    if user.is_staff:
        return 'full'
    if product.owner == user:
        return 'full'
    access = ProjectAccess.objects.filter(user=user, product=product).first()
    return access.access_level if access else None


def has_product_access(user, product, required_level='readonly'):
    """Проверяет, имеет ли пользователь доступ к продукту с требуемым уровнем."""
    level_order = {'readonly': 0, 'appsec': 1, 'full': 2}
    user_level = get_user_access_level(user, product)
    if user_level is None:
        return False
    return level_order.get(user_level, -1) >= level_order.get(required_level, 0)


def product_access_required(required_level='readonly'):
    """Декоратор для проверки доступа к продукту."""
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, product_id, *args, **kwargs):
            product = get_object_or_404(Product, id=product_id)
            if not has_product_access(request.user, product, required_level):
                messages.error(request, 'У вас нет доступа к этому продукту.')
                return redirect('product_list')
            return view_func(request, product_id, *args, **kwargs)
        return wrapper
    return decorator


def is_admin(user):
    return user.is_authenticated and user.is_staff