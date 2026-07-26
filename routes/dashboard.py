from flask import Blueprint, render_template, jsonify
from flask_login import login_required, current_user
from sqlalchemy import func
from datetime import datetime, timedelta
from models import db
from models.models import Medicine, Sale, Supplier, Category, SaleItem
import pandas as pd

dashboard_bp = Blueprint('dashboard', __name__)

@dashboard_bp.route('/')
@dashboard_bp.route('/dashboard')
@login_required
def index():
    today = datetime.utcnow().date()
    start_of_today = datetime.combine(today, datetime.min.time())
    start_of_month = today.replace(day=1)
    start_of_month_dt = datetime.combine(start_of_month, datetime.min.time())

    # Count statistics
    total_medicines = Medicine.query.count()
    total_suppliers = Supplier.query.count()
    
    # Low stock & Expired counts
    low_stock_count = Medicine.query.filter(Medicine.stock_quantity <= Medicine.min_stock_level).count()
    expired_count = Medicine.query.filter(Medicine.expiry_date < today).count()

    # Sales Calculations
    sales_today = db.session.query(func.sum(Sale.net_amount)).filter(Sale.sale_date >= start_of_today).scalar() or 0.0
    sales_month = db.session.query(func.sum(Sale.net_amount)).filter(Sale.sale_date >= start_of_month_dt).scalar() or 0.0

    # Low stock list (top 5)
    low_stock_medicines = Medicine.query.filter(Medicine.stock_quantity <= Medicine.min_stock_level).order_by(Medicine.stock_quantity.asc()).limit(5).all()

    # Expired medicines (top 5)
    expired_medicines = Medicine.query.filter(Medicine.expiry_date < today).order_by(Medicine.expiry_date.asc()).limit(5).all()

    return render_template(
        'dashboard/index.html',
        total_medicines=total_medicines,
        total_suppliers=total_suppliers,
        low_stock_count=low_stock_count,
        expired_count=expired_count,
        sales_today=round(sales_today, 2),
        sales_month=round(sales_month, 2),
        low_stock_medicines=low_stock_medicines,
        expired_medicines=expired_medicines
    )

@dashboard_bp.route('/api/sales-charts-data')
@login_required
def sales_charts_data():
    today = datetime.utcnow().date()
    thirty_days_ago = today - timedelta(days=30)
    thirty_days_ago_dt = datetime.combine(thirty_days_ago, datetime.min.time())

    # 1. Daily sales & profit trend for the last 30 days
    # We load Sales and SaleItems to calculate profits (selling_price - purchase_price)
    sales = Sale.query.filter(Sale.sale_date >= thirty_days_ago_dt).all()
    
    # Create pandas dataframe for calculations
    sales_list = []
    for s in sales:
        for item in s.items:
            profit = (item.price - item.medicine.purchase_price) * item.quantity
            sales_list.append({
                'date': s.sale_date.strftime('%Y-%m-%d'),
                'net_amount': item.subtotal,
                'profit': profit
            })
            
    if sales_list:
        df = pd.DataFrame(sales_list)
        df_grouped = df.groupby('date').agg({'net_amount': 'sum', 'profit': 'sum'}).reset_index()
        df_grouped = df_grouped.sort_values(by='date')
        
        dates = df_grouped['date'].tolist()
        revenue = df_grouped['net_amount'].round(2).tolist()
        profit = df_grouped['profit'].round(2).tolist()
    else:
        dates = []
        revenue = []
        profit = []

    # 2. Category sales distribution
    cat_sales = db.session.query(
        Category.name,
        func.sum(SaleItem.subtotal)
    ).join(Medicine, Medicine.category_id == Category.id)\
     .join(SaleItem, SaleItem.medicine_id == Medicine.id)\
     .group_by(Category.name).all()

    category_labels = [c[0] for c in cat_sales]
    category_values = [round(c[1], 2) if c[1] else 0.0 for c in cat_sales]

    return jsonify({
        'revenue_trend': {
            'labels': dates,
            'revenue': revenue,
            'profit': profit
        },
        'category_sales': {
            'labels': category_labels,
            'values': category_values
        }
    })
