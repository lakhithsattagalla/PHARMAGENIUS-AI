from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from models import db
from models.models import Supplier, Purchase, ActivityLog

suppliers_bp = Blueprint('suppliers', __name__)

@suppliers_bp.route('/suppliers')
@login_required
def index():
    suppliers = Supplier.query.all()
    return render_template('suppliers/index.html', suppliers=suppliers)

@suppliers_bp.route('/suppliers/add', methods=['GET', 'POST'])
@login_required
def add():
    if request.method == 'POST':
        name = request.form.get('name')
        contact_name = request.form.get('contact_name')
        email = request.form.get('email')
        phone = request.form.get('phone')
        address = request.form.get('address')
        
        supplier = Supplier(
            name=name,
            contact_name=contact_name,
            email=email,
            phone=phone,
            address=address
        )
        db.session.add(supplier)
        db.session.commit()
        
        # Audit log
        log = ActivityLog(
            user_id=current_user.id,
            action="Add Supplier",
            details=f"Created supplier record for '{name}'."
        )
        db.session.add(log)
        db.session.commit()
        
        flash('Supplier added successfully!', 'success')
        return redirect(url_for('suppliers.index'))
        
    return render_template('suppliers/add.html')

@suppliers_bp.route('/suppliers/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit(id):
    supplier = Supplier.query.get_or_404(id)
    if request.method == 'POST':
        supplier.name = request.form.get('name')
        supplier.contact_name = request.form.get('contact_name')
        supplier.email = request.form.get('email')
        supplier.phone = request.form.get('phone')
        supplier.address = request.form.get('address')
        
        log = ActivityLog(
            user_id=current_user.id,
            action="Edit Supplier",
            details=f"Edited supplier details for '{supplier.name}'."
        )
        db.session.add(log)
        db.session.commit()
        
        flash('Supplier updated successfully!', 'success')
        return redirect(url_for('suppliers.index'))
        
    return render_template('suppliers/edit.html', supplier=supplier)

@suppliers_bp.route('/suppliers/view/<int:id>')
@login_required
def view(id):
    supplier = Supplier.query.get_or_404(id)
    purchases = Purchase.query.filter_by(supplier_id=id).order_by(Purchase.purchase_date.desc()).all()
    return render_template('suppliers/view.html', supplier=supplier, purchases=purchases)

@suppliers_bp.route('/suppliers/delete/<int:id>', methods=['POST'])
@login_required
def delete(id):
    if not current_user.is_admin():
        flash('Unauthorized! Only Administrators can delete suppliers.', 'danger')
        return redirect(url_for('suppliers.index'))
        
    supplier = Supplier.query.get_or_404(id)
    
    # Check if there are active purchases or medicines associated with this supplier
    if supplier.medicines or supplier.purchases:
        flash(f"Cannot delete supplier '{supplier.name}' as they are referenced in inventory/purchases. Clean up related references first.", 'danger')
    else:
        log = ActivityLog(
            user_id=current_user.id,
            action="Delete Supplier",
            details=f"Deleted supplier record for '{supplier.name}'."
        )
        db.session.add(log)
        db.session.delete(supplier)
        db.session.commit()
        flash('Supplier deleted successfully.', 'success')
        
    return redirect(url_for('suppliers.index'))
