import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import classification_report, confusion_matrix
import warnings
warnings.filterwarnings('ignore')


# CARGAR Y PREPARAR DATOS


df = pd.read_csv('Data/pedidos_ND_revisar.csv', encoding='utf-8-sig')

print("="*80)
print("SISTEMA DE PRIORIZACIÓN CON MACHINE LEARNING")
print("="*80)

# Identificar estados críticos por línea
df['SIN_STOCK'] = (
    (df['ESTADO'] == 0) | 
    (df['ZONE'].isna()) | 
    (df['ZONE'] == '') | 
    (df['ZONE'].str.strip() == '')
).astype(int)

df['REQUIERE_REABASTO'] = (df['ESTADO'] == 3).astype(int)
df['EN_PROCESO_REABASTO'] = (df['ESTADO'] == 2).astype(int)
df['CON_STOCK_OK'] = (df['ESTADO'] == 4).astype(int)


# AGREGAR MÉTRICAS POR DO


do_metrics = df.groupby('DO').agg({
    'LINEA_PEDIDO_ID': 'count',
    'SIN_STOCK': 'sum',
    'REQUIERE_REABASTO': 'sum',
    'EN_PROCESO_REABASTO': 'sum',
    'CON_STOCK_OK': 'sum',
    'DISPONIBLE_REAL': 'sum',
    'DEFICIT': 'sum',
    'ON_HAND': 'sum',
    'ASSIGNABLE_TASKS': 'mean',
    'THROUGHPUT': 'mean',
    'CURRENT_TASKS': 'mean',
    'PUNTAJE_PROMEDIO_DO': 'first',
}).rename(columns={'LINEA_PEDIDO_ID': 'TOTAL_LINEAS'})

# Calcular porcentajes y features
do_metrics['PCT_SIN_STOCK'] = (do_metrics['SIN_STOCK'] / do_metrics['TOTAL_LINEAS']) * 100
do_metrics['PCT_REQUIERE_REABASTO'] = (do_metrics['REQUIERE_REABASTO'] / do_metrics['TOTAL_LINEAS']) * 100
do_metrics['PCT_EN_PROCESO_REABASTO'] = (do_metrics['EN_PROCESO_REABASTO'] / do_metrics['TOTAL_LINEAS']) * 100
do_metrics['PCT_CON_STOCK'] = (do_metrics['CON_STOCK_OK'] / do_metrics['TOTAL_LINEAS']) * 100

do_metrics['TIENE_SIN_STOCK'] = (do_metrics['SIN_STOCK'] >= 1).astype(int)
do_metrics['TIENE_REQUIERE_REABASTO'] = (do_metrics['REQUIERE_REABASTO'] >= 1).astype(int)
do_metrics['TIENE_EN_PROCESO'] = (do_metrics['EN_PROCESO_REABASTO'] >= 1).astype(int)
do_metrics['TODO_CON_STOCK'] = (do_metrics['CON_STOCK_OK'] == do_metrics['TOTAL_LINEAS']).astype(int)


# GENERAR ETIQUETAS CON TU SISTEMA DE REGLAS (Solo para entrenamiento)


def asignar_categoria_prioridad(row):
    """Sistema de reglas original para generar etiquetas de entrenamiento"""
    if row['TIENE_SIN_STOCK'] == 1:
        return 4  # BAJA
    if row['TIENE_EN_PROCESO'] == 1:
        return 1  # ALTA
    if row['TODO_CON_STOCK'] == 1:
        return 1  # ALTA
    if row['TIENE_REQUIERE_REABASTO'] == 1:
        return 2  # MEDIA-ALTA
    return 3  # MEDIA

# Generar etiquetas (esto sería tu "ground truth" para entrenar)
do_metrics['CATEGORIA_REAL'] = do_metrics.apply(asignar_categoria_prioridad, axis=1)


# PREPARAR FEATURES PARA ML


# Seleccionar features (variables de entrada para el modelo)
feature_cols = [
    'DISPONIBLE_REAL',
    'ASSIGNABLE_TASKS',
    'PUNTAJE_PROMEDIO_DO',
    'PCT_CON_STOCK',
    'TOTAL_LINEAS',
    'DEFICIT',
    'ON_HAND',
    'THROUGHPUT',
    'CURRENT_TASKS',
    'PCT_SIN_STOCK',
    'PCT_REQUIERE_REABASTO',
    'PCT_EN_PROCESO_REABASTO',
    'TIENE_SIN_STOCK',
    'TIENE_REQUIERE_REABASTO',
    'TIENE_EN_PROCESO',
    'TODO_CON_STOCK'
]

