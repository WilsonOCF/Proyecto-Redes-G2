# 03 — Seis publicaciones en revistas indexadas (verificadas)

**Método de verificación:** cada DOI se consultó en la API de **Crossref** (`api.crossref.org/works/<DOI>`). Título, autores, revista, año, volumen, número y páginas **coinciden con el registro oficial** a fecha 26/11/2026. Todas son revistas indexadas en Scopus y Web of Science, de IEEE, ACM y Elsevier.

| # | Referencia (formato IEEE) | Editorial / índice | ¿Por qué nos sirve? |
|---|---|---|---|
| 1 | M. Curiel and A. Pont, "Workload Generators for Web-Based Systems: Characteristics, Current Status, and Challenges," *IEEE Communications Surveys & Tutorials*, vol. 20, no. 2, pp. 1526–1546, 2018. DOI: [10.1109/COMST.2018.2798641](https://doi.org/10.1109/COMST.2018.2798641) | IEEE · Scopus/WoS (Q1) | **Survey central del tema.** Clasifica los generadores de carga web, sus modelos de usuario y los retos abiertos. Es la base del estado del arte y de la tabla de herramientas |
| 2 | Z. M. Jiang and A. E. Hassan, "A Survey on Load Testing of Large-Scale Software Systems," *IEEE Transactions on Software Engineering*, vol. 41, no. 11, pp. 1091–1118, 2015. DOI: [10.1109/TSE.2015.2445340](https://doi.org/10.1109/TSE.2015.2445340) | IEEE · Scopus/WoS (Q1) | Cubre el diseño, la ejecución y el análisis de pruebas de carga. Justifica nuestro protocolo de pruebas (SLO, detección de saturación, validez de los resultados) |
| 3 | O. A. Adeleke, N. Bastin, and D. Gurkan, "Network Traffic Generation: A Survey and Methodology," *ACM Computing Surveys*, vol. 55, no. 2, pp. 1–23, 2023 (online: ene. 2022). DOI: [10.1145/3488375](https://doi.org/10.1145/3488375) | ACM · Scopus/WoS (Q1) | Survey reciente de generadores de tráfico con una **metodología para elegir o diseñar uno** según sus comportamientos funcionales. Sirve para justificar por qué construimos uno propio |
| 4 | A. Botta, A. Dainotti, and A. Pescapè, "A tool for the generation of realistic network workload for emerging networking scenarios," *Computer Networks*, vol. 56, no. 15, pp. 3531–3547, 2012. DOI: [10.1016/j.comnet.2012.02.019](https://doi.org/10.1016/j.comnet.2012.02.019) | Elsevier · Scopus/WoS | Presenta **D-ITG**, un generador académico con distribuciones estocásticas de inter-llegada y tamaño. Es el antecedente directo de nuestro módulo de modelos de llegada |
| 5 | A. Molavi Kakhki, S. Jero, D. Choffnes, C. Nita-Rotaru, and A. Mislove, "Taking a long look at QUIC: an approach for rigorous evaluation of rapidly evolving transport protocols," *Communications of the ACM*, vol. 62, no. 7, pp. 86–94, 2019. DOI: [10.1145/3330336](https://doi.org/10.1145/3330336) | ACM · Scopus/WoS | Compara QUIC con TCP en condiciones de red emuladas (pérdida, retardo, reordenamiento) con una metodología rigurosa, la misma idea que nuestros perfiles con netem. Concluye que QUIC suele superar a TCP, pero el **reordenamiento** lo perjudica. Fundamenta E5, E6 y E7 |
| 6 | T. Shreedhar, R. Panda, S. Podanev, and V. Bajpai, "Evaluating QUIC Performance Over Web, Cloud Storage, and Video Workloads," *IEEE Transactions on Network and Service Management*, vol. 19, no. 2, pp. 1366–1381, 2022. DOI: [10.1109/TNSM.2021.3134562](https://doi.org/10.1109/TNSM.2021.3134562) | IEEE · Scopus/WoS (Q1) | Compara QUIC con TLS/TCP: menor tiempo de handshake con QUIC y resultados mixtos según la carga de trabajo. Fundamenta E6 (costo de los handshakes) y E7 (HTTP/1.1 vs 2 vs 3) |

> **Equilibrio de la selección:** 3 surveys (2015, 2018, 2023) para el estado del arte de los generadores de carga y de tráfico, 1 herramienta académica (2012) y 2 estudios de protocolos de transporte modernos (2019, 2022), que son el núcleo de redes del proyecto. **Todas son de 2012 en adelante.**

---

## Complementarias (para el artículo; verificadas salvo indicación)

| # | Referencia | Estado de verificación | Uso |
|---|---|---|---|
| 7 | M. E. Crovella and A. Bestavros, "Self-similarity in World Wide Web traffic: evidence and possible causes," *IEEE/ACM Transactions on Networking*, vol. 5, no. 6, pp. 835–846, 1997. DOI: [10.1109/90.650143](https://doi.org/10.1109/90.650143) | ✔ Crossref (revista) | Clásico: el tráfico web llega a ráfagas (es autosimilar), no de forma uniforme. Justifica que el generador use llegadas aleatorias y picos |
| 8 | P. Barford and M. Crovella, "Generating representative Web workloads for network and server performance evaluation," *ACM SIGMETRICS Performance Evaluation Review*, vol. 26, no. 1, pp. 151–160, 1998. DOI: [10.1145/277858.277897](https://doi.org/10.1145/277858.277897) | ✔ Crossref. Existe también el DOI duplicado 10.1145/277851.277897 (versión de actas); usar el de la revista | Generador **SURGE**: imita visitas reales (archivos populares, tamaños variados, páginas con objetos embebidos). Justifica el escenario "página con 30 objetos" de E7 |
| 9 | B. Schroeder, A. Wierman, and M. Harchol-Balter, "Open Versus Closed: A Cautionary Tale," in *Proc. 3rd USENIX Symp. on Networked Systems Design and Implementation (NSDI '06)*, San José, CA, 2006, pp. 239–252. [usenix.org](https://www.usenix.org/conference/nsdi-06/open-versus-closed-cautionary-tale) | ✔ Página oficial de USENIX. **Es congreso, no revista**: no cuenta para las 6 | Justifica la **carga en modelo abierto** de CHASKI (los usuarios llegan sin esperar a los demás) y el bonus E9 |
| 10 | V. Paxson and S. Floyd, "Wide-Area Traffic: The Failure of Poisson Modeling," *IEEE/ACM Transactions on Networking*, vol. 3, no. 3, pp. 226–244, 1995. | ⚠ Volumen y páginas confirmados en DBLP; **el DOI de la revista (10.1109/90.392383, habitual en las citas) no se pudo confirmar** en Crossref. Sí está verificada la versión de congreso: *ACM SIGCOMM Comput. Commun. Rev.*, vol. 24, no. 4, pp. 257–268, 1994, DOI [10.1145/190809.190338](https://doi.org/10.1145/190809.190338) | Las llegadas de usuarios se parecen a un proceso de Poisson, pero el tráfico real es más a ráfagas. Justifica las cargas "Poisson" y "pico" de CHASKI |

### No usar como "revista indexada" (solo contexto)

- Liu et al., "Performance Comparison of HTTP/3 and HTTP/2: Proxy vs. Non-Proxy Environments", arXiv:2409.16267. Es un **preprint**: no consta que esté revisado por pares.
- README de wrk2 y el hilo de Gil Tene sobre *coordinated omission*. Son fuentes técnicas primarias, no académicas, pero obligatorias para explicar CO.

### Advertencia detectada durante la verificación

En la copia PDF del paper #3 que circula en el repositorio de la NSF aparece un DOI de plantilla (`doi.org/111`). Además, el DOI `10.1145/3465055`, que algunos buscadores asocian a ese paper, **corresponde a otro artículo** ("An Attentive Survey of Attention Models"). El DOI correcto según Crossref es **10.1145/3488375**.

---

## Cómo presentarlas el 27/11 (sugerencia de formato)

Una ficha por paper (media cara), con estos campos: **referencia IEEE · problema que aborda · método · resultado principal · aporte a nuestro proyecto (en qué módulo o prueba lo usamos)**. La última columna de la tabla de arriba ya resume ese aporte.
