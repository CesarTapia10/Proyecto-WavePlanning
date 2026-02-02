import pandas as pd


df_SD = pd.read_csv('Data/pedidos_SD.csv', encoding='utf-8-sig')


dos_sin_stock = df_SD[
    (df_SD['ESTADO'] == 0) 
]['DO'].unique().tolist()

Skus_sin_stock= df_SD[
    (df_SD['ESTADO']==0)
]['SKU'].unique().tolist()

Skus_en_proceso_reabasto= df_SD[
    (df_SD['ESTADO']==2)
][['SKU', 'ZONE', 'U_PEDIDAS']].copy()

Skus_necesitan_reabasto = df_SD[
    (df_SD['ESTADO'] == 3)
][['SKU', 'ZONE', 'U_PEDIDAS']].copy()

dos_con_stock = df_SD[
    (df_SD['ESTADO'] == 4) 
]['DO'].unique().tolist()

dos_nececitian_reabasto = df_SD[
    (df_SD['ESTADO'] == 3) 
]['DO'].unique().tolist()

dos_Proceso_reabasto = df_SD[
    (df_SD['ESTADO'] == 2) 
]['DO'].unique().tolist()



todos_dos = df_SD['DO'].unique().tolist()

mensaje = f"*Pedidos SD* - Resumen\n"
mensaje += f"━━━━━━━━━━━━━━━━━━━━━━\n\n"

mensaje += f" *Total de DOs:* {len(todos_dos)}\n"
mensaje += f" *Con stock:* {len(dos_con_stock)}\n"
mensaje += f" *Sin stock:* {len(dos_sin_stock)}\n"
mensaje += f" *Que necesitan Rebasto:* {len(dos_nececitian_reabasto)}\n"
mensaje += f" *Estan en proceso de reabsto:* {len(dos_Proceso_reabasto)}\n\n"

if dos_con_stock:
    mensaje += f" *DOs CON STOCK* ({len(dos_con_stock)}):\n"
    mensaje += "\n".join([f"  • {do}" for do in dos_con_stock])
    mensaje += "\n\n"

if dos_sin_stock:
    mensaje += f" *DOs SIN STOCK* ({len(dos_sin_stock)}):\n"
    mensaje += "\n".join([f"  • {do}" for do in dos_sin_stock])
    mensaje += "\n\n"
    mensaje += "Estos pedidos requieren atención: no tienen zona asignada o no tienen stock \n"
if dos_nececitian_reabasto:
    mensaje += f" *DOs NECESITAN REABASTO* ({len(dos_nececitian_reabasto)}):\n"
    mensaje += "\n".join([f"  • {do}" for do in dos_nececitian_reabasto])
    mensaje += "\n\n"
    mensaje += "Estos pedidos requieren reabasto inmediato\n"
if dos_Proceso_reabasto:
    mensaje += f" *DOs EN PROCESO DE REABASTO* ({len(dos_Proceso_reabasto)}):\n"
    mensaje += "\n".join([f"  • {do}" for do in dos_Proceso_reabasto])
    mensaje += "\n\n"
    mensaje += "Estos pedidos estan en proceso de reabasto\n"


#####################################################################################################
# NECESITAN REABASTO SD #############################################################################
#####################################################################################################

# Agrupar por zona y SKU, sumando las unidades pedidas
skus_agrupadosRe = Skus_necesitan_reabasto.groupby(['ZONE', 'SKU'])['U_PEDIDAS'].sum().reset_index()

skus_por_zonaRE = {}
for zona in skus_agrupadosRe['ZONE'].unique():
    skus_por_zonaRE[zona] = skus_agrupadosRe[skus_agrupadosRe['ZONE'] == zona][['SKU', 'U_PEDIDAS']].values.tolist()

#totales
total_skus = len(skus_agrupadosRe)
total_unidades = skus_agrupadosRe['U_PEDIDAS'].sum()


mensaje2 = f"*Pedidos SD* - Necesitan Reabasto\n"
mensaje2 += f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
mensaje2 += f"*Resumen General*\n"
mensaje2 += f"   • Total de SKUs únicos: {total_skus}\n"
mensaje2 += f"   • Total de unidades a reabastecer: {int(total_unidades):,}\n"
mensaje2 += f"   • Zonas afectadas: {len(skus_por_zonaRE)}\n\n"

# Resumen por zona
mensaje2 += f" *Resumen por Zona*\n"
mensaje2 += f"{'─'*50}\n"
for zona in sorted(skus_por_zonaRE.keys()):
    skus_zona = skus_por_zonaRE[zona]
    total_zona = sum([cantidad for _, cantidad in skus_zona])
    mensaje2 += f"   Zona {zona:6s} → {len(skus_zona):3d} SKUs | {int(total_zona):,} unidades\n"
mensaje2 += f"{'─'*50}\n\n"

# Detalle por zona
mensaje2 += f"*Detalle de SKUs por Zona*\n\n"

if skus_por_zonaRE:
    for zona in sorted(skus_por_zonaRE.keys()):
        skus_zona = skus_por_zonaRE[zona]
        total_zona = sum([cantidad for _, cantidad in skus_zona])
        
        mensaje2 += f"{'═'*50}\n"
        mensaje2 += f" ZONA: {zona}\n"
        mensaje2 += f" SKUs: {len(skus_zona)} | Total unidades: {int(total_zona):,}\n"
        mensaje2 += f"{'═'*50}\n\n"
        
        # Listar SKUs con cantidades
        for i, (sku, cantidad) in enumerate(skus_zona, 1):
            mensaje2 += f"  {i:2d}. {sku} → {int(cantidad):6,} unidades\n"
        
        mensaje2 += "\n"
    
    mensaje2 += f"{'━'*50}\n"
    mensaje2 += "*Acción requerida:* Reabasto urgente de estos SKUs\n"
