#pragma once
// Procesamiento de nube de puntos: lectura, filtrado y submuestreo.
// No depende de OpenGL: se compila y prueba por separado del visor.

#include <cstdint>
#include <cstdio>
#include <cmath>
#include <string>
#include <vector>
#include <unordered_map>
#include <algorithm>

struct Punto3 {
    float x = 0.f, y = 0.f, z = 0.f;
};

struct Nube {
    std::vector<Punto3> puntos;
};

// Punto3 tambien se usa como vector 3D (desplazamientos, normales).
inline Punto3 operator-(const Punto3 &a, const Punto3 &b) { return {a.x-b.x, a.y-b.y, a.z-b.z}; }
inline Punto3 operator+(const Punto3 &a, const Punto3 &b) { return {a.x+b.x, a.y+b.y, a.z+b.z}; }
inline Punto3 operator*(const Punto3 &a, float s)         { return {a.x*s, a.y*s, a.z*s}; }
inline float  dot(const Punto3 &a, const Punto3 &b)       { return a.x*b.x + a.y*b.y + a.z*b.z; }
inline Punto3 cross(const Punto3 &a, const Punto3 &b) {
    return { a.y*b.z - a.z*b.y, a.z*b.x - a.x*b.z, a.x*b.y - a.y*b.x };
}
inline float  longitud(const Punto3 &a) { return std::sqrt(dot(a, a)); }
inline Punto3 normalizar(const Punto3 &a) {
    float l = longitud(a);
    return (l > 1e-9f) ? Punto3{a.x/l, a.y/l, a.z/l} : Punto3{0.f, 0.f, 1.f};
}

// ---------------------------------------------------------------------
// Lectura de nube de puntos en formato ASCII (una linea "x y z" por punto,
// tal como la exporta Artec Studio antes de la fusion en malla).
// ---------------------------------------------------------------------
inline bool leerNubeASC(const std::string &ruta, Nube &nube) {
    FILE *f = std::fopen(ruta.c_str(), "r");
    if (!f) return false;

    nube.puntos.clear();
    nube.puntos.reserve(20'000'000); // evita realojos repetidos en nubes grandes

    Punto3 p;
    while (std::fscanf(f, "%f %f %f", &p.x, &p.y, &p.z) == 3)
        nube.puntos.push_back(p);

    std::fclose(f);
    return !nube.puntos.empty();
}

// ---------------------------------------------------------------------
// Rejilla espacial uniforme: agrupa los puntos en celdas cubicas para que
// las consultas de vecindad no recorran toda la nube (O(n) por consulta)
// sino solo la celda de un punto y sus 26 celdas contiguas.
// ---------------------------------------------------------------------
struct ClaveCelda {
    int32_t cx, cy, cz;
    bool operator==(const ClaveCelda &o) const {
        return cx == o.cx && cy == o.cy && cz == o.cz;
    }
};

struct HashClaveCelda {
    size_t operator()(const ClaveCelda &k) const {
        size_t h = std::hash<int32_t>()(k.cx);
        h ^= std::hash<int32_t>()(k.cy) + 0x9e3779b9 + (h << 6) + (h >> 2);
        h ^= std::hash<int32_t>()(k.cz) + 0x9e3779b9 + (h << 6) + (h >> 2);
        return h;
    }
};

class RejillaEspacial {
public:
    void construir(const Nube &nube, float tamCelda) {
        tamCelda_ = tamCelda;
        celdas_.clear();
        celdas_.reserve(nube.puntos.size());
        for (int i = 0; i < (int)nube.puntos.size(); ++i)
            celdas_[claveDe(nube.puntos[i])].push_back(i);
    }

    // Indices de los puntos en la celda de p y sus 26 celdas contiguas.
    void vecinos(const Punto3 &p, std::vector<int> &out) const {
        out.clear();
        ClaveCelda base = claveDe(p);
        for (int dx = -1; dx <= 1; ++dx)
        for (int dy = -1; dy <= 1; ++dy)
        for (int dz = -1; dz <= 1; ++dz) {
            auto it = celdas_.find({base.cx + dx, base.cy + dy, base.cz + dz});
            if (it != celdas_.end())
                out.insert(out.end(), it->second.begin(), it->second.end());
        }
    }

private:
    float tamCelda_ = 1.f;
    std::unordered_map<ClaveCelda, std::vector<int>, HashClaveCelda> celdas_;

