"""Cria usuários e projetos de exemplo para desenvolvimento.

Uso: python manage.py popular_demo
Todos os usuários de exemplo usam a senha "link12345". Não use em produção.
"""
from django.core.management.base import BaseCommand
from rolepermissions.roles import assign_role

from link_app.models import (Avaliacao, CustomUser, Demanda, Depoimento, Doacao, HoraVoluntaria,
                             Projeto, Relatorio, Voluntariado)

SENHA = "link12345"

USUARIOS = [
    ("gerente", "gerente_de_projeto", "Gabriela", "Gerente", "52998224725", "Recife"),
    ("dono_horta", "dono_de_projeto", "Davi", "Horta", "11144477735", "Recife"),
    ("dona_leitura", "dono_de_projeto", "Débora", "Leitura", "39053344705", "Olinda"),
    ("voluntario", "voluntario", "Vera", "Voluntária", "86288366757", "Recife"),
    ("embaixador", "embaixador", "Eduardo", "Embaixador", "71428793860", "Jaboatão dos Guararapes"),
]


class Command(BaseCommand):
    help = "Cria dados de demonstração (usuários, projetos, demandas e relatórios)."

    def handle(self, *args, **opcoes):
        usuarios = {}
        for username, tipo, nome, sobrenome, cpf, cidade in USUARIOS:
            u, criado = CustomUser.objects.get_or_create(username=username, defaults=dict(
                email=f"{username}@exemplo.com", first_name=nome, last_name=sobrenome,
                cpf=cpf, cidade=cidade, tipo=tipo, data_nascimento="1995-03-15"))
            if criado:
                u.set_password(SENHA)
                u.save()
                assign_role(u, tipo)
            usuarios[username] = u

        projetos = [
            ("Horta Comunitária Viva", "dono_horta", "meio_ambiente", "Recife",
             "Hortas em terrenos ociosos do bairro, com oficinas de plantio para crianças e famílias.",
             [("Mudas e sementes", "Doações de mudas de hortaliças e sementes."),
              ("Voluntários aos sábados", "Ajuda no preparo da terra e nas oficinas.")],
             dict(chave_pix="horta@exemplo.com", meta_doacao=2000, meta_voluntarios=10)),
            ("Biblioteca Ambulante", "dona_leitura", "educacao", "Olinda",
             "Carrinhos de livros que percorrem comunidades emprestando livros e promovendo rodas de leitura.",
             [("Livros infantis", "Aceitamos livros em bom estado para crianças de 4 a 12 anos.")],
             dict(meta_voluntarios=5)),
        ]
        criados = {}
        for nome, dono, area, cidade, descricao, demandas, extra in projetos:
            p, criado = Projeto.objects.get_or_create(nome=nome, defaults=dict(
                dono=usuarios[dono], area_atuacao=area, cidade=cidade, descricao=descricao,
                contato_email=f"contato@{dono}.exemplo.com", contato_telefone="(81) 90000-0000",
                redes_sociais=f"@{dono}", aprovado=True, **extra))
            for campo, valor in extra.items():  # atualiza metas/Pix também em bancos já populados
                setattr(p, campo, valor)
            p.save()
            criados[nome] = p
            if criado:
                for titulo, desc in demandas:
                    Demanda.objects.create(projeto=p, nome=titulo, descricao=desc, contato=p.contato_email)
                Relatorio.objects.create(projeto=p, titulo="Relatório do 1º semestre",
                                         descricao="Resumo das atividades, número de pessoas atendidas e próximos passos.")

        horta = criados["Horta Comunitária Viva"]
        v, novo = Voluntariado.objects.get_or_create(
            voluntario=usuarios["voluntario"], projeto=horta,
            defaults=dict(status="aprovado", mensagem="Adoro plantar e quero ajudar!"))
        if novo:
            HoraVoluntaria.objects.create(voluntariado=v, horas=4, descricao="Oficina de plantio")
            HoraVoluntaria.objects.create(voluntariado=v, horas=3.5, descricao="Preparo dos canteiros")
            Doacao.objects.create(doador=usuarios["voluntario"], projeto=horta, valor=50,
                                  status="confirmada", mensagem="Boa sorte!")
            Avaliacao.objects.create(projeto=horta, usuario=usuarios["voluntario"], nota=5,
                                     comentario="Projeto muito bem organizado e acolhedor.")

        # Depoimentos de EXEMPLO (para visualizar o layout). Em produção, cadastre depoimentos
        # reais, com autorização das pessoas, pelo /admin/.
        for nome, funcao, texto in [
            ("Vera (exemplo)", "Voluntária na Horta Viva", "Encontrei no LINK um jeito simples de ajudar perto de casa."),
            ("Davi (exemplo)", "Dono de projeto", "Em uma semana conseguimos novos voluntários e doações pelo Pix."),
            ("Eduardo (exemplo)", "Embaixador", "Divulgar os projetos da minha cidade ficou muito mais fácil."),
        ]:
            Depoimento.objects.get_or_create(nome=nome, defaults=dict(funcao=funcao, texto=texto))

        self.stdout.write(self.style.SUCCESS(
            f"Pronto. Usuários de exemplo: {', '.join(u[0] for u in USUARIOS)} (senha: {SENHA})"))
