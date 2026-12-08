from datetime import date

from django import forms
from django.contrib.auth.forms import UserCreationForm
from rolepermissions.roles import assign_role

from .models import CustomUser, Demanda, Doacao, Projeto, Relatorio, TipoDoUsuario, Voluntariado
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
            else:
                w.attrs["class"] = "form-control"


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
        usuario = super().save(commit=commit)
        if commit:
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
    class Meta:
        model = Projeto
        fields = ("nome", "descricao", "area_atuacao", "cidade", "contato_telefone",
                  "contato_email", "redes_sociais")
        widgets = {"descricao": forms.Textarea(attrs={"rows": 5})}


class DemandaForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Demanda
        fields = ("nome", "descricao", "contato", "ativa")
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
