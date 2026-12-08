from django.conf import settings
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path, re_path
from django.views.generic import TemplateView
from django.views.static import serve
from rest_framework.routers import DefaultRouter

from link_app import api, views, views_conta, views_gestao
from link_app.forms import AlterarSenhaForm, NovaSenhaForm, SenhaEsqueciForm

router = DefaultRouter()
router.register("projetos", api.ProjetoViewSet, basename="api-projeto")

urlpatterns = [
    path('admin/', admin.site.urls),

    # páginas públicas
    path('', views.home, name='home'),
    path('mapa/', views.mapa, name='mapa'),
    path('mapa/dados/', views.mapa_dados, name='mapa_dados'),
    path('projetos/', views.projetos, name='projetos'),
    path('projetos/<int:pk>/', views.projeto_detalhe, name='projeto_detalhe'),
    path('embaixadores/', views.embaixadores, name='embaixadores'),
    path('privacidade/', TemplateView.as_view(template_name='privacidade.html'), name='privacidade'),
    path('termos/', TemplateView.as_view(template_name='termos.html'), name='termos'),

    # conta
    path('cadastro/', views.cadastro, name='cadastro'),
    path('entrar/', views_conta.LoginProtegido.as_view(), name='login'),
    path('sair/', auth_views.LogoutView.as_view(), name='logout'),
    path('confirmar-email/reenviar/', views_conta.reenviar_confirmacao, name='reenviar_confirmacao'),
    path('confirmar-email/<str:token>/', views_conta.confirmar_email, name='confirmar_email'),
    path('senha/esqueci/', auth_views.PasswordResetView.as_view(
        template_name='senha_esqueci.html', form_class=SenhaEsqueciForm,
        email_template_name='email/senha_reset.txt', subject_template_name='email/senha_reset_assunto.txt',
        success_url='/senha/enviado/'), name='password_reset'),
    path('senha/enviado/', TemplateView.as_view(template_name='senha_enviado.html'), name='password_reset_done'),
    path('senha/nova/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(
        template_name='senha_nova.html', form_class=NovaSenhaForm, success_url='/senha/concluida/'),
        name='password_reset_confirm'),
    path('senha/concluida/', TemplateView.as_view(template_name='senha_concluida.html'),
         name='password_reset_complete'),
    path('senha/alterar/', auth_views.PasswordChangeView.as_view(
        template_name='senha_alterar.html', form_class=AlterarSenhaForm, success_url='/perfil/'),
        name='password_change'),

    path('painel/', views.painel, name='painel'),
    path('perfil/', views.perfil, name='perfil'),
    path('notificacoes/', views_conta.notificacoes, name='notificacoes'),
    path('conta/exportar/', views_conta.exportar_dados, name='exportar_dados'),
    path('conta/excluir/', views_conta.excluir_conta, name='excluir_conta'),

    # projetos (dono)
    path('projetos/novo/', views.projeto_novo, name='projeto_novo'),
    path('projetos/<int:pk>/editar/', views.projeto_editar, name='projeto_editar'),
    path('projetos/<int:pk>/fotos/nova/', views.foto_nova, name='foto_nova'),
    path('fotos/<int:pk>/excluir/', views.foto_excluir, name='foto_excluir'),
    path('projetos/<int:pk>/demandas/nova/', views.demanda_nova, name='demanda_nova'),
    path('demandas/<int:pk>/editar/', views.demanda_editar, name='demanda_editar'),
    path('projetos/<int:pk>/relatorios/novo/', views.relatorio_novo, name='relatorio_novo'),

    # participação
    path('projetos/<int:pk>/voluntariar/', views.voluntariar, name='voluntariar'),
    path('projetos/<int:pk>/doar/', views.doar, name='doar'),
    path('projetos/<int:pk>/avaliar/', views.avaliar, name='avaliar'),
    path('doacoes/<int:pk>/', views.doacao_detalhe, name='doacao_detalhe'),
    path('doacoes/<int:pk>/confirmar/', views.doacao_confirmar, name='doacao_confirmar'),
    path('voluntariados/<int:pk>/horas/', views.horas_registrar, name='horas_registrar'),
    path('voluntariados/<int:pk>/certificado/', views_conta.certificado, name='certificado'),
    path('voluntariados/<int:pk>/<str:acao>/', views.voluntariado_decidir, name='voluntariado_decidir'),
    path('embaixador/candidatar/', views_conta.candidatar_embaixador, name='candidatar_embaixador'),

    # gestão
    path('projetos/<int:pk>/aprovacao/', views.projeto_aprovar, name='projeto_aprovar'),
    path('avaliacoes/<int:pk>/moderar/', views.avaliacao_moderar, name='avaliacao_moderar'),
    path('embaixador/<int:pk>/<str:acao>/', views_conta.candidatura_decidir, name='candidatura_decidir'),
    path('gestao/', views_gestao.gestao, name='gestao'),
    path('gestao/exportar/<str:tipo>.csv', views_gestao.exportar_csv, name='exportar_csv'),

    # API pública (somente leitura)
    path('api/estatisticas/', api.EstatisticasView.as_view(), name='api-estatisticas'),
    path('api/', include(router.urls)),

    # uploads (logos, capas, galeria)
    re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
]

handler403 = 'link_app.views.erro_403'
