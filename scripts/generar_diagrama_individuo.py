import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import FancyBboxPatch

fig, ax = plt.subplots(1, 1, figsize=(12, 4))
ax.set_xlim(0, 12)
ax.set_ylim(0, 4)
ax.axis('off')

ax.text(6, 3.5, 'Estructura del Individuo (Cromosoma de Longitud Variable)', 
        fontsize=14, fontweight='bold', ha='center')

individuo = FancyBboxPatch((0.5, 1.8), 11, 1.2, 
                            boxstyle="round,pad=0.1", 
                            facecolor='#e8e8f0', edgecolor='#333366', linewidth=2)
ax.add_patch(individuo)
ax.text(6, 2.8, 'Individuo: Lista de Torres (longitud N variable)', 
        fontsize=11, ha='center', fontweight='bold')

ax.annotate('', xy=(0.8, 1.8), xytext=(0.8, 1.5),
            arrowprops=dict(arrowstyle='->', lw=1.5, color='gray'))

for i, x_pos in enumerate([1.5, 3.0, 4.5, 6.0, 7.5, 9.0, 10.5]):
    torre = FancyBboxPatch((x_pos-0.4, 0.8), 0.8, 0.8,
                            boxstyle="round,pad=0.05",
                            facecolor='#d4e6f1', edgecolor='#2471a3', linewidth=1.5)
    ax.add_patch(torre)
    ax.text(x_pos, 1.2, f'Torre {i}', fontsize=9, ha='center', fontweight='bold')

ax.text(8.3, 1.2, '...', fontsize=14, ha='center')

zoom_box = FancyBboxPatch((0.5, 0.1), 4.5, 0.6,
                           boxstyle="round,pad=0.05",
                           facecolor='#fef9e7', edgecolor='#d4ac0d', linewidth=1, linestyle='--')
ax.add_patch(zoom_box)
ax.text(2.75, 0.4, 'Estructura interna: {\'x\': float, \'y\': float, \'potencia\': float}', 
        fontsize=9, ha='center', style='italic')

ax.annotate('', xy=(1.3, 0.7), xytext=(1.3, 0.8),
            arrowprops=dict(arrowstyle='->', lw=1, color='#d4ac0d'))

plt.tight_layout()
plt.savefig('diagrama_individuo.png', dpi=150, bbox_inches='tight', facecolor='white')
plt.close()
print("Diagrama guardado: diagrama_individuo.png")