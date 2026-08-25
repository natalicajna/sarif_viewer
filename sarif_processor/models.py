from django.db import models
from django.contrib.auth.models import User


class Product(models.Model):
    name = models.CharField(max_length=255, unique=True)
    description = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    owner = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='owned_products')

    def __str__(self):
        return self.name

    class Meta:
        ordering = ['name']


class SarifFile(models.Model):
    file = models.FileField(upload_to='sarif_files/')
    uploaded_at = models.DateTimeField(auto_now_add=True)
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='files', null=True, blank=True)
    release = models.CharField(max_length=50, blank=True, default='')

    class Meta:
        unique_together = ('product', 'release')

    def __str__(self):
        return self.file.name

class Finding(models.Model):
    STATUS_CHOICES = [
        ('new', 'Новая'),
        ('confirmed', 'Подтверждена'),
        ('false_positive', 'Ложное срабатывание'),
        ('duplicate', 'Дублирование'),  # новый
        ('closed', 'Закрыта'),
    ]
    sarif_file = models.ForeignKey(SarifFile, on_delete=models.CASCADE, related_name='findings')
    rule_id = models.CharField(max_length=255)
    rule_name = models.CharField(max_length=255)
    severity = models.CharField(max_length=50, blank=True, null=True)
    confidence = models.CharField(max_length=50, blank=True, null=True)
    message = models.TextField()
    file_path = models.CharField(max_length=500)
    start_line = models.IntegerField(blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='new')
    created_at = models.DateTimeField(auto_now_add=True)
    details = models.JSONField(default=dict, blank=True)
    repo = models.CharField(max_length=255, blank=True, default='')
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.rule_name} - {self.file_path}"

    def get_repo_name(self):
        """Извлекает имя репозитория из file_path (первая часть до '/')"""
        if self.file_path:
            parts = self.file_path.split('/')
            return parts[0] if parts else ''
        return ''

    def get_clean_message(self):
        """Удаляет квадратные скобки в начале сообщения, например [HIGH]"""
        import re
        return re.sub(r'^\[.*?\]\s*', '', self.message)


class Comment(models.Model):
    finding = models.ForeignKey(Finding, on_delete=models.CASCADE, related_name='comments')
    author = models.CharField(max_length=100, blank=False)
    text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'Comment by {self.author} on {self.finding}'


class ProjectAccess(models.Model):
    ACCESS_LEVELS = [
        ('readonly', 'Только чтение'),
        ('appsec', 'AppSec (комментарии и статусы)'),
        ('full', 'Полный доступ'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='project_access')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='accesses')
    access_level = models.CharField(max_length=20, choices=ACCESS_LEVELS, default='full')
    granted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'product')

    def __str__(self):
        return f"{self.user.username} - {self.product.name} ({self.get_access_level_display()})"
