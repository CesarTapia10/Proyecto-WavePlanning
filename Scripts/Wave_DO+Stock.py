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


def extract_and_combine_datasets():
    print("===================")
    print("EXTRAYENDO DATASETS")
    print("===================")

    #Coneccion para poder conseguir datos dentro de wmos 
    connection = create_engine(
        f'oracle+oracledb://{ORACLE_CONFIG["user"]}:{ORACLE_CONFIG["password"]}@{ORACLE_CONFIG["dsn"]}'
    ) 

    #QUERY DEL RETENIDO (PEDIDOS)
 
#############################################################################################################
    print("\n[1] Extrayendo ordenes retenidas...")
    
    sql_retenido = """
SELECT 
        O.O_FACILITY_ALIAS_ID CD, 
        O.TC_ORDER_ID DO, 
        to_date(to_char(O.CREATED_DTTM,'dd/mm/yyyy hh24:mi:ss'),'dd/mm/yyyy hh24:mi:ss') FECHA_CREACION_WMOS,
        to_date(to_char(o.MUST_RELEASE_BY_DTTM,'dd/mm/yyyy'),'dd/mm/yyyy') FECHA_PICKING, 
        CASE
            WHEN O.DO_TYPE = '10' THEN 'F5'
            WHEN O.DO_TYPE = '20' THEN 'F12'
            WHEN O.DO_TYPE = '30' THEN 'REDIRECCIONAMIENTO'
            ELSE 'OTRO'
        END TIPO,
        O.REF_FIELD_8 FLUJO,
        CASE
            WHEN O.REF_FIELD_8 = 'HD' AND O.REF_FIELD_9 = 'EX' THEN 'EXPLOSION SD'
            WHEN O.REF_FIELD_8 = 'HD' AND O.REF_FIELD_9 = 'BN' THEN '180 MINUTOS'
            WHEN O.REF_FIELD_8 = 'HD' AND O.REF_FIELD_9 = 'SD' THEN 'SAME DAY'
            WHEN O.REF_FIELD_8 = 'HD' AND O.REF_FIELD_9 = 'AD' THEN 'REGULAR'
            WHEN O.REF_FIELD_8 = 'STS' AND to_char(o.incoterm_loc_ava_dttm,'dd/mm/yyyy') = to_char(o.created_dttm,'dd/mm/yyyy') then 'SAME DAY'
            WHEN O.REF_FIELD_8 = 'STS' AND to_char(o.incoterm_loc_ava_dttm,'dd/mm/yyyy') > to_char(o.created_dttm,'dd/mm/yyyy') then 'REGULAR'
            ELSE 'REVISAR'
        END FLUJO_DETALLADO,
        IW.CONVEY_FLAG CONVEYABLE,
        CASE
            WHEN O.SINGLE_UNIT_FLAG = '1' THEN 'SINGLE'
            ELSE 'MULTI' 
        end PLURALIDAD, 
        CASE 
            WHEN OLI.INVN_TYPE = 'M' THEN '3P'
            WHEN OLI.INVN_TYPE = 'F' THEN '1P'
            ELSE 'REVISAR'
        END FUENTE_VENTA,
        O.DO_STATUS ESTADO_PEDIDO,
        DS.DESCRIPTION DESCRIPCION_ESTADO_PEDIDO,
        O.D_FACILITY_ALIAS_ID TIENDA_DESTINO,
        F.FACILITY_NAME NOMBRE_TIENDA_DESTINO,
        O.D_CITY CIUDAD_DESTINO,
        OLI.LINE_ITEM_ID LINEA_PEDIDO_ID,
        I.ITEM_NAME SKU,
        I.DESCRIPTION DESCRIPCION,
        OLI.DO_DTL_STATUS ESTADO_LINEA,
        DSL.DESCRIPTION DESCRIPCION_ESTADO_LINEA,
        ROUND(OLI.ORDER_QTY) U_PEDIDAS,
        ROUND(OLI.ALLOCATED_QTY) U_ASIGNADAS
        FROM ORDERS o 
        INNER JOIN DO_STATUS DS
        ON O.DO_STATUS=DS.ORDER_STATUS
        LEFT OUTER JOIN FACILITY_ALIAS F
        ON F.FACILITY_ALIAS_ID = O.D_FACILITY_ALIAS_ID
        INNER JOIN ORDER_LINE_ITEM OLI
        ON OLI.ORDER_ID = O.ORDER_ID
        INNER JOIN ITEM_CBO I
        ON I.ITEM_ID = OLI.ITEM_ID
        INNER JOIN DO_STATUS DSL
        ON DSL.ORDER_STATUS = OLI.DO_DTL_STATUS
        INNER JOIN ITEM_WMS IW 
        ON IW.ITEM_ID = I.ITEM_ID
        WHERE trunc(O.MUST_RELEASE_BY_DTTM) = TRUNC(SYSDATE)
        AND O.DO_TYPE = '20'
        AND O.DO_STATUS = 110
        AND OLI.DO_DTL_STATUS = 110
        AND O.ORDER_TYPE IN ('ACO','FOO','DTE','LCO')
        AND TC_ORDER_ID NOT LIKE 'DOFFM%'
        AND O.SHIP_GROUP_ID IS NOT NULL
    """
    
    df_retenido = pd.read_sql(sql_retenido, connection)
    df_retenido.columns = df_retenido.columns.str.upper()
    
    print(f"Ordenes extraidas: {len(df_retenido)} lineas")
    
    #CONDICIONALES PARA VALIDAR SI SE ENCUENTRA LA COLUMNA SKU O SI NO ENCUENTRA DATOS DENTRO DEL DATA SET
    if len(df_retenido) == 0:
        print("ADVERTENCIA: No se encontraron ordenes retenidas")
        connection.dispose()
        return None
    
    if 'SKU' not in df_retenido.columns:
        print("ERROR: Columna SKU no encontrada en ordenes")
        print(f"Columnas disponibles: {list(df_retenido.columns)}")
        connection.dispose()
        return None
    
    #Variable para obtener los SKU dentro del retenido 
    skus_retenidos = df_retenido['SKU'].unique().tolist()
    print(f"SKUs unicos en ordenes retenidas: {len(skus_retenidos)}")
    
