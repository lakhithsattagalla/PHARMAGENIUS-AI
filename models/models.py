from datetime import datetime
from flask_login import UserMixin
from . import db

class User(db.Model, UserMixin):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default='Pharmacist', nullable=False)  # 'Admin' or 'Pharmacist'
    email = db.Column(db.String(100), nullable=True)
    full_name = db.Column(db.String(100), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    sales = db.relationship('Sale', backref='user', lazy=True)
    activities = db.relationship('ActivityLog', backref='user', lazy=True)

    def is_admin(self):
        return self.role == 'Admin'


class Category(db.Model):
    __tablename__ = 'categories'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.Text, nullable=True)

    # Relationships
    medicines = db.relationship('Medicine', backref='category', lazy=True)


class Supplier(db.Model):
    __tablename__ = 'suppliers'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    contact_name = db.Column(db.String(100), nullable=True)
    email = db.Column(db.String(100), nullable=True)
    phone = db.Column(db.String(20), nullable=True)
    address = db.Column(db.Text, nullable=True)

    # Relationships
    medicines = db.relationship('Medicine', backref='supplier', lazy=True)
    purchases = db.relationship('Purchase', backref='supplier', lazy=True)


class Medicine(db.Model):
    __tablename__ = 'medicines'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('categories.id'), nullable=False)
    supplier_id = db.Column(db.Integer, db.ForeignKey('suppliers.id'), nullable=True)
    batch_number = db.Column(db.String(50), nullable=False)
    manufacturing_date = db.Column(db.Date, nullable=True)
    expiry_date = db.Column(db.Date, nullable=False)
    purchase_price = db.Column(db.Float, nullable=False)
    selling_price = db.Column(db.Float, nullable=False)
    stock_quantity = db.Column(db.Integer, nullable=False, default=0)
    min_stock_level = db.Column(db.Integer, nullable=False, default=10)
    gst_tax = db.Column(db.Float, nullable=False, default=0.0) # GST percentage e.g. 18.0
    image_path = db.Column(db.String(255), nullable=True)

    # Relationships
    sale_items = db.relationship('SaleItem', backref='medicine', lazy=True)
    purchase_items = db.relationship('PurchaseItem', backref='medicine', lazy=True)
    inventory_logs = db.relationship('InventoryLog', backref='medicine', lazy=True)

    @property
    def is_low_stock(self):
        return self.stock_quantity <= self.min_stock_level

    @property
    def is_expired(self):
        return self.expiry_date < datetime.utcnow().date()


class Customer(db.Model):
    __tablename__ = 'customers'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), unique=True, nullable=True)
    email = db.Column(db.String(100), nullable=True)
    loyalty_points = db.Column(db.Integer, default=0, nullable=False)
    membership_type = db.Column(db.String(50), default='Regular', nullable=False)  # 'Regular', 'Silver', 'Gold'
    membership_expiry = db.Column(db.Date, nullable=True)

    # Relationships
    sales = db.relationship('Sale', backref='customer', lazy=True)

    @property
    def is_membership_active(self):
        if not self.membership_expiry or self.membership_type == 'Regular':
            return False
        return self.membership_expiry >= datetime.utcnow().date()


class Sale(db.Model):
    __tablename__ = 'sales'
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey('customers.id'), nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    sale_date = db.Column(db.DateTime, default=datetime.utcnow)
    total_amount = db.Column(db.Float, nullable=False) # Total before tax, discount
    tax_amount = db.Column(db.Float, nullable=False) # Total tax
    discount_amount = db.Column(db.Float, nullable=False, default=0.0)
    net_amount = db.Column(db.Float, nullable=False) # Total to pay
    payment_mode = db.Column(db.String(50), default='Cash', nullable=False) # Cash, Card, UPI

    # Relationships
    items = db.relationship('SaleItem', backref='sale', cascade="all, delete-orphan", lazy=True)


class SaleItem(db.Model):
    __tablename__ = 'sale_items'
    id = db.Column(db.Integer, primary_key=True)
    sale_id = db.Column(db.Integer, db.ForeignKey('sales.id'), nullable=False)
    medicine_id = db.Column(db.Integer, db.ForeignKey('medicines.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Float, nullable=False) # price of item at time of sale
    tax_amount = db.Column(db.Float, nullable=False)
    subtotal = db.Column(db.Float, nullable=False) # (price * qty) + tax - discount


class Purchase(db.Model):
    __tablename__ = 'purchases'
    id = db.Column(db.Integer, primary_key=True)
    supplier_id = db.Column(db.Integer, db.ForeignKey('suppliers.id'), nullable=False)
    purchase_date = db.Column(db.DateTime, default=datetime.utcnow)
    total_amount = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(50), default='Completed', nullable=False) # Pending, Completed, Cancelled

    # Relationships
    items = db.relationship('PurchaseItem', backref='purchase', cascade="all, delete-orphan", lazy=True)


class PurchaseItem(db.Model):
    __tablename__ = 'purchase_items'
    id = db.Column(db.Integer, primary_key=True)
    purchase_id = db.Column(db.Integer, db.ForeignKey('purchases.id'), nullable=False)
    medicine_id = db.Column(db.Integer, db.ForeignKey('medicines.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    purchase_price = db.Column(db.Float, nullable=False)


class InventoryLog(db.Model):
    __tablename__ = 'inventory_logs'
    id = db.Column(db.Integer, primary_key=True)
    medicine_id = db.Column(db.Integer, db.ForeignKey('medicines.id'), nullable=False)
    log_type = db.Column(db.String(50), nullable=False) # 'Sale', 'Purchase', 'Manual Adjustment', 'Expiry'
    quantity_changed = db.Column(db.Integer, nullable=False) # Negative for sales/expiry, positive for purchases
    log_date = db.Column(db.DateTime, default=datetime.utcnow)
    remarks = db.Column(db.String(255), nullable=True)


class ActivityLog(db.Model):
    __tablename__ = 'activity_logs'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True) # null for system actions
    action = db.Column(db.String(100), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    details = db.Column(db.Text, nullable=True)


class OnlineOrder(db.Model):
    __tablename__ = 'online_orders'
    id = db.Column(db.Integer, primary_key=True)
    customer_name = db.Column(db.String(100), nullable=False)
    customer_phone = db.Column(db.String(20), nullable=True)
    customer_email = db.Column(db.String(100), nullable=True)
    order_date = db.Column(db.DateTime, default=datetime.utcnow)
    total_amount = db.Column(db.Float, nullable=False, default=0.0)
    status = db.Column(db.String(50), default='Pending', nullable=False) # 'Pending', 'Processed', 'Received', 'Cancelled'
    prescription_path = db.Column(db.String(255), nullable=True)
    feedback_rating = db.Column(db.Integer, nullable=True)
    feedback_text = db.Column(db.Text, nullable=True)

    items = db.relationship('OnlineOrderItem', backref='order', cascade="all, delete-orphan", lazy=True)


class OnlineOrderItem(db.Model):
    __tablename__ = 'online_order_items'
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('online_orders.id'), nullable=False)
    medicine_id = db.Column(db.Integer, db.ForeignKey('medicines.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    price = db.Column(db.Float, nullable=False)

    # Relationships
    medicine = db.relationship('Medicine', lazy=True)
