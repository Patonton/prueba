# librerias y recursos de la app
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, BooleanField, SubmitField
from wtforms.validators import DataRequired, Email, EqualTo, Length

from werkzeug.security import generate_password_hash, check_password_hash

from flask_mysqldb import MySQL
from MySQLdb import IntegrityError
from dotenv import load_dotenv
import os

load_dotenv()  # lee las variables del archivo .env

app = Flask(__name__)
# "or" en vez del valor por defecto de getenv: si APP_KEY existe pero está vacía,
# getenv devuelve '' y Flask se queda sin clave (sesiones y CSRF fallan)
app.secret_key = os.getenv('APP_KEY') or 'cambia estopor algo seguro'


# ---------- Conexión a MariaDB/MySQL (Flask-MySQLdb) ----------
app.config['MYSQL_HOST'] = os.getenv('MYSQL_HOST') or 'localhost'
app.config['MYSQL_USER'] = os.getenv('MYSQL_USER')
app.config['MYSQL_PASSWORD'] = os.getenv('MYSQL_PASSWORD')
app.config['MYSQL_DB'] = os.getenv('MYSQL_DATABASE')
app.config['MYSQL_UNIX_SOCKET'] = os.getenv('MYSQL_UNIX_SOCKET') or None
app.config['MYSQL_CURSORCLASS'] = 'DictCursor'   # las filas llegan como diccionarios

database = MySQL(app)


# ---------- Formularios (Flask-WTF) ----------
class RegistroForm(FlaskForm):
    nombre = StringField('Nombre', validators=[DataRequired()])
    apellido = StringField('Apellido', validators=[DataRequired()])
    numero = StringField('Número de teléfono', validators=[DataRequired()])
    correo = StringField('Correo electrónico', validators=[DataRequired(), Email()])
    password = PasswordField(
        'Contraseña',
        validators=[DataRequired(), Length(min=8, message='Mínimo 8 caracteres')]
    )
    confirmar_password = PasswordField(
        'Confirmar contraseña',
        validators=[DataRequired(), EqualTo('password', message='Las contraseñas no coinciden')]
    )
    terminos = BooleanField(
        'Acepto los términos y condiciones',
        validators=[DataRequired(message='Debes aceptar los términos')]
    )
    submit = SubmitField('Crear cuenta')


class LoginForm(FlaskForm):
    correo = StringField('Correo electrónico', validators=[DataRequired(), Email()])
    password = PasswordField('Contraseña', validators=[DataRequired()])
    recordar = BooleanField('Recordarme')
    submit = SubmitField('Iniciar sesión')


# ---------- Rutas ----------

@app.route('/')
def index():
    return render_template('index.html')


@app.route('/acercade')
def acercade():
    return render_template('acercade.html')


@app.route('/formulario', methods=['GET', 'POST'])
def formulario():
    form = RegistroForm()
    if form.validate_on_submit():
        correo = form.correo.data.strip().lower()
        password_hash = generate_password_hash(form.password.data)

        cur = database.connection.cursor()
        try:
            cur.execute(
                "INSERT INTO usuarios (nombre, apellido, numero, correo, password) "
                "VALUES (%s, %s, %s, %s, %s)",
                (form.nombre.data.strip(), form.apellido.data.strip(),
                 form.numero.data.strip(), correo, password_hash)
            )
            database.connection.commit()
        except IntegrityError as e:
            database.connection.rollback()
            # 1062 = valor duplicado (el UNIQUE del correo)
            if e.args[0] == 1062:
                flash('Ese correo ya está registrado.', 'danger')
                return render_template('formulario.html', form=form)
            raise
        finally:
            cur.close()

        flash('Cuenta creada. Ya puedes iniciar sesión.', 'success')
        return redirect(url_for('login'))
    return render_template('formulario.html', form=form)


@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        correo = form.correo.data.strip().lower()

        cur = database.connection.cursor()
        cur.execute("SELECT id, password FROM usuarios WHERE correo = %s", (correo,))
        usuario = cur.fetchone()
        cur.close()

        if usuario and check_password_hash(usuario['password'], form.password.data):
            session.clear()
            session['usuario'] = usuario['id']   # guardamos el id del usuario
            session.permanent = form.recordar.data
            return redirect(url_for('index'))

        # mismo mensaje si falla el correo o la contraseña, a propósito
        flash('Correo o contraseña incorrectos.', 'danger')
    return render_template('login.html', form=form)


@app.route('/perfil')
def perfil():
    if not session.get('usuario'):
        return redirect(url_for('login'))

    cur = database.connection.cursor()
    cur.execute(
        "SELECT id, nombre, apellido, numero, correo FROM usuarios WHERE id = %s",
        (session['usuario'],)
    )
    usuario = cur.fetchone()
    cur.close()

    if usuario is None:   # la sesión apunta a un usuario que ya no existe
        session.clear()
        return redirect(url_for('login'))

    return render_template('perfil.html', usuario=usuario)


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))


if __name__ == '__main__':
    app.run(debug=True)