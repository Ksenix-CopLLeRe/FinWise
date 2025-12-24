from django import forms
from django.contrib.auth.forms import PasswordChangeForm
from .models import Account, Transaction, FinancialGoal, Category
from django.contrib.auth.models import User
from datetime import date

class AccountForm(forms.ModelForm):
    class Meta:
        model = Account
        fields = ['name', 'type', 'balance', 'is_active']
        labels = {
            'name' : 'Имя',
            'type' : 'Тип',
            'balance' : 'Баланс',
            'is_active' : 'Активен',
        }


class TransactionForm(forms.ModelForm):
    date = forms.DateField(
        label='Дата',
        required=False,
        widget=forms.DateInput(
            attrs={'type': 'date'}
        ),
    )
    
    class Meta:
        model = Transaction
        fields = ['amount', 'type', 'category', 'account', 'description', 'date']
        labels = {
            'amount': 'Сумма',
            'type': 'Тип',
            'category': 'Категория',
            'account': 'Счет',
            'date': 'Дата',
            'description': 'Описание',
        }
        help_texts = {
            'amount': 'Максимальная сумма — до 9 999 999 999.99 ₽',
        }

    def clean_date(self):
        date = self.cleaned_data.get('date')
        if date and date > date.today():
            raise forms.ValidationError("Дата не может быть в будущем.")
        return date

class FinancialGoalForm(forms.ModelForm):
    deadline = forms.DateField(
        label='Дедлайн',
        required=False,
        widget=forms.DateInput(
            attrs={'type': 'date'}
        ),
        input_formats=['%Y-%m-%d'],
    )

    class Meta:
        model = FinancialGoal
        fields = ['name', 'target_amount', 'current_amount', 'deadline']
        labels = {
            'name' : 'Название',
            'target_amount' : 'Сумма',
            'current_amount' : 'Накопленная сумма',
            'deadline' : 'Дедлайн',
        }
        help_texts = {
            'target_amount': 'Максимальная сумма — до 9 999 999 999.99 ₽',
        }

    def clean_deadline(self):
        deadline = self.cleaned_data.get('deadline')
        if deadline and deadline < date.today():
            raise forms.ValidationError("Дата дедлайна не может быть в прошлом.")
        return deadline

class TransferForm(forms.Form):
    from_account = forms.ModelChoiceField(queryset=Account.objects.none())
    to_account = forms.ModelChoiceField(queryset=Account.objects.none())
    amount = forms.DecimalField(max_digits=12, decimal_places=2)

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        qs = Account.objects.filter(user=user, is_active=True)
        self.fields['from_account'].queryset = qs
        self.fields['to_account'].queryset = qs

class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email')
        labels = {
            'username' : 'Никнейм',
            'first_name' : 'Имя',
            'last_name' : 'Фамилия',
            'email' : 'Email',
        }

class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        
        fields = ['name', 'color', 'is_active']
        labels = {
            'name' : 'Название',
            'color' : 'Цвет',
            'is_active' : 'Активна',
        }
        widgets = {
            "color": forms.TextInput(attrs={"type": "color", "class": "color-input"}),
        }

class CustomPasswordChangeForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["old_password"].label = "Текущий пароль"
        self.fields["new_password1"].label = "Новый пароль"
        self.fields["new_password2"].label = "Подтверждение пароля"