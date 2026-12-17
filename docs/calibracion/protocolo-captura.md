# Protocolo del escáner láser por triangulación

## Material

- Cámara USB conectada a un computador Windows.
- Módulo láser rojo en cruz (registrar longitud de onda y potencia desde la
  etiqueta) y soporte
  rígido; medir y registrar la geometría del montaje.
- Tablero impreso de 9x6 esquinas internas, casilla nominal de 25 mm y
  tamaño físico medido, pegado a una superficie plana.
- Objeto mate, regla o calibrador y fondo oscuro no reflectante.

No mirar directamente al haz ni dirigirlo a ojos, personas o superficies
especulares. Seguir las instrucciones de seguridad del módulo. Fijar cámara y
láser antes de calibrar; no modificar su posición relativa durante la sesión.

## 1. Preparar e imprimir el patrón

Desde la raíz del repositorio:

```powershell
python -m pip install -r requirements.txt
python captura/generar_tablero.py
```

Imprimir a tamaño real (100 %, sin escalado). Medir varios cuadrados y
promediar la longitud por cuadrado. Pasar ese valor medido con
`--square-mm`; no asumir 25 mm por el nombre del patrón.

## 2. Calibrar cámara

```powershell
python captura/calibrar_camara.py --camera 0 --views 18 --square-mm 22.3
```

Usar `22.3` solo si ese promedio fue comprobado; reemplazarlo por la medida
observada si es distinta. Si ya existe `camara.yml`, comparar su `square_mm`
con la medida actual y recalibrar la cámara si no coincide.

Inclinar/trasladar el tablero para cubrir centro y bordes, evitando tomas
borrosas o casi idénticas. Pulsar Espacio para aceptar cada detección. El
programa guarda muestras originales en `_work/fotos_crudas/`, escribe
`docs/calibracion/camara.yml` e informa RMS de reproyección. Si el RMS es
mayor o igual a 1 px, repetir con mejores vistas.

## 3. Calibrar plano láser

```powershell
python captura/calibrar_laser.py --camera 0 --positions 5 --laser-axis vertical
```

`--laser-axis` selecciona la orientación del brazo en la imagen de cámara
(`vertical` o `horizontal`), no el plano físico de
coordenadas del módulo. La extracción toma un centro por fila o columna y
descarta bins anchos que suelen corresponder al brazo perpendicular en la
intersección de la cruz. El ajuste RANSAC usa un umbral de 2 mm para rechazar
puntos que no pertenecen al plano dominante, y reporta la proporción aceptada
y cuántas posiciones aportaron suficientes inliers. Si la cobertura no cumple
los mínimos, el script no guarda el plano.
Sin mover cámara ni láser, presentar el tablero plano en al menos cinco
profundidades distintas (se sugieren 300, 400, 500, 600 y 700 mm, si caben en
el volumen de trabajo). En cada toma:

1. Verificar que se detectan las esquinas del tablero y que la línea roja lo
   cruza con suficiente longitud.
2. Pulsar Espacio e ingresar la distancia aproximada medida en milímetros.
3. Repetir a profundidad distinta; variar ligeramente la inclinación ayuda a
   que la línea láser cubra más píxeles.

El script intersecta los rayos calibrados con los planos del tablero y ajusta
un plano láser de forma robusta. El RMS y el máximo reportados corresponden
solo a los inliers; también se guardan conteos de descartes y cobertura por
posición para que un residuo pequeño no oculte muestras deficientes. Guarda
el plano y los diagnósticos en `laser_vertical.yml` o `laser_horizontal.yml`.
Cada brazo requiere sus
propias muestras y calibración: los píxeles de la cruz no pertenecen todos
al mismo plano. Repetir esta sección para el segundo brazo si se desea usarlo.
El residuo describe el ajuste de los puntos aceptados, no es una afirmación
de precisión real; confirme la escala y mida un patrón dimensional. Las
distancias introducidas se guardan como registro; la geometría del ajuste
proviene de las poses del tablero obtenidas con la cámara calibrada.

## 4. Capturar el objeto

Medir antes al menos tres dimensiones claras del objeto. Usar material mate,
controlar luz ambiente y evitar reflejos especulares. Ejecutar:

```powershell
python captura/capturar.py --camera 0 --views 1 --laser-axis vertical
```

Usar el mismo `--laser-axis` que en la calibración del plano. Pulsar Espacio
cuando el brazo seleccionado esté visible sobre el objeto y `Q` al terminar.
La vista horizontal se guarda con sufijo `_horizontal` para no sobrescribir
la nube vertical. Para varias vistas, girar el objeto sobre eje vertical y registrar
ángulos. La opción `--turntable-center X Y Z` permite compensar el giro si el
centro en coordenadas de cámara está medido y el eje es realmente vertical;
de otro modo las vistas no quedan alineadas automáticamente. No combinar
vistas sin verificar su registro.

Las nubes se escriben como XYZ (milímetros) en `datos/captura/`; imágenes y
diagnósticos se mantienen en `_work/`.

## 5. Verificar y procesar

```powershell
python captura/verificar.py
g++ -std=c++17 -O2 src/prueba_nube.cpp -o prueba_nube.exe
.\prueba_nube.exe datos/captura/escaneo.xyz datos/procesado/escaneo_reconstruido.obj
```

Revisar nube y malla, ajustar resolución voxel/radio BPA de acuerdo con
espaciado y escala, y registrar parámetros, conteos y tiempos. Comparar al
menos tres dimensiones digitales con las medidas físicas. Guardar evidencia
final en `docs/validacion/` e `informe/figuras/`; no copiar fotos crudas ahí.
