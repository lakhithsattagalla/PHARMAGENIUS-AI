import os
from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from datetime import datetime
from models import db
from models.models import Medicine, Category, Supplier, ActivityLog, InventoryLog

medicines_bp = Blueprint('medicines', __name__)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@medicines_bp.route('/medicines')
@login_required
def index():
    query = Medicine.query
    
    # Filters
    search = request.args.get('search')
    category_id = request.args.get('category_id')
    status = request.args.get('status') # 'low_stock', 'expired', 'normal'
    
    if search:
        query = query.filter(Medicine.name.ilike(f'%{search}%') | Medicine.batch_number.ilike(f'%{search}%'))
    if category_id:
        query = query.filter(Medicine.category_id == category_id)
        
    today = datetime.utcnow().date()
    if status == 'low_stock':
        query = query.filter(Medicine.stock_quantity <= Medicine.min_stock_level)
    elif status == 'expired':
        query = query.filter(Medicine.expiry_date < today)

    medicines = query.order_by(Medicine.name.asc()).all()
    categories = Category.query.order_by(Category.name.asc()).all()
    
    return render_template(
        'medicines/index.html',
        medicines=medicines,
        categories=categories,
        search=search,
        selected_category=category_id,
        selected_status=status
    )

@medicines_bp.route('/medicines/add', methods=['GET', 'POST'])
@login_required
def add():
    if request.method == 'POST':
        name = request.form.get('name')
        category_id = request.form.get('category_id')
        supplier_id = request.form.get('supplier_id')
        batch_number = request.form.get('batch_number')
        mfg_date_str = request.form.get('manufacturing_date')
        exp_date_str = request.form.get('expiry_date')
        purchase_price = float(request.form.get('purchase_price', 0))
        selling_price = float(request.form.get('selling_price', 0))
        stock_quantity = int(request.form.get('stock_quantity', 0))
        min_stock_level = int(request.form.get('min_stock_level', 10))
        gst_tax = float(request.form.get('gst_tax', 0))

        # Date parsing
        mfg_date = datetime.strptime(mfg_date_str, '%Y-%m-%d').date() if mfg_date_str else None
        exp_date = datetime.strptime(exp_date_str, '%Y-%m-%d').date()

        # Image upload
        image_file = request.files.get('image')
        image_path = None
        if image_file and allowed_file(image_file.filename):
            filename = secure_filename(image_file.filename)
            # Add timestamp to name to avoid duplication
            filename = f"{int(datetime.utcnow().timestamp())}_{filename}"
            upload_dir = current_app.config['MEDICINE_IMAGES_FOLDER']
            os.makedirs(upload_dir, exist_ok=True)
            image_path = os.path.join('medicines', filename)
            image_file.save(os.path.join(upload_dir, filename))

        medicine = Medicine(
            name=name,
            category_id=category_id,
            supplier_id=supplier_id if supplier_id else None,
            batch_number=batch_number,
            manufacturing_date=mfg_date,
            expiry_date=exp_date,
            purchase_price=purchase_price,
            selling_price=selling_price,
            stock_quantity=stock_quantity,
            min_stock_level=min_stock_level,
            gst_tax=gst_tax,
            image_path=image_path
        )
        db.session.add(medicine)
        db.session.flush() # get ID

        # Log initial inventory
        inv_log = InventoryLog(
            medicine_id=medicine.id,
            log_type='Manual Adjustment',
            quantity_changed=stock_quantity,
            remarks="Initial inventory insertion during medicine creation"
        )
        db.session.add(inv_log)

        # Log activity
        log = ActivityLog(
            user_id=current_user.id,
            action="Add Medicine",
            details=f"Medicine {name} (Batch: {batch_number}) added to inventory with stock: {stock_quantity}"
        )
        db.session.add(log)
        
        db.session.commit()
        flash('Medicine added successfully!', 'success')
        return redirect(url_for('medicines.index'))

    categories = Category.query.order_by(Category.name.asc()).all()
    suppliers = Supplier.query.order_by(Supplier.name.asc()).all()
    return render_template('medicines/add.html', categories=categories, suppliers=suppliers)

