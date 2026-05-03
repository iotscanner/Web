from flask import Blueprint, jsonify
from app.models import Transaction, Category
from flask_login import login_required, current_user

bp = Blueprint('api', __name__)

@bp.route('/transactions', methods=['GET'])
@login_required
def get_transactions():
    transactions = Transaction.query.filter_by(user_id=current_user.id).all()
    data = []
    for t in transactions:
        data.append({
            'id': t.id,
            'amount': t.amount,
            'date': t.date.isoformat(),
            'description': t.description,
            'category_id': t.category_id,
            'category_name': t.category_ref.name if t.category_ref else None,
            'image_path': t.image_path
        })
    return jsonify({'transactions': data})

@bp.route('/transactions/<int:id>', methods=['GET'])
@login_required
def get_transaction(id):
    t = Transaction.query.get_or_404(id)
    if t.user_id != current_user.id:
        return jsonify({'error': 'Unauthorized'}), 403
    return jsonify({
        'id': t.id,
        'amount': t.amount,
        'date': t.date.isoformat(),
        'description': t.description,
        'category_id': t.category_id,
        'category_name': t.category_ref.name if t.category_ref else None,
        'image_path': t.image_path
    })

@bp.route('/categories', methods=['GET'])
@login_required
def get_categories():
    categories = Category.query.filter((Category.user_id == current_user.id) | (Category.user_id == None)).all()
    data = [{'id': c.id, 'name': c.name, 'type': c.type} for c in categories]
    return jsonify({'categories': data})
