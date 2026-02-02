import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier
import warnings
warnings.filterwarnings('ignore')


df = pd.read_csv('Data/pedidos_ND_revisar.csv', encoding='utf-8-sig')

print("="*80)
print("SISTEMA DE PRIORIZACIÓN INTELIGENTE DE DOs CON ML")
print("="*80)

###################################################################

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

#####################################################################

#se agregan metricas por DO 

do_metrics = df.groupby('DO').agg({
    # Contadores básicos
    'LINEA_PEDIDO_ID': 'count',
    'SIN_STOCK': 'sum',
    'REQUIERE_REABASTO': 'sum',
    'EN_PROCESO_REABASTO': 'sum',
    'CON_STOCK_OK': 'sum',
    
    # Metricas de stock
    'DISPONIBLE_REAL': 'sum',
    'DEFICIT': 'sum',
    'ON_HAND': 'sum',
    
    # Metricas de capacidad
    'ASSIGNABLE_TASKS': 'mean',
    'THROUGHPUT': 'mean',
    'CURRENT_TASKS': 'mean',
    
    # Puntajes
    'PUNTAJE_PROMEDIO_DO': 'first',
    
}).rename(columns={'LINEA_PEDIDO_ID': 'TOTAL_LINEAS'})

# Calcular porcentajes
do_metrics['PCT_SIN_STOCK'] = (do_metrics['SIN_STOCK'] / do_metrics['TOTAL_LINEAS']) * 100
do_metrics['PCT_REQUIERE_REABASTO'] = (do_metrics['REQUIERE_REABASTO'] / do_metrics['TOTAL_LINEAS']) * 100
do_metrics['PCT_EN_PROCESO_REABASTO'] = (do_metrics['EN_PROCESO_REABASTO'] / do_metrics['TOTAL_LINEAS']) * 100
do_metrics['PCT_CON_STOCK'] = (do_metrics['CON_STOCK_OK'] / do_metrics['TOTAL_LINEAS']) * 100

# Indicadores booleanos
do_metrics['TIENE_SIN_STOCK'] = (do_metrics['SIN_STOCK'] >= 1).astype(int)
do_metrics['TIENE_REQUIERE_REABASTO'] = (do_metrics['REQUIERE_REABASTO'] >= 1).astype(int)
do_metrics['TIENE_EN_PROCESO'] = (do_metrics['EN_PROCESO_REABASTO'] >= 1).astype(int)
do_metrics['TODO_CON_STOCK'] = (do_metrics['CON_STOCK_OK'] == do_metrics['TOTAL_LINEAS']).astype(int)

########################################################################################
#una priorizacion 

def asignar_categoria_prioridad(row):
    """
    Logica de priorizacion basada en reglas de negocio:
    
    Categoría 1 (ALTA - Primera prioridad):
    - todo tinee stock y se puede priorizar y ademas tiene que tener capacidad para que se pueda realizar la tarea
    - Tiene lineas EN PROCESO de reabasto (pero no tiene sin stock)
    
    Categoría 2 (MEDIA-ALTA):
    - Tiene lineas que REQUIEREN reabasto (pero NO tiene sin stock ni en proceso)
    
    Categoría 3 (MEDIA):
    - Otros casos

    Categoría 4 (BAJA - Última prioridad):
    - si tiene al menos 1 linea sin stock este va al final
    """
    
    # REGLA CRITICA: Si tiene AL MENOS 1 línea sin stock → ÚLTIMA PRIORIDAD
    if row['TIENE_SIN_STOCK'] == 1:
        return 4  # BAJA - Va al final
    
    # REGLA 1: En proceso de reabasto (y no tiene sin stock) → MEDIA
    if row['TIENE_EN_PROCESO'] == 1:
        return 3  # MEDIA
    
    # REGLA 2: Todo con stock OK → ALTA
    if row['TODO_CON_STOCK'] == 1:
        return 1  # ALTA
    
    # REGLA 3: Requiere reabasto (pero no sin stock) → BAJA
    if row['TIENE_REQUIERE_REABASTO'] == 1:
        return 3  # BAJA
    
    # REGLA 4: Otros casos → MEDIA
    return 3  # MEDIA

# Se aplica la categorizacion
do_metrics['CATEGORIA_PRIORIDAD'] = do_metrics.apply(asignar_categoria_prioridad, axis=1)

# Etiquetas descriptivas
categoria_labels = {
    1: 'ALTA - Stock disponible',
    #2: 'MEDIA-ALTA - Requiere reabasto',
    3: 'MEDIA - Mixto',
    4: 'BAJA - Sin stock'
}
do_metrics['ETIQUETA_CATEGORIA'] = do_metrics['CATEGORIA_PRIORIDAD'].map(categoria_labels)


