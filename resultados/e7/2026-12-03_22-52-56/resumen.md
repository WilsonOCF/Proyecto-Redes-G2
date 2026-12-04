# E7 — Resultado (generado por analisis/e7.py)

Cargas completas (31/31): **120** de 120. Orden aleatorio (semilla 2026).

## Tiempo total de la página (ms)

| Condición | Proto | n ok / n | Mediana | IC 95 % | mín–máx | conexiones | Predicción | ¿Dentro? |
|---|---|---|---|---|---|---|---|---|
| fibra | H1 | 10/10 | 160 | 159–161 | 158–163 | 6 | 120–200 | sí |
| fibra | H2 | 10/10 | 129 | 129–130 | 128–130 | 1 | 100–170 | sí |
| fibra | H3 | 10/10 | 132 | 131–133 | 131–141 | 1 | 100–170 | sí |
| 4g (0,5 %) | H1 | 10/10 | 948 | 916–1029 | 905–1172 | 6 | 450–800 | no |
| 4g (0,5 %) | H2 | 10/10 | 749 | 704–1266 | 702–2418 | 1 | 450–800 | sí |
| 4g (0,5 %) | H3 | 10/10 | 771 | 739–875 | 708–2027 | 1 | 400–750 | no |
| mala 0 % | H1 | 10/10 | 4430 | 4274–4432 | 4271–4434 | 6 | 3200–4300 | no |
| mala 0 % | H2 | 10/10 | 3870 | 3869–3872 | 3868–3873 | 1 | 3200–4300 | sí |
| mala 0 % | H3 | 10/10 | 7814 | 7810–7819 | 3794–7821 | 1 | 3000–4100 | no |
| mala 3 % | H1 | 10/10 | 4999 | 4701–5328 | 4382–5555 | 6 | 4000–8000 | sí |
| mala 3 % | H2 | 10/10 | 11368 | 7113–14691 | 4255–16338 | 1 | 8000–15000 | sí |
| mala 3 % | H3 | 10/10 | 14809 | 9754–16551 | 4022–18623 | 1 | 8000–17000 | sí |

## Pruebas de Mann-Whitney (bilateral) y delta de Cliff

| Condición | Comparación | p | delta de Cliff | magnitud | ¿diferencia significativa (α = 0,05)? |
|---|---|---|---|---|---|
| fibra | H2 vs H3 | 0,0002 | -1,00 | grande | sí |
| fibra | H1 vs H2 | 0,0002 | 1,00 | grande | sí |
| fibra | H1 vs H3 | 0,0002 | 1,00 | grande | sí |
| 4g (0,5 %) | H2 vs H3 | 0,3447 | -0,26 | pequeño | no |
| 4g (0,5 %) | H1 vs H2 | 0,0257 | 0,60 | grande | sí |
| 4g (0,5 %) | H1 vs H3 | 0,0113 | 0,68 | grande | sí |
| mala 0 % | H2 vs H3 | 0,0028 | -0,80 | grande | sí |
| mala 0 % | H1 vs H2 | 0,0002 | 1,00 | grande | sí |
| mala 0 % | H1 vs H3 | 0,0028 | -0,80 | grande | sí |
| mala 3 % | H2 vs H3 | 0,2123 | -0,34 | mediano | no |
| mala 3 % | H1 vs H2 | 0,0028 | -0,80 | grande | sí |
| mala 3 % | H1 vs H3 | 0,0028 | -0,80 | grande | sí |

Delta de Cliff > 0: el primero tarda más que el segundo.

## ¿Los objetos terminan repartidos o a saltos? (15.º objeto / total)

| Condición | H1 | H2 | H3 | Mann-Whitney H2 vs H3 (p) |
|---|---|---|---|---|
| fibra | 0,81 | 0,80 | 0,80 | 0,3847 |
| 4g (0,5 %) | 0,79 | 0,77 | 0,77 | 0,7337 |
| mala 0 % | 0,70 | 0,67 | 0,75 | 0,0028 |
| mala 3 % | 0,70 | 0,56 | 0,82 | 0,0017 |
