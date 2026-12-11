# Contrato de datos v1.0

Diseño común de los datos sintéticos del proyecto. Todo generador, pipeline y modelo cumple este documento. Un cambio de columna, tipo o regla de generación se hace primero aquí, por PR a `dev`.

## 1. Objetivo y principio de diseño

El proyecto entrena dos modelos para un despacho de abogados:

- **Solvencia**: probabilidad de que un cliente pague los honorarios de un encargo.
- **Casos**: probabilidad de ganar un litigio, cruzando datos del cliente, del abogado y del histórico de casos.

Los datos son sintéticos. Para que los modelos aprendan algo realista y no una fórmula, el simulador sigue un **modelo de variables latentes**:

1. Cada entidad tiene rasgos ocultos (latentes).
2. Las columnas que ven los modelos son mediciones con ruido de esos rasgos, o están correlacionadas con ellos. Los datos económicos del cliente son **declarados**: el valor real queda oculto y la columna lleva ruido.
3. Los targets se generan a partir de los latentes, de los valores reales no observados y de las condiciones del contrato o del proceso, más ruido.

Regla: **ningún target se puede reconstruir con las columnas observables**. Solo pueden entrar en su fórmula, tal cual, las condiciones pactadas o hechos del proceso que son ciertos por definición (`cuota_mensual_eur`, `intento_acuerdo_previo`). Los datos económicos del cliente entran con su valor real oculto, nunca con el declarado. Así se evita la fuga de etiqueta del PR #8, donde `pago_completado` se calculaba con `ratio_cuota` y `ratio_deuda`, que también eran features.

## 2. Parámetros globales

Viven en `src/ingesta/parametros.yaml` y los leen todos los generadores.

| Parámetro | Valor | Uso |
|---|---|---|
| `semilla` | 42 | Semilla base. Cada generador deriva la suya con `semilla + desplazamiento` fijo. |
| `fecha_inicio_datos` | 2019-01-01 | Primer día con actividad del despacho. |
| `fecha_referencia` | 2026-12-31 | "Hoy" del simulador. Nada se genera con `date.today()`. |
| `n_clientes` | 5000 | Tamaño de desarrollo. La ejecución Big Data usa 1 000 000. |

Volúmenes derivados:

- `n_abogados = max(30, n_clientes // 25)`.
- Encargos por cliente: `1 + Poisson(0.6)`.
- Reparto de `tipo_servicio`: litigio 0.45, asesoría 0.35, contrato 0.20.
- Un caso por cada encargo de tipo litigio.

## 3. Variables latentes

Todas son `N(0, 1)` salvo que se indique otra cosa. Se guardan **solo** en la capa raw, en ficheros separados, para auditar los modelos. Silver, gold, Postgres y los modelos no las leen nunca.

| Latente | Entidad | Generación | Fichero raw |
|---|---|---|---|
| `estabilidad_financiera` (E) | cliente | `N(0,1)` | `data/raw/latentes_clientes.parquet` |
| `fiabilidad_pago` (F) | cliente | `0.3·E + √0.91·Z` | `data/raw/latentes_clientes.parquet` |
| `ingresos_reales_mensuales_eur` | cliente | ver 4.1 | `data/raw/latentes_clientes.parquet` |
| `gastos_reales_mensuales_eur` | cliente | ver 4.1 | `data/raw/latentes_clientes.parquet` |
| `deuda_real_eur` | cliente | ver 4.1 | `data/raw/latentes_clientes.parquet` |
| `habilidad` (H) | abogado | `0.4·z(log1p(anios_experiencia)) + √0.84·Z` | `data/raw/latentes_abogados.parquet` |
| `fuerza_caso` (S) | caso | `N(0,1)` | `data/raw/latentes_casos.parquet` |

`z(·)` es la estandarización a media 0 y desviación 1. Cada fichero de latentes lleva la clave de su entidad.

Los generadores posteriores leen los latentes de los anteriores: encargos usa E, F y los valores económicos reales; casos usa E y H.

## 4. Entidades

Convenciones:

