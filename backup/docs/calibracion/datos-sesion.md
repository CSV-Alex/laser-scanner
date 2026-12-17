# Registro de calibración y captura

Completar durante la sesión. No sustituir campos pendientes por estimaciones
no verificadas. Los parámetros de cámara y cada brazo láser se almacenan en
`camara.yml`, `laser_vertical.yml` y `laser_horizontal.yml`.

**Fecha:** pendiente  
**Lugar:** pendiente  
**Integrantes presentes:** pendiente  
**Cámara (modelo/resolución):** pendiente  
**Láser (modelo/longitud de onda/potencia de etiqueta):** puntero rojo en cruz; verificar y registrar la etiqueta
**Montaje y baseline medido:** pendiente  
**Condiciones de iluminación:** pendiente

## Calibración de cámara

| Parámetro | Resultado |
|---|---|
| Patrón | 9x6 esquinas internas, casilla nominal 25 mm |
| Casilla promedio verificada con regla (mm) | pendiente |
| Número de vistas aceptadas | pendiente |
| Resolución de captura | pendiente |
| RMS de reproyección (px) | pendiente |
| `docs/calibracion/camara.yml` generado | pendiente |

## Calibración de planos láser

Registrar una tabla por cada brazo usado; `horizontal`/`vertical` describe
la orientación observada en la imagen de cámara. Cada brazo tiene un plano
láser diferente.

**Brazo calibrado:** pendiente (horizontal/vertical)

| Posición | Distancia medida (mm) | Puntos de línea válidos | Nota |
|---:|---:|---:|---|
| 1 | pendiente | pendiente | |
| 2 | pendiente | pendiente | |
| 3 | pendiente | pendiente | |
| 4 | pendiente | pendiente | |
| 5 | pendiente | pendiente | |

Plano en coordenadas de cámara: `n · X + d = 0`, con `n` unitario y `X` en mm.  
`n`: pendiente; `d`: pendiente mm. Guardar un conjunto por brazo.
Residuo RMS del ajuste: pendiente mm por brazo (no equivale a error dimensional).
Puntos inlier/total y posiciones válidas: pendiente por brazo.
Precisión física comprobada con patrón: pendiente.

## Objeto escaneado

| Campo | Resultado |
|---|---|
| Descripción/material/acabado | pendiente |
| Dimensiones aproximadas | pendiente |
| Número de vistas y ángulos | pendiente |
| Registro usado (manual/tornamesa) | pendiente |
| Puntos de `escaneo.xyz` | pendiente |
| Triángulos de malla propia | pendiente |
| Zonas ausentes/reflejos/ruido | pendiente |

## Mediciones físicas de validación

| Medida | Física (mm) | Digital (mm) | Error absoluto (mm) | Error relativo (%) |
|---|---:|---:|---:|---:|
| 1 | pendiente | pendiente | pendiente | pendiente |
| 2 | pendiente | pendiente | pendiente | pendiente |
| 3 | pendiente | pendiente | pendiente | pendiente |
