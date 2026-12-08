from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from .cidades import coordenadas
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
    email_verificado = models.BooleanField(default=False)
    aceitou_termos_em = models.DateTimeField("Aceitou os termos em", null=True, blank=True)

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
    logo = models.ImageField("Logo", upload_to="projetos/logos/", blank=True)
    capa = models.ImageField("Foto de capa", upload_to="projetos/capas/", blank=True)
    meta_doacao = models.DecimalField("Meta de arrecadação (R$)", max_digits=10, decimal_places=2,
                                      null=True, blank=True, validators=[MinValueValidator(1)])
    meta_voluntarios = models.PositiveIntegerField("Meta de voluntários", null=True, blank=True,
                                                   validators=[MinValueValidator(1), MaxValueValidator(10000)])
    chave_pix = models.CharField("Chave Pix", max_length=77, blank=True,
                                 help_text="Opcional. Permite gerar QR Code Pix para doações.")
    latitude = models.FloatField(null=True, blank=True, editable=False)
    longitude = models.FloatField(null=True, blank=True, editable=False)
    aprovado = models.BooleanField("Aprovado pela gestão", default=False)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado_em"]

    def __str__(self):
        return self.nome

    def save(self, *args, **kwargs):
        coord = coordenadas(self.cidade)
        self.latitude, self.longitude = coord if coord else (None, None)
        super().save(*args, **kwargs)

    @property
    def total_doado(self):
        """Soma apenas doações confirmadas pelo responsável."""
        return self.doacoes.filter(status="confirmada").aggregate(
            total=models.Sum("valor"))["total"] or 0

    @property
    def total_voluntarios_aprovados(self):
        return self.voluntarios.filter(status="aprovado").count()

    @property
    def percentual_meta_doacao(self):
        if not self.meta_doacao:
            return None
        return min(100, int(self.total_doado * 100 / self.meta_doacao))

    @property
    def percentual_meta_voluntarios(self):
        if not self.meta_voluntarios:
            return None
        return min(100, int(self.total_voluntarios_aprovados * 100 / self.meta_voluntarios))

    @property
    def nota_media(self):
        return self.avaliacoes.filter(visivel=True).aggregate(m=models.Avg("nota"))["m"]


class FotoProjeto(models.Model):
    projeto = models.ForeignKey(Projeto, on_delete=models.CASCADE, related_name="fotos")
    imagem = models.ImageField("Foto", upload_to="projetos/galeria/")
    legenda = models.CharField("Legenda", max_length=120, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "foto do projeto"
        verbose_name_plural = "fotos do projeto"
        ordering = ["-criado_em"]

    def __str__(self):
        return f"Foto de {self.projeto}"


class Demanda(models.Model):
    class Status(models.TextChoices):
        ABERTA = "aberta", "Aberta"
        ANDAMENTO = "andamento", "Em andamento"
        ATENDIDA = "atendida", "Atendida"

    projeto = models.ForeignKey(Projeto, on_delete=models.CASCADE, related_name="demandas")
    nome = models.CharField("Título", max_length=50)
    descricao = models.TextField("Descrição", max_length=200)
    contato = models.CharField("Contato para esta demanda", max_length=50)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ABERTA)
    prazo = models.DateField("Prazo (opcional)", null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["status", "prazo", "-criado_em"]

    @property
    def atrasada(self):
        return bool(self.prazo and self.status != self.Status.ATENDIDA and self.prazo < timezone.localdate())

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
    class Status(models.TextChoices):
        PENDENTE = "pendente", "Aguardando confirmação"
        CONFIRMADA = "confirmada", "Confirmada"

    doador = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                               related_name="doacoes")
    projeto = models.ForeignKey(Projeto, on_delete=models.CASCADE, related_name="doacoes")
    valor = models.DecimalField("Valor (R$)", max_digits=10, decimal_places=2,
                                validators=[MinValueValidator(1)])
    mensagem = models.CharField("Mensagem (opcional)", max_length=200, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDENTE)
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


class HoraVoluntaria(models.Model):
    """Horas de trabalho registradas pelo dono do projeto para um voluntário aprovado."""

    voluntariado = models.ForeignKey(Voluntariado, on_delete=models.CASCADE, related_name="horas")
    horas = models.DecimalField("Horas", max_digits=4, decimal_places=1,
                                validators=[MinValueValidator(0.5), MaxValueValidator(24)])
    data = models.DateField("Data da atividade", default=timezone.localdate)
    descricao = models.CharField("O que foi feito", max_length=150, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "hora voluntária"
        verbose_name_plural = "horas voluntárias"
        ordering = ["-data", "-criado_em"]

    def __str__(self):
        return f"{self.horas}h de {self.voluntariado.voluntario}"


class CandidaturaEmbaixador(models.Model):
    class Status(models.TextChoices):
        PENDENTE = "pendente", "Pendente"
        APROVADA = "aprovada", "Aprovada"
        RECUSADA = "recusada", "Recusada"

    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name="candidaturas_embaixador")
    mensagem = models.TextField("Por que você quer ser embaixador?", max_length=500)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDENTE)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "candidatura a embaixador"
        verbose_name_plural = "candidaturas a embaixador"
        ordering = ["-criado_em"]

    def __str__(self):
        return f"{self.usuario} ({self.get_status_display()})"


class Avaliacao(models.Model):
    projeto = models.ForeignKey(Projeto, on_delete=models.CASCADE, related_name="avaliacoes")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name="avaliacoes")
    nota = models.PositiveSmallIntegerField("Nota (1 a 5)",
                                            validators=[MinValueValidator(1), MaxValueValidator(5)])
    comentario = models.TextField("Comentário", max_length=500, blank=True)
    visivel = models.BooleanField("Visível (moderação)", default=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "avaliação"
        verbose_name_plural = "avaliações"
        ordering = ["-criado_em"]
        constraints = [models.UniqueConstraint(fields=["projeto", "usuario"], name="uma_avaliacao_por_usuario")]

    def __str__(self):
        return f"{self.nota}★ de {self.usuario} em {self.projeto}"


class Notificacao(models.Model):
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name="notificacoes")
    texto = models.CharField(max_length=200)
    url = models.CharField(max_length=200, blank=True)
    lida = models.BooleanField(default=False)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "notificação"
        verbose_name_plural = "notificações"
        ordering = ["-criado_em"]

    def __str__(self):
        return f"{self.usuario}: {self.texto}"


class Depoimento(models.Model):
    """Depoimentos exibidos na home. Cadastrados pela gestão no admin (com autorização da pessoa)."""

    nome = models.CharField(max_length=60)
    funcao = models.CharField("Quem é", max_length=80, help_text="Ex.: Voluntária na Horta Viva")
    texto = models.TextField(max_length=300)
    ativo = models.BooleanField(default=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado_em"]

    def __str__(self):
        return f"{self.nome}: {self.texto[:40]}"