    ClaveCelda claveDe(const Punto3 &p) const {
        return {
            (int32_t)std::floor(p.x / tamCelda_),
            (int32_t)std::floor(p.y / tamCelda_),
            (int32_t)std::floor(p.z / tamCelda_)
        };
    }
};

inline void submuestrearVoxel(const Nube &entrada, Nube &salida, float tamVoxel) {
    struct Acumulador { Punto3 suma; int n = 0; };
    std::unordered_map<ClaveCelda, Acumulador, HashClaveCelda> celdas;
    celdas.reserve(entrada.puntos.size() / 4);

    for (const auto &p : entrada.puntos) {
        ClaveCelda k{
            (int32_t)std::floor(p.x / tamVoxel),
            (int32_t)std::floor(p.y / tamVoxel),
            (int32_t)std::floor(p.z / tamVoxel)
        };
        Acumulador &acc = celdas[k];
        acc.suma.x += p.x; acc.suma.y += p.y; acc.suma.z += p.z;
        acc.n += 1;
    }

    salida.puntos.clear();
    salida.puntos.reserve(celdas.size());
    for (auto &kv : celdas) {
        const Acumulador &acc = kv.second;
        salida.puntos.push_back({acc.suma.x / acc.n, acc.suma.y / acc.n, acc.suma.z / acc.n});
    }
}


inline void filtrarAtipicos(const Nube &entrada, Nube &salida,
                             int k, float lambda, float tamCeldaVecindad) {
    RejillaEspacial rejilla;
    rejilla.construir(entrada, tamCeldaVecindad);

    std::vector<float> distanciaMedia(entrada.puntos.size(), 0.f);
    std::vector<int> candidatos;
    std::vector<float> distancias;

    for (size_t i = 0; i < entrada.puntos.size(); ++i) {
        const Punto3 &p = entrada.puntos[i];
        rejilla.vecinos(p, candidatos);

        distancias.clear();
        for (int j : candidatos) {
            if ((size_t)j == i) continue;
            const Punto3 &q = entrada.puntos[j];
            float dx = p.x - q.x, dy = p.y - q.y, dz = p.z - q.z;
            distancias.push_back(std::sqrt(dx*dx + dy*dy + dz*dz));
        }

        int kEfectivo = std::min((int)distancias.size(), k);
        if ((int)distancias.size() > k)
            std::nth_element(distancias.begin(), distancias.begin() + k, distancias.end());

        float suma = 0.f;
        for (int j = 0; j < kEfectivo; ++j) suma += distancias[j];
        distanciaMedia[i] = (kEfectivo > 0) ? (suma / kEfectivo) : 0.f;
    }

    float mu = 0.f;
    for (float d : distanciaMedia) mu += d;
    mu /= distanciaMedia.size();

    float sigma = 0.f;
    for (float d : distanciaMedia) sigma += (d - mu) * (d - mu);
    sigma = std::sqrt(sigma / distanciaMedia.size());

    float umbral = mu + lambda * sigma;

    salida.puntos.clear();
    salida.puntos.reserve(entrada.puntos.size());
    for (size_t i = 0; i < entrada.puntos.size(); ++i)
        if (distanciaMedia[i] <= umbral)
            salida.puntos.push_back(entrada.puntos[i]);
}

// ---------------------------------------------------------------------
// Matriz simetrica 3x3 y su diagonalizacion por el metodo de Jacobi: gira
// repetidamente el sistema de ejes hasta anular los terminos fuera de la
// diagonal. Al terminar, la diagonal son los autovalores y las columnas
// de 'autovectores' son sus autovectores. Es el algoritmo que resuelve el
// PCA (los autovectores son las direcciones principales de la vecindad).
// ---------------------------------------------------------------------
struct Matriz3 {
    float m[3][3] = {};
};

