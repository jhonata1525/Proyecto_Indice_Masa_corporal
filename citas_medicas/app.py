# ------------------------------------------------------------
# IMPORTS
# ------------------------------------------------------------
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from db import get_connection
import functools
import os

# ------------------------------------------------------------
# FLASK APP CONFIG
# ------------------------------------------------------------
app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET", "cambiame_ya")


# ------------------------------------------------------------
# HELPERS
# ------------------------------------------------------------
def login_required(f):
    @functools.wraps(f)
    def wrapped(*args, **kwargs):
        if not session.get("user"):
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return wrapped


def get_user_by_username(username):
    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT * FROM usuarios WHERE username=%s", (username,))
    user = cur.fetchone()
    cur.close()
    conn.close()
    return user


# ------------------------------------------------------------
# AUTH
# ------------------------------------------------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        user = get_user_by_username(username)

        if user and check_password_hash(user["password_hash"], password):
            session["user"] = {
                "id": user["id"],
                "username": user["username"],
                "role_id": user["role_id"],
                "nombre": user.get("nombre_completo")
            }
            flash("Has iniciado sesión", "success")
            return redirect(url_for("dashboard"))

        flash("Usuario o contraseña incorrecta", "danger")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Sesión cerrada", "info")
    return redirect(url_for("login"))


# ------------------------------------------------------------
# DASHBOARD
# ------------------------------------------------------------
@app.route("/")
@login_required
def dashboard():
    return render_template("dashboard.html")


# ------------------------------------------------------------
# PACIENTES CRUD
# ------------------------------------------------------------
@app.route("/pacientes")
@login_required
def pacientes():
    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT * FROM pacientes ORDER BY nombre")
    pacientes = cur.fetchall()
    cur.close()
    conn.close()
    return render_template("pacientes.html", pacientes=pacientes)


