import io
import csv
from flask import Blueprint, render_template, request, make_response, send_file
from flask_login import login_required, current_user
from sqlalchemy import func
from datetime import datetime, timedelta
from models import db
from models.models import Sale, SaleItem, Medicine, Category, PurchaseItem
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

reports_bp = Blueprint('reports', __name__)

@reports_bp.route('/reports')
@login_required
def index():
    report_type = request.args.get('type', 'daily')
    date_str = request.args.get('date', datetime.utcnow().strftime('%Y-%m-%d'))
    month_str = request.args.get('month', datetime.utcnow().strftime('%Y-%m'))
    
    records = []
    summary = {}
    
    if report_type == 'daily':
        target_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        start_dt = datetime.combine(target_date, datetime.min.time())
        end_dt = datetime.combine(target_date, datetime.max.time())
        
        sales = Sale.query.filter(Sale.sale_date.between(start_dt, end_dt)).order_by(Sale.sale_date.asc()).all()
        
        total_revenue = sum(s.net_amount for s in sales)
        total_tax = sum(s.tax_amount for s in sales)
        total_discount = sum(s.discount_amount for s in sales)
        
        records = sales
        summary = {
            'title': f"Daily Sales Report - {date_str}",
            'revenue': round(total_revenue, 2),
            'tax': round(total_tax, 2),
            'discount': round(total_discount, 2),
            'count': len(sales)
        }
        
    elif report_type == 'monthly':
        year, month = map(int, month_str.split('-'))
        sales = Sale.query.filter(
            db.extract('year', Sale.sale_date) == year,
            db.extract('month', Sale.sale_date) == month
        ).order_by(Sale.sale_date.asc()).all()
        
        total_revenue = sum(s.net_amount for s in sales)
        total_tax = sum(s.tax_amount for s in sales)
        total_discount = sum(s.discount_amount for s in sales)
        
        records = sales
        summary = {
            'title': f"Monthly Sales Report - {month_str}",
            'revenue': round(total_revenue, 2),
            'tax': round(total_tax, 2),
            'discount': round(total_discount, 2),
            'count': len(sales)
        }
        
    elif report_type == 'profit':
        # Analyze profit of sales between selected start/end range or current month
        year, month = map(int, month_str.split('-'))
        sales = Sale.query.filter(
            db.extract('year', Sale.sale_date) == year,
            db.extract('month', Sale.sale_date) == month
        ).all()
        
        total_revenue = sum(s.net_amount for s in sales)
        total_cost = 0.0
        
        items_profit = []
        for s in sales:
            for item in s.items:
                cost = item.medicine.purchase_price * item.quantity
                profit = item.subtotal - cost
                total_cost += cost
                items_profit.append({
                    'invoice_id': s.id,
                    'date': s.sale_date.strftime('%Y-%m-%d'),
                    'medicine': item.medicine.name,
                    'qty': item.quantity,
                    'selling_price': item.price,
                    'purchase_price': item.medicine.purchase_price,
                    'revenue': item.subtotal,
                    'cost': cost,
                    'profit': round(profit, 2)
                })
                
        records = items_profit
        summary = {
            'title': f"Profitability Analysis - {month_str}",
            'revenue': round(total_revenue, 2),
            'cost': round(total_cost, 2),
            'profit': round(total_revenue - total_cost, 2),
            'count': len(sales)
        }
        
    elif report_type == 'inventory':
        # Current stock evaluation
        medicines = Medicine.query.all()
        total_items = len(medicines)
        total_stock = sum(m.stock_quantity for m in medicines)
        inventory_value_cost = sum(m.stock_quantity * m.purchase_price for m in medicines)
        inventory_value_sales = sum(m.stock_quantity * m.selling_price for m in medicines)
        
        records = medicines
        summary = {
            'title': "Current Inventory Status",
            'total_items': total_items,
            'total_stock': total_stock,
            'value_cost': round(inventory_value_cost, 2),
            'value_sales': round(inventory_value_sales, 2)
        }

    return render_template(
        'reports/index.html',
        report_type=report_type,
        date_str=date_str,
        month_str=month_str,
        records=records,
        summary=summary
    )