inline void jacobiEigen(Matriz3 A, float autovalores[3], Matriz3 &autovectores) {
    for (int i = 0; i < 3; ++i)
        for (int j = 0; j < 3; ++j)
            autovectores.m[i][j] = (i == j) ? 1.f : 0.f;

    for (int iter = 0; iter < 50; ++iter) {
        int p = 0, q = 1;
        float mayor = std::fabs(A.m[0][1]);
        if (std::fabs(A.m[0][2]) > mayor) { p = 0; q = 2; mayor = std::fabs(A.m[0][2]); }
        if (std::fabs(A.m[1][2]) > mayor) { p = 1; q = 2; mayor = std::fabs(A.m[1][2]); }
        if (mayor < 1e-9f) break; // ya es (casi) diagonal: terminamos

        float theta = (A.m[q][q] - A.m[p][p]) / (2.f * A.m[p][q]);
        float t = (theta >= 0.f ? 1.f : -1.f) / (std::fabs(theta) + std::sqrt(theta * theta + 1.f));
        float c = 1.f / std::sqrt(t * t + 1.f);
        float s = t * c;

        float App = A.m[p][p], Aqq = A.m[q][q], Apq = A.m[p][q];
        A.m[p][p] = c*c*App - 2*s*c*Apq + s*s*Aqq;
        A.m[q][q] = s*s*App + 2*s*c*Apq + c*c*Aqq;
        A.m[p][q] = A.m[q][p] = 0.f;

        for (int i = 0; i < 3; ++i) {
            if (i != p && i != q) {
                float Aip = A.m[i][p], Aiq = A.m[i][q];
                A.m[i][p] = A.m[p][i] = c*Aip - s*Aiq;
                A.m[i][q] = A.m[q][i] = s*Aip + c*Aiq;
            }
            float Vip = autovectores.m[i][p], Viq = autovectores.m[i][q];
            autovectores.m[i][p] = c*Vip - s*Viq;
            autovectores.m[i][q] = s*Vip + c*Viq;
        }
    }

    for (int i = 0; i < 3; ++i) autovalores[i] = A.m[i][i];
}

// ---------------------------------------------------------------------
// Estimacion de normales por PCA: para cada punto se ajusta el plano que
// mejor aproxima a su vecindad (la direccion de menor varianza de esa
// vecindad, dada por el autovector del menor autovalor de la matriz de
// covarianza). El signo es ambiguo, asi que se orienta cada normal para
// que apunte hacia afuera del centroide global de la nube -asumiendo un
// objeto razonablemente convexo respecto a su centro; en zonas concavas
// (huecos, por ejemplo) esta heuristica puede fallar-.
// ---------------------------------------------------------------------
inline void estimarNormales(const Nube &nube, std::vector<Punto3> &normales,
                             int k, float tamCeldaVecindad) {
    RejillaEspacial rejilla;
    rejilla.construir(nube, tamCeldaVecindad);

    int n = (int)nube.puntos.size();
    Punto3 centroideGlobal{};
    for (const auto &p : nube.puntos) {
        centroideGlobal.x += p.x; centroideGlobal.y += p.y; centroideGlobal.z += p.z;
    }
    centroideGlobal.x /= n; centroideGlobal.y /= n; centroideGlobal.z /= n;

    normales.assign(n, Punto3{0.f, 0.f, 1.f});
    std::vector<int> vecinos;

    for (int i = 0; i < n; ++i) {
        const Punto3 &p = nube.puntos[i];
        rejilla.vecinos(p, vecinos);
        if (vecinos.size() < 3) continue; // vecindad insuficiente: se deja la normal por defecto

        Punto3 c{};
        for (int j : vecinos) { c.x += nube.puntos[j].x; c.y += nube.puntos[j].y; c.z += nube.puntos[j].z; }
        c.x /= vecinos.size(); c.y /= vecinos.size(); c.z /= vecinos.size();

        Matriz3 cov{};
        for (int j : vecinos) {
            float dx = nube.puntos[j].x - c.x, dy = nube.puntos[j].y - c.y, dz = nube.puntos[j].z - c.z;
            cov.m[0][0] += dx*dx; cov.m[0][1] += dx*dy; cov.m[0][2] += dx*dz;
            cov.m[1][1] += dy*dy; cov.m[1][2] += dy*dz;
            cov.m[2][2] += dz*dz;
        }
        cov.m[1][0] = cov.m[0][1]; cov.m[2][0] = cov.m[0][2]; cov.m[2][1] = cov.m[1][2];

        float autoval[3];
        Matriz3 autovec;
        jacobiEigen(cov, autoval, autovec);

        int idxMin = 0;
        if (autoval[1] < autoval[idxMin]) idxMin = 1;
        if (autoval[2] < autoval[idxMin]) idxMin = 2;

        Punto3 normal{autovec.m[0][idxMin], autovec.m[1][idxMin], autovec.m[2][idxMin]};
        float len = std::sqrt(normal.x*normal.x + normal.y*normal.y + normal.z*normal.z);
        if (len > 1e-9f) { normal.x /= len; normal.y /= len; normal.z /= len; }

        float haciaFueraX = p.x - centroideGlobal.x, haciaFueraY = p.y - centroideGlobal.y, haciaFueraZ = p.z - centroideGlobal.z;
        float prod = normal.x*haciaFueraX + normal.y*haciaFueraY + normal.z*haciaFueraZ;
        if (prod < 0.f) { normal.x = -normal.x; normal.y = -normal.y; normal.z = -normal.z; }

        normales[i] = normal;
    }
}

