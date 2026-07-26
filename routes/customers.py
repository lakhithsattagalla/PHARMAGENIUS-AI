from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from models import db
from models.models import Customer, Sale, ActivityLog

customers_bp = Blueprint('customers', __name__)

@customers_bp.route('/customers')
@login_required
def index():
    customers = Customer.query.all()
    return render_template('customers/index.html', customers=customers)

@customers_bp.route('/customers/add', methods=['GET', 'POST'])
@login_required
def add():
    if request.method == 'POST':
        name = request.form.get('name')
        phone = request.form.get('phone')
        email = request.form.get('email')
        loyalty_points = int(request.form.get('loyalty_points', 0))
        membership_type = request.form.get('membership_type', 'Regular')
        membership_expiry_str = request.form.get('membership_expiry')
        
        from datetime import datetime
        membership_expiry = datetime.strptime(membership_expiry_str, '%Y-%m-%d').date() if membership_expiry_str else None
        
        # Check unique phone
        if phone:
            existing = Customer.query.filter_by(phone=phone).first()
            if existing:
                flash(f"A customer with phone number {phone} is already registered.", 'warning')
                return redirect(url_for('customers.add'))
                
        customer = Customer(
            name=name,
            phone=phone,
            email=email,
            loyalty_points=loyalty_points,
            membership_type=membership_type,
            membership_expiry=membership_expiry
        )
        db.session.add(customer)
        db.session.commit()
        
        log = ActivityLog(
            user_id=current_user.id,
            action="Add Customer",
            details=f"Registered customer '{name}' (Phone: {phone}, Plan: {membership_type})."
        )
        db.session.add(log)
        db.session.commit()
        
        flash('Customer registered successfully!', 'success')
        return redirect(url_for('customers.index'))
        
    return render_template('customers/add.html')

@customers_bp.route('/customers/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit(id):
    customer = Customer.query.get_or_404(id)
    if request.method == 'POST':
        customer.name = request.form.get('name')
        customer.phone = request.form.get('phone')
        customer.email = request.form.get('email')
        customer.loyalty_points = int(request.form.get('loyalty_points', 0))
        customer.membership_type = request.form.get('membership_type', 'Regular')
        
        membership_expiry_str = request.form.get('membership_expiry')
        from datetime import datetime
        customer.membership_expiry = datetime.strptime(membership_expiry_str, '%Y-%m-%d').date() if membership_expiry_str else None
        
        log = ActivityLog(
            user_id=current_user.id,
            action="Edit Customer",
            details=f"Edited customer profile for '{customer.name}' (Plan: {customer.membership_type})."
        )
        db.session.add(log)
        db.session.commit()
        
        flash('Customer updated successfully!', 'success')
        return redirect(url_for('customers.index'))
        
    return render_template('customers/edit.html', customer=customer)

@customers_bp.route('/customers/view/<int:id>')
@login_required
def view(id):
    customer = Customer.query.get_or_404(id)
    sales = Sale.query.filter_by(customer_id=id).order_by(Sale.sale_date.desc()).all()
    return render_template('customers/view.html', customer=customer, sales=sales)

@customers_bp.route('/customers/delete/<int:id>', methods=['POST'])
@login_required
def delete(id):
    if not current_user.is_admin():
        flash('Unauthorized! Only Administrators can delete customers.', 'danger')
        return redirect(url_for('customers.index'))
        
    customer = Customer.query.get_or_404(id)
    
    # We set customer_id to null in sales, or restrict. SQLite deletes would default to setting FK null if configured, 
    # but we can do it explicitly to be safe:
    sales = Sale.query.filter_by(customer_id=id).all()
    for s in sales:
        s.customer_id = None
        
    log = ActivityLog(
        user_id=current_user.id,
        action="Delete Customer",
        details=f"Deleted customer '{customer.name}' profiles."
    )
    db.session.add(log)
    db.session.delete(customer)
    db.session.commit()
    flash('Customer deleted successfully.', 'success')
    
    return redirect(url_for('customers.index'))
