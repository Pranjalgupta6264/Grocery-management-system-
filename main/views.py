# main/views.py
from decimal import Decimal
import os
import traceback
import base64
import csv

from django.conf import settings
from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse
from django.db import transaction
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.template.loader import get_template
from .models import Category
from .forms import CategoryForm
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import login

from django.db.models import Sum, F, ExpressionWrapper, DecimalField
from django.db.models.functions import TruncDate

from xhtml2pdf import pisa

from .models import Product, Customer, Order, OrderItem
from .forms import ProductForm, CustomerForm
from django.db.models.deletion import ProtectedError


# ----------------- Basic views -----------------

def index(request):
    return redirect('product_list')


@login_required
def product_list(request):
    products = Product.objects.select_related('category').all()
    categories = Category.objects.all()  
    
    cat_id = request.GET.get('category')
    if cat_id:
        products = products.filter(category_id=cat_id)

    # Calculate stats
    total_products = products.count()
    in_stock_count = products.filter(stock__gt=0).count()
    total_categories = categories.count()

    return render(request, 'main/product_list.html', {
        'products': products,
        'categories': categories,
        'total_products': total_products,
        'in_stock_count': in_stock_count,
        'total_categories': total_categories,
    })


@login_required
def product_add(request):
    if request.method == 'POST':
        form = ProductForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Product added.")
            return redirect('product_list')
    else:
        form = ProductForm()
    return render(request, 'main/product_form.html', {'form': form})


@login_required
def product_edit(request, pk):
    """
    Edit existing product. Reuses ProductForm (same template as add).
    """
    product = get_object_or_404(Product, id=pk)
    if request.method == 'POST':
        form = ProductForm(request.POST, instance=product)
        if form.is_valid():
            form.save()
            messages.success(request, "Product updated.")
            return redirect('product_list')
    else:
        form = ProductForm(instance=product)
    return render(request, 'main/product_form.html', {'form': form, 'edit_mode': True, 'product': product})

@login_required
def product_delete(request, pk):
    product = get_object_or_404(Product, id=pk)
    if request.method == 'POST':
        try:
            product.delete()
            messages.success(request, "Product deleted.")
            return redirect('product_list')
        except ProtectedError:
            referencing = OrderItem.objects.filter(product=product).select_related('order')
            return render(request, 'main/product_delete_blocked.html', {
                'product': product,
                'referencing': referencing
            })
    return render(request, 'main/product_confirm_delete.html', {'product': product})


@login_required
def customer_list(request):
    customers = Customer.objects.all()
    return render(request, 'main/customer_list.html', {'customers': customers})


@login_required
def customer_add(request):
    if request.method == 'POST':
        form = CustomerForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Customer added.")
            return redirect('customer_list')
    else:
        form = CustomerForm()
    return render(request, 'main/customer_form.html', {'form': form})


@login_required
def customer_edit(request, pk):
    customer = get_object_or_404(Customer, id=pk)
    if request.method == 'POST':
        form = CustomerForm(request.POST, instance=customer)
        if form.is_valid():
            form.save()
            messages.success(request, "Customer updated.")
            return redirect('customer_list')
    else:
        form = CustomerForm(instance=customer)
    return render(request, 'main/customer_form.html', {'form': form, 'edit_mode': True, 'customer': customer})


@login_required
def customer_delete(request, pk):
    customer = get_object_or_404(Customer, id=pk)
    if request.method == 'POST':
        customer.delete()
        messages.success(request, "Customer deleted.")
        return redirect('customer_list')
    return render(request, 'main/customer_confirm_delete.html', {'customer': customer})


# ----------------- Order creation / billing -----------------

