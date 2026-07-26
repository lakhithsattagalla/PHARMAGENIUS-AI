import io
import json
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify, send_file
from flask_login import login_required, current_user
from datetime import datetime
from models import db
from models.models import Medicine, Customer, Sale, SaleItem, InventoryLog, ActivityLog, OnlineOrder, OnlineOrderItem
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

billing_bp = Blueprint('billing', __name__)

@billing_bp.route('/pos')
@login_required
def pos():
    customers = Customer.query.order_by(Customer.name.asc()).all()
    # Exclude expired and zero stock from active POS listing, but allow them to be found if needed
    medicines = Medicine.query.filter(Medicine.stock_quantity > 0, Medicine.expiry_date >= datetime.utcnow().date()).order_by(Medicine.name.asc()).all()
    
    online_order_id = request.args.get('online_order_id')
    online_order = None
    if online_order_id:
        online_order = OnlineOrder.query.get(online_order_id)
        
    return render_template('billing/pos.html', customers=customers, medicines=medicines, online_order=online_order)

@billing_bp.route('/api/search-medicines')
@login_required
def search_medicines():
    med_id = request.args.get('med_id')
    if med_id:
        med = Medicine.query.get(med_id)
        today = datetime.utcnow().date()
        if med and med.stock_quantity > 0 and med.expiry_date >= today:
            return jsonify([{
                'id': med.id,
                'name': med.name,
                'batch': med.batch_number,
                'selling_price': med.selling_price,
                'stock_quantity': med.stock_quantity,
                'gst_tax': med.gst_tax,
                'expiry_date': med.expiry_date.strftime('%Y-%m-%d')
            }])
        return jsonify([])

    query = request.args.get('q', '')
    if len(query) < 2:
        return jsonify([])
        
    # Search by name or batch number
    results = Medicine.query.filter(
        (Medicine.name.ilike(f'%{query}%') | Medicine.batch_number.ilike(f'%{query}%')) & 
        (Medicine.stock_quantity > 0)
    ).order_by(Medicine.name.asc()).limit(10).all()
    
    today = datetime.utcnow().date()
    out = []
    for med in results:
        if med.expiry_date >= today:
            out.append({
                'id': med.id,
                'name': med.name,
                'batch': med.batch_number,
                'selling_price': med.selling_price,
                'stock_quantity': med.stock_quantity,
                'gst_tax': med.gst_tax,
                'expiry_date': med.expiry_date.strftime('%Y-%m-%d')
            })
    return jsonify(out)