- Importes en euros con dos decimales: `NUMERIC(12,2)`, salvo `patrimonio_eur` y `cuantia_estimada_eur`, que usan `NUMERIC(14,2)`.
- Si este documento y `docker/db/init.sql` discrepan, manda este documento y se corrige el DDL.
- Fechas sin hora (`DATE`).
- Categorías en minúsculas, sin tildes y con guion bajo.
- Columnas en `snake_case` y en español.

Orden de generación: `clientes` → `abogados` → `encargos` → `casos`.

### 4.1 clientes

Responsable del generador: #15. Clave `id_cliente`, formato `CLI-NNNNNNN` (7 dígitos, admite 1 M de filas).

| Columna | Tipo | Nulos | Regla |
|---|---|---|---|
| `id_cliente` | texto | no | `CLI-0000001` en adelante. |
| `edad` | entero | no | Edad a `fecha_referencia`. `clip(N(47,16), 18, 100)`. |
| `ccaa` | texto | no | 19 categorías de `peso_ccaa`. |
| `tamano_hogar` | entero | no | 1 a 6, según `peso_tamano_hogar`. |
| `situacion_laboral` | texto | no | `empleado`, `autonomo`, `desempleado`, `jubilado`, `estudiante`. Depende de la edad, como hoy. |
| `antiguedad_laboral_anios` | entero | no | Empleado o autónomo: `min(edad - 18, Poisson(exp(1.6 + 0.3·E)))`. Resto: 0. |
| `ingresos_mensuales_hogar_eur` | importe | no | **Declarados**: `ingresos_reales × lognormal(0, 0.15)`. |
| `gastos_fijos_mensuales_eur` | importe | no | **Declarados**: `gastos_reales × lognormal(0, 0.10)`. |
| `deuda_total_eur` | importe | no | **Declarada**: `deuda_real × U(0.6, 1.0)`. El cliente tiende a declarar menos deuda de la que tiene. Sin deuda: 0. |
| `patrimonio_eur` | importe | sí | Fórmula actual `× exp(0.4·E)`. Nulo con probabilidad `prob_patrimonio_nulo` (menos del 5 %). |
| `en_fichero_morosidad` | booleano | no | `Bernoulli(sigmoid(-2.2 - 1.0·F - 0.4·E))`, en torno al 10 %. |
| `fecha_alta` | fecha | no | Uniforme entre `max(fecha_inicio_datos, día en que cumplió 18)` y `fecha_referencia`. |

Valores reales (latentes):

- `ingresos_reales_mensuales_eur`: la lognormal calibrada con el INE actual, multiplicada por `exp(0.15·E)`, con la mediana ajustada para conservar la media de la ECV.
- `gastos_reales_mensuales_eur`: `ingresos_reales × clip(0.525 - 0.06·E + N(0, 0.08), 0.30, 0.85) + U(150, 400)`.
- `deuda_real_eur`: tiene deuda con probabilidad `sigmoid(logit(prob_tener_deuda) - 0.6·E)`; importe con la fórmula actual sobre los ingresos reales. Sin deuda: 0.

Simplificación de tiempo: `edad` y `antiguedad_laboral_anios` se refieren a `fecha_referencia`. El resto de atributos es el último dato declarado y se considera constante en toda la ventana. Gold calcula la edad en cada fecha a partir de `edad`. La regla de `fecha_alta` garantiza que el cliente es mayor de edad en todos sus encargos. La limitación se documenta en la memoria.

### 4.2 abogados

Responsable del generador: #17. Clave `id_abogado`, formato `ABG-NNNNN`.

| Columna | Tipo | Nulos | Regla |
|---|---|---|---|
| `id_abogado` | texto | no | `ABG-00001` en adelante. |
| `anios_experiencia` | entero | no | Años a `fecha_referencia`. `clip(round(Gamma(2, 6)), 0, 45)`. |
| `especialidad` | texto | no | Una de las materias de 4.3. |
| `ccaa` | texto | no | Según `peso_ccaa`. |
| `fecha_alta_despacho` | fecha | no | Uniforme entre `max(2010-01-01, inicio_carrera)` y 2025-12-31, con `inicio_carrera = fecha_referencia - anios_experiencia` años. Si `inicio_carrera` es posterior a 2025-12-31, el alta es `inicio_carrera`. |

