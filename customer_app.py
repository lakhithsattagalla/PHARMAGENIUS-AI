import os
import sys
from flask import Flask, render_template, request, jsonify, redirect, url_for, session
from models import db
from models.models import Category, Medicine, Customer, OnlineOrder, OnlineOrderItem
from datetime import datetime

app = Flask(__name__, template_folder='templates/customer')
app.secret_key = 'customer_online_portal_secure_key'

# Point to the exact SQLite database file in the pharmacy management root directory
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = f"sqlite:///{os.path.join(BASE_DIR, 'database.db')}"
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

# SQLite Dynamic Columns Migration Check
with app.app_context():
    try:
        from sqlalchemy import text
        # Attempt to add columns if they do not exist
        try:
            db.session.execute(text("ALTER TABLE online_orders ADD COLUMN feedback_rating INTEGER"))
            db.session.commit()
            print("Successfully added column feedback_rating to online_orders table.")
        except Exception as e:
            db.session.rollback()
        
        try:
            db.session.execute(text("ALTER TABLE online_orders ADD COLUMN feedback_text TEXT"))
            db.session.commit()
            print("Successfully added column feedback_text to online_orders table.")
        except Exception as e:
            db.session.rollback()
    except Exception as e:
        print(f"Migration error: {e}")

@app.route('/')
def index():
    # Fetch categories alphabetically
    categories = Category.query.order_by(Category.name.asc()).all()
    
    # Exclude expired and zero stock from catalog, sort A to Z
    query = Medicine.query.filter(Medicine.stock_quantity > 0, Medicine.expiry_date >= datetime.utcnow().date())
    
    selected_cat = request.args.get('category')
    search_q = request.args.get('search')
    
    if selected_cat:
        cat_obj = Category.query.filter_by(name=selected_cat).first()
        if cat_obj:
            query = query.filter_by(category_id=cat_obj.id)
            
    if search_q:
        query = query.filter(Medicine.name.ilike(f"%{search_q}%"))
        
    medicines = query.order_by(Medicine.name.asc()).all()
    
    return render_template('index.html', 
                           categories=categories, 
                           medicines=medicines,
                           selected_cat=selected_cat,
                           search_q=search_q)

@app.route('/api/search')
def api_search():
    q = request.args.get('q', '')
    query = Medicine.query.filter(Medicine.stock_quantity > 0, Medicine.expiry_date >= datetime.utcnow().date())
    if q:
        query = query.filter(Medicine.name.ilike(f"%{q}%"))
    results = query.order_by(Medicine.name.asc()).limit(10).all()
    return jsonify([{
        'id': m.id,
        'name': m.name,
        'batch': m.batch_number,
        'price': m.selling_price,
        'stock': m.stock_quantity,
        'gst_tax': m.gst_tax
    } for m in results])

@app.route('/prescription-upload')
def prescription_upload():
    return render_template('prescription_rx.html')

@app.route('/membership')
def membership():
    return render_template('membership.html')

@app.route('/place-order', methods=['POST'])
def place_order():
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': 'Missing order payload'}), 400
            
        name = data.get('name')
        phone = data.get('phone')
        email = data.get('email')
        address = data.get('address')
        cart = data.get('cart', [])
        
        if not name or not phone or not address or not cart:
            return jsonify({'success': False, 'message': 'Please fill all required delivery details and add items to your cart.'}), 400
            
        # Verify and create order items
        total_amount = 0.0
        validated_items = []
        for item in cart:
            med_id = int(item['id'])
            qty = int(item['quantity'])
            
            med = Medicine.query.get(med_id)
            if not med or med.stock_quantity < qty or med.expiry_date < datetime.utcnow().date():
                return jsonify({'success': False, 'message': f"Item {item['name']} is either expired or out of stock."}), 400
                
            price = med.selling_price
            total_amount += price * qty
            validated_items.append((med.id, qty, price))
            
        # Save OnlineOrder
        order = OnlineOrder(
            customer_name=name,
            customer_phone=phone,
            customer_email=email,
            total_amount=round(total_amount, 2),
            status='Pending'
        )
        db.session.add(order)
        db.session.flush() # Generate order ID
        
        for med_id, qty, price in validated_items:
            o_item = OnlineOrderItem(
                order_id=order.id,
                medicine_id=med_id,
                quantity=qty,
                price=price
            )
            db.session.add(o_item)
            
        db.session.commit()
        return jsonify({'success': True, 'order_id': order.id})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f"Failed to submit order: {str(e)}"}), 500

@app.route('/order-success/<int:order_id>')
def order_success(order_id):
    order = OnlineOrder.query.get_or_404(order_id)
    return render_template('checkout_success.html', order=order)

@app.route('/api/submit-membership', methods=['POST'])
def submit_membership():
    try:
        data = request.get_json()
        name = data.get('name')
        phone = data.get('phone')
        email = data.get('email')
        m_type = data.get('membership_type', 'Regular')
        
        if not name or not phone:
            return jsonify({'success': False, 'message': 'Name and phone number are required.'}), 400
            
        # Check if customer exists in the system
        customer = Customer.query.filter_by(phone=phone).first()
        if not customer:
            customer = Customer(
                name=name,
                phone=phone,
                email=email,
                membership_type=m_type,
                loyalty_points=50 if m_type != 'Regular' else 10 # Bonus sign up points
            )
            db.session.add(customer)
        else:
            customer.name = name
            customer.email = email
            customer.membership_type = m_type
            
        # Set 1 year expiry
        from datetime import timedelta
        customer.membership_expiry = datetime.utcnow().date() + timedelta(days=365)
        
        db.session.commit()
        return jsonify({'success': True, 'message': f'Welcome to {m_type} plan! Your loyalty profile has been activated.'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/customer-care')
def customer_care():
    phone = request.args.get('phone', '').strip()
    orders = []
    if phone:
        orders = OnlineOrder.query.filter(OnlineOrder.customer_phone.like(f"%{phone}%")).order_by(OnlineOrder.order_date.desc()).all()
    return render_template('customer_care.html', phone=phone, orders=orders)

@app.route('/api/orders/<int:order_id>/received', methods=['POST'])
def order_received(order_id):
    try:
        order = OnlineOrder.query.get_or_404(order_id)
        if order.status not in ['Processed', 'Pending']:
            return jsonify({'success': False, 'message': f'Cannot confirm delivery for order in status: {order.status}'}), 400
        
        order.status = 'Received'
        db.session.commit()
        return jsonify({'success': True, 'message': 'Order marked as received successfully!'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/orders/<int:order_id>/feedback', methods=['POST'])
def order_feedback(order_id):
    try:
        order = OnlineOrder.query.get_or_404(order_id)
        if order.status != 'Received':
            return jsonify({'success': False, 'message': 'Feedback can only be submitted after marking the order as received.'}), 400
            
        data = request.get_json()
        rating = data.get('rating')
        comments = data.get('comments', '')
        
        if not rating or not (1 <= int(rating) <= 5):
            return jsonify({'success': False, 'message': 'Valid rating (1 to 5 stars) is required.'}), 400
            
        order.feedback_rating = int(rating)
        order.feedback_text = comments.strip()
        db.session.commit()
        return jsonify({'success': True, 'message': 'Thank you for your feedback!'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

if __name__ == '__main__':
    # Running customer portal on Port 5001
    app.run(host='0.0.0.0', port=5001, debug=True)