@billing_bp.route('/billing/checkout', methods=['POST'])
@login_required
def checkout():
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': 'Invalid request data'}), 400
            
        customer_id = data.get('customer_id')
        discount_amount = float(data.get('discount', 0))
        payment_mode = data.get('payment_mode', 'Cash')
        cart = data.get('cart', [])
        online_order_id = data.get('online_order_id')
        
        if not cart:
            return jsonify({'success': False, 'message': 'Cart is empty.'}), 400
            
        # Verify stocks first
        validated_items = []
        total_gross = 0.0
        total_tax = 0.0
        
        today = datetime.utcnow().date()
        
        for item in cart:
            med_id = int(item['medicine_id'])
            qty = int(item['quantity'])
            
            med = Medicine.query.get(med_id)
            if not med:
                return jsonify({'success': False, 'message': f"Medicine ID {med_id} not found."}), 400
                
            if med.expiry_date < today:
                return jsonify({'success': False, 'message': f"Medicine {med.name} is expired."}), 400
                
            if med.stock_quantity < qty:
                return jsonify({'success': False, 'message': f"Insufficient stock for {med.name}. Available: {med.stock_quantity}."}), 400
                
            item_gross = qty * med.selling_price
            item_tax = item_gross * (med.gst_tax / 100.0)
            item_subtotal = item_gross + item_tax
            
            validated_items.append({
                'medicine': med,
                'quantity': qty,
                'price': med.selling_price,
                'tax_amount': item_tax,
                'subtotal': item_subtotal
            })
            
            total_gross += item_gross
            total_tax += item_tax
            
        # Create Sale
        net_amount = round((total_gross + total_tax) - discount_amount, 2)
        if net_amount < 0:
            net_amount = 0.0
            
        customer = None
        if customer_id:
            customer = Customer.query.get(customer_id)
            
        sale = Sale(
            customer_id=customer.id if customer else None,
            user_id=current_user.id,
            total_amount=round(total_gross, 2),
            tax_amount=round(total_tax, 2),
            discount_amount=round(discount_amount, 2),
            net_amount=net_amount,
            payment_mode=payment_mode
        )
        db.session.add(sale)
        db.session.flush() # generate sale.id
        
        # Save sale items, deduct stock, create logs
        for v in validated_items:
            med = v['medicine']
            qty = v['quantity']
            
            s_item = SaleItem(
                sale_id=sale.id,
                medicine_id=med.id,
                quantity=qty,
                price=v['price'],
                tax_amount=v['tax_amount'],
                subtotal=v['subtotal']
            )
            db.session.add(s_item)
            
            # Deduct stock
            med.stock_quantity -= qty
            
            # Log inventory
            inv_log = InventoryLog(
                medicine_id=med.id,
                log_type='Sale',
                quantity_changed=-qty,
                remarks=f"Sold at POS (Sale Invoice #{sale.id})"
            )
            db.session.add(inv_log)

        # Handle Customer Loyalty points
        if customer:
            # Earn 1 point per $10 spent
            earned_points = int(net_amount / 10)
            customer.loyalty_points += earned_points
            
        # Log activity
        log = ActivityLog(
            user_id=current_user.id,
            action="Create Sale Invoice",
            details=f"Invoice #{sale.id} created. Net: ${net_amount}. Items count: {len(cart)}"
        )
        db.session.add(log)
        
        # If order was from online portal, mark it processed
        if online_order_id:
            oo = OnlineOrder.query.get(online_order_id)
            if oo:
                oo.status = 'Processed'
                
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Transaction completed successfully.',
            'sale_id': sale.id
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Server Error: {str(e)}'}), 500

@billing_bp.route('/billing/invoice/<int:id>')
@login_required
def invoice(id):
    sale = Sale.query.get_or_404(id)
    return render_template('billing/invoice.html', sale=sale)