- Un abogado solo recibe encargos con `fecha_encargo >= fecha_alta_despacho`.
- Experiencia en una fecha `t`: `anios_experiencia - años(fecha_referencia - t)`. Nunca es negativa, porque el alta en el despacho es posterior al inicio de carrera.

### 4.3 encargos

Responsable del generador: #10. Clave `id_encargo`, formato `ENC-NNNNNNNN`. Contiene todo lo que se conoce al firmar el encargo. Es la unidad del modelo de solvencia.

| Columna | Tipo | Nulos | Regla |
|---|---|---|---|
| `id_encargo` | texto | no | `ENC-00000001` en adelante. |
| `id_cliente` | texto | no | FK a `clientes`. |
| `id_abogado` | texto | no | FK a `abogados`, ver regla de asignación debajo. |
| `fecha_encargo` | fecha | no | Entre `fecha_alta` del cliente y `fecha_referencia`. Los litigios, como mucho hasta `fecha_referencia - 60` días, para que su caso empiece dentro de la ventana. Los encargos de un cliente van en orden cronológico. |
| `tipo_servicio` | texto | no | `litigio`, `asesoria`, `contrato`. |
| `materia` | texto | no | `civil`, `familia`, `mercantil`, `penal`, `laboral`, `administrativo`. Pesos en el yaml del generador. |
| `cuantia_estimada_eur` | importe | sí | Solo para litigios de materia distinta de `penal` y `familia`. Lognormal por materia. |
| `honorarios_eur` | importe | no | Asesoría `U(150, 600)`. Contrato `U(300, 1500)`. Litigio: base por materia + 5 % de la cuantía, recortado a 800-15 000. |
| `numero_cuotas` | entero | no | 1, 3, 6 o 12. Más cuotas cuanto mayor es `honorarios_eur / ingresos_mensuales_hogar_eur` (declarados). |
| `cuota_mensual_eur` | importe | no | `honorarios_eur / numero_cuotas`. |
| `fecha_fin_pago` | fecha | no | `fecha_encargo + numero_cuotas` meses. |
| `pago_completado` | booleano | sí | Nulo si `fecha_fin_pago > fecha_referencia` (pago pendiente). Si no, ver 5.1. |

Asignación de abogado:

1. Candidatos: abogados con `fecha_alta_despacho <= fecha_encargo`.
2. Con probabilidad 0.7 se exige `especialidad = materia` y, de forma independiente, con probabilidad 0.8 la misma CCAA que el cliente.
3. Si no queda ningún candidato, se relaja primero la CCAA, luego la especialidad.
4. Entre los que quedan, elección uniforme.

### 4.4 casos

Responsable del generador: #14. Clave `id_caso`, formato `CAS-NNNNNNNN`. Un caso por cada encargo con `tipo_servicio = litigio`. Cliente y abogado se obtienen a través del encargo.

