"""Papéis e permissões (django-role-permissions).

O nome do papel é o nome da classe em snake_case, e é o mesmo valor de
TipoDoUsuario (ex.: DonoDeProjeto -> "dono_de_projeto").
"""
from rolepermissions.roles import AbstractUserRole


class Voluntario(AbstractUserRole):
    available_permissions = {
        'ver_projetos': True, 'editar_suas_infos': True, 'voluntariar': True,
        'candidatar_embaixador': True, 'fazer_doacao': True,
        'visualizar_atualizacoes_proj': True, 'visualizar_info_contato_proj': True,
        'filtrar_localidade': True, 'visualizar_embaixadores': True,
        'filtrar_localidade_embaixador': True, 'ver_relatorios_semestrais': True,
        'cadastrar': True, 'visualizar_infos_embaixadores': True,
    }


class Embaixador(AbstractUserRole):
    available_permissions = {
        'pedidos_projetos': True, 'filtro_localidade': True,
        'visualizar_embaixadores_resp': True, 'sinalizar_respons': True,
        'ver_projetos': True, 'divulgar_minha_pagina': True, 'add_dados_perfil': True,
        'editar_suas_infos': True, 'voluntariar': True, 'fazer_doacao': True,
        'visualizar_embaixadores': True,
    }


class DonoDeProjeto(AbstractUserRole):
    available_permissions = {
        'cadastrar_projetos': True, 'visualizar_dados_voluntarios': True,
        'aprovar_voluntarios': True, 'indicar_doacoes': True,
        'indicar_mais_voluntarios': True, 'atualizar_dados_cadastrais': True,
        'adicionar_info_contato': True, 'atualizar_dados_meu_projeto': True,
        'enviar_relatorios_semestrais': True, 'receber_not_doacoes': True,
        'editar_suas_infos': True, 'ver_projetos': True, 'visualizar_embaixadores': True,
    }


class GerenteDeProjeto(AbstractUserRole):
    available_permissions = {
        'inserir_relatorios': True, 'armazenar_dados_projetos': True,
        'permitir_voluntario': True, 'visualizar_voluntarios': True,
        'visualizar_embaixadores': True, 'visualizar_relatorio': True,
        'visualizar_projetos': True, 'permitir_embaixador': True,
        'permitir_projeto': True, 'visualizar_doacoes': True,
        'editar_suas_infos': True, 'ver_projetos': True,
    }
