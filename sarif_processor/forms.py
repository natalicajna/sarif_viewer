from django import forms
from .models import SarifFile, Product

class SarifUploadForm(forms.ModelForm):
    class Meta:
        model = SarifFile
        fields = ['file']

class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ['name', 'description']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
        }