##################################################################################################################
    print(f"\n[2] Extrayendo stock de {len(skus_retenidos)} SKUs especificos...")
    #Con chunk dividimos datos de entre 1000 valores para que el sistema pueda leer cada SKU sin que se sature 

    chunk_size = 1000
    sku_chunks = [skus_retenidos[i:i + chunk_size] for i in range(0, len(skus_retenidos), chunk_size)]

    print(f"Dividiendo consulta en {len(sku_chunks)} lotes de maximo {chunk_size} SKUs...")

    df_stock_list = []

    #Cadena for para leer segun los lotes(chunks) cada sku que se encuentre dentro del dataset de Stock para que este pueda concatenarce luego
    for idx, chunk in enumerate(sku_chunks, 1):
        print(f"  Procesando lote {idx}/{len(sku_chunks)} ({len(chunk)} SKUs)...")
        skus_str = "','".join(chunk)

        sql_stock = f"""
            WITH inventory_normal AS (
            SELECT 
                i.item_name AS sku, 
                i.description AS producto,
                l.zone,
                SUM(CASE
                    WHEN c.curva IS NULL THEN NVL(w.on_hand_qty, 0)
                    WHEN c.curva IS NOT NULL THEN c.curva * NVL(w.on_hand_qty, 0)
                END) AS on_hand,  
                SUM(CASE
                    WHEN c.curva IS NULL THEN NVL(w.wm_allocated_qty, 0)
                    WHEN c.curva IS NOT NULL THEN c.curva * NVL(w.wm_allocated_qty, 0)
                END) AS asignado,
                SUM(CASE
                    WHEN c.curva IS NULL THEN NVL(w.to_be_filled_qty, 0)
                    WHEN c.curva IS NOT NULL THEN c.curva * NVL(w.to_be_filled_qty, 0)
                END) AS llenado,
                SUM(NVL((CASE
                    WHEN w.allocatable = 'N' AND c.curva IS NULL THEN w.on_hand_qty
                    WHEN w.allocatable = 'N' AND c.curva IS NOT NULL THEN c.curva * w.on_hand_qty  
                    WHEN w.allocatable = 'Y' THEN 0
                END), 0)) AS no_disponible,
                SUM(NVL((CASE
                    WHEN w.allocatable = 'N' AND c.curva IS NULL THEN 
                        (w.on_hand_qty) - ((w.on_hand_qty) - (w.wm_allocated_qty) + (w.to_be_filled_qty))
                    WHEN w.allocatable = 'N' AND c.curva IS NOT NULL THEN 
                        c.curva * ((w.on_hand_qty) - ((w.on_hand_qty) - (w.wm_allocated_qty) + (w.to_be_filled_qty)))  
                    WHEN w.allocatable = 'Y' AND c.curva IS NULL THEN 
                        (w.on_hand_qty) - (w.wm_allocated_qty) + (w.to_be_filled_qty)
                    WHEN w.allocatable = 'Y' AND c.curva IS NOT NULL THEN 
                        c.curva * ((w.on_hand_qty) - (w.wm_allocated_qty) + (w.to_be_filled_qty))  
                END), 0)) AS disponible,
                SUM(CASE
                    WHEN c.curva IS NULL THEN NVL(w.on_hand_qty, 0)
                    WHEN c.curva IS NOT NULL THEN c.curva * NVL(w.on_hand_qty, 0)
                END) -
                SUM(CASE
                    WHEN c.curva IS NULL THEN NVL(w.wm_allocated_qty, 0)
                    WHEN c.curva IS NOT NULL THEN c.curva * NVL(w.wm_allocated_qty, 0)
                END) -
                SUM(NVL((CASE
                    WHEN w.allocatable = 'N' AND c.curva IS NULL THEN w.on_hand_qty
                    WHEN w.allocatable = 'N' AND c.curva IS NOT NULL THEN c.curva * w.on_hand_qty  
                    WHEN w.allocatable = 'Y' THEN 0
                END), 0)) AS disponible_real
            FROM wm_inventory w
            LEFT OUTER JOIN locn_hdr l ON l.locn_id = w.location_id
            INNER JOIN item_cbo i ON i.item_id = w.item_id
            INNER JOIN item_cost_cbo icc ON icc.item_id = i.item_id
            LEFT OUTER JOIN (
                SELECT i.item_name sku, SUM(ibd.quantity) curva
                FROM item_cbo i
                INNER JOIN item_bom_header_wms ib ON ib.item_id = i.item_id
                INNER JOIN item_bom_detail_wms ibd ON ibd.item_bom_header_id = ib.item_bom_header_id
                WHERE i.company_id = '1001'
                GROUP BY i.item_name
            ) c ON c.sku = i.item_name
            WHERE i.item_name IN ('{skus_str}')
            AND l.zone IN ('EA0','EA1','EA2','EA4','EB1','EB2','EB3',
                        'EC1','EC3','ED1','ED2','ED3','ED4','EE1',
                        'EE2','EE3','EE4','EF1','EF2','EF3','EF4',
                        'EH1','EH2','EH3','EH4','EH5','GT0','MN1',
                        'MN2','MN3','PZ1','PZ3','PZ4','PZ5','RA1',
                        'RA2','RA3','RS1','RS2')
            GROUP BY i.item_name, i.description, l.zone
        ),
        inventory_reserva AS (
            SELECT 
                i.item_name AS sku, 
                i.description AS producto,
                l.zone,
                SUM(CASE
                    WHEN c.curva IS NULL THEN NVL(w.on_hand_qty, 0)
                    WHEN c.curva IS NOT NULL THEN c.curva * NVL(w.on_hand_qty, 0)
                END) AS on_hand,  
                SUM(CASE
                    WHEN c.curva IS NULL THEN NVL(w.wm_allocated_qty, 0)
                    WHEN c.curva IS NOT NULL THEN c.curva * NVL(w.wm_allocated_qty, 0)
                END) AS asignado,
                SUM(CASE
                    WHEN c.curva IS NULL THEN NVL(w.to_be_filled_qty, 0)
                    WHEN c.curva IS NOT NULL THEN c.curva * NVL(w.to_be_filled_qty, 0)
                END) AS llenado,
                SUM(NVL((CASE
                    WHEN w.allocatable = 'N' AND c.curva IS NULL THEN w.on_hand_qty
                    WHEN w.allocatable = 'N' AND c.curva IS NOT NULL THEN c.curva * w.on_hand_qty  
                    WHEN w.allocatable = 'Y' THEN 0
                END), 0)) AS no_disponible,
                SUM(NVL((CASE
                    WHEN w.allocatable = 'N' AND c.curva IS NULL THEN 
                        (w.on_hand_qty) - ((w.on_hand_qty) - (w.wm_allocated_qty) + (w.to_be_filled_qty))
                    WHEN w.allocatable = 'N' AND c.curva IS NOT NULL THEN 
                        c.curva * ((w.on_hand_qty) - ((w.on_hand_qty) - (w.wm_allocated_qty) + (w.to_be_filled_qty)))  
                    WHEN w.allocatable = 'Y' AND c.curva IS NULL THEN 
                        (w.on_hand_qty) - (w.wm_allocated_qty) + (w.to_be_filled_qty)
                    WHEN w.allocatable = 'Y' AND c.curva IS NOT NULL THEN 
                        c.curva * ((w.on_hand_qty) - (w.wm_allocated_qty) + (w.to_be_filled_qty))  
                END), 0)) AS disponible,
                SUM(CASE
                    WHEN c.curva IS NULL THEN NVL(w.on_hand_qty, 0)
                    WHEN c.curva IS NOT NULL THEN c.curva * NVL(w.on_hand_qty, 0)
                END) -
                SUM(CASE
                    WHEN c.curva IS NULL THEN NVL(w.wm_allocated_qty, 0)
                    WHEN c.curva IS NOT NULL THEN c.curva * NVL(w.wm_allocated_qty, 0)
                END) -
                SUM(NVL((CASE
                    WHEN w.allocatable = 'N' AND c.curva IS NULL THEN w.on_hand_qty
                    WHEN w.allocatable = 'N' AND c.curva IS NOT NULL THEN c.curva * w.on_hand_qty  
                    WHEN w.allocatable = 'Y' THEN 0
                END), 0)) AS disponible_real
            FROM wm_inventory w
            LEFT OUTER JOIN locn_hdr l ON l.locn_id = w.location_id
            INNER JOIN item_cbo i ON i.item_id = w.item_id
            INNER JOIN item_cost_cbo icc ON icc.item_id = i.item_id
            LEFT OUTER JOIN (
                SELECT i.item_name sku, SUM(ibd.quantity) curva
                FROM item_cbo i
                INNER JOIN item_bom_header_wms ib ON ib.item_id = i.item_id
                INNER JOIN item_bom_detail_wms ibd ON ibd.item_bom_header_id = ib.item_bom_header_id
                WHERE i.company_id = '1001'
                GROUP BY i.item_name
            ) c ON c.sku = i.item_name
            WHERE i.item_name IN ('{skus_str}')
            AND l.zone IN ('RR1','RR2','RR3')
            AND NOT EXISTS (SELECT 1 FROM inventory_normal WHERE inventory_normal.sku = i.item_name)  -- Solo si NO existe en zonas normales
            GROUP BY i.item_name, i.description, l.zone
        ),
        combined_inventory AS (
            SELECT * FROM inventory_normal
            UNION ALL
            SELECT * FROM inventory_reserva
        ),
        ranked_inventory AS (
            SELECT 
                sku,
                producto,
                zone,
                on_hand,
                asignado,
                llenado,
                no_disponible,
                disponible,
                disponible_real,
                ROW_NUMBER() OVER (
                    PARTITION BY sku 
                    ORDER BY 
                        CASE WHEN disponible_real > 0 THEN 1
                            WHEN on_hand >= 1 THEN 2
                            WHEN llenado >= 1 THEN 3
                            ELSE 4
                        END,
                        zone
                ) AS prioridad
            FROM combined_inventory
        )
        SELECT 
            sku,
            producto,
            zone,
            on_hand,
            asignado,
            llenado,
            no_disponible,
            disponible,
            disponible_real
        FROM ranked_inventory
        WHERE prioridad = 1
        ORDER BY sku
            
        """
        
        df_chunk = pd.read_sql(sql_stock, connection)
        df_stock_list.append(df_chunk)
        print(f"Lote {idx} procesado: {len(df_chunk)} SKUs con stock")

    df_stock = pd.concat(df_stock_list, ignore_index=True)
    df_stock.columns = df_stock.columns.str.upper()

    print(f"\nStock extraido: {len(df_stock)} registros (1 por SKU)")
    print(f"SKUs unicos con stock: {df_stock['SKU'].nunique()}")

    #cierre de coneccion dentro de wmos 
    connection.dispose()
