from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.shortcuts import get_object_or_404, redirect, render

from orders.models import Order

from .forms import PhoneLoginForm, SignUpForm


def signup(request):
    if request.user.is_authenticated:
        return redirect('account')
    form = SignUpForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, 'Кабинет создан. Теперь ваши заказы сохраняются здесь.')
        return redirect('account')
    return render(request, 'accounts/signup.html', {'form': form})


class PhoneLoginView(LoginView):
    template_name = 'accounts/login.html'
    authentication_form = PhoneLoginForm
    redirect_authenticated_user = True


@login_required
def account(request):
    orders = Order.objects.filter(customer=request.user).prefetch_related('items')
    return render(request, 'accounts/account.html', {
        'orders': orders,
        'profile': getattr(request.user, 'customer', None),
    })


@login_required
def account_order(request, public_id):
    # Looking the order up together with its owner gives a 404 for other people's orders.
    order = get_object_or_404(
        Order.objects.prefetch_related('items'), public_id=public_id, customer=request.user,
    )
    return render(request, 'accounts/order_detail.html', {'order': order})
