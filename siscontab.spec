# siscontab.spec  —  pyinstaller siscontab.spec --clean
import sys, os

block_cipher = None
BASE_DIR = os.path.dirname(os.path.abspath('siscontab.spec'))

import customtkinter
CTK_PATH = os.path.dirname(customtkinter.__file__)

a = Analysis(
    ['run.py'],
    pathex=[BASE_DIR],
    binaries=[],
    datas=[
        (CTK_PATH, 'customtkinter'),
        ('assets',  'assets'),
    ],
    hiddenimports=[
        'customtkinter','PIL','PIL._imagingtk','PIL._tkinter_finder',
        'matplotlib','matplotlib.backends.backend_tkagg',
        'matplotlib.figure','matplotlib.patches',
        'matplotlib.ticker','numpy',
        'sqlite3','hashlib','tkinter','tkinter.ttk',
        'tkinter.messagebox','tkinter.filedialog','shutil',
        'modules.login','modules.dashboard','modules.usuarios',
        'modules.clientes','modules.proveedores','modules.productos',
        'modules.compras','modules.ventas','modules.inventario',
        'modules.widgets','modules.kardex','modules.contabilidad',
        'modules.reportes','modules.alertas','modules.configuracion',
        'modules.facturacion_electronica',
        'modules.sri_xml','modules.sri_firma',
        'modules.sri_ws','modules.sri_ride',
        'lxml','lxml.etree',
        'cryptography',
        'cryptography.hazmat.primitives.serialization.pkcs12',
        'cryptography.hazmat.primitives.asymmetric.padding',
        'requests','urllib3',
        'db.database',
    ],
    hookspath=[], hooksconfig={}, runtime_hooks=[],
    excludes=[], win_no_prefer_redirects=False,
    win_private_assemblies=False, cipher=block_cipher, noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name='SisContab',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    icon='assets/siscontab.ico',          # <── ícono del .exe
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe, a.binaries, a.zipfiles, a.datas,
    strip=False, upx=True, upx_exclude=[], name='SisContab',
)
