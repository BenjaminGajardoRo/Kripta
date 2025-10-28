import os
from datetime import datetime, timedelta
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func, extract
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField
from wtforms.validators import DataRequired
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_bcrypt import Bcrypt
import decimal
import calendar

# --- Configuración de la Aplicación ---
app = Flask(__name__)
basedir = os.path.abspath(os.path.dirname(__file__))

# Base de datos
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'kripta_tattoo.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = 'kripta-tattoo-secret-key-super-segura'

db = SQLAlchemy(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = "Por favor, inicia sesión para acceder."

# --- Modelos de Base de Datos ---

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)

class Guest(db.Model):
    """ Tatuador invitado """
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    contract_type = db.Column(db.String(50), nullable=False, default='indefinido') # 'plazo fijo', 'indefinido'
    contract_end_date = db.Column(db.DateTime, nullable=True) # Fecha de fin para plazo fijo
    payment_model = db.Column(db.String(50), nullable=False, default='comision') # 'pago fijo', 'comision'
    payment_amount = db.Column(db.Numeric(10, 2), nullable=False, default=0) # Monto fijo o % de comisión (ej: 30.00 para 30%)
    
    tattoos = db.relationship('Tattoo', backref='guest', lazy=True, cascade="all, delete-orphan")
    supplies_purchased = db.relationship('Supply', backref='purchased_by', lazy=True)
    debts = db.relationship('Debt', backref='guest', lazy=True, cascade="all, delete-orphan")

    def to_dict(self):
        # Calcula el total de deudas NO PAGADAS
        total_unpaid_debt = db.session.query(func.sum(Debt.amount)).filter(
            Debt.guest_id == self.id,
            Debt.status == 'no pagada'
        ).scalar() or decimal.Decimal(0)

        return {
            "id": self.id,
            "name": self.name,
            "contract_type": self.contract_type,
            "contract_end_date": self.contract_end_date.strftime('%Y-%m-%d') if self.contract_end_date else None,
            "payment_model": self.payment_model,
            "payment_amount": float(self.payment_amount),
            "total_unpaid_debt": float(total_unpaid_debt)
        }

class Supply(db.Model):
    """ Insumos del estudio (ahora como registro de compras) """
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False) # Descripción de la compra (ej: "Tinta Negra 1oz x10")
    purchased_by_guest_id = db.Column(db.Integer, db.ForeignKey('guest.id'), nullable=True) # Null si lo compró el estudio
    cost = db.Column(db.Numeric(10, 2), nullable=False, default=0) # Costo unitario
    quantity = db.Column(db.Integer, nullable=False, default=1) # Cantidad comprada
    date_purchased = db.Column(db.DateTime, default=datetime.utcnow) # Fecha de la compra

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "purchased_by_guest_id": self.purchased_by_guest_id,
            "purchased_by_name": self.purchased_by.name if self.purchased_by else "Estudio",
            "cost": float(self.cost),
            "quantity": self.quantity,
            "date_purchased": self.date_purchased.strftime('%Y-%m-%d')
        }

class Event(db.Model):
    """ Eventos del estudio """
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=True)
    start_date = db.Column(db.DateTime, nullable=False)
    end_date = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "start_date": self.start_date.strftime('%Y-%m-%d'),
            "end_date": self.end_date.strftime('%Y-%m-%d') if self.end_date else ""
        }

class Tattoo(db.Model):
    """ Tatuajes realizados """
    id = db.Column(db.Integer, primary_key=True)
    guest_id = db.Column(db.Integer, db.ForeignKey('guest.id'), nullable=False)
    description = db.Column(db.String(255), nullable=True)
    price_charged = db.Column(db.Numeric(10, 2), nullable=False)
    studio_commission = db.Column(db.Numeric(10, 2), nullable=False, default=0) # Comisión calculada para el estudio
    date_done = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relación a la deuda que generó (un tatuaje genera una deuda)
    debt = db.relationship('Debt', backref='tattoo', lazy=True, cascade="all, delete-orphan", uselist=False)
    
    def to_dict(self):
        return {
            "id": self.id,
            "guest_id": self.guest_id,
            "guest_name": self.guest.name,
            "description": self.description,
            "price_charged": float(self.price_charged),
            "studio_commission": float(self.studio_commission),
            "date_done": self.date_done.strftime('%Y-%m-%d'),
            "payment_status": self.debt.status if self.debt else "N/A" # Mostrar estado de pago
        }

