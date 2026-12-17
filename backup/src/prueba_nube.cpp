// Prueba end-to-end del modulo de nube de puntos sobre datos reales.
// Compilar:  g++ -std=c++17 -O2 src/prueba_nube.cpp -o prueba_nube
// Ejecutar:  ./prueba_nube datos/crudo/Silla.asc
#include "nube.h"
#include <chrono>
#include <iostream>

using Reloj = std::chrono::steady_clock;
static double segundosDesde(Reloj::time_point t0) {
    return std::chrono::duration<double>(Reloj::now() - t0).count();
}

int main(int argc, char **argv) {
    if (argc < 2) {
        std::cerr << "Uso: " << argv[0] << " ruta/a/nube.asc\n";
        return 1;
    }

    Nube cruda;
    auto t0 = Reloj::now();
    if (!leerNubeASC(argv[1], cruda)) {
        std::cerr << "No se pudo leer: " << argv[1] << "\n";
        return 1;
    }
    std::cout << "Nube cruda:              " << cruda.puntos.size()
              << " puntos  (" << segundosDesde(t0) << " s)\n";

    const float tamVoxel = 3.f; // mm
    Nube submuestreada;
    t0 = Reloj::now();
    submuestrearVoxel(cruda, submuestreada, tamVoxel);
    std::cout << "Tras voxeles (" << tamVoxel << " mm):    " << submuestreada.puntos.size()
              << " puntos  (" << segundosDesde(t0) << " s)\n";

    const int   k       = 12;
    const float lambda  = 1.5f;
    const float tamCelda = tamVoxel * 3.f;
    Nube filtrada;
    t0 = Reloj::now();
    filtrarAtipicos(submuestreada, filtrada, k, lambda, tamCelda);
    std::cout << "Tras filtrado atipicos:  " << filtrada.puntos.size()
              << " puntos  (" << segundosDesde(t0) << " s)\n";

    std::vector<Punto3> normales;
    t0 = Reloj::now();
    estimarNormales(filtrada, normales, k, tamCelda);
    std::cout << "Normales estimadas:      " << normales.size()
              << " normales  (" << segundosDesde(t0) << " s)\n";

    const float radioBola = tamVoxel * 1.5f;
    Malla malla;
    t0 = Reloj::now();
    reconstruirSuperficie(filtrada, normales, radioBola, malla);
    std::cout << "Reconstruccion (bola " << radioBola << " mm): " << malla.caras.size()
              << " triangulos  (" << segundosDesde(t0) << " s)\n";

    int puntosUsados = 0;
    std::vector<bool> usado(filtrada.puntos.size(), false);
    for (const auto &t : malla.caras) { usado[t.a]=usado[t.b]=usado[t.c]=true; }
    for (bool u : usado) if (u) ++puntosUsados;
    std::cout << "Puntos cubiertos por la malla: " << puntosUsados << " / " << filtrada.puntos.size()
              << " (" << (100.0*puntosUsados/filtrada.puntos.size()) << "%)\n";

    if (argc > 2) {
        if (guardarOBJ(argv[2], malla))
            std::cout << "Malla exportada a: " << argv[2] << "\n";
        else
            std::cerr << "No se pudo escribir: " << argv[2] << "\n";
    }

    return 0;
}
