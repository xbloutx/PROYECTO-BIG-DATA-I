# Contrato de la API v1.0

Propuesta para la revisión de `marcjoan` (solvencia) y `HugoBarbaVolandor` (casos), según la [issue #26](https://github.com/xbloutx/PROYECTO-BIG-DATA-I/issues/26). Los ejemplos son ficticios y se pueden usar como respuestas simuladas para el frontend y el dashboard. Los nombres, formatos y catálogos de las entidades siguen el [contrato de datos](datos.md).

| Método y ruta | Uso | Éxito |
|---|---|---|
| `POST /api/solvencia` | Estimar el pago completo de un encargo propuesto a un cliente existente. | `200` |
| `POST /api/casos/prediccion` | Estimar la probabilidad de ganar un caso asociado a un encargo de litigio existente. | `200` |
| `GET /api/clientes/<id>` | Consultar un cliente sintético, sus encargos y los casos vinculados. | `200` |
| `GET /api/metricas` | Consultar la evaluación de los modelos y los datos agregados del dashboard. | `200` |

## Convenciones

- Los `POST` reciben un objeto con `Content-Type: application/json`. Las respuestas, incluidos los errores, son JSON con campos en `snake_case`.
- Las fechas usan `AAAA-MM-DD`. Los importes se expresan como números en euros con un máximo de dos decimales. Las probabilidades y tasas van de `0` a `1` y el frontend las presenta como porcentajes.
- Todos los campos de petición indicados son obligatorios y tienen un valor distinto de `null`. Los campos desconocidos generan un `400`. Los enteros y booleanos se envían como tipos JSON, sin comillas.
- Los identificadores tienen los formatos `CLI-` más 7 dígitos, `ABG-` más 5 dígitos y `ENC-` o `CAS-` más 8 dígitos. Los códigos de CCAA salen de [`peso_ccaa`](../src/ingesta/parametros.yaml) y los procedimientos, de [`peso_tipo_procedimiento`](../src/ingesta/parametros_casos.yaml).
- Las peticiones de predicción no guardan registros. El servidor obtiene los atributos de cliente y abogado, construye las features y calcula los agregados históricos con resultados conocidos estrictamente antes de la fecha de predicción, según la sección 7 del contrato de datos.
- Las respuestas de predicción incluyen `version_modelo`, un identificador opaco del artefacto empleado. Las versiones `demo-solvencia-v1` y `demo-casos-v1` identifican los ejemplos de este documento.

## `POST /api/solvencia`

La unidad de predicción es el encargo. Para comparar planes de pago, el frontend puede repetir la petición con los mismos datos y un `numero_cuotas` distinto.

| Campo | Tipo | Validación |
|---|---|---|
| `id_cliente` | texto | Cliente existente. |
| `fecha_encargo` | fecha | Desde `fecha_alta` del cliente hasta `fecha_referencia` del simulador, ambas incluidas. |
| `tipo_servicio` | texto | `litigio`, `asesoria` o `contrato`. |
| `materia` | texto | `civil`, `familia`, `mercantil`, `penal`, `laboral` o `administrativo`. |
| `honorarios_eur` | número | Mayor que cero, con la precisión de `NUMERIC(12,2)`. |
| `numero_cuotas` | entero | `1`, `3`, `6` o `12`. |

Petición de ejemplo.

```json
{
  "id_cliente": "CLI-0000001",
  "fecha_encargo": "2026-03-01",
  "tipo_servicio": "litigio",
  "materia": "laboral",
  "honorarios_eur": 1200.00,
  "numero_cuotas": 6
}
```

Respuesta `200`.

```json
{
  "id_cliente": "CLI-0000001",
  "probabilidad_pago_completo": 0.78,
  "categoria": "solvente",
  "cuota_mensual_eur": 200.00,
  "version_modelo": "demo-solvencia-v1"
}
```

El servidor divide los honorarios entre las cuotas y redondea a céntimos (mitades hacia arriba). La cuota devuelta es la que usa el modelo. La categoría se calcula sobre la probabilidad sin redondear con los umbrales de la versión del modelo: `< no_solvente_hasta` da `no_solvente`, `>= solvente_desde` da `solvente` y el resto da `riesgo`. Los umbrales definitivos se deciden en [#13](https://github.com/xbloutx/PROYECTO-BIG-DATA-I/issues/13).

## `POST /api/casos/prediccion`

Usa un encargo de tipo `litigio`. El servidor obtiene de él el cliente, el abogado, la materia y `cuantia_estimada_eur`, que puede ser `null` según el contrato de datos. La jurisdicción se deriva de la materia según la sección 4.4 del contrato de datos.

| Campo | Tipo | Validación |
|---|---|---|
| `id_encargo` | texto | Encargo de litigio existente. |
| `fecha_inicio` | fecha | Entre 7 y 60 días después de `fecha_encargo`, incluidos, y como máximo `fecha_referencia`. |
| `tipo_procedimiento` | texto | Debe pertenecer al catálogo de la jurisdicción derivada. |
| `ccaa_juzgado` | texto | Código del catálogo de CCAA. |
| `rol_cliente` | texto | `demandante` o `demandado`. En penal representan acusación particular y defensa, respectivamente. |
| `instancia` | texto | `primera` o `apelacion`. |
| `numero_pruebas` | entero | Mayor o igual que `0`. |
| `informe_pericial` | booleano | Disponibilidad del informe al inicio. |
| `precedentes_favorables` | entero | Mayor o igual que `0`. |
| `valoracion_inicial` | entero | De `1` a `5`. |
| `intento_acuerdo_previo` | booleano | Indica si se intentó un acuerdo antes del inicio. |

Petición de ejemplo.

```json
{
  "id_encargo": "ENC-00000001",
  "fecha_inicio": "2026-03-15",
  "tipo_procedimiento": "despidos",
  "ccaa_juzgado": "madrid",
  "rol_cliente": "demandante",
  "instancia": "primera",
  "numero_pruebas": 4,
  "informe_pericial": true,
  "precedentes_favorables": 1,
  "valoracion_inicial": 4,
  "intento_acuerdo_previo": true
}
```

Respuesta `200`.

```json
{
  "id_encargo": "ENC-00000001",
  "jurisdiccion": "social",
  "probabilidad_ganar_sin_acuerdo": 0.64,
  "factores_principales": [
    {"variable": "valoracion_inicial", "direccion": "aumenta"},
    {"variable": "tasa_exito_previa_abogado", "direccion": "reduce"}
  ],
  "version_modelo": "demo-casos-v1"
}
```

La probabilidad corresponde a un resultado `ganado` frente a `perdido`, desde la perspectiva del cliente y condicionada a que el caso se resuelva sin acuerdo. `factores_principales` contiene hasta tres variables, ordenadas por la magnitud de su contribución a esa predicción. Cada `direccion` es `aumenta` o `reduce` respecto a la predicción de referencia del método de explicación. Si la explicación no está disponible, se devuelve `[]`.

## `GET /api/clientes/<id>`

Devuelve el perfil sintético y el historial de encargos ordenado por `fecha_encargo` descendente, con desempate por `id_encargo` ascendente. `encargos` es `[]` cuando el cliente no tiene encargos y `caso` es `null` cuando un encargo no tiene un caso asociado. `pago_completado` y `caso.resultado` siguen la nulabilidad del contrato de datos. Estos campos describen el historial y no se envían a los endpoints de predicción.

Respuesta `200` para `/api/clientes/CLI-0000001`.

```json
{
  "cliente": {
    "id_cliente": "CLI-0000001",
    "edad": 39,
    "ccaa": "madrid",
    "tamano_hogar": 2,
    "situacion_laboral": "empleado",
    "ingresos_mensuales_hogar_eur": 1850.00,
    "fecha_alta": "2023-02-01"
  },
  "encargos": [
    {
      "id_encargo": "ENC-00000001",
      "id_abogado": "ABG-00001",
      "fecha_encargo": "2026-03-01",
      "tipo_servicio": "litigio",
      "materia": "laboral",
      "cuantia_estimada_eur": 6000.00,
      "honorarios_eur": 1200.00,
      "numero_cuotas": 6,
      "cuota_mensual_eur": 200.00,
      "pago_completado": true,
      "caso": {
        "id_caso": "CAS-00000001",
        "jurisdiccion": "social",
        "tipo_procedimiento": "despidos",
        "ccaa_juzgado": "madrid",
        "rol_cliente": "demandante",
        "instancia": "primera",
        "fecha_inicio": "2026-03-15",
        "estado": "en_curso",
        "resultado": null
      }
    }
  ]
}
```

## `GET /api/metricas`

Esta ruta combina la evaluación en test temporal con los agregados de la población sintética hasta `fecha_referencia`. La fecha de corte y de referencia identifican la ventana del dataset evaluado. El dashboard muestra siempre el tamaño de muestra junto a las tasas.

- `modelos.solvencia` y `modelos.casos` contienen `version_modelo`, `n_test`, `roc_auc`, `brier`, `curva_calibracion` e `importancia_variables`. Solvencia añade `umbrales` con `0 <= no_solvente_hasta < solvente_desde <= 1`.
- `roc_auc` y `brier` están entre `0` y `1`, o son `null` cuando la métrica no se puede calcular. La curva entrega un punto por intervalo no vacío, en orden creciente de `probabilidad_media`, con la `frecuencia_observada` del evento positivo y `n`. La importancia entrega un `metodo` y una lista `valores` ordenada de mayor a menor según ese método. Una curva sin datos usa `[]`. Sin importancia disponible, el campo es `null`.
- `distribucion_solvencia` cuenta **encargos evaluados** por categoría de probabilidad de pago. Cada `proporcion` usa como denominador el total de encargos evaluados. El valor de `total_evaluados` permite mostrar la cobertura del cálculo.
- `tasas_exito_casos` contiene desgloses independientes por jurisdicción y tipo de procedimiento, CCAA del juzgado y abogado. Cada fila usa `ganados / (ganados + perdidos)` y devuelve los dos recuentos. La tasa es `null` cuando el denominador es cero. `tasa_acuerdo` usa `acuerdos / resueltos`, con `null` si no hay casos resueltos.
- Cada modelo puede ser `null` mientras no tenga métricas publicadas. `distribucion_solvencia` y `tasas_exito_casos` también pueden ser `null` si sus agregados todavía no se han generado. El frontend muestra cada bloque disponible de forma independiente.

Respuesta `200` de ejemplo para alimentar el dashboard.

```json
{
  "origen_datos": "sintetico",
  "fecha_corte": "2025-01-01",
  "fecha_referencia": "2026-12-31",
  "modelos": {
    "solvencia": {
      "version_modelo": "demo-solvencia-v1",
      "n_test": 100,
      "roc_auc": 0.76,
      "brier": 0.16,
      "umbrales": {"no_solvente_hasta": 0.40, "solvente_desde": 0.70},
      "curva_calibracion": [
        {"probabilidad_media": 0.32, "frecuencia_observada": 0.35, "n": 20},
        {"probabilidad_media": 0.60, "frecuencia_observada": 0.60, "n": 30},
        {"probabilidad_media": 0.83, "frecuencia_observada": 0.84, "n": 50}
      ],
      "importancia_variables": {
        "metodo": "permutacion_roc_auc",
        "valores": [{"variable": "ratio_cuota", "importancia": 0.08}]
      }
    },
    "casos": {
      "version_modelo": "demo-casos-v1",
      "n_test": 40,
      "roc_auc": 0.71,
      "brier": 0.21,
      "curva_calibracion": [
        {"probabilidad_media": 0.36, "frecuencia_observada": 0.35, "n": 20},
        {"probabilidad_media": 0.70, "frecuencia_observada": 0.75, "n": 20}
      ],
      "importancia_variables": {
        "metodo": "permutacion_roc_auc",
        "valores": [{"variable": "valoracion_inicial", "importancia": 0.06}]
      }
    }
  },
  "distribucion_solvencia": {
    "total_evaluados": 150,
    "categorias": [
      {"categoria": "solvente", "n": 90, "proporcion": 0.60},
      {"categoria": "riesgo", "n": 45, "proporcion": 0.30},
      {"categoria": "no_solvente", "n": 15, "proporcion": 0.10}
    ]
  },
  "tasas_exito_casos": {
    "acuerdos": 15,
    "resueltos": 65,
    "tasa_acuerdo": 0.2308,
    "por_tipo_procedimiento": [
      {"jurisdiccion": "social", "tipo_procedimiento": "despidos", "ganados": 30, "perdidos": 20, "tasa_exito": 0.60}
    ],
    "por_ccaa_juzgado": [
      {"ccaa_juzgado": "madrid", "ganados": 30, "perdidos": 20, "tasa_exito": 0.60}
    ],
    "por_abogado": [
      {"id_abogado": "ABG-00001", "ganados": 30, "perdidos": 20, "tasa_exito": 0.60}
    ]
  }
}
```

## Errores

| HTTP | `error.codigo` | Cuándo se devuelve |
|---|---|---|
| `400` | `peticion_invalida` | JSON ausente o mal formado, tipo de contenido incorrecto, identificador mal formado o campo ausente, desconocido o inválido. Incluye combinaciones inválidas, como un encargo de asesoría en la ruta de casos. |
| `404` | `recurso_no_encontrado` | Identificador válido de un cliente o encargo que no existe. |
| `503` | `servicio_no_disponible` | El modelo necesario para predecir todavía no está disponible o un servicio requerido no responde. |
| `500` | `error_interno` | Fallo inesperado. El detalle técnico queda en los registros del servidor. |

Todos los errores tienen la misma estructura. `codigo` sirve para la lógica del frontend y `mensaje` para mostrar texto. `detalles` indica los campos afectados y es `[]` si el error se refiere al cuerpo completo o al servicio.

Ejemplo `400` para `numero_cuotas: 2` en solvencia.

```json
{
  "error": {
    "codigo": "peticion_invalida",
    "mensaje": "Revisa los datos de la petición.",
    "detalles": [{"campo": "numero_cuotas", "mensaje": "Debe ser 1, 3, 6 o 12."}]
  }
}
```

Ejemplo `404` para un cliente inexistente.

```json
{
  "error": {
    "codigo": "recurso_no_encontrado",
    "mensaje": "No se ha encontrado el cliente.",
    "detalles": [{"campo": "id_cliente", "mensaje": "El cliente indicado no existe."}]
  }
}
```

Ejemplo `503` si el modelo de casos aún no está cargado.

```json
{
  "error": {
    "codigo": "servicio_no_disponible",
    "mensaje": "El modelo de casos está temporalmente indisponible.",
    "detalles": []
  }
}
```