@medicines_bp.route('/medicines/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit(id):
    medicine = Medicine.query.get_or_404(id)
    if request.method == 'POST':
        medicine.name = request.form.get('name')
        medicine.category_id = request.form.get('category_id')
        supplier_id = request.form.get('supplier_id')
        medicine.supplier_id = supplier_id if supplier_id else None
        medicine.batch_number = request.form.get('batch_number')
        
        mfg_date_str = request.form.get('manufacturing_date')
        exp_date_str = request.form.get('expiry_date')
        medicine.manufacturing_date = datetime.strptime(mfg_date_str, '%Y-%m-%d').date() if mfg_date_str else None
        medicine.expiry_date = datetime.strptime(exp_date_str, '%Y-%m-%d').date()
        
        medicine.purchase_price = float(request.form.get('purchase_price', 0))
        medicine.selling_price = float(request.form.get('selling_price', 0))
        
        old_stock = medicine.stock_quantity
        new_stock = int(request.form.get('stock_quantity', 0))
        medicine.stock_quantity = new_stock
        medicine.min_stock_level = int(request.form.get('min_stock_level', 10))
        medicine.gst_tax = float(request.form.get('gst_tax', 0))

        # Check stock changes and log adjustments
        if old_stock != new_stock:
            diff = new_stock - old_stock
            inv_log = InventoryLog(
                medicine_id=medicine.id,
                log_type='Manual Adjustment',
                quantity_changed=diff,
                remarks=f"Manual inventory stock correction (From {old_stock} to {new_stock})"
            )
            db.session.add(inv_log)

        # Image upload replacement
        image_file = request.files.get('image')
        if image_file and allowed_file(image_file.filename):
            filename = secure_filename(image_file.filename)
            filename = f"{int(datetime.utcnow().timestamp())}_{filename}"
            upload_dir = current_app.config['MEDICINE_IMAGES_FOLDER']
            os.makedirs(upload_dir, exist_ok=True)
            
            # Delete old image if exists
            if medicine.image_path:
                old_full_path = os.path.join(current_app.config['UPLOAD_FOLDER'], medicine.image_path)
                if os.path.exists(old_full_path):
                    try:
                        os.remove(old_full_path)
                    except OSError:
                        pass
            
            medicine.image_path = os.path.join('medicines', filename)
            image_file.save(os.path.join(upload_dir, filename))

        log = ActivityLog(
            user_id=current_user.id,
            action="Edit Medicine",
            details=f"Medicine {medicine.name} (Batch: {medicine.batch_number}) edited details."
        )
        db.session.add(log)
        db.session.commit()
        flash('Medicine updated successfully!', 'success')
        return redirect(url_for('medicines.index'))

    categories = Category.query.order_by(Category.name.asc()).all()
    suppliers = Supplier.query.order_by(Supplier.name.asc()).all()
    return render_template('medicines/edit.html', medicine=medicine, categories=categories, suppliers=suppliers)

@medicines_bp.route('/medicines/delete/<int:id>', methods=['POST'])
@login_required
def delete(id):
    if not current_user.is_admin():
        flash('Unauthorized! Only Administrators can delete inventory items.', 'danger')
        return redirect(url_for('medicines.index'))
        
    medicine = Medicine.query.get_or_404(id)
    
    # Audit trail logs
    log = ActivityLog(
        user_id=current_user.id,
        action="Delete Medicine",
        details=f"Deleted medicine {medicine.name} (Batch: {medicine.batch_number}) from the database."
    )
    db.session.add(log)
    
    # Note: we might have SaleItems or PurchaseItems referring to this medicine.
    # To keep integrity, we could mark as inactive or delete if no sales history, 
    # but for simplicity in this project we delete and rely on db cascade,
    # or handle deletions by removing children first.
    # To prevent foreign key errors on SQLite, let's delete logs first:
    InventoryLog.query.filter_by(medicine_id=medicine.id).delete()
    
    # Delete image from disk
    if medicine.image_path:
        full_path = os.path.join(current_app.config['UPLOAD_FOLDER'], medicine.image_path)
        if os.path.exists(full_path):
            try:
                os.remove(full_path)
            except OSError:
                pass
                
    db.session.delete(medicine)
    db.session.commit()
    flash('Medicine deleted successfully.', 'success')
    return redirect(url_for('medicines.index'))


@medicines_bp.route('/categories', methods=['GET', 'POST'])
@login_required
def categories():
    if request.method == 'POST':
        name = request.form.get('name')
        description = request.form.get('description')
        
        # Check if already exists
        existing = Category.query.filter_by(name=name).first()
        if existing:
            flash(f"Category '{name}' already exists.", 'warning')
        else:
            cat = Category(name=name, description=description)
            db.session.add(cat)
            db.session.commit()
            
            # Log activity
            log = ActivityLog(
                user_id=current_user.id,
                action="Add Category",
                details=f"Added medicine category '{name}'."
            )
            db.session.add(log)
            db.session.commit()
            flash('Category created successfully!', 'success')
            
        return redirect(url_for('medicines.categories'))

    categories = Category.query.all()
    return render_template('medicines/categories.html', categories=categories)

@medicines_bp.route('/categories/delete/<int:id>', methods=['POST'])
@login_required
def delete_category(id):
    if not current_user.is_admin():
        flash('Unauthorized! Only Administrators can delete categories.', 'danger')
        return redirect(url_for('medicines.categories'))
        
    category = Category.query.get_or_404(id)
    # Check if category has medicines
    if category.medicines:
        flash(f"Cannot delete category '{category.name}' because it contains medicines. Please reassign those medicines first.", 'danger')
    else:
        log = ActivityLog(
            user_id=current_user.id,
            action="Delete Category",
            details=f"Deleted medicine category '{category.name}'."
        )
        db.session.add(log)
        db.session.delete(category)
        db.session.commit()
        flash('Category deleted successfully.', 'success')
        
    return redirect(url_for('medicines.categories'))