###############################################################################################


# SCORE SECUNDARIO PARA ORDENAR DENTRO DE CADA CATEGORiA


# Features para el score secundario
score_features = do_metrics[[
    'DISPONIBLE_REAL',
    'ASSIGNABLE_TASKS',
    'PUNTAJE_PROMEDIO_DO',
    'PCT_CON_STOCK',
    'TOTAL_LINEAS'
]].fillna(0)

# Normalizar
scaler = StandardScaler()
score_features_scaled = scaler.fit_transform(score_features)

# Score compuesto (ponderado)
do_metrics['SCORE_SECUNDARIO'] = (
    score_features_scaled[:, 0] * 0.30 +  # Disponible real (30%)
    score_features_scaled[:, 1] * 0.25 +  # Capacidad de zona (25%)
    score_features_scaled[:, 2] * 0.25 +  # Puntaje promedio (25%)
    score_features_scaled[:, 3] * 0.15 +  # % con stock (15%)
    score_features_scaled[:, 4] * 0.05    # Total líneas (5%)
)

########################################################################################

# RANKING FINAL


# Ordenar por:
# 1) Categoria (menor = mejor)
# 2) Score secundario (mayor = mejor)


do_metrics_sorted = do_metrics.sort_values(
    by=['CATEGORIA_PRIORIDAD', 'SCORE_SECUNDARIO'],
    ascending=[True, False]
).reset_index()


# Asignar ranking
do_metrics_sorted['RANKING_FINAL'] = range(1, len(do_metrics_sorted) + 1)

