import re
from django import forms
from django.core.exceptions import ValidationError


class CustomerForm(forms.Form):
    name = forms.CharField(max_length=150)
    phone = forms.CharField(max_length=20, label='Phone number')
    email = forms.EmailField(required=False)

    def clean_phone(self):
        value = re.sub(r'[\s()+-]', '', self.cleaned_data['phone'])
        if not value.isdigit() or not 10 <= len(value) <= 15:
            raise ValidationError('Enter a phone number containing 10–15 digits.')
        return value
