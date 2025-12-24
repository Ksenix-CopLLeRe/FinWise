from django.contrib import admin
from .models import Category, Account, Transaction, FinancialGoal

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'user', 'color', 'is_active')
    list_filter = ('is_active', 'user')
    search_fields = ('name', 'user__username')

@admin.register(Account)
class AccountAdmin(admin.ModelAdmin):
    list_display = ('name', 'user', 'balance', 'type', 'is_active', 'created_at')
    list_filter = ('type', 'is_active', 'user')
    search_fields = ('name', 'user__username')

@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ('amount', 'type', 'category', 'user', 'account', 'date')
    list_filter = ('type', 'category', 'user', 'account')
    search_fields = ('description', 'category__name', 'user__username', 'account__name')

@admin.register(FinancialGoal)
class FinancialGoalAdmin(admin.ModelAdmin):
    list_display = ('name', 'user', 'target_amount', 'current_amount', 'deadline', 'created_at')
    list_filter = ('user',)
    search_fields = ('name', 'user__username')
