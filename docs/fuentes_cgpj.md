# Fuentes del CGPJ para los parámetros de casos

Los parámetros de `src/ingesta/parametros_casos.yaml` se calibran con la
estadística judicial del Consejo General del Poder Judicial, igual que
`src/ingesta/parametros.yaml` se calibra con el INE. El año de referencia es
2025, el último cerrado en la fuente.

## Fuentes

### Base de Datos de la Estadística Judicial (PC-Axis)

Portal: <https://www6.poderjudicial.es/PxWeb-2025-v1/pxweb/es>

Es la fuente principal. Publica datos anuales desde 1995 para cada órgano
judicial y expone una API PxWeb que devuelve JSON-stat, así que se descarga sin
intervención manual. `src/ingesta/descargar_cgpj.py` guarda cada tabla en
`data/cgpj_<clave>_raw.json` (respuesta original) y `data/cgpj_<clave>.csv`
(tabla plana).

| Clave | Tabla | Contenido |
| --- | --- | --- |
| `asuntos_civil` | OUJII008 | Asuntos civiles ingresados en Juzgados de Primera Instancia e Instrucción, por tipo de procedimiento |
| `asuntos_penal` | OUJP001 | Asuntos registrados en Juzgados de lo Penal |
| `asuntos_social` | OUJSO001 | Asuntos ingresados en Juzgados de lo Social, por materia |
| `asuntos_contencioso` | OUJCA001 | Asuntos ingresados en Juzgados de lo Contencioso-Administrativo, por materia |
| `sentencias_civil` | OUJII025 | Sentencias civiles estimatorias y desestimatorias, contencioso y familia |
| `sentencias_penal` | OUJP002 | Sentencias condenatorias, absolutorias y dictadas previa conformidad |
| `sentencias_social` | OUJSO050 | Sentencias sociales estimatorias y desestimatorias |
| `sentencias_contencioso` | OUJCA010 | Sentencias contencioso-administrativas estimatorias y desestimatorias |
| `terminacion_social` | OUJSO022 | Forma de terminación en fase declarativa: sentencia, conciliación, desistimiento, otras |
| `mediacion_civil` | OUJII099 | Mediación civil, familiar y penal derivada por los juzgados |
| `mediacion_social` | OUJSO073 | Mediación derivada por los Juzgados de lo Social |
| `recursos_civil` | OUJII092 | Recursos de apelación civil y su resultado |
| `recursos_penal` | OUJP091 | Recursos de apelación penal y su resultado |
| `recursos_social` | OUJSO090 | Recursos de suplicación y su resultado |
| `recursos_contencioso` | OUJCA090 | Recursos de apelación contencioso-administrativa y su resultado |

`src/ingesta/calcular_parametros_casos.py` recalcula a partir de estos CSV todos
los parámetros descargables y los imprime en YAML para compararlos con
`parametros_casos.yaml`.

### La Justicia dato a dato. Año 2025

Documento: <https://www.poderjudicial.es/stfls/ESTADISTICA/FICHEROS/JusticaDatoaDato/Justicia%20Dato%20a%20Dato%20-%20A%C3%B1o%202025.pdf>

Índice de ediciones:
<https://www.poderjudicial.es/cgpj/es/Temas/Estadistica-Judicial/Estudios-e-Informes/Justicia-Dato-a-Dato/>

Aporta solo las duraciones medias estimadas, que no están en las series
descargables. Los valores se copian a mano a `parametros_casos.yaml`, con la
página de origen en el comentario de cada bloque.

### Fuentes revisadas y descartadas

