from datetime import datetime
import pandas as pd
import numpy as np
import oracledb
from sqlalchemy import create_engine
import sys
import os
import time
from sklearn.preprocessing import OrdinalEncoder



sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
 
from config.credenciales import ORACLE_CONFIG

PICKING_ZONE_CAPACITY = {
    'EA0': 5.635,
    'EA1': 4.820,
    'EA2': 3.487,
    'EA3': 0.914,
    'EA4': 1.616,
    'EB1': 5.503,
    'EB2': 1.563,
    'EB3': 0.304,
    'EC1': 0.000,
    'EC3': 1.322,
    'ED1': 0.381,
    'ED2': 10.839,
    'ED3': 1.577,
    'ED4': 0.000,
    'EE1': 1.659,
    'EE2': 1.454,
    'EE3': 1.794,
    'EE4': 1.308,
    'EF1': 0.197,
    'EF2': 0.200,
    'EF3': 0.126,
    'EF4': 0.027,
    'EH1': 0.000,
    'EH2': 0.000,
    'EH3': 0.000,
    'EH4': 0.000,
    'EH5': 0.000,
    'GT0': 45.320,
    'MN1': 0.380,
    'MN2': 0.319,
    'MN3': 0.015,
    'PZ1': 0.351,
    'PZ3': 0.000,
    'PZ4': 0.000,
    'PZ5': 0.392,
    'RA1': 4.020,
    'RA2': 4.211,
    'RA3': 0.267,
    'RS1': 0.000,
    'RS2': 0.000
}

PACKING_ZONE_CAPACITY = {

}

#CHANGE ACCORDING TO SHIFT
SHIFT_HOURS = 8

#CHANGE ACCORDING TO DAILY TARGET
TOTAL_DAILY_UNITS = 23000
def get_capacity_status(total_daily_units = None, shift_hours = None):
    start_time = time.time()
    if total_daily_units is None:
        total_daily_units = TOTAL_DAILY_UNITS
    if shift_hours is None:
        shift_hours = SHIFT_HOURS

    print("Connecting to database")
    connection = create_engine(
        f'oracle+oracledb://{ORACLE_CONFIG["user"]}:{ORACLE_CONFIG["password"]}@{ORACLE_CONFIG["dsn"]}'
    )

    tasks_query = """
    SELECT 
        TH.BEGIN_ZONE AS ZONA,
        COUNT(CASE WHEN TH.STAT_CODE = '40' THEN TH.TASK_HDR_ID END) AS TAREAS_EN_PROGRESO,
        COUNT(CASE WHEN TH.STAT_CODE = '10' THEN TH.TASK_HDR_ID END) AS TAREAS_EN_RELEASED
    FROM TASK_DTL TD
    INNER JOIN TASK_HDR TH 
        ON TD.TASK_HDR_ID = TH.TASK_HDR_ID
    WHERE TH.BEGIN_ZONE IN (
        'EA0', 'EA1', 'EA2', 'EA3', 'EA4', 
        'EB1', 'EB2', 'EB3', 
        'EC1', 'EC3', 
        'ED1', 'ED2', 'ED3', 'ED4', 
        'EE1', 'EE2', 'EE3', 'EE4', 
        'EF1', 'EF2', 'EF3', 'EF4',
        'EH1', 'EH2', 'EH3', 'EH4', 'EH5',
        'GT0',
        'MN1', 'MN2', 'MN3',
        'PZ1', 'PZ3', 'PZ4', 'PZ5',
        'RA1', 'RA2', 'RA3',
        'RS1', 'RS2')
    AND TH.TASK_TYPE IN ('98', '57','96','97')
    AND TH.WHSE = 'VES'
    GROUP BY TH.BEGIN_ZONE
    ORDER BY TH.BEGIN_ZONE
    """

    print("Executing zone workload query...")
    df_tasks = pd.read_sql(tasks_query, connection)
    connection.dispose()
    print(f"Retrieved workload for {len(df_tasks)} zones")

    df_tasks.columns = ['ZONE', 'TASKS_IN_PROGRESS', 'TASKS_IN_RELEASED']

    df_tasks['CURRENT_TASKS'] = df_tasks['TASKS_IN_PROGRESS'] + df_tasks['TASKS_IN_RELEASED']

    df_tasks['THROUGHPUT'] = df_tasks['ZONE'].apply(
        lambda zone: int(np.ceil((PICKING_ZONE_CAPACITY.get(zone, 0) * total_daily_units) / (100 * shift_hours)))
    )

    df_tasks['ASSIGNABLE_TASKS'] = df_tasks['THROUGHPUT'] - df_tasks['CURRENT_TASKS']

    result_df = df_tasks[['ZONE', 'CURRENT_TASKS', 'THROUGHPUT', 'ASSIGNABLE_TASKS']]

    end_time = time.time()
    print(f"Zone capacity status calculated in {end_time - start_time:.2f} seconds")

    print(f"\nZone Capacity Status:")
    print(result_df)

