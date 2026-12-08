from datetime import date

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from rolepermissions.checkers import has_permission, has_role
from rolepermissions.roles import assign_role

from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile

from . import pix
from .cidades import coordenadas
from .models import (Avaliacao, CandidaturaEmbaixador, CustomUser, Demanda, Doacao, HoraVoluntaria,
                     Notificacao, Projeto, Voluntariado)
from .notificacoes import ler_token_email
from .selos import selos
from .validations import cnpj, cpf
from .validations.nomeUsuario import validar_nome_usuario

CPF_OK = "529.982.247-25"
CNPJ_OK = "11.222.333/0001-81"


class ValidacoesTests(TestCase):
    def test_cpf(self):
        self.assertTrue(cpf.validate(CPF_OK))
        self.assertTrue(cpf.validate("52998224725"))
        self.assertFalse(cpf.validate("529.982.247-26"))
        self.assertFalse(cpf.validate("111.111.111-11"))
        self.assertFalse(cpf.validate("123"))
        self.assertFalse(cpf.validate("abc.def.ghi-jk"))

    def test_cnpj(self):
        self.assertTrue(cnpj.validate(CNPJ_OK))
        self.assertFalse(cnpj.validate("11.222.333/0001-80"))
        self.assertFalse(cnpj.validate("00000000000000"))
        self.assertFalse(cnpj.validate("123"))

    def test_nome_usuario(self):
        validar_nome_usuario("maria_123")
        for ruim in ("a", "maria.silva", "maria@x", "maria-s", "ma ria", "m+a"):
            with self.assertRaises(ValidationError):
                validar_nome_usuario(ruim)


def cria_usuario(username="ana", tipo="voluntario", **extra):
    u = CustomUser.objects.create_user(username=username, password="Senha-forte-123",
                                       email=f"{username}@ex.com", first_name="Ana",
                                       last_name="Silva", tipo=tipo, **extra)
    assign_role(u, tipo)
    return u


def cria_projeto(dono, aprovado=True, **extra):
    dados = dict(nome="Horta Viva", descricao="Hortas comunitárias", cidade="Recife",
                 contato_email="horta@ex.com")
    dados.update(extra)
    return Projeto.objects.create(dono=dono, aprovado=aprovado, **dados)


