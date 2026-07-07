import streamlit as st
from supabase import create_client
import json
import re

# 1. Configuración de conexión a Supabase
SUPABASE_URL = "https://etobypmnmficcmrvkyvt.supabase.co"
SUPABASE_KEY = "sb_publishable__ii_AVtoKya-47b7XCiNMw_fMwV85-l"
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

st.set_page_config(page_title="Educ.paes - Plataforma Interactiva", layout="centered")
st.title("📚 Educ.paes - Banco de Preguntas")

# ==========================================
# PARSER Y LIMPIADOR AVANZADO DE LATEX (KaTeX)
# ==========================================
def preparar_latex(texto):
    """
    Limpia y adapta código LaTeX complejo y comandos obsoletos para asegurar
    un renderizado impecable en el motor web de Streamlit.
    """
    if not isinstance(texto, str):
        return texto
    
    # 1. Corregir bloques de ecuaciones puros \[ \] a entornos $$ $$
    texto = texto.replace('\\[', '$$').replace('\\]', '$$')
    
    # 2. Sanitizar el comando \checkmark, \checkmark\ y variantes de check/cross
    texto = re.sub(r'\\checkmark\\?\s?', ' ✅ ', texto)
    texto = texto.replace('\\xmark', ' ❌ ')
    texto = texto.replace('✗', ' ❌ ')
    
    # 3. Eliminar espacios duplicados escapados de LaTeX ('\ ') que rompen el procesador
    texto = texto.replace('\\ ', ' ')
    texto = texto.replace('\\,', ' ')
    
    # 4. Traducir comandos de texto LaTeX nativos a formato Markdown compatible
    texto = re.sub(r'\\textbf\{([^}]+)\}', r'**\1**', texto)
    texto = re.sub(r'\\textit\{([^}]+)\}', r'*\1*', texto)
    
    return texto

def parsear_json(campo):
    if isinstance(campo, str):
        try:
            return json.loads(campo)
        except json.JSONDecodeError:
            return {}
    return campo if campo else {}

# ==========================================
# BARRA LATERAL (FILTROS)
# ==========================================
st.sidebar.header("🔍 Filtros del Banco")
ejes_disponibles = ["Todos", "Números", "Álgebra y Funciones", "Geometría", "Probabilidad y Estadística"]
area_seleccionada = st.sidebar.selectbox("Selecciona un Eje Temático:", ejes_disponibles)

# ==========================================
# CONTROL DE ESTADO (SESSION STATE)
# ==========================================
# Evita que las preguntas desaparezcan al hacer clic en las alternativas
if "preguntas" not in st.session_state:
    st.session_state.preguntas = []

def cargar_datos():
    query = supabase.table("preguntas").select("*")
    if area_seleccionada != "Todos":
        query = query.eq("metadatos->>eje", area_seleccionada)
    response = query.limit(5).execute()
    st.session_state.preguntas = response.data

if st.sidebar.button('🚀 Cargar / Actualizar Preguntas', on_click=cargar_datos):
    st.sidebar.success("Preguntas cargadas con éxito.")