#################################################################################
    print("\n" + "="*60)
    print("AÑADIENDO DATOS DE WORKLOAD A pedidos_SD.csv")
    print("="*60)

    df_SD = pd.read_csv('Data/pedidos_SD.csv', encoding='utf-8-sig')
    print(f"✓ Cargado pedidos_SD.csv: {len(df_SD)} registros")

    # Verificar si la columna ZONE existe
    if 'ZONE' not in df_SD.columns:
        print(" Advertencia: La columna 'ZONE' no existe en pedidos_SD.csv")
        print(f"Columnas disponibles: {df_SD.columns.tolist()}")
    else:
        print(f"✓ Columna ZONE encontrada")
        print(f"✓ Zonas únicas en pedidos_SD: {df_SD['ZONE'].nunique()}")
        print(f"✓ Zonas en result_df: {len(result_df)}")
        

       
        df_SD_original = df_SD.copy()  # Backup de seguridad

        # Hacer el merge
        df_SD = df_SD.merge(
            result_df[['ZONE', 'CURRENT_TASKS', 'THROUGHPUT', 'ASSIGNABLE_TASKS']], 
            on='ZONE', 
            how='left'
        )
        
        print(f"\n✓ Merge completado")
        print(f"Registros después del merge: {len(df_SD)}")
        print(f"Columnas después del merge: {df_SD.columns.tolist()}")
        
        # Verificar si las columnas fueron añadidas
        if 'CURRENT_TASKS' in df_SD.columns:
            print("✓ Columna CURRENT_TASKS añadida correctamente")
            
            # Rellenar valores NaN con 0
            df_SD['CURRENT_TASKS'] = df_SD['CURRENT_TASKS'].fillna(0).astype(int)
            df_SD['THROUGHPUT'] = df_SD['THROUGHPUT'].fillna(0).astype(int)
            df_SD['ASSIGNABLE_TASKS'] = df_SD['ASSIGNABLE_TASKS'].fillna(0).astype(int)
            
            # Guardar el CSV actualizado
            df_SD.to_csv('Data/pedidos_SD.csv', index=False, encoding='utf-8-sig')
            
            print(f"✓ Columnas añadidas: CURRENT_TASKS, THROUGHPUT, ASSIGNABLE_TASKS")
            print(f"✓ Archivo actualizado: pedidos_SD.csv")
            
            # Resumen por la zona 
            print(f"\n{'='*60}")
            print("RESUMEN POR ZONA:")
            print(f"{'='*60}")
            
            zone_summary = df_SD.groupby('ZONE').agg({
                'DO': 'count',
                'CURRENT_TASKS': 'first',
                'THROUGHPUT': 'first',
                'ASSIGNABLE_TASKS': 'first'
            }).rename(columns={'DO': 'TOTAL_DOS'})
            
            zone_summary = zone_summary.sort_values('TOTAL_DOS', ascending=False)
            print(zone_summary)
            
            # Identificar zonas sin capacidad disponible
            zonas_sin_capacidad = df_SD[df_SD['ASSIGNABLE_TASKS'] <= 0]['ZONE'].unique()
            if len(zonas_sin_capacidad) > 0:
                print(f"\n ZONAS SIN CAPACIDAD DISPONIBLE ({len(zonas_sin_capacidad)}):")
                for zona in zonas_sin_capacidad:
                    dos_afectados = len(df_SD[df_SD['ZONE'] == zona])
                    print(f"   • {zona}: {dos_afectados} DOs afectados")
            
            # Identificar DOs en zonas sin datos de workload
            dos_sin_workload = df_SD[
                (df_SD['CURRENT_TASKS'] == 0) & 
                (df_SD['THROUGHPUT'] == 0)
            ]
            if len(dos_sin_workload) > 0:
                print(f"\n DOs EN ZONAS SIN DATOS DE WORKLOAD ({len(dos_sin_workload)}):")
                zonas_sin_datos = dos_sin_workload['ZONE'].value_counts()
                for zona, count in zonas_sin_datos.items():
                    print(f"   • {zona}: {count} DOs")
            
            print(f"\n{'='*60}")
            print("Vista previa con nuevas columnas:")
            print(f"{'='*60}")
            print(df_SD[['DO', 'ZONE', 'CURRENT_TASKS', 'THROUGHPUT', 'ASSIGNABLE_TASKS']].head(10))
            
        else:
            print("ERROR: Las columnas no fueron añadidas después del merge")
            print(f"Columnas actuales: {df_SD.columns.tolist()}")
            print("\nPrimeras filas de result_df:")
            print(result_df.head())
            print("\nPrimeras filas de df_SD (ZONE):")
            print(df_SD[['ZONE']].head(10))
            
