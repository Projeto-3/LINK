from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator
from django.db import models

from .validations.cnpj import validar_cnpj
from .validations.cpf import validar_cpf
from .validations.nomeUsuario import validar_nome_usuario


class TipoDoUsuario(models.TextChoices):
    """Tipos de usuário. O valor é também o nome do papel (role) em link/roles.py."""

    VOLUNTARIO = "voluntario", "Voluntário"
    EMBAIXADOR = "embaixador", "Embaixador"
    DONO_DE_PROJETO = "dono_de_projeto", "Dono de projeto"
    GERENTE_DE_PROJETO = "gerente_de_projeto", "Gerente"


class CustomUser(AbstractUser):
    """Usuário do LINK. A senha é guardada com hash pelo próprio Django."""

    username = models.CharField(
        "Nome de usuário",
        max_length=30,
        unique=True,
        validators=[validar_nome_usuario],
        error_messages={"unique": "Já existe um usuário com esse nome."},
    )
    email = models.EmailField("E-mail", unique=True,
                              error_messages={"unique": "Já existe uma conta com esse e-mail."})
    first_name = models.CharField("Nome", max_length=30)
    last_name = models.CharField("Sobrenome", max_length=50)
    cpf = models.CharField("CPF", max_length=11, unique=True, null=True, blank=True,
                           validators=[validar_cpf])
    cnpj = models.CharField("CNPJ", max_length=14, unique=True, null=True, blank=True,
                            validators=[validar_cnpj])
    cidade = models.CharField("Cidade", max_length=50, blank=True)
    data_nascimento = models.DateField("Data de nascimento", null=True, blank=True)
    tipo = models.CharField("Tipo de usuário", max_length=20, choices=TipoDoUsuario.choices,
                            default=TipoDoUsuario.VOLUNTARIO)

    class Meta:
        verbose_name = "usuário"
        verbose_name_plural = "usuários"

    @property
    def nome_completo(self):
        return self.get_full_name() or self.username

    def __str__(self):
        return self.nome_completo


class AreaDeAtuacao(models.TextChoices):
    EDUCACAO = "educacao", "Educação"
    SAUDE = "saude", "Saúde"
    MEIO_AMBIENTE = "meio_ambiente", "Meio ambiente"
    CULTURA = "cultura", "Cultura"
    ASSISTENCIA = "assistencia_social", "Assistência social"
    ESPORTE = "esporte", "Esporte e lazer"
    OUTROS = "outros", "Outros"


class Projeto(models.Model):
    nome = models.CharField("Nome do projeto", max_length=100)
    dono = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="projetos", verbose_name="Responsável")
    descricao = models.TextField("Descrição", max_length=1000)
    area_atuacao = models.CharField("Área de atuação", max_length=20,
                                    choices=AreaDeAtuacao.choices, default=AreaDeAtuacao.OUTROS)
    cidade = models.CharField("Cidade", max_length=50)
    contato_telefone = models.CharField("Telefone de contato", max_length=20, blank=True)
    contato_email = models.EmailField("E-mail de contato")
    redes_sociais = models.CharField("Redes sociais", max_length=100, blank=True)
    aprovado = models.BooleanField("Aprovado pela gestão", default=False)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado_em"]

    def __str__(self):
        return self.nome

    @property
    def total_doado(self):
        return self.doacoes.aggregate(total=models.Sum("valor"))["total"] or 0


class Demanda(models.Model):
    projeto = models.ForeignKey(Projeto, on_delete=models.CASCADE, related_name="demandas")
    nome = models.CharField("Título", max_length=50)
    descricao = models.TextField("Descrição", max_length=200)
    contato = models.CharField("Contato para esta demanda", max_length=50)
    ativa = models.BooleanField(default=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado_em"]

    def __str__(self):
        return f"{self.nome} ({self.projeto})"


class Relatorio(models.Model):
    projeto = models.ForeignKey(Projeto, on_delete=models.CASCADE, related_name="relatorios")
    titulo = models.CharField("Título", max_length=50)
    descricao = models.TextField("Relatório", max_length=15000)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado_em"]

    def __str__(self):
        return f"{self.titulo} ({self.projeto})"


class Doacao(models.Model):
    doador = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                               related_name="doacoes")
    projeto = models.ForeignKey(Projeto, on_delete=models.CASCADE, related_name="doacoes")
    valor = models.DecimalField("Valor (R$)", max_digits=10, decimal_places=2,
                                validators=[MinValueValidator(1)])
    mensagem = models.CharField("Mensagem (opcional)", max_length=200, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "doação"
        verbose_name_plural = "doações"
        ordering = ["-criado_em"]

    def __str__(self):
        return f"R$ {self.valor} de {self.doador} para {self.projeto}"


class Voluntariado(models.Model):
    class Status(models.TextChoices):
        PENDENTE = "pendente", "Pendente"
        APROVADO = "aprovado", "Aprovado"
        RECUSADO = "recusado", "Recusado"

    voluntario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                   related_name="voluntariados")
    projeto = models.ForeignKey(Projeto, on_delete=models.CASCADE, related_name="voluntarios")
    mensagem = models.CharField("Conte por que quer ajudar", max_length=300, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDENTE)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "voluntariado"
        verbose_name_plural = "voluntariados"
        ordering = ["-criado_em"]
        constraints = [
            models.UniqueConstraint(fields=["voluntario", "projeto"], name="voluntario_unico_por_projeto")
        ]

    def __str__(self):
        return f"{self.voluntario} → {self.projeto} ({self.get_status_display()})"