X = do_metrics[feature_cols].fillna(0)
y = do_metrics['CATEGORIA_REAL']

print(f"\n✓ Features preparados: {X.shape}")
print(f"✓ Distribución de categorías:")
print(y.value_counts().sort_index())


# DIVIDIR DATOS EN ENTRENAMIENTO Y PRUEBA


X_train, X_test, y_train, y_test = train_test_split(
    X, y, 
    test_size=0.2,  # 20% para prueba
    random_state=42,
    stratify=y  # Mantener proporción de categorías
)

print(f"\n✓ Datos de entrenamiento: {X_train.shape[0]} DOs")
print(f"✓ Datos de prueba: {X_test.shape[0]} DOs")

# NORMALIZAR FEATURES

scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(X_train)
X_test_scaled = scaler.transform(X_test)

# ENTRENAR MODELOS DE MACHINE LEARNING

print(f"\n{'='*80}")
print("ENTRENANDO MODELOS DE MACHINE LEARNING")
print(f"{'='*80}")

# Modelo 1: Random Forest
print("\n1. Random Forest Classifier...")
rf_model = RandomForestClassifier(
    n_estimators=100,      # 100 árboles
    max_depth=10,          # Profundidad máxima
    min_samples_split=5,   # Mínimo de muestras para dividir
    random_state=42,
    n_jobs=-1              # Usar todos los cores
)
rf_model.fit(X_train_scaled, y_train)

# Evaluar Random Forest
rf_score_train = rf_model.score(X_train_scaled, y_train)
rf_score_test = rf_model.score(X_test_scaled, y_test)
print(f"   ✓ Precisión entrenamiento: {rf_score_train:.2%}")
print(f"   ✓ Precisión prueba: {rf_score_test:.2%}")

# Modelo 2: Gradient Boosting
print("\n2. Gradient Boosting Classifier...")
gb_model = GradientBoostingClassifier(
    n_estimators=100,
    learning_rate=0.1,
    max_depth=5,
    random_state=42
)
gb_model.fit(X_train_scaled, y_train)

gb_score_train = gb_model.score(X_train_scaled, y_train)
gb_score_test = gb_model.score(X_test_scaled, y_test)
print(f"   ✓ Precisión entrenamiento: {gb_score_train:.2%}")
print(f"   ✓ Precisión prueba: {gb_score_test:.2%}")

# Seleccionar mejor modelo
if rf_score_test > gb_score_test:
    best_model = rf_model
    model_name = "Random Forest"
else:
    best_model = gb_model
    model_name = "Gradient Boosting"

print(f"\n✓ Mejor modelo: {model_name}")


# ANÁLISIS DE IMPORTANCIA DE FEATURES


print(f"\n{'='*80}")
print("IMPORTANCIA DE FEATURES (Top 10)")
print(f"{'='*80}")

feature_importance = pd.DataFrame({
    'Feature': feature_cols,
    'Importancia': best_model.feature_importances_
}).sort_values('Importancia', ascending=False)

print(feature_importance.head(10).to_string(index=False))


# PREDECIR CATEGORÍAS CON ML


# Predecir para TODOS los datos
X_all_scaled = scaler.transform(X)
do_metrics['CATEGORIA_ML'] = best_model.predict(X_all_scaled)

# Obtener probabilidades de cada categoría
probabilidades = best_model.predict_proba(X_all_scaled)

#  CORRECCIÓN: Obtener las clases que el modelo aprendió
clases_modelo = best_model.classes_
print(f"\n✓ Categorías detectadas por el modelo: {clases_modelo}")
print(f"✓ Número de categorías: {len(clases_modelo)}")

# Crear columnas de probabilidad dinámicamente según las clases presentes
for i, categoria in enumerate(clases_modelo):
    do_metrics[f'PROB_CATEGORIA_{categoria}'] = probabilidades[:, i]

# Rellenar con 0 las categorías que no existen
categorias_posibles = [1, 2, 3, 4]
for cat in categorias_posibles:
    col_name = f'PROB_CATEGORIA_{cat}'
    if col_name not in do_metrics.columns:
        do_metrics[col_name] = 0.0
        print(f"⚠️  Categoría {cat} no existe en datos - probabilidad = 0")