else:
    mensaje2 += "No hay SKUs que necesiten reabasto en este momento\n"

########################################################################################################
# ESTAN EN PROCESO ED REABASTO #########################################################################
########################################################################################################

skus_agrupadosEN= Skus_en_proceso_reabasto.groupby(['ZONE', 'SKU'])['U_PEDIDAS'].sum().reset_index()

skus_por_zonaEN= {}
for zona in skus_agrupadosEN['ZONE'].unique():
    skus_por_zonaRE[zona] = skus_agrupadosEN[skus_agrupadosEN['ZONE'] == zona][['SKU', 'U_PEDIDAS']].values.tolist()

total_skusEN= len(skus_agrupadosEN)
total_unidadesEN= skus_agrupadosEN['U_PEDIDAS'].sum()

mensaje3 = f"*Pedidos SD* - Necesitan Reabasto\n"
mensaje3 += f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
mensaje3 += f"*Resumen General*\n"
mensaje3 += f"   • Total de SKUs únicos: {total_skusEN}\n"
mensaje3 += f"   • Total de unidades en proceso de reabasto: {int(total_unidadesEN):,}\n"
mensaje3 += f"   • Zonas afectadas: {len(skus_por_zonaEN)}\n\n"

#resumen por zona 
mensaje3 += f"* resumen por zona* \n"
mensaje3 += f"{'-' *50} \n"
for zona in sorted(skus_por_zonaEN.keys()):
    skus_zona_re= skus_por_zonaRE[zona]
    total_zona_re= sum([cantidad for _, cantidad in skus_zona_re])
    mensaje3 += f" Zona {zona:6s} - {len(skus_zona_re):3s} SKU | {int(total_zona):,}\n"
mensaje3 += f"{'-' *50} \n"

#mensaje detalle por zona

mensaje3+= f"*resumen detalle por zona"

if skus_por_zonaRE:
    for zona in sorted(skus_por_zonaRE.keys()):
        skus_zona_re= skus_por_zonaRE[zona]
        total_zona_re = sum([cantidad for _, cantidad in skus_zona_re])
        mensaje3 += f"{'═'*50}\n"
        mensaje3 += f" ZONA: {zona}\n"
        mensaje3 += f" SKUs: {len(skus_zona)} | Total unidades: {int(total_zona):,}\n"
        mensaje3 += f"{'═'*50}\n\n"
        #listar skus por cantidades 

        for i, (sku, cantidad) in enumerate(skus_zona, 1):
            mensaje3 += f"{ i: 2d} . {sku} - {int(cantidad):6,} unidades \n"
        mensaje3+= "\n"

    mensaje3 += f"{'━'*50}\n"
    mensaje3 += "*Acción requerida:* necesita que se reabastescan lo mas rapido posible\n"
else:
    mensaje3 += "No hay SKUs que esten en proceso de reabasto en este momento\n"

#######################################################################################################
mensaje4= f"*Pedidos SD* - Sin stock\n"
mensaje4 += f"━━━━━━━━━━━━━━━━━━━━━━\n\n"
mensaje4 += f" *Total de SKUs sin stock:* {len(Skus_sin_stock)}\n"
if Skus_sin_stock:
    mensaje4 += f" *SKUs SIN STOCK* ({len(Skus_sin_stock)}):\n"
    mensaje4 += "\n".join([f"  • {sku}" for sku in Skus_sin_stock])
    mensaje4 += "\n\n"
    mensaje4 += "Estos SKUS no tienen stock\n"

print(f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
print(f"RESUMEN DE PEDIDOS SD")
print(f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
print(f"✓ Total de DOs: {len(todos_dos)}")
print(f"✓ DOs con stock: {len(dos_con_stock)}")
print(f"✓ DOs sin stock: {len(dos_sin_stock)}")
print(f"✓ DOs que necesitan reabasto: {len(dos_nececitian_reabasto)}")
print(f"✓ DOs en proceso de reabasto: {len(dos_Proceso_reabasto)}")
print(f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n")

if dos_sin_stock:
    print(" DOs SIN STOCK (requieren atención):")
    for do in dos_sin_stock:
        print(f"   • {do}")
    print()


with open('Message/mensaje_dos_SD.txt', 'w', encoding='utf-8') as f:
    f.write(mensaje)
print(f"✓ Mensaje guardado en: mensaje_dos_SD.txt")


with open('Message/mensaje_Skus_SinStock_SD.txt', 'w', encoding='utf-8') as f:
    f.write(mensaje4)
print(f"✓ Mensaje guardado en: mensaje_Skus_SinStock_SD.txt")

with open('Message/mensaje_Skus_En_Proceso_Reabasto_SD.txt', 'w', encoding='utf-8') as f:
    f.write(mensaje3)
print(f"✓ Mensaje guardado en: mensaje_Skus_En_Proceso_Reabasto_SD.txt")

with open('Message/mensaje_Skus_Necesitan_Reabasto_SD.txt', 'w', encoding='utf-8') as f:
    f.write(mensaje2)
print(f"✓ Mensaje guardado en: mensaje_Skus_Necesitan_Reabasto_SD.txt")