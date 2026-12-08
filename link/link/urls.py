from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path

from link_app import views

urlpatterns = [
    path('admin/', admin.site.urls),

    path('', views.home, name='home'),
    path('cadastro/', views.cadastro, name='cadastro'),
    path('entrar/', auth_views.LoginView.as_view(template_name='login.html',
                                                 redirect_authenticated_user=True), name='login'),
    path('sair/', auth_views.LogoutView.as_view(), name='logout'),

    path('painel/', views.painel, name='painel'),
    path('perfil/', views.perfil, name='perfil'),

    path('projetos/', views.projetos, name='projetos'),
    path('projetos/novo/', views.projeto_novo, name='projeto_novo'),
    path('projetos/<int:pk>/', views.projeto_detalhe, name='projeto_detalhe'),
    path('projetos/<int:pk>/editar/', views.projeto_editar, name='projeto_editar'),
    path('projetos/<int:pk>/demandas/nova/', views.demanda_nova, name='demanda_nova'),
    path('projetos/<int:pk>/relatorios/novo/', views.relatorio_novo, name='relatorio_novo'),
    path('projetos/<int:pk>/voluntariar/', views.voluntariar, name='voluntariar'),
    path('projetos/<int:pk>/doar/', views.doar, name='doar'),
    path('projetos/<int:pk>/aprovacao/', views.projeto_aprovar, name='projeto_aprovar'),
    path('voluntariados/<int:pk>/<str:acao>/', views.voluntariado_decidir, name='voluntariado_decidir'),

    path('embaixadores/', views.embaixadores, name='embaixadores'),
]

handler403 = 'link_app.views.erro_403'
