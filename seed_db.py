import sys
import os
import random
from datetime import datetime, timedelta
from flask import Flask
from config import Config
from models import db
from models.models import User, Category, Supplier, Medicine, Customer, Sale, SaleItem, Purchase, PurchaseItem, InventoryLog, ActivityLog
from flask_bcrypt import Bcrypt

def seed_database():
    app = Flask(__name__)
    app.config.from_object(Config)
    db.init_app(app)
    bcrypt = Bcrypt(app)

    with app.app_context():
        # Drop and create tables
        db.drop_all()
        db.create_all()
        print("Database tables created.")

        # 1. Create Users
        admin_pass = bcrypt.generate_password_hash('181007').decode('utf-8')
        pharmacist_pass = bcrypt.generate_password_hash('pharm123').decode('utf-8')

        admin = User(username='bharath', password_hash=admin_pass, role='Admin', email='bharath@pharmacy.com', full_name='System Administrator')
        pharmacist = User(username='pharmacist', password_hash=pharmacist_pass, role='Pharmacist', email='pharmacist@pharmacy.com', full_name='Jane Doe')

        db.session.add(admin)
        db.session.add(pharmacist)
        db.session.commit()
        print("Users seeded: bharath/181007 (Admin), pharmacist/pharm123 (Pharmacist)")

        # 2. Create Categories
        categories_data = [
            ("Antibiotics", "Medicines used to treat bacterial infections."),
            ("Pain Relievers", "Analgesic and anti-inflammatory drugs."),
            ("Cardiovascular", "Medications for heart and blood vessel conditions."),
            ("Vitamins & Supplements", "Dietary supplements and vitamins."),
            ("Antidiabetics", "Blood glucose lowering agents."),
            ("Antihistamines", "Allergy treatment medications."),
            ("Gastrointestinal", "Stomach and digestive health drugs."),
            ("Cosmetics", "Skincare, personal care, and beauty products."),
            ("Contraceptives", "Birth control pills, emergency contraception, and barrier methods.")
        ]
        
        categories = {}
        for name, desc in categories_data:
            cat = Category(name=name, description=desc)
            db.session.add(cat)
            categories[name] = cat
        db.session.commit()
        print("Categories seeded.")

        # 3. Create Suppliers
        suppliers_data = [
            ("PharmaDistributors Inc.", "Alice Smith", "alice@pharmadist.com", "9876543211", "123 Healthcare Blvd, Chicago"),
            ("Global Health Logistics", "Bob Johnson", "sales@globalhealth.com", "9876543212", "456 Logistics Way, Boston"),
            ("Apex Biotech Ltd.", "Charlie Brown", "charlie@apexbiotech.com", "9876543213", "789 Research Dr, San Francisco"),
            ("Sunshine Pharma Care", "Diana Prince", "diana@sunshinepharma.com", "9876543214", "101 Wellness Ln, Miami")
        ]
        
        suppliers = []
        for name, contact, email, phone, addr in suppliers_data:
            sup = Supplier(name=name, contact_name=contact, email=email, phone=phone, address=addr)
            db.session.add(sup)
            suppliers.append(sup)
        db.session.commit()
        print("Suppliers seeded.")

        # 4. Create Customers
        today = datetime.utcnow().date()
        customers_data = [
            ("John Doe", "9876543210", "john.doe@gmail.com", 150, "Gold", today + timedelta(days=30)),
            ("Jane Smith", "8765432109", "jane.smith@yahoo.com", 50, "Silver", today - timedelta(days=10)),
            ("Alice Johnson", "7654321098", "alice.j@outlook.com", 320, "Gold", today + timedelta(days=15)),
            ("Robert Dow", "6543210987", "robert.dow@gmail.com", 10, "Regular", None),
            ("Emily Davis", "5432109876", "emily.davis@gmail.com", 85, "Regular", None)
        ]
        
        customers = []
        for name, phone, email, points, m_type, m_exp in customers_data:
            cust = Customer(
                name=name,
                phone=phone,
                email=email,
                loyalty_points=points,
                membership_type=m_type,
                membership_expiry=m_exp
            )
            db.session.add(cust)
            customers.append(cust)
        db.session.commit()
        print("Customers seeded.")

        today = datetime.utcnow().date()
        core_medicines = [
            ("Amoxicillin 500mg", "Antibiotics", 0, "AMX-001", today - timedelta(days=90), today + timedelta(days=270), 45.00, 55.00, 120, 10, 12.0),
            ("Azithromycin 250mg", "Antibiotics", 1, "AZT-102", today - timedelta(days=120), today + timedelta(days=240), 65.00, 78.00, 80, 15, 12.0),
            ("Paracetamol 650mg", "Pain Relievers", 0, "PAR-501", today - timedelta(days=180), today + timedelta(days=360), 12.00, 15.00, 500, 50, 5.0),
            ("Ibuprofen 400mg", "Pain Relievers", 2, "IBU-302", today - timedelta(days=60), today + timedelta(days=300), 15.00, 18.00, 250, 30, 5.0),
            ("Aspirin 81mg", "Pain Relievers", 3, "ASP-104", today - timedelta(days=150), today + timedelta(days=210), 8.00, 10.00, 15, 20, 5.0),
            ("Atorvastatin 10mg", "Cardiovascular", 1, "ATO-881", today - timedelta(days=200), today + timedelta(days=160), 30.00, 36.00, 150, 20, 18.0),
            ("Metoprolol 50mg", "Cardiovascular", 2, "MET-341", today - timedelta(days=100), today + timedelta(days=260), 25.00, 30.00, 90, 15, 18.0),
            ("Vitamin C 1000mg", "Vitamins & Supplements", 3, "VIT-011", today - timedelta(days=90), today + timedelta(days=450), 20.00, 25.00, 300, 25, 12.0),
            ("Vitamin D3 5000IU", "Vitamins & Supplements", 0, "VIT-022", today - timedelta(days=80), today - timedelta(days=10), 35.00, 42.00, 50, 15, 12.0),
            ("Metformin 500mg", "Antidiabetics", 1, "MET-002", today - timedelta(days=150), today + timedelta(days=300), 18.00, 22.00, 400, 40, 12.0),
            ("Glipizide 5mg", "Antidiabetics", 2, "GLI-901", today - timedelta(days=120), today + timedelta(days=180), 15.00, 18.00, 6, 10, 12.0),
            ("Cetirizine 10mg", "Antihistamines", 3, "CET-122", today - timedelta(days=110), today + timedelta(days=250), 10.00, 12.00, 180, 20, 5.0),
            ("Pantoprazole 40mg", "Gastrointestinal", 0, "PAN-809", today - timedelta(days=90), today + timedelta(days=270), 25.00, 30.00, 220, 20, 12.0),
            ("Amoxicillin 250mg Expired Capsule", "Antibiotics", 0, "EXP-AMX", today - timedelta(days=100), today - timedelta(days=15), 35.00, 42.00, 50, 10, 12.0),
            ("Paracetamol 500mg Expired Tablet", "Pain Relievers", 1, "EXP-PCM", today - timedelta(days=110), today - timedelta(days=20), 10.00, 12.00, 80, 20, 5.0),
            ("Atorvastatin 20mg Expired Tablet", "Cardiovascular", 2, "EXP-ATO", today - timedelta(days=120), today - timedelta(days=30), 40.00, 48.00, 30, 10, 12.0),
            ("Metformin 850mg Expired Tablet", "Antidiabetics", 3, "EXP-MET", today - timedelta(days=130), today - timedelta(days=25), 25.00, 30.00, 100, 15, 12.0),
            ("Cetirizine 5mg Expired Syrup", "Antihistamines", 0, "EXP-CET", today - timedelta(days=90), today - timedelta(days=10), 15.00, 18.00, 40, 10, 5.0),
            ("Pantoprazole 20mg Expired Tablet", "Gastrointestinal", 1, "EXP-PAN", today - timedelta(days=140), today - timedelta(days=40), 18.00, 22.00, 60, 12, 12.0),
            ("Sunscreen SPF 30 Expired Lotion", "Cosmetics", 2, "EXP-SUN", today - timedelta(days=180), today - timedelta(days=50), 120.00, 150.00, 20, 5, 18.0),
            ("Face Wash 150ml Expired Gel", "Cosmetics", 3, "EXP-FAC", today - timedelta(days=200), today - timedelta(days=60), 80.00, 100.00, 15, 5, 18.0),
            ("Vitamin C 500mg Expired Tablet", "Vitamins & Supplements", 0, "EXP-VIT", today - timedelta(days=150), today - timedelta(days=35), 15.00, 18.00, 120, 25, 12.0),
            ("Azithromycin 500mg Expired Tablet", "Antibiotics", 1, "EXP-AZI", today - timedelta(days=160), today - timedelta(days=45), 90.00, 110.00, 25, 8, 12.0)
        ]

        med_templates = {
            "Antibiotics": [
                "Amoxicillin", "Azithromycin", "Ciprofloxacin", "Doxycycline", "Cephalexin", 
                "Clindamycin", "Erythromycin", "Levofloxacin", "Penicillin", "Metronidazole", 
                "Clarithromycin", "Minocycline", "Cefuroxime", "Linezolid", "Moxifloxacin", 
                "Cefdinir", "Trimethoprim", "Sulfamethoxazole", "Nitrofurantoin"
            ],
            "Pain Relievers": [
                "Paracetamol", "Ibuprofen", "Aspirin", "Naproxen", "Tramadol", 
                "Diclofenac", "Celecoxib", "Meloxicam", "Ketorolac", "Acetaminophen", 
                "Morphine", "Codeine", "Fentanyl", "Oxycodone", "Buprenorphine", "Gabapentin"
            ],
            "Cardiovascular": [
                "Atorvastatin", "Metoprolol", "Amlodipine", "Lisinopril", "Losartan", 
                "Simvastatin", "Carvedilol", "Hydrochlorothiazide", "Furosemide", "Valsartan", 
                "Spironolactone", "Clonidine", "Diltiazem", "Verapamil", "Propranolol", "Nifedipine"
            ],
            "Vitamins & Supplements": [
                "Vitamin C", "Vitamin D3", "Zinc", "Omega 3 Fish Oil", "Calcium", 
                "Vitamin B12", "Iron", "Magnesium", "Multivitamin", "Folic Acid", 
                "Vitamin E", "Biotin", "Potassium", "Coenzyme Q10", "Probiotics", "Melatonin"
            ],
            "Antidiabetics": [
                "Metformin", "Glipizide", "Sitagliptin", "Insulin Glargine", "Glimepiride", 
                "Pioglitazone", "Glyburide", "Liraglutide", "Empagliflozin", "Dapagliflozin", 
                "Linagliptin", "Repaglinide", "Acarbose", "Canagliflozin"
            ],
            "Antihistamines": [
                "Cetirizine", "Loratadine", "Fexofenadine", "Diphenhydramine", "Levocetirizine", 
                "Desloratadine", "Promethazine", "Hydroxyzine", "Fluticasone", "Montelukast", 
                "Azelastine", "Cyproheptadine", "Chlorpheniramine"
            ],
            "Gastrointestinal": [
                "Pantoprazole", "Omeprazole", "Loperamide", "Ranitidine", "Famotidine", 
                "Esomeprazole", "Lansoprazole", "Metoclopramide", "Ondansetron", "Dicyclomine", 
                "Simethicone", "Psyllium Husk", "Senna", "Bisacodyl", "Sucralfate"
            ],
            "Cosmetics": [
                "Moisturizing Cream", "Sunscreen SPF 50", "Face Wash", "Lip Balm", "Anti-Aging Serum",
                "Shampoo", "Conditioner", "Aloe Vera Gel", "Body Lotion", "Micellar Water",
                "Eye Cream", "Cleansing Balm", "Sunscreen SPF 30", "Facial Scrub", "Hair Serum"
            ],
            "Contraceptives": [
                "Levonorgestrel", "Ethinyl Estradiol", "Medroxyprogesterone", "Desogestrel", 
                "Norethindrone", "Copper IUD", "Emergency Contraceptive Pill", "Oral Contraceptive Pill",
                "Hormonal Contraceptive Patch", "Vaginal Ring", "Male Latex Barrier", "Female Barrier"
            ]
        }

        medicines_data = list(core_medicines)
        seen_names = {m[0] for m in core_medicines}
        strengths = ["5mg", "10mg", "25mg", "50mg", "100mg", "250mg", "500mg", "650mg"]
        forms = ["Tablet", "Capsule", "Syrup", "Suspension"]
        gst_rates = [5.0, 12.0, 18.0]
        categories_keys = list(med_templates.keys())
        
        random.seed(42)
        attempts = 0
        while len(medicines_data) < 300 and attempts < 2000:
            attempts += 1
            cat_name = random.choice(categories_keys)
            base_name = random.choice(med_templates[cat_name])
            
            if cat_name == "Cosmetics":
                c_strengths = ["50ml", "100ml", "150ml", "200ml", "50g", "100g"]
                c_forms = ["Cream", "Gel", "Lotion", "Serum", "Wash"]
                strg = random.choice(c_strengths)
                form = random.choice(c_forms)
                
                # Realistic Cosmetics Pricing
                p_price = round(random.uniform(80.0, 250.0), 2)
                s_price = round(p_price * random.uniform(1.20, 1.35), 2)
            elif cat_name == "Contraceptives":
                contra_strengths = ["0.15mg", "0.75mg", "1.5mg", "150mg", "Pack of 3", "Pack of 10"]
                contra_forms = ["Tablet", "Injection", "Patch", "Ring", "Barrier"]
                strg = random.choice(contra_strengths)
                form = random.choice(contra_forms)
                
                # Realistic Contraceptives Pricing
                p_price = round(random.uniform(40.0, 110.0), 2)
                s_price = round(p_price * random.uniform(1.15, 1.25), 2)
            else:
                strg = random.choice(strengths)
                form = random.choice(forms)
                
                # Realistic Medicine Pricing
                if cat_name == "Antibiotics":
                    p_price = round(random.uniform(35.0, 95.0), 2)
                elif cat_name == "Cardiovascular":
                    p_price = round(random.uniform(25.0, 75.0), 2)
                elif cat_name == "Antidiabetics":
                    p_price = round(random.uniform(18.0, 55.0), 2)
                elif cat_name == "Pain Relievers":
                    p_price = round(random.uniform(8.0, 30.0), 2)
                elif cat_name == "Vitamins & Supplements":
                    p_price = round(random.uniform(15.0, 65.0), 2)
                else: # Antihistamines, Gastrointestinal, etc.
                    p_price = round(random.uniform(10.0, 45.0), 2)
                    
                s_price = round(p_price * random.uniform(1.15, 1.25), 2)
            
            med_name = f"{base_name} {strg} {form}"
            if med_name in seen_names:
                continue
            seen_names.add(med_name)
            
            batch = f"{base_name[:3].upper()}-{random.randint(100, 999)}"
            mfg_days_ago = random.randint(30, 200)
            exp_days_ahead = random.randint(120, 600)
            mfg = today - timedelta(days=mfg_days_ago)
            exp = today + timedelta(days=exp_days_ahead)
            
            # Realism: small 2% chance of generating an expired batch
            if random.random() < 0.02:
                exp = today - timedelta(days=random.randint(5, 30))
                
            qty = random.randint(5, 450)
            min_stock = random.randint(10, 40)
            tax = random.choice(gst_rates)
            sup_idx = random.randint(0, 3)
            
            medicines_data.append((med_name, cat_name, sup_idx, batch, mfg, exp, p_price, s_price, qty, min_stock, tax))

        medicines = []
        for name, cat_name, sup_index, batch, mfg, exp, p_price, s_price, qty, min_stock, tax in medicines_data:
            med = Medicine(
                name=name,
                category_id=categories[cat_name].id,
                supplier_id=suppliers[sup_index].id,
                batch_number=batch,
                manufacturing_date=mfg,
                expiry_date=exp,
                purchase_price=p_price,
                selling_price=s_price,
                stock_quantity=qty,
                min_stock_level=min_stock,
                gst_tax=tax,
                image_path=None
            )
            db.session.add(med)
            medicines.append(med)
        db.session.commit()
        print("Medicines seeded.")

        # 6. Generate 60 Days of Historical Sales & Purchases
        # This gives the system realistic data for analytics dashboards & machine learning models
        print("Simulating 60 days of transactional history...")
        start_date = datetime.utcnow() - timedelta(days=60)
        
        # We simulate purchases from suppliers every 10 days
        for i in range(0, 60, 10):
            p_date = start_date + timedelta(days=i, hours=random.randint(9, 11))
            # Pick a random supplier
            sup = random.choice(suppliers)
            purchase = Purchase(supplier_id=sup.id, purchase_date=p_date, total_amount=0.0, status='Completed')
            db.session.add(purchase)
            db.session.flush() # get purchase id

            p_total = 0.0
            # Purchase 3-5 random medicines
            for med in random.sample(medicines, k=random.randint(3, 5)):
                qty = random.randint(50, 150)
                subtotal = qty * med.purchase_price
                p_item = PurchaseItem(purchase_id=purchase.id, medicine_id=med.id, quantity=qty, purchase_price=med.purchase_price)
                db.session.add(p_item)
                p_total += subtotal
                
                # Log inventory
                inv_log = InventoryLog(
                    medicine_id=med.id,
                    log_type='Purchase',
                    quantity_changed=qty,
                    log_date=p_date,
                    remarks=f"Batch restock purchase from {sup.name}"
                )
                db.session.add(inv_log)

            purchase.total_amount = p_total
        
        # We simulate daily sales
        # Pharmacist handles the sales
        sales_pharmacist = User.query.filter_by(role='Pharmacist').first()
        sales_admin = User.query.filter_by(role='Admin').first()

        for day in range(60):
            current_day = start_date + timedelta(days=day)
            # 3 to 10 sales transactions per day
            num_sales = random.randint(3, 10)
            
            # Trend: slightly higher sales on weekends, and a general upward growth trend
            is_weekend = current_day.weekday() >= 5
            if is_weekend:
                num_sales += random.randint(2, 5)
            # Upward trend as time goes by
            num_sales += int(day / 15)

            for s in range(num_sales):
                s_time = current_day + timedelta(hours=random.randint(9, 20), minutes=random.randint(0, 59))
                cust = random.choice(customers + [None]) # some walk-in sales have no customer registered
                user = random.choice([sales_pharmacist, sales_admin])
                
                sale = Sale(
                    customer_id=cust.id if cust else None,
                    user_id=user.id,
                    sale_date=s_time,
                    total_amount=0.0,
                    tax_amount=0.0,
                    discount_amount=0.0,
                    net_amount=0.0,
                    payment_mode=random.choices(['Cash', 'Card', 'UPI'], weights=[50, 30, 20])[0]
                )
                db.session.add(sale)
                db.session.flush()

                s_gross = 0.0
                s_tax = 0.0
                # Choose 1 to 4 items in this cart
                cart_items = random.sample(medicines, k=random.randint(1, 4))
                for med in cart_items:
                    # Let's verify we don't sell expired medicines in the simulation unless it happened in the past
                    if med.is_expired and s_time.date() > med.expiry_date:
                        continue
                    
                    qty = random.randint(1, 6)
                    item_gross = qty * med.selling_price
                    item_tax = item_gross * (med.gst_tax / 100.0)
                    item_subtotal = item_gross + item_tax
                    
                    s_item = SaleItem(
                        sale_id=sale.id,
                        medicine_id=med.id,
                        quantity=qty,
                        price=med.selling_price,
                        tax_amount=item_tax,
                        subtotal=item_subtotal
                    )
                    db.session.add(s_item)
                    s_gross += item_gross
                    s_tax += item_tax

                    # Log inventory
                    inv_log = InventoryLog(
                        medicine_id=med.id,
                        log_type='Sale',
                        quantity_changed=-qty,
                        log_date=s_time,
                        remarks=f"Sold at POS (Invoice #{sale.id})"
                    )
                    db.session.add(inv_log)

                # Loyalty discount or random coupon discount
                discount = 0.0
                if cust and cust.loyalty_points > 100 and random.random() > 0.5:
                    discount = round(s_gross * 0.1, 2) # 10% off
                    cust.loyalty_points -= 100 # deduct points
                elif random.random() > 0.8:
                    discount = round(s_gross * 0.05, 2) # 5% promo

                sale.total_amount = round(s_gross, 2)
                sale.tax_amount = round(s_tax, 2)
                sale.discount_amount = discount
                sale.net_amount = round(s_gross + s_tax - discount, 2)
                
                # Add loyalty points to customer
                if cust:
                    cust.loyalty_points += int(sale.net_amount / 10)

        # 7. Add Activity Logs
        activities = [
            ("Database setup completed", "Initial seeding of categories, suppliers, medicines, and sample records."),
            ("System Admin login", "Admin logged in from local workstation."),
            ("Inventory count verification", "Pharmacist completed standard weekly inventory check-off.")
        ]
        for action, details in activities:
            log = ActivityLog(user_id=admin.id, action=action, details=details, timestamp=datetime.utcnow() - timedelta(days=1))
            db.session.add(log)
            
        db.session.commit()
        print("Transactional sales history and logs generated.")
        print("Database fully seeded successfully!")

if __name__ == '__main__':
    seed_database()
