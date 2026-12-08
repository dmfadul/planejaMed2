# forms.py
from django import forms
from shifts.models import Month
from .models import UploadedDocument


class UploadedDocumentForm(forms.ModelForm):
    month = forms.ModelChoiceField(
        queryset=Month.objects.all(),
        label="Competência",
        error_messages={"required": "Selecione o mês de competência."},
    )

    class Meta:
        model = UploadedDocument
        fields = ["month", "file"]

    def clean_file(self):
        f = self.cleaned_data["file"]
        allowed_extensions = [".xlsx"]
        name = f.name.lower()

        if not any(name.endswith(ext) for ext in allowed_extensions):
            raise forms.ValidationError("Apenas arquivos .xlsx são permitidos.")

        return f