- Series estadísticas en XLSX de los informes por territorios
  (<https://www.poderjudicial.es/cgpj/es/Temas/Estadistica-Judicial/Estadistica-por-temas/Actividad-de-los-organos-judiciales/Juzgados-y-Tribunales/Informes-por-territorios-sobre-la-actividad-de-los-organos-judiciales/>).
  Cubren asuntos, sentencias, recursos y tasas por Tribunal Superior de Justicia
  y por provincia, pero son agregados ya calculados sobre los mismos datos que
  la base PC-Axis. La base da más desglose, así que no se usan.
- Ficha de datos.gob.es "Estadísticas del Consejo General del Poder Judicial".
  Sus enlaces apuntan a un agregador de terceros (icane.es) y no a la fuente
  original.

## Parámetros obtenidos

| Parámetro | Origen |
| --- | --- |
| `peso_jurisdiccion` | Descargado |
| `peso_ccaa` | Descargado |
| `peso_tipo_procedimiento` | Descargado |
| `prob_sentencia_favorable` | Descargado |
| `prob_conformidad_penal` | Descargado |
| `terminacion_social` | Descargado |
| `tasa_avenencia_mediacion` | Descargado |
| `tasa_recurso` | Descargado |
| `tasa_revocacion_recurso` | Descargado |
| `duracion_media_meses` | A mano, del informe anual |
| `duracion_media_meses_ccaa` | A mano, del informe anual |

## Limitaciones

### Alcance de cada jurisdicción

Cada jurisdicción se mide en su órgano de primera instancia: Juzgados de Primera
Instancia e Instrucción para la civil, Juzgados de lo Penal para la penal,
Juzgados de lo Social para la social y Juzgados de lo Contencioso-Administrativo
para la contencioso-administrativa. Quedan fuera los Juzgados de lo Mercantil,
los Juzgados de Violencia sobre la Mujer, los Juzgados Centrales, las Audiencias
Provinciales en única instancia y los órganos de instancia superior. El reparto
de `peso_jurisdiccion` describe, por tanto, los asuntos de primera instancia de
los cuatro órdenes comparables, no toda la actividad judicial.

### El peso civil está inflado por los monitorios

Los monitorios son el 40 % de los asuntos civiles ingresados y los juicios
verbales otro 46 %. Son reclamaciones de deuda en masa, muchas de ellas sin
oposición del demandado, y no se parecen a un litigio con dirección letrada. Si
el generador necesita litigios contenciosos, hay que muestrear primero el tipo
de procedimiento con `peso_tipo_procedimiento` y no tomar `peso_jurisdiccion`
como volumen de pleitos.

### "Ganar" no es un dato directo

El CGPJ no publica si gana quien demanda o quien es demandado. El mejor
indicador disponible es el sentido de la sentencia:

- En civil, social y contencioso-administrativo, sentencias estimatorias sobre
  estimatorias más desestimatorias. Mide el éxito de la parte demandante.
- En penal, sentencias condenatorias sobre condenatorias más absolutorias. Mide
  el éxito de la acusación, así que para la defensa el valor se invierte.

Las sentencias parcialmente estimatorias no se publican como categoría propia:
la estadística las reparte entre estimatorias y desestimatorias según el
criterio del órgano, así que la frontera entre ganar y perder es más difusa de
lo que sugiere el parámetro.

`prob_sentencia_favorable.civil` sale alta (0,803) precisamente por el peso de
los procedimientos de deuda, donde la estimación es casi automática. No debe
usarse como probabilidad de éxito de un juicio ordinario.

### Acuerdos y conciliaciones solo hay en lo social

`terminacion_social` da el reparto real entre sentencia, conciliación y
desistimiento, porque la jurisdicción social es la única con esa tabla. En
civil, penal y contencioso-administrativo no existe el dato equivalente:

- Para penal, `prob_conformidad_penal` cubre el hueco de forma razonable, porque
  la conformidad del acusado es el acuerdo típico de ese orden.
- Para civil y contencioso-administrativo solo hay `tasa_avenencia_mediacion`,
  que mide el éxito de las mediaciones derivadas por el juzgado. El volumen
  derivado es muy pequeño, así que es una tasa condicionada, no la probabilidad
  de que un caso cualquiera acabe en acuerdo.
- No hay ningún dato sobre el intento de acuerdo previo a la demanda. La
  conciliación administrativa previa de lo social la gestionan los servicios de
  mediación de las comunidades autónomas, no el CGPJ.

### La tasa de recurso no es homogénea

En penal y social la estadística publica los recursos interpuestos. En civil y
contencioso-administrativo publica solo los elevados al tribunal superior, que
son menos que los interpuestos, así que `tasa_recurso.civil` y
`tasa_recurso.contencioso` son cotas inferiores. Además el denominador son las
sentencias dictadas en el mismo año, y un recurso puede presentarse contra una
sentencia del año anterior.

### Comunidades autónomas

El desglose territorial se deduce del código de órgano judicial, cuyos dos
primeros dígitos identifican el Tribunal Superior de Justicia. Los 17 Tribunales
Superiores coinciden con las 17 comunidades autónomas, pero Ceuta y Melilla no
tienen Tribunal Superior propio: dependen del de Andalucía. En `peso_ccaa` se
separan por el nombre del partido judicial, que sí las identifica. En
`duracion_media_meses_ccaa` no se pueden separar, porque el informe anual agrupa
por Tribunal Superior, y toman el valor de Andalucía.

### Duraciones

Son estimaciones de un modelo del CGPJ que parte de los asuntos ingresados,
resueltos y en trámite al comienzo de cada periodo, no mediciones de la duración
real de cada asunto. Se refieren a los asuntos terminados en el año. No hay
desglose por comunidad autónoma de la primera instancia penal ni de la
contencioso-administrativa, solo de la civil y de la social.

### Cuantía del procedimiento

No hay dato. La estadística judicial no publica la cuantía de los asuntos en
ninguna jurisdicción, así que la cuantía del generador habrá que modelarla por
otra vía.

## Notas de descarga

- La API PxWeb responde 403 cuando una consulta pide demasiadas celdas, así que
  `descargar_cgpj.py` descarga año a año.
- También limita las llamadas por minuto y responde 429 al superarlo, de ahí la
  espera entre peticiones y los reintentos con espera creciente.
- La dimensión de órgano judicial no publica sus valores cuando la tabla tiene
  muchos órganos, así que se piden todos con el filtro `all`.
- El servidor rechaza el agente de usuario por defecto de `requests`, por lo que
  el script envía uno propio.
