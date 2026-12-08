from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from rolepermissions.roles import assign_role, clear_roles

from .models import (Avaliacao, CandidaturaEmbaixador, CustomUser, Demanda, Depoimento, Doacao,
                     FotoProjeto, HoraVoluntaria, Notificacao, Projeto, Relatorio, Voluntariado)


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    list_display = ("username", "email", "first_name", "last_name", "tipo", "cidade", "email_verificado", "is_staff")
    list_filter = ("tipo", "is_staff", "is_active", "email_verificado")
    search_fields = ("username", "email", "first_name", "last_name", "cpf", "cnpj")
    fieldsets = UserAdmin.fieldsets + (
        ("LINK", {"fields": ("tipo", "cpf", "cnpj", "cidade", "data_nascimento",
                             "email_verificado", "aceitou_termos_em")}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("LINK", {"fields": ("email", "first_name", "last_name", "tipo")}),
    )

    def save_model(self, request, obj, form, change):
        """Mantém o papel (role) sincronizado com o campo 'tipo'."""
        super().save_model(request, obj, form, change)
        clear_roles(obj)
        assign_role(obj, obj.tipo)


class DemandaInline(admin.TabularInline):
    model = Demanda
    extra = 0


class FotoInline(admin.TabularInline):
    model = FotoProjeto
    extra = 0


@admin.register(Projeto)
class ProjetoAdmin(admin.ModelAdmin):
    list_display = ("nome", "dono", "cidade", "area_atuacao", "aprovado", "criado_em")
    list_filter = ("aprovado", "area_atuacao", "cidade")
    search_fields = ("nome", "descricao", "dono__username")
    actions = ["aprovar", "desaprovar"]
    inlines = [DemandaInline, FotoInline]

    @admin.action(description="Aprovar projetos selecionados")
    def aprovar(self, request, queryset):
        queryset.update(aprovado=True)

    @admin.action(description="Retirar projetos selecionados do ar")
    def desaprovar(self, request, queryset):
        queryset.update(aprovado=False)


@admin.register(Doacao)
class DoacaoAdmin(admin.ModelAdmin):
    list_display = ("projeto", "doador", "valor", "status", "criado_em")
    list_filter = ("status",)


@admin.register(Avaliacao)
class AvaliacaoAdmin(admin.ModelAdmin):
    list_display = ("projeto", "usuario", "nota", "visivel", "criado_em")
    list_filter = ("visivel", "nota")


@admin.register(Depoimento)
class DepoimentoAdmin(admin.ModelAdmin):
    list_display = ("nome", "funcao", "ativo")
    list_filter = ("ativo",)


admin.site.register([Demanda, Relatorio, Voluntariado, HoraVoluntaria, CandidaturaEmbaixador, Notificacao])
