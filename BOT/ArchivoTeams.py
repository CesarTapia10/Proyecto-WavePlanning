import requests
import json
import os
import time
import pandas as pd
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class TeamsFileSender:
    def __init__(self, webhook_url):
        self.webhook_url = webhook_url
    
    def obtener_tamano_archivo(self, ruta_archivo):
        """Retorna el tamaño del archivo en KB"""
        tamano_bytes = os.path.getsize(ruta_archivo)
        return tamano_bytes / 1024

    def enviar_mensaje_directo(self, titulo, contenido, color="0078D4"):
        """Envía un mensaje directamente a Teams sin leer archivo"""
        try:
            mensaje = {
                "@type": "MessageCard",
                "@context": "https://schema.org/extensions",
                "summary": titulo,
                "themeColor": color,
                "title": titulo,
                "sections": [{
                    "activityTitle": "Contenido:",
                    "text": f"```\n{contenido}\n```"
                }]
            }
            
            response = requests.post(
                self.webhook_url,
                data=json.dumps(mensaje),
                headers={'Content-Type': 'application/json'},
                verify=False,
                timeout=30
            )
            
            if response.status_code in [200, 202]:
                print(f" Mensaje enviado exitosamente (Status: {response.status_code})")
                return True
            else:
                print(f" Error {response.status_code}: {response.text}")
                return False
                
        except Exception as e:
            print(f" Error al enviar mensaje: {str(e)}")
            return False
    
    def enviar_grupo_dos(self, grupo_num, dos_list, total_grupos):
        """Envía un grupo específico de DOs a Teams"""
        try:
            # Construir el mensaje
            contenido = f"GRUPO {grupo_num} - ASIGNAR A WAVE #{grupo_num}\n"
            contenido += "=" * 60 + "\n\n"
            contenido += f"• Total de DOs en este grupo: {len(dos_list)}\n"
            contenido += f"• Acción: PUEDE ASIGNARSE A WAVE\n\n"
            contenido += "DELIVERY ORDERS:\n"
            contenido += "-" * 60 + "\n"
            
            # Agregar DOs (numerados)
            for idx, do in enumerate(dos_list, 1):
                contenido += f"{idx:3d}. {do}\n"
            
            contenido += "\n" + "=" * 60
            
            titulo = f" WAVE #{grupo_num}/{total_grupos} - {len(dos_list)} DOs Asignables"
            
            return self.enviar_mensaje_directo(titulo, contenido, color="28A745")
            
        except Exception as e:
            print(f" Error al enviar grupo {grupo_num}: {str(e)}")
            return False
    
    def enviar_resumen_ejecutivo(self, stats):
        """Envía el resumen ejecutivo inicial"""
        try:
            contenido = "RESUMEN EJECUTIVO - WAVE PLANNING\n"
            contenido += "=" * 60 + "\n"
            contenido += f"Fecha: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
            contenido += f"Total DOs procesados:      {stats['total_dos']}\n"
            contenido += f"DOs ASIGNABLES (ALTA):     {stats['asignables']} ({stats['asignables']/stats['total_dos']*100:.1f}%)\n"
            contenido += f"DOs NO ASIGNABLES:         {stats['no_asignables']} ({stats['no_asignables']/stats['total_dos']*100:.1f}%)\n"
            contenido += f"Total grupos (waves):      {stats['grupos_creados']}\n"
            
            if stats['grupos_creados'] > 0:
                contenido += f"Promedio DOs por grupo:    {stats['asignables']/stats['grupos_creados']:.1f}\n"
            
            titulo = " RESUMEN EJECUTIVO - Wave Planning"
            
            return self.enviar_mensaje_directo(titulo, contenido, color="0078D4")
            
        except Exception as e:
            print(f" Error al enviar resumen: {str(e)}")
            return False
    
    def enviar_resumen_y_link(self, ruta_archivo):
        """Envía solo un resumen del archivo si es muy grande"""
        try:
            with open(ruta_archivo, 'r', encoding='utf-8') as f:
                contenido = f.read()
            
            nombre_archivo = os.path.basename(ruta_archivo)
            lineas = contenido.split('\n')
            
            # Extraer resumen (primeras 50 líneas)
            resumen = '\n'.join(lineas[:50])
            if len(lineas) > 50:
                resumen += f"\n\n... ({len(lineas) - 50} líneas adicionales)"
            
            mensaje = {
                "@type": "MessageCard",
                "@context": "https://schema.org/extensions",
                "summary": f"Resumen: {nombre_archivo}",
                "themeColor": "0078D4",
                "title": f" {nombre_archivo} (Archivo grande)",
                "sections": [
                    {
                        "activityTitle": "Resumen del contenido:",
                        "text": f"```\n{resumen}\n```"
                    },
                    {
                        "activityTitle": "Información:",
                        "facts": [
                            {"name": "Total de líneas:", "value": str(len(lineas))},
                            {"name": "Tamaño:", "value": f"{self.obtener_tamano_archivo(ruta_archivo):.2f} KB"},
                            {"name": "Ubicación:", "value": ruta_archivo}
                        ]
                    }
                ]
            }
            
            response = requests.post(
                self.webhook_url,
                data=json.dumps(mensaje),
                headers={'Content-Type': 'application/json'},
                verify=False,
                timeout=30
            )
            
            return response.status_code in [200, 202]
            
        except Exception as e:
            print(f" Error: {str(e)}")
            return False
    
    def enviar_archivo(self, ruta_archivo):
        try:
            if not os.path.exists(ruta_archivo):
                print(f" Error: El archivo '{ruta_archivo}' no existe")
                return False
            
            with open(ruta_archivo, 'r', encoding='utf-8') as f:
                contenido = f.read()
            
            nombre_archivo = os.path.basename(ruta_archivo)
            
            mensaje = {
                "@type": "MessageCard",
                "@context": "https://schema.org/extensions",
                "summary": f"Archivo: {nombre_archivo}",
                "themeColor": "0078D4",
                "title": f" {nombre_archivo}",
                "sections": [{
                    "activityTitle": "Contenido del archivo:",
                    "text": f"```\n{contenido}\n```"
                }]
            }
            
            response = requests.post(
                self.webhook_url,
                data=json.dumps(mensaje),
                headers={'Content-Type': 'application/json'},
                verify=False
            )
            
            if response.status_code in [200, 202]:
                print(f" Archivo '{nombre_archivo}' enviado exitosamente (Status: {response.status_code})")
                return True
            else:
                print(f" Error al enviar '{nombre_archivo}': {response.status_code} - {response.text}")
                return False
                
        except Exception as e:
            print(f" Error al procesar '{ruta_archivo}': {str(e)}")
            return False
    
    def enviar_multiples_archivos(self, lista_rutas, delay=2):
        print("="*60)
        print(f" ENVIANDO {len(lista_rutas)} ARCHIVO(S) A TEAMS")
        print("="*60)
        
        resultados = []
        exitosos = 0
        fallidos = 0
        
        for i, ruta in enumerate(lista_rutas, 1):
            print(f"\n[{i}/{len(lista_rutas)}] Procesando: {os.path.basename(ruta)}")
            
            resultado = self.enviar_resumen_y_link(ruta)
            resultados.append({
                'ruta': ruta,
                'nombre': os.path.basename(ruta),
                'exitoso': resultado
            })
            
            if resultado:
                exitosos += 1
            else:
                fallidos += 1
            
            if i < len(lista_rutas):
                time.sleep(delay)
        
        print("\n" + "="*60)
        print(" RESUMEN DEL ENVÍO")
        print("="*60)
        print(f" Exitosos: {exitosos}")
        print(f" Fallidos: {fallidos}")
        print(f" Total: {len(lista_rutas)}")
        print("="*60)
        
        return exitosos, fallidos, resultados