##############################################################################################################3

    #La combinacion de los dos data set es por medio de merge     
    print("\n[3] Combinando datasets con pd.merge()...")
    df_merge = pd.merge(df_retenido, df_stock, on='SKU', how='left', suffixes=('', '_stock'))
    
    #si no se encuentra data en dentro de las columnas asignadas simplemente se rellena con un 0 
    stock_cols = ['ON_HAND', 'ASIGNADO', 'LLENADO', 'NO_DISPONIBLE', 'DISPONIBLE', 'DISPONIBLE_REAL']
    for col in stock_cols:
        if col in df_merge.columns:
            df_merge[col] = df_merge[col].fillna(0)
    
    print(f"Merge completado: {len(df_merge)} registros")
    

###############################################################################################################
    print("\n[4] Agregando análisis...")

    # Definir zonas de rack (reserva)
    ZONAS_RACK = ['RR1', 'RR2', 'RR3']

    # Definir zonas activas (picking - no rack)
    ZONAS_ACTIVAS = ['EA0','EA1','EA2','EA4','EB1','EB2','EB3',
                    'EC1','EC3','ED1','ED2','ED3','ED4','EE1',
                    'EE2','EE3','EE4','EF1','EF2','EF3','EF4',
                    'EH1','EH2','EH3','EH4','EH5','GT0','MN1',
                    'MN2','MN3','PZ1','PZ3','PZ4','PZ5','RA1',
                    'RA2','RA3','RS1','RS2']

    # Se hace un análisis para saber si el pedido se puede asignar o no 
    if all(col in df_merge.columns for col in ['DISPONIBLE_REAL', 'U_PEDIDAS', 'LLENADO', 'ON_HAND', 'ZONE']):
        
        df_merge['DEFICIT'] = (df_merge['U_PEDIDAS'] - df_merge['DISPONIBLE_REAL']).clip(lower=0)
        
        def determinar_estado(row):
            disponible_real = row['DISPONIBLE_REAL']
            llenado = row['LLENADO']
            u_pedidas = row['U_PEDIDAS']
            zone = row['ZONE']
            
            # Verificar si la zona es válida
            if pd.isna(zone) or zone == '' or str(zone).strip() == '':
                es_zona_activa = False
                es_zona_rack = False
            else:
                es_zona_activa = zone in ZONAS_ACTIVAS
                es_zona_rack = zone in ZONAS_RACK
            
            # PUNTO 1: ACTIVO - Asignable
            # Solo si disponible_real >= u_pedidas Y está en zona activa (no rack)
            if disponible_real >= u_pedidas and es_zona_activa:
                return 'ACTIVO - Asignable'
            
            # PUNTO 2: REQUIERE REABASTO
            # Solo si está en zona de rack Y disponible_real >= u_pedidas
            elif es_zona_rack and disponible_real >= u_pedidas:
                return 'REQUIERE REABASTO'
            
            # PUNTO 3: EN PROCESO DE REABASTO
            # Si llenado >= u_pedidas (independiente del disponible_real)
            elif llenado >= u_pedidas:
                return 'EN PROCESO DE REABASTO'
            
            # Cualquier otro caso: SIN STOCK
            else:
                return 'SIN STOCK'
        
        df_merge['ESTADO'] = df_merge.apply(determinar_estado, axis=1)
        df_merge['PUEDE_CUMPLIR'] = df_merge['ESTADO'] == 'ACTIVO - Asignable'
        
        print(f"\nRESUMEN:")
        print(f"Total registros: {len(df_merge)}")
        print(f"\nDistribución por ESTADO:")
        print(df_merge['ESTADO'].value_counts())
        print(f"\nLíneas que pueden cumplirse desde ACTIVO: {df_merge['PUEDE_CUMPLIR'].sum()} ({df_merge['PUEDE_CUMPLIR'].mean()*100:.1f}%)")
        
    else:
        print("ADVERTENCIA: No se pudieron calcular métricas de disponibilidad")
        print(f"Columnas disponibles: {list(df_merge.columns)}")

    # Aca se cuenta la cantidad de DO para ver cuales se repite 
    do_counts = df_merge.groupby('DO').size().reset_index(name='TOTAL_LINEAS_DO')

