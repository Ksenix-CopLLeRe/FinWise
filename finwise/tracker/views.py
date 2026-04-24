from django.views.generic import (
    TemplateView, ListView, CreateView, UpdateView, DeleteView, FormView, View
)
from django.contrib.auth.views import PasswordChangeView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth import authenticate, login
from django.contrib import messages
from django.shortcuts import redirect, get_object_or_404
from django.urls import reverse_lazy, reverse
from django.utils import timezone
from django.db import models
from django.db import transaction
from decimal import Decimal

from .models import Transaction, Category, Account, FinancialGoal
from .models import MAX_MONEY_VALUE, normalize_money
from .services import (
    calculate_goal_progress,
    delete_transaction_with_balance_sync,
    save_transaction_with_balance_sync,
)
from .utils import ensure_default_categories
from .forms import (
    AccountForm, TransactionForm, FinancialGoalForm,
    TransferForm, ProfileForm, CategoryForm
)
from django.contrib.auth.models import User
from .forms import CustomPasswordChangeForm


def build_transaction_form(user, **kwargs):
    form = TransactionForm(**kwargs)
    form.fields['category'].queryset = Category.objects.filter(
        user=user,
        is_active=True,
    )
    form.fields['account'].queryset = Account.objects.filter(
        user=user,
        is_active=True,
    )
    return form


class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = 'tracker/dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        ensure_default_categories(user)

        accounts = Account.objects.filter(user=user, is_active=True)
        transactions = Transaction.objects.filter(user=user).order_by('-date')[:5]
        goals = FinancialGoal.objects.filter(user=user, is_done=False)

        total_balance = sum(a.balance for a in accounts)
        income_sum = sum(t.amount for t in transactions if t.type == 'income')
        expense_sum = sum(t.amount for t in transactions if t.type == 'expense')
        diff_sum = income_sum - expense_sum

        raw = (
            Transaction.objects
            .filter(user=user, type='expense', category__isnull=False)
            .values('category__name', 'category__color')
            .annotate(total=models.Sum('amount'))
            .order_by('-total')[:4]
        )
        total_exp = sum(row['total'] for row in raw) or 1
        top_categories = [
            {
                'name': row['category__name'],
                'color': row['category__color'],
                'total': row['total'],
                'percent': int(row['total'] * 100 / total_exp),
            }
            for row in raw
        ]

        goals_with_percent = []
        for g in goals:
            percent = calculate_goal_progress(g.current_amount, g.target_amount)
            goals_with_percent.append((g, percent))

        context.update({
            'accounts': accounts,
            'transactions': transactions,
            'goals_with_percent': goals_with_percent,
            'total_balance': total_balance,
            'income_sum': income_sum,
            'expense_sum': expense_sum,
            'diff_sum': diff_sum,
            'top_categories': top_categories,
            'transaction_form': build_transaction_form(user),
            'account_form': AccountForm(),
            'goal_form': FinancialGoalForm(),
        })
        return context


# === Транзакции ===
class TransactionListView(LoginRequiredMixin, ListView):
    model = Transaction
    template_name = 'tracker/transactions_list.html'
    context_object_name = 'transactions'

    def get_queryset(self):
        self.q = self.request.GET.get('q', '').strip()
        self.t_type = self.request.GET.get('type', '').strip()
        self.account_id = self.request.GET.get('account', '').strip()
        self.category_id = self.request.GET.get('category', '').strip()
        self.period = self.request.GET.get('period', '').strip()

        qs = (
            Transaction.objects
            .filter(user=self.request.user)
            .select_related('category', 'account')
            .order_by('-date')
        )
        if self.q:
            qs = qs.filter(description__icontains=self.q)
        if self.t_type in ['income', 'expense']:
            qs = qs.filter(type=self.t_type)
        if self.account_id:
            qs = qs.filter(account_id=self.account_id)
        if self.category_id:
            qs = qs.filter(category_id=self.category_id)

        self.filtered_queryset = qs
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        accounts = Account.objects.filter(user=self.request.user, is_active=True)
        categories = Category.objects.filter(user=self.request.user, is_active=True).order_by('name')
        filtered = getattr(self, 'filtered_queryset', self.object_list)

        totals = filtered.aggregate(
            total_income=models.Sum('amount', filter=models.Q(type='income')),
            total_expense=models.Sum('amount', filter=models.Q(type='expense')),
        )
        total_income = totals['total_income'] or Decimal('0.00')
        total_expense = totals['total_expense'] or Decimal('0.00')

        context['accounts'] = accounts
        context['categories'] = categories
        context['transaction_form'] = build_transaction_form(self.request.user)
        context['q'] = self.q
        context['type'] = self.t_type
        context['account'] = self.account_id
        context['category'] = self.category_id
        context['period'] = self.period
        context['total_income'] = total_income
        context['total_expense'] = total_expense
        context['balance'] = total_income - total_expense
        return context