@login_required
def order_create(request):
    """
    Two-phase:
      1) Validate all line-items (no DB writes).
      2) If OK, create Order + OrderItems inside a transaction.
    """
    products = Product.objects.filter(stock__gt=0)
    customers = Customer.objects.all()

    if request.method == 'POST':
        customer_id = request.POST.get('customer')
        if not customer_id:
            return HttpResponse("Customer required.", status=400)
        customer = get_object_or_404(Customer, id=customer_id)

        # parse numeric inputs safely
        try:
            tax = Decimal(request.POST.get('tax') or '0')
        except Exception:
            tax = Decimal('0')
        try:
            discount = Decimal(request.POST.get('discount') or '0')
        except Exception:
            discount = Decimal('0')

        payment = request.POST.get('payment_method', 'CASH')

        # --- FIRST: collect & validate line items (NO DB writes) ---
        items = []  # list of tuples (Product instance, qty)
        idx = 0
        while True:
            p = request.POST.get(f'product_{idx}')
            q = request.POST.get(f'qty_{idx}')
            if not p:
                break
            try:
                prod_id = int(p)
            except Exception:
                idx += 1
                continue
            try:
                product = Product.objects.get(id=prod_id)
            except Product.DoesNotExist:
                idx += 1
                continue
            try:
                qty = int(q or 0)
            except Exception:
                qty = 0
            if qty <= 0:
                idx += 1
                continue
            # stock check
            if product.stock < qty:
                # fail early — no DB writes yet
                return HttpResponse(
                    f"Not enough stock for product: {product.name} (requested {qty}, available {product.stock})",
                    status=400
                )
            items.append((product, qty))
            idx += 1

        if not items:
            return HttpResponse("No products selected.", status=400)

        # --- SECOND: validated — perform writes in one transaction ---
        try:
            with transaction.atomic():
                order = Order.objects.create(
                    customer=customer,
                    tax_percent=tax,
                    discount=discount,
                    payment_method=payment
                )
                for product, qty in items:
                    product.stock = product.stock - qty
                    product.save()
                    OrderItem.objects.create(order=order, product=product, quantity=qty, price_at_order=product.price)
        except Exception:
            tb = traceback.format_exc()
            return HttpResponse(f"Error creating order:<br><pre>{tb}</pre>", status=500)

        messages.success(request, "Order created.")
        return redirect('bill_detail', pk=order.id)

    return render(request, 'main/order_create.html', {'products': products, 'customers': customers})


@login_required
def bill_detail(request, pk):
    """
    Prepare the order and pre-computed totals so template doesn't need custom filters.
    Context: order, line_items, subtotal, tax_amount, discount, total_amount
    """
    order = get_object_or_404(Order, id=pk)

    # gather line items and compute subtotal (try related_name 'items', fallback to orderitem_set)
    try:
        items_qs = order.items.select_related('product').all()
    except Exception:
        items_qs = order.orderitem_set.select_related('product').all()

    line_items = []
    subtotal = Decimal('0.00')
    for it in items_qs:
        price = Decimal(it.price_at_order)
        qty = Decimal(it.quantity)
        line_total = (price * qty).quantize(Decimal('0.01'))
        subtotal += line_total
        line_items.append({
            'product': it.product,
            'qty': int(qty),
            'price': price,
            'line_total': line_total,
        })

    # tax amount: prefer model helper if exists; else compute from tax_percent
    tax_amount = None
    if hasattr(order, 'tax_amount'):
        try:
            tax_amount = order.tax_amount if not callable(order.tax_amount) else order.tax_amount()
        except Exception:
            tax_amount = None

    if tax_amount is None:
        try:
            tax_pct = Decimal(getattr(order, 'tax_percent', 0) or 0)
            tax_amount = (subtotal * tax_pct / Decimal('100.00')).quantize(Decimal('0.01'))
        except Exception:
            tax_amount = Decimal('0.00')

    # discount
    try:
        discount = Decimal(getattr(order, 'discount', 0) or 0)
    except Exception:
        discount = Decimal('0.00')

    # final total
    total_amount = (subtotal + tax_amount - discount).quantize(Decimal('0.01'))

    context = {
        'order': order,
        'line_items': line_items,
        'subtotal': subtotal.quantize(Decimal('0.01')),
        'tax_amount': tax_amount,
        'discount': discount,
        'total_amount': total_amount,
    }
    return render(request, 'main/bill_detail.html', context)


