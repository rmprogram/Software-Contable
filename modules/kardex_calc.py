"""
Motor de cálculo de Kardex de inventario.

Recalcula, a partir del historial cronológico de movimientos de un producto,
las columnas clásicas de un Kardex (Entradas / Salidas / Existencias) bajo
tres métodos de valoración:

    - "promedio" : Promedio Ponderado
    - "fifo"     : Primero en Entrar, Primero en Salir
    - "lifo"     : Último en Entrar, Primero en Salir

No se guarda nada en base de datos: el resultado se recalcula cada vez que
se pide, así que cambiar de método es instantáneo y nunca desincroniza datos.
"""

METODOS = {
    "promedio": "Promedio Ponderado",
    "fifo": "FIFO (Primero en Entrar, Primero en Salir)",
    "lifo": "LIFO (Último en Entrar, Primero en Salir)",
}


def calcular_kardex(movimientos, metodo="promedio", costo_fallback=0.0):
    """
    movimientos: lista de dicts/Row ordenados por fecha ascendente, cada uno con
                 keys: fecha, tipo ('Entrada'|'Salida'|'Ajuste'), cantidad,
                 costo_unitario, motivo, referencia.
    metodo:      'promedio' | 'fifo' | 'lifo'
    costo_fallback: costo a usar cuando una Entrada no trae costo_unitario
                 registrado (dato histórico incompleto). Normalmente el
                 precio_compra actual del producto.

    Retorna: lista de filas (dict) listas para mostrar en la tabla, y el
             saldo final (cantidad, valor_total) como tupla adicional.
    """
    # "capas" de costo para FIFO/LIFO: lista de [cantidad_restante, costo_unit]
    capas = []
    cant_exist = 0
    valor_exist = 0.0
    filas = []

    def _consumir(cantidad_pedida, desde_inicio):
        """Saca `cantidad_pedida` unidades de las capas (FIFO=desde_inicio, LIFO=desde el final).
        Devuelve el costo total retirado."""
        restante = cantidad_pedida
        costo_total = 0.0
        idx = 0 if desde_inicio else -1
        while restante > 0 and capas:
            capa_cant, capa_costo = capas[idx]
            usar = min(restante, capa_cant)
            costo_total += usar * capa_costo
            capa_cant -= usar
            restante -= usar
            if capa_cant <= 0:
                capas.pop(idx)
            else:
                capas[idx][0] = capa_cant
        if restante > 0:
            # Datos históricos incompletos: no hay capas suficientes.
            # Se valora lo que falta al costo de respaldo para no romper el cálculo.
            costo_total += restante * costo_fallback
        return costo_total

    for mv in movimientos:
        tipo = mv["tipo"]
        cant = mv["cantidad"] or 0
        costo_u = mv["costo_unitario"] or 0
        motivo = mv.get("motivo") if isinstance(mv, dict) else mv["motivo"]
        referencia = mv.get("referencia") if isinstance(mv, dict) else mv["referencia"]
        detalle = motivo or tipo
        if referencia:
            detalle = f"{detalle} ({referencia})"

        fila = {
            "fecha": mv["fecha"], "tipo": tipo, "detalle": detalle,
            "ent_cant": "", "ent_vunit": "", "ent_total": "",
            "sal_cant": "", "sal_vunit": "", "sal_total": "",
        }

        if tipo == "Entrada":
            costo_real = costo_u or costo_fallback
            cant_exist += cant
            valor_exist += cant * costo_real
            if metodo != "promedio":
                capas.append([cant, costo_real])
            fila["ent_cant"], fila["ent_vunit"], fila["ent_total"] = cant, costo_real, cant * costo_real

        elif tipo == "Salida":
            if metodo == "promedio":
                vunit = (valor_exist / cant_exist) if cant_exist else 0.0
                total = cant * vunit
                cant_exist = max(0, cant_exist - cant)
                valor_exist = max(0.0, valor_exist - total)
            else:
                total = _consumir(cant, desde_inicio=(metodo == "fifo"))
                vunit = (total / cant) if cant else 0.0
                cant_exist = max(0, cant_exist - cant)
                valor_exist = sum(c[0] * c[1] for c in capas)
            fila["sal_cant"], fila["sal_vunit"], fila["sal_total"] = cant, vunit, total

        else:  # "Ajuste": cantidad representa el NUEVO saldo absoluto, no un delta
            diferencia = cant - cant_exist
            if diferencia > 0:
                costo_real = costo_u or (valor_exist / cant_exist if cant_exist else costo_fallback)
                if metodo != "promedio":
                    capas.append([diferencia, costo_real])
                cant_exist = cant
                valor_exist += diferencia * costo_real
                fila["ent_cant"], fila["ent_vunit"], fila["ent_total"] = diferencia, costo_real, diferencia * costo_real
            elif diferencia < 0:
                quitar = -diferencia
                if metodo == "promedio":
                    vunit = (valor_exist / cant_exist) if cant_exist else 0.0
                    total = quitar * vunit
                    valor_exist = max(0.0, valor_exist - total)
                else:
                    total = _consumir(quitar, desde_inicio=(metodo == "fifo"))
                    vunit = (total / quitar) if quitar else 0.0
                    valor_exist = sum(c[0] * c[1] for c in capas)
                cant_exist = cant
                fila["sal_cant"], fila["sal_vunit"], fila["sal_total"] = quitar, vunit, total
            # diferencia == 0 -> no hay cambio, no se llena ent/sal

        vunit_exist = (valor_exist / cant_exist) if cant_exist else 0.0
        fila["exist_cant"] = cant_exist
        fila["exist_vunit"] = vunit_exist
        fila["exist_total"] = valor_exist
        filas.append(fila)

    return filas, (cant_exist, valor_exist)