class TransactionCreateView(LoginRequiredMixin, CreateView):
    model = Transaction
    form_class = TransactionForm
    template_name = 'tracker/transaction_form.html'
    success_url = reverse_lazy('transaction_list')

    def get_form(self, form_class=None):
        return build_transaction_form(self.request.user, **super().get_form_kwargs())

    def form_valid(self, form):
        form.instance.user = self.request.user
        with transaction.atomic():
            self.object = save_transaction_with_balance_sync(form.save(commit=False))
        return redirect(self.get_success_url())


class TransactionUpdateView(LoginRequiredMixin, UpdateView):
    model = Transaction
    form_class = TransactionForm
    template_name = 'tracker/transaction_form.html'
    success_url = reverse_lazy('transaction_list')

    def get_queryset(self):
        return Transaction.objects.filter(user=self.request.user)

    def get_form(self, form_class=None):
        return build_transaction_form(self.request.user, **super().get_form_kwargs())

    def form_valid(self, form):
        with transaction.atomic():
            self.object = save_transaction_with_balance_sync(form.save(commit=False))
        return redirect(self.get_success_url())


class TransactionDeleteView(LoginRequiredMixin, DeleteView):
    model = Transaction
    template_name = 'tracker/transaction_confirm_delete.html'
    success_url = reverse_lazy('transaction_list')

    def get_queryset(self):
        return Transaction.objects.filter(user=self.request.user)

    def form_valid(self, form):
        with transaction.atomic():
            delete_transaction_with_balance_sync(self.get_object())
        return redirect(self.get_success_url())