| Columna | Tipo | Nulos | Regla |
|---|---|---|---|
| `id_caso` | texto | no | `CAS-00000001` en adelante. |
| `id_encargo` | texto | no | FK única a `encargos`. |
| `jurisdiccion` | texto | no | Según la materia: civil, familia y mercantil a `civil`; penal a `penal`; laboral a `social`; administrativo a `contencioso`. |
| `tipo_procedimiento` | texto | no | Catálogo por jurisdicción en `src/ingesta/parametros_casos.yaml`, calibrado con el CGPJ. |
| `ccaa_juzgado` | texto | no | La del cliente con probabilidad 0.9; otra según `peso_ccaa` en el resto. |
| `rol_cliente` | texto | no | `demandante` o `demandado`. En penal, acusación particular cuenta como `demandante` y defensa como `demandado`. |
| `instancia` | texto | no | `primera` (0.85) o `apelacion` (0.15). |
| `numero_pruebas` | entero | no | `Poisson(exp(1.0 + 0.35·S))`. |
| `informe_pericial` | booleano | no | `Bernoulli(sigmoid(-0.5 + 0.6·S + 0.5·E))`. Un cliente con más recursos paga peritos. |
| `precedentes_favorables` | entero | no | `Poisson(exp(0.3 + 0.5·S))`. |
| `valoracion_inicial` | entero | no | Valoración del abogado al aceptar el caso, de 1 a 5: `clip(round(3 + 0.8·S + N(0, 0.9)), 1, 5)`. |
| `intento_acuerdo_previo` | booleano | no | Probabilidad base por jurisdicción en `parametros_casos.yaml`; en `social` cercana a 1 por la conciliación previa. |
| `fecha_inicio` | fecha | no | `fecha_encargo + U(7, 60)` días. |
| `fecha_fin` | fecha | sí | `fecha_inicio + duracion`, con duración lognormal por jurisdicción calibrada con el CGPJ. Nulo si cae después de `fecha_referencia`. |
| `estado` | texto | no | `resuelto` si `fecha_fin` no es nula; si no, `en_curso`. |
| `resultado` | texto | sí | `ganado`, `perdido` o `acuerdo`, desde el punto de vista del cliente. Nulo si `en_curso`. Ver 5.2. |

## 5. Generación de los targets

Las constantes `β` y `δ` se calibran en el yaml de cada generador para alcanzar las tasas objetivo. Las tasas objetivo se documentan en ese mismo yaml con su fuente.

### 5.1 pago_completado

```
margen_real = ingresos_reales - gastos_reales - 0.02 · deuda_real
ratio_real  = clip(margen_real / cuota_mensual, 0.05, 20)
p_pago      = sigmoid(β0 + 1.0·F + 0.6·E + 0.8·log(ratio_real) + N(0, 0.5))
pago_completado ~ Bernoulli(p_pago)
```

- `β0` se calibra para que pague en torno al 75 % de los encargos cerrados.
- El modelo ve ingresos, gastos y deuda declarados, no los reales, y no ve E ni F. Por eso puede aproximar la probabilidad pero no reconstruir la fórmula. `cuota_mensual_eur` entra tal cual porque es lo pactado.
- El pago no depende del resultado del caso. Así encargos no depende de casos.

### 5.2 resultado del caso

```
p_acuerdo = sigmoid(α_jurisdiccion + 1.0·intento_acuerdo_previo - 0.3·|S|)
si acuerdo  -> resultado = acuerdo
si no:
  p_ganar = sigmoid(δ_jurisdiccion + δ_rol + 1.2·S + 0.5·H + 0.3·E + N(0, 0.5))
  resultado = ganado con probabilidad p_ganar, perdido en otro caso
```

- `α` y `δ` se calibran con las tasas de conciliación y de sentencias estimatorias del CGPJ por jurisdicción.
- `|S|` reduce el acuerdo en casos muy claros, a favor o en contra.
- H es persistente por abogado. Por eso el historial del abogado (sección 7) aporta señal real.

## 6. Capas

