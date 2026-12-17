# Guion para la demostración

Completar los campos marcados como pendientes después de la sesión física.
No afirmar que se calibró o validó el sistema hasta contar con los archivos
y mediciones correspondientes.

## Secuencia sugerida (3–5 minutos)

1. **Presentación del equipo (30 s):** mostrar cámara USB, módulo láser en
   cruz, soporte rígido y tablero. Indicar que se evita dirigir el haz a los
   ojos y a superficies reflectantes.
2. **Técnica (30 s):** explicar que cada píxel de la línea define un rayo de
   cámara y que su intersección con el plano láser calibrado produce un punto
   3D.
3. **Calibración (45 s):** mostrar tablero 9x6, casilla medida real,
   número de vistas y RMS de cámara: **pendiente**. Mostrar posiciones del
   tablero usadas para ajustar cada brazo seleccionado del láser y su
   residuo: **pendiente**.
4. **Captura (45 s):** proyectar la línea sobre el objeto mate, capturar una
   vista o girar el objeto. Declarar el número de vistas y el método de
   registro realmente utilizado: **pendiente**.
5. **Procesamiento (60 s):** mostrar la nube XYZ, explicar vóxeles,
   filtrado estadístico, PCA/Jacobi y Ball-Pivoting. Informar los conteos y
   tiempos medidos: **pendiente**.
6. **Validación (45 s):** comparar tres dimensiones físicas y digitales,
   indicando instrumento y errores medidos: **pendiente**.
7. **Cierre (30 s):** mostrar limitaciones observadas y responder preguntas.

## Respuestas breves para preguntas

- **¿Qué técnica usa?** Triangulación de un brazo del láser rojo en cruz con
  una cámara monocular calibrada; cada brazo tiene su propio plano calibrado.
- **¿Cómo obtiene profundidad?** Corrige la distorsión del píxel, calcula el
  rayo `K^-1 (u,v,1)` y lo intersecta con el plano láser `n·X + d = 0`.
- **¿Cómo calibra?** Estima intrínsecos con tablero 9x6 usando la casilla
  medida; luego calibra por separado el brazo horizontal o vertical elegido
  y ajusta su plano por SVD en varias posiciones del tablero.
- **¿Cómo registra vistas?** **Declarar el método realmente empleado.** La
  corrección por tornamesa requiere centro y ángulo medidos; concatenar
  vistas sin registro no las alinea.
- **¿Por qué Python y C++?** OpenCV facilita la adquisición/calibración; el
  procesamiento geométrico se mantiene en el código C++ existente del curso.
- **¿Qué dificultades encontró?** Reportar solo las observadas; posibles
  factores a evaluar son reflejos, iluminación ambiente, rigidez del montaje,
  detección de la línea, oclusiones y densidad irregular.
- **¿Cómo se relaciona con el curso?** Con coordenadas homogéneas y
  proyección al transformar/interpretar geometría; la malla sirve para
  estudiar iluminación Blinn--Phong y representación B-Rep. Bézier/De
  Casteljau, UV y ray tracing son temas teóricos o extensiones si no se
  implementan en el prototipo demostrado.