# ----------------- Reports -----------------

@login_required
def report_sales(request):
    """
    Daily sales totals computed from OrderItem (price_at_order * quantity).
    Groups by date (Order.date) using TruncDate.
    """
    qs = (
        OrderItem.objects
        .annotate(day=TruncDate('order__date'))
        .values('day')
        .annotate(total=Sum(ExpressionWrapper(F('quantity') * F('price_at_order'), output_field=DecimalField())))
        .order_by('-day')
    )
    return render(request, 'main/report_sales.html', {'totals': qs})


@login_required
def report_sales_by_product(request):
    """
    Product-wise aggregated quantity and revenue across all orders.
    """
    products = (
        OrderItem.objects
        .values(product_name=F('product__name'))
        .annotate(
            total_qty=Sum('quantity'),
            total_revenue=Sum(
                ExpressionWrapper(
                    F('quantity') * F('price_at_order'),
                    output_field=DecimalField()
                )
            ),
        )
        .order_by('-total_revenue')
    )
    return render(request, 'main/report_by_product.html', {'products': products})


@login_required
def export_sales_csv(request):
    """
    Export sales report as CSV.
    """
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="sales_report.csv"'
    writer = csv.writer(response)
    writer.writerow(['Order ID', 'Date', 'Customer', 'Payment Method', 'Subtotal', 'Tax', 'Discount', 'Total'])

    for order in Order.objects.all().order_by('-date'):
        try:
            subtotal = order.subtotal() if hasattr(order, 'subtotal') else Decimal('0.00')
        except Exception:
            subtotal = OrderItem.objects.filter(order=order).aggregate(
                total=Sum(ExpressionWrapper(F('quantity') * F('price_at_order'), output_field=DecimalField()))
            )['total'] or Decimal('0.00')

        tax_val = None
        if hasattr(order, 'tax_amount'):
            try:
                tax_val = order.tax_amount if not callable(order.tax_amount) else order.tax_amount()
            except Exception:
                tax_val = None
        if tax_val is None:
            tax_val = Decimal('0.00')

        try:
            total_val = order.total_amount if hasattr(order, 'total_amount') else subtotal + tax_val - (order.discount or Decimal('0.00'))
        except Exception:
            total_val = subtotal + tax_val - (order.discount or Decimal('0.00'))

        date_obj = getattr(order, 'date', None) or getattr(order, 'created_at', None)
        date_str = date_obj.strftime('%Y-%m-%d %H:%M') if date_obj else ''
        writer.writerow([
            order.id,
            date_str,
            order.customer.name if order.customer else '',
            getattr(order, 'payment_method', ''),
            f"{Decimal(subtotal):.2f}",
            f"{Decimal(tax_val):.2f}",
            f"{Decimal(order.discount or 0):.2f}",
            f"{Decimal(total_val):.2f}",
        ])
    return response


# ----------------- PDF generation helpers -----------------

def render_to_pdf(template_src, context_dict=None, filename=None, as_attachment=False):
    """
    Render template to PDF and return HttpResponse.
    """
    context_dict = context_dict or {}
    try:
        template = get_template(template_src)
        html = template.render(context_dict)
        response = HttpResponse(content_type='application/pdf')
        if filename:
            disposition = 'attachment' if as_attachment else 'inline'
            response['Content-Disposition'] = f'{disposition}; filename="{filename}"'
        pisa_status = pisa.CreatePDF(html, dest=response)
        if getattr(pisa_status, 'err', False):
            return HttpResponse('Error generating PDF (xhtml2pdf). Check template HTML.', status=500)
        return response
    except Exception:
        tb = traceback.format_exc()
        return HttpResponse(f'Exception while generating PDF:<br><pre>{tb}</pre>', status=500)