##################################################################################################################
    print("\n[5] Haciendo Analisis del DataSet...")

    do_counts['DO_REPETIDO'] = do_counts['TOTAL_LINEAS_DO'] > 1

    df_merge = df_merge.merge(do_counts, on='DO', how='left')

    df_merge['DO_REPETIDO'] = df_merge['DO_REPETIDO'].map({True: 'SI', False: 'NO'})
   
    df_merge['POSICION_LINEA_EN_DO'] = df_merge.groupby('DO').cumcount() + 1

    #separacion de numeros categoricos de numericos para que el modelo pueda leer los datos a base de numeros 
    df_num = df_merge.select_dtypes(include='number').copy()
    df_cat = df_merge.select_dtypes(exclude='number').copy()
    
    
    #No se necesitan estas columnas para poder hacer un analisis detallado del pedido   
    df_cat_Wave = df_cat.drop(['FECHA_CREACION_WMOS', 'FECHA_PICKING', 'TIPO', 'NOMBRE_TIENDA_DESTINO', 
                            'CIUDAD_DESTINO', 'DESCRIPCION', 'PRODUCTO', 'DESCRIPCION_ESTADO_PEDIDO', 'DESCRIPCION_ESTADO_LINEA'], axis=1)
    print(df_cat_Wave)

    #Mapeo a base de reglas de negocio que le dan peso a cada variable (preguntar a rafa lo de revisar)
    mapeos = {
        'FLUJO': {'HD': 1, 'STS': 0},
        'FLUJO_DETALLADO': {'REGULAR': 1, 'REVISAR': 1, 'SAME DAY': 2, '180 MINUTOS': 3},
        'CONVEYABLE': {'N': 0, 'Y': 1},
        'PLURALIDAD': {'SINGLE': 1, 'MULTI': 2},
        'FUENTE_VENTA': {'3P': 1, '1P': 2},
        'PUEDE_CUMPLIR': {False: 0, True: 1},
        'TIENDA_DESTINO':{'211': 1, '8885': 1, '209': 1, '643': 1, '850': 1, '8884': 1, '857': 1, '716': 1, 
                          '8880': 1, '106': 1, '9991': 1, '883': 1, '207': 1, '861': 1, '202': 1, '208': 1, 
                          '102': 1, '101': 1, '8886': 1, '204': 1, '856': 1,'212': 1, '9994': 1, '210': 1, 
                          '885': 1 },
        'ESTADO': {'ACTIVO - Asignable': 4, 'REQUIERE REABASTO': 3, 'EN PROCESO DE REABASTO': 2, 'SIN STOCK': 0, 'REVISAR':1}
         }

    #se hace el mapeo automatico de cada columna 
    for columna, mapeo in mapeos.items():
        df_cat_Wave[columna] = df_cat_Wave[columna].map(mapeo).fillna(0).astype(int)


    print("\nDataFrame final con columnas convertidas:")
    print(df_cat_Wave.head())
    print(df_cat_Wave.dtypes)

    #Se separan los flujos segun su peso 

    df_final = pd.concat([df_num,df_cat_Wave],axis=1)

    df_180 = df_final[df_final['FLUJO_DETALLADO'] == 3].copy()
    df_SD = df_final[df_final['FLUJO_DETALLADO'] == 2].copy()
    df_ND = df_final[df_final['FLUJO_DETALLADO'] == 1].copy()  

