from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from django.db import migrations


MAX_MONEY_VALUE = Decimal('9999999999.99')
MONEY_QUANTIZER = Decimal('0.01')


def normalize_db_amount(value, allow_zero=True):
    minimum = Decimal('0.00') if allow_zero else Decimal('0.01')

    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return minimum

    if amount.is_nan() or amount.is_infinite():
        return minimum

    try:
        amount = amount.quantize(MONEY_QUANTIZER, rounding=ROUND_HALF_UP)
    except InvalidOperation:
        return MAX_MONEY_VALUE

    if amount < minimum:
        return minimum

    if amount > MAX_MONEY_VALUE:
        return MAX_MONEY_VALUE

    return amount


def forwards(apps, schema_editor):
    connection = schema_editor.connection
    tables = [
        ('tracker_account', 'balance', True),
        ('tracker_transaction', 'amount', False),
        ('tracker_financialgoal', 'target_amount', False),
        ('tracker_financialgoal', 'current_amount', True),
    ]

    with connection.cursor() as cursor:
        for table_name, field_name, allow_zero in tables:
            cursor.execute(f'SELECT id, {field_name} FROM {table_name}')
            rows = cursor.fetchall()
            for row_id, raw_value in rows:
                normalized = normalize_db_amount(raw_value, allow_zero=allow_zero)
                cursor.execute(
                    f'UPDATE {table_name} SET {field_name} = %s WHERE id = %s',
                    [str(normalized), row_id],
                )


class Migration(migrations.Migration):

    dependencies = [
        ('tracker', '0003_remove_category_icon'),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
