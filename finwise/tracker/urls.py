from django.urls import path
from . import views
from .views import CustomPasswordChangeView, CategoryUpdateView, CategoryDeleteView

urlpatterns = [
    # лендинг
    path('', views.LandingView.as_view(), name='landing'),

    # дашборд
    path('dashboard/', views.DashboardView.as_view(), name='dashboard'),

    # аутентификация
    path('register/', views.RegisterView.as_view(), name='register'),
    path('login/', views.LoginView.as_view(), name='login'),

    # категории
    path('categories/', views.CategoryListView.as_view(), name='category_list'),
    path('categories/add/', views.CategoryCreateView.as_view(), name='category_add'),
    path("categories/<int:pk>/edit/", CategoryUpdateView.as_view(), name="category_edit"),
    path("categories/<int:pk>/delete/", CategoryDeleteView.as_view(), name="category_delete"),

    # настройки профиля
    path('settings/', views.SettingsView.as_view(), name='settings'),
    path('password_change/', CustomPasswordChangeView.as_view(), name='password_change_modal'),

    # транзакции
    path('transactions/', views.TransactionListView.as_view(), name='transaction_list'),
    path('transactions/add/', views.TransactionCreateView.as_view(), name='transaction_add'),
    path('transactions/<int:pk>/edit/', views.TransactionUpdateView.as_view(), name='transaction_edit'),
    path('transactions/<int:pk>/delete/', views.TransactionDeleteView.as_view(), name='transaction_delete'),

    # счета
    path('accounts/', views.AccountListView.as_view(), name='account_list'),
    path('accounts/add/', views.AccountCreateView.as_view(), name='account_add'),
    path('accounts/<int:pk>/edit/', views.AccountUpdateView.as_view(), name='account_edit'),
    path('accounts/<int:pk>/delete/', views.AccountDeleteView.as_view(), name='account_delete'),
    path('accounts/transfer/', views.TransferBetweenAccountsView.as_view(), name='account_transfer'),
    path('accounts/<int:pk>/toggle/', views.AccountToggleView.as_view(), name='account_toggle'),


    # цели
    path('goals/', views.GoalListView.as_view(), name='goal_list'),
    path('goals/add/', views.GoalCreateView.as_view(), name='goal_add'),
    path('goals/<int:pk>/edit/', views.GoalUpdateView.as_view(), name='goal_edit'),
    path("goals/<int:pk>/topup/", views.GoalTopUpView.as_view(), name="goal_topup"),
    path('goals/<int:pk>/delete/', views.GoalDeleteView.as_view(), name='goal_delete'),
    path("goals/<int:pk>/done/", views.GoalMarkDoneView.as_view(), name="goal_mark_done"),
]
