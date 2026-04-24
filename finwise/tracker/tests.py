from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.test import TestCase

from .forms import FinancialGoalForm
from .models import Account, Category, FinancialGoal, Transaction
from .services import calculate_goal_progress, save_transaction_with_balance_sync


class FinancialGoalSafetyTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='tester', password='secret123')

    def test_goal_form_rejects_too_large_amounts(self):
        form = FinancialGoalForm(
            data={
                'name': 'Яхта',
                'target_amount': '450042000',
                'current_amount': '2.313023023023023e+28',
                'deadline': '',
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn('current_amount', form.errors)

    def test_model_save_rejects_out_of_range_amounts(self):
        goal = FinancialGoal(
            name='Яхта',
            target_amount=Decimal('450042000.00'),
            current_amount=Decimal('23130230230230230000000000000'),
            user=self.user,
        )
        with self.assertRaises(ValidationError):
            goal.save()

    def test_goal_progress_is_capped_at_hundred_percent(self):
        percent = calculate_goal_progress('1500.00', '1000.00')
        self.assertEqual(percent, 100)


class TransactionCrudTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='crud', password='secret123')
        self.client.force_login(self.user)
        self.account = Account.objects.create(
            name='Основной',
            user=self.user,
            balance=Decimal('1000.00'),
            type='card',
        )
        self.second_account = Account.objects.create(
            name='Наличные',
            user=self.user,
            balance=Decimal('300.00'),
            type='cash',
        )
        self.category = Category.objects.create(
            name='Еда',
            user=self.user,
            color='#ffffff',
        )

    def test_create_transaction_updates_account_balance(self):
        response = self.client.post(reverse('transaction_add'), data={
            'amount': '250.00',
            'type': 'expense',
            'category': str(self.category.pk),
            'account': str(self.account.pk),
            'description': 'Продукты',
            'date': '2026-04-24',
        })

        self.assertRedirects(response, reverse('transaction_list'))
        self.account.refresh_from_db()
        transaction = Transaction.objects.get(description='Продукты')
        self.assertEqual(transaction.user, self.user)
        self.assertEqual(self.account.balance, Decimal('750.00'))

    def test_update_transaction_rebalances_old_and_new_accounts(self):
        transaction = save_transaction_with_balance_sync(Transaction(
            user=self.user,
            account=self.account,
            category=self.category,
            amount=Decimal('100.00'),
            type='expense',
            description='Обед',
            date='2026-04-24',
        ))
        self.account.refresh_from_db()
        self.assertEqual(self.account.balance, Decimal('900.00'))

        response = self.client.post(reverse('transaction_edit', args=[transaction.pk]), data={
            'amount': '400.00',
            'type': 'income',
            'category': '',
            'account': str(self.second_account.pk),
            'description': 'Возврат',
            'date': '2026-04-24',
        })

        self.assertRedirects(response, reverse('transaction_list'))
        transaction.refresh_from_db()
        self.account.refresh_from_db()
        self.second_account.refresh_from_db()
        self.assertEqual(transaction.account, self.second_account)
        self.assertEqual(transaction.type, 'income')
        self.assertEqual(self.account.balance, Decimal('1000.00'))
        self.assertEqual(self.second_account.balance, Decimal('700.00'))

    def test_delete_transaction_restores_account_balance(self):
        transaction = save_transaction_with_balance_sync(Transaction(
            user=self.user,
            account=self.account,
            category=self.category,
            amount=Decimal('125.00'),
            type='expense',
            description='Такси',
            date='2026-04-24',
        ))
        self.account.refresh_from_db()
        self.assertEqual(self.account.balance, Decimal('875.00'))

        response = self.client.post(reverse('transaction_delete', args=[transaction.pk]))

        self.assertRedirects(response, reverse('transaction_list'))
        self.account.refresh_from_db()
        self.assertFalse(Transaction.objects.filter(pk=transaction.pk).exists())
        self.assertEqual(self.account.balance, Decimal('1000.00'))

    def test_transaction_list_filters_and_totals_match_selection(self):
        save_transaction_with_balance_sync(Transaction(
            user=self.user,
            account=self.account,
            category=self.category,
            amount=Decimal('50.00'),
            type='expense',
            description='Кофе',
            date='2026-04-24',
        ))
        save_transaction_with_balance_sync(Transaction(
            user=self.user,
            account=self.account,
            category=None,
            amount=Decimal('300.00'),
            type='income',
            description='Аванс',
            date='2026-04-23',
        ))

        response = self.client.get(reverse('transaction_list'), data={
            'q': 'Коф',
            'type': 'expense',
            'account': str(self.account.pk),
            'category': str(self.category.pk),
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['transactions'])[0].description, 'Кофе')
        self.assertEqual(response.context['total_income'], Decimal('0.00'))
        self.assertEqual(response.context['total_expense'], Decimal('50.00'))
        self.assertEqual(response.context['balance'], Decimal('-50.00'))
