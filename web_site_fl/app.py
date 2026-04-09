from flask import Flask, render_template, request, jsonify, redirect, url_for, session
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, date
import os
import smtplib
from email.message import EmailMessage
from dotenv import load_dotenv

# Carregar variáveis do .env
load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "chave-super-secreta-para-sessoes")

# Configurações do banco
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///appointments.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# Variáveis de e-mail
MAIL_USERNAME = os.getenv("MAIL_USERNAME")
MAIL_PASSWORD = os.getenv("MAIL_PASSWORD")
MAIL_RECEIVER = os.getenv("MAIL_RECEIVER")

# Credenciais admin
ADMIN_USER = os.getenv("ADMIN_USER")
ADMIN_PASS = os.getenv("ADMIN_PASS")

# ---------------- FUNÇÃO DE ENVIO DE EMAIL (ATUALIZADA) ---------------- #

def send_email(to, subject, content, is_html=False):
    msg = EmailMessage()
    msg["From"] = f"Flor de Lirio <{MAIL_USERNAME}>"
    msg["To"] = to
    msg["Subject"] = subject
    
    # Se is_html for True, envia como HTML, senão envia como texto simples
    if is_html:
        msg.add_alternative(content, subtype='html')
    else:
        msg.set_content(content)

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
            smtp.login(MAIL_USERNAME, MAIL_PASSWORD)
            smtp.send_message(msg)
        return True
    except Exception as e:
        print("Erro ao enviar email:", e)
        return False

# ---------------- MODELO DO BANCO ---------------- #

class Appointment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(100), nullable=False)
    date = db.Column(db.String(10), nullable=False)   # formato YYYY-MM-DD
    time = db.Column(db.String(5), nullable=False)    # formato HH:MM
    service = db.Column(db.String(50), nullable=True)
    price = db.Column(db.Float, nullable=True)        # PREÇO DA CITA

    __table_args__ = (
        db.UniqueConstraint('date', 'time', name='unique_date_time'),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "phone": self.phone,
            "email": self.email,
            "date": self.date,
            "time": self.time,
            "service": self.service,
            "price": self.price
        }

# ---------------- LOGIN ADMIN ---------------- #

def login_required(f):
    def wrapper(*args, **kwargs):
        if not session.get("admin_logged"):
            return redirect(url_for("admin_login"))
        return f(*args, **kwargs)
    wrapper.__name__ = f.__name__
    return wrapper

@app.route("/admin", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        user = request.form.get("username")
        password = request.form.get("password")

        if user == ADMIN_USER and password == ADMIN_PASS:
            session["admin_logged"] = True
            return redirect(url_for("admin_panel"))
        else:
            return render_template("admin_login.html", error="Credenciales incorrectas")

    return render_template("admin_login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("admin_login"))

# ---------------- PAINEL ADMIN ---------------- #

@app.route("/admin/panel")
@login_required
def admin_panel():
    filtro = request.args.get("filter", "all")

    query = Appointment.query

    today_str = date.today().strftime("%Y-%m-%d")
    month_prefix = date.today().strftime("%Y-%m")  # YYYY-MM

    if filtro == "today":
        query = query.filter(Appointment.date == today_str)
    elif filtro == "month":
        query = query.filter(Appointment.date.like(f"{month_prefix}%"))

    appointments = query.order_by(Appointment.date, Appointment.time).all()

    # Estatísticas
    total_appointments = len(appointments)
    total_revenue = sum(a.price or 0 for a in appointments)

    # Citas por serviço
    by_service = {}
    for a in appointments:
        key = a.service or "General"
        by_service[key] = by_service.get(key, 0) + 1

    # Dados para gráfico financeiro (por dia)
    revenue_by_date = {}
    for a in appointments:
        if a.price:
            revenue_by_date[a.date] = revenue_by_date.get(a.date, 0) + a.price

    chart_labels = list(revenue_by_date.keys())
    chart_values = [revenue_by_date[d] for d in chart_labels]

    return render_template(
        "admin_panel.html",
        appointments=appointments,
        total_appointments=total_appointments,
        total_revenue=total_revenue,
        by_service=by_service,
        chart_labels=chart_labels,
        chart_values=chart_values,
        current_filter=filtro
    )

@app.route("/admin/delete/<int:id>")
@login_required
def admin_delete(id):
    appt = Appointment.query.get(id)
    if appt:
        db.session.delete(appt)
        db.session.commit()
    return redirect(url_for("admin_panel"))

@app.route("/admin/edit/<int:id>", methods=["GET", "POST"])
@login_required
def admin_edit(id):
    appt = Appointment.query.get(id)
    if not appt:
        return redirect(url_for("admin_panel"))

    if request.method == "POST":
        appt.name = request.form["name"]
        appt.phone = request.form["phone"]
        appt.email = request.form["email"]
        appt.date = request.form["date"]
        appt.time = request.form["time"]
        appt.service = request.form["service"]
        price_str = request.form.get("price", "").strip()
        appt.price = float(price_str) if price_str else None

        db.session.commit()
        return redirect(url_for("admin_panel"))

    return render_template("admin_edit.html", appt=appt)

# ---------------- ROTAS PRINCIPAIS ---------------- #

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/availability', methods=['GET'])
def get_availability():
    date_str = request.args.get('date')
    if not date_str:
        return jsonify({"error": "Fecha requerida"}), 400

    appointments = Appointment.query.filter_by(date=date_str).all()
    booked_times = [appt.time for appt in appointments]

    return jsonify({"booked_times": booked_times})

@app.route('/api/book', methods=['POST'])
def book_appointment():
    data = request.json

    required_fields = ['name', 'phone', 'email', 'date', 'time']
    for field in required_fields:
        if not data.get(field):
            return jsonify({"error": f"Campo {field} es obligatorio"}), 400

    try:
        datetime.strptime(data['date'], "%Y-%m-%d")
        datetime.strptime(data['time'], "%H:%M")
    except ValueError:
        return jsonify({"error": "Formato de fecha u hora inválido"}), 400

    existing = Appointment.query.filter_by(date=data['date'], time=data['time']).first()
    if existing:
        return jsonify({"error": "Esa hora ya está reservada. Por favor elige otra."}), 409

    new_appt = Appointment(
        name=data['name'],
        phone=data['phone'],
        email=data['email'],
        date=data['date'],
        time=data['time'],
        service=data.get('service', 'General'),
        price=None  # preço será definido no painel admin
    )

    try:
        db.session.add(new_appt)
        db.session.commit()

        # ---------------- EMAIL PARA O CLIENTE ---------------- #
        html_client = render_template(
            'email_confirmacion.html', 
            nombre=new_appt.name, 
            fecha=new_appt.date, 
            hora=new_appt.time, 
            servicio=new_appt.service
        )
        send_email(new_appt.email, "Confirmación de tu cita - Flor de Lírio", html_client, is_html=True)

        # ---------------- EMAIL PARA A DONA (ADMIN) ---------------- #
        html_admin = render_template(
            'email_admin.html',
            nombre=new_appt.name,
            telefono=new_appt.phone,
            email=new_appt.email,
            fecha=new_appt.date,
            hora=new_appt.time,
            servicio=new_appt.service
        )
        send_email(MAIL_RECEIVER, "🔔 Nueva cita reservada", html_admin, is_html=True)

        return jsonify({"message": "Cita confirmada exitosamente!", "appointment": new_appt.to_dict()}), 201

    except Exception as e:
        db.session.rollback()
        print("Error:", e)
        return jsonify({"error": "Error interno del servidor"}), 500


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=os.getenv("DEBUG", "False") == "True")