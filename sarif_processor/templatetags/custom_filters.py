from django import template

register = template.Library()

@register.filter
def get_item(dictionary, key):
    """Возвращает значение из словаря по ключу, или None, если ключа нет."""
    return dictionary.get(key)