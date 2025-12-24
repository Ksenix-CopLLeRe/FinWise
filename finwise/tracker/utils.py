from .models import Category

DEFAULT_EXPENSE_CATEGORIES = [
        {"name": "Еда", "color": "#7C9D46"},
        {"name": "Транспорт", "color": "#E68A2E"},
        {"name": "Жильё и коммуналка", "color": "#F2C94C"},
        {"name": "Развлечения", "color": "#BB6BD9"},
        {"name": "Здоровье", "color": "#EB5757"},
        {"name": "Одежда", "color": "#2D9CDB"},
    ]

def ensure_default_categories(user):
    """Создаёт базовые категории, если у пользователя их ещё нет."""
    if Category.objects.filter(user=user).exists():
        return
    for item in DEFAULT_EXPENSE_CATEGORIES:
        Category.objects.create(
            user=user,
            name=item["name"],
            color=item["color"],
            is_active=True,
        )