// ---------------------------------------------------------------------
// Malla resultante: los vertices/normales son los mismos de la nube de
// entrada (mismos indices); 'caras' solo referencia los que el algoritmo
// de reconstruccion logro conectar.
// ---------------------------------------------------------------------
struct Triangulo { int a, b, c; };

struct Malla {
    std::vector<Punto3> vertices;
    std::vector<Punto3> normales;
    std::vector<Triangulo> caras;
};

// Arista del "frente" de reconstruccion: borde con un solo triangulo
// vecino, candidato a expandirse con un nuevo triangulo.
struct AristaFrente { int p1, p2, opuesto; };

struct ClaveArista {
    int a, b; // siempre a<b, para que (p,q) y (q,p) sean la misma clave
    bool operator==(const ClaveArista &o) const { return a == o.a && b == o.b; }
};
struct HashClaveArista {
    size_t operator()(const ClaveArista &k) const {
        return std::hash<int64_t>()(((int64_t)k.a << 32) ^ (uint32_t)k.b);
    }
};
inline ClaveArista claveArista(int a, int b) { return (a < b) ? ClaveArista{a, b} : ClaveArista{b, a}; }

// Circuncentro y circunradio del triangulo (p1,p2,p3), y la normal del
// plano que definen. Formula estandar del circuncentro en 3D.
inline bool circuncentro(const Punto3 &p1, const Punto3 &p2, const Punto3 &p3,
                          Punto3 &centro, float &radio, Punto3 &normalPlano) {
    Punto3 ab = p2 - p1, ac = p3 - p1;
    Punto3 abXac = cross(ab, ac);
    float areaCuadrada = dot(abXac, abXac);
    if (areaCuadrada < 1e-12f) return false; // puntos casi colineales: no definen un triangulo util

    Punto3 num = cross(abXac, ab) * dot(ac, ac) + cross(ac, abXac) * dot(ab, ab);
    centro = p1 + num * (1.f / (2.f * areaCuadrada));
    radio = longitud(centro - p1);
    normalPlano = normalizar(abXac);
    return true;
}

// Centro de la esfera de radio 'radioBola' que pasa por p1,p2,p3 (existen
// dos posiciones posibles, una a cada lado del plano del triangulo; se
// elige la que esta del mismo lado que 'ladoPreferido').
inline bool centroEsferaBola(const Punto3 &p1, const Punto3 &p2, const Punto3 &p3,
                              float radioBola, const Punto3 &ladoPreferido,
                              Punto3 &centroEsfera) {
    Punto3 cc, normalPlano;
    float rc;
    if (!circuncentro(p1, p2, p3, cc, rc, normalPlano)) return false;
    if (rc > radioBola) return false; // el triangulo es mas ancho que el diametro de la bola

    float h = std::sqrt(std::max(0.f, radioBola*radioBola - rc*rc));
    Punto3 opcionA = cc + normalPlano * h;
    Punto3 opcionB = cc - normalPlano * h;
    centroEsfera = (dot(opcionA - cc, ladoPreferido) >= dot(opcionB - cc, ladoPreferido)) ? opcionA : opcionB;
    return true;
}

