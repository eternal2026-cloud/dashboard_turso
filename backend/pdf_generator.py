"""
Generador de PDFs Profesional - Matching Reference Style
Área de Productividad / Ica
"""
import io
import os
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import (
    BaseDocTemplate, PageTemplate, Frame, Paragraph, 
    Spacer, Table, TableStyle, Image, PageBreak
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from reportlab.pdfgen import canvas
from PIL import Image as PILImage
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
import numpy as np
from io import BytesIO

# Configurar estilo de matplotlib
sns.set_style("whitegrid")
plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['font.sans-serif'] = ['Helvetica', 'Arial', 'DejaVu Sans']

class ProfessionalPDFGenerator:
    def __init__(self, logo_path="logo.png"):
        self.logo_path = logo_path
        self.pagesize = letter
        
        # COLORES (matching dashboard)
        self.primary_color = colors.HexColor('#C62828')
        self.green = colors.HexColor('#2E7D32')
        self.blue = colors.HexColor('#1976D2')
        self.gray = colors.HexColor('#666666')
        
        # FUENTES - Helvetica como PDF de referencia
        self.title_font = 'Helvetica-Bold'
        self.body_font = 'Helvetica'
        self.font_size_title = 18
        self.font_size_subtitle = 14
        self.font_size_body = 11
    
    def _fix_logo_aspect_ratio(self):
        """Arregla aspect ratio del logo para que no se vea aplastado"""
        if not os.path.exists(self.logo_path):
            return None
        
        try:
            with PILImage.open(self.logo_path) as img:
                # Obtener dimensiones originales
                width, height = img.size
                aspect = width / height
                
                # Tamaño objetivo - mantener proporción
                if aspect > 1:  # Logo horizontal
                    new_width = 2.5 * inch
                    new_height = new_width / aspect
                else:  # Logo vertical o cuadrado
                    new_height = 1.8 * inch
                    new_width = new_height * aspect
                
                return Image(self.logo_path, width=new_width, height=new_height)
        except Exception as e:
            print(f"Error loading logo: {e}")
            return None
    
    def _header_footer(self, canvas_obj, doc):
        """Header/footer profesional en cada página (excepto portada)"""
        canvas_obj.saveState()
        
        page_num = canvas_obj.getPageNumber()
        
        if page_num > 1:  # Skip en portada
            # Header
            canvas_obj.setFont(self.title_font, 9)
            canvas_obj.setFillColor(self.primary_color)
            canvas_obj.drawString(
                doc.leftMargin, 
                letter[1] - 0.6*inch, 
                "Área de Productividad / Ica"
            )
            
            # Línea separadora
            canvas_obj.setStrokeColor(colors.grey)
            canvas_obj.setLineWidth(0.5)
            canvas_obj.line(
                doc.leftMargin, 
                letter[1] - 0.7*inch,
                letter[0] - doc.rightMargin,
                letter[1] - 0.7*inch
            )
        
        # Footer en TODAS las páginas
        canvas_obj.setFont(self.body_font, 8)
        canvas_obj.setFillColor(self.gray)
        canvas_obj.drawCentredString(
            letter[0]/2, 
            0.5*inch, 
            f"Página {page_num}"
        )
        
        canvas_obj.restoreState()
    
    def generate_report(self, analysis_data, start_date, end_date):
        """Genera PDF profesional - cada gráfico en su página con descripción"""
        buffer = io.BytesIO()
        
        doc = BaseDocTemplate(
            buffer,
            pagesize=self.pagesize,
            rightMargin=0.75*inch,
            leftMargin=0.75*inch,
            topMargin=1.3*inch,
            bottomMargin=1*inch
        )
        
        # Frame para contenido
        frame = Frame(
            doc.leftMargin,
            doc.bottomMargin,
            doc.width,
            doc.height,
            id='normal'
        )
        
        template = PageTemplate(
            id='main',
            frames=[frame],
            onPage=self._header_footer
        )
        
        doc.addPageTemplates([template])
        
        story = []
        
        # ============ PORTADA ============
        logo = self._fix_logo_aspect_ratio()
        if logo:
            logo.hAlign = 'CENTER'
            story.append(logo)
            story.append(Spacer(1, 0.4*inch))
        
        # Título principal
        title_style = ParagraphStyle(
            'CustomTitle',
            fontName=self.title_font,
            fontSize=22,
            textColor=self.primary_color,
            alignment=TA_CENTER,
            spaceAfter=15
        )
        
        story.append(Paragraph("Reporte de Productividad Agrícola", title_style))
        story.append(Spacer(1, 0.15*inch))
        
        # Subtítulo
        subtitle_style = ParagraphStyle(
            'Subtitle',
            fontName=self.body_font,
            fontSize=self.font_size_subtitle,
            alignment=TA_CENTER,
            textColor=self.gray,
            spaceAfter=10
        )
        
        story.append(Paragraph(f"Periodo Analizado: {start_date} al {end_date}", subtitle_style))
        story.append(Spacer(1, 0.1*inch))
        story.append(Paragraph(f"Generado: {datetime.now().strftime('%d de %B de %Y')}", subtitle_style))
        
        story.append(PageBreak())
        
        # ============ GRÁFICOS CON DESCRIPCIONES ============
        
        # Página 1: Cumplimiento por Lote
        if 'cumplimiento' in analysis_data and not analysis_data['cumplimiento'].empty:
            story.extend(self._create_chart_page(
                title="1. Análisis de Cumplimiento por Lote",
                description=(
                    "Este gráfico muestra el porcentaje de cumplimiento promedio de cada lote "
                    "durante el período analizado. El cumplimiento se calcula como el promedio diario "
                    "del rendimiento real por hora dividido entre la meta mínima establecida.<br/><br/>"
                    "<b>Interpretación de colores:</b><br/>"
                    "• <font color='#2E7D32'><b>Verde:</b></font> Lotes que superaron la meta (≥100%)<br/>"
                    "• <font color='#C62828'><b>Rojo:</b></font> Lotes con rendimiento bajo meta (&lt;100%)<br/><br/>"
                    "La línea punteada negra marca el objetivo del 100% de cumplimiento."
                ),
                chart_data=analysis_data['cumplimiento'],
                chart_type='cumplimiento'
            ))
        
        # Página 2: Pareto 80/20
        if 'pareto' in analysis_data and not analysis_data['pareto'].empty:
            lotes_80 = analysis_data['pareto'][analysis_data['pareto']['cumsum_pct'] <= 80]
            pct_lotes = (len(lotes_80) / len(analysis_data['pareto'])) * 100 if len(analysis_data['pareto']) > 0 else 0
            
            story.extend(self._create_chart_page(
                title="2. Análisis Pareto 80/20",
                description=(
                    f"El principio de Pareto (regla 80/20) identifica que <b>{len(lotes_80)} lotes</b> "
                    f"(el {pct_lotes:.1f}% del total) representan aproximadamente el <b>80%</b> de la producción total.<br/><br/>"
                    "Este análisis permite:<br/>"
                    "• Focalizar recursos en los lotes más productivos<br/>"
                    "• Identificar oportunidades de mejora en lotes de bajo aporte<br/>"
                    "• Optimizar la asignación de personal y supervisión<br/><br/>"
                    "Las barras azules muestran la producción total por lote, mientras que la línea roja "
                    "indica el porcentaje acumulado de producción."
                ),
                chart_data=analysis_data['pareto'],
                chart_type='pareto'
            ))
        
        # Página 3: Correlación Personas vs Producción
        if 'correlacion' in analysis_data and not analysis_data['correlacion'].empty:
            df_corr = analysis_data['correlacion']
            if len(df_corr) > 1:
                corr = np.corrcoef(df_corr['personas_unicas'], df_corr['produccion_promedio'])[0, 1]
                
                if corr > 0.7:
                    interpretacion = "una <b>fuerte correlación positiva</b>"
                    recomendacion = "Aumentar la dotación de personal podría incrementar significativamente la producción."
                elif corr > 0.4:
                    interpretacion = "una <b>correlación moderada positiva</b>"
                    recomendacion = "La producción depende parcialmente del personal, pero otros factores también influyen."
                else:
                    interpretacion = "una <b>correlación débil</b>"
                    recomendacion = "La producción depende más de otros factores que del número de personas."
                
                story.extend(self._create_chart_page(
                    title="3. Correlación Personas vs Producción",
                    description=(
                        f"Se observa {interpretacion} (r={corr:.3f}) entre el número de "
                        "personas únicas asistentes por día y la producción promedio.<br/><br/>"
                        f"<b>Recomendación:</b> {recomendacion}<br/><br/>"
                        "Cada punto representa un día del período analizado. La línea punteada roja "
                        "muestra la tendencia general de la relación."
                    ),
                    chart_data=df_corr,
                    chart_type='correlacion'
                ))
        
        # Página 4: Evolución de Clasificación
        if 'evolucion' in analysis_data and not analysis_data['evolucion'].empty:
            df_ev = analysis_data['evolucion']
            if len(df_ev) > 1:
                ar_trend = df_ev['AR'].iloc[-1] - df_ev['AR'].iloc[0]
                br_trend = df_ev['BR'].iloc[-1] - df_ev['BR'].iloc[0]
                
                tendencia_texto = ""
                if ar_trend > 0:
                    tendencia_texto += f"✓ Los operarios de <b>Alto Rendimiento (AR)</b> aumentaron en <b>{int(ar_trend)}</b> durante el período.<br/>"
                elif ar_trend < 0:
                    tendencia_texto += f"⚠ Los operarios de <b>Alto Rendimiento (AR)</b> disminuyeron en <b>{int(abs(ar_trend))}</b>.<br/>"
                
                if br_trend > 0:
                    tendencia_texto += f"⚠ Los operarios de <b>Bajo Rendimiento (BR)</b> incrementaron en <b>{int(br_trend)}</b>. "
                    tendencia_texto += "Se recomienda implementar programas de capacitación.<br/>"
                elif br_trend < 0:
                    tendencia_texto += f"✓ Los operarios de <b>Bajo Rendimiento (BR)</b> se redujeron en <b>{int(abs(br_trend))}</b>.<br/>"
                
                story.extend(self._create_chart_page(
                    title="4. Evolución de Clasificación de Rendimiento",
                    description=(
                        "Seguimiento temporal de la distribución de operarios según su rendimiento:<br/>"
                        "• <font color='#2E7D32'><b>AR (Alto Rendimiento):</b></font> Eficiencia ≥ 100%<br/>"
                        "• <font color='#F9A825'><b>MR (Medio Rendimiento):</b></font> Eficiencia entre 85% y 100%<br/>"
                        "• <font color='#C62828'><b>BR (Bajo Rendimiento):</b></font> Eficiencia &lt; 85%<br/><br/>"
                        f"<b>Tendencias identificadas:</b><br/>{tendencia_texto}"
                    ),
                    chart_data=df_ev,
                    chart_type='evolucion'
                ))
        
        doc.build(story)
        
        return buffer.getvalue()
    
    def _create_chart_page(self, title, description, chart_data, chart_type):
        """Crea una página: título + gráfico + descripción DEBAJO"""
        elements = []
        
        # Título de la sección
        heading_style = ParagraphStyle(
            'ChartHeading',
            fontName=self.title_font,
            fontSize=self.font_size_title,
            textColor=self.primary_color,
            spaceAfter=20,
            spaceBefore=5
        )
        elements.append(Paragraph(title, heading_style))
        
        # Gráfico
        fig = self._generate_matplotlib_chart(chart_data, chart_type)
        img = self._fig_to_reportlab_image(fig)
        elements.append(img)
        elements.append(Spacer(1, 0.25*inch))
        
        # Descripción DEBAJO del gráfico (como en el PDF de referencia)
        desc_style = ParagraphStyle(
            'Description',
            fontName=self.body_font,
            fontSize=self.font_size_body,
            alignment=TA_JUSTIFY,
            leading=15,
            textColor=colors.black,
            spaceBefore=10
        )
        elements.append(Paragraph(description, desc_style))
        
        # Page break
        elements.append(PageBreak())
        
        return elements
    
    def _generate_matplotlib_chart(self, data, chart_type):
        """Genera gráfico matplotlib según tipo"""
        if chart_type == 'cumplimiento':
            return self._chart_cumplimiento(data)
        elif chart_type == 'pareto':
            return self._chart_pareto(data)
        elif chart_type == 'correlacion':
            return self._chart_correlacion(data)
        elif chart_type == 'evolucion':
            return self._chart_evolucion(data)
        else:
            return plt.figure()
    
    def _chart_cumplimiento(self, df):
        """Gráfico de cumplimiento con barras verdes/rojas"""
        fig, ax = plt.subplots(figsize=(9, 5))
        
        lotes = df['lote'].astype(str).tolist()
        cumplimiento = df['cumplimiento_pct'].tolist()
        
        # Colores según cumplimiento
        colors_bars = ['#2E7D32' if x >= 100 else '#C62828' for x in cumplimiento]
        
        bars = ax.bar(range(len(lotes)), cumplimiento, color=colors_bars, alpha=0.8, edgecolor='white', linewidth=1.5)
        
        # Línea de referencia al 100%
        ax.axhline(y=100, color='black', linestyle='--', linewidth=2.5, label='Meta 100%', zorder=3)
        
        ax.set_xlabel('Lote', fontsize=11, fontweight='bold', fontfamily='Helvetica')
        ax.set_ylabel('% Cumplimiento', fontsize=11, fontweight='bold', fontfamily='Helvetica')
        ax.set_xticks(range(len(lotes)))
        ax.set_xticklabels(lotes, rotation=45, ha='right', fontsize=9)
        ax.legend(loc='best', fontsize=9)
        ax.grid(axis='y', alpha=0.3, linestyle=':')
        ax.set_axisbelow(True)
        
        plt.tight_layout()
        return fig
    
    def _chart_pareto(self, df):
        """Gráfico Pareto con doble eje"""
        fig, ax1 = plt.subplots(figsize=(9, 5))
        
        lotes = df['lote'].astype(str).tolist()
        produccion = df['produccion'].tolist()
        cumsum_pct = df['cumsum_pct'].tolist()
        
        # Barras de producción
        ax1.bar(range(len(lotes)), produccion, color='#1976D2', alpha=0.7, edgecolor='white', linewidth=1.5)
        ax1.set_xlabel('Lote', fontsize=11, fontweight='bold', fontfamily='Helvetica')
        ax1.set_ylabel('Producción Total', fontsize=11, fontweight='bold', color='#1976D2', fontfamily='Helvetica')
        ax1.tick_params(axis='y', labelcolor='#1976D2')
        ax1.set_xticks(range(len(lotes)))
        ax1.set_xticklabels(lotes, rotation=45, ha='right', fontsize=9)
        ax1.grid(axis='y', alpha=0.2, linestyle=':')
        ax1.set_axisbelow(True)
        
        # Línea de cumsum
        ax2 = ax1.twinx()
        ax2.plot(range(len(lotes)), cumsum_pct, color='#C62828', marker='o', linewidth=3, markersize=6, label='% Acumulado')
        ax2.axhline(y=80, color='red', linestyle='--', linewidth=2, label='80% Pareto')
        ax2.set_ylabel('% Acumulado', fontsize=11, fontweight='bold', color='#C62828', fontfamily='Helvetica')
        ax2.tick_params(axis='y', labelcolor='#C62828')
        ax2.set_ylim([0, 105])
        ax2.legend(loc='upper left', fontsize=9)
        
        plt.tight_layout()
        return fig
    
    def _chart_correlacion(self, df):
        """Scatter plot con línea de tendencia"""
        fig, ax = plt.subplots(figsize=(9, 5))
        
        personas = df['personas_unicas'].tolist()
        produccion = df['produccion_promedio'].tolist()
        
        ax.scatter(personas, produccion, alpha=0.7, s=120, c='#1976D2', edgecolors='white', linewidths=2)
        
        # Línea de tendencia
        if len(personas) > 1:
            z = np.polyfit(personas, produccion, 1)
            p = np.poly1d(z)
            ax.plot(personas, p(personas), "r--", alpha=0.8, linewidth=2.5, label='Tendencia')
        
        ax.set_xlabel('Personas Únicas Asistentes', fontsize=11, fontweight='bold', fontfamily='Helvetica')
        ax.set_ylabel('Producción Promedio (Rend/Hr)', fontsize=11, fontweight='bold', fontfamily='Helvetica')
        ax.grid(alpha=0.3, linestyle=':')
        ax.set_axisbelow(True)
        if len(personas) > 1:
            ax.legend(fontsize=9)
        
        plt.tight_layout()
        return fig
    
    def _chart_evolucion(self, df):
        """Serie temporal de BR/AR/MR"""
        fig, ax = plt.subplots(figsize=(9, 5))
        
        fechas = df['fecha'].tolist()
        
        ax.plot(fechas, df['AR'], marker='o', linewidth=2.5, markersize=7, 
                label='AR (Alto Rend)', color='#2E7D32')
        ax.plot(fechas, df['MR'], marker='s', linewidth=2.5, markersize=7, 
                label='MR (Medio Rend)', color='#F9A825')
        ax.plot(fechas, df['BR'], marker='^', linewidth=2.5, markersize=7, 
                label='BR (Bajo Rend)', color='#C62828')
        
        ax.set_xlabel('Fecha', fontsize=11, fontweight='bold', fontfamily='Helvetica')
        ax.set_ylabel('Cantidad de Operarios', fontsize=11, fontweight='bold', fontfamily='Helvetica')
        ax.legend(loc='best', fontsize=9)
        ax.grid(alpha=0.3, linestyle=':')
        ax.set_axisbelow(True)
        plt.xticks(rotation=45, ha='right', fontsize=9)
        
        plt.tight_layout()
        return fig
    
    def _fig_to_reportlab_image(self, fig):
        """Convierte matplotlib figure a Image de reportlab"""
        img_buffer = BytesIO()
        fig.savefig(img_buffer, format='png', dpi=120, bbox_inches='tight', facecolor='white')
        img_buffer.seek(0)
        plt.close(fig)
        
        img = Image(img_buffer, width=6.5*inch, height=3.8*inch)
        return img


def generate_pdf_report(analysis_data, fecha_inicio, fecha_fin, logo_path="logo.png"):
    """
    Helper function para generar PDF
    
    Args:
        analysis_data: dict con DataFrames 'cumplimiento', 'pareto', 'correlacion', 'evolucion'
        fecha_inicio: str fecha inicio
        fecha_fin: str fecha fin
        logo_path: path al logo
    
    Returns:
        bytes del PDF generado
    """
    generator = ProfessionalPDFGenerator(logo_path)
    return generator.generate_report(analysis_data, fecha_inicio, fecha_fin)
