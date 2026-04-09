# gui.py
# Interfaz gráfica para AlertCity-GA
# VERSIÓN FINAL - Tabla de individuos + Exportación CSV + Estadísticas adicionales

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import threading
import matplotlib
matplotlib.use('TkAgg')
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.patches import Circle
import numpy as np
import csv
from datetime import datetime

from config import (
    COSTO_BASE_TORRE, COSTO_POR_DB, POTENCIA_MIN, ELITISMO,
    POBLACION_TAMANO, GENERACIONES, PROB_CRUCE, PROB_MUTACION,
    UMBRAL_DB, ALPHA
)
from individuo import Individuo
from ag import AlgoritmoGenetico


class AlertCityGUI:
    """
    Interfaz gráfica para AlertCity-GA.
    Recibe ciudad, modelo y visualizador ya inicializados desde main.py.
    """
    
    def __init__(self, root, ciudad, modelo_acustico, visualizador):
        self.root = root
        self.root.title("AlertCity-GA - Optimización de Redes de Alerta Sísmica")
        self.root.geometry("1400x900")
        self.root.configure(bg='#1e1e2e')
        
        # Componentes inyectados desde main
        self.ciudad = ciudad
        self.modelo = modelo_acustico
        self.visualizador = visualizador
        
        # Variables de control
        self.ejecutando = False
        self.pausa = False
        self.ag = None
        self.poblacion = []
        self.mejor_individuo = None
        self.historial_mejor = []
        self.historial_promedio = []
        self.generacion_actual = 0
        self.max_generaciones = GENERACIONES
        self._thread_ag = None
        self._thread_done = False
        self._error_msg = None
        self._mapa_colorbar = None
        
        # Control de actualización
        self._ultima_actualizacion_ui = 0
        self.INTERVALO_ACTUALIZACION = 10
        
        # Dimensiones reales de la ciudad
        self.largo_ciudad = self.ciudad.largo
        self.ancho_ciudad = self.ciudad.ancho
        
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
        
        entries = [
            ("Presupuesto (MXN):", "presupuesto", "60000000"),
            ("Mínimo torres:", "min_torres", "5"),
            ("Población:", "poblacion", str(POBLACION_TAMANO)),
            ("Generaciones:", "generaciones", str(GENERACIONES)),
            ("Prob. Cruce:", "cruce", str(PROB_CRUCE)),
            ("Prob. Mutación:", "mutacion", str(PROB_MUTACION)),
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
        
        self.txt_resultados = tk.Text(left_frame, height=14, width=35,
                                      bg='#3d3d4d', fg='white', font=('Consolas', 10))
        self.txt_resultados.pack(padx=10, pady=5, fill=tk.X)
        
        # Botones de exportación
        export_frame = tk.Frame(left_frame, bg='#2d2d3d')
        export_frame.pack(pady=5)
        
        self.btn_guardar_txt = tk.Button(export_frame, text="💾 Guardar TXT", command=self.guardar_txt,
                                         bg='#4a4a5a', fg='white', width=15, state=tk.DISABLED)
        self.btn_guardar_txt.pack(side=tk.LEFT, padx=2)
        
        self.btn_exportar_csv = tk.Button(export_frame, text="📊 Exportar CSV", command=self.exportar_csv,
                                          bg='#2196F3', fg='white', width=15, state=tk.DISABLED)
        self.btn_exportar_csv.pack(side=tk.LEFT, padx=2)
        
        # ===== PANEL PRINCIPAL (Pestañas) =====
        content_frame = tk.Frame(main_frame, bg='#1e1e2e')
        content_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5)

        self.notebook = ttk.Notebook(content_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        tab_cobertura = tk.Frame(self.notebook, bg='#1e1e2e')
        tab_evolucion = tk.Frame(self.notebook, bg='#1e1e2e')
        tab_interferencia = tk.Frame(self.notebook, bg='#1e1e2e')
        tab_cobertura_sin_torres = tk.Frame(self.notebook, bg='#1e1e2e')
        tab_torres_en_mapa = tk.Frame(self.notebook, bg='#1e1e2e')
        tab_tabla_individuos = tk.Frame(self.notebook, bg='#1e1e2e')

        self.notebook.add(tab_cobertura, text='Cobertura')
        self.notebook.add(tab_evolucion, text='Evolución')
        self.notebook.add(tab_interferencia, text='Interferencia')
        self.notebook.add(tab_cobertura_sin_torres, text='Cobertura (sin torres)')
        self.notebook.add(tab_torres_en_mapa, text='Torres en Mapa')
        self.notebook.add(tab_tabla_individuos, text='Top 3 Individuos')

        # Figuras existentes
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

        # Nuevas figuras
        self.fig_cobertura_sin_torres = Figure(figsize=(9, 6), dpi=100, facecolor='#1e1e2e')
        self.ax_cobertura_sin_torres = self.fig_cobertura_sin_torres.add_subplot(111)
        self.canvas_cobertura_sin_torres = FigureCanvasTkAgg(self.fig_cobertura_sin_torres, master=tab_cobertura_sin_torres)
        self.canvas_cobertura_sin_torres.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        self.fig_torres_mapa = Figure(figsize=(9, 6), dpi=100, facecolor='#1e1e2e')
        self.ax_torres_mapa = self.fig_torres_mapa.add_subplot(111)
        self.canvas_torres_mapa = FigureCanvasTkAgg(self.fig_torres_mapa, master=tab_torres_en_mapa)
        self.canvas_torres_mapa.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        # Tabla de individuos (Treeview)
        tabla_frame = tk.Frame(tab_tabla_individuos, bg='#1e1e2e')
        tabla_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Scrollbars
        scroll_y = tk.Scrollbar(tabla_frame, orient=tk.VERTICAL)
        scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        scroll_x = tk.Scrollbar(tabla_frame, orient=tk.HORIZONTAL)
        scroll_x.pack(side=tk.BOTTOM, fill=tk.X)
        
        # Treeview para la tabla
        columnas = ('#', 'Torres', 'Cobertura', 'Cob. Simple', 'Solapamiento', 'Costo', 'Fitness')
        self.tree_individuos = ttk.Treeview(tabla_frame, columns=columnas, show='headings',
                                             yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set,
                                             height=8)
        
        # Configurar columnas
        self.tree_individuos.heading('#', text='#')
        self.tree_individuos.heading('Torres', text='Torres')
        self.tree_individuos.heading('Cobertura', text='Cobertura')
        self.tree_individuos.heading('Cob. Simple', text='Cob. Simple')
        self.tree_individuos.heading('Solapamiento', text='Solap. (m²)')
        self.tree_individuos.heading('Costo', text='Costo (MXN)')
        self.tree_individuos.heading('Fitness', text='Fitness')
        
        self.tree_individuos.column('#', width=40, anchor='center')
        self.tree_individuos.column('Torres', width=60, anchor='center')
        self.tree_individuos.column('Cobertura', width=80, anchor='center')
        self.tree_individuos.column('Cob. Simple', width=80, anchor='center')
        self.tree_individuos.column('Solapamiento', width=100, anchor='center')
        self.tree_individuos.column('Costo', width=120, anchor='e')
        self.tree_individuos.column('Fitness', width=80, anchor='center')
        
        self.tree_individuos.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll_y.config(command=self.tree_individuos.yview)
        scroll_x.config(command=self.tree_individuos.xview)
        
        # Estilo para Treeview
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", 
                        background="#2d2d3d",
                        foreground="white",
                        fieldbackground="#2d2d3d",
                        rowheight=25)
        style.configure("Treeview.Heading",
                        background="#3d3d4d",
                        foreground="white",
                        font=('Arial', 10, 'bold'))
        style.map("Treeview", background=[('selected', '#4caf50')])
        
        # Frame para detalles de torres
        detalle_frame = tk.Frame(tab_tabla_individuos, bg='#1e1e2e')
        detalle_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        tk.Label(detalle_frame, text="Detalle de torres del individuo seleccionado:",
                bg='#1e1e2e', fg='white', font=('Arial', 11, 'bold')).pack(anchor='w')
        
        detalle_scroll = tk.Scrollbar(detalle_frame)
        detalle_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.txt_detalle_torres = tk.Text(detalle_frame, bg='#2d2d3d', fg='white',
                                           font=('Consolas', 9), height=10,
                                           yscrollcommand=detalle_scroll.set)
        self.txt_detalle_torres.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        detalle_scroll.config(command=self.txt_detalle_torres.yview)
        
        # Bind para selección
        self.tree_individuos.bind('<<TreeviewSelect>>', self._on_seleccionar_individuo)
        
        # Almacenar datos de los individuos para el detalle
        self._datos_individuos = []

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
        pass
    
    def _actualizar_info_ciudad(self):
        info = f"🏙 Tuxtla Gtz | {self.largo_ciudad/1000:.1f}km × {self.ancho_ciudad/1000:.1f}km"
        if hasattr(self.ciudad, 'matriz_atenuacion') and self.ciudad.matriz_atenuacion is not None:
            info += " | 🏢 Obs: ✓"
        else:
            info += " | 🏢 Obs: ✗"
        self.lbl_info.config(text=info)

    def _inicializar_graficas_vacias(self):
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
        self.ax_mapa.set_title("Mapa de Cobertura Acústica", color='white')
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
        
        self.ax_cobertura_sin_torres.clear()
        self.ax_cobertura_sin_torres.set_facecolor('#2d2d3d')
        self.ax_cobertura_sin_torres.set_title("Mapa de Cobertura Acústica (sin torres)", color='white')
        self.ax_cobertura_sin_torres.set_xlabel("X (metros)", color='white')
        self.ax_cobertura_sin_torres.set_ylabel("Y (metros)", color='white')
        self.ax_cobertura_sin_torres.tick_params(colors='white')
        self.canvas_cobertura_sin_torres.draw()
        
        self.ax_torres_mapa.clear()
        self.ax_torres_mapa.set_facecolor('#2d2d3d')
        self.ax_torres_mapa.set_title("Ubicación de Torres sobre Mapa Real", color='white')
        self.ax_torres_mapa.set_xlabel("X (metros)", color='white')
        self.ax_torres_mapa.set_ylabel("Y (metros)", color='white')
        self.ax_torres_mapa.tick_params(colors='white')
        self.canvas_torres_mapa.draw()
        
        # Limpiar tabla
        for item in self.tree_individuos.get_children():
            self.tree_individuos.delete(item)
        self.txt_detalle_torres.delete(1.0, tk.END)
        self.txt_detalle_torres.insert(tk.END, "La tabla se mostrará al finalizar la ejecución.\n")
    
    def _on_seleccionar_individuo(self, event):
        """Muestra el detalle de torres del individuo seleccionado"""
        seleccion = self.tree_individuos.selection()
        if not seleccion:
            return
        
        item = self.tree_individuos.item(seleccion[0])
        idx = int(item['values'][0]) - 1
        
        if idx < len(self._datos_individuos):
            ind = self._datos_individuos[idx]
            self.txt_detalle_torres.delete(1.0, tk.END)
            self.txt_detalle_torres.insert(tk.END, f"Detalle de torres - Individuo #{idx+1}\n")
            self.txt_detalle_torres.insert(tk.END, "="*50 + "\n\n")
            for i, t in enumerate(ind.torres, 1):
                x_real = self.visualizador.x_min + t['x']
                y_real = self.visualizador.y_min + t['y']
                self.txt_detalle_torres.insert(tk.END, 
                    f"Torre {i:3d}: (x={x_real:8.0f}, y={y_real:8.0f}) - {t['potencia']:6.1f} dB\n")
    
    def _debe_actualizar_ui(self, generacion):
        return (generacion == 1 or 
                generacion == self.max_generaciones or
                generacion % self.INTERVALO_ACTUALIZACION == 0)
    
    def _estimar_convergencia(self):
        """Estima en qué generación se alcanzó el 95% del fitness final"""
        if not self.historial_mejor:
            return "N/A"
        
        fitness_final = self.historial_mejor[-1]
        umbral = fitness_final * 0.95
        
        for i, fit in enumerate(self.historial_mejor):
            if fit >= umbral:
                return i + 1
        return len(self.historial_mejor)
    
    def _actualizar_interfaz(self, forzar=False):
        if not forzar and not self._debe_actualizar_ui(self.generacion_actual):
            return
        
        progreso = (self.generacion_actual / self.max_generaciones) * 100 if self.max_generaciones > 0 else 0
        self.progress_var.set(progreso)
        self.lbl_progreso.config(text=f"Progreso: {self.generacion_actual}/{self.max_generaciones} ({progreso:.1f}%)")

        if self.mejor_individuo is None:
            self.txt_resultados.delete(1.0, tk.END)
            self.txt_resultados.insert(tk.END, f"🔄 Gen: {self.generacion_actual}\n")
            self.txt_resultados.insert(tk.END, "Buscando primera solución válida...\n")
            
            if self.historial_mejor and self.historial_promedio:
                self.visualizador.dibujar_evolucion_en_ax(
                    self.ax_fitness,
                    self.historial_mejor,
                    self.historial_promedio,
                    tema_oscuro=True
                )
                self.canvas_fitness.draw()
            return
        
        presupuesto_usado = self.mejor_individuo.costo
        presupuesto_total = float(self.entries['presupuesto'].get())
        pct_presupuesto = (presupuesto_usado / presupuesto_total) * 100 if presupuesto_total > 0 else 0
        
        self.txt_resultados.delete(1.0, tk.END)
        self.txt_resultados.insert(tk.END, f"🔄 Generación: {self.generacion_actual}\n")
        self.txt_resultados.insert(tk.END, "─"*35 + "\n")
        self.txt_resultados.insert(tk.END, f"📡 Torres: {self.mejor_individuo.obtener_n_torres()}\n")
        self.txt_resultados.insert(tk.END, f"📊 Cobertura: {self.mejor_individuo.cobertura:.2f}%\n")
        if hasattr(self.mejor_individuo, 'cobertura_simple') and self.mejor_individuo.cobertura_simple:
            self.txt_resultados.insert(tk.END, f"📊 Cob. simple: {self.mejor_individuo.cobertura_simple:.2f}%\n")
        self.txt_resultados.insert(tk.END, f"💰 Costo: ${presupuesto_usado:,.0f}\n")
        self.txt_resultados.insert(tk.END, f"💵 Presupuesto usado: {pct_presupuesto:.1f}%\n")
        self.txt_resultados.insert(tk.END, f"🎯 Fitness: {self.mejor_individuo.fitness:.4f}\n")
        
        if self.mejor_individuo.torres:
            pot_prom = np.mean([t['potencia'] for t in self.mejor_individuo.torres])
            self.txt_resultados.insert(tk.END, f"📢 Potencia prom: {pot_prom:.1f} dB\n")

        if self.historial_mejor and self.historial_promedio:
            self.visualizador.dibujar_evolucion_en_ax(
                self.ax_fitness,
                self.historial_mejor,
                self.historial_promedio,
                tema_oscuro=True
            )
            self.canvas_fitness.draw()

        self._dibujar_cobertura_tiempo_real()
        
        print(f"[GUI] Gen {self.generacion_actual}: Cobertura={self.mejor_individuo.cobertura:.2f}%, "
              f"Torres={self.mejor_individuo.obtener_n_torres()}, "
              f"Costo=${presupuesto_usado:,.0f} ({pct_presupuesto:.1f}%), "
              f"Fitness={self.mejor_individuo.fitness:.4f}")

    def _dibujar_cobertura_tiempo_real(self):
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
                extent=[0, self.largo_ciudad, 0, self.ancho_ciudad],
                cmap='RdYlGn',
                alpha=0.8,
                vmin=50,
                vmax=90
            )
            self._mapa_colorbar = self.fig_mapa.colorbar(im, ax=self.ax_mapa, label='dB')

        for torre in self.mejor_individuo.torres:
            self.ax_mapa.plot(torre['x'], torre['y'], 'b^', markersize=8, markeredgecolor='white')
            radio = self._calcular_radio_umbral(torre['potencia'], UMBRAL_DB)
            circulo = Circle((torre['x'], torre['y']), radio, fill=False, edgecolor='cyan', alpha=0.5)
            self.ax_mapa.add_patch(circulo)

        self.ax_mapa.set_title(f"Cobertura - Gen {self.generacion_actual}/{self.max_generaciones}", color='white')
        self.ax_mapa.set_xlabel("X (m)", color='white')
        self.ax_mapa.set_ylabel("Y (m)", color='white')
        self.ax_mapa.tick_params(colors='white')
        self.ax_mapa.set_xlim(0, self.largo_ciudad)
        self.ax_mapa.set_ylim(0, self.ancho_ciudad)
        self.canvas_mapa.draw()

    def _calcular_radio_umbral(self, potencia, umbral_db):
        if potencia <= umbral_db:
            return 100.0

        def f(r):
            return potencia - 20 * np.log10(max(r, 1.0)) - ALPHA * r - umbral_db

        r_min, r_max = 1.0, 1.0
        while f(r_max) > 0 and r_max < 20000:
            r_max *= 2.0

        if f(r_max) > 0:
            return max(100.0, r_max)

        for _ in range(35):
            r_mid = 0.5 * (r_min + r_max)
            if f(r_mid) > 0:
                r_min = r_mid
            else:
                r_max = r_mid

        return max(100.0, r_max)

    def _leer_parametros(self):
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
        try:
            presupuesto = params['presupuesto']
            min_torres = params['min_torres']
            poblacion_size = params['poblacion_size']
            prob_cruce = params['prob_cruce']
            prob_mutacion = params['prob_mutacion']
            
            costo_min = COSTO_BASE_TORRE + POTENCIA_MIN * COSTO_POR_DB
            max_torres = int(presupuesto / costo_min)
            min_torres = min(min_torres, max_torres)
            
            import config
            config.POBLACION_TAMANO = poblacion_size
            config.GENERACIONES = self.max_generaciones
            config.PROB_CRUCE = prob_cruce
            config.PROB_MUTACION = prob_mutacion
            
            self.ag = AlgoritmoGenetico(self.modelo, self.ciudad, presupuesto, min_torres, max_torres)
            
            self.poblacion = []
            print("[AG] Creando población inicial...")
            for i in range(poblacion_size):
                ind = Individuo.crear_aleatorio(min_torres, max_torres, self.ciudad)
                self.ag.evaluar_fitness(ind)
                self.poblacion.append(ind)
                if (i + 1) % 20 == 0:
                    print(f"  Creados {i+1}/{poblacion_size} individuos...")
            
            for ind in self.poblacion:
                if ind.fitness is None:
                    self.ag.evaluar_fitness(ind)
            
            self.historial_mejor = []
            self.historial_promedio = []
            
            poblacion_actual = self.poblacion
            
            print(f"[AG] Iniciando evolución por {self.max_generaciones} generaciones...")
            
            for gen in range(self.max_generaciones):
                if not self.ejecutando:
                    break
                
                poblacion_actual = self.ag.poda(poblacion_actual, len(poblacion_actual))
                
                fitnesses = [ind.fitness for ind in poblacion_actual if ind.fitness is not None]
                if fitnesses:
                    mejor_fit = max(fitnesses)
                    prom_fit = sum(fitnesses) / len(fitnesses)
                    self.historial_mejor.append(mejor_fit)
                    self.historial_promedio.append(prom_fit)
                    
                    mejor_actual = max(poblacion_actual, key=lambda x: x.fitness or 0)
                    if self.mejor_individuo is None or mejor_actual.fitness > self.mejor_individuo.fitness:
                        self.mejor_individuo = Individuo.copiar(mejor_actual)
                else:
                    mejor_fit = 0
                    prom_fit = 0
                
                self.generacion_actual = gen + 1
                
                if self._debe_actualizar_ui(self.generacion_actual):
                    print(f"[AG] Generación {self.generacion_actual}: "
                          f"Mejor fitness = {mejor_fit:.6f}, "
                          f"Promedio = {prom_fit:.6f}")
            
            self.poblacion = poblacion_actual
            
        except Exception as e:
            self._error_msg = str(e)
            import traceback
            traceback.print_exc()
        finally:
            self._thread_done = True
    
    def _mostrar_tabla_top3(self):
        """Llena la tabla con los 3 mejores individuos"""
        # Limpiar tabla
        for item in self.tree_individuos.get_children():
            self.tree_individuos.delete(item)
        
        if not hasattr(self, 'poblacion') or not self.poblacion:
            self.txt_detalle_torres.delete(1.0, tk.END)
            self.txt_detalle_torres.insert(tk.END, "No hay datos de población disponibles.\n")
            return
        
        ag_temp = AlgoritmoGenetico(self.modelo, self.ciudad, 
                                    float(self.entries['presupuesto'].get()),
                                    int(self.entries['min_torres'].get()),
                                    100)
        top_3 = ag_temp.obtener_mejores_unicos(self.poblacion, cantidad=3)
        self._datos_individuos = top_3
        
        if top_3:
            for idx, ind in enumerate(top_3, 1):
                cob_simple = getattr(ind, 'cobertura_simple', 0) or 0
                valores = (
                    idx,
                    ind.obtener_n_torres(),
                    f"{ind.cobertura:.2f}%",
                    f"{cob_simple:.2f}%",
                    f"{ind.solapamiento:.0f}",
                    f"${ind.costo:,.0f}",
                    f"{ind.fitness:.4f}"
                )
                self.tree_individuos.insert('', tk.END, values=valores)
            
            # Mostrar detalle del primer individuo
            if top_3:
                self.txt_detalle_torres.delete(1.0, tk.END)
                self.txt_detalle_torres.insert(tk.END, f"Detalle de torres - Individuo #1 (mejor)\n")
                self.txt_detalle_torres.insert(tk.END, "="*50 + "\n\n")
                for i, t in enumerate(top_3[0].torres, 1):
                    x_real = self.visualizador.x_min + t['x']
                    y_real = self.visualizador.y_min + t['y']
                    self.txt_detalle_torres.insert(tk.END, 
                        f"Torre {i:3d}: (x={x_real:8.0f}, y={y_real:8.0f}) - {t['potencia']:6.1f} dB\n")
        else:
            self.txt_detalle_torres.delete(1.0, tk.END)
            self.txt_detalle_torres.insert(tk.END, "No se pudieron obtener los 3 mejores individuos.\n")
    
    def _mostrar_final(self):
        self.txt_resultados.delete(1.0, tk.END)
        self.txt_resultados.insert(tk.END, "✅ FINALIZADO\n")
        self.txt_resultados.insert(tk.END, "="*35 + "\n")
        
        if self.mejor_individuo:
            presupuesto_total = float(self.entries['presupuesto'].get())
            pct_presupuesto = (self.mejor_individuo.costo / presupuesto_total) * 100
            
            self.txt_resultados.insert(tk.END, f"🎯 Fitness: {self.mejor_individuo.fitness:.4f}\n")
            self.txt_resultados.insert(tk.END, f"📡 Torres: {self.mejor_individuo.obtener_n_torres()}\n")
            self.txt_resultados.insert(tk.END, f"📊 Cobertura: {self.mejor_individuo.cobertura:.2f}%\n")
            if hasattr(self.mejor_individuo, 'cobertura_simple') and self.mejor_individuo.cobertura_simple:
                self.txt_resultados.insert(tk.END, f"📊 Cob. simple: {self.mejor_individuo.cobertura_simple:.2f}%\n")
            self.txt_resultados.insert(tk.END, f"💰 Costo: ${self.mejor_individuo.costo:,.0f}\n")
            self.txt_resultados.insert(tk.END, f"💵 Presupuesto usado: {pct_presupuesto:.1f}%\n")
            
            self._renderizar_graficas_finales()
        else:
            self.txt_resultados.insert(tk.END, "No se encontró solución válida.\n")

    def _renderizar_graficas_finales(self):
        if not self.mejor_individuo:
            return
        
        self.fig_fitness.clear()
        self.ax_fitness = self.fig_fitness.add_subplot(111)
        if self.historial_mejor and self.historial_promedio:
            self.visualizador.dibujar_evolucion_en_ax(
                self.ax_fitness,
                self.historial_mejor,
                self.historial_promedio,
                tema_oscuro=True
            )
        self.canvas_fitness.draw()

        self.fig_mapa.clear()
        self._mapa_colorbar = None
        self.ax_mapa = self.fig_mapa.add_subplot(111)
        self.visualizador.dibujar_mapa_cobertura_en_ax(
            self.ax_mapa,
            self.mejor_individuo.torres,
            tema_oscuro=True
        )
        self.canvas_mapa.draw()

        self.fig_interferencia.clear()
        self.ax_interferencia = self.fig_interferencia.add_subplot(111)
        self.visualizador.dibujar_interferencia_en_ax(
            self.ax_interferencia,
            self.mejor_individuo.torres,
            tema_oscuro=True
        )
        self.canvas_interferencia.draw()
        
        self.fig_cobertura_sin_torres.clear()
        self.ax_cobertura_sin_torres = self.fig_cobertura_sin_torres.add_subplot(111)
        self.visualizador.dibujar_mapa_cobertura_sin_torres(
            self.ax_cobertura_sin_torres,
            self.mejor_individuo.torres,
            tema_oscuro=True
        )
        self.canvas_cobertura_sin_torres.draw()
        
        self.fig_torres_mapa.clear()
        self.ax_torres_mapa = self.fig_torres_mapa.add_subplot(111)
        self.visualizador.dibujar_mapa_torres_sobre_calles(
            self.ax_torres_mapa,
            self.mejor_individuo.torres,
            tema_oscuro=True
        )
        self.canvas_torres_mapa.draw()
        
        self._mostrar_tabla_top3()
    
    def _finalizar(self):
        self.ejecutando = False
        self.btn_iniciar.config(state=tk.NORMAL)
        self.btn_detener.config(state=tk.DISABLED)
        self.btn_guardar_txt.config(state=tk.NORMAL)
        self.btn_exportar_csv.config(state=tk.NORMAL)
    
    def iniciar(self):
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
        self._ultima_actualizacion_ui = 0
        
        self.btn_iniciar.config(state=tk.DISABLED)
        self.btn_detener.config(state=tk.NORMAL)
        self.btn_guardar_txt.config(state=tk.DISABLED)
        self.btn_exportar_csv.config(state=tk.DISABLED)

        self.txt_resultados.delete(1.0, tk.END)
        self.txt_resultados.insert(tk.END, "▶ Iniciando optimización...\n")
        self.txt_resultados.insert(tk.END, f"Presupuesto: ${params['presupuesto']:,.0f}\n")
        self.txt_resultados.insert(tk.END, f"Generaciones: {self.max_generaciones}\n")
        self.txt_resultados.insert(tk.END, "Preparando población inicial...\n")
        
        self.progress_var.set(0)
        self.lbl_progreso.config(text=f"Progreso: 0/{self.max_generaciones} (0.0%)")
        self._inicializar_graficas_vacias()
        self.notebook.select(0)
        
        self._thread_ag = threading.Thread(target=self._ejecutar_ag, args=(params,), daemon=True)
        self._thread_ag.start()
        self.root.after(120, self._monitor_ejecucion)
    
    def detener(self):
        self.ejecutando = False
        self.txt_resultados.insert(tk.END, "\n⏹ Detenido por usuario\n")
    
    def guardar_txt(self):
        """Guarda resultados en archivo TXT con estadísticas adicionales"""
        if not self.mejor_individuo:
            messagebox.showwarning("Sin datos", "No hay resultados para guardar")
            return
        
        filename = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Archivos de texto", "*.txt"), ("Todos los archivos", "*.*")],
            initialfile=f"alertcity_resultados_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        )
        
        if not filename:
            return
        
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write("ALERTCITY-GA - RESULTADOS\n")
                f.write("="*50 + "\n\n")
                f.write(f"Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"Generaciones ejecutadas: {self.generacion_actual}\n")
                f.write(f"Torres: {self.mejor_individuo.obtener_n_torres()}\n")
                f.write(f"Cobertura: {self.mejor_individuo.cobertura:.2f}%\n")
                if hasattr(self.mejor_individuo, 'cobertura_simple') and self.mejor_individuo.cobertura_simple:
                    f.write(f"Cobertura simple: {self.mejor_individuo.cobertura_simple:.2f}%\n")
                f.write(f"Solapamiento: {self.mejor_individuo.solapamiento:.2f} m²\n")
                f.write(f"Costo: ${self.mejor_individuo.costo:,.2f}\n")
                f.write(f"Fitness: {self.mejor_individuo.fitness:.4f}\n\n")
                
                # ===== ESTADÍSTICAS ADICIONALES =====
                torres = self.mejor_individuo.torres
                n_torres = len(torres)
                area_km2 = (self.ciudad.largo / 1000) * (self.ciudad.ancho / 1000)
                densidad = n_torres / area_km2 if area_km2 > 0 else 0
                costo_por_punto = self.mejor_individuo.costo / self.mejor_individuo.cobertura if self.mejor_individuo.cobertura > 0 else 0
                potencias = [t['potencia'] for t in torres]
                
                f.write(f"\n--- ESTADÍSTICAS ADICIONALES ---\n")
                f.write(f"Densidad de torres: {densidad:.2f} torres/km² (Área: {area_km2:.1f} km²)\n")
                f.write(f"Costo por punto porcentual de cobertura: ${costo_por_punto:,.0f}\n")
                f.write(f"Potencia - Mín: {min(potencias):.1f} dB | Máx: {max(potencias):.1f} dB | Prom: {np.mean(potencias):.1f} dB | Desv: {np.std(potencias):.1f} dB\n")
                
                gen_conv = self._estimar_convergencia()
                f.write(f"Generaciones hasta convergencia (95% del fitness final): {gen_conv}\n")
                
                # Cobertura por zonas prioritarias (POIs)
                torres_cerca_pois = 0
                for torre in torres:
                    x_real = self.visualizador.x_min + torre['x']
                    y_real = self.visualizador.y_min + torre['y']
                    for poi in self.ciudad.pois:
                        dist = np.sqrt((x_real - poi['x'])**2 + (y_real - poi['y'])**2)
                        if dist < 500:
                            torres_cerca_pois += 1
                            break
                
                if self.ciudad.pois:
                    f.write(f"Torres cerca de zonas prioritarias (<500m): {torres_cerca_pois}/{n_torres} ({100*torres_cerca_pois/n_torres:.1f}%)\n")
                
                f.write(f"\n--- DETALLE DE TORRES ---\n")
                f.write("-"*40 + "\n")
                for i, t in enumerate(torres, 1):
                    x_real = self.visualizador.x_min + t['x']
                    y_real = self.visualizador.y_min + t['y']
                    f.write(f"Torre {i:3d}: (x={x_real:8.0f}, y={y_real:8.0f}) - {t['potencia']:6.1f} dB\n")
            
            messagebox.showinfo("Guardado", f"Archivo guardado:\n{filename}")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo guardar el archivo:\n{str(e)}")
    
    def exportar_csv(self):
        """Exporta la mejor configuración a CSV con estadísticas adicionales"""
        if not self.mejor_individuo:
            messagebox.showwarning("Sin datos", "No hay resultados para exportar")
            return
        
        filename = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("Archivos CSV", "*.csv"), ("Todos los archivos", "*.*")],
            initialfile=f"alertcity_torres_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        )
        
        if not filename:
            return
        
        try:
            torres = self.mejor_individuo.torres
            n_torres = len(torres)
            area_km2 = (self.ciudad.largo / 1000) * (self.ciudad.ancho / 1000)
            densidad = n_torres / area_km2 if area_km2 > 0 else 0
            costo_por_punto = self.mejor_individuo.costo / self.mejor_individuo.cobertura if self.mejor_individuo.cobertura > 0 else 0
            potencias = [t['potencia'] for t in torres]
            
            with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
                writer = csv.writer(csvfile)
                
                writer.writerow(["ALERTCITY-GA - Configuración Óptima de Torres"])
                writer.writerow([f"Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"])
                writer.writerow([f"Generaciones: {self.generacion_actual}"])
                writer.writerow([f"Total torres: {n_torres}"])
                writer.writerow([f"Cobertura: {self.mejor_individuo.cobertura:.2f}%"])
                writer.writerow([f"Costo total: ${self.mejor_individuo.costo:,.2f}"])
                writer.writerow([f"Fitness: {self.mejor_individuo.fitness:.4f}"])
                writer.writerow([])
                
                # Estadísticas adicionales
                writer.writerow(["--- ESTADÍSTICAS ADICIONALES ---"])
                writer.writerow(["Densidad (torres/km²)", f"{densidad:.2f}"])
                writer.writerow(["Área urbana (km²)", f"{area_km2:.1f}"])
                writer.writerow(["Costo por punto porcentual", f"${costo_por_punto:,.0f}"])
                writer.writerow(["Potencia mínima (dB)", f"{min(potencias):.1f}"])
                writer.writerow(["Potencia máxima (dB)", f"{max(potencias):.1f}"])
                writer.writerow(["Potencia promedio (dB)", f"{np.mean(potencias):.1f}"])
                writer.writerow(["Desviación estándar (dB)", f"{np.std(potencias):.1f}"])
                writer.writerow(["Generaciones a convergencia (95%)", self._estimar_convergencia()])
                writer.writerow([])
                
                writer.writerow(["ID", "X_UTM", "Y_UTM", "X_relativa", "Y_relativa", "Potencia_dB"])
                
                for i, t in enumerate(torres, 1):
                    x_real = self.visualizador.x_min + t['x']
                    y_real = self.visualizador.y_min + t['y']
                    writer.writerow([
                        i,
                        f"{x_real:.2f}",
                        f"{y_real:.2f}",
                        f"{t['x']:.2f}",
                        f"{t['y']:.2f}",
                        f"{t['potencia']:.2f}"
                    ])
            
            messagebox.showinfo("Exportado", f"Archivo CSV guardado:\n{filename}")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo exportar el archivo:\n{str(e)}")


def iniciar_gui(ciudad, modelo_acustico, visualizador):
    root = tk.Tk()
    app = AlertCityGUI(root, ciudad, modelo_acustico, visualizador)
    root.mainloop()