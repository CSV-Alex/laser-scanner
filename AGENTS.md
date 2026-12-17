# Guía del proyecto

## Arquitectura

- `captura/`: scripts finales Python/OpenCV para calibración de cámara, ajuste
  del plano láser, captura y verificación. Ejecutarlos con Python nativo en
  Windows, no desde WSL.
- `src/nube.h`: procesamiento C++ independiente de OpenGL (rejilla espacial,
  vóxeles, filtro estadístico, PCA/Jacobi y Ball-Pivoting).
- `src/prueba_nube.cpp`: procesa una nube XYZ/ASC y exporta la malla OBJ.
- `datos/`, `docs/` e `informe/`: resultados y documentación oficiales.
- `_work/`: imágenes crudas, depuración, copias temporales y utilidades no
  entregables. Está excluida de Git.

## Comandos

Instalar las dependencias Python desde PowerShell:

```powershell
python -m pip install -r requirements.txt
```

Imprimir el patrón de calibración:

```powershell
python captura/generar_tablero.py
```

Ejecutar el flujo físico (con la cámara conectada):

```powershell
python captura/calibrar_camara.py
python captura/calibrar_laser.py
python captura/capturar.py
python captura/verificar.py
```

Compilar y reconstruir una nube XYZ ya alineada:

```powershell
g++ -std=c++17 -O2 src/prueba_nube.cpp -o prueba_nube.exe
.\prueba_nube.exe datos/captura/escaneo.xyz datos/procesado/escaneo_reconstruido.obj
```

## Criterios de aceptación

- No registrar valores de calibración, dimensiones, errores ni resultados que
  no se hayan medido. Las celdas pendientes se completan durante la sesión.
- La calibración de cámara debe reportar RMS de reproyección inferior a 1 px;
  si no, mejorar las capturas antes de usarla.
- Ajustar cada plano láser utilizado con varias posiciones medidas del tablero
  y comprobar el residuo en `laser_horizontal.yml` o `laser_vertical.yml`; no
  afirmar precisión física inferior a 2 mm sin medirla con un patrón
  dimensional.
- Revisar/alinear varias vistas antes de tratarlas como una nube consolidada.
- Evitar que el haz láser alcance ojos, personas o superficies reflectantes;
  seguir el etiquetado y las instrucciones de seguridad del módulo.
- Conservar los temas del curso: transformaciones homogéneas, proyección,
  Blinn-Phong, Gouraud/Phong, B-Rep, Bézier/De Casteljau, ray tracing y UV.

## Evidencia reproducible

Las imágenes originales y diagnósticos van en `_work/`. Solo calibraciones
ligeras, nubes/mallas finales representativas y figuras utilizadas en el
informe pertenecen a las carpetas oficiales. Documentar equipo, comandos y
resultados medidos en `README.md` y `docs/`.