# === Счета ===
class AccountListView(LoginRequiredMixin, ListView):
    model = Account
    template_name = 'tracker/account_list.html'
    context_object_name = 'accounts'

    def get_queryset(self):
        return Account.objects.filter(user=self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        accounts = context['accounts']
        context['total_balance'] = sum(a.balance for a in accounts if a.is_active)
        context['transfer_form'] = TransferForm(user=user)
        context['account_form'] = AccountForm()
        return context

class AccountToggleView(LoginRequiredMixin, View):
    def post(self, request, pk):
        account = get_object_or_404(Account, pk=pk, user=request.user)
        account.is_active = not account.is_active
        account.save()
        return redirect('account_list')



class AccountCreateView(LoginRequiredMixin, CreateView):
    model = Account
    form_class = AccountForm
    template_name = 'tracker/account_form.html'
    success_url = reverse_lazy('account_list')

    def form_valid(self, form):
        obj = form.save(commit=False)
        obj.user = self.request.user
        obj.save()
        return redirect(self.success_url)


class AccountUpdateView(LoginRequiredMixin, UpdateView):
    model = Account
    form_class = AccountForm
    template_name = 'tracker/account_form.html'
    success_url = reverse_lazy('account_list')

    def get_queryset(self):
        return Account.objects.filter(user=self.request.user)


class AccountDeleteView(LoginRequiredMixin, DeleteView):
    model = Account
    template_name = 'tracker/account_confirm_delete.html'
    success_url = reverse_lazy('account_list')

    def get_queryset(self):
        return Account.objects.filter(user=self.request.user)

# === Перевод между счетами ===
class TransferBetweenAccountsView(LoginRequiredMixin, FormView):
    form_class = TransferForm
    template_name = 'tracker/transfer_form.html'
    success_url = reverse_lazy('account_list')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def form_valid(self, form):
        from_acc = form.cleaned_data['from_account']
        to_acc = form.cleaned_data['to_account']
        amount = form.cleaned_data['amount']

        with transaction.atomic():
            save_transaction_with_balance_sync(Transaction(
                user=self.request.user,
                account=from_acc,
                amount=amount,
                type='expense',
                category=None,
                description='Перевод на счёт ' + to_acc.name,
                date=timezone.now().date(),
            ))
            save_transaction_with_balance_sync(Transaction(
                user=self.request.user,
                account=to_acc,
                amount=amount,
                type='income',
                category=None,
                description='Перевод со счёта ' + from_acc.name,
                date=timezone.now().date(),
            ))

        return redirect(self.success_url)

# === Цели ===
class GoalListView(LoginRequiredMixin, ListView):
    model = FinancialGoal
    template_name = "tracker/goal_list.html"
    context_object_name = "goals"

    def get_queryset(self):
        qs = FinancialGoal.objects.filter(user=self.request.user)
        status = self.request.GET.get("status", "active")  # active|done|all
        if status == "active":
            qs = qs.filter(is_done=False)
        elif status == "done":
            qs = qs.filter(is_done=True)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        goals = context["goals"]

        goals_with_percent = []
        for g in goals:
            percent = calculate_goal_progress(g.current_amount, g.target_amount)
            goals_with_percent.append((g, percent))

        context["goals_with_percent"] = goals_with_percent
        context["goal_form"] = FinancialGoalForm()
        context["status"] = self.request.GET.get("status", "active")
        blocked_id = self.request.GET.get("blocked_goal")
        context["blocked_goal_id"] = int(blocked_id) if blocked_id else None
        return context



class GoalCreateView(LoginRequiredMixin, CreateView):
    model = FinancialGoal
    form_class = FinancialGoalForm
    template_name = 'tracker/goal_form.html'
    success_url = reverse_lazy('goal_list')

    def form_valid(self, form):
        obj = form.save(commit=False)
        obj.user = self.request.user
        obj.save()
        return redirect(self.success_url)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['goal_form'] = FinancialGoalForm()
        return context

class GoalTopUpView(LoginRequiredMixin, View):
    def post(self, request, pk):
        goal = get_object_or_404(FinancialGoal, pk=pk, user=request.user)

        amount_raw = request.POST.get("amount", "").strip()
        try:
            amount = normalize_money(amount_raw or "0", 'amount')
        except Exception:
            amount = Decimal("0")

        if goal.is_done or goal.current_amount >= goal.target_amount:
            return redirect(f"{reverse('goal_list')}?blocked_goal={goal.id}")


        if amount > 0:
            goal.current_amount += amount
            if goal.current_amount > MAX_MONEY_VALUE:
                goal.current_amount = MAX_MONEY_VALUE
            goal.save()

        return redirect("goal_list")

class GoalMarkDoneView(LoginRequiredMixin, View):
    def post(self, request, pk):
        goal = get_object_or_404(FinancialGoal, pk=pk, user=request.user)

        goal.is_done = True
        if goal.target_amount and goal.current_amount < goal.target_amount:
            goal.current_amount = goal.target_amount
        goal.save()

        return redirect("goal_list")

class GoalUpdateView(LoginRequiredMixin, UpdateView):
    model = FinancialGoal
    form_class = FinancialGoalForm
    template_name = 'tracker/goal_form.html'
    success_url = reverse_lazy('goal_list')

    def get_queryset(self):
        return FinancialGoal.objects.filter(user=self.request.user)


class GoalDeleteView(LoginRequiredMixin, DeleteView):
    model = FinancialGoal
    template_name = 'tracker/goal_confirm_delete.html'
    success_url = reverse_lazy('goal_list')

    def get_queryset(self):
        return FinancialGoal.objects.filter(user=self.request.user)

#  === Настройки профиля ===
class SettingsView(LoginRequiredMixin, FormView):
    template_name = 'tracker/settings.html'
    form_class = ProfileForm
    success_url = reverse_lazy('settings')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['instance'] = self.request.user
        return kwargs

    def form_valid(self, form):
        form.save()
        messages.success(self.request, "Профиль обновлён")
        return redirect(self.success_url)

# === Категории ===
class CategoryListView(LoginRequiredMixin, ListView):
    model = Category
    template_name = 'tracker/category_list.html'
    context_object_name = 'categories'

    def get_queryset(self):
        ensure_default_categories(self.request.user)
        return Category.objects.filter(user=self.request.user).order_by('name')

    def post(self, request, *args, **kwargs):
        """Создание новой категории из той же страницы."""
        form = CategoryForm(request.POST)
        if form.is_valid():
            category = form.save(commit=False)
            category.user = request.user
            category.save()
            messages.success(request, "Категория создана.")
        else:
            messages.error(request, "Исправьте ошибки в форме.")
        return redirect("category_list")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["category_form"] = CategoryForm()
        return context

class CategoryUpdateView(LoginRequiredMixin, UpdateView):
    model = Category
    form_class = CategoryForm
    template_name = "tracker/category_edit.html"
    success_url = reverse_lazy("category_list")

    def get_queryset(self):
        # защита: редактировать только свои категории
        return Category.objects.filter(user=self.request.user)

class CategoryDeleteView(LoginRequiredMixin, DeleteView):
    model = Category
    template_name = "tracker/category_confirm_delete.html"
    success_url = reverse_lazy("category_list")

    def get_queryset(self):
        return Category.objects.filter(user=self.request.user)


class CategoryCreateView(LoginRequiredMixin, CreateView):
    model = Category
    form_class = CategoryForm
    template_name = 'tracker/category_form.html'
    success_url = reverse_lazy('category_list')

    def form_valid(self, form):
        obj = form.save(commit=False)
        obj.user = self.request.user
        obj.save()
        return redirect(self.success_url)

# === Лендинг, регистрация и логин
class LandingView(TemplateView):
    template_name = 'tracker/index.html'


class RegisterView(View):
    def post(self, request, *args, **kwargs):
        username   = request.POST.get('username')
        first_name = request.POST.get('first_name')
        last_name  = request.POST.get('last_name')
        email      = request.POST.get('email')
        password1  = request.POST.get('password1')
        password2  = request.POST.get('password2')

        if password1 != password2:
            messages.error(request, "Пароли не совпадают")
            return redirect('landing')

        if User.objects.filter(username=username).exists():
            messages.error(request, "Такой ник уже занят")
            return redirect('landing')

        if User.objects.filter(email=email).exists():
            messages.error(request, "Email уже используется")
            return redirect('landing')

        user = User.objects.create_user(
            username=username,
            email=email,
            password=password1,
            first_name=first_name,
            last_name=last_name,
        )
        login(request, user)
        return redirect('dashboard')

    def get(self, request, *args, **kwargs):
        return redirect('landing')


class LoginView(View):
    def post(self, request, *args, **kwargs):
        email = request.POST.get('email')
        password = request.POST.get('password')

        try:
            username = User.objects.get(email=email).username
        except User.DoesNotExist:
            return redirect('landing')

        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect('dashboard')
        return redirect('landing')

    def get(self, request, *args, **kwargs):
        return redirect('landing')

class CustomPasswordChangeView(PasswordChangeView):
    form_class = CustomPasswordChangeForm
    template_name = "tracker/password_change_modal.html"
    success_url = reverse_lazy('settings')
