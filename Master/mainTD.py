# wave_automation_gui.py
import tkinter as tk
from tkinter import ttk, scrolledtext
import subprocess
import sys
import threading
import time
from datetime import datetime
import os

class WaveAutomationGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Wave Planning - Automatización Continua")
        self.root.geometry("900x700")
        self.root.configure(bg='#f0f0f0')
        
        self.ejecutando = False
        self.intervalo_minutos = 5
        self.contador = 0
        self.proceso_actual = None
        
        self.crear_interfaz()
    
    def crear_interfaz(self):
        # Frame superior - Controles
        control_frame = ttk.LabelFrame(self.root, text="⚙️ Control", padding="15")
        control_frame.pack(fill=tk.X, padx=10, pady=10)
        
        # Fila 1: Botón principal
        btn_frame = ttk.Frame(control_frame)
        btn_frame.pack(fill=tk.X, pady=5)
        
        self.btn_toggle = tk.Button(
            btn_frame,
            text="▶️ INICIAR AUTOMATIZACIÓN",
            command=self.toggle_automatizacion,
            font=("Arial", 12, "bold"),
            bg="#28a745",
            fg="white",
            width=30,
            height=2,
            relief=tk.RAISED,
            cursor="hand2"
        )
        self.btn_toggle.pack(side=tk.LEFT, padx=5)
        
        # Botón ejecutar una vez
        self.btn_ejecutar = tk.Button(
            btn_frame,
            text="⚡ Ejecutar Ahora",
            command=self.ejecutar_una_vez,
            font=("Arial", 10),
            bg="#007bff",
            fg="white",
            width=15,
            relief=tk.RAISED,
            cursor="hand2"
        )
        self.btn_ejecutar.pack(side=tk.LEFT, padx=5)
        
        # Fila 2: Configuración de intervalo
        config_frame = ttk.Frame(control_frame)
        config_frame.pack(fill=tk.X, pady=10)
        
        ttk.Label(config_frame, text="Intervalo de ejecución:", font=("Arial", 10)).pack(side=tk.LEFT, padx=5)
        
        self.intervalo_var = tk.StringVar(value="5")
        intervalo_combo = ttk.Combobox(
            config_frame,
            textvariable=self.intervalo_var,
            values=["1", "2", "5", "10", "15", "30", "60"],
            width=8,
            state="readonly",
            font=("Arial", 10)
        )
        intervalo_combo.pack(side=tk.LEFT, padx=5)
        
        ttk.Label(config_frame, text="minutos", font=("Arial", 10)).pack(side=tk.LEFT)
        
        # Frame estado
        estado_frame = ttk.LabelFrame(self.root, text="📊 Estado Actual", padding="15")
        estado_frame.pack(fill=tk.X, padx=10, pady=5)
        
        self.lbl_estado = ttk.Label(
            estado_frame,
            text="⏸️ DETENIDO",
            font=("Arial", 14, "bold"),
            foreground="red"
        )
        self.lbl_estado.pack(pady=5)
        
        self.lbl_info = ttk.Label(
            estado_frame,
            text="Esperando inicio...",
            font=("Arial", 10)
        )
        self.lbl_info.pack()
        
        # Estadísticas
        stats_frame = ttk.Frame(estado_frame)
        stats_frame.pack(fill=tk.X, pady=10)
        
        self.lbl_ejecuciones = ttk.Label(
            stats_frame,
            text="Ejecuciones: 0",
            font=("Arial", 10)
        )
        self.lbl_ejecuciones.pack(side=tk.LEFT, padx=20)
        
        self.lbl_ultima = ttk.Label(
            stats_frame,
            text="Última ejecución: --",
            font=("Arial", 10)
        )
        self.lbl_ultima.pack(side=tk.LEFT, padx=20)
        
        # Barra de progreso
        self.progress = ttk.Progressbar(
            estado_frame,
            mode='indeterminate',
            length=300
        )
        self.progress.pack(pady=10)
        
        # Frame log
        log_frame = ttk.LabelFrame(self.root, text="📋 Log de Ejecuciones", padding="10")
        log_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        self.log_text = scrolledtext.ScrolledText(
            log_frame,
            wrap=tk.WORD,
            width=100,
            height=20,
            font=("Consolas", 9),
            bg="#1e1e1e",
            fg="#d4d4d4"
        )
        self.log_text.pack(fill=tk.BOTH, expand=True)
        
        # Botones de log
        log_btn_frame = ttk.Frame(log_frame)
        log_btn_frame.pack(fill=tk.X, pady=5)
        
        ttk.Button(
            log_btn_frame,
            text="🗑️ Limpiar Log",
            command=self.limpiar_log
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            log_btn_frame,
            text="💾 Guardar Log",
            command=self.guardar_log
        ).pack(side=tk.LEFT, padx=5)
    
    def agregar_log(self, mensaje, color=None):
        """Agrega mensaje al log con timestamp y color"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        linea = f"[{timestamp}] {mensaje}\n"
        
        self.log_text.insert(tk.END, linea)
        
        # Aplicar color si se especifica
        if color:
            start_idx = f"{self.log_text.index(tk.END)}-2l"
            end_idx = f"{self.log_text.index(tk.END)}-1l"
            tag_name = f"color_{color}"
            
            if tag_name not in self.log_text.tag_names():
                self.log_text.tag_config(tag_name, foreground=color)
            
            self.log_text.tag_add(tag_name, start_idx, end_idx)
        
        self.log_text.see(tk.END)
    
    def limpiar_log(self):
        """Limpia el contenido del log"""
        self.log_text.delete(1.0, tk.END)
        self.agregar_log("Log limpiado", "#808080")
    
    def guardar_log(self):
        """Guarda el log en un archivo"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"logs/wave_automation_{timestamp}.log"
        
        os.makedirs("logs", exist_ok=True)
        
        with open(filename, 'w', encoding='utf-8') as f:
            f.write(self.log_text.get(1.0, tk.END))
        
        self.agregar_log(f"✅ Log guardado: {filename}", "#00ff00")
    
    def toggle_automatizacion(self):
        """Alterna entre iniciar y detener"""
        if self.ejecutando:
            self.detener_automatizacion()
        else:
            self.iniciar_automatizacion()
    
    def iniciar_automatizacion(self):
        """Inicia el loop de automatización"""
        self.ejecutando = True
        self.intervalo_minutos = int(self.intervalo_var.get())
        
        # Actualizar UI
        self.btn_toggle.config(
            text="⏹️ DETENER AUTOMATIZACIÓN",
            bg="#dc3545"
        )
        self.lbl_estado.config(text="▶️ EJECUTANDO", foreground="green")
        self.btn_ejecutar.config(state="disabled")
        
        self.agregar_log("="*70, "#00ffff")
        self.agregar_log(f"🤖 Automatización iniciada (cada {self.intervalo_minutos} minutos)", "#00ff00")
        self.agregar_log("="*70, "#00ffff")
        
        # Iniciar thread
        thread = threading.Thread(target=self.loop_automatizacion, daemon=True)
        thread.start()
    
    def detener_automatizacion(self):
        """Detiene el loop de automatización"""
        self.ejecutando = False
        
        # Actualizar UI
        self.btn_toggle.config(
            text="▶️ INICIAR AUTOMATIZACIÓN",
            bg="#28a745"
        )
        self.lbl_estado.config(text="⏸️ DETENIDO", foreground="red")
        self.lbl_info.config(text="Esperando inicio...")
        self.btn_ejecutar.config(state="normal")
        self.progress.stop()
        
        self.agregar_log("🛑 Automatización detenida", "#ff0000")
        self.agregar_log(f"📊 Total de ejecuciones: {self.contador}", "#ffff00")
    
    def ejecutar_una_vez(self):
        """Ejecuta el pipeline una sola vez"""
        self.btn_ejecutar.config(state="disabled")
        thread = threading.Thread(target=lambda: self.ejecutar_pipeline(manual=True), daemon=True)
        thread.start()
    
    def ejecutar_pipeline(self, manual=False):
        """Ejecuta run_all.py"""
        try:
            if not manual:
                self.contador += 1
            
            self.progress.start()
            
            prefix = "⚡ MANUAL" if manual else f"🚀 AUTO #{self.contador}"
            self.agregar_log(f"\n{prefix} - Iniciando pipeline completo...", "#ffff00")
            
            # Actualizar UI
            self.lbl_info.config(text="⚙️ Ejecutando pipeline...")
            
            # Ejecutar run_all.py
            start_time = time.time()
            
            result = subprocess.run(
                [sys.executable, "main_wave_pipeline.py"],
                capture_output=True,
                text=True,
                timeout=1800  # Timeout de 30 minutos
            )
            
            elapsed_time = time.time() - start_time
            mins, secs = divmod(int(elapsed_time), 60)
            
            if result.returncode == 0:
                self.agregar_log(f"✅ Pipeline completado exitosamente ({mins}m {secs}s)", "#00ff00")
                self.lbl_ultima.config(text=f"Última ejecución: {datetime.now().strftime('%H:%M:%S')} ✅")
            else:
                self.agregar_log(f"❌ Error en pipeline (código: {result.returncode})", "#ff0000")
                if result.stderr:
                    self.agregar_log(f"   Error: {result.stderr[:300]}", "#ff6666")
                self.lbl_ultima.config(text=f"Última ejecución: {datetime.now().strftime('%H:%M:%S')} ❌")
            
            # Mostrar salida del proceso
            if result.stdout:
                self.agregar_log("📄 Salida del proceso:", "#808080")
                for line in result.stdout.split('\n')[:10]:  # Primeras 10 líneas
                    if line.strip():
                        self.agregar_log(f"   {line}", "#a0a0a0")
            
            self.lbl_ejecuciones.config(text=f"Ejecuciones: {self.contador}")
            
        except subprocess.TimeoutExpired:
            self.agregar_log("⏱️ TIMEOUT: El pipeline tardó más de 30 minutos", "#ff6600")
        except Exception as e:
            self.agregar_log(f"❌ Error inesperado: {str(e)}", "#ff0000")
        finally:
            self.progress.stop()
            if manual:
                self.btn_ejecutar.config(state="normal")
    
    def loop_automatizacion(self):
        """Loop principal de automatización"""
        while self.ejecutando:
            # Ejecutar pipeline
            self.ejecutar_pipeline()
            
            if not self.ejecutando:
                break
            
            # Cuenta regresiva
            self.agregar_log(f"⏳ Esperando {self.intervalo_minutos} minutos para próxima ejecución...", "#00ffff")
            
            tiempo_restante = self.intervalo_minutos * 60
            
            while tiempo_restante > 0 and self.ejecutando:
                mins, secs = divmod(tiempo_restante, 60)
                self.lbl_info.config(
                    text=f"⏳ Próxima ejecución en: {mins:02d}:{secs:02d}"
                )
                time.sleep(1)
                tiempo_restante -= 1


def main():
    # Crear carpeta de logs
    os.makedirs("logs", exist_ok=True)
    
    # Crear y ejecutar GUI
    root = tk.Tk()
    app = WaveAutomationGUI(root)
    
    # Centrar ventana
    root.update_idletasks()
    width = root.winfo_width()
    height = root.winfo_height()
    x = (root.winfo_screenwidth() // 2) - (width // 2)
    y = (root.winfo_screenheight() // 2) - (height // 2)
    root.geometry(f'{width}x{height}+{x}+{y}')
    
    root.mainloop()


if __name__ == "__main__":
    main()