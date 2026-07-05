import sys
import os

# Asegurar que la carpeta raíz esté en el path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from db.database import init_db
from modules.login import LoginWindow
from main_app import MainApp

def main():
    init_db()
    login = LoginWindow()
    usuario = login.run()
    if usuario:
        # Se reconstruye la ventana principal cada vez que el usuario
        # cambia la apariencia desde el módulo de Apariencia, sin pedir
        # que vuelva a iniciar sesión.
        reiniciar = True
        while reiniciar:
            app = MainApp(usuario)
            reiniciar = app.run()

if __name__ == "__main__":
    main()
