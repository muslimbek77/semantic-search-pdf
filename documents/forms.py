from django import forms
from .models import Document

class DocumentUploadForm(forms.ModelForm):
    class Meta:
        model = Document
        fields = ["file"]

    def clean_file(self):
        upload = self.cleaned_data["file"]
        if upload.content_type not in {"application/pdf", "application/x-pdf"}:
            raise forms.ValidationError("Fayl MIME turi application/pdf bo'lishi kerak.")
        for validator in self.fields["file"].validators:
            validator(upload)
        return upload
