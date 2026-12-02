from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views

app_name = 'contas'

urlpatterns = [
    path('cadastro/', views.cadastro_passageiro, name='cadastro'),
    path('login/', views.login_usuario, name='login'),
    path('logout/', views.logout_usuario, name='logout'),
    path('completar-cadastro/', views.completar_cadastro, name='completar_cadastro'),

    # Fluxo de recuperação de senha por e-mail
    path(
        'recuperar-senha/',
        auth_views.PasswordResetView.as_view(
            template_name='contas/password_reset.html',
            email_template_name='contas/password_reset_email.html',
            success_url=reverse_lazy('contas:password_reset_done'),
        ),
        name='password_reset',
    ),
    path(
        'recuperar-senha/enviado/',
        auth_views.PasswordResetDoneView.as_view(
            template_name='contas/password_reset_done.html',
        ),
        name='password_reset_done',
    ),
    path(
        'redefinir-senha/<uidb64>/<token>/',
        auth_views.PasswordResetConfirmView.as_view(
            template_name='contas/password_reset_confirm.html',
            success_url=reverse_lazy('contas:password_reset_complete'),
        ),
        name='password_reset_confirm',
    ),
    path(
        'redefinir-senha/concluido/',
        auth_views.PasswordResetCompleteView.as_view(
            template_name='contas/password_reset_complete.html',
        ),
        name='password_reset_complete',
    ),
]
