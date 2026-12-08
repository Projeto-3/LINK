from datetime import date

from django import forms
from django.contrib.auth.forms import (AuthenticationForm, PasswordChangeForm, PasswordResetForm,
                                       SetPasswordForm, UserCreationForm)
from django.core.validators import RegexValidator
from django.utils import timezone
from django.utils.safestring import mark_safe
from rolepermissions.roles import assign_role

from .models import (Avaliacao, CandidaturaEmbaixador, CustomUser, Demanda, Doacao, FotoProjeto,
                     HoraVoluntaria, Projeto, Relatorio, TipoDoUsuario, Voluntariado)
from .validations import cnpj as cnpj_val
from .validations import cpf as cpf_val

# Tipos que a própria pessoa pode escolher ao se cadastrar.
# Embaixador e gerente são concedidos pela gestão (pelo admin).
TIPOS_NO_CADASTRO = [
    (TipoDoUsuario.VOLUNTARIO.value, TipoDoUsuario.VOLUNTARIO.label),
    (TipoDoUsuario.DONO_DE_PROJETO.value, TipoDoUsuario.DONO_DE_PROJETO.label),
]


class BootstrapMixin:
    """Aplica as classes do Bootstrap em todos os campos."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            w = campo.widget
            if isinstance(w, forms.CheckboxInput):
                w.attrs["class"] = "form-check-input"
            elif isinstance(w, forms.Select):
                w.attrs["class"] = "form-select"
            elif isinstance(w, forms.ClearableFileInput):
                w.attrs["class"] = "form-control"
                w.attrs["accept"] = "image/*"
            else:
                w.attrs["class"] = "form-control"


TAMANHO_MAX_IMAGEM = 5 * 1024 * 1024  # 5 MB


def validar_imagem(arquivo):
    """Limita o tamanho. O tipo é verificado pelo ImageField (Pillow abre o arquivo de verdade)."""
    if arquivo and arquivo.size > TAMANHO_MAX_IMAGEM:
        raise forms.ValidationError("A imagem pode ter no máximo 5 MB.")


validar_chave_pix = RegexValidator(r"^[\w.@+\-]{5,77}$", "Chave Pix inválida (sem espaços; e-mail, telefone, CPF/CNPJ ou chave aleatória).")


def _validar_nascimento(valor):
    if valor and valor > date.today():
        raise forms.ValidationError("A data de nascimento não pode estar no futuro.")
    if valor and (date.today() - valor).days < 16 * 365:
        raise forms.ValidationError("É preciso ter pelo menos 16 anos para criar uma conta.")
    return valor


class CadastroForm(BootstrapMixin, UserCreationForm):
    tipo = forms.ChoiceField(label="Quero me cadastrar como", choices=TIPOS_NO_CADASTRO)
    data_nascimento = forms.DateField(label="Data de nascimento",
                                      widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    cpf = forms.CharField(label="CPF", max_length=14, help_text="Somente números ou com pontuação.")
    cnpj = forms.CharField(label="CNPJ (opcional)", max_length=18, required=False,
                           help_text="Informe se o projeto for de uma organização.")
    cidade = forms.CharField(label="Cidade", max_length=50)
    aceito_termos = forms.BooleanField(
        label=mark_safe('Li e aceito os <a href="/termos/" target="_blank">Termos de Uso</a> e a '
              '<a href="/privacidade/" target="_blank">Política de Privacidade</a>'),
        error_messages={"required": "É preciso aceitar os termos para criar a conta."})

    class Meta(UserCreationForm.Meta):
        model = CustomUser
        fields = ("username", "first_name", "last_name", "email", "cpf", "cnpj",
                  "cidade", "data_nascimento", "tipo")

    def clean_cpf(self):
        cpf = cpf_val.limpar(self.cleaned_data["cpf"])
        if not cpf_val.validate(cpf):
            raise forms.ValidationError("CPF inválido.")
        if CustomUser.objects.filter(cpf=cpf).exists():
            raise forms.ValidationError("Já existe uma conta com esse CPF.")
        return cpf

    def clean_cnpj(self):
        cnpj = cnpj_val.limpar(self.cleaned_data.get("cnpj", ""))
        if not cnpj:
            return None
        if not cnpj_val.validate(cnpj):
            raise forms.ValidationError("CNPJ inválido.")
        if CustomUser.objects.filter(cnpj=cnpj).exists():
            raise forms.ValidationError("Já existe uma conta com esse CNPJ.")
        return cnpj

    def clean_data_nascimento(self):
        return _validar_nascimento(self.cleaned_data["data_nascimento"])

    def save(self, commit=True):
        usuario = super().save(commit=False)
        usuario.aceitou_termos_em = timezone.now()
        if commit:
            usuario.save()
            assign_role(usuario, usuario.tipo)
        return usuario


class PerfilForm(BootstrapMixin, forms.ModelForm):
    data_nascimento = forms.DateField(label="Data de nascimento", required=False,
                                      widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))

    class Meta:
        model = CustomUser
        fields = ("first_name", "last_name", "email", "cidade", "data_nascimento")

    def clean_data_nascimento(self):
        return _validar_nascimento(self.cleaned_data.get("data_nascimento"))


class ProjetoForm(BootstrapMixin, forms.ModelForm):
    chave_pix = forms.CharField(label="Chave Pix", max_length=77, required=False,
                                validators=[validar_chave_pix],
                                help_text="Opcional. Com ela o site gera um QR Code Pix para quem quiser doar.")

    class Meta:
        model = Projeto
        fields = ("nome", "descricao", "area_atuacao", "cidade", "logo", "capa", "meta_doacao",
                  "meta_voluntarios", "chave_pix", "contato_telefone", "contato_email", "redes_sociais")
        widgets = {"descricao": forms.Textarea(attrs={"rows": 5})}

    def clean_logo(self):
        arquivo = self.cleaned_data.get("logo")
        validar_imagem(arquivo)
        return arquivo

    def clean_capa(self):
        arquivo = self.cleaned_data.get("capa")
        validar_imagem(arquivo)
        return arquivo


class FotoProjetoForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = FotoProjeto
        fields = ("imagem", "legenda")

    def clean_imagem(self):
        arquivo = self.cleaned_data.get("imagem")
        validar_imagem(arquivo)
        return arquivo


class DemandaForm(BootstrapMixin, forms.ModelForm):
    prazo = forms.DateField(label="Prazo (opcional)", required=False,
                            widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))

    class Meta:
        model = Demanda
        fields = ("nome", "descricao", "contato", "status", "prazo")
        widgets = {"descricao": forms.Textarea(attrs={"rows": 3})}


class RelatorioForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Relatorio
        fields = ("titulo", "descricao")
        widgets = {"descricao": forms.Textarea(attrs={"rows": 8})}


class DoacaoForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Doacao
        fields = ("valor", "mensagem")


class VoluntariadoForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Voluntariado
        fields = ("mensagem",)
        widgets = {"mensagem": forms.Textarea(attrs={"rows": 3})}


class HoraVoluntariaForm(BootstrapMixin, forms.ModelForm):
    data = forms.DateField(label="Data da atividade", initial=timezone.localdate,
                           widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))

    class Meta:
        model = HoraVoluntaria
        fields = ("horas", "data", "descricao")

    def clean_data(self):
        data = self.cleaned_data["data"]
        if data > timezone.localdate():
            raise forms.ValidationError("A data não pode estar no futuro.")
        return data


class CandidaturaEmbaixadorForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = CandidaturaEmbaixador
        fields = ("mensagem",)
        widgets = {"mensagem": forms.Textarea(attrs={"rows": 4})}


class AvaliacaoForm(BootstrapMixin, forms.ModelForm):
    nota = forms.TypedChoiceField(label="Nota", coerce=int,
                                  choices=[(5, "5 – Excelente"), (4, "4 – Muito bom"), (3, "3 – Bom"),
                                           (2, "2 – Regular"), (1, "1 – Ruim")])

    class Meta:
        model = Avaliacao
        fields = ("nota", "comentario")
        widgets = {"comentario": forms.Textarea(attrs={"rows": 3})}


class LoginForm(BootstrapMixin, AuthenticationForm):
    pass


class SenhaEsqueciForm(BootstrapMixin, PasswordResetForm):
    pass


class NovaSenhaForm(BootstrapMixin, SetPasswordForm):
    pass


class AlterarSenhaForm(BootstrapMixin, PasswordChangeForm):
    pass


class ExcluirContaForm(BootstrapMixin, forms.Form):
    senha = forms.CharField(label="Confirme sua senha", widget=forms.PasswordInput)

    def __init__(self, *args, usuario=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.usuario = usuario

    def clean_senha(self):
        senha = self.cleaned_data["senha"]
        if not self.usuario.check_password(senha):
            raise forms.ValidationError("Senha incorreta.")
        return senha
