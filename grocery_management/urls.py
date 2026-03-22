from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from main import views  
from django.contrib.auth import views as auth_views


urlpatterns = [
    path('admin/', admin.site.urls),

    # auth
    path('accounts/login/', auth_views.LoginView.as_view(template_name='accounts/login.html'), name='login'),
    path('accounts/logout/', auth_views.LogoutView.as_view(), name='logout'),

    # main pages (primary routes)
    path('', views.product_list, name='product_list'),
    path('products/', views.product_list, name='product_list'),

    # product CRUD
    path('product/add/', views.product_add, name='product_add'),
    path('product/<int:pk>/edit/', views.product_edit, name='product_edit'),
    path('product/<int:pk>/delete/', views.product_delete, name='product_delete'),

    # customers
    path('customers/', views.customer_list, name='customer_list'),
    path('customer/add/', views.customer_add, name='customer_add'),
    path('customer/<int:pk>/edit/', views.customer_edit, name='customer_edit'),
    path('customer/<int:pk>/delete/', views.customer_delete, name='customer_delete'),

    # orders / bills
    path('order/create/', views.order_create, name='order_create'),
    path('bill/<int:pk>/', views.bill_detail, name='bill_detail'),
    path('bill/<int:pk>/pdf/', views.bill_pdf, name='bill_pdf'),

    # reports
    path('report/sales/', views.report_sales, name='report_sales'),
    path('report/sales/by-product/', views.report_sales_by_product, name='report_sales_by_product'),
    path('report/sales/export-csv/', views.export_sales_csv, name='export_sales_csv'),

    path('', include('main.urls')),

]

# Serve static files during development
if settings.DEBUG:
    from django.contrib.staticfiles.urls import staticfiles_urlpatterns
    urlpatterns += staticfiles_urlpatterns()
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)