@reports_bp.route('/reports/export/csv')
@login_required
def export_csv():
    report_type = request.args.get('type', 'daily')
    date_str = request.args.get('date', datetime.utcnow().strftime('%Y-%m-%d'))
    month_str = request.args.get('month', datetime.utcnow().strftime('%Y-%m'))
    
    si = io.StringIO()
    writer = csv.writer(si)
    
    if report_type in ['daily', 'monthly']:
        writer.writerow(['Invoice ID', 'Date', 'Customer', 'Pharmacist', 'Payment Mode', 'Gross Total', 'Tax', 'Discount', 'Net Amount'])
        
        if report_type == 'daily':
            target_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            start_dt = datetime.combine(target_date, datetime.min.time())
            end_dt = datetime.combine(target_date, datetime.max.time())
            sales = Sale.query.filter(Sale.sale_date.between(start_dt, end_dt)).all()
        else:
            year, month = map(int, month_str.split('-'))
            sales = Sale.query.filter(db.extract('year', Sale.sale_date) == year, db.extract('month', Sale.sale_date) == month).all()
            
        for s in sales:
            writer.writerow([
                s.id,
                s.sale_date.strftime('%Y-%m-%d %H:%M'),
                s.customer.name if s.customer else 'Walk-in',
                s.user.username,
                s.payment_mode,
                s.total_amount,
                s.tax_amount,
                s.discount_amount,
                s.net_amount
            ])
            
    elif report_type == 'profit':
        writer.writerow(['Invoice ID', 'Date', 'Medicine', 'Quantity', 'Purchase Price (Unit)', 'Selling Price (Unit)', 'Total Cost', 'Total Revenue', 'Profit'])
        year, month = map(int, month_str.split('-'))
        sales = Sale.query.filter(db.extract('year', Sale.sale_date) == year, db.extract('month', Sale.sale_date) == month).all()
        
        for s in sales:
            for item in s.items:
                cost = item.medicine.purchase_price * item.quantity
                profit = item.subtotal - cost
                writer.writerow([
                    s.id,
                    s.sale_date.strftime('%Y-%m-%d'),
                    item.medicine.name,
                    item.quantity,
                    item.medicine.purchase_price,
                    item.price,
                    cost,
                    item.subtotal,
                    round(profit, 2)
                ])
                
    elif report_type == 'inventory':
        writer.writerow(['ID', 'Name', 'Category', 'Batch Number', 'Expiry Date', 'Purchase Price', 'Selling Price', 'Stock Quantity', 'Inventory Value (Cost)', 'Inventory Value (Sales)'])
        medicines = Medicine.query.all()
        for m in medicines:
            writer.writerow([
                m.id,
                m.name,
                m.category.name,
                m.batch_number,
                m.expiry_date.strftime('%Y-%m-%d'),
                m.purchase_price,
                m.selling_price,
                m.stock_quantity,
                round(m.stock_quantity * m.purchase_price, 2),
                round(m.stock_quantity * m.selling_price, 2)
            ])

    output = make_response(si.getvalue())
    output.headers["Content-Disposition"] = f"attachment; filename=report_{report_type}_{datetime.utcnow().strftime('%Y%m%d')}.csv"
    output.headers["Content-type"] = "text/csv"
    return output