class Debt(db.Model):
    """ Deudas de los tatuadores (comisiones o pagos fijos) """
    id = db.Column(db.Integer, primary_key=True)
    guest_id = db.Column(db.Integer, db.ForeignKey('guest.id'), nullable=False)
    tattoo_id = db.Column(db.Integer, db.ForeignKey('tattoo.id'), nullable=True) # ID del tatuaje (si es por comisión)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    description = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(50), nullable=False, default='no pagada') # 'no pagada', 'pagada'
    date_created = db.Column(db.DateTime, default=datetime.utcnow)
    date_paid = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "guest_id": self.guest_id,
            "guest_name": self.guest.name,
            "tattoo_id": self.tattoo_id,
            "amount": float(self.amount),
            "description": self.description,
            "status": self.status,
            "date_created": self.date_created.strftime('%Y-%m-%d'),
            "date_paid": self.date_paid.strftime('%Y-%m-%d') if self.date_paid else None
        }


# --- Formularios de Login ---

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

class LoginForm(FlaskForm):
    username = StringField('Usuario', validators=[DataRequired()])
    password = PasswordField('Contraseña', validators=[DataRequired()])
    submit = SubmitField('Ingresar')

# --- Rutas de Autenticación ---

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('admin_stats'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user and bcrypt.check_password_hash(user.password, form.password.data):
            login_user(user)
            return redirect(request.args.get('next') or url_for('admin_stats'))
        else:
            flash('Login incorrecto. Verifica tu usuario y contraseña.', 'danger')
    return render_template('login.html', form=form)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# --- Rutas del Panel de Administración ---

@app.route('/')
@app.route('/admin')
@app.route('/admin/stats')
@login_required
def admin_stats():
    return render_template('dashboard_stats.html')

@app.route('/admin/guests')
@login_required
def admin_guests():
    return render_template('dashboard_guests.html')

@app.route('/admin/supplies')
@login_required
def admin_supplies():
    return render_template('dashboard_supplies.html')

@app.route('/admin/events')
@login_required
def admin_events():
    return render_template('dashboard_events.html')

@app.route('/admin/tattoos')
@login_required
def admin_tattoos():
    return render_template('dashboard_tattoos.html')

@app.route('/admin/debts')
@login_required
def admin_debts():
    return render_template('dashboard_debts.html')

@app.route('/admin/reports')
@login_required
def admin_reports():
    return render_template('dashboard_reports.html')


# --- API (Protegida) ---

# API: Estadísticas
@app.route('/admin/api/stats')
@login_required
def get_stats():
    total_guests = db.session.query(Guest.id).count()
    total_tattoos = db.session.query(Tattoo.id).count()
    
    # Ingresos totales del estudio (solo deudas pagadas)
    total_revenue_paid = db.session.query(func.sum(Debt.amount)).filter(Debt.status == 'pagada').scalar() or decimal.Decimal(0)
    
    # Deuda total pendiente
    total_debt_unpaid = db.session.query(func.sum(Debt.amount)).filter(Debt.status == 'no pagada').scalar() or decimal.Decimal(0)

    # Gasto total histórico en insumos
    total_supply_expense = db.session.query(func.sum(Supply.cost * Supply.quantity)).scalar() or decimal.Decimal(0)
    
    tattoos_per_guest = db.session.query(Guest.name, func.count(Tattoo.id).label('count')) \
        .outerjoin(Tattoo).group_by(Guest.id).order_by(func.count(Tattoo.id).desc()).all()
        
    revenue_per_guest = db.session.query(Guest.name, func.sum(Debt.amount).label('revenue')) \
        .outerjoin(Debt).filter(Debt.status == 'pagada').group_by(Guest.id).order_by(func.sum(Debt.amount).desc()).all()

    stats = {
        "total_guests": total_guests,
        "total_tattoos": total_tattoos,
        "total_revenue": float(total_revenue_paid),
        "total_unpaid_debt": float(total_debt_unpaid),
        "total_supply_expense": float(total_supply_expense), # Reemplaza low_stock
        "tattoos_per_guest": [{"name": name, "count": count} for name, count in tattoos_per_guest],
        "revenue_per_guest": [{"name": name, "revenue": float(revenue or 0)} for name, revenue in revenue_per_guest]
    }
    return jsonify(stats)

# API: Reportes
@app.route('/admin/api/reports/summary')
@login_required
def get_monthly_summary():
    """ Devuelve datos históricos agregados para los reportes, opcionalmente filtrados por fecha. """
    
    start_date_str = request.args.get('start_date')
    end_date_str = request.args.get('end_date')

    # 1. Ingresos Mensuales (deudas pagadas)
    paid_debts_q = db.session.query(
        func.sum(Debt.amount).label('total'),
        extract('year', Debt.date_paid).label('year'),
        extract('month', Debt.date_paid).label('month')
    ).filter(Debt.status == 'pagada', Debt.date_paid != None)
    
    # 2. Tatuajes por Mes
    tattoos_q = db.session.query(
        func.count(Tattoo.id).label('count'),
        extract('year', Tattoo.date_done).label('year'),
        extract('month', Tattoo.date_done).label('month')
    )

    # Aplicar filtros de fecha si existen
    if start_date_str:
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d')
        paid_debts_q = paid_debts_q.filter(Debt.date_paid >= start_date)
        tattoos_q = tattoos_q.filter(Tattoo.date_done >= start_date)
    if end_date_str:
        end_date = datetime.strptime(end_date_str, '%Y-%m-%d')
        # Añadimos 1 día al end_date para que incluya todo el día
        end_date_inclusive = end_date + timedelta(days=1)
        paid_debts_q = paid_debts_q.filter(Debt.date_paid < end_date_inclusive)
        tattoos_q = tattoos_q.filter(Tattoo.date_done < end_date_inclusive)

    # Finalizar queries
    paid_debts_data = paid_debts_q.group_by('year', 'month').order_by('year', 'month').all()
    tattoos_data = tattoos_q.group_by('year', 'month').order_by('year', 'month').all()


    # 3. Gasto total de insumos (filtrado por fecha)
    supply_total_q = db.session.query(func.sum(Supply.cost * Supply.quantity))
    
    # 4. Lista de compras de insumos (filtrado por fecha)
    supply_list_q = db.session.query(
        Supply, 
        Guest.name.label('guest_name')
    ).outerjoin(
        Guest, Supply.purchased_by_guest_id == Guest.id
    )

    # Aplicar filtros de fecha a las queries de insumos
    if start_date_str:
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d')
        supply_total_q = supply_total_q.filter(Supply.date_purchased >= start_date)
        supply_list_q = supply_list_q.filter(Supply.date_purchased >= start_date)
    if end_date_str:
        end_date = datetime.strptime(end_date_str, '%Y-%m-%d')
        end_date_inclusive = end_date + timedelta(days=1)
        supply_total_q = supply_total_q.filter(Supply.date_purchased < end_date_inclusive)
        supply_list_q = supply_list_q.filter(Supply.date_purchased < end_date_inclusive)

    # Finalizar queries de insumos
    filtered_supply_expense = float(supply_total_q.scalar() or 0)
    filtered_purchase_list_q = supply_list_q.order_by(Supply.date_purchased.desc()).all()
    
    filtered_purchase_list = [
        {
            "name": row.Supply.name,
            "purchaser": row.guest_name or "Estudio",
            "cost": float(row.Supply.cost),
            "quantity": row.Supply.quantity,
            "total_value": float(row.Supply.cost * row.Supply.quantity),
            "date_purchased": row.Supply.date_purchased.strftime('%Y-%m-%d')
        } for row in filtered_purchase_list_q
    ]

    # Formatear datos para Chart.js
    def format_label(y, m):
        # Mapeo de meses en español
        month_name_es = {
            1: "Ene", 2: "Feb", 3: "Mar", 4: "Abr", 5: "May", 6: "Jun",
            7: "Jul", 8: "Ago", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dic"
        }
        return f"{month_name_es[int(m)]} {int(y)}"

    income_data = {
        "labels": [format_label(row.year, row.month) for row in paid_debts_data],
        "data": [float(row.total) for row in paid_debts_data]
    }
    
    tattoos_data = {
        "labels": [format_label(row.year, row.month) for row in tattoos_data],
        "data": [row.count for row in tattoos_data]
    }
    
    return jsonify({
        "monthly_income": income_data,
        "monthly_tattoos": tattoos_data,
        "filtered_supply_expense": filtered_supply_expense,
        "filtered_purchase_list": filtered_purchase_list
    })


# API: Guests (Tatuadores)
@app.route('/admin/api/guests', methods=['GET'])
@login_required
def get_guests():
    guests = Guest.query.order_by(Guest.name).all()
    return jsonify([g.to_dict() for g in guests])

@app.route('/admin/api/guest/new', methods=['POST'])
@login_required
def create_guest():
    data = request.json
    contract_end_date = None
    if data.get('contract_type') == 'plazo fijo' and data.get('contract_end_date'):
        contract_end_date = datetime.strptime(data['contract_end_date'], '%Y-%m-%d')

    new_guest = Guest(
        name=data['name'],
        contract_type=data['contract_type'],
        contract_end_date=contract_end_date,
        payment_model=data['payment_model'],
        payment_amount=decimal.Decimal(data['payment_amount'])
    )
    db.session.add(new_guest)
    db.session.commit()
    return jsonify(new_guest.to_dict()), 201

@app.route('/admin/api/guest/edit/<int:id>', methods=['PUT'])
@login_required
def update_guest(id):
    guest = Guest.query.get_or_404(id)
    data = request.json
    
    guest.name = data['name']
    guest.contract_type = data['contract_type']
    guest.payment_model = data['payment_model']
    guest.payment_amount = decimal.Decimal(data['payment_amount'])
    
    if data.get('contract_type') == 'plazo fijo' and data.get('contract_end_date'):
        guest.contract_end_date = datetime.strptime(data['contract_end_date'], '%Y-%m-%d')
    else:
        guest.contract_end_date = None

    db.session.commit()
    return jsonify(guest.to_dict())

@app.route('/admin/api/guest/delete/<int:id>', methods=['DELETE'])
@login_required
def delete_guest(id):
    guest = Guest.query.get_or_404(id)
    db.session.delete(guest)
    db.session.commit()
    return jsonify({'message': 'Tatuador eliminado'})

# API: Supplies (Insumos / Compras)
@app.route('/admin/api/supplies', methods=['GET'])
@login_required
def get_supplies():
    supplies = Supply.query.order_by(Supply.date_purchased.desc()).all()
    return jsonify([s.to_dict() for s in supplies])

@app.route('/admin/api/supply/new', methods=['POST'])
@login_required
def create_supply():
    data = request.json
    new_supply = Supply(
        name=data['name'],
        purchased_by_guest_id=data.get('purchased_by_guest_id') if data.get('purchased_by_guest_id') else None,
        cost=decimal.Decimal(data['cost']),
        quantity=int(data['quantity']),
        date_purchased=datetime.strptime(data['date_purchased'], '%Y-%m-%d')
    )
    db.session.add(new_supply)
    db.session.commit()
    return jsonify(new_supply.to_dict()), 201

@app.route('/admin/api/supply/edit/<int:id>', methods=['PUT'])
@login_required
def update_supply(id):
    supply = Supply.query.get_or_404(id)
    data = request.json
    supply.name = data['name']
    supply.purchased_by_guest_id = data.get('purchased_by_guest_id') if data.get('purchased_by_guest_id') else None
    supply.cost = decimal.Decimal(data['cost'])
    supply.quantity = int(data['quantity'])
    supply.date_purchased = datetime.strptime(data['date_purchased'], '%Y-%m-%d')
    db.session.commit()
    return jsonify(supply.to_dict())

@app.route('/admin/api/supply/delete/<int:id>', methods=['DELETE'])
@login_required
def delete_supply(id):
    supply = Supply.query.get_or_404(id)
    db.session.delete(supply)
    db.session.commit()
    return jsonify({'message': 'Registro de compra eliminado'})

# API: Events
@app.route('/admin/api/events', methods=['GET'])
@login_required
def get_events():
    events = Event.query.order_by(Event.start_date.desc()).all()
    return jsonify([e.to_dict() for e in events])

@app.route('/admin/api/event/new', methods=['POST'])
@login_required
def create_event():
    data = request.json
    new_event = Event(
        name=data['name'],
        description=data.get('description'),
        start_date=datetime.strptime(data['start_date'], '%Y-%m-%d'),
        end_date=datetime.strptime(data['end_date'], '%Y-%m-%d') if data.get('end_date') else None
    )
    db.session.add(new_event)
    db.session.commit()
    return jsonify(new_event.to_dict()), 201

@app.route('/admin/api/event/edit/<int:id>', methods=['PUT'])
@login_required
def update_event(id):
    event = Event.query.get_or_404(id)
    data = request.json
    event.name = data['name']
    event.description = data.get('description')
    event.start_date = datetime.strptime(data['start_date'], '%Y-%m-%d')
    event.end_date = datetime.strptime(data['end_date'], '%Y-%m-%d') if data.get('end_date') else None
    db.session.commit()
    return jsonify(event.to_dict())

@app.route('/admin/api/event/delete/<int:id>', methods=['DELETE'])
@login_required
def delete_event(id):
    event = Event.query.get_or_404(id)
    db.session.delete(event)
    db.session.commit()
    return jsonify({'message': 'Evento eliminado'})

# API: Tattoos
@app.route('/admin/api/tattoos', methods=['GET'])
@login_required
def get_tattoos():
    tattoos = Tattoo.query.order_by(Tattoo.date_done.desc()).all()
    return jsonify([t.to_dict() for t in tattoos])

def calculate_commission(guest_id, price_charged):
    """ Calcula la comisión del estudio basado en el tatuador """
    guest = Guest.query.get(guest_id)
    price = decimal.Decimal(price_charged)
    commission = decimal.Decimal(0)
    
    if guest and guest.payment_model == 'comision':
        commission_percent = decimal.Decimal(guest.payment_amount) / decimal.Decimal(100)
        commission = price * commission_percent
        
    return commission.quantize(decimal.Decimal('0.01')) # Redondear a 2 decimales

@app.route('/admin/api/tattoo/new', methods=['POST'])
@login_required
def create_tattoo():
    data = request.json
    guest = Guest.query.get(data['guest_id'])
    if not guest:
        return jsonify({'message': 'Tatuador no encontrado'}), 404
            
    price_charged_dec = decimal.Decimal(data['price_charged'])
    commission = calculate_commission(data['guest_id'], price_charged_dec)
    
    new_tattoo = Tattoo(
        guest_id=data['guest_id'],
        description=data.get('description'),
        price_charged=price_charged_dec,
        studio_commission=commission,
        date_done=datetime.strptime(data['date_done'], '%Y-%m-%d')
    )
    db.session.add(new_tattoo)
    
    # Crear la deuda si es por comisión
    if guest.payment_model == 'comision' and commission > 0:
        debt_desc = data.get('description') or f"Tatuaje"
        new_debt = Debt(
            guest_id=guest.id,
            tattoo=new_tattoo, # Asociar directamente
            amount=commission,
            description=f"Comisión: {debt_desc[:50]}",
            status='no pagada',
            date_created=new_tattoo.date_done
        )
        db.session.add(new_debt)
    
    db.session.commit() # Guardar tatuaje y deuda
    return jsonify(new_tattoo.to_dict()), 201

@app.route('/admin/api/tattoo/edit/<int:id>', methods=['PUT'])
@login_required
def update_tattoo(id):
    tattoo = Tattoo.query.get_or_404(id)
    data = request.json
    
    guest = Guest.query.get(data['guest_id'])
    if not guest:
        return jsonify({'message': 'Tatuador no encontrado'}), 404
    
    price_charged_dec = decimal.Decimal(data['price_charged'])
    commission = calculate_commission(data['guest_id'], price_charged_dec)
    
    tattoo.guest_id = data['guest_id']
    tattoo.description = data.get('description')
    tattoo.price_charged = price_charged_dec
    tattoo.studio_commission = commission
    tattoo.date_done = datetime.strptime(data['date_done'], '%Y-%m-%d')
    
    # Actualizar deuda existente
    existing_debt = tattoo.debt # Acceder por relación
    
    if guest.payment_model == 'comision' and commission > 0:
        debt_desc = data.get('description') or f"Tatuaje #{tattoo.id}"
        if existing_debt:
            # Actualizar si la deuda no está pagada
            if existing_debt.status == 'no pagada':
                existing_debt.amount = commission
                existing_debt.guest_id = guest.id
                existing_debt.description = f"Comisión: {debt_desc[:50]}"
                existing_debt.date_created = tattoo.date_done
        else:
            # Crear nueva deuda si no existía
            new_debt = Debt(
                guest_id=guest.id,
                tattoo=tattoo,
                amount=commission,
                description=f"Comisión: {debt_desc[:50]}",
                status='no pagada',
                date_created=tattoo.date_done
            )
            db.session.add(new_debt)
    elif existing_debt and existing_debt.status == 'no pagada':
        # El modelo cambió a 'pago fijo' o comisión es 0, y la deuda no está pagada -> eliminarla
        db.session.delete(existing_debt)
    
    db.session.commit()
    return jsonify(tattoo.to_dict())

@app.route('/admin/api/tattoo/delete/<int:id>', methods=['DELETE'])
@login_required
def delete_tattoo(id):
    tattoo = Tattoo.query.get_or_404(id)
    # La deuda asociada se borra por cascade="all, delete-orphan"
    db.session.delete(tattoo)
    db.session.commit()
    return jsonify({'message': 'Tatuaje eliminado'})

# API: Debts (Deudas)
@app.route('/admin/api/debts', methods=['GET'])
@login_required
def get_debts():
    # Obtener deudas no pagadas primero, luego las pagadas
    debts = Debt.query.order_by(Debt.status.asc(), Debt.date_created.desc()).all()
    return jsonify([d.to_dict() for d in debts])

@app.route('/admin/api/debt/new_manual', methods=['POST'])
@login_required
def create_manual_debt():
    data = request.json
    guest = Guest.query.get(data['guest_id'])
    if not guest:
        return jsonify({'message': 'Tatuador no encontrado'}), 404
    
    new_debt = Debt(
        guest_id=guest.id,
        amount=decimal.Decimal(data['amount']),
        description=data['description'],
        status='no pagada',
        date_created=datetime.strptime(data['date_created'], '%Y-%m-%d')
    )
    db.session.add(new_debt)
    db.session.commit()
    return jsonify(new_debt.to_dict()), 201

@app.route('/admin/api/debt/toggle_status/<int:id>', methods=['PUT'])
@login_required
def toggle_debt_status(id):
    debt = Debt.query.get_or_404(id)
    if debt.status == 'no pagada':
        debt.status = 'pagada'
        debt.date_paid = datetime.utcnow()
    else:
        debt.status = 'no pagada'
        debt.date_paid = None
    db.session.commit()
    return jsonify(debt.to_dict())

@app.route('/admin/api/debt/delete/<int:id>', methods=['DELETE'])
@login_required
def delete_debt(id):
    debt = Debt.query.get_or_404(id)
    # Solo permitir borrar deudas manuales (sin tattoo_id) o que ya estén pagadas
    if debt.tattoo_id and debt.status == 'no pagada':
        return jsonify({'message': 'No se puede borrar una deuda de comisión no pagada. Edite o elimine el tatuaje asociado.'}), 400
            
    db.session.delete(debt)
    db.session.commit()
    return jsonify({'message': 'Deuda eliminada'})


# --- Comando para inicializar la DB ---
@app.cli.command('db_init')
def init_db_command():
    """ Crea la base de datos y un usuario admin inicial. """
    with app.app_context():
        db.drop_all()
        db.create_all()
        
        # Crear usuario admin
        hashed_password = bcrypt.generate_password_hash('admin123').decode('utf-8')
        admin_user = User(username='admin', password=hashed_password)
        db.session.add(admin_user)
        
        # Crear datos de ejemplo
        guest1 = Guest(
            name='Ana', 
            contract_type='indefinido', 
            payment_model='comision', 
            payment_amount=30.00 # 30%
        )
        guest2 = Guest(
            name='Bruno', 
            contract_type='plazo fijo', 
            contract_end_date=datetime(2025, 12, 31),
            payment_model='pago fijo', 
            payment_amount=500000.00 # 500.000 fijos
        )
        db.session.add_all([guest1, guest2])
        db.session.commit() # Commit para que los guests tengan IDs

        supply1 = Supply(name='Tinta Negra 1oz (x10)', purchased_by_guest_id=None, cost=15000, quantity=10, date_purchased=datetime(2025, 10, 1))
        supply2 = Supply(name='Agujas 3RL (x50)', purchased_by_guest_id=guest1.id, cost=500, quantity=50, date_purchased=datetime(2025, 10, 5))
        db.session.add_all([supply1, supply2])

        event1 = Event(name='Flash Day Verano', description='Tatuajes flash todo el día', start_date=datetime(2025, 12, 20))
        db.session.add(event1)
        db.session.commit() # Commit para que guest1.id esté disponible

        tattoo1 = Tattoo(
            guest_id=guest1.id,
            description='Rosa en la mano',
            price_charged=80000.00,
            studio_commission=calculate_commission(guest1.id, 80000.00), # 24000
            date_done=datetime(2025, 10, 20)
        )
        db.session.add(tattoo1) # Agregar tatuaje primero
        db.session.commit() # Commit para que tattoo1 tenga ID

        # Deuda por comisión de tattoo1
        if guest1.payment_model == 'comision' and tattoo1.studio_commission > 0:
            db.session.add(Debt(guest=guest1, tattoo=tattoo1, amount=tattoo1.studio_commission, description="Comisión: Rosa en la mano", status='no pagada', date_created=tattoo1.date_done))

        tattoo2 = Tattoo(
            guest_id=guest2.id,
            description='Serpiente en brazo',
            price_charged=150000.00,
            studio_commission=calculate_commission(guest2.id, 150000.00), # 0
            date_done=datetime(2025, 10, 21)
        )
        db.session.add(tattoo2)
        
        # Deuda por pago fijo de guest2 (manual)
        db.session.add(Debt(guest=guest2, amount=500000.00, description="Pago Fijo Octubre", status='pagada', date_created=datetime(2025, 10, 1), date_paid=datetime(2025, 10, 5)))
        
        db.session.commit()
        print("Base de datos inicializada con datos de ejemplo.")
        print("Usuario: admin")
        print("Contraseña: admin123")

if __name__ == '__main__':
    app.run(debug=True)

