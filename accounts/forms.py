from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.forms import AuthenticationForm
from django.db import transaction

from orders.models import phone_validator

from .models import CustomerProfile, normalize_phone

User = get_user_model()

PHONE_ATTRS = {'autocomplete': 'tel', 'inputmode': 'tel', 'placeholder': '+996 ...'}


class SignUpForm(forms.Form):
    name = forms.CharField(
        label='Имя', max_length=150,
        widget=forms.TextInput(attrs={'autocomplete': 'name'}),
    )
    phone = forms.CharField(
        label='Телефон', max_length=32, validators=[phone_validator],
        widget=forms.TextInput(attrs=PHONE_ATTRS),
    )
    company = forms.CharField(
        label='Компания или магазин', max_length=150, required=False,
        widget=forms.TextInput(attrs={'placeholder': 'Если покупаете для бизнеса'}),
    )
    password1 = forms.CharField(
        label='Пароль', strip=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
    )
    password2 = forms.CharField(
        label='Пароль ещё раз', strip=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
    )

    def clean_phone(self):
        phone = normalize_phone(self.cleaned_data['phone'])
        if CustomerProfile.objects.filter(phone=phone).exists():
            raise forms.ValidationError('Этот номер уже зарегистрирован. Войдите в кабинет.')
        return phone

    def clean(self):
        cleaned = super().clean()
        password1, password2 = cleaned.get('password1'), cleaned.get('password2')
        if password1 and password2 and password1 != password2:
            self.add_error('password2', 'Пароли не совпадают')
        elif password1:
            user = User(username=cleaned.get('phone', ''), first_name=cleaned.get('name', ''))
            try:
                password_validation.validate_password(password1, user)
            except forms.ValidationError as error:
                self.add_error('password1', error)
        return cleaned

    @transaction.atomic
    def save(self):
        data = self.cleaned_data
        # The phone is the login, so it doubles as the username.
        user = User.objects.create_user(
            username=data['phone'], password=data['password1'], first_name=data['name'],
        )
        CustomerProfile.objects.create(user=user, phone=data['phone'], company=data['company'])
        return user


class PhoneLoginForm(AuthenticationForm):
    """Django's login form, but customers sign in with a phone number in any format."""

    username = forms.CharField(
        label='Телефон', max_length=32, widget=forms.TextInput(attrs=PHONE_ATTRS),
    )

    error_messages = {
        **AuthenticationForm.error_messages,
        'invalid_login': 'Неверный телефон или пароль.',
    }

    def clean_username(self):
        return normalize_phone(self.cleaned_data['username'])