@reports_bp.route('/reports/export/pdf')
@login_required
def export_pdf():
    report_type = request.args.get('type', 'daily')
    date_str = request.args.get('date', datetime.utcnow().strftime('%Y-%m-%d'))
    month_str = request.args.get('month', datetime.utcnow().strftime('%Y-%m'))
    
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    story = []
    
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'RepTitle', parent=styles['Heading1'], fontName='Helvetica-Bold', fontSize=18, textColor=colors.HexColor('#212529'), spaceAfter=15
    )
    normal_style = ParagraphStyle('RepNorm', parent=styles['Normal'], fontSize=9, spaceAfter=5)
    
    # Render PDF content based on report type
    if report_type in ['daily', 'monthly']:
        rep_title = f"Sales Report - {date_str if report_type == 'daily' else month_str}"
        story.append(Paragraph(rep_title, title_style))
        story.append(Spacer(1, 10))
        
        if report_type == 'daily':
            target_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            start_dt = datetime.combine(target_date, datetime.min.time())
            end_dt = datetime.combine(target_date, datetime.max.time())
            sales = Sale.query.filter(Sale.sale_date.between(start_dt, end_dt)).all()
        else:
            year, month = map(int, month_str.split('-'))
            sales = Sale.query.filter(db.extract('year', Sale.sale_date) == year, db.extract('month', Sale.sale_date) == month).all()
            
        table_data = [[
            Paragraph("<b>Invoice</b>", normal_style),
            Paragraph("<b>Date</b>", normal_style),
            Paragraph("<b>Customer</b>", normal_style),
            Paragraph("<b>Mode</b>", normal_style),
            Paragraph("<b>Gross</b>", normal_style),
            Paragraph("<b>Tax</b>", normal_style),
            Paragraph("<b>Discount</b>", normal_style),
            Paragraph("<b>Net</b>", normal_style)
        ]]
        
        total_net = 0.0
        for s in sales:
            total_net += s.net_amount
            table_data.append([
                Paragraph(f"#{s.id}", normal_style),
                Paragraph(s.sale_date.strftime('%m-%d %H:%M'), normal_style),
                Paragraph(s.customer.name if s.customer else 'Walk-in', normal_style),
                Paragraph(s.payment_mode, normal_style),
                Paragraph(f"₹{s.total_amount:.2f}", normal_style),
                Paragraph(f"₹{s.tax_amount:.2f}", normal_style),
                Paragraph(f"₹{s.discount_amount:.2f}", normal_style),
                Paragraph(f"₹{s.net_amount:.2f}", normal_style)
            ])
        table_data.append(["", "", "", "", "", "", Paragraph("<b>Total Net:</b>", normal_style), Paragraph(f"<b>₹{total_net:.2f}</b>", normal_style)])
        
        t = Table(table_data, colWidths=[40, 75, 95, 45, 65, 65, 75, 80])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f8f9fa')),
            ('GRID', (0, 0), (-1, -2), 0.5, colors.lightgrey),
            ('LINEBELOW', (6, -1), (7, -1), 1, colors.HexColor('#000000')),
            ('PADDING', (0, 0), (-1, -1), 4),
        ]))
        story.append(t)
        
    elif report_type == 'profit':
        rep_title = f"Profitability Statement - {month_str}"
        story.append(Paragraph(rep_title, title_style))
        story.append(Spacer(1, 10))
        
        year, month = map(int, month_str.split('-'))
        sales = Sale.query.filter(db.extract('year', Sale.sale_date) == year, db.extract('month', Sale.sale_date) == month).all()
        
        table_data = [[
            Paragraph("<b>Inv</b>", normal_style),
            Paragraph("<b>Medicine</b>", normal_style),
            Paragraph("<b>Qty</b>", normal_style),
            Paragraph("<b>Cost/U</b>", normal_style),
            Paragraph("<b>Sell/U</b>", normal_style),
            Paragraph("<b>Total Cost</b>", normal_style),
            Paragraph("<b>Revenue</b>", normal_style),
            Paragraph("<b>Profit</b>", normal_style)
        ]]
        
        total_profit = 0.0
        for s in sales:
            for item in s.items:
                cost = item.medicine.purchase_price * item.quantity
                profit = item.subtotal - cost
                total_profit += profit
                table_data.append([
                    Paragraph(f"#{s.id}", normal_style),
                    Paragraph(item.medicine.name, normal_style),
                    Paragraph(str(item.quantity), normal_style),
                    Paragraph(f"₹{item.medicine.purchase_price:.2f}", normal_style),
                    Paragraph(f"₹{item.price:.2f}", normal_style),
                    Paragraph(f"₹{cost:.2f}", normal_style),
                    Paragraph(f"₹{item.subtotal:.2f}", normal_style),
                    Paragraph(f"₹{profit:.2f}", normal_style)
                ])
        table_data.append(["", "", "", "", "", "", Paragraph("<b>Net Profit:</b>", normal_style), Paragraph(f"<b>₹{total_profit:.2f}</b>", normal_style)])
        
        t = Table(table_data, colWidths=[40, 160, 30, 50, 50, 70, 70, 70])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f8f9fa')),
            ('GRID', (0, 0), (-1, -2), 0.5, colors.lightgrey),
            ('PADDING', (0, 0), (-1, -1), 4),
        ]))
        story.append(t)
        
    elif report_type == 'inventory':
        story.append(Paragraph("Inventory Evaluation Report", title_style))
        story.append(Spacer(1, 10))
        
        medicines = Medicine.query.all()
        
        table_data = [[
            Paragraph("<b>Name</b>", normal_style),
            Paragraph("<b>Category</b>", normal_style),
            Paragraph("<b>Batch</b>", normal_style),
            Paragraph("<b>Expiry</b>", normal_style),
            Paragraph("<b>Stock</b>", normal_style),
            Paragraph("<b>Cost Value</b>", normal_style),
            Paragraph("<b>Sales Value</b>", normal_style)
        ]]
        
        total_cost_val = 0.0
        total_sales_val = 0.0
        for m in medicines:
            c_val = m.stock_quantity * m.purchase_price
            s_val = m.stock_quantity * m.selling_price
            total_cost_val += c_val
            total_sales_val += s_val
            
            table_data.append([
                Paragraph(m.name, normal_style),
                Paragraph(m.category.name, normal_style),
                Paragraph(m.batch_number, normal_style),
                Paragraph(m.expiry_date.strftime('%Y-%m-%d'), normal_style),
                Paragraph(str(m.stock_quantity), normal_style),
                Paragraph(f"₹{c_val:.2f}", normal_style),
                Paragraph(f"₹{s_val:.2f}", normal_style)
            ])
            
        table_data.append([
            "", "", "", Paragraph("<b>Total Values:</b>", normal_style), "",
            Paragraph(f"<b>₹{total_cost_val:.2f}</b>", normal_style), Paragraph(f"<b>₹{total_sales_val:.2f}</b>", normal_style)
        ])
        
        t = Table(table_data, colWidths=[140, 80, 60, 70, 40, 75, 75])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f8f9fa')),
            ('GRID', (0, 0), (-1, -2), 0.5, colors.lightgrey),
            ('PADDING', (0, 0), (-1, -1), 4),
        ]))
        story.append(t)
        
    doc.build(story)
    buffer.seek(0)
    
    return send_file(
        buffer,
        as_attachment=True,
        download_name=f"report_{report_type}_{datetime.utcnow().strftime('%Y%m%d%H%M')}.pdf",
        mimetype="application/pdf"
    )