| Capa | Ubicación | Contenido | Quién escribe |
|---|---|---|---|
| raw | `data/raw/<tabla>.parquet` y `data/raw/latentes_*.parquet` | Salida directa de los generadores. | Generadores (#10, #14, #15, #17). |
| silver | `data/silver/<tabla>.parquet` y Postgres | Tipado, deduplicado, validado. Mismas columnas que la sección 4, sin latentes. | Spark (#18). Hasta que exista, los generadores con `--db`. |
| gold | `data/gold/<tabla>.parquet` y Postgres | `features_solvencia` y `features_casos`. | Spark (#18). |

- `docker/db/init.sql` define las cuatro tablas silver con sus restricciones. Las tablas gold las crea Spark, porque sus columnas evolucionan con los modelos.
- Carga en Postgres: `TRUNCATE ... CASCADE` y después inserción en modo `append`. Nunca `if_exists="replace"`, que borra las restricciones.
- `data/` está fuera de Git.

## 7. Features gold y cruce con el histórico

Toda feature histórica se calcula **en el momento del hecho**: solo con información anterior a `fecha_encargo` (solvencia) o `fecha_inicio` (casos). Usar un dato posterior es fuga temporal.

### 7.1 features_solvencia

Una fila por encargo.

- Del cliente, en la fecha del encargo: edad a esa fecha, CCAA, tamaño de hogar, situación laboral, antigüedad laboral, ingresos declarados, gastos, deuda, patrimonio con indicador de nulo, `en_fichero_morosidad`.
- Del encargo: `tipo_servicio`, `materia`, `honorarios_eur`, `numero_cuotas`, `cuota_mensual_eur`.
- Ratios: renta disponible declarada, ratio de gastos, ratio de deuda, ratio de cuota.
- Históricas del cliente: `encargos_previos` y `impagos_previos` (encargos con `fecha_fin_pago < fecha_encargo` y `pago_completado = false`).
- Target: `pago_completado`. Nulo en los pendientes, que se usan para predecir y no para entrenar.

### 7.2 features_casos

Una fila por caso.

- Columnas observables del caso, del encargo (`materia`, `cuantia_estimada_eur`) y del cliente.
- Del abogado: experiencia a la fecha de inicio y `especialidad_coincide` (`especialidad = materia`).
- Históricas:
  - `casos_previos_abogado` y `tasa_exito_previa_abogado`: casos del abogado resueltos sin acuerdo con `fecha_fin < fecha_inicio`.
  - `tasa_exito_previa_tipo_ccaa`: misma regla por `tipo_procedimiento` y `ccaa_juzgado`.
  - Las tasas se suavizan hacia la tasa global previa con un peso de 10 casos, para que un abogado con pocos casos no tenga una tasa extrema.
- Target: `ganado` (1 si `resultado = ganado`, 0 si `perdido`). Los casos con `acuerdo` y los `en_curso` no entran en el entrenamiento. La tasa de acuerdo se reporta como estadística descriptiva.

## 8. Evaluación

- Split temporal en los dos modelos, con corte `fecha_corte = 2025-01-01`:
  - Entrenamiento: hechos que empiezan antes del corte **y** cuyo target ya se conocía antes del corte. En solvencia, `fecha_encargo < corte` y `fecha_fin_pago < corte`. En casos, `fecha_inicio < corte` y `fecha_fin < corte`.
  - Test: hechos que empiezan en el corte o después y ya resueltos a `fecha_referencia`.
  - Lo que empieza antes del corte y se resuelve después no entra en ninguno de los dos. Así ninguna etiqueta del entrenamiento procede del periodo de test.
- Limitación conocida: los casos recientes ya resueltos tienden a ser los de menor duración. Se documenta en la memoria.
- Algoritmos, framework y métricas de aceptación de cada modelo quedan fuera de este contrato. Se deciden en #13 y #16.
- Auditoría con latentes: tras entrenar, se comprueba que las probabilidades del modelo se correlacionan con E, F, S y H. Es la prueba de que el modelo aprende la estructura y no una fórmula.

## 9. Calidad

Cada generador valida su tabla en `src/calidad/` antes de escribirla:

- Columnas exactas y en el orden de la sección 4.
- Claves únicas, con su formato y sin nulos. FKs existentes.
- Rangos y categorías de este documento.
- Fechas entre `fecha_inicio_datos` y `fecha_referencia`, con dos excepciones: `fecha_fin_pago` puede ser posterior a `fecha_referencia` (pago pendiente) y `fecha_alta_despacho` puede ser anterior a `fecha_inicio_datos` (desde 2010).
- Fechas coherentes entre sí: `fecha_alta <= fecha_encargo < casos.fecha_inicio <= casos.fecha_fin` y `fecha_alta_despacho <= fecha_encargo`.
- Nulos solo donde la sección 4 los permite.
- Tasas de target dentro de ±5 puntos de la tasa objetivo del yaml.