@login_required
def bill_pdf(request, pk):
    order = get_object_or_404(Order, id=pk)

    # logo as base64 data URI (preferred for xhtml2pdf)
    # Try multiple paths to find logo
    logo_paths = [
        os.path.join(settings.BASE_DIR, 'main', 'static', 'images', 'logo.png'),
        os.path.join(settings.BASE_DIR, 'staticfiles', 'images', 'logo.png'),
        os.path.join(settings.BASE_DIR, 'static', 'images', 'logo.png'),
    ]
    logo_data = None
    for logo_path in logo_paths:
        try:
            if os.path.exists(logo_path):
                with open(logo_path, 'rb') as f:
                    encoded = base64.b64encode(f.read()).decode('utf-8')
                    ext = os.path.splitext(logo_path)[1].lower()
                    mime = 'image/png' if ext == '.png' else 'image/jpeg'
                    logo_data = f"data:{mime};base64,{encoded}"
                    break
        except Exception as e:
            continue

    # compute line items & totals (same logic as bill_detail)
    try:
        items_qs = order.items.select_related('product').all()
    except Exception:
        items_qs = order.orderitem_set.select_related('product').all()

    line_items = []
    subtotal = Decimal('0.00')
    for it in items_qs:
        price = Decimal(it.price_at_order)
        qty = Decimal(it.quantity)
        line_total = (price * qty).quantize(Decimal('0.01'))
        subtotal += line_total
        line_items.append({
            'product': it.product,
            'qty': int(qty),
            'price': price,
            'line_total': line_total,
        })

    # tax and discount
    tax_amount = None
    if hasattr(order, 'tax_amount'):
        try:
            tax_amount = order.tax_amount if not callable(order.tax_amount) else order.tax_amount()
        except Exception:
            tax_amount = None
    if tax_amount is None:
        try:
            tax_pct = Decimal(getattr(order, 'tax_percent', 0) or 0)
            tax_amount = (subtotal * tax_pct / Decimal('100.00')).quantize(Decimal('0.01'))
        except Exception:
            tax_amount = Decimal('0.00')

    try:
        discount = Decimal(getattr(order, 'discount', 0) or 0)
    except Exception:
        discount = Decimal('0.00')

    total_amount = (subtotal + tax_amount - discount).quantize(Decimal('0.01'))

    context = {
        'order': order,
        'line_items': line_items,
        'subtotal': subtotal.quantize(Decimal('0.01')),
        'tax_amount': tax_amount,
        'discount': discount,
        'total_amount': total_amount,
        'logo_data': logo_data,
    }

    filename = f"invoice-{order.id}.pdf"
    return render_to_pdf('main/bill_pdf.html', context, filename=filename, as_attachment=True)


@login_required
def category_list(request):
    """
    Show all categories with product counts.
    """
    categories = Category.objects.all().order_by('name')
    return render(request, 'main/category_list.html', {'categories': categories})

@login_required
def category_add(request):
    """
    Add a new category.
    """
    if request.method == 'POST':
        form = CategoryForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('main:category_list')

    else:
        form = CategoryForm()
    return render(request, 'main/category_form.html', {'form': form})

def category_edit(request, pk):
    category = get_object_or_404(Category, pk=pk)
    if request.method == 'POST':
        form = CategoryForm(request.POST, instance=category)
        if form.is_valid():
            form.save()
            return redirect('main:category_list')

    else:
        form = CategoryForm(instance=category)
    return render(request, 'main/category_form.html', {'form': form, 'title': 'Edit Category'})


def category_delete(request, pk):
    category = get_object_or_404(Category, pk=pk)
    if request.method == 'POST':
        category.delete()
        messages.success(request, 'Category deleted successfully!')
        return redirect('main:category_list')
    return render(request, 'main/category_confirm_delete.html', {'category': category})

def category_list(request):
    categories = Category.objects.all()
    return render(request, 'main/category_list.html', {'categories': categories})

from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import login

def register(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('product_list')
    else:
        form = UserCreationForm()
    return render(request, 'registration/register.html', {'form': form})


