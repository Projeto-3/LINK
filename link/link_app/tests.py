from datetime import date

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from rolepermissions.checkers import has_permission, has_role
from rolepermissions.roles import assign_role

from .models import CustomUser, Doacao, Projeto, Voluntariado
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
        self.client.post(url, {"valor": "25.50", "mensagem": "Boa sorte"})
        self.assertEqual(Doacao.objects.get().valor, 25.50)
        self.assertEqual(self.projeto.total_doado, 25.50)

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
                         {"nome": "Sementes", "descricao": "Precisamos", "contato": "x", "ativa": "on"})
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