class CadastroTests(TestCase):
    dados = {
        "username": "maria", "first_name": "Maria", "last_name": "Souza", "email": "maria@ex.com",
        "cpf": CPF_OK, "cnpj": "", "cidade": "Recife", "data_nascimento": "2000-05-10",
        "tipo": "voluntario", "password1": "Senha-forte-123", "password2": "Senha-forte-123",
        "aceito_termos": "on",
    }

    def test_cadastro_ok_cria_usuario_com_papel_e_senha_com_hash(self):
        r = self.client.post(reverse("cadastro"), self.dados)
        self.assertRedirects(r, reverse("painel"))
        u = CustomUser.objects.get(username="maria")
        self.assertEqual(u.cpf, "52998224725")
        self.assertNotEqual(u.password, "Senha-forte-123")
        self.assertTrue(has_role(u, "voluntario"))
        self.assertTrue(has_permission(u, "voluntariar"))

    def test_cpf_invalido(self):
        r = self.client.post(reverse("cadastro"), {**self.dados, "cpf": "111.111.111-11"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(CustomUser.objects.exists())

    def test_cpf_duplicado(self):
        cria_usuario(cpf="52998224725")
        r = self.client.post(reverse("cadastro"), {**self.dados, "username": "outra", "email": "o@ex.com"})
        self.assertFalse(CustomUser.objects.filter(username="outra").exists())
        self.assertContains(r, "Já existe uma conta com esse CPF")

    def test_nao_permite_virar_gerente_pelo_cadastro(self):
        r = self.client.post(reverse("cadastro"), {**self.dados, "tipo": "gerente_de_projeto"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(CustomUser.objects.exists())

    def test_menor_de_16_anos_e_data_futura(self):
        ano = date.today().year
        for nasc in (f"{ano - 10}-01-01", f"{ano + 1}-01-01"):
            self.client.post(reverse("cadastro"), {**self.dados, "data_nascimento": nasc})
        self.assertFalse(CustomUser.objects.exists())

    def test_nome_de_usuario_com_simbolo(self):
        self.client.post(reverse("cadastro"), {**self.dados, "username": "ma.ria"})
        self.assertFalse(CustomUser.objects.exists())

    def test_cnpj_opcional_e_validado(self):
        self.client.post(reverse("cadastro"), {**self.dados, "tipo": "dono_de_projeto", "cnpj": CNPJ_OK})
        self.assertEqual(CustomUser.objects.get().cnpj, "11222333000181")

    def test_login_e_logout(self):
        cria_usuario()
        self.assertTrue(self.client.login(username="ana", password="Senha-forte-123"))
        r = self.client.post(reverse("logout"))
        self.assertRedirects(r, reverse("home"))


class PaginasPublicasTests(TestCase):
    def setUp(self):
        self.dono = cria_usuario("dono", "dono_de_projeto")
        self.publico = cria_projeto(self.dono)
        self.rascunho = cria_projeto(self.dono, aprovado=False, nome="Oculto")

    def test_home_e_lista(self):
        self.assertContains(self.client.get(reverse("home")), "Horta Viva")
        r = self.client.get(reverse("projetos"))
        self.assertContains(r, "Horta Viva")
        self.assertNotContains(r, "Oculto")

    def test_filtros(self):
        self.assertContains(self.client.get(reverse("projetos"), {"cidade": "Recife"}), "Horta Viva")
        self.assertNotContains(self.client.get(reverse("projetos"), {"cidade": "Olinda"}), "Horta Viva")
        self.assertNotContains(self.client.get(reverse("projetos"), {"area": "saude"}), "Horta Viva")
        self.assertContains(self.client.get(reverse("projetos"), {"q": "hortas"}), "Horta Viva")

    def test_detalhe_de_projeto_nao_aprovado_e_negado_ao_publico(self):
        self.assertEqual(self.client.get(reverse("projeto_detalhe", args=[self.rascunho.pk])).status_code, 403)
        self.client.force_login(self.dono)
        self.assertEqual(self.client.get(reverse("projeto_detalhe", args=[self.rascunho.pk])).status_code, 200)

    def test_contato_so_para_logados(self):
        url = reverse("projeto_detalhe", args=[self.publico.pk])
        self.assertNotContains(self.client.get(url), "horta@ex.com")
        self.client.force_login(cria_usuario("vol"))
        self.assertContains(self.client.get(url), "horta@ex.com")

    def test_embaixadores(self):
        cria_usuario("emb", "embaixador", cidade="Recife")
        self.assertContains(self.client.get(reverse("embaixadores")), "Ana Silva")


class FluxosTests(TestCase):
    def setUp(self):
        self.dono = cria_usuario("dono", "dono_de_projeto")
        self.vol = cria_usuario("vol", "voluntario")
        self.gerente = cria_usuario("ger", "gerente_de_projeto")
        self.projeto = cria_projeto(self.dono)

    def test_painel_exige_login(self):
        r = self.client.get(reverse("painel"))
        self.assertRedirects(r, f"{reverse('login')}?next={reverse('painel')}")

    def test_voluntario_nao_cadastra_projeto(self):
        self.client.force_login(self.vol)
        self.assertEqual(self.client.get(reverse("projeto_novo")).status_code, 403)

    def test_dono_cadastra_projeto_que_nasce_nao_aprovado(self):
        self.client.force_login(self.dono)
        r = self.client.post(reverse("projeto_novo"), {
            "nome": "Novo", "descricao": "d", "area_atuacao": "saude", "cidade": "Olinda",
            "contato_telefone": "", "contato_email": "n@ex.com", "redes_sociais": ""})
        novo = Projeto.objects.get(nome="Novo")
        self.assertRedirects(r, reverse("projeto_detalhe", args=[novo.pk]))
        self.assertFalse(novo.aprovado)

    def test_gerente_aprova_projeto_e_voluntario_nao(self):
        novo = cria_projeto(self.dono, aprovado=False)
        url = reverse("projeto_aprovar", args=[novo.pk])
        self.client.force_login(self.vol)
        self.assertEqual(self.client.post(url, {"aprovar": "1"}).status_code, 403)
        self.client.force_login(self.gerente)
        self.client.post(url, {"aprovar": "1"})
        novo.refresh_from_db()
        self.assertTrue(novo.aprovado)

    def test_aprovar_exige_post(self):
        self.client.force_login(self.gerente)
        self.assertEqual(self.client.get(reverse("projeto_aprovar", args=[self.projeto.pk])).status_code, 405)

    def test_voluntariar_uma_vez_e_dono_decide(self):
        self.client.force_login(self.vol)
        url = reverse("voluntariar", args=[self.projeto.pk])
        self.client.post(url, {"mensagem": "Quero ajudar"})
        self.client.post(url, {"mensagem": "de novo"})
        self.assertEqual(Voluntariado.objects.count(), 1)
        v = Voluntariado.objects.get()

        self.client.force_login(self.vol)  # o próprio voluntário não pode aprovar
        self.assertEqual(self.client.post(reverse("voluntariado_decidir", args=[v.pk, "aprovar"])).status_code, 403)

        outro_dono = cria_usuario("outrodono", "dono_de_projeto")
        self.client.force_login(outro_dono)  # dono de outro projeto também não
        self.assertEqual(self.client.post(reverse("voluntariado_decidir", args=[v.pk, "aprovar"])).status_code, 403)

        self.client.force_login(self.dono)
        self.client.post(reverse("voluntariado_decidir", args=[v.pk, "aprovar"]))
        v.refresh_from_db()
        self.assertEqual(v.status, Voluntariado.Status.APROVADO)

    def test_nao_voluntaria_em_projeto_nao_aprovado(self):
        oculto = cria_projeto(self.dono, aprovado=False)
        self.client.force_login(self.vol)
        self.assertEqual(self.client.get(reverse("voluntariar", args=[oculto.pk])).status_code, 404)

    def test_doacao(self):
        self.client.force_login(self.vol)
        url = reverse("doar", args=[self.projeto.pk])
        self.client.post(url, {"valor": "0", "mensagem": ""})  # inválida
        self.assertEqual(Doacao.objects.count(), 0)
        r = self.client.post(url, {"valor": "25.50", "mensagem": "Boa sorte"})
        d = Doacao.objects.get()
        self.assertRedirects(r, reverse("doacao_detalhe", args=[d.pk]))
        self.assertEqual(d.valor, 25.50)
        self.assertEqual(d.status, "pendente")
        self.assertEqual(self.projeto.total_doado, 0)  # só conta depois de confirmada

    def test_dono_so_edita_o_proprio_projeto(self):
        outro = cria_usuario("outro", "dono_de_projeto")
        self.client.force_login(outro)
        self.assertEqual(self.client.get(reverse("projeto_editar", args=[self.projeto.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("demanda_nova", args=[self.projeto.pk])).status_code, 403)
        self.client.force_login(self.dono)
        self.assertEqual(self.client.get(reverse("projeto_editar", args=[self.projeto.pk])).status_code, 200)

    def test_dono_publica_demanda_e_relatorio(self):
        self.client.force_login(self.dono)
        self.client.post(reverse("demanda_nova", args=[self.projeto.pk]),
                         {"nome": "Sementes", "descricao": "Precisamos", "contato": "x", "status": "aberta"})
        self.client.post(reverse("relatorio_novo", args=[self.projeto.pk]),
                         {"titulo": "1º semestre", "descricao": "Tudo certo"})
        r = self.client.get(reverse("projeto_detalhe", args=[self.projeto.pk]))
        self.assertContains(r, "Sementes")
        self.assertContains(r, "1º semestre")

    def test_paineis_renderizam_para_cada_papel(self):
        for u in (self.dono, self.vol, self.gerente):
            self.client.force_login(u)
            self.assertEqual(self.client.get(reverse("painel")).status_code, 200)

    def test_perfil_atualiza(self):
        self.client.force_login(self.vol)
        self.client.post(reverse("perfil"), {"first_name": "Nova", "last_name": "Silva",
                                             "email": "vol@ex.com", "cidade": "Olinda", "data_nascimento": ""})
        self.vol.refresh_from_db()
        self.assertEqual(self.vol.first_name, "Nova")


# ---------------------------------------------------------------------------
# Novas funcionalidades
# ---------------------------------------------------------------------------

class PixTests(TestCase):
    def test_crc16_vetor_conhecido(self):
        self.assertEqual(pix.crc16("123456789"), "29B1")

    def test_payload_valido(self):
        codigo = pix.payload_pix("horta@exemplo.com", "Horta Comunitária Viva", "Recife", valor=25.5, txid="LINK7")
        self.assertTrue(codigo.startswith("000201"))
        self.assertIn("br.gov.bcb.pix", codigo)
        self.assertIn("540525.50", codigo)
        self.assertIn("5802BR", codigo)
        self.assertIn("Horta Comunitaria Viva", codigo)
        self.assertEqual(codigo[-4:], pix.crc16(codigo[:-4]))  # CRC confere

    def test_qr_svg(self):
        self.assertIn("<svg", pix.qr_svg("abc"))

    def test_fluxo_doacao_pix_e_confirmacao(self):
        dono = cria_usuario("dono", "dono_de_projeto")
        vol = cria_usuario("vol")
        projeto = cria_projeto(dono, chave_pix="horta@exemplo.com")
        self.client.force_login(vol)
        r = self.client.post(reverse("doar", args=[projeto.pk]), {"valor": "30", "mensagem": ""}, follow=True)
        self.assertContains(r, "Pix copia e cola")
        self.assertContains(r, "<svg")
        d = Doacao.objects.get()
        self.assertTrue(Notificacao.objects.filter(usuario=dono).exists())

        self.client.force_login(vol)  # doador não confirma a própria doação
        self.assertEqual(self.client.post(reverse("doacao_confirmar", args=[d.pk])).status_code, 403)
        self.client.force_login(dono)
        self.client.post(reverse("doacao_confirmar", args=[d.pk]))
        d.refresh_from_db()
        self.assertEqual(d.status, "confirmada")
        self.assertEqual(projeto.total_doado, 30)
        self.assertTrue(Notificacao.objects.filter(usuario=vol, texto__contains="confirmada").exists())

    def test_doacao_so_visivel_para_doador_e_dono(self):
        dono, vol, outro = cria_usuario("dono", "dono_de_projeto"), cria_usuario("vol"), cria_usuario("outro")
        projeto = cria_projeto(dono)
        d = Doacao.objects.create(doador=vol, projeto=projeto, valor=10)
        self.client.force_login(outro)
        self.assertEqual(self.client.get(reverse("doacao_detalhe", args=[d.pk])).status_code, 403)

    def test_chave_pix_invalida(self):
        dono = cria_usuario("dono", "dono_de_projeto")
        self.client.force_login(dono)
        r = self.client.post(reverse("projeto_novo"), {
            "nome": "X", "descricao": "d", "area_atuacao": "saude", "cidade": "Olinda",
            "contato_email": "n@ex.com", "chave_pix": "tem espaco"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Projeto.objects.exists())


class VoluntariadoHorasTests(TestCase):
    def setUp(self):
        self.dono = cria_usuario("dono", "dono_de_projeto")
        self.vol = cria_usuario("vol")
        self.projeto = cria_projeto(self.dono)
        self.v = Voluntariado.objects.create(voluntario=self.vol, projeto=self.projeto, status="aprovado")

    def test_registrar_horas_selos_e_certificado(self):
        self.client.force_login(self.dono)
        r = self.client.post(reverse("horas_registrar", args=[self.v.pk]),
                             {"horas": "12", "data": "2026-01-10", "descricao": "Mutirão"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(HoraVoluntaria.objects.get().horas, 12)
        conquistados = {s["nome"] for s in selos(self.vol) if s["conquistado"]}
        self.assertEqual(conquistados, {"Primeiro passo", "10 horas"})

        self.client.force_login(self.vol)
        pdf = self.client.get(reverse("certificado", args=[self.v.pk]))
        self.assertEqual(pdf.status_code, 200)
        self.assertEqual(pdf["Content-Type"], "application/pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF"))

    def test_certificado_sem_horas_ou_de_outra_pessoa(self):
        self.client.force_login(self.vol)
        self.assertEqual(self.client.get(reverse("certificado", args=[self.v.pk])).status_code, 404)
        HoraVoluntaria.objects.create(voluntariado=self.v, horas=2)
        self.client.force_login(cria_usuario("intruso"))
        self.assertEqual(self.client.get(reverse("certificado", args=[self.v.pk])).status_code, 403)

    def test_so_dono_registra_horas_e_nao_no_futuro(self):
        self.client.force_login(self.vol)
        self.assertEqual(self.client.get(reverse("horas_registrar", args=[self.v.pk])).status_code, 403)
        self.client.force_login(self.dono)
        self.client.post(reverse("horas_registrar", args=[self.v.pk]), {"horas": "2", "data": "2999-01-01"})
        self.assertFalse(HoraVoluntaria.objects.exists())


class EmbaixadorTests(TestCase):
    def test_candidatura_e_aprovacao(self):
        vol, gerente = cria_usuario("vol"), cria_usuario("ger", "gerente_de_projeto")
        self.client.force_login(vol)
        self.client.post(reverse("candidatar_embaixador"), {"mensagem": "Quero divulgar"})
        c = CandidaturaEmbaixador.objects.get()
        self.client.post(reverse("candidatar_embaixador"), {"mensagem": "de novo"})
        self.assertEqual(CandidaturaEmbaixador.objects.count(), 1)

        self.assertEqual(self.client.post(reverse("candidatura_decidir", args=[c.pk, "aprovar"])).status_code, 403)
        self.client.force_login(gerente)
        self.client.post(reverse("candidatura_decidir", args=[c.pk, "aprovar"]))
        vol.refresh_from_db()
        self.assertEqual(vol.tipo, "embaixador")
        self.assertTrue(has_role(vol, "embaixador"))
        self.assertFalse(has_role(vol, "voluntario"))


class AvaliacaoTests(TestCase):
    def setUp(self):
        self.dono = cria_usuario("dono", "dono_de_projeto")
        self.projeto = cria_projeto(self.dono)

    def test_so_quem_participou_avalia(self):
        vol = cria_usuario("vol")
        self.client.force_login(vol)
        self.assertEqual(self.client.get(reverse("avaliar", args=[self.projeto.pk])).status_code, 403)
        Voluntariado.objects.create(voluntario=vol, projeto=self.projeto, status="aprovado")
        self.client.post(reverse("avaliar", args=[self.projeto.pk]), {"nota": 5, "comentario": "Ótimo"})
        self.client.post(reverse("avaliar", args=[self.projeto.pk]), {"nota": 4, "comentario": "Editado"})
        a = Avaliacao.objects.get()  # uma por usuário (atualiza)
        self.assertEqual((a.nota, a.comentario), (4, "Editado"))
        self.assertEqual(self.projeto.nota_media, 4)

    def test_dono_nao_avalia_o_proprio_projeto_e_nota_invalida(self):
        self.client.force_login(self.dono)
        self.assertEqual(self.client.get(reverse("avaliar", args=[self.projeto.pk])).status_code, 403)
        vol = cria_usuario("vol")
        Doacao.objects.create(doador=vol, projeto=self.projeto, valor=5, status="confirmada")
        self.client.force_login(vol)
        self.client.post(reverse("avaliar", args=[self.projeto.pk]), {"nota": 9, "comentario": ""})
        self.assertFalse(Avaliacao.objects.exists())

    def test_moderacao_oculta_avaliacao(self):
        vol, gerente = cria_usuario("vol"), cria_usuario("ger", "gerente_de_projeto")
        a = Avaliacao.objects.create(projeto=self.projeto, usuario=vol, nota=1, comentario="texto ofensivo")
        self.client.force_login(vol)
        self.assertEqual(self.client.post(reverse("avaliacao_moderar", args=[a.pk])).status_code, 403)
        self.client.force_login(gerente)
        self.client.post(reverse("avaliacao_moderar", args=[a.pk]))
        self.client.logout()
        self.assertNotContains(self.client.get(reverse("projeto_detalhe", args=[self.projeto.pk])), "texto ofensivo")


class ContaTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_email_de_confirmacao_e_token(self):
        self.client.post(reverse("cadastro"), CadastroTests.dados)
        u = CustomUser.objects.get(username="maria")
        self.assertFalse(u.email_verificado)
        self.assertEqual(len(mail.outbox), 1)
        token = mail.outbox[0].body.split("/confirmar-email/")[1].split("/")[0]
        self.assertEqual(ler_token_email(token), u.pk)
        self.client.get(reverse("confirmar_email", args=[token]))
        u.refresh_from_db()
        self.assertTrue(u.email_verificado)
        self.assertIsNone(ler_token_email("token-invalido"))

    def test_cadastro_exige_aceite_dos_termos(self):
        dados = {**CadastroTests.dados}
        dados.pop("aceito_termos")
        self.client.post(reverse("cadastro"), dados)
        self.assertFalse(CustomUser.objects.exists())

    def test_cadastro_registra_aceite(self):
        self.client.post(reverse("cadastro"), CadastroTests.dados)
        self.assertIsNotNone(CustomUser.objects.get().aceitou_termos_em)

    def test_recuperacao_de_senha(self):
        cria_usuario("ana")
        r = self.client.post(reverse("password_reset"), {"email": "ana@ex.com"})
        self.assertRedirects(r, "/senha/enviado/")
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/senha/nova/", mail.outbox[0].body)
        self.client.post(reverse("password_reset"), {"email": "naoexiste@ex.com"})  # não revela se existe
        self.assertEqual(len(mail.outbox), 1)

    def test_bloqueio_apos_tentativas_erradas(self):
        cria_usuario("ana")
        for _ in range(5):
            self.client.post(reverse("login"), {"username": "ana", "password": "errada"})
        r = self.client.post(reverse("login"), {"username": "ana", "password": "Senha-forte-123"})
        self.assertEqual(r.status_code, 429)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_normal_limpa_contador(self):
        cria_usuario("ana")
        for _ in range(3):
            self.client.post(reverse("login"), {"username": "ana", "password": "errada"})
        r = self.client.post(reverse("login"), {"username": "ana", "password": "Senha-forte-123"})
        self.assertEqual(r.status_code, 302)

    def test_exportar_dados(self):
        u = cria_usuario("ana", cpf="52998224725")
        self.client.force_login(u)
        r = self.client.get(reverse("exportar_dados"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["conta"]["cpf"], "52998224725")

    def test_excluir_conta_anonimiza(self):
        dono = cria_usuario("dono", "dono_de_projeto", cpf="52998224725")
        projeto = cria_projeto(dono)
        vol = cria_usuario("vol")
        Doacao.objects.create(doador=dono, projeto=projeto, valor=5)
        self.client.force_login(dono)
        self.client.post(reverse("excluir_conta"), {"senha": "errada"})
        dono.refresh_from_db()
        self.assertTrue(dono.is_active)  # senha errada não exclui
        self.client.post(reverse("excluir_conta"), {"senha": "Senha-forte-123"})
        dono.refresh_from_db()
        projeto.refresh_from_db()
        self.assertFalse(dono.is_active)
        self.assertIsNone(dono.cpf)
        self.assertEqual(dono.first_name, "Usuário")
        self.assertFalse(projeto.aprovado)
        self.assertEqual(Doacao.objects.count(), 1)  # registro contábil mantido
        self.assertFalse(self.client.login(username="dono", password="Senha-forte-123"))

    def test_notificacoes_marcam_como_lidas(self):
        u = cria_usuario("ana")
        Notificacao.objects.create(usuario=u, texto="Olá novidade")
        self.client.force_login(u)
        self.assertContains(self.client.get(reverse("painel")), "Olá novidade")
        self.assertContains(self.client.get(reverse("notificacoes")), "Olá novidade")
        self.assertFalse(u.notificacoes.filter(lida=False).exists())

    def test_paginas_legais(self):
        for nome in ("privacidade", "termos"):
            self.assertEqual(self.client.get(reverse(nome)).status_code, 200)


class GestaoTests(TestCase):
    def setUp(self):
        self.gerente = cria_usuario("ger", "gerente_de_projeto")
        self.dono = cria_usuario("dono", "dono_de_projeto")
        self.projeto = cria_projeto(self.dono)
        Doacao.objects.create(doador=self.gerente, projeto=self.projeto, valor=40, status="confirmada")

    def test_acesso(self):
        self.assertEqual(self.client.get(reverse("gestao")).status_code, 302)
        self.client.force_login(self.dono)
        self.assertEqual(self.client.get(reverse("gestao")).status_code, 403)
        self.client.force_login(self.gerente)
        r = self.client.get(reverse("gestao"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "dados-graficos")

    def test_csv(self):
        self.client.force_login(self.gerente)
        for tipo in ("projetos", "doacoes", "voluntarios"):
            r = self.client.get(reverse("exportar_csv", args=[tipo]))
            self.assertEqual(r.status_code, 200)
            self.assertIn("text/csv", r["Content-Type"])
        self.assertIn("Horta Viva", self.client.get(reverse("exportar_csv", args=["projetos"])).content.decode())
        self.assertEqual(self.client.get(reverse("exportar_csv", args=["outro"])).status_code, 404)
        self.client.force_login(self.dono)
        self.assertEqual(self.client.get(reverse("exportar_csv", args=["doacoes"])).status_code, 403)

    def test_csv_neutraliza_formulas(self):
        from .views_gestao import _seguro
        self.assertEqual(_seguro("=1+1"), "'=1+1")
        self.assertEqual(_seguro("normal"), "normal")


class MapaApiTests(TestCase):
    def setUp(self):
        self.dono = cria_usuario("dono", "dono_de_projeto")
        self.projeto = cria_projeto(self.dono)
        cria_projeto(self.dono, aprovado=False, nome="Oculto")

    def test_coordenadas(self):
        self.assertEqual(coordenadas("recife"), coordenadas("  Récife "))
        self.assertIsNone(coordenadas("Cidade Inexistente"))
        self.assertIsNotNone(self.projeto.latitude)

    def test_mapa(self):
        self.assertEqual(self.client.get(reverse("mapa")).status_code, 200)
        dados = self.client.get(reverse("mapa_dados")).json()["projetos"]
        self.assertEqual([p["nome"] for p in dados], ["Horta Viva"])

    def test_api_publica_sem_dados_sensiveis(self):
        r = self.client.get("/api/projetos/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["count"], 1)
        corpo = r.content.decode()
        self.assertNotIn("horta@ex.com", corpo)  # e-mail de contato não é exposto
        self.assertNotIn("dono@ex.com", corpo)
        d = self.client.get(f"/api/projetos/{self.projeto.pk}/").json()
        self.assertIn("demandas", d)
        self.assertEqual(self.client.get("/api/projetos/?cidade=Olinda").json()["count"], 0)
        self.assertEqual(self.client.get("/api/estatisticas/").json()["projetos"], 1)

    def test_api_e_somente_leitura(self):
        self.assertEqual(self.client.post("/api/projetos/", {}).status_code, 405)
        oculto = Projeto.objects.get(nome="Oculto")
        self.assertEqual(self.client.get(f"/api/projetos/{oculto.pk}/").status_code, 404)


class ListaTests(TestCase):
    def test_paginacao_e_ordenacao(self):
        dono = cria_usuario("dono", "dono_de_projeto")
        for i in range(11):
            cria_projeto(dono, nome=f"Projeto {i:02d}")
        r = self.client.get(reverse("projetos"), {"ordem": "nome"})
        self.assertEqual(len(r.context["pagina"]), 9)
        self.assertContains(r, "Próxima")
        r2 = self.client.get(reverse("projetos"), {"ordem": "nome", "pagina": 2})
        self.assertEqual(len(r2.context["pagina"]), 2)
        self.assertEqual(self.client.get(reverse("projetos"), {"ordem": "inexistente"}).status_code, 200)


class UploadETemaTests(TestCase):
    def _png(self, nome="x.png"):
        import io
        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (10, 10), "green").save(buf, "PNG")
        return SimpleUploadedFile(nome, buf.getvalue(), content_type="image/png")

    def test_upload_de_capa_e_galeria(self):
        import shutil, tempfile
        from django.test import override_settings
        pasta = tempfile.mkdtemp()
        try:
            with override_settings(MEDIA_ROOT=pasta):
                dono = cria_usuario("dono", "dono_de_projeto")
                projeto = cria_projeto(dono)
                self.client.force_login(dono)
                self.client.post(reverse("foto_nova", args=[projeto.pk]), {"imagem": self._png(), "legenda": "Mutirão"})
                self.assertEqual(projeto.fotos.count(), 1)
                r = self.client.get(reverse("projeto_detalhe", args=[projeto.pk]))
                self.assertContains(r, "Mutirão")
                foto = projeto.fotos.get()
                self.client.post(reverse("foto_excluir", args=[foto.pk]))
                self.assertEqual(projeto.fotos.count(), 0)
        finally:
            shutil.rmtree(pasta, ignore_errors=True)

    def test_arquivo_que_nao_e_imagem_e_recusado(self):
        dono = cria_usuario("dono", "dono_de_projeto")
        projeto = cria_projeto(dono)
        self.client.force_login(dono)
        falso = SimpleUploadedFile("virus.png", b"isto nao e uma imagem", content_type="image/png")
        self.client.post(reverse("foto_nova", args=[projeto.pk]), {"imagem": falso})
        self.assertEqual(projeto.fotos.count(), 0)

    def test_outro_dono_nao_envia_fotos(self):
        dono, outro = cria_usuario("dono", "dono_de_projeto"), cria_usuario("outro", "dono_de_projeto")
        projeto = cria_projeto(dono)
        self.client.force_login(outro)
        self.assertEqual(self.client.get(reverse("foto_nova", args=[projeto.pk])).status_code, 403)

    def test_demanda_atrasada_e_status(self):
        dono = cria_usuario("dono", "dono_de_projeto")
        projeto = cria_projeto(dono)
        d = Demanda.objects.create(projeto=projeto, nome="X", descricao="d", contato="c", prazo=date(2020, 1, 1))
        self.assertTrue(d.atrasada)
        d.status = "atendida"
        self.assertFalse(d.atrasada)

    def test_meta_de_doacao_em_percentual(self):
        dono = cria_usuario("dono", "dono_de_projeto")
        projeto = cria_projeto(dono, meta_doacao=200)
        Doacao.objects.create(doador=dono, projeto=projeto, valor=50, status="confirmada")
        Doacao.objects.create(doador=dono, projeto=projeto, valor=500, status="pendente")  # não conta
        self.assertEqual(projeto.percentual_meta_doacao, 25)
        self.assertIsNone(cria_projeto(dono, nome="Sem meta").percentual_meta_doacao)

    def test_home_com_depoimentos_e_404_personalizado(self):
        from .models import Depoimento
        Depoimento.objects.create(nome="Fulana", funcao="Voluntária", texto="Foi lindo")
        self.assertContains(self.client.get(reverse("home")), "Foi lindo")
        self.assertContains(self.client.get("/nao-existe/"), "Página não encontrada", status_code=404)


class LembretesTests(TestCase):
    def test_lembrete_de_relatorio_atrasado_sem_repetir(self):
        from datetime import timedelta
        from django.core.management import call_command
        from django.utils import timezone
        dono = cria_usuario("dono", "dono_de_projeto")
        antigo = cria_projeto(dono)
        Projeto.objects.filter(pk=antigo.pk).update(criado_em=timezone.now() - timedelta(days=200))
        novo = cria_projeto(dono, nome="Recente")  # ainda não tem 6 meses
        call_command("lembretes_relatorios", verbosity=0)
        call_command("lembretes_relatorios", verbosity=0)  # segunda execução não duplica
        self.assertEqual(Notificacao.objects.filter(usuario=dono).count(), 1)
        self.assertIn("Horta Viva", Notificacao.objects.get().texto)