@app.route("/pacientes/nuevo", methods=["GET", "POST"])
@login_required
def paciente_nuevo():
    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    if request.method == "POST":
        nombre = request.form["nombre"]
        documento = request.form["documento"]
        fecha_nac = request.form.get("fecha_nacimiento")
        telefono = request.form["telefono"]
        email = request.form["email"]
        direccion = request.form["direccion"]

        # VALIDAR DOCUMENTO O EMAIL REPETIDO
        cur.execute("""
            SELECT * FROM pacientes 
            WHERE documento = %s OR email = %s
        """, (documento, email))

        existente = cur.fetchone()

        if existente:
            flash("Error: Ya existe un paciente con ese documento o correo.", "danger")
            return redirect(url_for("paciente_nuevo"))

        # Registrar si todo está bien
        cur.execute("""
            INSERT INTO pacientes (nombre, documento, fecha_nacimiento, telefono, email, direccion)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (nombre, documento, fecha_nac, telefono, email, direccion))

        conn.commit()
        flash("Paciente registrado correctamente", "success")
        return redirect(url_for("pacientes"))

    cur.close()
    conn.close()
    return render_template("paciente_form.html", paciente=None)



@app.route("/pacientes/editar/<int:id>", methods=["GET", "POST"])
@login_required
def paciente_editar(id):
    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    if request.method == "POST":
        nombre = request.form["nombre"]
        documento = request.form["documento"] or None
        fecha_nac = request.form.get("fecha_nacimiento") or None
        telefono = request.form["telefono"]
        email = request.form["email"]
        direccion = request.form["direccion"]

        cur.execute("""
            UPDATE pacientes SET nombre=%s, documento=%s, fecha_nacimiento=%s,
                                telefono=%s, email=%s, direccion=%s
            WHERE id=%s
        """, (nombre, documento, fecha_nac, telefono, email, direccion, id))

        conn.commit()
        flash("Paciente actualizado", "success")
        cur.close()
        conn.close()
        return redirect(url_for("pacientes"))

    cur.execute("SELECT * FROM pacientes WHERE id=%s", (id,))
    paciente = cur.fetchone()

    cur.close()
    conn.close()
    return render_template("paciente_form.html", paciente=paciente)


@app.route("/pacientes/borrar/<int:id>", methods=["POST"])
@login_required
def paciente_borrar(id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM pacientes WHERE id=%s", (id,))
    conn.commit()
    cur.close()
    conn.close()

    flash("Paciente eliminado", "warning")
    return redirect(url_for("pacientes"))


# ------------------------------------------------------------
# MEDICOS CRUD
# ------------------------------------------------------------
@app.route("/medicos")
@login_required
def medicos():
    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("""
        SELECT m.*, e.nombre as especialidad_nombre
        FROM medicos m
        JOIN especialidades e ON m.specialty_id = e.id
        ORDER BY m.nombre
    """)
    medicos = cur.fetchall()
    cur.close()
    conn.close()
    return render_template("medicos.html", medicos=medicos)


@app.route("/medicos/nuevo", methods=["GET", "POST"])
@login_required
def medico_nuevo():
    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    cur.execute("SELECT * FROM especialidades ORDER BY nombre")
    especialidades = cur.fetchall()

    if request.method == "POST":
        nombre = request.form["nombre"]
        licencia = request.form["numero_licencia"]
        specialty_id = request.form["specialty_id"]
        telefono = request.form["telefono"]
        email = request.form["email"]

        # VALIDAR LICENCIA REPETIDA
        cur.execute("""
            SELECT * FROM medicos WHERE numero_licencia = %s
        """, (licencia,))
        
        existente = cur.fetchone()
        if existente:
            flash("Error: Ya existe un médico con ese número de licencia.", "danger")
            return redirect(url_for("medico_nuevo"))

        cur.execute("""
            INSERT INTO medicos (nombre, numero_licencia, specialty_id, telefono, email)
            VALUES (%s,%s,%s,%s,%s)
        """, (nombre, licencia, specialty_id, telefono, email))

        conn.commit()
        flash("Médico creado correctamente", "success")
        return redirect(url_for("medicos"))

    cur.close()
    conn.close()
    return render_template("medico_form.html", especialidades=especialidades, medico=None)



@app.route("/medicos/editar/<int:id>", methods=["GET", "POST"])
@login_required
def medico_editar(id):
    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    cur.execute("SELECT * FROM especialidades ORDER BY nombre")
    especialidades = cur.fetchall()

    if request.method == "POST":
        nombre = request.form["nombre"]
        licencia = request.form.get("numero_licencia")
        specialty_id = request.form["specialty_id"]
        telefono = request.form.get("telefono")
        email = request.form.get("email")

        cur.execute("""
            UPDATE medicos
            SET nombre=%s, numero_licencia=%s, specialty_id=%s, telefono=%s, email=%s
            WHERE id=%s
        """, (nombre, licencia, specialty_id, telefono, email, id))

        conn.commit()
        flash("Médico actualizado", "success")
        cur.close()
        conn.close()
        return redirect(url_for("medicos"))

    cur.execute("SELECT * FROM medicos WHERE id=%s", (id,))
    medico = cur.fetchone()

    cur.close()
    conn.close()
    return render_template("medico_form.html", especialidades=especialidades, medico=medico)


@app.route("/medicos/borrar/<int:id>", methods=["POST"])
@login_required
def medico_borrar(id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM medicos WHERE id=%s", (id,))
    conn.commit()
    cur.close()
    conn.close()
    flash("Médico eliminado", "warning")
    return redirect(url_for("medicos"))


# ------------------------------------------------------------
# CITAS
# ------------------------------------------------------------
@app.route("/citas")
@login_required
def citas():
    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    cur.execute("""
        SELECT c.*, p.nombre as paciente_nombre, m.nombre as medico_nombre, e.nombre as especialidad
        FROM citas c
        JOIN pacientes p ON c.paciente_id = p.id
        JOIN medicos m ON c.medico_id = m.id
        JOIN especialidades e ON m.specialty_id = e.id
        ORDER BY c.fecha, c.hora
    """)

    citas = cur.fetchall()
    cur.close()
    conn.close()
    return render_template("citas.html", citas=citas)


@app.route("/citas/nueva", methods=["GET", "POST"])
@login_required
def cita_nueva():
    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    cur.execute("SELECT id, nombre FROM pacientes ORDER BY nombre")
    pacientes = cur.fetchall()

    cur.execute("""
        SELECT m.id, m.nombre, e.nombre as especialidad
        FROM medicos m
        JOIN especialidades e ON m.specialty_id = e.id
        ORDER BY m.nombre
    """)
    medicos = cur.fetchall()

    if request.method == "POST":
        paciente_id = request.form["paciente_id"]
        medico_id = request.form["medico_id"]
        fecha = request.form["fecha"]
        hora = request.form["hora"]
        motivo = request.form.get("motivo")

        # VALIDAR CITA DUPLICADA
        cur.execute("""
            SELECT * FROM citas 
            WHERE medico_id = %s AND fecha = %s AND hora = %s
        """, (medico_id, fecha, hora))

        existente = cur.fetchone()

        if existente:
            flash("Error: El médico ya tiene una cita programada en ese horario.", "danger")
            return redirect(url_for("cita_nueva"))

        # Insertar cita si todo está bien
        cur.execute("""
            INSERT INTO citas (paciente_id, medico_id, fecha, hora, motivo)
            VALUES (%s,%s,%s,%s,%s)
        """, (paciente_id, medico_id, fecha, hora, motivo))

        conn.commit()
        flash("Cita programada exitosamente", "success")
        return redirect(url_for("citas"))

    cur.close()
    conn.close()
    return render_template("cita_form.html", pacientes=pacientes, medicos=medicos, cita=None)



@app.route("/citas/cambiar_estado/<int:id>", methods=["POST"])
@login_required
def cita_cambiar_estado(id):
    nuevo_estado = request.form.get("estado")

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE citas SET estado=%s WHERE id=%s", (nuevo_estado, id))
    conn.commit()

    cur.close()
    conn.close()

    flash("Estado actualizado", "info")
    return redirect(url_for("citas"))


# ------------------------------------------------------------
# HISTORIAS CLÍNICAS
# ------------------------------------------------------------
@app.route("/historias/<int:patient_id>")
@login_required
def historias(patient_id):
    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    cur.execute("""
        SELECT h.*, m.nombre as medico_nombre
        FROM historias_clinicas h
        LEFT JOIN medicos m ON h.medico_id = m.id
        WHERE h.paciente_id=%s
        ORDER BY h.fecha DESC
    """, (patient_id,))
    historias = cur.fetchall()

    cur.execute("SELECT * FROM pacientes WHERE id=%s", (patient_id,))
    paciente = cur.fetchone()

    cur.close()
    conn.close()
    return render_template("historias.html", historias=historias, paciente=paciente)


@app.route("/historias/nueva/<int:patient_id>", methods=["GET", "POST"])
@login_required
def historia_nueva(patient_id):
    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    cur.execute("SELECT id, nombre FROM medicos ORDER BY nombre")
    medicos = cur.fetchall()

    if request.method == "POST":
        medico_id = request.form.get("medico_id") or None
        nota = request.form["nota"]
        tipo = request.form.get("tipo")

        cur.execute("""
            INSERT INTO historias_clinicas (paciente_id, medico_id, nota, tipo)
            VALUES (%s,%s,%s,%s)
        """, (patient_id, medico_id, nota, tipo))

        conn.commit()
        cur.close()
        conn.close()

        flash("Historia clínica registrada", "success")
        return redirect(url_for("historias", patient_id=patient_id))

    cur.close()
    conn.close()
    return render_template("historia_form.html", medicos=medicos, paciente_id=patient_id)


# ------------------------------------------------------------
# PLANES NUTRICIONALES (IMC)
# ------------------------------------------------------------
PLANES = {
    "bajo": {
        "desayuno": {
            "proteina": [
                {"nombre": "Huevos", "cantidad": "2 unidades"},
                {"nombre": "Queso fresco", "cantidad": "50 g"},
                {"nombre": "Yogur griego", "cantidad": "1 vaso"}
            ],
            "carbohidrato": [
                {"nombre": "Arepa", "cantidad": "1 unidad"},
                {"nombre": "Pan integral", "cantidad": "2 rebanadas"},
                {"nombre": "Avena", "cantidad": "1 taza cocida"}
            ],
            "grasas": [
                {"nombre": "Aguacate", "cantidad": "1/2 unidad"},
                {"nombre": "Frutos secos", "cantidad": "30 g"},
                {"nombre": "Mantequilla de maní", "cantidad": "1 cucharada"}
            ]
        },
        "almuerzo": {
            "proteina": [
                {"nombre": "Carne de res", "cantidad": "100 g"},
                {"nombre": "Pollo", "cantidad": "120 g"},
                {"nombre": "Lentejas", "cantidad": "1 taza cocida"}
            ],
            "carbohidrato": [
                {"nombre": "Arroz", "cantidad": "1 taza cocida"},
                {"nombre": "Pasta", "cantidad": "1 taza cocida"},
                {"nombre": "Papa", "cantidad": "1 unidad mediana"}
            ],
            "vegetales": [
                {"nombre": "Zanahoria", "cantidad": "1/2 taza"},
                {"nombre": "Brócoli", "cantidad": "1 taza"},
                {"nombre": "Remolacha", "cantidad": "1/2 taza"}
            ]
        },
        "cena": {
            "proteina": [
                {"nombre": "Huevos", "cantidad": "2 unidades"},
                {"nombre": "Tofu", "cantidad": "100 g"},
                {"nombre": "Sopa de lentejas", "cantidad": "1 taza"}
            ],
            "carbohidrato": [
                {"nombre": "Tortilla", "cantidad": "1 unidad"},
                {"nombre": "Pan integral", "cantidad": "2 rebanadas"},
                {"nombre": "Arepa", "cantidad": "1 unidad"}
            ],
            "bebida": [
                {"nombre": "Jugo natural", "cantidad": "1 vaso"},
                {"nombre": "Leche", "cantidad": "1 taza"},
                {"nombre": "Batido", "cantidad": "1 vaso"}
            ]
        }
    },

    "normal": {
        "desayuno": {
            "proteina": [
                {"nombre": "Huevos", "cantidad": "2 unidades"},
                {"nombre": "Tofu", "cantidad": "100 g"},
                {"nombre": "Queso fresco", "cantidad": "50 g"}
            ],
            "carbohidrato": [
                {"nombre": "Pan integral", "cantidad": "2 rebanadas"},
                {"nombre": "Arepa", "cantidad": "1 unidad"},
                {"nombre": "Tostada integral", "cantidad": "2 unidades"}
            ],
            "grasas": [
                {"nombre": "Aguacate", "cantidad": "1/2 unidad"},
                {"nombre": "Aceite de oliva", "cantidad": "1 cucharada"},
                {"nombre": "Frutos secos", "cantidad": "30 g"}
            ]
        },
        "almuerzo": {
            "proteina": [
                {"nombre": "Carne de res", "cantidad": "100 g"},
                {"nombre": "Pechuga de pollo", "cantidad": "120 g"},
                {"nombre": "Lentejas", "cantidad": "1 taza cocida"}
            ],
            "carbohidrato": [
                {"nombre": "Pasta", "cantidad": "1 taza cocida"},
                {"nombre": "Arroz", "cantidad": "1 taza cocida"},
                {"nombre": "Quinua", "cantidad": "1 taza cocida"}
            ],
            "vegetales": [
                {"nombre": "Ensalada verde", "cantidad": "1 taza"},
                {"nombre": "Brócoli", "cantidad": "1 taza"},
                {"nombre": "Zanahoria", "cantidad": "1/2 taza"}
            ]
        },
        "cena": {
            "proteina": [
                {"nombre": "Huevos", "cantidad": "2 unidades"},
                {"nombre": "Tofu", "cantidad": "100 g"},
                {"nombre": "Sopa de verduras", "cantidad": "1 taza"}
            ],
            "carbohidrato": [
                {"nombre": "Arepa", "cantidad": "1 unidad"},
                {"nombre": "Tortilla integral", "cantidad": "1 unidad"},
                {"nombre": "Pan de centeno", "cantidad": "2 rebanadas"}
            ],
            "bebida": [
                {"nombre": "Jugo natural", "cantidad": "1 vaso"},
                {"nombre": "Agua", "cantidad": "1 vaso"},
                {"nombre": "Yogur", "cantidad": "1 vaso"}
            ]
        }
    },

    "alto": {
        "desayuno": {
            "proteina": [
                {"nombre": "Claras de huevo", "cantidad": "3 unidades"},
                {"nombre": "Tofu", "cantidad": "100 g"},
                {"nombre": "Queso bajo en grasa", "cantidad": "30 g"}
            ],
            "carbohidrato": [
                {"nombre": "Avena", "cantidad": "1/2 taza"},
                {"nombre": "Pan integral", "cantidad": "2 rebanadas"},
                {"nombre": "Frutas", "cantidad": "1 taza"}
            ],
            "grasas": [
                {"nombre": "Aguacate (poco)", "cantidad": "1/4 unidad"},
                {"nombre": "Chía", "cantidad": "1 cucharada"},
                {"nombre": "Semillas", "cantidad": "1 cucharada"}
            ]
        },
        "almuerzo": {
            "proteina": [
                {"nombre": "Pechuga de pollo", "cantidad": "100 g"},
                {"nombre": "Pescado", "cantidad": "100 g"},
                {"nombre": "Lentejas", "cantidad": "1 taza cocida"}
            ],
            "carbohidrato": [
                {"nombre": "Arroz integral", "cantidad": "1/2 taza"},
                {"nombre": "Quinua", "cantidad": "1 taza"},
                {"nombre": "Vegetales cocidos", "cantidad": "1 taza"}
            ],
            "vegetales": [
                {"nombre": "Espinaca", "cantidad": "1 taza"},
                {"nombre": "Brócoli", "cantidad": "1 taza"},
                {"nombre": "Zanahoria", "cantidad": "1/2 taza"}
            ]
        },
        "cena": {
            "proteina": [
                {"nombre": "Sopa de verduras", "cantidad": "1 taza"},
                {"nombre": "Huevos cocidos", "cantidad": "2 unidades"},
                {"nombre": "Tofu", "cantidad": "100 g"}
            ],
            "carbohidrato": [
                {"nombre": "Tortilla integral", "cantidad": "1 unidad"},
                {"nombre": "Ensalada", "cantidad": "1 taza"},
                {"nombre": "Frutas", "cantidad": "1 taza"}
            ],
            "bebida": [
                {"nombre": "Agua", "cantidad": "1 vaso"},
                {"nombre": "Agua de limón sin azúcar", "cantidad": "1 vaso"},
                {"nombre": "Té verde", "cantidad": "1 taza"}
            ]
        }
    }
}


# ------------------------------------------------------------
# RUTA IMC (GUARDAR IMC POR PACIENTE)
# ------------------------------------------------------------
@app.route("/imc", methods=["GET", "POST"])
@login_required
def imc():
    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    cur.execute("SELECT id, nombre FROM pacientes ORDER BY nombre")
    pacientes = cur.fetchall()

    resultado = None
    plan = None

    if request.method == "POST":
        paciente_id = request.form["paciente_id"]
        peso = float(request.form["peso"])
        altura = float(request.form["altura"])
        tipo_comida = request.form["tipo_comida"]

        imc_valor = round(peso / (altura ** 2), 2)

        if imc_valor < 18.5:
            tipo = "bajo"
            recomendacion = "Subir de peso"
        elif imc_valor <= 25:
            tipo = "normal"
            recomendacion = "Mantener peso"
        else:
            tipo = "alto"
            recomendacion = "Bajar de peso"

        # Guardar en tabla
        cur.execute("""
            INSERT INTO imc_historial (paciente_id, peso, altura, imc, clasificacion)
            VALUES (%s, %s, %s, %s, %s)
        """, (paciente_id, peso, altura, imc_valor, tipo))
        conn.commit()

        # Obtener nombre paciente
        cur.execute("SELECT nombre FROM pacientes WHERE id=%s", (paciente_id,))
        nombre_paciente = cur.fetchone()["nombre"]

        plan = PLANES.get(tipo, {}).get(tipo_comida, {})

        resultado = {
            "paciente_id": paciente_id,
            "nombre_paciente": nombre_paciente,
            "peso": peso,
            "altura": altura,
            "imc": imc_valor,
            "tipo": tipo,
            "recomendacion": recomendacion,
            "tipo_comida": tipo_comida
        }

    cur.close()
    conn.close()

    return render_template("imc.html", pacientes=pacientes, resultado=resultado, plan=plan)


# ------------------------------------------------------------
# HISTORIAL IMC POR PACIENTE
# ------------------------------------------------------------
@app.route("/imc_historial/<int:paciente_id>")
@login_required
def imc_historial_paciente(paciente_id):
    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    # Paciente
    cur.execute("SELECT * FROM pacientes WHERE id=%s", (paciente_id,))
    paciente = cur.fetchone()

    # Historial
    cur.execute("""
        SELECT peso, altura, imc, clasificacion, fecha
        FROM imc_historial
        WHERE paciente_id = %s
        ORDER BY fecha ASC
    """, (paciente_id,))
    historial = cur.fetchall()

    cur.close()
    conn.close()

    labels = [str(h["fecha"]) for h in historial]
    imc_values = [float(h["imc"]) for h in historial]

    return render_template("imc_historial.html",
                           paciente=paciente,
                           historial=historial,
                           labels=labels,
                           imc_values=imc_values)


# ------------------------------------------------------------
# ACTIVIDAD FÍSICA — VERSIÓN A (FINAL)
# ------------------------------------------------------------
@app.route("/actividad", methods=["GET", "POST"])
@login_required
def actividad():
    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    # Obtener todos los pacientes
    cur.execute("SELECT id, nombre FROM pacientes ORDER BY nombre")
    pacientes = cur.fetchall()

    seleccionado = None
    imc = None
    plan = None
    semanal = []

    if request.method == "POST":
        paciente_id = request.form["paciente_id"]
        seleccionado = paciente_id

        # Obtener último IMC del paciente
        cur.execute("""
            SELECT imc, clasificacion, fecha
            FROM imc_historial
            WHERE paciente_id = %s
            ORDER BY fecha DESC
            LIMIT 1
        """, (paciente_id,))
        imc = cur.fetchone()

        PLAN_EJERCICIOS = {
            "bajo": {
                "titulo": "Ejercicios recomendados para subir de peso",
                "ejercicios": [
                    "Caminata ligera 20-30 min",
                    "Yoga suave",
                    "Rutina de fuerza con poco peso 3 veces a la semana",
                    "Sentadillas y estocadas sin peso"
                ]
            },
            "normal": {
                "titulo": "Ejercicios para mantener un buen estado físico",
                "ejercicios": [
                    "Cardio 30 min (caminar, trotar, bici)",
                    "Rutina de fuerza 3–4 veces por semana",
                    "Estiramientos diarios 10 min",
                    "Actividad recreativa (bailar, nadar)"
                ]
            },
            "alto": {
                "titulo": "Ejercicios recomendados para bajar de peso",
                "ejercicios": [
                    "Caminata rápida 40 min",
                    "Bici estática 20–30 min",
                    "Ejercicios sin impacto (elíptica, natación)",
                    "Circuitos suaves de fuerza 3 veces/semana"
                ]
            }
        }

        if imc:
            plan = PLAN_EJERCICIOS.get(imc["clasificacion"])
            semanal = [
                ("Lunes", "Caminata 30 minutos"),
                ("Martes", "Estiramientos + yoga 20 minutos"),
                ("Miércoles", "Bicicleta suave 25 minutos"),
                ("Jueves", "Fuerza ligera (sentadillas, brazos)"),
                ("Viernes", "Caminata larga 40 minutos"),
                ("Sábado", "Actividad libre"),
                ("Domingo", "Estiramientos 15 minutos")
            ]

    cur.close()
    conn.close()

    return render_template(
        "actividad.html",
        pacientes=pacientes,
        seleccionado=seleccionado,
        imc=imc,
        plan=plan,
        semanal=semanal
    )

# ------------------------------------------------------------
# INIT ADMIN
# ------------------------------------------------------------
@app.route("/init_admin")
def init_admin():
    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    cur.execute("SELECT COUNT(*) as c FROM usuarios")
    c = cur.fetchone()["c"]

    if c > 0:
        return "Usuarios ya existen"

    pw = generate_password_hash("admin123")

    cur.execute("SELECT id FROM roles WHERE nombre='admin'")
    row = cur.fetchone()
    role_id = row["id"] if row else 1

    cur.execute("""
        INSERT INTO usuarios (username, password_hash, nombre_completo, role_id)
        VALUES (%s,%s,%s,%s)
    """, ("admin", pw, "Administrador", role_id))

    conn.commit()
    cur.close()
    conn.close()

    return "Admin creado: usuario=admin, password=admin123"


# ------------------------------------------------------------
# RUN APP
# ------------------------------------------------------------
if __name__ == "__main__":
    app.run(debug=True)
