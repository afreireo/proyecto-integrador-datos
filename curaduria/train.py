import os
import sqlite3
import pandas as pd
import joblib
from sklearn.model_selection import train_test_split
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.ensemble import RandomForestClassifier
from sklearn.svm import SVC
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score

def comparar_y_entrenar():
    # 1. Configurar rutas de archivos
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    dataset_path = os.path.join(base_dir, "curaduria", "data_master", "dataset_entrenamiento.csv")
    db_path = os.path.join(base_dir, "data", "phishing_control.db")
    model_dir = os.path.join(base_dir, "motor-ml", "model")
    
    print(f"[*] Cargando dataset de entrenamiento desde: {dataset_path}")
    df = pd.read_csv(dataset_path)
    
    # 2. Limpieza básica de registros nulos o inválidos
    df = df.dropna(subset=['texto_limpio', 'es_phishing'])
    X = df['texto_limpio']
    y = df['es_phishing']
    
    print(f"[*] Total de registros cargados: {len(df)}")
    print(f"[*] Distribución de clases (0: Seguro, 1: Phishing): {y.value_counts().to_dict()}")
    
    # 3. División del dataset (80% Entrenamiento, 20% Prueba)
    # stratify=y asegura proporciones de clases idénticas en ambos conjuntos
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    # 4. Vectorización del texto usando TF-IDF (Frecuencia de Término - Frecuencia Inversa de Documento)
    # Convierte el texto limpio en vectores numéricos basados en la importancia de las palabras
    print("[*] Vectorizando texto con TF-IDF (n-gramas del 1 al 3)...")
    vectorizer = TfidfVectorizer(max_features=10000, sublinear_tf=True, ngram_range=(1, 3), min_df=2)
    X_train_vec = vectorizer.fit_transform(X_train)
    X_test_vec = vectorizer.transform(X_test)
    
    # 5. Modelo 1: Random Forest (Bosques Aleatorios)
    print("[*] Entrenando Random Forest...")
    rf = RandomForestClassifier(n_estimators=300, random_state=42, n_jobs=-1, class_weight='balanced')
    rf.fit(X_train_vec, y_train)
    rf_preds = rf.predict(X_test_vec)
    
    rf_metrics = {
        'accuracy': accuracy_score(y_test, rf_preds),
        'precision': precision_score(y_test, rf_preds),
        'recall': recall_score(y_test, rf_preds),
        'f1': f1_score(y_test, rf_preds)
    }
    
    # 6. Modelo 2: SVM (Máquinas de Vectores de Soporte)
    print("[*] Entrenando SVM (SVC lineal)...")
    svm = SVC(kernel='linear', C=5.0, probability=True, random_state=42, class_weight='balanced')
    svm.fit(X_train_vec, y_train)
    svm_preds = svm.predict(X_test_vec)
    
    svm_metrics = {
        'accuracy': accuracy_score(y_test, svm_preds),
        'precision': precision_score(y_test, svm_preds),
        'recall': recall_score(y_test, svm_preds),
        'f1': f1_score(y_test, svm_preds)
    }
    
    # 7. Comparación de Métricas en Consola
    print("\n" + "="*50)
    print("      TABLA COMPARATIVA DE CLASIFICADORES")
    print("="*50)
    print(f"{'Métrica':<15} | {'Random Forest':<15} | {'SVM (SVC)':<15}")
    print("-"*50)
    for m in ['accuracy', 'precision', 'recall', 'f1']:
        print(f"{m.capitalize():<15} | {rf_metrics[m]:.4f}          | {svm_metrics[m]:.4f}")
    print("="*50)
    
    # 8. Selección del mejor modelo basado en F1-Score
    best_model_name = "SVM" if svm_metrics['f1'] > rf_metrics['f1'] else "RandomForest"
    best_model = svm if best_model_name == "SVM" else rf
    best_metrics = svm_metrics if best_model_name == "SVM" else rf_metrics
    
    print(f"\n[+] Modelo seleccionado: {best_model_name} (F1-Score: {best_metrics['f1']:.4f})")
    
    # 9. Serialización del modelo y vectorizador
    os.makedirs(model_dir, exist_ok=True)
    model_path = os.path.join(model_dir, "model.joblib")
    vectorizer_path = os.path.join(model_dir, "vectorizer.joblib")
    
    print(f"[*] Guardando modelo en: {model_path}")
    joblib.dump(best_model, model_path)
    print(f"[*] Guardando vectorizador en: {vectorizer_path}")
    joblib.dump(vectorizer, vectorizer_path)
    
    # 10. Actualización de métricas en la base de datos SQLite
    if os.path.exists(db_path):
        print(f"[*] Actualizando métricas oficiales en base de datos: {db_path}")
        try:
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO modelo_metricas (id, precision, exhaustividad, f1_score, updated_at)
                VALUES (1, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(id) DO UPDATE SET
                    precision=excluded.precision,
                    exhaustividad=excluded.exhaustividad,
                    f1_score=excluded.f1_score,
                    updated_at=CURRENT_TIMESTAMP
            """, (best_metrics['precision'], best_metrics['recall'], best_metrics['f1']))
            conn.commit()
            conn.close()
            print("[+] Métricas actualizadas exitosamente en SQLite.")
        except Exception as e:
            print(f"[!] Error al escribir en base de datos: {e}")
    else:
        print(f"[!] Advertencia: No se encontró la DB en {db_path}.")
        
    print("[+] Entrenamiento y exportación finalizados con éxito.")

if __name__ == "__main__":
    comparar_y_entrenar()
