from django.urls import path
from django.views.generic import RedirectView
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    # Главная
    path('', views.product_list, name='product_list'),

    # Аутентификация
    path('login/', auth_views.LoginView.as_view(template_name='registration/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),

    # Продукты
    path('product/<int:product_id>/', views.product_detail, name='product_detail'),
    path('product/<int:product_id>/upload/', views.upload_sarif, name='upload_sarif'),
    path('product/create/', views.product_create, name='product_create'),
    path('product/<int:product_id>/edit/', views.product_edit, name='product_edit'),
    path('product/<int:product_id>/delete/', views.product_delete, name='product_delete'),
    path('product/<int:product_id>/release-stats/', views.product_release_stats, name='product_release_stats'),

    # Файлы
    path('upload/', views.upload_sarif, name='upload_sarif'),
    path('files/', views.file_list, name='file_list'),
    path('files/<int:file_id>/delete/', views.delete_file, name='delete_file'),
    path('files/<int:file_id>/findings/', views.file_detail, name='findings_list'),

    # Находки
    path('findings/<int:finding_id>/details_json/', views.finding_detail_json, name='finding_detail_json'),
    path('findings/<int:finding_id>/status/<str:status>/', views.change_status, name='change_status'),

    # Комментарии
    path('comments/finding/<int:finding_id>/', views.comment_list, name='comment_list'),
    path('comments/create/<int:finding_id>/', views.comment_create, name='comment_create'),
    path('comments/edit/<int:comment_id>/', views.comment_edit, name='comment_edit'),
    path('comments/delete/<int:comment_id>/', views.comment_delete, name='comment_delete'),

    # Управление пользователями (только для админа)
    path('users/', views.user_list, name='user_list'),
    path('users/<int:user_id>/', views.user_detail, name='user_detail'),
    path('users/<int:user_id>/update/', views.user_update, name='user_update'),
    path('users/<int:user_id>/access/', views.user_access_edit, name='user_access_edit'),
    path('users/create/', views.user_create, name='user_create'),
    path('users/<int:user_id>/delete/', views.user_delete, name='user_delete'),
    path('users/<int:user_id>/reset-password/', views.user_reset_password, name='user_reset_password'),  # <-- убедитесь, что перед этой строкой есть запятая

    # Профиль пользователя
    path('profile/', views.profile, name='profile'),
    path('profile/edit/', views.profile_edit, name='profile_edit'),
    path('profile/password/', views.password_change, name='password_change'),
]