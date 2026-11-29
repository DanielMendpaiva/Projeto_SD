from django import forms
from .models import Avaliacao


class ReservaForm(forms.Form):
    quantidade_vagas = forms.IntegerField(
        label='Quantidade de vagas',
        min_value=1,
        initial=1,
        widget=forms.NumberInput(attrs={'class': 'form-control'})
    )

    def __init__(self, *args, viagem=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.viagem = viagem

    def clean_quantidade_vagas(self):
        quantidade = self.cleaned_data['quantidade_vagas']
        if self.viagem and quantidade > self.viagem.vagas_disponiveis:
            raise forms.ValidationError(
                f'Só existem {self.viagem.vagas_disponiveis} vagas disponíveis nesta viagem.'
            )
        return quantidade


NOTAS_CHOICES = [
    (1, '1 - Muito ruim'),
    (2, '2 - Ruim'),
    (3, '3 - Regular'),
    (4, '4 - Bom'),
    (5, '5 - Excelente'),
]


class AvaliacaoForm(forms.ModelForm):
    class Meta:
        model = Avaliacao
        fields = ['nota', 'comentario']
        widgets = {
            'nota': forms.Select(
                choices=NOTAS_CHOICES,
                attrs={'class': 'form-select'}
            ),
            'comentario': forms.Textarea(
                attrs={'rows': 3, 'class': 'form-control'}
            ),
        }
