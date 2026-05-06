from flask import Flask, render_template, request, redirect, session, jsonify, send_file
from database import conectar, obtener_usuario, insertar_estudiante, buscar_estudiante, obtener_estudiantes, obtener_carreras
from dashprincipal import crear_tablero
import pandas as pd
import unicodedata
import os

app = Flask(__name__)
app.secret_key = "secreto_123"

# ===================== DASH =====================
dash_app = crear_tablero(app)

# ===================== HEADERS =====================
@app.after_request
def agregar_header(response):
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response

# ===================== PROTEGER RUTAS =====================
@app.before_request
def proteger_rutas():
    rutas_protegidas = ["/dashprincipal", "/registro_estudiante", "/carga_masiva"]

    if any(request.path.startswith(r) for r in rutas_protegidas):
        if "usuario" not in session:
            return redirect("/")

# ===================== LOGIN =====================
@app.route("/", methods=["GET", "POST"])
def login():
    try:
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")

            usuario = obtener_usuario(username)

            if not usuario:
                return render_template("login.html", error="Usuario no existe")

            if usuario["password"] != password:
                return render_template("login.html", error="Contraseña incorrecta")

            session["usuario"] = {
                "id": usuario["id"],
                "username": usuario["username"],
                "rol": usuario["rol"]
            }

            return redirect("/dashprincipal")

        return render_template("login.html")

    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ===================== LOGOUT =====================
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

# ===================== REGISTRO ESTUDIANTE =====================
@app.route("/registro_estudiante", methods=["GET", "POST"])
def registro_estudiante():

    if session.get("usuario", {}).get("rol") != "admin":
        return "Acceso denegado"

    if request.method == "POST":
        try:
            Nombre = request.form["Nombre"].strip().title()
            Edad = int(request.form["Edad"])
            Carrera = request.form["Carrera"].strip().title()

            nota1 = float(request.form["nota1"])
            nota2 = float(request.form["nota2"])
            nota3 = float(request.form["nota3"])

            if buscar_estudiante(Nombre, Carrera):
                return render_template("registro_estudiante.html", error="El estudiante ya existe")

            Promedio = round((nota1 + nota2 + nota3) / 3, 2)
            Desempeño = calcular_desempeño(Promedio)

            insertar_estudiante(Nombre, Edad, Carrera, nota1, nota2, nota3, Promedio, Desempeño)

            return redirect("/dashprincipal")

        except Exception as e:
            return jsonify({"error": str(e)}), 500

    return render_template("registro_estudiante.html")

# ===================== VALIDAR ARCHIVO =====================
def archivo_valido(nombre):
    return "." in nombre and nombre.rsplit(".", 1)[1].lower() in ["xlsx"]

# ===================== CARGA MASIVA =====================
@app.route("/carga_masiva", methods=["GET", "POST"])
def carga_masiva():

    if session.get("usuario", {}).get("rol") != "admin":
        return "Acceso denegado"

    if request.method == "POST":
        try:
            archivo = request.files.get("archivo")

            if not archivo or archivo.filename == "":
                return render_template("carga_masiva.html", error="No seleccionaste archivo")

            if not archivo_valido(archivo.filename):
                return render_template("carga_masiva.html", error="Solo se permiten archivos Excel (.xlsx)")

            df = pd.read_excel(archivo)

            if df.empty:
                return render_template("carga_masiva.html", error="El archivo está vacío")

            df = df.drop(columns=["id"], errors="ignore")

            # LIMPIEZA
            df["Nombre"] = df["Nombre"].astype(str).str.strip().apply(quitar_acento).str.title()
            df["Carrera"] = df["Carrera"].astype(str).str.strip().apply(quitar_acento).str.title()

            rechazados = []

            # FALTANTES
            faltantes = df[df.isnull().any(axis=1)]
            if not faltantes.empty:
                faltantes["Motivo"] = "Datos faltantes"
                rechazados.append(faltantes)
                df = df.dropna()

            # EDAD
            edad_negativa = df[df["Edad"] < 0]
            if not edad_negativa.empty:
                edad_negativa["Motivo"] = "Edad negativa"
                rechazados.append(edad_negativa)
                df = df[df["Edad"] >= 0]

            # NOTAS
            validas = (
                (df["nota1"].between(0, 5)) &
                (df["nota2"].between(0, 5)) &
                (df["nota3"].between(0, 5))
            )

            notas_invalidas = df[~validas]
            if not notas_invalidas.empty:
                notas_invalidas["Motivo"] = "Notas inválidas"
                rechazados.append(notas_invalidas)

            df = df[validas]

            # DUPLICADOS
            duplicados = df[df.duplicated(["Nombre", "Carrera"])]
            if not duplicados.empty:
                duplicados["Motivo"] = "Duplicado"
                rechazados.append(duplicados)

            df = df.drop_duplicates(["Nombre", "Carrera"])

            # EXISTENTES
            existentes = obtener_estudiantes()[["Nombre", "Carrera"]]

            mask = df.apply(
                lambda r: ((existentes["Nombre"] == r["Nombre"]) &
                           (existentes["Carrera"] == r["Carrera"])).any(),
                axis=1
            )

            ya_existentes = df[mask]
            if not ya_existentes.empty:
                ya_existentes["Motivo"] = "Ya existe"
                rechazados.append(ya_existentes)

            df = df[~mask]

            # CALCULO
            df["Promedio"] = ((df["nota1"] + df["nota2"] + df["nota3"]) / 3).round(2)
            df["Desempeño"] = df["Promedio"].apply(calcular_desempeño)

            # INSERTAR
            conexion = conectar()
            cursor = conexion.cursor()

            query = """INSERT INTO estudiantes 
            (Nombre, Edad, Carrera, nota1, nota2, nota3, Promedio, Desempeño) 
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)"""

            for _, row in df.iterrows():
                cursor.execute(query, tuple(row))

            conexion.commit()
            conexion.close()

            # RECHAZADOS
            hay_rechazados = False
            if rechazados:
                pd.concat(rechazados).to_excel("rechazados.xlsx", index=False)
                hay_rechazados = True

            return render_template("carga_masiva.html",
                                   insertados=len(df),
                                   hay_rechazados=hay_rechazados)

        except Exception as e:
            return jsonify({"error": str(e)}), 500

    return render_template("carga_masiva.html")

# ===================== DESCARGA =====================
@app.route("/descargar_rechazados")
def descargar_rechazados():
    return send_file("rechazados.xlsx", as_attachment=True)

# ===================== UTILS =====================
def quitar_acento(texto):
    if pd.isna(texto):
        return texto
    return ''.join(c for c in unicodedata.normalize('NFD', str(texto))
                   if unicodedata.category(c) != 'Mn')

def calcular_desempeño(promedio):
    if promedio >= 4.5:
        return "Excelente"
    elif promedio >= 4.0:
        return "Bueno"
    elif promedio >= 3.0:
        return "Regular"
    return "Deficiente"

# ===================== API =====================
@app.route("/obtener_carreras")
def obtener_carreras_api():
    return jsonify(obtener_carreras())

# ===================== MAIN =====================
if __name__ == "__main__":
    app.run(debug=True)