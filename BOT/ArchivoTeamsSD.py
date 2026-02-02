import requests
import json
import os
import time
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class TeamsFileSender:
    def __init__(self, webhook_url):
        self.webhook_url = webhook_url
    
    def enviar_archivo(self, ruta_archivo):
        try:
            # Verificar si el archivo existe
            if not os.path.exists(ruta_archivo):
                print(f" Error: El archivo '{ruta_archivo}' no existe")
                return False
            
            # Leer el contenido del archivo
            with open(ruta_archivo, 'r', encoding='utf-8') as f:
                contenido = f.read()
            
            nombre_archivo = os.path.basename(ruta_archivo)
            
            # Preparar el mensaje para Teams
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
            
            # Enviar a Teams
            response = requests.post(
            self.webhook_url,
            data=json.dumps(mensaje),
            headers={'Content-Type': 'application/json'},
            verify=False  # Deshabilita la verificación SSL
            )
            
            
            # Aceptar tanto 200 como 202
            if response.status_code in [200, 202]:
                print(f"Archivo '{nombre_archivo}' enviado exitosamente (Status: {response.status_code})")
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
            
            resultado = self.enviar_archivo(ruta)
            resultados.append({
                'ruta': ruta,
                'nombre': os.path.basename(ruta),
                'exitoso': resultado
            })
            
            if resultado:
                exitosos += 1
            else:
                fallidos += 1
            
            # Esperar entre envíos para no saturar el webhook
            if i < len(lista_rutas):
                time.sleep(delay)
        
        # Resumen final
        print("\n" + "="*60)
        print("RESUMEN DEL ENVÍO")
        print("="*60)
        print(f"Exitosos: {exitosos}")
        print(f"Fallidos: {fallidos}")
        print(f"Total: {len(lista_rutas)}")
        print("="*60)
        
        return exitosos, fallidos, resultados
    
    def enviar_carpeta_completa(self, ruta_carpeta, extension='.txt'):
        """
        Envía todos los archivos de una carpeta a Teams
        
        Args:
            ruta_carpeta: Ruta de la carpeta
            extension: Extensión de archivos a enviar (default: '.txt')
        """
        try:
            if not os.path.exists(ruta_carpeta):
                print(f" La carpeta '{ruta_carpeta}' no existe")
                return False
            
            # Obtener todos los archivos con la extensión especificada
            archivos = [
                os.path.join(ruta_carpeta, f) 
                for f in os.listdir(ruta_carpeta) 
                if f.endswith(extension)
            ]
            
            if not archivos:
                print(f"No se encontraron archivos {extension} en '{ruta_carpeta}'")
                return False
            
            print(f" Encontrados {len(archivos)} archivo(s) en '{ruta_carpeta}'")
            
            # Enviar todos los archivos
            return self.enviar_multiples_archivos(archivos)
            
        except Exception as e:
            print(f"Error al procesar carpeta: {str(e)}")
            return False



if __name__ == "__main__":
    # Configurar el webhook
    WEBHOOK_URL = "https://defaultc4a8886bf140478bac47249555c30a.fd.environment.api.powerplatform.com:443/powerautomate/automations/direct/workflows/358dbf0af23a4fcf87064215d6f9f07a/triggers/manual/paths/invoke?api-version=1&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0&sig=CnjE4jMov4lXySL2VOdLjzuCpSUxeVSegvlw91yz6KI"
    
    sender = TeamsFileSender(WEBHOOK_URL)
    
    archivos_a_enviar = [
        'Message/instrucciones_wave_planningSD.txt',
        'Message/mensaje_dos_SD.txt',
        'Message/mensaje_Skus_En_Proceso_Reabasto_SD.txt',
        'Message/mensaje_Skus_Necesitan_Reabasto_SD.txt',
        'Message/mensaje_Skus_SinStock_SD.txt',  
    ]
    
    exitosos, fallidos, detalles = sender.enviar_multiples_archivos(archivos_a_enviar)
    

    
   




     