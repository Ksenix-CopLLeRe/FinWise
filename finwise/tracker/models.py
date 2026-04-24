from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

MAX_MONEY_VALUE = Decimal('9999999999.99')
MONEY_QUANTIZER = Decimal('0.01')


def normalize_money(value, field_label='Значение'):
    if value in (None, ''):
        return value

    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValidationError({field_label: 'Укажите корректную сумму.'}) from exc

    if amount.is_nan() or amount.is_infinite():
        raise ValidationError({field_label: 'Укажите корректную сумму.'})

    try:
        amount = amount.quantize(MONEY_QUANTIZER, rounding=ROUND_HALF_UP)
    except InvalidOperation as exc:
        raise ValidationError({field_label: 'Сумма выходит за допустимый диапазон.'}) from exc

    if amount < 0:
        raise ValidationError({field_label: 'Сумма не может быть отрицательной.'})

    if amount > MAX_MONEY_VALUE:
        raise ValidationError({
            field_label: f'Сумма не может быть больше {MAX_MONEY_VALUE} ₽.'
        })

    return amount

class Category(models.Model):
    name = models.CharField(max_length=100)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='categories')
    color = models.CharField(max_length=7, default='#000000')
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name

class Account(models.Model):
    ACCOUNT_TYPES = [
        ('cash', 'Кэш'),
        ('card', 'Карта'),
        ('other', 'Другое'),
    ]

    name = models.CharField(max_length=100)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='accounts')
    balance = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(Decimal('0.00')), MaxValueValidator(MAX_MONEY_VALUE)],
    )
    type = models.CharField(max_length=10, choices=ACCOUNT_TYPES, default='card')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        self.balance = normalize_money(self.balance, 'balance')

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

class Transaction(models.Model):
    TRANSACTION_TYPES = [
        ('income', 'Доход'),
        ('expense', 'Расход'),
    ]

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01')), MaxValueValidator(MAX_MONEY_VALUE)],
    )
    type = models.CharField(max_length=7, choices=TRANSACTION_TYPES)
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='transactions',
    )
    description = models.TextField(blank=True)
    date = models.DateField()
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='transactions')
    account = models.ForeignKey(Account, on_delete=models.CASCADE, related_name='transactions')

    def __str__(self):
        return f"{self.type} - {self.amount}"

    def clean(self):
        super().clean()
        self.amount = normalize_money(self.amount, 'amount')

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

class FinancialGoal(models.Model):
    name = models.CharField(max_length=100)
    target_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01')), MaxValueValidator(MAX_MONEY_VALUE)],
    )
    current_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(Decimal('0.00')), MaxValueValidator(MAX_MONEY_VALUE)],
    )
    deadline = models.DateField(null=True, blank=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='financial_goals')
    created_at = models.DateTimeField(auto_now_add=True)
    is_done = models.BooleanField(default=False)

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        self.target_amount = normalize_money(self.target_amount, 'target_amount')
        self.current_amount = normalize_money(self.current_amount, 'current_amount')

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


