import os
import time
import joblib
from nlp_cleaner import limpiar_texto

# Definición de rutas del modelo y vectorizador serializados (.joblib)
MODEL_PATH = os.path.join(os.path.dirname(__file__), "model", "model.joblib")
VECTORIZER_PATH = os.path.join(os.path.dirname(__file__), "model", "vectorizer.joblib")

# Variables globales para guardar en caché los objetos cargados en memoria
model = None
vectorizer = None

def cargar_modelo():
    """
    Carga el clasificador SVM y el vectorizador TF-IDF desde el disco.
    Optimiza el arranque mediante carga diferida (lazy loading).
    """
    global model, vectorizer
    if os.path.exists(MODEL_PATH) and os.path.exists(VECTORIZER_PATH):
        print("[*] Cargando modelo ML y vectorizador de producción...")
        model = joblib.load(MODEL_PATH)
        vectorizer = joblib.load(VECTORIZER_PATH)
    else:
        print("[!] ADVERTENCIA: No se encontraron los archivos del modelo entrenado.")

# Carga inicial al importar el módulo
cargar_modelo()

def predecir_correo(subject: str, body: str):
    """
    Recibe el asunto y cuerpo de un correo, realiza el preprocesamiento NLP,
    transforma el texto a vectores TF-IDF y predice la probabilidad de phishing.
    Retorna: (score_phishing, tiempo_inferencia_ms)
    """
    global model, vectorizer
    # Fallback si por alguna razón no se han cargado los modelos
    if model is None or vectorizer is None:
        cargar_modelo()
        if model is None or vectorizer is None:
            return None, 0.0
            
    start_time = time.time()
    
    # 1. Unificar asunto y cuerpo
    texto_completo = f"{subject} {body}"
    
    # 2. Aplicar limpieza NLP estandarizada
    texto_limpio = limpiar_texto(texto_completo)
    
    # 3. Vectorización TF-IDF
    features = vectorizer.transform([texto_limpio])
    
    # 4. Predicción probabilística (retorna array de [prob_seguro, prob_phishing])
    probabilities = model.predict_proba(features)[0]
    score = float(probabilities[1])  # Probabilidad de clase 1 (phishing)
    
    # 5. Cálculo de latencia en milisegundos
    inf_time = (time.time() - start_time) * 1000
    
    return score, inf_time
