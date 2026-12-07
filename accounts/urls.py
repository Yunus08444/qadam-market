from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

urlpatterns = [
    path('', views.account, name='account'),
    path('signup/', views.signup, name='signup'),
    path('login/', views.PhoneLoginView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('orders/<uuid:public_id>/', views.account_order, name='account_order'),
]