##########################################################################################################
    print("\n[6] Agregando analisis de prioridad SD...")
    df_cluster_SD = df_SD.copy()
    df_cluster_SD['PUNTAJE_PRIORIDAD'] = 0

    #Puede clumplir tiene mas prioridad que los demas 
    df_cluster_SD.loc[df_cluster_SD['PUEDE_CUMPLIR']==1, 'PUNTAJE_PRIORIDAD'] += 1000

    #Si es Conveyable tiene mas prioridad que los demas 
    df_cluster_SD.loc[df_cluster_SD['CONVEYABLE']== 1, 'PUNTAJE_PRIORIDAD'] += 500

    #Si su plularidad es multi tiene mas prioridad que los demas 
    df_cluster_SD.loc[df_cluster_SD['PLURALIDAD']==2, 'PUNTAJE_PRIORIDAD'] += 200

    #Si el disponible real osea el stock es mayor es mejor tomarlo dentro del modelo 
    df_cluster_SD['PUNTAJE_PRIORIDAD'] += df_cluster_SD['DISPONIBLE_REAL'].fillna(0) *0.1

    #Si el deficit es 0 entonces si se encuentra se puede generar la ola para ese pedido 
    df_cluster_SD.loc[df_cluster_SD['DEFICIT']== 0, 'PUNTAJE_PRIORIDAD'] += 50

    #Si el estado dice que si se puede cumplir activo asignable si da 30 
    df_cluster_SD.loc[df_cluster_SD['ESTADO']== 4, 'PUNTAJE_PRIORIDAD'] += 30

    #Si el estado dice reabasto se da un puntaje de 20
    df_cluster_SD.loc[df_cluster_SD['ESTADO']== 3, 'PUNTAJE_PRIORIDAD'] += 20

    #Si el estado dice que esta en proceso de reabasto se da un puntaje de 10
    df_cluster_SD.loc[df_cluster_SD['ESTADO']== 2, 'PUNTAJE_PRIORIDAD'] += 10

    df_cluster_SD['PUNTAJE_PROMEDIO_DO'] = df_cluster_SD.groupby('DO')['PUNTAJE_PRIORIDAD'].transform('mean')

    df_cluster_SD = df_cluster_SD.sort_values([ 'DO', 'POSICION_LINEA_EN_DO'], 
    ascending=[True, True]).reset_index(drop=True)

    '''df_cluster_SD['CLUSTER'] = (df_cluster_SD.index//300) + 1
    df_cluster_SD['POSICION_EN_CLUSTER'] = (df_cluster_SD.index %300) + 1'''

    '''# Asignar nivel de prioridad
    def asignar_nivel_prioridad(cluster_num):
        if cluster_num == 1:
            return 'ALTA'
        elif cluster_num == 2:
            return 'MEDIA-ALTA'
        elif cluster_num == 3:
            return 'MEDIA'
        elif cluster_num == 4:
            return 'MEDIA-BAJA'
        else:
            return 'BAJA'

    df_cluster_SD['NIVEL_PRIORIDAD'] = df_cluster_SD['CLUSTER'].apply(asignar_nivel_prioridad)'''

