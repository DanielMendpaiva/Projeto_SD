import re
from datetime import date
from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Perfil


def validar_apenas_letras(valor):
    # Remove espaços extras e aceita apenas letras (com acentos) e espaços
    texto = ' '.join(valor.split())
    if not re.match(r'^[A-Za-zÀ-ÖØ-öø-ÿ\s]+$', texto):
        raise forms.ValidationError(
            'Use apenas letras e espaços (sem números ou caracteres especiais).'
        )
    return texto


def cpf_valido(digitos):
    # Verifica tamanho e bloqueia CPFs com todos os números iguais (ex: 11111111111)
    if len(digitos) != 11 or len(set(digitos)) == 1:
        return False

    # Calcula o 1º e o 2º dígito verificador pelo algoritmo oficial do CPF
    for pos in (9, 10):
        soma = sum(int(digitos[i]) * (pos + 1 - i) for i in range(pos))
        digito = (soma * 10) % 11
        if digito == 10:
            digito = 0
        if digito != int(digitos[pos]):
            return False
    return True


def limpar_cpf(valor, perfil_atual=None):
    """Valida o CPF, checa duplicidade e devolve no formato 000.000.000-00."""
    # Remove tudo que não for número e valida os dígitos verificadores
    digitos = re.sub(r'\D', '', valor)
    if not cpf_valido(digitos):
        raise forms.ValidationError('Informe um CPF válido.')
    cpf_formatado = f'{digitos[:3]}.{digitos[3:6]}.{digitos[6:9]}-{digitos[9:]}'
    duplicados = Perfil.objects.filter(cpf=cpf_formatado)
    if perfil_atual is not None:
        duplicados = duplicados.exclude(pk=perfil_atual.pk)
    if duplicados.exists():
        raise forms.ValidationError('Este CPF já está cadastrado.')
    return cpf_formatado


def validar_data_nascimento(data_nasc):
    if data_nasc >= date.today():
        raise forms.ValidationError('A data de nascimento deve ser anterior à data de hoje.')
    return data_nasc


class CadastroPassageiroForm(UserCreationForm):
    username = forms.CharField(
        label='Nome de usuário',
        max_length=150,
        help_text='Obrigatório. Apenas letras e espaços (sem números ou caracteres especiais).'
    )
    first_name = forms.CharField(label='Nome', max_length=150)
    last_name = forms.CharField(label='Sobrenome', max_length=150)
    email = forms.EmailField(label='E-mail')
    telefone = forms.CharField(label='Telefone', max_length=20)
    cpf = forms.CharField(
        label='CPF',
        max_length=14,
        help_text='Informe os 11 dígitos do CPF (ex: 123.456.789-00).'
    )
    data_nascimento = forms.DateField(
        label='Data de nascimento',
        widget=forms.DateInput(attrs={'type': 'date'}),
    )

    field_order = [
        'username', 'first_name', 'last_name', 'email',
        'telefone', 'cpf', 'data_nascimento', 'password1', 'password2'
    ]

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'first_name', 'last_name', 'email')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Remove o validador padrão do Django para aceitar espaços e bloquear símbolos/números no clean_username
        self.fields['username'].validators = []
        self.fields['password1'].help_text = 'Escolha uma senha para acessar sua conta.'
        self.fields['password2'].help_text = 'Digite a mesma senha novamente para confirmar.'

        # Garante que todos os campos são obrigatórios, aplica form-control e desativa autocomplete
        for nome_campo, campo in self.fields.items():
            campo.required = True
            campo.error_messages['required'] = 'Este campo é obrigatório.'
            campo.widget.attrs.update({
                'class': 'form-control',
                'autocomplete': 'off',
                'spellcheck': 'false',
                'required': 'required',
            })

    def clean_username(self):
        username = validar_apenas_letras(self.cleaned_data['username'])
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError('Este nome de usuário já está em uso.')
        return username

    def _get_validation_exclusions(self):
        # Evita o validador padrão do modelo User que bloqueia espaços no username
        exclude = super()._get_validation_exclusions()
        exclude.add('username')
        return exclude

    def clean_first_name(self):
        return validar_apenas_letras(self.cleaned_data['first_name'])

    def clean_last_name(self):
        return validar_apenas_letras(self.cleaned_data['last_name'])

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('Este e-mail já está cadastrado.')
        return email

    def clean_telefone(self):
        telefone = self.cleaned_data['telefone'].strip()
        if not telefone:
            raise forms.ValidationError('Este campo é obrigatório.')
        return telefone

    def clean_cpf(self):
        return limpar_cpf(self.cleaned_data['cpf'])

    def clean_data_nascimento(self):
        return validar_data_nascimento(self.cleaned_data['data_nascimento'])

    def save(self, commit=True):
        usuario = super().save(commit=False)
        usuario.first_name = self.cleaned_data['first_name']
        usuario.last_name = self.cleaned_data['last_name']
        usuario.email = self.cleaned_data['email']
        if commit:
            usuario.save()
            Perfil.objects.create(
                usuario=usuario,
                tipo='passageiro',
                telefone=self.cleaned_data['telefone'],
                cpf=self.cleaned_data['cpf'],
                data_nascimento=self.cleaned_data['data_nascimento'],
            )
        return usuario


class CompletarCadastroForm(forms.ModelForm):
    """Dados obrigatórios que o Google não fornece (usado após o login social)."""
    first_name = forms.CharField(label='Nome', max_length=150)
    last_name = forms.CharField(label='Sobrenome', max_length=150)
    cpf = forms.CharField(
        label='CPF',
        max_length=14,
        help_text='Informe os 11 dígitos do CPF (ex: 123.456.789-00).'
    )
    data_nascimento = forms.DateField(
        label='Data de nascimento',
        widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
    )

    field_order = ['first_name', 'last_name', 'telefone', 'cpf', 'data_nascimento']

    class Meta:
        model = Perfil
        fields = ('telefone', 'cpf', 'data_nascimento')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        usuario = self.instance.usuario
        self.fields['first_name'].initial = usuario.first_name
        self.fields['last_name'].initial = usuario.last_name
        for campo in self.fields.values():
            campo.required = True
            campo.error_messages['required'] = 'Este campo é obrigatório.'
            campo.widget.attrs.update({'class': 'form-control', 'autocomplete': 'off'})

    def clean_first_name(self):
        return validar_apenas_letras(self.cleaned_data['first_name'])

    def clean_last_name(self):
        return validar_apenas_letras(self.cleaned_data['last_name'])

    def clean_telefone(self):
        telefone = self.cleaned_data['telefone'].strip()
        if not telefone:
            raise forms.ValidationError('Este campo é obrigatório.')
        return telefone

    def clean_cpf(self):
        return limpar_cpf(self.cleaned_data['cpf'], perfil_atual=self.instance)

    def clean_data_nascimento(self):
        return validar_data_nascimento(self.cleaned_data['data_nascimento'])

    def save(self, commit=True):
        perfil = super().save(commit=False)
        usuario = perfil.usuario
        usuario.first_name = self.cleaned_data['first_name']
        usuario.last_name = self.cleaned_data['last_name']
        if commit:
            usuario.save(update_fields=['first_name', 'last_name'])
            perfil.save()
        return perfil