def generar_instrucciones_wave_planning(df, nombre_archivo='Message/instrucciones_wave_planningND.txt'):
    
    # Separar por categoría
    alta_stock = df[df['ETIQUETA_CATEGORIA'] == 'ALTA - Stock disponible'].copy()
    otras_categorias = df[df['ETIQUETA_CATEGORIA'] != 'ALTA - Stock disponible'].copy()
    
    # Crear grupos de 300 para ALTA - Stock disponible
    alta_stock['GRUPO_WAVE'] = ((alta_stock.reset_index(drop=True).index) // 300) + 1
    
    with open(nombre_archivo, 'w', encoding='utf-8') as f:
        # ENCABEZADO
        f.write("\n")
        f.write(" " + "INSTRUCCIONES DE WAVE PLANNING\n")
        f.write(" " + f"Fecha: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write("\n\n")
        
        # RESUMEN EJECUTIVO
        f.write("RESUMEN EJECUTIVO\n")
        f.write("-" * 45 + "\n")
        f.write(f"Total DOs procesados:           {len(df)}\n")
        f.write(f"DOs ASIGNABLES (ALTA):          {len(alta_stock)} ({len(alta_stock)/len(df)*100:.1f}%)\n")
        f.write(f"DOs NO ASIGNABLES:              {len(otras_categorias)} ({len(otras_categorias)/len(df)*100:.1f}%)\n")
        
        if len(alta_stock) > 0:
            total_grupos = alta_stock['GRUPO_WAVE'].max()
            f.write(f"Total grupos (waves) a crear:   {total_grupos}\n")
            f.write(f"Promedio DOs por grupo:         {len(alta_stock)/total_grupos:.1f}\n")
        else:
            total_grupos = 0
            f.write(f"Total grupos (waves) a crear:   0\n")
        
        f.write("\n\n")
    
        
        if len(alta_stock) > 0:
            f.write("SECCIÓN 1: DELIVERY ORDERS ASIGNABLES - CREAR WAVES\n")
            f.write("_" * 100 + "\n")
            
            for grupo in range(1, total_grupos + 1):
                grupo_df = alta_stock[alta_stock['GRUPO_WAVE'] == grupo].copy()
                
                f.write(f"  GRUPO {grupo} - ASIGNAR A WAVE #{grupo}\n")
                f.write("" * 100 + "\n\n")
                
     
                f.write(f"  • Acción: PUEDE ASIGNARSE A WAVE\n\n")
                
                # Detalle de DOs en el grupo
                f.write("DETALLE DE DELIVERY ORDERS:\n")
                f.write("\n")
                f.write(f"{'#':<5} \n")
                f.write("\n")
                
                for idx, (_, row) in enumerate(grupo_df.iterrows(), 1):
                    f.write(f" {row['DO']} \n")
                
                # Métricas adicionales del grupo

                f.write("\n")
        else:
            f.write("=" * 100 + "\n")
            f.write("SECCIÓN 1: DELIVERY ORDERS ASIGNABLES\n")
            f.write("=" * 100 + "\n\n")
            f.write(" NO HAY DELIVERY ORDERS CON ESTADO 'ALTA - Stock disponible'\n")
            f.write(" Todos los DOs requieren atención antes de asignarse a waves.\n\n")

        
        f.write("\n" + "=" * 100 + "\n")
        f.write("FIN DEL REPORTE\n")
        f.write("=" * 100 + "\n")
    
    print(f"\n Archivo generado exitosamente: {nombre_archivo}")
    
    # Retornar estadísticas
    return {
        'total_dos': len(df),
        'asignables': len(alta_stock),
        'no_asignables': len(otras_categorias),
        'grupos_creados': total_grupos if len(alta_stock) > 0 else 0,
        'alta_stock_df': alta_stock if len(alta_stock) > 0 else None,
        'otras_categorias_df': otras_categorias if len(otras_categorias) > 0 else None
    }

# Ejecutar la función
print("\n" + "="*100)
print("GENERANDO INSTRUCCIONES DE WAVE PLANNING...")
print("="*100)

stats = generar_instrucciones_wave_planning(do_metrics_sorted, 'Message/instrucciones_wave_planningND.txt')

# Mostrar estadísticas en consola
print(f"\n ESTADÍSTICAS:")
print(f"   • Total DOs procesados: {stats['total_dos']}")
print(f"   • DOs asignables: {stats['asignables']}")
print(f"   • DOs no asignables: {stats['no_asignables']}")
print(f"   • Grupos (waves) creados: {stats['grupos_creados']}")

# Guardar también los DataFrames por separado
if stats['alta_stock_df'] is not None:
    stats['alta_stock_df'].to_csv('dos_asignables_con_grupos.csv', index=False)
    print(f"\n Exportado: dos_asignables_con_grupos.csv")

if stats['otras_categorias_df'] is not None:
    stats['otras_categorias_df'].to_csv('dos_no_asignables.csv', index=False)
    print(f" Exportado: dos_no_asignables.csv")

print("\n" + "="*100)
print("PROCESO COMPLETADO")
print("="*100)

##############################################################################

# SELECCIONAR TOP 300 DOs

top_300_dos = do_metrics_sorted.head(300).copy()

print(f"\n✓ Total de DOs únicos analizados: {len(do_metrics_sorted)}")
print(f"✓ Top 300 DOs seleccionados")


##############################################################################
# MERGE CON DATAFRAME ORIGINAL

# Agregar ranking y categoría al DF original
df_final = df.merge(
    do_metrics_sorted[['DO', 'CATEGORIA_PRIORIDAD', 'ETIQUETA_CATEGORIA', 
                       'RANKING_FINAL', 'SCORE_SECUNDARIO']],
    on='DO',
    how='left'
)

# Ordenar: primero por ranking, luego por DO, luego por posición de línea
df_final = df_final.sort_values([
    'RANKING_FINAL', 
    'DO', 
    'POSICION_LINEA_EN_DO'
])

# Filtrar solo TOP 300 DOs (con todas sus líneas)
df_top300 = df_final[df_final['RANKING_FINAL'] <= 300].copy()

###############################################################################

# GUARDAR RESULTADOS

# Guardar diferentes vistas
df_final.to_csv('Data/pedidos_ND_priorizados_completo.csv', index=False, encoding='utf-8-sig')
df_top300.to_csv('Data/pedidos_ND_top300_detalle.csv', index=False, encoding='utf-8-sig')
top_300_dos.to_csv('Data/resumen_top300_dos.csv', index=False, encoding='utf-8-sig')
do_metrics_sorted.to_csv('Data/todos_dos_ranking.csv', index=False, encoding='utf-8-sig')

print(f"\n✓ Archivos generados:")
print(f"  - pedidos_ND_priorizados_completo.csv (todas las DOs con ranking)")
print(f"  - pedidos_ND_top300_detalle.csv (solo top 300 DOs con todas sus líneas)")
print(f"  - resumen_top300_dos.csv (resumen de top 300 DOs)")
print(f"  - todos_dos_ranking.csv (ranking completo de todas las DOs)")

##############################################################################

# REPORTES Y ANÁLISIS

print(f"\n{'='*80}")
print("DISTRIBUCIÓN GENERAL POR CATEGORIA DE PRIORIDAD")
print(f"{'='*80}")

dist_general = do_metrics_sorted.groupby('ETIQUETA_CATEGORIA').agg({
    'DO': 'count',
    'TOTAL_LINEAS': 'sum',
    'SIN_STOCK': 'sum',
    'REQUIERE_REABASTO': 'sum',
    'EN_PROCESO_REABASTO': 'sum',
    'CON_STOCK_OK': 'sum'
}).rename(columns={'DO': 'CANTIDAD_DOS'})
print(dist_general)

print(f"\n{'='*80}")
print("DISTRIBUCIÓN EN TOP 300 DOs")
print(f"{'='*80}")

dist_top300 = top_300_dos.groupby('ETIQUETA_CATEGORIA').agg({
    'DO': 'count',
    'TOTAL_LINEAS': 'sum',
    'SIN_STOCK': 'sum',
    'REQUIERE_REABASTO': 'sum',
    'EN_PROCESO_REABASTO': 'sum',
    'CON_STOCK_OK': 'sum'
}).rename(columns={'DO': 'CANTIDAD_DOS'})
print(dist_top300)

print(f"\n{'='*80}")
print("TOP 20 DOs MÁS PRIORITARIOS")
print(f"{'='*80}")

top_20_display = top_300_dos[[
    'DO', 'RANKING_FINAL', 'ETIQUETA_CATEGORIA',
    'TOTAL_LINEAS', 'SIN_STOCK', 'REQUIERE_REABASTO', 
    'EN_PROCESO_REABASTO', 'CON_STOCK_OK', 'SCORE_SECUNDARIO'
]].head(20)
print(top_20_display.to_string(index=False))

print(f"\n{'='*80}")
print("ANÁLISIS DE COBERTURA - TOP 300")
print(f"{'='*80}")

print(f"DOs con 100% stock disponible: {len(top_300_dos[top_300_dos['TODO_CON_STOCK'] == 1])}")
print(f"DOs con al menos 1 línea sin stock: {len(top_300_dos[top_300_dos['TIENE_SIN_STOCK'] == 1])}")
print(f"DOs en proceso de reabasto: {len(top_300_dos[top_300_dos['TIENE_EN_PROCESO'] == 1])}")
print(f"DOs que requieren reabasto: {len(top_300_dos[top_300_dos['TIENE_REQUIERE_REABASTO'] == 1])}")

# Métricas de capacidad
print(f"\nCapacidad promedio asignable: {top_300_dos['ASSIGNABLE_TASKS'].mean():.2f}")
print(f"Total de líneas en top 300: {top_300_dos['TOTAL_LINEAS'].sum()}")
print(f"Total déficit en top 300: {top_300_dos['DEFICIT'].sum()}")


#######################################################################################
# VALIDACION DE REGLAS DE NEGOCIO

print(f"\n{'='*80}")
print("VALIDACION DE REGLAS DE NEGOCIO")
print(f"{'='*80}")

# Regla 1: DOs con sin stock deben estar en categoría 4
dos_sin_stock_cat_correcta = top_300_dos[
    (top_300_dos['TIENE_SIN_STOCK'] == 1) & 
    (top_300_dos['CATEGORIA_PRIORIDAD'] == 4)
]
print(f"✓ DOs con sin stock en categoría BAJA: {len(dos_sin_stock_cat_correcta)}/{top_300_dos['TIENE_SIN_STOCK'].sum()}")

# Regla 2: DOs en proceso de reabasto (sin sin stock) en categoría 1
dos_proceso_cat_correcta = top_300_dos[
    (top_300_dos['TIENE_EN_PROCESO'] == 1) & 
    (top_300_dos['TIENE_SIN_STOCK'] == 0) &
    (top_300_dos['CATEGORIA_PRIORIDAD'] == 1)
]
print(f"✓ DOs en proceso reabasto en categoría ALTA: {len(dos_proceso_cat_correcta)}")

# Regla 3: DOs que requieren reabasto (sin sin stock) en categoría 2
dos_requiere_cat_correcta = top_300_dos[
    (top_300_dos['TIENE_REQUIERE_REABASTO'] == 1) & 
    (top_300_dos['TIENE_SIN_STOCK'] == 0) &
    (top_300_dos['TIENE_EN_PROCESO'] == 0) &
    (top_300_dos['CATEGORIA_PRIORIDAD'] == 2)
]
print(f"✓ DOs requieren reabasto en categoría MEDIA-ALTA: {len(dos_requiere_cat_correcta)}")

# Regla 4: DOs con todo stock OK en categoría 1
dos_todo_ok_cat_correcta = top_300_dos[
    (top_300_dos['TODO_CON_STOCK'] == 1) &
    (top_300_dos['CATEGORIA_PRIORIDAD'] == 1)
]
print(f"✓ DOs con todo stock OK en categoría ALTA: {len(dos_todo_ok_cat_correcta)}/{top_300_dos['TODO_CON_STOCK'].sum()}")

print(f"\n{'='*80}")
print("✓ PROCESO COMPLETADO EXITOSAMENTE")
print(f"{'='*80}")