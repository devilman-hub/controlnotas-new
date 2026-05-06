import mysql.connector
import pandas as pd

# ===================== CONEXIÓN =====================
def conectar():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="notas"
    )

# ===================== USUARIOS =====================
def obtener_usuario(username):
    conexion = conectar()
    try:
        cursor = conexion.cursor(dictionary=True)
        cursor.execute(
            "SELECT * FROM usuarios WHERE username = %s",
            (username,)
        )
        return cursor.fetchone()
    except Exception as e:
        print("Error obtener_usuario:", e)
        return None
    finally:
        conexion.close()

# ===================== ESTUDIANTES =====================
def obtener_estudiantes():
    conexion = conectar()
    try:
        query = "SELECT * FROM estudiantes"
        df = pd.read_sql(query, conexion)
        return df
    except Exception as e:
        print("Error obtener_estudiantes:", e)
        return pd.DataFrame()
    finally:
        conexion.close()

# ===================== BUSCAR =====================
def buscar_estudiante(nombre, carrera):
    conexion = conectar()
    try:
        cursor = conexion.cursor(dictionary=True)
        cursor.execute(
            "SELECT * FROM estudiantes WHERE Nombre = %s AND Carrera = %s",
            (nombre, carrera)
        )
        return cursor.fetchone()
    except Exception as e:
        print("Error buscar_estudiante:", e)
        return None
    finally:
        conexion.close()

# ===================== INSERTAR =====================
def insertar_estudiante(Nombre, Edad, Carrera, nota1, nota2, nota3, Promedio, Desempeño):
    conexion = conectar()
    try:
        cursor = conexion.cursor()

        query = """
        INSERT INTO estudiantes 
        (Nombre, Edad, Carrera, nota1, nota2, nota3, Promedio, Desempeño)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """

        cursor.execute(query, (
            Nombre, Edad, Carrera,
            nota1, nota2, nota3,
            Promedio, Desempeño
        ))

        conexion.commit()

    except Exception as e:
        print("Error insertar_estudiante:", e)

    finally:
        conexion.close()

# ===================== CARRERAS =====================
def obtener_carreras():
    conexion = conectar()
    try:
        cursor = conexion.cursor(dictionary=True)
        cursor.execute("SELECT Carrera FROM estudiantes GROUP BY Carrera")
        return cursor.fetchall()
    except Exception as e:
        print("Error obtener_carreras:", e)
        return []
    finally:
        conexion.close()

# ===================== TEST =====================
if __name__ == "__main__":
    try:
        conn = conectar()
        print("Conexión Exitosa")
    except Exception as e:
        print("Error conexión:", e)
    finally:
        conn.close()