import pandas as pd
import nltk
from nltk.corpus import stopwords
import re
from bs4 import BeautifulSoup
import os

# --- DESCARGA DE RECURSOS NLTK ---
# Descargamos el conjunto de palabras vacías (stop words) en español.
# Estas son palabras como "el", "la", "de", "que" que se eliminan porque no aportan valor predictivo.
try:
    nltk.data.find('corpora/stopwords')
except LookupError:
    nltk.download('stopwords')

# --- FUNCIÓN DE LIMPIEZA DE TEXTO (NLP) ---
def limpiar_texto(texto):
    """
    Limpia y normaliza el texto de un correo.
    Aplica: BeautifulSoup para HTML, Regex para caracteres y placeholders, y NLTK para stop words.
    """
    if not isinstance(texto, str):
        return ""
    
    # 1. Eliminar etiquetas HTML (como <p>, <a>, etc.)
    texto = BeautifulSoup(texto, "html.parser").get_text()
    
    # 2. Convertir todo el texto a minúsculas
    texto = texto.lower()
    
    # 3. Reemplazar correos electrónicos y URLs por etiquetas genéricas (placeholders)
    # Esto ayuda al modelo a identificar la presencia de un enlace sin importar la dirección exacta.
    texto = re.sub(r'\S+@\S+', 'EMAIL_PLACEHOLDER', texto)
    texto = re.sub(r'http\S+|www\S+', 'URL_PLACEHOLDER', texto)
    
    # 4. Quitar caracteres especiales, puntuación y números (dejamos solo letras en español)
    texto = re.sub(r'[^a-záéíóúñ ]', ' ', texto)
    
    # 5. Eliminar espacios en blanco múltiples
    texto = ' '.join(texto.split())
    
    # 6. Eliminar Stop Words en español
    stop_words = set(stopwords.words('spanish'))
    palabras = texto.split()
    palabras_filtradas = [w for w in palabras if w not in stop_words]
    
    return ' '.join(palabras_filtradas)

# --- PROCESAMIENTO DE DATASETS ---
def curar_datasets():
    """
    Carga los datasets en español, los unifica, limpia su texto y los guarda en un archivo maestro.
    """
    base_dir = os.path.abspath(os.path.dirname(__file__))
    path_es = os.path.join(base_dir, "datasets_espanol")
    path_master = os.path.join(base_dir, "data_master")
    
    # Crear carpeta destino para el dataset maestro si no existe
    if not os.path.exists(path_master):
        os.makedirs(path_master)

    lista_datasets = []

    # 1. Cargar y Curar el Dataset SpaPhish (separador por comas)
    print("[*] Procesando SpaPhish...")
    df_spa = pd.read_csv(f"{path_es}/spaphish.csv", sep=',', on_bad_lines='skip') 
    # Unimos asunto (subject) y cuerpo (body) del mensaje
    df_spa['texto_completo'] = df_spa['subject'].fillna('') + " " + df_spa['body'].fillna('')
    # Aplicamos la limpieza NLP
    df_spa['texto_limpio'] = df_spa['texto_completo'].apply(limpiar_texto)
    # Renombramos y filtramos columnas
    df_spa = df_spa[['texto_limpio', 'Label']].rename(columns={'Label': 'es_phishing'})
    lista_datasets.append(df_spa)

    # 2. Cargar y Curar el Dataset SpearPhishMX (separador por punto y coma)
    print("[*] Procesando SpearPhishMX...")
    df_mx = pd.read_csv(f"{path_es}/spearphishmx.csv", sep=';', on_bad_lines='skip')
    # Unimos asunto (asunto) y cuerpo (cuerpo_sanitizado) del mensaje
    df_mx['texto_completo'] = df_mx['asunto'].fillna('') + " " + df_mx['cuerpo_sanitizado'].fillna('')
    # Aplicamos la limpieza NLP
    df_mx['texto_limpio'] = df_mx['texto_completo'].apply(limpiar_texto)
    # Renombramos y filtramos columnas
    df_mx = df_mx[['texto_limpio', 'etiqueta']].rename(columns={'etiqueta': 'es_phishing'})
    lista_datasets.append(df_mx)

    # 3. Unificar los datasets cargados
    print("[*] Unificando datasets...")
    dataset_final = pd.concat(lista_datasets, ignore_index=True)
    
    # Eliminar posibles filas que quedaron vacías tras la limpieza
    dataset_final = dataset_final[dataset_final['texto_limpio'] != '']
    
    # Mostrar estadísticas básicas del dataset resultante
    print(f"[+] Total de registros: {len(dataset_final)}")
    print(f"[+] Distribución de clases:\n{dataset_final['es_phishing'].value_counts()}")

    # Guardar el dataset maestro unificado en formato CSV
    output_path = f"{path_master}/dataset_entrenamiento.csv"
    dataset_final.to_csv(output_path, index=False)
    print(f"[+] ¡Curaduría completada con éxito! Guardado en: {output_path}")

if __name__ == "__main__":
    curar_datasets()
