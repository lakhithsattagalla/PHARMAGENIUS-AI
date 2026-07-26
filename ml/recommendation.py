from models import db
from models.models import Customer, Sale, SaleItem, Medicine, Category
from sqlalchemy import func

def get_medicine_recommendations(customer_id):
    """
    Generate recommendations for a customer:
    1. Refills: Items bought multiple times (regular chronic refills).
    2. Discover: Top-selling items in categories they have bought from, excluding items they already bought.
    """
    customer = Customer.query.get(customer_id)
    if not customer:
        return {'refills': [], 'discover': []}
        
    # Get all sale items for this customer
    customer_sales_items = db.session.query(
        SaleItem.medicine_id,
        func.count(SaleItem.id).label('purchase_count'),
        func.max(Sale.sale_date).label('last_purchase')
    ).join(Sale, Sale.id == SaleItem.sale_id)\
     .filter(Sale.customer_id == customer_id)\
     .group_by(SaleItem.medicine_id).all()
     
    purchased_med_ids = [item[0] for item in customer_sales_items]
    
    # 1. Refills recommendation (bought more than once)
    refills_med_ids = [item[0] for item in customer_sales_items if item[1] >= 2]
    refills = Medicine.query.filter(Medicine.id.in_(refills_med_ids)).all() if refills_med_ids else []
    
    # 2. Discover recommendation (categories they buy, but medicines they haven't bought yet)
    # Find customer's categories
    if purchased_med_ids:
        customer_categories_query = db.session.query(Medicine.category_id)\
            .filter(Medicine.id.in_(purchased_med_ids))\
            .distinct().all()
        customer_category_ids = [c[0] for c in customer_categories_query]
    else:
        customer_category_ids = []
        
    if not customer_category_ids:
        # If no history, suggest top selling medicines overall
        popular_meds = db.session.query(
            SaleItem.medicine_id,
            func.sum(SaleItem.quantity).label('total_qty')
        ).group_by(SaleItem.medicine_id)\
         .order_by(func.sum(SaleItem.quantity).desc())\
         .limit(5).all()
         
        popular_med_ids = [m[0] for m in popular_meds]
        discover = Medicine.query.filter(Medicine.id.in_(popular_med_ids)).all() if popular_med_ids else Medicine.query.limit(5).all()
    else:
        # Find popular medicines in their categories that they haven't bought
        discover_query = db.session.query(
            Medicine.id,
            func.sum(SaleItem.quantity).label('sales_volume')
        ).join(SaleItem, SaleItem.medicine_id == Medicine.id)\
         .filter(Medicine.category_id.in_(customer_category_ids))\
         .filter(~Medicine.id.in_(purchased_med_ids))\
         .group_by(Medicine.id)\
         .order_by(func.sum(SaleItem.quantity).desc())\
         .limit(5).all()
         
        discover_med_ids = [m[0] for m in discover_query]
        
        if discover_med_ids:
            discover = Medicine.query.filter(Medicine.id.in_(discover_med_ids)).all()
        else:
            # fallback to top selling overall that they haven't bought
            fallback_query = db.session.query(
                Medicine.id,
                func.sum(SaleItem.quantity).label('sales_volume')
            ).join(SaleItem, SaleItem.medicine_id == Medicine.id)\
             .filter(~Medicine.id.in_(purchased_med_ids))\
             .group_by(Medicine.id)\
             .order_by(func.sum(SaleItem.quantity).desc())\
             .limit(5).all()
            fallback_ids = [m[0] for m in fallback_query]
            discover = Medicine.query.filter(Medicine.id.in_(fallback_ids)).all() if fallback_ids else []
            
    return {
        'refills': refills,
        'discover': discover
    }
