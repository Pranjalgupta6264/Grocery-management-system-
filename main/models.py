# main/models.py
from decimal import Decimal
from django.db import models


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name


class Product(models.Model):
    name = models.CharField(max_length=150)
    category = models.ForeignKey(Category, null=True, blank=True, on_delete=models.SET_NULL)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    stock = models.IntegerField(default=0)
    sku = models.CharField(max_length=50, blank=True, null=True)

    def __str__(self):
        return self.name


class Customer(models.Model):
    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True, null=True)
    address = models.TextField(blank=True, null=True)

    def __str__(self):
        return self.name


class Order(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE)
    date = models.DateTimeField(auto_now_add=True)

    # Money fields as DecimalField (safe for currency)
    discount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    tax_percent = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))

    PAYMENT_CHOICES = [
        ('CASH', 'Cash'),
        ('CARD', 'Card'),
        ('UPI', 'UPI'),
    ]
    payment_method = models.CharField(max_length=10, choices=PAYMENT_CHOICES, default='CASH')

    def subtotal(self):
        # Use Decimal for money arithmetic
        return sum((item.total_price() for item in self.items.all()), Decimal('0.00'))

    @property
    def subtotal_amount(self):
        return self.subtotal()

    @property
    def tax_amount(self):
        s = self.subtotal()
        return (s * Decimal(self.tax_percent or 0)) / Decimal('100.00')

    @property
    def total_amount(self):
        s = self.subtotal()
        tax = self.tax_amount
        discount = Decimal(self.discount or 0)
        return s + tax - discount

    def __str__(self):
        return f"Order #{self.id} - {self.customer.name}"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, related_name='items', on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField()
    price_at_order = models.DecimalField(max_digits=10, decimal_places=2)

    def total_price(self):
        return (Decimal(self.price_at_order) * Decimal(self.quantity))

    def __str__(self):
        return f"{self.product.name} x {self.quantity}"
