import os
from flask import Blueprint, render_template, flash, redirect, url_for, request, current_app
from flask_login import current_user, login_user, logout_user, login_required
from werkzeug.utils import secure_filename
from urllib.parse import urlparse
import requests

from app import db
from app.models import User, Category, Transaction
from app.forms import LoginForm, RegistrationForm, TransactionForm, CategoryForm
from sqlalchemy import func
import uuid

bp = Blueprint('main', __name__)

@bp.route('/')
@bp.route('/index')
@login_required
def index():
    # Баланс
    total_income = db.session.query(func.sum(Transaction.amount)).join(Category).filter(
        Transaction.user_id == current_user.id, Category.type == 'income'
    ).scalar() or 0.0

    total_expense = db.session.query(func.sum(Transaction.amount)).join(Category).filter(
        Transaction.user_id == current_user.id, Category.type == 'expense'
    ).scalar() or 0.0

    balance = total_income - total_expense

    # Конвертация через внешний API
    usd_balance = None
    eur_balance = None
    try:
        response = requests.get('https://open.er-api.com/v6/latest/RUB')
        if response.status_code == 200:
            data = response.json()
            if 'rates' in data:
                usd_balance = balance * data['rates'].get('USD', 0)
                eur_balance = balance * data['rates'].get('EUR', 0)
    except Exception as e:
        pass # Игнорируем ошибки сети

    transactions = Transaction.query.filter_by(user_id=current_user.id).order_by(Transaction.date.desc()).limit(5).all()

    return render_template('index.html', title='Главная', balance=balance,
                           usd_balance=usd_balance, eur_balance=eur_balance,
                           transactions=transactions)

@bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user is None or not user.check_password(form.password.data):
            flash('Неверное имя пользователя или пароль', 'danger')
            return redirect(url_for('main.login'))
        login_user(user, remember=form.remember_me.data)
        next_page = request.args.get('next')
        if not next_page or urlparse(next_page).netloc != '':
            next_page = url_for('main.index')
        return redirect(next_page)
    return render_template('login.html', title='Вход', form=form)

@bp.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('main.index'))

@bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))
    form = RegistrationForm()
    if form.validate_on_submit():
        user = User(username=form.username.data, email=form.email.data)
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        
        # Добавляем базовые категории
        default_categories = [
            Category(name='Продукты', type='expense', user_id=user.id),
            Category(name='Транспорт', type='expense', user_id=user.id),
            Category(name='Зарплата', type='income', user_id=user.id)
        ]
        db.session.bulk_save_objects(default_categories)
        db.session.commit()

        flash('Поздравляем, вы зарегистрированы!', 'success')
        return redirect(url_for('main.login'))
    return render_template('register.html', title='Регистрация', form=form)

@bp.route('/transactions', methods=['GET', 'POST'])
@login_required
def transactions():
    form = TransactionForm()
    categories = Category.query.filter((Category.user_id == current_user.id) | (Category.user_id == None)).all()
    form.category_id.choices = [(c.id, f"{c.name} ({'Доход' if c.type=='income' else 'Расход'})") for c in categories]

    if form.validate_on_submit():
        image_path = None
        if form.image.data:
            filename = secure_filename(form.image.data.filename)
            unique_filename = str(uuid.uuid4()) + "_" + filename
            filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], unique_filename)
            form.image.data.save(filepath)
            image_path = unique_filename
        
        transaction = Transaction(
            amount=form.amount.data,
            category_id=form.category_id.data,
            description=form.description.data,
            image_path=image_path,
            author=current_user
        )
        db.session.add(transaction)
        db.session.commit()
        flash('Транзакция добавлена!', 'success')
        return redirect(url_for('main.transactions'))
    
    page = request.args.get('page', 1, type=int)
    transactions = Transaction.query.filter_by(user_id=current_user.id).order_by(Transaction.date.desc()).paginate(page=page, per_page=10, error_out=False)
    
    return render_template('transactions.html', title='Транзакции', form=form, transactions=transactions.items, pagination=transactions)

@bp.route('/transaction/<int:id>/delete', methods=['POST'])
@login_required
def delete_transaction(id):
    transaction = Transaction.query.get_or_404(id)
    if transaction.author != current_user:
        flash('Нет доступа.', 'danger')
        return redirect(url_for('main.transactions'))
    
    if transaction.image_path:
        filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], transaction.image_path)
        if os.path.exists(filepath):
            os.remove(filepath)
            
    db.session.delete(transaction)
    db.session.commit()
    flash('Транзакция удалена.', 'success')
    return redirect(url_for('main.transactions'))

@bp.route('/categories', methods=['GET', 'POST'])
@login_required
def categories():
    form = CategoryForm()
    if form.validate_on_submit():
        category = Category(name=form.name.data, type=form.type.data, user_id=current_user.id)
        db.session.add(category)
        db.session.commit()
        flash('Категория добавлена!', 'success')
        return redirect(url_for('main.categories'))
    
    categories = Category.query.filter_by(user_id=current_user.id).all()
    return render_template('categories.html', title='Категории', form=form, categories=categories)
