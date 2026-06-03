# PSIB2026Q1-TPI-Grupo11-Cobian_Obeid_Perelstein

Trabajo práctico integrador de Procesamiento de Señales e Imágenes Biomédicas. El proyecto analiza imágenes de ecografía mamaria del dataset BUSI, con foco en selección de casos, preprocesamiento, segmentación semi-automática y caracterización cuantitativa de lesiones benignas y malignas.

## Estructura general

El pipeline está organizado en módulos numerados dentro de la carpeta `src/`.

La carpeta `data/` no se versiona en GitHub. Debe estar disponible localmente para ejecutar el proyecto desde cero. Los resultados derivados sí se guardan en `outputs/`.

Carpetas principales:

```text
src/                         códigos del pipeline
src/legacy/                  códigos preliminares o de prueba
data/raw/                    dataset original, no versionado
data/processed/              datos procesados, no versionados
outputs/tables/              tablas generadas
outputs/figures/             figuras generadas
outputs/segmentation_gui/    segmentaciones guardadas desde la GUI
```

## Requisitos

Crear y activar un entorno virtual:

```powershell
python -m venv .venv
.venv\Scripts\activate
```

Instalar dependencias:

```powershell
pip install -r requirements.txt
```

Dependencias principales:

```text
numpy
pandas
matplotlib
opencv-python
scikit-image
PySide6
```

## Orden de ejecución

### Módulo 01: carga y exploración inicial

```powershell
python src\01_data_loading_exploration.py
```

Este módulo carga la estructura del dataset BUSI, verifica imágenes y máscaras, y genera una exploración inicial del conjunto de datos.

Salidas principales:

```text
outputs/tables/
outputs/figures/
```

### Módulo 02: selección y caracterización del subconjunto

```powershell
python src\02_select_and_characterize_subset.py
```

Selecciona un subconjunto de imágenes benignas y malignas, evitando casos con más de una máscara o lesión asociada. Además calcula estadísticas iniciales por grupo, como intensidad media, desvío, asimetría, curtosis, área de lesión, intensidad media dentro y fuera de la lesión, y contraste lesión/fondo.

Salidas principales:

```text
data/processed/selected_subset/
outputs/tables/
outputs/figures/
```

### Módulo 03: comparación de preprocesamientos

```powershell
python src\03_preprocessing_comparison.py
```

Aplica y compara preprocesamientos sobre las imágenes seleccionadas. Evalúa reducción de speckle, energía de altas frecuencias y contraste lesión/fondo. El preprocesamiento bilateral robusto es el que se utiliza para la etapa de segmentación.

Salidas principales:

```text
data/processed/preprocessed/robust_bilateral/
outputs/tables/
outputs/figures/preprocessing_comparison/
```

### Módulo 04: segmentación semi-automática con GUI

```powershell
python src\04_segmentation_GUI_v6_partial_accumulation.py
```

Abre una interfaz gráfica local para segmentar lesiones sobre las imágenes preprocesadas con el método bilateral.

La GUI permite:

```text
cargar imagen preprocesada
cargar máscara manual automáticamente
dibujar una ROI
elegir método de segmentación
elegir realce para segmentar
elegir tipo de lesión: hipoecoica, hiperecoica o similar
elegir apertura, cierre y orden morfológico
agregar segmentaciones parciales
calcular Dice, Jaccard, sensibilidad y precisión
guardar la máscara final
```

Métodos incluidos:

```text
region growing
umbral local
Chan-Vese
```

La opción `Agregar parcial` permite construir una máscara final como unión de varias segmentaciones:

```text
M_final = M_1 OR M_2 OR ... OR M_n
```

Salidas principales:

```text
outputs/segmentation_gui/
```

Cada segmentación guardada contiene:

```text
image_preprocessed.png
manual_mask.png
predicted_mask.png
comparison_overlay.png
metrics_and_parameters.json
```

### Módulo 05: texturas GLCM de la lesión

```powershell
python src\05_texture_glcm_features.py
```

Calcula atributos de textura dentro de la lesión usando tanto la máscara manual como la máscara predicha.

Atributos calculados:

```text
homogeneidad / IDM
contraste
entropía
correlación
```

Configuración usada:

```text
distancias: 1 y 4 píxeles
ángulos: 0° y 90°
cuantización: 32 niveles de gris
```

Salidas principales:

```text
outputs/tables/05_glcm_manual_per_image.csv
outputs/tables/05_glcm_predicted_per_image.csv
outputs/tables/05_glcm_manual_summary.csv
outputs/tables/05_glcm_predicted_summary.csv

outputs/figures/05_glcm_manual_summary.png
outputs/figures/05_glcm_predicted_summary.png
```

### Módulo 06: caracterización ecográfica de la lesión

```powershell
python src\06_lesion_ecographic_characterization.py
```

Calcula atributos ecográficos y morfológicos sobre la máscara manual y sobre la máscara predicha.

Atributos calculados:

```text
intensidad relativa lesión/fondo
irregularidad del borde
orientación de la lesión como relación ancho/alto
intensidad media en banda perilesional
diferencia de intensidad media entre banda perilesional y lesión
```

La banda perilesional se define como:

```text
B_peri = dilate(M, r) - M
```

con radio adaptativo:

```text
D_eq = 2 * sqrt(A / pi)
r = max(5, min(20, 0.10 * D_eq))
```

Salidas principales:

```text
outputs/tables/06_characterization_manual_per_image.csv
outputs/tables/06_characterization_predicted_per_image.csv
outputs/tables/06_characterization_manual_summary.csv
outputs/tables/06_characterization_predicted_summary.csv

outputs/figures/06_characterization_manual_summary.png
outputs/figures/06_characterization_predicted_summary.png
```

### Módulo 07: visualizador individual de resultados

```powershell
python src\07_single_case_feature_viewer_GUI.py
```

Abre una interfaz gráfica para inspeccionar una segmentación individual. El usuario debe seleccionar una carpeta dentro de:

```text
outputs/segmentation_gui/
```

La interfaz muestra:

```text
imagen preprocesada
máscara manual
máscara predicha
overlay comparativo
tipo de segmentación usada
atributos calculados para esa imagen
```

Reporta, para máscara manual y predicha:

```text
atributos GLCM promedio
intensidad relativa lesión/fondo
irregularidad del borde
orientación ancho/alto
diferencia de intensidad entre banda perilesional y lesión
```

## Pipeline completo

Para reproducir el análisis completo desde cero, ejecutar:

```powershell
python src\01_data_loading_exploration.py
python src\02_select_and_characterize_subset.py
python src\03_preprocessing_comparison.py
python src\04_segmentation_GUI_v6_partial_accumulation.py
python src\05_texture_glcm_features.py
python src\06_lesion_ecographic_characterization.py
python src\07_single_case_feature_viewer_GUI.py
```

El módulo 04 requiere interacción manual mediante GUI, por lo que no es completamente automático.

## Códigos heredados

La carpeta `src/legacy/` contiene scripts preliminares usados durante el desarrollo. No forman parte del pipeline final, pero se conservan como respaldo.

## Nota sobre los datos

El dataset original no se sube al repositorio. La carpeta `data/` debe agregarse localmente con la estructura esperada por los scripts. Los resultados generados por el pipeline se guardan en `outputs/`.
