# diag.py — run from project root (where manage.py is)
import os
import sys
import django

# setup Django environment
sys.path.insert(0, os.getcwd())
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'grocery_management.settings')
django.setup()

from django.urls import get_resolver
r = get_resolver()

print("=== Registered URL patterns ===")
def walk(patterns, prefix=''):
    for p in patterns:
        try:
            pat = prefix + str(p.pattern)
        except Exception:
            pat = prefix + repr(p)
        print(pat, "    name=", getattr(p, 'name', None))
        if hasattr(p, 'url_patterns'):
            walk(p.url_patterns, prefix=pat)
walk(r.url_patterns)

print("\n=== Checking templates existence in main/templates/main/ ===")
base = os.path.join(os.getcwd(), 'main', 'templates', 'main')
files = [
 'product_form.html',
 'product_list.html',
 'customer_list.html',
 'customer_form.html',
 'order_create.html',
 'bill_detail.html',
 'bill_pdf.html',
 'report_sales.html',
 'report_by_product.html'
]
for f in files:
    path = os.path.join(base, f)
    print(f, "->", path, "->", "OK" if os.path.exists(path) else "MISSING")