# Confianza del modelo (probabilidad máxima)
do_metrics['CONFIANZA_ML'] = probabilidades.max(axis=1)


# SCORE SECUNDARIO PARA ORDENAMIENTO


# Crear score basado en probabilidades y confianza
do_metrics['SCORE_ML'] = (
    do_metrics['PROB_CATEGORIA_1'] * 4 +  # Alta = 4 puntos
    do_metrics['PROB_CATEGORIA_2'] * 3 +  # Media-Alta = 3 puntos
    do_metrics['PROB_CATEGORIA_3'] * 2 +  # Media = 2 puntos
    do_metrics['PROB_CATEGORIA_4'] * 1    # Baja = 1 punto
) * do_metrics['CONFIANZA_ML']  # Ponderado por confianza


# RANKING FINAL


do_metrics_sorted = do_metrics.sort_values(
    by=['CATEGORIA_ML', 'SCORE_ML'],
    ascending=[True, False]  # Menor categoría = mejor, mayor score = mejor
).reset_index()

do_metrics_sorted['RANKING_FINAL'] = range(1, len(do_metrics_sorted) + 1)

# Etiquetas
categoria_labels = {
    1: 'ALTA - Stock disponible',
    2: 'MEDIA-ALTA - Requiere reabasto',
    3: 'MEDIA - Mixto',
    4: 'BAJA - Sin stock'
}
do_metrics_sorted['ETIQUETA_CATEGORIA'] = do_metrics_sorted['CATEGORIA_ML'].map(categoria_labels)


# TOP 300 DOs


top_300_dos = do_metrics_sorted.head(300).copy()

print(f"\n✓ Total de DOs analizados: {len(do_metrics_sorted)}")
print(f"✓ Top 300 DOs seleccionados con ML")


# MERGE CON DATAFRAME ORIGINAL


df_final = df.merge(
    do_metrics_sorted[['DO', 'CATEGORIA_ML', 'ETIQUETA_CATEGORIA', 
                       'RANKING_FINAL', 'SCORE_ML', 'CONFIANZA_ML']],
    on='DO',
    how='left'
)

df_final = df_final.sort_values(['RANKING_FINAL', 'DO', 'POSICION_LINEA_EN_DO'])
df_top300 = df_final[df_final['RANKING_FINAL'] <= 300].copy()


# GUARDAR RESULTADOS


df_final.to_csv('Data/pedidos_ND_ML_priorizados.csv', index=False, encoding='utf-8-sig')
df_top300.to_csv('Data/pedidos_ND_ML_top300.csv', index=False, encoding='utf-8-sig')
top_300_dos.to_csv('Data/resumen_top300_ML.csv', index=False, encoding='utf-8-sig')
do_metrics_sorted.to_csv('Data/ranking_completo_ML.csv', index=False, encoding='utf-8-sig')

print(f"\n✓ Archivos generados con ML:")
print(f"  - pedidos_ND_ML_priorizados.csv")
print(f"  - pedidos_ND_ML_top300.csv")
print(f"  - resumen_top300_ML.csv")
print(f"  - ranking_completo_ML.csv")


# REPORTES


print(f"\n{'='*80}")
print("DISTRIBUCIÓN POR CATEGORÍA (ML)")
print(f"{'='*80}")

dist_ml = do_metrics_sorted.groupby('ETIQUETA_CATEGORIA').agg({
    'DO': 'count',
    'TOTAL_LINEAS': 'sum',
    'CONFIANZA_ML': 'mean'
}).rename(columns={'DO': 'CANTIDAD_DOS', 'CONFIANZA_ML': 'CONFIANZA_PROMEDIO'})
print(dist_ml)

print(f"\n{'='*80}")
print("COMPARACIÓN: REGLAS vs ML")
print(f"{'='*80}")

comparacion = pd.crosstab(
    do_metrics['CATEGORIA_REAL'], 
    do_metrics['CATEGORIA_ML'],
    rownames=['Reglas'],
    colnames=['ML']
)
print(comparacion)

coincidencias = (do_metrics['CATEGORIA_REAL'] == do_metrics['CATEGORIA_ML']).sum()
total = len(do_metrics)
print(f"\n✓ Concordancia: {coincidencias}/{total} ({coincidencias/total:.1%})")

print(f"\n{'='*80}")
print("✓ PROCESO ML COMPLETADO EXITOSAMENTE")
print(f"{'='*80}")