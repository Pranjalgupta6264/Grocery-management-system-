from django.urls import path
from . import views

app_name = 'main'  # namespace use karne ke liye helpful

urlpatterns = [
    # --- Products ---
    path('', views.product_list, name='product_list'),
    path('product/add/', views.product_add, name='product_add'),
    path('product/<int:pk>/edit/', views.product_edit, name='product_edit'),
    path('product/<int:pk>/delete/', views.product_delete, name='product_delete'),

    # --- Customers ---
    path('customers/', views.customer_list, name='customer_list'),
    path('customer/add/', views.customer_add, name='customer_add'),
    path('customer/<int:pk>/edit/', views.customer_edit, name='customer_edit'),
    path('customer/<int:pk>/delete/', views.customer_delete, name='customer_delete'),

    # --- Orders / Bills ---
    path('order/create/', views.order_create, name='order_create'),
    path('bill/<int:pk>/', views.bill_detail, name='bill_detail'),
    path('bill/<int:pk>/pdf/', views.bill_pdf, name='bill_pdf'),

    # --- Reports ---
    path('report/sales/', views.report_sales, name='report_sales'),
    path('report/sales/by-product/', views.report_sales_by_product, name='report_sales_by_product'),
    path('report/sales/export-csv/', views.export_sales_csv, name='export_sales_csv'),

    # --- Categories ---
    path('categories/', views.category_list, name='category_list'),
    path('category/add/', views.category_add, name='category_add'),
    path('category/<int:pk>/edit/', views.category_edit, name='category_edit'),
    path('category/<int:pk>/delete/', views.category_delete, name='category_delete'),

    path('register/', views.register, name='register'),

]
