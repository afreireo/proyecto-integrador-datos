# Módulo Curaduría y Entrenamiento ML (`curaduria/`)

Este módulo es responsable del procesamiento de datos en bruto (curaduría), de la ingeniería de características (NLP), y del entrenamiento y comparación de modelos de Machine Learning para clasificar correos electrónicos en español.

---

## 📊 Fuentes de Datos de Entrada (Datasets en Español)

El pipeline de curaduría procesa los siguientes conjuntos de datos locales localizados en [`datasets_espanol/`](file:///home/user/Workspace/proyecto-integrador-datos/curaduria/datasets_espanol):
1. **`spaphish.csv`**: Dataset académico con ~1,395 correos clasificados en español.
2. **`spearphishmx.csv`**: Corpus enfocado en ataques dirigidos (Spear Phishing) adaptados al contexto hispanohablante (~3,006 registros).

---

## ⚙️ Proceso de Curaduría (`curar_datos.py`)

El script realiza de forma secuencial las siguientes operaciones:
1. **Estandarización de Esquemas:** Mapea columnas dispares a un formato unificado de dos columnas: `texto_limpio` y `es_phishing` (donde `1` representa phishing y `0` representa un correo legítimo).
2. **Limpieza Textual (NLP):**
   * Remueve etiquetas HTML utilizando `BeautifulSoup4`.
   * Normaliza a minúsculas y elimina caracteres especiales o números con expresiones regulares.
   * Introduce placeholders genéricos (`URL_PLACEHOLDER`, `EMAIL_PLACEHOLDER`) para generalizar la detección de enlaces y correos.
   * Filtra palabras vacías (stop words) en español mediante `NLTK`.
3. **Exportación:** Genera el archivo consolidado en [`data_master/dataset_entrenamiento.csv`](file:///home/user/Workspace/proyecto-integrador-datos/curaduria/data_master/dataset_entrenamiento.csv) con **4,401** registros de alta calidad.

---

## 🤖 Entrenamiento y Comparación (`train.py` & `generar_resultados.py`)

* **`train.py`**: Divide el dataset (80% entrenamiento / 20% test estratificado), aplica vectorización TF-IDF con n-gramas de 1 a 3, entrena un clasificador **Random Forest** y un **SVM (SVC)**, compara sus métricas y serializa el modelo ganador en la carpeta de producción `motor-ml/model/`, actualizando a la vez las métricas oficiales en la base de datos de producción.
* **`generar_resultados.py`**: Script de apoyo para el entrenamiento que genera las matrices de confusión de ambos clasificadores para el reporte o diapositivas.
* **`plot_comparison.py`**: Genera un gráfico comparativo de barras de las métricas (`Accuracy`, `Precision`, `Recall`, `F1-score`) de los dos clasificadores.

---

## 📂 Archivos del Componente

* [`curar_datos.py`](file:///home/user/Workspace/proyecto-integrador-datos/curaduria/curar_datos.py): Pipeline de limpieza y normalización NLP.
* [`train.py`](file:///home/user/Workspace/proyecto-integrador-datos/curaduria/train.py): Script de entrenamiento comparativo y actualización de la base de datos.
* [`generar_resultados.py`](file:///home/user/Workspace/proyecto-integrador-datos/curaduria/generar_resultados.py): Genera las matrices de confusión como imágenes.
* [`plot_comparison.py`](file:///home/user/Workspace/proyecto-integrador-datos/curaduria/plot_comparison.py): Genera gráficos comparativos de métricas de rendimiento.
* [`REPORTE_CURADURIA.md`](file:///home/user/Workspace/proyecto-integrador-datos/curaduria/REPORTE_CURADURIA.md): Informe analítico del proceso de curaduría.
* [`datasets_espanol/`](file:///home/user/Workspace/proyecto-integrador-datos/curaduria/datasets_espanol): Datasets originales en formato CSV.
* [`data_master/`](file:///home/user/Workspace/proyecto-integrador-datos/curaduria/data_master): Destino del dataset maestro curado.