// Comprueba que ningun otro punto de la nube este dentro de la esfera
// (criterio central de Ball-Pivoting: la bola debe tocar solo esos 3
// puntos, sin envolver a ningun otro).
inline bool esferaVacia(const Nube &nube, const RejillaEspacial &rejilla,
                         const Punto3 &centro, float radioBola,
                         int i1, int i2, int i3, std::vector<int> &buffer) {
    rejilla.vecinos(centro, buffer);
    const float eps = 1e-4f * radioBola;
    for (int j : buffer) {
        if (j == i1 || j == i2 || j == i3) continue;
        if (longitud(nube.puntos[j] - centro) < radioBola - eps) return false;
    }
    return true;
}

// Reordena (a,b,c) si hace falta para que la normal del triangulo
// (regla de la mano derecha) apunte en el mismo sentido que 'normalRef'.
inline Triangulo ordenarSegunNormal(int a, int b, int c, const Nube &nube, const Punto3 &normalRef) {
    Punto3 normalTri = cross(nube.puntos[b]-nube.puntos[a], nube.puntos[c]-nube.puntos[a]);
    return (dot(normalTri, normalRef) >= 0.f) ? Triangulo{a,b,c} : Triangulo{a,c,b};
}

// ---------------------------------------------------------------------
// Reconstruccion de superficie por Ball-Pivoting (simplificado: en cada
// paso se elige el candidato valido mas cercano al punto medio de la
// arista, en vez de calcular el angulo exacto de rotacion de la bola).
// ---------------------------------------------------------------------
inline void reconstruirSuperficie(const Nube &nube, const std::vector<Punto3> &normales,
                                   float radioBola, Malla &malla) {
    malla.vertices = nube.puntos;
    malla.normales = normales;
    malla.caras.clear();

    RejillaEspacial rejilla;
    rejilla.construir(nube, radioBola); // celda ~ radio de bola: cubre bien las consultas de vacancia

    std::unordered_map<ClaveArista, int, HashClaveArista> usoArista;
    std::vector<AristaFrente> frente;
    std::vector<bool> usado(nube.puntos.size(), false);
    std::vector<int> candidatos, bufferVacio;

    // La celda de la rejilla mide lo mismo que el radio de bola (necesario
    // para que la busqueda de vacancia no se pierda ningun punto invasor),
    // pero eso puede devolver cientos de candidatos por consulta. Probar
    // cada pareja (j,k) de una lista tan grande es carísimo, así que aquí
    // se acota a los K mas cercanos al punto de referencia antes de probar
    // parejas: sigue siendo correcto (los triangulos utiles son entre
    // vecinos cercanos) y evita un costo cuadrático innecesario.
    const int kMaxCandidatos = 16;
    auto limitarCercanos = [&](const Punto3 &origen, std::vector<int> &indices) {
        if ((int)indices.size() <= kMaxCandidatos) return;
        std::nth_element(indices.begin(), indices.begin() + kMaxCandidatos, indices.end(),
            [&](int a, int b) {
                return longitud(nube.puntos[a] - origen) < longitud(nube.puntos[b] - origen);
            });
        indices.resize(kMaxCandidatos);
    };

    auto abrirOCerrar = [&](int a, int b, int op) {
        ClaveArista k = claveArista(a, b);
        auto it = usoArista.find(k);
        if (it == usoArista.end()) { usoArista[k] = 1; frente.push_back({a, b, op}); }
        else if (it->second == 1) { it->second = 2; } // ya la comparten 2 triangulos: se cierra
    };

    auto intentarSemilla = [&](int i) -> bool {
        rejilla.vecinos(nube.puntos[i], candidatos);
        limitarCercanos(nube.puntos[i], candidatos);
        for (int j : candidatos) {
            if (j == i || usado[j]) continue;
            for (int k : candidatos) {
                if (k == i || k == j || usado[k]) continue;
                Punto3 centro;
                if (!centroEsferaBola(nube.puntos[i], nube.puntos[j], nube.puntos[k],
                                       radioBola, normales[i], centro)) continue;
                if (!esferaVacia(nube, rejilla, centro, radioBola, i, j, k, bufferVacio)) continue;

                Triangulo t = ordenarSegunNormal(i, j, k, nube, normales[i]);
                malla.caras.push_back(t);
                usado[t.a] = usado[t.b] = usado[t.c] = true;
                abrirOCerrar(t.a, t.b, t.c);
                abrirOCerrar(t.b, t.c, t.a);
                abrirOCerrar(t.c, t.a, t.b);
                return true;
            }
        }
        return false;
    };

    // Se recorre hasta que no quede ninguna arista por expandir y ademas se
    // hayan probado todos los puntos como semilla (sin importar si algun
    // intento individual de semilla fallo: eso no debe detener el proceso).
    size_t indiceSemilla = 0;
    while (true) {
        if (frente.empty()) {
            while (indiceSemilla < nube.puntos.size() && usado[indiceSemilla]) ++indiceSemilla;
            if (indiceSemilla >= nube.puntos.size()) break; // no quedan puntos por probar: terminar
            intentarSemilla((int)indiceSemilla);
            ++indiceSemilla;
            continue;
        }

        AristaFrente ar = frente.back();
        frente.pop_back();
        if (usoArista[claveArista(ar.p1, ar.p2)] != 1) continue; // ya cerrada desde el otro lado

        Punto3 medio = (nube.puntos[ar.p1] + nube.puntos[ar.p2]) * 0.5f;
        rejilla.vecinos(medio, candidatos);
        limitarCercanos(medio, candidatos);

        int mejorCandidato = -1;
        float mejorDist = 1e30f;
        for (int c : candidatos) {
            if (c == ar.p1 || c == ar.p2 || c == ar.opuesto) continue;
            Punto3 centro;
            if (!centroEsferaBola(nube.puntos[ar.p1], nube.puntos[ar.p2], nube.puntos[c],
                                   radioBola, normales[ar.p1], centro)) continue;
            if (!esferaVacia(nube, rejilla, centro, radioBola, ar.p1, ar.p2, c, bufferVacio)) continue;

            float d = longitud(nube.puntos[c] - medio);
            if (d < mejorDist) { mejorDist = d; mejorCandidato = c; }
        }

        if (mejorCandidato >= 0) {
            Triangulo t = ordenarSegunNormal(ar.p1, ar.p2, mejorCandidato, nube, normales[ar.p1]);
            malla.caras.push_back(t);
            usado[mejorCandidato] = true;
            abrirOCerrar(ar.p1, mejorCandidato, ar.p2);
            abrirOCerrar(mejorCandidato, ar.p2, ar.p1);
        }
        // si no hubo candidato valido, la arista queda como borde (hueco)
    }
}

// ---------------------------------------------------------------------
// Exporta la malla en formato OBJ (vertices, normales y caras), legible
// por el editor interactivo del proyecto.
// ---------------------------------------------------------------------
inline bool guardarOBJ(const std::string &ruta, const Malla &malla) {
    FILE *f = std::fopen(ruta.c_str(), "w");
    if (!f) return false;

    std::fprintf(f, "# Malla generada por nube.h (Ball-Pivoting simplificado)\n");
    for (const auto &v : malla.vertices) std::fprintf(f, "v %f %f %f\n", v.x, v.y, v.z);
    for (const auto &n : malla.normales) std::fprintf(f, "vn %f %f %f\n", n.x, n.y, n.z);
    for (const auto &t : malla.caras)
        std::fprintf(f, "f %d//%d %d//%d %d//%d\n", t.a+1, t.a+1, t.b+1, t.b+1, t.c+1, t.c+1);

    std::fclose(f);
    return true;
}