##########################################################################################################
    print("\n[7] Agregando analisis de prioridad ND...")
    df_cluster_ND = df_ND.copy()
    df_cluster_ND['PUNTAJE_PRIORIDAD'] = 0

    #Puede clumplir tiene mas prioridad que los demas 
    df_cluster_ND.loc[df_cluster_ND['PUEDE_CUMPLIR']==1, 'PUNTAJE_PRIORIDAD'] += 1000

    #Si es Conveyable tiene mas prioridad que los demas 
    df_cluster_ND.loc[df_cluster_ND['CONVEYABLE']== 1, 'PUNTAJE_PRIORIDAD'] += 500

    #Si su plularidad es multi tiene mas prioridad que los demas 
    df_cluster_ND.loc[df_cluster_ND['PLURALIDAD']==2, 'PUNTAJE_PRIORIDAD'] += 200

    #Si el disponible real osea el stock es mayor es mejor tomarlo dentro del modelo 
    df_cluster_ND['PUNTAJE_PRIORIDAD'] += df_cluster_ND['DISPONIBLE_REAL'].fillna(0) *0.1

    #Si el deficit es 0 entonces si se encuentra se puede generar la ola para ese pedido 
    df_cluster_ND.loc[df_cluster_ND['DEFICIT']== 0, 'PUNTAJE_PRIORIDAD'] += 50

    #Si el estado dice que si se puede cumplir activo asignable si da 30 
    df_cluster_ND.loc[df_cluster_ND['ESTADO']== 4, 'PUNTAJE_PRIORIDAD'] += 30

    #Si el estado dice reabasto se da un puntaje de 20
    df_cluster_ND.loc[df_cluster_ND['ESTADO']== 3, 'PUNTAJE_PRIORIDAD'] += 20

    #Si el estado dice que esta en proceso de reabasto se da un puntaje de 10
    df_cluster_ND.loc[df_cluster_ND['ESTADO']== 2, 'PUNTAJE_PRIORIDAD'] += 10

    df_cluster_ND['PUNTAJE_PROMEDIO_DO'] = df_cluster_ND.groupby('DO')['PUNTAJE_PRIORIDAD'].transform('mean')

    df_cluster_ND = df_cluster_ND.sort_values([ 'DO', 'POSICION_LINEA_EN_DO'], 
    ascending=[True, True]).reset_index(drop=True)

    '''df_cluster_SD['CLUSTER'] = (df_cluster_SD.index//300) + 1
    df_cluster_SD['POSICION_EN_CLUSTER'] = (df_cluster_SD.index %300) + 1'''

    '''# Asignar nivel de prioridad
    def asignar_nivel_prioridad(cluster_num):
        if cluster_num == 1:
            return 'ALTA'
        elif cluster_num == 2:
            return 'MEDIA-ALTA'
        elif cluster_num == 3:
            return 'MEDIA'
        elif cluster_num == 4:
            return 'MEDIA-BAJA'
        else:
            return 'BAJA'

    df_cluster_SD['NIVEL_PRIORIDAD'] = df_cluster_SD['CLUSTER'].apply(asignar_nivel_prioridad)'''

