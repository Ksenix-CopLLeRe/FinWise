from collections import defaultdict
from decimal import Decimal, InvalidOperation

from .models import Account, MAX_MONEY_VALUE, Transaction


def calculate_goal_progress(current_amount, target_amount):
    try:
        current = Decimal(str(current_amount))
        target = Decimal(str(target_amount))
    except (InvalidOperation, TypeError, ValueError):
        return 0

    if target <= 0:
        return 0

    percent = int((current * 100) / target)
    return max(0, min(percent, 100))


def get_transaction_effect(transaction_type, amount):
    try:
        normalized_amount = Decimal(str(amount))
    except (InvalidOperation, TypeError, ValueError):
        return Decimal('0.00')

    if transaction_type == 'income':
        return normalized_amount
    if transaction_type == 'expense':
        return -normalized_amount
    return Decimal('0.00')


def build_transaction_balance_deltas(old_transaction=None, new_account=None, new_type=None, new_amount=None):
    deltas = defaultdict(lambda: Decimal('0.00'))

    if old_transaction is not None:
        deltas[old_transaction.account_id] -= get_transaction_effect(
            old_transaction.type,
            old_transaction.amount,
        )

    if new_account is not None and new_type is not None and new_amount is not None:
        deltas[new_account.pk] += get_transaction_effect(new_type, new_amount)

    return {account_id: delta for account_id, delta in deltas.items() if delta}


def validate_account_balance_changes(accounts_by_id, deltas):
    for account_id, delta in deltas.items():
        account = accounts_by_id[account_id]
        new_balance = account.balance + delta
        if new_balance < 0:
            raise ValueError(f'На счёте "{account.name}" недостаточно средств для этой операции.')
        if new_balance > MAX_MONEY_VALUE:
            raise ValueError(f'Баланс счёта "{account.name}" превысит допустимый предел.')


def apply_account_balance_changes(accounts_by_id, deltas):
    for account_id, delta in deltas.items():
        account = accounts_by_id[account_id]
        account.balance += delta
        account.save(update_fields=['balance'])


def save_transaction_with_balance_sync(transaction_instance):
    old_transaction = None
    if transaction_instance.pk:
        old_transaction = Transaction.objects.select_related('account').get(pk=transaction_instance.pk)

    deltas = build_transaction_balance_deltas(
        old_transaction=old_transaction,
        new_account=transaction_instance.account,
        new_type=transaction_instance.type,
        new_amount=transaction_instance.amount,
    )
    accounts_by_id = {account.pk: account for account in Account.objects.filter(pk__in=deltas.keys())}
    validate_account_balance_changes(accounts_by_id, deltas)

    transaction_instance.save()
    apply_account_balance_changes(accounts_by_id, deltas)
    return transaction_instance


def delete_transaction_with_balance_sync(transaction_instance):
    deltas = build_transaction_balance_deltas(old_transaction=transaction_instance)
    accounts_by_id = {account.pk: account for account in Account.objects.filter(pk__in=deltas.keys())}
    validate_account_balance_changes(accounts_by_id, deltas)

    transaction_instance.delete()
    apply_account_balance_changes(accounts_by_id, deltas)
