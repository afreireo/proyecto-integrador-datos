import re
import nltk
from bs4 import BeautifulSoup
from nltk.corpus import stopwords

# --- VERIFICACIÓN DE RECURSOS NLTK ---
try:
    nltk.data.find('corpora/stopwords')
except LookupError:
    nltk.download('stopwords')

def limpiar_texto(texto):
    """
    Pipeline de preprocesamiento de lenguaje natural (NLP) para normalización de correos.
    Esta función es el estándar compartido para la limpieza en entrenamiento e inferencia.
    """
    if not isinstance(texto, str):
        return ""
    
    # 1. Quitar marcas HTML ( Beautiful Soup )
    texto = BeautifulSoup(texto, "html.parser").get_text()
    
    # 2. Conversión a letras minúsculas
    texto = texto.lower()
    
    # 3. Sustitución de correos y enlaces por marcadores genéricos (Placeholders)
    # Evita sobreajustes y simplifica la estructura semántica
    texto = re.sub(r'\S+@\S+', 'EMAIL_PLACEHOLDER', texto)
    texto = re.sub(r'http\S+|www\S+', 'URL_PLACEHOLDER', texto)
    
    # 4. Excluir caracteres especiales, puntuación y números
    texto = re.sub(r'[^a-záéíóúñ ]', ' ', texto)
    
    # 5. Remover espacios múltiples redundantes
    texto = ' '.join(texto.split())
    
    # 6. Filtrar Stop Words en español usando NLTK
    stop_words = set(stopwords.words('spanish'))
    palabras = texto.split()
    palabras_filtradas = [w for w in palabras if w not in stop_words]
    
    return ' '.join(palabras_filtradas)
