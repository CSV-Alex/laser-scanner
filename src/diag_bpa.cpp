// Diagnostico puntual del criterio de esfera vacia sobre datos reales.
#include "nube.h"
#include <iostream>

int main(int argc, char **argv) {
    Nube cruda;
    leerNubeASC(argv[1], cruda);
    Nube submuestreada;
    submuestrearVoxel(cruda, submuestreada, 3.f);
    Nube filtrada;
    filtrarAtipicos(submuestreada, filtrada, 12, 1.5f, 9.f);
    std::vector<Punto3> normales;
    estimarNormales(filtrada, normales, 12, 9.f);

    float radioBola = 4.f;
    RejillaEspacial rejilla;
    rejilla.construir(filtrada, radioBola);

    std::vector<int> candidatos, bufferVacio;
    int intentos = 0, rcFallo = 0, vaciaFallo = 0, exitos = 0;

    for (int i = 0; i < 200 && exitos < 5; ++i) {
        rejilla.vecinos(filtrada.puntos[i], candidatos);
        for (int j : candidatos) {
            if (j == i) continue;
            for (int k : candidatos) {
                if (k == i || k == j) continue;
                intentos++;

                Punto3 cc, normalPlano; float rc;
                if (!circuncentro(filtrada.puntos[i], filtrada.puntos[j], filtrada.puntos[k], cc, rc, normalPlano)) continue;
                if (rc > radioBola) { rcFallo++; continue; }

                Punto3 centro;
                centroEsferaBola(filtrada.puntos[i], filtrada.puntos[j], filtrada.puntos[k], radioBola, normales[i], centro);

                bool vacia = esferaVacia(filtrada, rejilla, centro, radioBola, i, j, k, bufferVacio);
                if (!vacia) {
                    vaciaFallo++;
                    if (vaciaFallo <= 3) {
                        // Reportar el punto mas cercano al centro para ver que tan "vacia" estaba
                        rejilla.vecinos(centro, bufferVacio);
                        float dMin = 1e30f; int jMin=-1;
                        for (int m : bufferVacio) {
                            if (m==i||m==j||m==k) continue;
                            float d = longitud(filtrada.puntos[m]-centro);
                            if (d<dMin) { dMin=d; jMin=m; }
                        }
                        std::cout << "  [fallo] rc=" << rc << " radioBola=" << radioBola
                                  << " puntoInvasor_dist=" << dMin << " (jMin=" << jMin << ")\n";
                    }
                    continue;
                }
                exitos++;
                if (exitos <= 5) std::cout << "  [EXITO] i="<<i<<" j="<<j<<" k="<<k<<" rc="<<rc<<"\n";
                break;
            }
            if (exitos>=5) break;
        }
    }

    std::cout << "\nResumen sobre los primeros 200 puntos:\n";
    std::cout << "  intentos totales:        " << intentos << "\n";
    std::cout << "  fallo por rc>radioBola:  " << rcFallo << "\n";
    std::cout << "  fallo por esfera no vacia: " << vaciaFallo << "\n";
    std::cout << "  exitos:                  " << exitos << "\n";
    return 0;
}