# ==========================================
# RENDERIZADO DEL GRAFO DE PREGUNTAS
# ==========================================
if st.session_state.preguntas:
    for idx, item in enumerate(st.session_state.preguntas):
        qid = item.get('id_pregunta', f"q_{idx}")
        
        # --- Enunciado y Metadatos ---
        st.subheader(f"Pregunta {item.get('numero', '')} - {item.get('examen', '')} ({item.get('anio', '')})")
        
        meta = parsear_json(item.get('metadatos'))
        if meta:
            st.caption(f"🏷️ **Eje:** {meta.get('eje', 'N/A')} | **Unidad:** {meta.get('unidad', 'N/A')} | **Tema:** {meta.get('tema', 'N/A')}")
        
        enunciado = parsear_json(item.get('enunciado'))
        contexto = preparar_latex(enunciado.get('contexto', ''))
        pregunta_txt = preparar_latex(enunciado.get('pregunta', ''))
        imagen = enunciado.get('recurso_visual', '')
        
        if contexto:
            st.markdown(contexto)
        
        # Renderizado de recursos visuales (Imágenes)
        if imagen and imagen.strip() != "":
            st.image(imagen_url, width=None) # O simplemente elimina el parámetro si quieres el ancho por defecto
            # Para forzar que ocupe el contenedor:
            st.image(imagen_url, use_container_width=True)
            
        if pregunta_txt:
            st.markdown(f"**{pregunta_txt}**")
            
        st.write("")
        
        # --- Extracción Inteligente de Alternativas (Doble Capa de Seguridad) ---
        # Si no están en la raíz, se buscan dentro del objeto enunciado (Compatibilidad total con tu B BDD)
        alternativas = parsear_json(item.get('alternativas'))
        if not alternativas:
            alternativas = parsear_json(enunciado.get('alternativas'))
            
        if alternativas:
            st.markdown("### Selecciona tu opción:")
            
            # Renderizado visual de las alternativas en formato de texto enriquecido (LaTeX activo)
            for letra, texto in alternativas.items():
                st.markdown(preparar_latex(f"**{letra})** {texto}"))
            
            # --- Modo Quiz: Bloques de Selección Interactiva ---
            opciones_letras = list(alternativas.keys())
            
            # Fila de selección en formato horizontal
            seleccion_usuario = st.radio(
                "¿Cuál es tu respuesta final?",
                options=opciones_letras,
                index=None,
                horizontal=True,
                key=f"radio_{qid}"
            )
            
            # Sistema de Comprobación y Feedback de Distractores Dinámico
            if st.button("Comprobar Respuesta 🎯", key=f"btn_{qid}"):
                if seleccion_usuario is None:
                    st.warning("⚠️ Por favor, selecciona una opción antes de comprobar.")
                else:
                    clave_correcta = item.get('clave_correcta', '')
                    
                    if seleccion_usuario == clave_correcta:
                        st.success(f"¡Excelente! La alternativa **{seleccion_usuario}** es Correcta. 🎉")
                        st.balloons()
                    else:
                        st.error(f"Incorrecto. La opción **{seleccion_usuario}** no es la acertada.")
                        
                        # Mapeo del distractor exacto seleccionado por el estudiante
                        distractores = item.get('distractores', [])
                        if isinstance(distractores, str):
                            distractores = parsear_json(distractores)
                        
                        # Conversión ASCII para emparejar A->0, B->1, C->2, D->3
                        idx_distractor = ord(seleccion_usuario.upper()) - 65
                        
                        if distractores and 0 <= idx_distractor < len(distractores):
                            feedback_error = preparar_latex(distractores[idx_distractor])
                            st.warning(f"💡 **Análisis del error (Opción {seleccion_usuario}):**\n\n{feedback_error}")

        # --- Solucionario Completo y Análisis Teórico ---
        with st.expander("📖 Ver Solucionario y Análisis Pedagógico"):
            st.success(f"**Clave Correcta Oficial:** {item.get('clave_correcta')}")
            
            analisis = parsear_json(item.get('analisis_teorico'))
            if analisis:
                st.info(f"🧠 **Análisis del Ítem:** {preparar_latex(analisis.get('explicacion', ''))}")
            
            st.markdown("#### 📝 Desarrollo Paso a Paso")
            procedimiento = item.get('procedimiento_detallado', [])
            if isinstance(procedimiento, str):
                procedimiento = parsear_json(procedimiento)
                
            for i, paso in enumerate(procedimiento):
                st.markdown(preparar_latex(f"**Paso {i+1}:** {paso}"))
                
            errores = item.get('errores_frecuentes', [])
            if isinstance(errores, str):
                errores = parsear_json(errores)
            if errores:
                st.markdown("#### ⚠️ Errores Típicos detectados en esta pregunta")
                for err in errores:
                    st.error(preparar_latex(err))
                    
        st.divider()
else:
    st.info("💡 Usa la barra lateral izquierda y haz clic en **'Cargar Preguntas'** para empezar la simulación.")