@billing_bp.route('/billing/invoice/<int:id>/pdf')
@login_required
def invoice_pdf(id):
    sale = Sale.query.get_or_404(id)
    
    # Generate PDF in memory
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    story = []
    
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'InvoiceTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=24,
        textColor=colors.HexColor('#0d6efd'),
        alignment=1, # Center
        spaceAfter=20
    )
    
    normal_style = ParagraphStyle(
        'InvoiceNormal',
        parent=styles['Normal'],
        fontSize=10,
        spaceAfter=5
    )
    
    header_style = ParagraphStyle(
        'InvoiceHeader',
        parent=styles['Normal'],
        fontSize=12,
        fontName='Helvetica-Bold',
        spaceAfter=5
    )

    story.append(Paragraph("HEALTHCARE PHARMACY", title_style))
    story.append(Paragraph("123 MedLife St, Health City | Phone: +1 555-0199 | GSTIN: 22AAAAA1111A1Z1", normal_style))
    story.append(Spacer(1, 15))
    
    # Invoice Metadata Table
    meta_data = [
        [Paragraph(f"<b>Invoice No:</b> #{sale.id}", normal_style), Paragraph(f"<b>Date:</b> {sale.sale_date.strftime('%Y-%m-%d %H:%M')}", normal_style)],
        [Paragraph(f"<b>Customer:</b> {sale.customer.name if sale.customer else 'Walk-in Customer'}", normal_style), Paragraph(f"<b>Pharmacist:</b> {sale.user.full_name or sale.user.username}", normal_style)],
        [Paragraph(f"<b>Contact:</b> {sale.customer.phone if sale.customer else 'N/A'}", normal_style), Paragraph(f"<b>Payment Mode:</b> {sale.payment_mode}", normal_style)]
    ]
    meta_table = Table(meta_data, colWidths=[270, 270])
    meta_table.setStyle(TableStyle([
        ('LINEBELOW', (0, -1), (-1, -1), 1, colors.grey),
        ('PADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 20))
    
    # Sale Items Table
    table_data = [[
        Paragraph("<b>#</b>", normal_style),
        Paragraph("<b>Medicine / Batch</b>", normal_style),
        Paragraph("<b>Price</b>", normal_style),
        Paragraph("<b>Qty</b>", normal_style),
        Paragraph("<b>Tax</b>", normal_style),
        Paragraph("<b>Subtotal</b>", normal_style)
    ]]
    
    for idx, item in enumerate(sale.items, 1):
        table_data.append([
            Paragraph(str(idx), normal_style),
            Paragraph(f"{item.medicine.name}<br/><font size='8' color='gray'>Batch: {item.medicine.batch_number}</font>", normal_style),
            Paragraph(f"₹{item.price:.2f}", normal_style),
            Paragraph(str(item.quantity), normal_style),
            Paragraph(f"₹{item.tax_amount:.2f}", normal_style),
            Paragraph(f"₹{item.subtotal:.2f}", normal_style)
        ])
        
    table_data.append([
        "", "", "", "", Paragraph("<b>Gross Total:</b>", normal_style), Paragraph(f"₹{sale.total_amount:.2f}", normal_style)
    ])
    table_data.append([
        "", "", "", "", Paragraph("<b>GST Tax:</b>", normal_style), Paragraph(f"₹{sale.tax_amount:.2f}", normal_style)
    ])
    table_data.append([
        "", "", "", "", Paragraph("<b>Discount:</b>", normal_style), Paragraph(f"-₹{sale.discount_amount:.2f}", normal_style)
    ])
    table_data.append([
        "", "", "", "", Paragraph("<b>Net Amount:</b>", header_style), Paragraph(f"<b>₹{sale.net_amount:.2f}</b>", header_style)
    ])

    items_table = Table(table_data, colWidths=[30, 210, 70, 50, 90, 90])
    items_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f8f9fa')),
        ('ALIGN', (2, 0), (-1, -1), 'LEFT'),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('GRID', (0, 0), (-1, -5), 0.5, colors.lightgrey),
        ('LINEBELOW', (4, -4), (5, -1), 1, colors.HexColor('#0d6efd')),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    
    story.append(items_table)
    story.append(Spacer(1, 30))
    story.append(Paragraph("<b>Terms & Conditions:</b>", normal_style))
    story.append(Paragraph("1. Goods once sold cannot be returned without a valid drug issue description.", normal_style))
    story.append(Paragraph("2. This is a computer generated invoice and requires no physical signature.", normal_style))
    story.append(Spacer(1, 20))
    story.append(Paragraph("<center><b>Thank you for shopping with us! Wish you a speedy recovery.</b></center>", normal_style))
    
    doc.build(story)
    buffer.seek(0)
    
    return send_file(
        buffer,
        as_attachment=True,
        download_name=f"invoice_{sale.id}.pdf",
        mimetype="application/pdf"
    )


@billing_bp.route('/online-orders')
@login_required
def online_orders():
    orders = OnlineOrder.query.order_by(OnlineOrder.order_date.desc()).all()
    return render_template('billing/online_orders.html', orders=orders)


@billing_bp.route('/online-orders/cancel/<int:order_id>')
@login_required
def cancel_online_order(order_id):
    order = OnlineOrder.query.get_or_404(order_id)
    order.status = 'Cancelled'
    db.session.commit()
    flash(f"Online Order #{order.id} has been cancelled successfully.", "warning")
    return redirect(url_for('billing.online_orders'))


@billing_bp.route('/api/pending-orders-count')
@login_required
def pending_orders_count():
    count = OnlineOrder.query.filter_by(status='Pending').count()
    return jsonify({'count': count})