##############################################################################################
    print("\n" + "="*60)
    print("AÑADIENDO DATOS DE WORKLOAD A pedidos_ND.csv")
    print("="*60)

    df_ND = pd.read_csv('Data/pedidos_ND_revisar.csv', encoding='utf-8-sig')
    print(f"✓ Cargado pedidos_ND_revisar.csv: {len(df_ND)} registros")

    # Verificar si la columna ZONE existe
    if 'ZONE' not in df_ND.columns:
        print(" Advertencia: La columna 'ZONE' no existe en pedidos_ND_revisar.csv")
        print(f"Columnas disponibles: {df_ND.columns.tolist()}")
    else:
        print(f"✓ Columna ZONE encontrada")
        print(f"✓ Zonas únicas en pedidos_ND_revisar: {df_ND['ZONE'].nunique()}")
        print(f"✓ Zonas en result_df: {len(result_df)}")
        

       
        df_ND_original = df_ND.copy()  # Backup de seguridad

        # Hacer el merge
        df_ND = df_ND.merge(
            result_df[['ZONE', 'CURRENT_TASKS', 'THROUGHPUT', 'ASSIGNABLE_TASKS']], 
            on='ZONE', 
            how='left'
        )
        
        print(f"\n✓ Merge completado")
        print(f"Registros después del merge: {len(df_ND)}")
        print(f"Columnas después del merge: {df_ND.columns.tolist()}")
        
        # Verificar si las columnas fueron añadidas
        if 'CURRENT_TASKS' in df_ND.columns:
            print("✓ Columna CURRENT_TASKS añadida correctamente")
            
            # Rellenar valores NaN con 0
            df_ND['CURRENT_TASKS'] = df_ND['CURRENT_TASKS'].fillna(0).astype(int)
            df_ND['THROUGHPUT'] = df_ND['THROUGHPUT'].fillna(0).astype(int)
            df_ND['ASSIGNABLE_TASKS'] = df_ND['ASSIGNABLE_TASKS'].fillna(0).astype(int)
            
            # Guardar el CSV actualizado
            df_ND.to_csv('Data/pedidos_ND_revisar.csv', index=False, encoding='utf-8-sig')
            
            print(f"✓ Columnas añadidas: CURRENT_TASKS, THROUGHPUT, ASSIGNABLE_TASKS")
            print(f"✓ Archivo actualizado: pedidos_ND_revisar.csv")
            
            # Rsumen por la zona 
            print(f"\n{'='*60}")
            print("RESUMEN POR ZONA:")
            print(f"{'='*60}")
            
            zone_summary = df_ND.groupby('ZONE').agg({
                'DO': 'count',
                'CURRENT_TASKS': 'first',
                'THROUGHPUT': 'first',
                'ASSIGNABLE_TASKS': 'first'
            }).rename(columns={'DO': 'TOTAL_DOS'})
            
            zone_summary = zone_summary.sort_values('TOTAL_DOS', ascending=False)
            print(zone_summary)
            
            # Identificar zonas sin capacidad disponible
            zonas_sin_capacidad = df_ND[df_ND['ASSIGNABLE_TASKS'] <= 0]['ZONE'].unique()
            if len(zonas_sin_capacidad) > 0:
                print(f"\n ZONAS SIN CAPACIDAD DISPONIBLE ({len(zonas_sin_capacidad)}):")
                for zona in zonas_sin_capacidad:
                    dos_afectados = len(df_ND[df_ND['ZONE'] == zona])
                    print(f"   • {zona}: {dos_afectados} DOs afectados")
            
            # Identificar DOs en zonas sin datos de workload
            dos_sin_workload = df_ND[
                (df_ND['CURRENT_TASKS'] == 0) & 
                (df_ND['THROUGHPUT'] == 0)
            ]
            if len(dos_sin_workload) > 0:
                print(f"\n DOs EN ZONAS SIN DATOS DE WORKLOAD ({len(dos_sin_workload)}):")
                zonas_sin_datos = dos_sin_workload['ZONE'].value_counts()
                for zona, count in zonas_sin_datos.items():
                    print(f"   • {zona}: {count} DOs")
            
            print(f"\n{'='*60}")
            print("Vista previa con nuevas columnas:")
            print(f"{'='*60}")
            print(df_ND[['DO', 'ZONE', 'CURRENT_TASKS', 'THROUGHPUT', 'ASSIGNABLE_TASKS']].head(10))
            
        else:
            print("ERROR: Las columnas no fueron añadidas después del merge")
            print(f"Columnas actuales: {df_ND.columns.tolist()}")
            print("\nPrimeras filas de result_df:")
            print(result_df.head())
            print("\nPrimeras filas de df_SD (ZONE):")
            print(df_ND[['ZONE']].head(10))


    return result_df


def main():
    print("Testing zone capacity status extraction...")
    zone_status = get_capacity_status()
    
    print(f"\n{'='*60}")
    print("ZONE CAPACITY STATUS SUMMARY")
    print(f"{'='*60}")
    print(f"\nTotal zones: {len(zone_status)}")
    


if __name__ == "__main__":
    main()