def procesar_y_enviar_dos_desde_csv(csv_path, webhook_url, delay_entre_grupos=3):
    """
    Lee un CSV con DOs priorizados y envía los grupos a Teams
    
    Args:
        csv_path: Ruta al CSV con columnas 'DO' y 'ETIQUETA_CATEGORIA'
        webhook_url: URL del webhook de Teams
        delay_entre_grupos: Segundos de espera entre cada grupo (default: 3)
    """
    
    print("="*80)
    print(" PROCESANDO Y ENVIANDO DOs A TEAMS")
    print("="*80)
    
    try:
        # 1. Leer CSV
        print(f"\n[1/4] Leyendo CSV: {csv_path}")
        df = pd.read_csv(csv_path, encoding='utf-8-sig')
        print(f" CSV cargado: {len(df)} registros")
        
        # 2. Filtrar DOs asignables
        print(f"\n[2/4] Filtrando DOs asignables...")
        alta_stock = df[df['ETIQUETA_CATEGORIA'] == 'ALTA - Stock disponible'].copy()
        otras_categorias = df[df['ETIQUETA_CATEGORIA'] != 'ALTA - Stock disponible'].copy()
        
        print(f" DOs ASIGNABLES: {len(alta_stock)}")
        print(f" DOs NO ASIGNABLES: {len(otras_categorias)}")
        
        if len(alta_stock) == 0:
            print("\n No hay DOs asignables. Abortando envío.")
            return False
        
        # 3. Crear grupos de 300
        print(f"\n[3/4] Creando grupos de 300 DOs...")
        alta_stock['GRUPO_WAVE'] = ((alta_stock.reset_index(drop=True).index) // 300) + 1
        total_grupos = alta_stock['GRUPO_WAVE'].max()
        print(f" Total de grupos: {total_grupos}")
        
        # 4. Enviar a Teams
        print(f"\n[4/4] Enviando mensajes a Teams...")
        sender = TeamsFileSender(webhook_url)
        
        # Enviar resumen ejecutivo primero
        stats = {
            'total_dos': len(df),
            'asignables': len(alta_stock),
            'no_asignables': len(otras_categorias),
            'grupos_creados': total_grupos
        }
        
        print(f"\n Enviando resumen ejecutivo...")
        sender.enviar_resumen_ejecutivo(stats)
        time.sleep(delay_entre_grupos)
        
        # Enviar cada grupo
        exitosos = 0
        fallidos = 0
        
        for grupo in range(1, total_grupos + 1):
            print(f"\n Enviando GRUPO {grupo}/{total_grupos}...")
            
            # Obtener DOs del grupo
            grupo_df = alta_stock[alta_stock['GRUPO_WAVE'] == grupo]
            dos_list = grupo_df['DO'].tolist()
            
            # Enviar
            if sender.enviar_grupo_dos(grupo, dos_list, total_grupos):
                exitosos += 1
            else:
                fallidos += 1
            
            # Esperar entre grupos (excepto el último)
            if grupo < total_grupos:
                time.sleep(delay_entre_grupos)
        
        # Resumen final
        print("\n" + "="*80)
        print(" RESUMEN FINAL")
        print("="*80)
        print(f" Grupos enviados exitosamente: {exitosos}/{total_grupos}")
        print(f" Grupos fallidos: {fallidos}/{total_grupos}")
        print(f" Total DOs enviados: {len(alta_stock)}")
        print("="*80)
        
        return exitosos == total_grupos
        
    except FileNotFoundError:
        print(f" Error: No se encontró el archivo '{csv_path}'")
        return False
    except KeyError as e:
        print(f" Error: Columna faltante en CSV: {e}")
        print("   El CSV debe tener las columnas: 'DO' y 'ETIQUETA_CATEGORIA'")
        return False
    except Exception as e:
        print(f" Error inesperado: {str(e)}")
        return False


if __name__ == "__main__":
    # Configuración
    WEBHOOK_URL = "https://defaultc4a8886bf140478bac47249555c30a.fd.environment.api.powerplatform.com:443/powerautomate/automations/direct/workflows/358dbf0af23a4fcf87064215d6f9f07a/triggers/manual/paths/invoke?api-version=1&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0&sig=CnjE4jMov4lXySL2VOdLjzuCpSUxeVSegvlw91yz6KI"
    
    # Ruta al CSV con los DOs priorizados
    CSV_PATH = 'Data/todos_dos_ranking.csv'  # O el que uses
    
    # Opción 1: Procesar CSV y enviar grupos automáticamente
    print("\n MODO: Enviar grupos de DOs desde CSV")
    procesar_y_enviar_dos_desde_csv(CSV_PATH, WEBHOOK_URL, delay_entre_grupos=3)
    
    # Opción 2: Enviar archivos TXT tradicionales
    # sender = TeamsFileSender(WEBHOOK_URL)
    # archivos_a_enviar = [
    #     'Message/mensaje_dos_ND.txt',
    #     'Message/mensaje_Skus_En_Proceso_Reabasto_ND.txt',
    #     'Message/mensaje_Skus_Necesitan_Reabasto_ND.txt',
    #     'Message/mensaje_Skus_SinStock_ND.txt',
    # ]
    # exitosos, fallidos, detalles = sender.enviar_multiples_archivos(archivos_a_enviar)