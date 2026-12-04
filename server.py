# librerias y recursos de la app
from flask import Flask, render_template, redirect, url_for, session, flash, request
from flask_wtf import FlaskForm
from functools import wraps
from wtforms import StringField, PasswordField, BooleanField, SubmitField, DecimalField, SelectField, TextAreaField
from wtforms.validators import DataRequired, Email, EqualTo, Length, InputRequired, NumberRange, Optional

from werkzeug.security import generate_password_hash, check_password_hash

from flask_mysqldb import MySQL
from MySQLdb import IntegrityError
from dotenv import load_dotenv
import os
import uuid
from werkzeug.utils import secure_filename
from flask_wtf.file import FileField, FileRequired, FileAllowed
from flask_wtf.csrf import CSRFProtect
from decimal import Decimal

load_dotenv()  # lee las variables del archivo .env

app = Flask(__name__)
# "or" en vez del valor por defecto de getenv: si APP_KEY existe pero está vacía,
# getenv devuelve '' y Flask se queda sin clave (sesiones y CSRF fallan)
app.secret_key = os.getenv('APP_KEY') or 'ClaveSecreta1234'

csrf = CSRFProtect(app)   # protege todos los POST (lo usa el botón de mostrar/ocultar)

app.config['UPLOAD_FOLDER'] = os.path.join(app.root_path, 'static', 'uploads', 'productos')
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024   # máximo 5 MB por envío
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)


# ---------- Conexión a MariaDB/MySQL (Flask-MySQLdb) ----------
app.config['MYSQL_HOST'] = os.getenv('MYSQL_HOST') or 'localhost'
app.config['MYSQL_USER'] = os.getenv('MYSQL_USER')
app.config['MYSQL_PASSWORD'] = os.getenv('MYSQL_PASSWORD')
app.config['MYSQL_DB'] = os.getenv('MYSQL_DATABASE')
app.config['MYSQL_UNIX_SOCKET'] = os.getenv('MYSQL_UNIX_SOCKET') or None
app.config['MYSQL_CURSORCLASS'] = 'DictCursor'   # las filas llegan como diccionarios

database = MySQL(app)

#validar sesión
def validar_sesion(f):
    @wraps(f)
    def funcion_decoradora(*args, **kwargs):
        if 'usuario' not in session:
            flash('Debes iniciar sesión para acceder a esta página.', 'info')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return funcion_decoradora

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


class PerfilForm(FlaskForm):
    nombre = StringField('Nombre', validators=[DataRequired()])
    apellido = StringField('Apellido', validators=[DataRequired()])
    numero = StringField('Número de teléfono', validators=[DataRequired()])
    submit = SubmitField('Guardar cambios')

class ProductoForm(FlaskForm):
    nombre = StringField('Nombre', validators=[DataRequired(), Length(max=150)])
    descripcion = TextAreaField('Descripción', validators=[DataRequired()])
    precio_compra = DecimalField('Precio de compra', places=2,
                                 validators=[InputRequired(), NumberRange(min=0)])
    precio_venta = DecimalField('Precio de venta', places=2,
                                validators=[InputRequired(), NumberRange(min=0)])
    categoria_id = SelectField('Categoría', coerce=int)
    imagen = FileField('Imagen del producto', validators=[
        FileRequired(message='Selecciona una imagen'),
        FileAllowed(['jpg', 'jpeg', 'png', 'webp'], 'Solo se permiten imágenes JPG, JPEG, PNG o WEBP')])
    disponible = BooleanField('Disponible', default=True)
    submit = SubmitField('Guardar producto')
    
    
def admin_required(f):
    @wraps(f)
    def decorada(*arg, **kwargs):
        if not session.get('usuario'):
            flash('Inicia sesion para continuar.', 'danger')
            return redirect(url_for('login'))
        if session.get('rol') != 'admin':
            flash('fuera chusma', 'danger')
            return redirect(url_for('index'))
        return f(*arg, **kwargs)
    return decorada

    
# ---------- Rutas ----------

@app.route ('/admin/productos', methods=['GET', 'POST'])
@admin_required
def productos_formulario():
    form = ProductoForm()
    # Obtener las categorías de la base de datos para el SelectField
    cur = database.connection.cursor()
    cur.execute("SELECT id, nombre FROM categorias ORDER BY nombre")
    form.categoria_id.choices = [(c['id'], c['nombre']) for c in cur.fetchall()]
     
    if form.validate_on_submit():
        cur.execute(
            "INSERT INTO productos (nombre, descripcion, precio_compra, precio_venta, categoria_id, disponible) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (form.nombre.data.strip(), form.descripcion.data or None, form.precio_compra.data, form.precio_venta.data, form.categoria_id.data, form.disponible.data)
        )
        database.connection.commit()
        cur.close()
        flash('Producto creado exitosamente.', 'success')
        return redirect(url_for('productos_formulario'))  # Redirigir a la misma página para crear otro producto
    
    cur.close()
    return render_template('productos_formulario.html', form=form)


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
        cur.execute("SELECT id, password, rol FROM usuarios WHERE correo = %s", (correo,))
        usuario = cur.fetchone()
        cur.close()

        if usuario and check_password_hash(usuario['password'], form.password.data):
            session.clear()
            session['usuario'] = usuario['id']   # guardamos el id del usuario
            session['rol'] = usuario['rol'] if usuario.get('rol') else 'user'  # guardamos el rol del usuario, por defecto 'user'
            session.permanent = form.recordar.data
            return redirect(url_for('index')) 

        # mismo mensaje si falla el correo o la contraseña, a propósito
        flash('Correo o contraseña incorrectos.', 'danger')
    return render_template('login.html', form=form)


