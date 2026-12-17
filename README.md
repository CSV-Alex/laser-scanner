# Escáner 3D láser por triangulación

Proyecto de Computación Gráfica · UNSA · 2026-A

El objetivo es construir un escáner físico con un módulo láser rojo en cruz y
una cámara USB, y procesar su nube con el código C++ existente. Cada brazo de
la cruz corresponde a un plano láser que debe calibrarse por separado. El
flujo de captura se implementa en Python/OpenCV; el submuestreo por vóxeles, filtrado estadístico,
normales PCA/Jacobi y reconstrucción Ball-Pivoting se mantienen en
`src/nube.h`. La demostración física y las métricas siguen pendientes hasta
realizar la sesión de captura; no se incluyen valores simulados.

## Arquitectura

```text
Cámara USB + módulo láser rojo en cruz
    -> calibración intrínseca con tablero 9x6 (esquinas internas, casilla medida)
    -> calibración del plano láser con varias posiciones del tablero
    -> triangulación rayo de cámara / plano láser
    -> datos/captura/*.xyz
    -> src/nube.h: vóxeles, filtrado, PCA/Jacobi y Ball-Pivoting
    -> datos/procesado/escaneo_reconstruido.obj
```

La cámara, el láser y su soporte rígido son hardware físico del proyecto; no
se depende de un escáner comercial. El láser no debe apuntarse a ojos,
personas ni superficies reflectantes. Seguir las advertencias del fabricante.

## Estructura oficial y zona de trabajo

- `captura/`: scripts finales, tablero imprimible y dependencias Python.
- `src/`: procesamiento geométrico y programa de reconstrucción existentes.
- `datos/captura/`: nube XYZ final y vistas representativas.
- `datos/procesado/`: malla OBJ final.
- `docs/calibracion/`: parámetros livianos de cámara/plano láser y registro de
  la sesión; `docs/validacion/`: mediciones físicas.
- `informe/`: manuscrito LaTeX y figuras finales.
- `_work/`: imágenes crudas, depuración, temporales y respaldos; ignorado por
  Git y no parte de la entrega.

## Preparación en Windows

Usar Python 3.10 o posterior, nativo de Windows (no WSL para la cámara), e instalar:

```powershell
python -m pip install -r requirements.txt
python captura/generar_tablero.py
```

Imprimir `captura/chessboard_9x6_25mm.png` en **tamaño real / 100 %**, sin
“ajustar a página”. Medir varios cuadrados y usar la medida promedio real como
`--square-mm` durante la calibración de cámara; el nombre del archivo indica
el tamaño nominal, no sustituye la medición. Pegar el tablero plano a un
soporte rígido. Montar la cámara y el módulo láser firmemente, con la cruz
visible dentro del campo de visión.

## Flujo de calibración y captura

Ejecutar desde la raíz de este repositorio:

```powershell
python captura/calibrar_camara.py --camera 0 --views 18 --square-mm 22.3
python captura/calibrar_laser.py --camera 0 --positions 5 --laser-axis vertical
python captura/capturar.py --camera 0 --views 1 --laser-axis vertical
python captura/verificar.py
```

1. Usar `22.3` solo si ese es el promedio realmente medido en milímetros;
   sustituirlo por el valor observado si es diferente. Si ya existe
   `camara.yml`, comparar su `square_mm` con la medida actual y recalibrar la
   cámara si no coincide. En calibración de cámara, mostrar el tablero en distintas inclinaciones y
   posiciones del encuadre. Pulsar Espacio solo con tablero enfocado; `Q`
   cancela. Se requiere RMS de reproyección menor a 1 px. Se crea
   `docs/calibracion/camara.yml`.
2. `--laser-axis` se refiere a la orientación del brazo en la imagen de la
   cámara, no a una etiqueta física del módulo. Se extrae un punto por fila
   para `vertical` o por columna para `horizontal`; los bins anchos del brazo
   perpendicular se descartan. El ajuste RANSAC de 2 mm elimina puntos que no
   pertenecen al plano dominante y comprueba su proporción y cobertura por
   posición antes de guardar. Para cada orientación, mantener cámara y láser
   fijos y mover el tablero a distintas profundidades (por ejemplo 30, 40, 50,
   60 y 70 cm). Medir/anotar la distancia y pulsar Espacio; se crea
   `laser_vertical.yml` o `laser_horizontal.yml`. Son planos distintos y no se
   debe triangular la cruz completa con un único plano. Repetir la calibración
   y la captura con el mismo `--laser-axis` para usar el otro brazo.
3. En captura, colocar un objeto mate, pulsar Espacio para capturar una vista
   y `Q` para terminar. Las vistas XYZ se guardan en `datos/captura/`.
   El modo vertical conserva los nombres `vista_000.xyz` y `escaneo.xyz`;
   el horizontal usa `vista_000_horizontal.xyz` y
   `escaneo_horizontal.xyz` para no sobrescribirlos.
   Varias vistas tomadas girando el objeto requieren registro antes de
   combinarlas. Para una tornamesa alineada se puede activar la rotación
   inversa indicando su centro en coordenadas de cámara:

   ```powershell
   python captura/capturar.py --views 12 --turntable-center X_MM Y_MM Z_MM
   ```

   El operador ingresa el ángulo de cada vista. Esta compensación presupone
   giro alrededor del eje vertical de cámara y un centro medido correctamente;
   verificar el registro resultante antes de usarlo.
4. `verificar.py` revisa los archivos, formatos y errores numéricos. El RMS
   geométrico del plano no equivale por sí solo a precisión dimensional del
   escáner: validar con objeto y dimensiones conocidas.

Las imágenes originales y máscaras temporales se guardan en `_work/`, no en
el árbol entregable. Si se cancela una calibración, no se escribe un resultado
parcial.

## Reconstrucción C++

El lector de `nube.h` acepta archivos de texto con `x y z` por línea; los XYZ
de `datos/captura/` son compatibles. Compilar en MinGW:

```powershell
g++ -std=c++17 -O2 src/prueba_nube.cpp -o prueba_nube.exe
.\prueba_nube.exe datos/captura/escaneo.xyz datos/procesado/escaneo_reconstruido.obj
```

Parámetros iniciales de la tubería actual: vóxel de 3 mm, filtro estadístico
con `k=12`, `lambda=1.5` y radio BPA de 4.5 mm. Deben revisarse contra la
escala real de las capturas. `src/prueba_nube.cpp` procesa y exporta OBJ; no
es un editor interactivo. No se afirma que exista un visor OpenGL hasta que
se integre y verifique uno.

Para procesar una nube tomada con el brazo horizontal, usar
`datos/captura/escaneo_horizontal.xyz` como entrada y un nombre de salida OBJ
distinto.

## Estado de resultados

| Entregable / medición | Estado |
|---|---|
| Código Python de calibración y captura | Implementado; falta prueba con hardware |
| Calibración `camara.yml` y planos `laser_vertical.yml` / `laser_horizontal.yml` | Pendiente de sesión física |
| Nube propia `escaneo.xyz` y malla OBJ | Pendiente de captura |
| Error dimensional / mediciones con calibrador | Pendiente |
| Figuras finales, video y PDF compilado | Pendiente |
| Datos históricos Artec Leo / `Silla.asc` | No forman parte del método aprobado |

Registrar únicamente mediciones observadas en `docs/calibracion/` y
`docs/validacion/`. Ver también `AGENTS.md` y
`docs/calibracion/protocolo-captura.md`.
