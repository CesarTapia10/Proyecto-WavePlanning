import pandas as pd



df_180 = pd.read_csv('Data/pedidos_180.csv', encoding='utf-8-sig')


dos_180 = df_180['DO'].unique().tolist()  


mensaje = f" *Pedidos 180* ({len(dos_180)} DOs)\n\n"
mensaje += "\n".join([f"• {do}" for do in dos_180])




print(f"✓ Total de DOs encontradas: {len(dos_180)}")


with open('Message/mensaje_dos_180.txt', 'w', encoding='utf-8') as f:
    f.write(mensaje)
print(f"\n Mensaje guardado en: mensaje_dos_180.txt")