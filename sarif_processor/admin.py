from django.contrib import admin
from .models import SarifFile, Finding, Product, ProjectAccess

@admin.register(SarifFile)
class SarifFileAdmin(admin.ModelAdmin):
    list_display = ['file', 'uploaded_at', 'product', 'release']
    list_filter = ['product', 'release']
    search_fields = ['file']

@admin.register(Finding)
class FindingAdmin(admin.ModelAdmin):
    list_display = ['rule_name', 'severity', 'status', 'file_path', 'created_at']
    list_filter = ['status', 'severity', 'sarif_file__product']
    search_fields = ['rule_name', 'rule_id', 'file_path']

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ['name', 'owner', 'created_at']
    list_filter = ['owner']
    search_fields = ['name']

@admin.register(ProjectAccess)
class ProjectAccessAdmin(admin.ModelAdmin):
    list_display = ['user', 'product', 'access_level', 'granted_at']
    list_filter = ['access_level', 'product']
    search_fields = ['user__username', 'product__name']