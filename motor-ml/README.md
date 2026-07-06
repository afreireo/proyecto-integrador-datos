# Motor de Inferencia y NLP (`motor-ml/`)

Este módulo se encarga de cargar el modelo entrenado y procesar en tiempo real los correos entrantes para realizar predicciones de probabilidad de phishing.

---

## ⚙️ Componentes Principales

1. **Limpieza en Producción (`nlp_cleaner.py`)**:
   * Implementa una versión optimizada del pipeline de preprocesamiento textual (NLP) para procesar correos electrónicos individuales entrantes.
   * Remueve etiquetas HTML, signos de puntuación, números y stop words en español, y sustituye enlaces y emails por placeholders.

2. **Carga y Predicción (`engine.py`)**:
   * Carga el modelo de Machine Learning (`model.joblib`) y el vectorizador TF-IDF (`vectorizer.joblib`) serializados en memoria.
   * Expone la función `predecir_correo(subject, body)` que recibe el asunto y el cuerpo del correo electrónico, los procesa y devuelve el score probabilístico de phishing (de 0.0 a 1.0) y la latencia del proceso de inferencia.

3. **Modelos Guardados (`model/`)**:
   * Contiene los archivos `.joblib` generados durante la fase de entrenamiento que representan el modelo activo en producción.

---

## 📂 Archivos del Componente

* [`nlp_cleaner.py`](file:///home/user/Workspace/proyecto-integrador-datos/motor-ml/nlp_cleaner.py): Módulo de limpieza y normalización NLP en producción.
* [`engine.py`](file:///home/user/Workspace/proyecto-integrador-datos/motor-ml/engine.py): Cargador del modelo y motor de cálculo de inferencia.
* [`model/`](file:///home/user/Workspace/proyecto-integrador-datos/motor-ml/model): Directorio que almacena los archivos binarios serializados (`model.joblib` y `vectorizer.joblib`).
