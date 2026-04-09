# gui.py
# Interfaz gráfica para AlertCity-GA

import tkinter as tk
from tkinter import ttk, messagebox
import threading
import matplotlib
matplotlib.use('TkAgg')
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.patches import Circle

from config import (
    LARGO_CIUDAD, ANCHO_CIUDAD, COSTO_BASE_TORRE, COSTO_POR_DB,
    POTENCIA_MIN, ELITISMO
)
from ciudad import Ciudad
from acustica_fast import ModeloAcusticoFast
from individuo import Individuo
from ag import AlgoritmoGenetico
from visualizacion import Visualizador


class AlertCityGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("AlertCity-GA - Optimización de Redes de Alerta Sísmica")
        self.root.geometry("1400x900")
        self.root.configure(bg='#1e1e2e')
        
        # Variables de control
        self.ejecutando = False
        self.pausa = False
        self.ag = None
        self.poblacion = []
        self.mejor_individuo = None
        self.historial_mejor = []
        self.historial_promedio = []
        self.generacion_actual = 0
        self.max_generaciones = 200
        self._thread_ag = None
        self._thread_done = False
        self._error_msg = None
        self.visualizador = None
        self._mapa_colorbar = None
        
        # Inicializar componentes
        self.ciudad = Ciudad()
        self.modelo = ModeloAcusticoFast()
        self.visualizador = Visualizador(self.modelo, self.ciudad)
        
        self._crear_interfaz()
        self._cargar_valores_por_defecto()
        self._actualizar_info_ciudad()
    
    def _crear_interfaz(self):
        """Crea la interfaz gráfica"""
        
        # Frame principal
        main_frame = tk.Frame(self.root, bg='#1e1e2e')
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # ===== PANEL IZQUIERDO (Parámetros) =====
        left_frame = tk.Frame(main_frame, bg='#2d2d3d', relief=tk.GROOVE, bd=2)
        left_frame.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))
        
        tk.Label(left_frame, text="⚙️ PARÁMETROS", font=('Arial', 14, 'bold'),
                bg='#2d2d3d', fg='white').pack(pady=10)
        
        # Entradas
        entries = [
            ("Presupuesto (MXN):", "presupuesto", "10000000"),
            ("Mínimo torres:", "min_torres", "5"),
            ("Población:", "poblacion", "100"),
            ("Generaciones:", "generaciones", "200"),
            ("Prob. Cruce:", "cruce", "0.8"),
            ("Prob. Mutación:", "mutacion", "0.05"),
        ]
        
        self.entries = {}
        for label, key, default in entries:
            frame = tk.Frame(left_frame, bg='#2d2d3d')
            frame.pack(fill=tk.X, padx=15, pady=5)
            tk.Label(frame, text=label, bg='#2d2d3d', fg='white', anchor='w').pack(fill=tk.X)
            entry = tk.Entry(frame, bg='#3d3d4d', fg='white', insertbackground='white')
            entry.insert(0, default)
            entry.pack(fill=tk.X)
            self.entries[key] = entry
        
        # Botones
        btn_frame = tk.Frame(left_frame, bg='#2d2d3d')
        btn_frame.pack(pady=15)
        
        self.btn_iniciar = tk.Button(btn_frame, text="▶ INICIAR", command=self.iniciar,
                                     bg='#4caf50', fg='white', font=('Arial', 12, 'bold'),
                                     width=20, height=2)
        self.btn_iniciar.pack(pady=5)
        
        self.btn_detener = tk.Button(btn_frame, text="⏹ DETENER", command=self.detener,
                                     bg='#f44336', fg='white', font=('Arial', 12, 'bold'),
                                     width=20, height=2, state=tk.DISABLED)
        self.btn_detener.pack(pady=5)
        
        # Resultados
        tk.Label(left_frame, text="📊 RESULTADOS", font=('Arial', 14, 'bold'),
                bg='#2d2d3d', fg='white').pack(pady=10)
        
        self.txt_resultados = tk.Text(left_frame, height=12, width=35,
                                      bg='#3d3d4d', fg='white', font=('Consolas', 10))
        self.txt_resultados.pack(padx=10, pady=5, fill=tk.X)
        
        # Botón guardar
        self.btn_guardar = tk.Button(left_frame, text="💾 GUARDAR", command=self.guardar,
                                     bg='#4a4a5a', fg='white', width=20, state=tk.DISABLED)
        self.btn_guardar.pack(pady=10)
        
        # ===== PANEL PRINCIPAL (Pestañas de gráficas) =====
        content_frame = tk.Frame(main_frame, bg='#1e1e2e')
        content_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5)

        self.notebook = ttk.Notebook(content_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        tab_cobertura = tk.Frame(self.notebook, bg='#1e1e2e')
        tab_evolucion = tk.Frame(self.notebook, bg='#1e1e2e')
        tab_interferencia = tk.Frame(self.notebook, bg='#1e1e2e')

        self.notebook.add(tab_cobertura, text='Cobertura')
        self.notebook.add(tab_evolucion, text='Evolución')
        self.notebook.add(tab_interferencia, text='Interferencia')

        self.fig_fitness = Figure(figsize=(9, 6), dpi=100, facecolor='#1e1e2e')
        self.ax_fitness = self.fig_fitness.add_subplot(111)
        self.canvas_fitness = FigureCanvasTkAgg(self.fig_fitness, master=tab_evolucion)
        self.canvas_fitness.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        self.fig_mapa = Figure(figsize=(9, 6), dpi=100, facecolor='#1e1e2e')
        self.ax_mapa = self.fig_mapa.add_subplot(111)
        self.canvas_mapa = FigureCanvasTkAgg(self.fig_mapa, master=tab_cobertura)
        self.canvas_mapa.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        self.fig_interferencia = Figure(figsize=(9, 6), dpi=100, facecolor='#1e1e2e')
        self.ax_interferencia = self.fig_interferencia.add_subplot(111)
        self.canvas_interferencia = FigureCanvasTkAgg(self.fig_interferencia, master=tab_interferencia)
        self.canvas_interferencia.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        self._inicializar_graficas_vacias()

        # Barra de progreso
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(content_frame, variable=self.progress_var, maximum=100)
        self.progress_bar.pack(fill=tk.X, pady=5)
        
        self.lbl_progreso = tk.Label(content_frame, text="Progreso: 0%",
                                     bg='#1e1e2e', fg='white')
        self.lbl_progreso.pack()
        
        self.lbl_info = tk.Label(content_frame, text="", bg='#1e1e2e', fg='#aaaaaa')
        self.lbl_info.pack(pady=5)
    
    def _cargar_valores_por_defecto(self):
        """Carga valores por defecto"""
        # Ya se cargaron al crear los entries
    
    def _actualizar_info_ciudad(self):
        """Actualiza info de la ciudad"""
        info = f"🏙 Tuxtla Gtz | {LARGO_CIUDAD/1000:.0f}km × {ANCHO_CIUDAD/1000:.0f}km"
        self.lbl_info.config(text=info)

    def _inicializar_graficas_vacias(self):
        """Dibuja estado inicial de las pestañas."""
        if self._mapa_colorbar is not None:
            self._mapa_colorbar.remove()
            self._mapa_colorbar = None

        self.ax_fitness.clear()
        self.ax_fitness.set_facecolor('#2d2d3d')
        self.ax_fitness.set_title("Evolución del Algoritmo Genético", color='white')
        self.ax_fitness.set_xlabel("Generaciones", color='white')
        self.ax_fitness.set_ylabel("Fitness (Aptitud)", color='white')
        self.ax_fitness.tick_params(colors='white')
        self.canvas_fitness.draw()

        self.ax_mapa.clear()
        self.ax_mapa.set_facecolor('#2d2d3d')
        self.ax_mapa.set_title("Mapa de Cobertura Acústica (tiempo real)", color='white')
        self.ax_mapa.set_xlabel("X (metros)", color='white')
        self.ax_mapa.set_ylabel("Y (metros)", color='white')
        self.ax_mapa.tick_params(colors='white')
        self.canvas_mapa.draw()

        self.ax_interferencia.clear()
        self.ax_interferencia.set_facecolor('#2d2d3d')
        self.ax_interferencia.set_title("Diagrama de Interferencia (al finalizar)", color='white')
        self.ax_interferencia.set_xlabel("X (metros)", color='white')
        self.ax_interferencia.set_ylabel("Y (metros)", color='white')
        self.ax_interferencia.tick_params(colors='white')
        self.canvas_interferencia.draw()
    
    def _actualizar_interfaz(self):
        """Actualiza todas las visualizaciones"""
        # Actualizar progreso aunque todavía no exista un mejor individuo válido
        progreso = (self.generacion_actual / self.max_generaciones) * 100 if self.max_generaciones > 0 else 0
        self.progress_var.set(progreso)
        self.lbl_progreso.config(text=f"Progreso: {self.generacion_actual}/{self.max_generaciones} ({progreso:.1f}%)")

        if self.mejor_individuo is None:
            self.txt_resultados.delete(1.0, tk.END)
            self.txt_resultados.insert(tk.END, f"🔄 Gen: {self.generacion_actual}\n")
            self.txt_resultados.insert(tk.END, "Buscando primera solución válida...\n")
            self.visualizador.dibujar_evolucion_en_ax(
                self.ax_fitness,
                self.historial_mejor,
                self.historial_promedio,
                tema_oscuro=True
            )
            self.canvas_fitness.draw()
            return
        
        # Actualizar texto de resultados
        self.txt_resultados.delete(1.0, tk.END)
        self.txt_resultados.insert(tk.END, f"🔄 Gen: {self.generacion_actual}\n")
        self.txt_resultados.insert(tk.END, "─"*30 + "\n")
        self.txt_resultados.insert(tk.END, f"📡 Torres: {self.mejor_individuo.obtener_n_torres()}\n")
        self.txt_resultados.insert(tk.END, f"📊 Cobertura: {self.mejor_individuo.cobertura:.2f}%\n")
        self.txt_resultados.insert(tk.END, f"💰 Costo: ${self.mejor_individuo.costo:,.2f}\n")
        self.txt_resultados.insert(tk.END, f"🎯 Fitness: {self.mejor_individuo.fitness:.4f}\n")

        # Durante la ejecución se actualiza evolución.
        self.visualizador.dibujar_evolucion_en_ax(
            self.ax_fitness,
            self.historial_mejor,
            self.historial_promedio,
            tema_oscuro=True
        )
        self.canvas_fitness.draw()

        # Cobertura en tiempo real (comportamiento original)
        self._dibujar_cobertura_tiempo_real()

        # Interferencia completa se renderiza al finalizar con visualizacion.py

    def _dibujar_cobertura_tiempo_real(self):
        """Dibuja el mapa de cobertura en tiempo real con el modelo acústico rápido."""
        if self.mejor_individuo is None:
            return

        if self._mapa_colorbar is not None:
            self._mapa_colorbar.remove()
            self._mapa_colorbar = None

        self.ax_mapa.clear()
        self.ax_mapa.set_facecolor('#2d2d3d')

        _, _, sonido_db = self.modelo.calcular_cobertura_y_solapamiento(
            self.mejor_individuo.torres, self.ciudad
        )

        if sonido_db is not None:
            im = self.ax_mapa.imshow(
                sonido_db.T,
                origin='lower',
                extent=[0, LARGO_CIUDAD, 0, ANCHO_CIUDAD],
                cmap='RdYlGn',
                alpha=0.8,
                vmin=50,
                vmax=90
            )
            self._mapa_colorbar = self.fig_mapa.colorbar(im, ax=self.ax_mapa, label='dB')

        for torre in self.mejor_individuo.torres:
            self.ax_mapa.plot(torre['x'], torre['y'], 'b^', markersize=8, markeredgecolor='white')
            radio = max(50, 10 ** ((torre['potencia'] - 70) / 20))
            circulo = Circle((torre['x'], torre['y']), radio, fill=False, edgecolor='cyan', alpha=0.5)
            self.ax_mapa.add_patch(circulo)

        self.ax_mapa.set_title(f"Cobertura en tiempo real - Gen {self.generacion_actual}", color='white')
        self.ax_mapa.set_xlabel("X (m)", color='white')
        self.ax_mapa.set_ylabel("Y (m)", color='white')
        self.ax_mapa.tick_params(colors='white')
        self.canvas_mapa.draw()

    def _leer_parametros(self):
        """Lee y valida parámetros desde la UI (hilo principal)"""
        presupuesto = float(self.entries['presupuesto'].get())
        min_torres = int(self.entries['min_torres'].get())
        poblacion_size = int(self.entries['poblacion'].get())
        generaciones = int(self.entries['generaciones'].get())
        prob_cruce = float(self.entries['cruce'].get())
        prob_mutacion = float(self.entries['mutacion'].get())

        if presupuesto <= 0:
            raise ValueError("Presupuesto inválido")
        if min_torres <= 0:
            raise ValueError("Mínimo de torres inválido")
        if poblacion_size <= 0:
            raise ValueError("Tamaño de población inválido")
        if generaciones <= 0:
            raise ValueError("Número de generaciones inválido")

        return {
            'presupuesto': presupuesto,
            'min_torres': min_torres,
            'poblacion_size': poblacion_size,
            'generaciones': generaciones,
            'prob_cruce': prob_cruce,
            'prob_mutacion': prob_mutacion,
        }

    def _monitor_ejecucion(self):
        """Monitorea el hilo de AG desde el hilo principal"""
        if self._thread_done:
            if self.mejor_individuo:
                self._mostrar_final()
            if self._error_msg:
                messagebox.showerror("Error", self._error_msg)
            self._finalizar()
            return

        self._actualizar_interfaz()
        self.root.after(120, self._monitor_ejecucion)
    
    def _ejecutar_ag(self, params):
        """Ejecuta el AG en un hilo separado"""
        try:
            presupuesto = params['presupuesto']
            min_torres = params['min_torres']
            poblacion_size = params['poblacion_size']
            prob_cruce = params['prob_cruce']
            prob_mutacion = params['prob_mutacion']
            
            # Calcular max_torres
            costo_min = COSTO_BASE_TORRE + POTENCIA_MIN * COSTO_POR_DB
            max_torres = int(presupuesto / costo_min)
            min_torres = min(min_torres, max_torres)
            
            # Actualizar config global temporalmente
            import config
            config.POBLACION_TAMANO = poblacion_size
            config.GENERACIONES = self.max_generaciones
            config.PROB_CRUCE = prob_cruce
            config.PROB_MUTACION = prob_mutacion
            
            # Crear AG
            self.ag = AlgoritmoGenetico(self.modelo, self.ciudad, presupuesto, min_torres, max_torres)
            
            # Crear población inicial
            self.poblacion = []
            for _ in range(poblacion_size):
                ind = Individuo.crear_aleatorio(min_torres, max_torres)
                self.ag.evaluar_fitness(ind)
                self.poblacion.append(ind)
            
            # Limpiar historiales
            self.historial_mejor = []
            self.historial_promedio = []
            
            # Bucle de generaciones
            for gen in range(self.max_generaciones):
                if not self.ejecutando:
                    break
                
                # Evaluar fitness de toda la población
                for ind in self.poblacion:
                    if ind.fitness is None:
                        self.ag.evaluar_fitness(ind)
                
                # Obtener estadísticas
                fitnesses = [ind.fitness for ind in self.poblacion if ind.fitness is not None]
                if fitnesses:
                    mejor_fit = max(fitnesses)
                    prom_fit = sum(fitnesses) / len(fitnesses)
                    self.historial_mejor.append(mejor_fit)
                    self.historial_promedio.append(prom_fit)
                    print(
                        f"[Gen {gen + 1}/{self.max_generaciones}] "
                        f"Mejor={mejor_fit:.4f} Promedio={prom_fit:.4f}",
                        flush=True
                    )
                    
                    # Actualizar mejor individuo
                    mejor_actual = max(self.poblacion, key=lambda x: x.fitness or 0)
                    if self.mejor_individuo is None or mejor_actual.fitness > self.mejor_individuo.fitness:
                        self.mejor_individuo = mejor_actual
                
                self.generacion_actual = gen + 1
                
                # Aplicar operadores genéticos para siguiente generación
                if gen < self.max_generaciones - 1:
                    nueva_poblacion = []
                    
                    # Elitismo
                    n_elite = max(1, int(len(self.poblacion) * ELITISMO))
                    elites = sorted(self.poblacion, key=lambda x: x.fitness or 0, reverse=True)[:n_elite]
                    nueva_poblacion.extend([Individuo.copiar(e) for e in elites])
                    
                    # Generar resto
                    while len(nueva_poblacion) < len(self.poblacion):
                        # Selección por torneo
                        p1 = self.ag.seleccion_torneo(self.poblacion)
                        p2 = self.ag.seleccion_torneo(self.poblacion)
                        
                        # Cruce
                        h1, h2 = self.ag.cruce(p1, p2)
                        
                        # Mutación
                        h1 = self.ag.mutacion(h1)
                        h2 = self.ag.mutacion(h2)
                        
                        # Evaluar
                        self.ag.evaluar_fitness(h1)
                        self.ag.evaluar_fitness(h2)
                        
                        nueva_poblacion.append(h1)
                        if len(nueva_poblacion) < len(self.poblacion):
                            nueva_poblacion.append(h2)
                    
                    self.poblacion = nueva_poblacion
            
        except Exception as e:
            self._error_msg = str(e)
        finally:
            self._thread_done = True
    
    def _mostrar_final(self):
        """Muestra resultado final"""
        self.txt_resultados.insert(tk.END, "\n" + "="*30 + "\n")
        self.txt_resultados.insert(tk.END, "✅ FINALIZADO\n")
        self.txt_resultados.insert(tk.END, f"🏆 Fitness: {self.mejor_individuo.fitness:.4f}\n")
        self.txt_resultados.insert(tk.END, f"📡 Torres: {self.mejor_individuo.obtener_n_torres()}\n")
        self._renderizar_graficas_finales()

    def _renderizar_graficas_finales(self):
        """Dibuja en pestañas las gráficas finales definidas en visualizacion.py."""
        # Evolución
        self.fig_fitness.clear()
        self.ax_fitness = self.fig_fitness.add_subplot(111)
        self.visualizador.dibujar_evolucion_en_ax(
            self.ax_fitness,
            self.historial_mejor,
            self.historial_promedio,
            tema_oscuro=True
        )
        self.canvas_fitness.draw()

        # Cobertura
        self.fig_mapa.clear()
        self._mapa_colorbar = None
        self.ax_mapa = self.fig_mapa.add_subplot(111)
        self.visualizador.dibujar_mapa_cobertura_en_ax(
            self.ax_mapa,
            self.mejor_individuo.torres,
            tema_oscuro=True
        )
        self.canvas_mapa.draw()

        # Interferencia
        self.fig_interferencia.clear()
        self.ax_interferencia = self.fig_interferencia.add_subplot(111)
        self.visualizador.dibujar_interferencia_en_ax(
            self.ax_interferencia,
            self.mejor_individuo.torres,
            tema_oscuro=True
        )
        self.canvas_interferencia.draw()
    
    def _finalizar(self):
        """Finaliza ejecución"""
        self.ejecutando = False
        self.btn_iniciar.config(state=tk.NORMAL)
        self.btn_detener.config(state=tk.DISABLED)
        self.btn_guardar.config(state=tk.NORMAL)
    
    def iniciar(self):
        """Inicia la ejecución"""
        try:
            params = self._leer_parametros()
        except Exception as e:
            messagebox.showerror("Parámetros inválidos", str(e))
            return

        self.ejecutando = True
        self.mejor_individuo = None
        self.historial_mejor = []
        self.historial_promedio = []
        self.generacion_actual = 0
        self.max_generaciones = params['generaciones']
        self._error_msg = None
        self._thread_done = False
        
        self.btn_iniciar.config(state=tk.DISABLED)
        self.btn_detener.config(state=tk.NORMAL)
        self.btn_guardar.config(state=tk.DISABLED)

        self.txt_resultados.delete(1.0, tk.END)
        self.txt_resultados.insert(tk.END, "▶ Iniciando optimización...\n")
        self.txt_resultados.insert(tk.END, "Preparando población inicial...\n")
        self.progress_var.set(0)
        self.lbl_progreso.config(text=f"Progreso: 0/{self.max_generaciones} (0.0%)")
        self._inicializar_graficas_vacias()
        self.notebook.select(0)
        
        self._thread_ag = threading.Thread(target=self._ejecutar_ag, args=(params,), daemon=True)
        self._thread_ag.start()
        self.root.after(120, self._monitor_ejecucion)
    
    def detener(self):
        """Detiene la ejecución"""
        self.ejecutando = False
        self.txt_resultados.insert(tk.END, "\n⏹ Detenido por usuario\n")
    
    def guardar(self):
        """Guarda resultados"""
        if not self.mejor_individuo:
            messagebox.showwarning("Sin datos", "No hay resultados para guardar")
            return
        
        from datetime import datetime
        filename = f"alertcity_resultados_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        
        with open(filename, 'w') as f:
            f.write("ALERTCITY-GA - RESULTADOS\n")
            f.write("="*50 + "\n\n")
            f.write(f"Torres: {self.mejor_individuo.obtener_n_torres()}\n")
            f.write(f"Cobertura: {self.mejor_individuo.cobertura:.2f}%\n")
            f.write(f"Costo: ${self.mejor_individuo.costo:,.2f}\n")
            f.write(f"Fitness: {self.mejor_individuo.fitness:.4f}\n\n")
            f.write("Detalle de torres:\n")
            for i, t in enumerate(self.mejor_individuo.torres, 1):
                f.write(f"  {i}: ({t['x']:.1f}, {t['y']:.1f}) - {t['potencia']:.1f} dB\n")
        
        messagebox.showinfo("Guardado", f"Archivo guardado:\n{filename}")


def main():
    root = tk.Tk()
    app = AlertCityGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()