################################################################################################################
    print("\n[8] Guardando resultados...")
    

    df_SD = df_cluster_SD[df_cluster_SD['FLUJO_DETALLADO'] == 2].copy()

    df_ND = df_cluster_ND[df_cluster_ND['FLUJO_DETALLADO'] == 1].copy()  

    df_merge.to_csv(f'Data/pedidos_merge.csv', index=False, encoding='utf-8-sig')
    print(f"✓ Archivo generado: pedidos_merge.csv ({len(df_merge)} registros)")

    df_180.to_csv(f'Data/pedidos_180.csv', index=False, encoding='utf-8-sig')
    print(f"✓ Archivo generado: pedidos_180.csv ({len(df_180)} registros)")

    
    df_SD.to_csv(f'Data/pedidos_SD.csv', index=False, encoding='utf-8-sig')
    print(f"✓ Archivo generado: pedidos_SD.csv ({len(df_SD)} registros)")

    
    df_ND.to_csv(f'Data/pedidos_ND_revisar.csv', index=False, encoding='utf-8-sig')
    print(f"✓ Archivo generado: pedidos_ND_revisar.csv ({len(df_ND)} registros)")


    with pd.ExcelWriter('Data/datasets_combinados.xlsx', engine='openpyxl') as writer:
        df_merge.to_excel(writer, sheet_name='Merge', index=False)
        #df_stock.to_excel(writer, sheet_name='Stock', index=False)
        #df_retenido.to_excel(writer, sheet_name='Ordenes', index=False)
        df_num.to_excel(writer, sheet_name='df-cuantitativos', index=False)
        df_cat_Wave.to_excel(writer, sheet_name='df-cualitativos', index=False) 
        df_final.to_excel(writer, sheet_name='df-Final-Wave', index=False) 
        df_180.to_excel(writer, sheet_name='df_180', index= False )
        df_cluster_SD.to_excel(writer, sheet_name='df-SD', index= False)
        df_cluster_ND.to_excel(writer, sheet_name='df-ND', index= False)
    
    print("Archivo guardado: datasets_combinados.xlsx")


    return df_merge


def main():
    start_time=time.time()
    print("===============================")
    print("COMBINACION DE DATASETS POR SKU")
    print("===============================")

    #llama a toda la funcion para que se haga toda la ejecucion 
    df_merge = extract_and_combine_datasets()
    
    if df_merge is not None:
        print("\n" + "==================")
        print("PROCESO COMPLETADO")
        print("==================")
        
        print("\nPrimeras filas (MERGE):")
        columnas_mostrar = ['DO', 'SKU', 'U_PEDIDAS', 'DISPONIBLE', 'DEFICIT', 'ESTADO']
        columnas_disponibles = [col for col in columnas_mostrar if col in df_merge.columns]
        
        if columnas_disponibles:
            print(df_merge[columnas_disponibles].head(10))
        else:
            print(df_merge.head(10))
    else:
        print("\nERROR: No se pudo completar el proceso")
    
    end_time=time.time()
    processing_time=end_time-start_time
    print(f"\nScript execution time: {processing_time:.2f} seconds ({processing_time/60:.2f} minutes)")
    
    return df_merge


if __name__ == "__main__":
    df_merge = main()