@app.route('/perfil', methods=['GET', 'POST'])
def perfil():
    @validar_sesion
    def perfil():
        if not session.get('usuario'):
            return redirect(url_for('login'))

    form = PerfilForm()

    if form.validate_on_submit():
        cur = database.connection.cursor()
        cur.execute(
            "UPDATE usuarios SET nombre = %s, apellido = %s, numero = %s WHERE id = %s",
            (form.nombre.data.strip(), form.apellido.data.strip(),
             form.numero.data.strip(), session['usuario'])
        )
        database.connection.commit()
        cur.close()
        flash('Datos actualizados.', 'success')
        return redirect(url_for('perfil'))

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

    if not form.is_submitted():   # primera vez que se abre: rellenar con los datos guardados
        form.nombre.data = usuario['nombre']
        form.apellido.data = usuario['apellido']
        form.numero.data = usuario['numero']

    return render_template('perfil.html', form=form, usuario=usuario)


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/admin/productos/lista')
@admin_required
def productos_admin():
    cur = database.connection.cursor()
    cur.execute(
        "SELECT p.id, p.nombre, p.imagen, p.precio_compra, p.precio_venta, p.disponible, "
        "p.fecha_ultima_edicion, c.nombre AS categoria "
        "FROM productos p JOIN categorias c ON c.id = p.categoria_id "
        "ORDER BY p.id DESC"
    )
    productos = cur.fetchall()
    cur.close()
    return render_template('productos_admin.html', productos=productos)


@app.route('/admin/productos/<int:producto_id>/disponible', methods=['POST'])
@admin_required
def producto_alternar(producto_id):
    cur = database.connection.cursor()
    cur.execute("UPDATE productos SET disponible = NOT disponible WHERE id = %s", (producto_id,))
    database.connection.commit()
    cur.close()
    return redirect(url_for('productos_admin'))


@app.route('/catalogo')
@app.route('/catalogo/<int:categoria_id>')
def catalogo(categoria_id=None):
    cur = database.connection.cursor()
    cur.execute("SELECT id, nombre FROM categorias ORDER BY id")
    categorias = cur.fetchall()

    consulta = (
        "SELECT p.id, p.nombre, p.descripcion, p.precio_venta, p.imagen, c.nombre AS categoria "
        "FROM productos p JOIN categorias c ON c.id = p.categoria_id "
        "WHERE p.disponible = 1"
    )
    if categoria_id:
        cur.execute(consulta + " AND p.categoria_id = %s ORDER BY p.nombre", (categoria_id,))
    else:
        cur.execute(consulta + " ORDER BY c.id, p.nombre")
    productos = cur.fetchall()
    cur.close()



    return render_template('catalogo.html', categorias=categorias,
                           productos=productos, categoria_id=categoria_id)
    
    

# ---------- CARRITO DE COMPRAS ----------

@app.context_processor
def carrito_contexto():
    carrito = session.get('carrito', {})
    cantidad = sum(carrito.values())
    return {'cantidad_carrito': cantidad}


# Agregar producto al carrito
@app.route('/carrito/agregar/<int:producto_id>', methods=['POST'])
def agregar_carrito(producto_id):

    cur = database.connection.cursor()
    cur.execute(
        "SELECT id, nombre, disponible FROM productos WHERE id = %s",
        (producto_id,)
    )
    producto = cur.fetchone()
    cur.close()

    if not producto or not producto['disponible']:
        flash('Este producto no está disponible.', 'warning')
        return redirect(url_for('catalogo'))

    carrito = session.get('carrito', {})
    producto_id = str(producto_id)

    carrito[producto_id] = carrito.get(producto_id, 0) + 1

    session['carrito'] = carrito
    session.modified = True

    flash('Producto agregado al carrito.', 'success')
    return redirect(url_for('catalogo'))


# Mostrar carrito
@app.route('/carrito')
def ver_carrito():

    carrito = session.get('carrito', {})
    productos_carrito = []
    total = Decimal('0.00')

    cur = database.connection.cursor()

    for producto_id, cantidad in carrito.items():

        cur.execute(
            "SELECT id, nombre, precio_venta, imagen, disponible "
            "FROM productos WHERE id = %s",
            (producto_id,)
        )

        producto = cur.fetchone()

        if producto and producto['disponible']:
            producto['cantidad'] = cantidad
            producto['subtotal'] = producto['precio_venta'] * cantidad

            productos_carrito.append(producto)
            total += producto['subtotal']

    cur.close()

    return render_template(
        'carrito.html',
        productos=productos_carrito,
        total=total
    )


# Actualizar cantidad
@app.route('/carrito/actualizar/<int:producto_id>', methods=['POST'])
def actualizar_carrito(producto_id):

    carrito = session.get('carrito', {})
    producto_id = str(producto_id)

    try:
        cantidad = int(request.form.get('cantidad', 1))
    except (ValueError, TypeError):
        cantidad = 1

    if producto_id in carrito:
        if cantidad > 0:
            carrito[producto_id] = min(cantidad, 99)
        else:
            carrito.pop(producto_id)

    session['carrito'] = carrito
    session.modified = True

    return redirect(url_for('ver_carrito'))


# Eliminar producto
@app.route('/carrito/eliminar/<int:producto_id>', methods=['POST'])
def eliminar_carrito(producto_id):

    carrito = session.get('carrito', {})
    carrito.pop(str(producto_id), None)

    session['carrito'] = carrito
    session.modified = True

    flash('Producto eliminado del carrito.', 'info')
    return redirect(url_for('ver_carrito'))



if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)