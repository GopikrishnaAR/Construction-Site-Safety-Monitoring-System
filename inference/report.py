import os
import datetime
import matplotlib
matplotlib.use('Agg')  # Headless mode for saving figures
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np

# ReportLab imports
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch

class SafetyReportGenerator:
    def __init__(self, db_path="database/events.db", reports_dir="reports"):
        self.db_path = db_path
        self.reports_dir = reports_dir
        os.makedirs(self.reports_dir, exist_ok=True)

    def generate_charts(self, date_str, stats_db):
        """Generates matplotlib charts for the report and returns their paths."""
        # 1. Fetch data
        df_violations = stats_db.get_violation_counts_by_type(date_str)
        df_hourly = stats_db.get_hourly_violations(date_str)
        
        chart_paths = []
        
        # Color palette (Premium harmonized colors)
        color_primary = '#1E3A8A'  # Deep Blue
        color_secondary = '#F97316' # Coral/Orange
        color_accent = '#0D9488'    # Teal
        color_gray = '#6B7280'      # Slate Gray
        
        plt.style.use('ggplot')
        
        # Chart 1: Violation Types Pie Chart
        fig, ax = plt.subplots(figsize=(6, 3))
        if not df_violations.empty:
            labels = df_violations['violation_type'].tolist()
            sizes = df_violations['count'].tolist()
            colors_list = ['#EF4444', '#F97316', '#EAB308', '#3B82F6', '#8B5CF6'][:len(labels)]
            
            wedges, texts, autotexts = ax.pie(
                sizes, labels=labels, autopct='%1.1f%%',
                startangle=140, colors=colors_list,
                wedgeprops=dict(width=0.4, edgecolor='w') # Donut chart
            )
            plt.setp(texts, size=8, color='#374151')
            plt.setp(autotexts, size=8, weight="bold", color="white")
        else:
            ax.text(0.5, 0.5, 'No Violations Recorded Today', 
                    horizontalalignment='center', verticalalignment='center',
                    fontsize=12, color=color_gray)
            ax.axis('off')
            
        ax.set_title("Violations by Type", fontsize=10, fontweight='bold', color='#1F2937')
        plt.tight_layout()
        pie_path = os.path.join(self.reports_dir, f"temp_pie_{date_str}.png")
        plt.savefig(pie_path, dpi=200)
        plt.close()
        chart_paths.append(pie_path)

        # Chart 2: Hourly Violations Line/Bar Chart
        fig, ax = plt.subplots(figsize=(6, 3))
        # Ensure all 24 hours are represented, or just show active hours
        if not df_hourly.empty:
            df_hourly['hour_int'] = df_hourly['hour'].astype(int)
            # Create full index
            full_hours = pd.DataFrame({'hour_int': range(24)})
            df_full = pd.merge(full_hours, df_hourly, on='hour_int', how='left').fillna(0)
            
            ax.bar(df_full['hour_int'], df_full['count'], color=color_primary, alpha=0.85, width=0.6)
            ax.set_xticks(range(0, 24, 2))
            ax.set_xticklabels([f"{h:02d}:00" for h in range(0, 24, 2)], fontsize=8, color='#4B5563')
            ax.set_ylabel("Violation Count", fontsize=9, color='#4B5563')
            ax.grid(True, linestyle='--', alpha=0.5)
        else:
            ax.text(0.5, 0.5, 'No Violations Recorded Today', 
                    horizontalalignment='center', verticalalignment='center',
                    fontsize=12, color=color_gray)
            ax.axis('off')
            
        ax.set_title("Hourly Violations Trend", fontsize=10, fontweight='bold', color='#1F2937')
        plt.tight_layout()
        trend_path = os.path.join(self.reports_dir, f"temp_trend_{date_str}.png")
        plt.savefig(trend_path, dpi=200)
        plt.close()
        chart_paths.append(trend_path)
        
        return chart_paths

    def generate_pdf_report(self, date_str, stats_db):
        """Generates the main safety report in PDF format."""
        # 1. Fetch Data
        daily_stats = stats_db.get_daily_stats(date_str)
        df_events = stats_db.get_events(limit=10) # Show last 10 major events
        
        # 2. Setup file path
        report_path = os.path.join(self.reports_dir, f"Safety_Report_{date_str}.pdf")
        doc = SimpleDocTemplate(report_path, pagesize=letter,
                                rightMargin=54, leftMargin=54, topMargin=54, bottomMargin=54)
        
        # 3. Generate Charts
        chart_paths = self.generate_charts(date_str, stats_db)
        
        # 4. Styling
        styles = getSampleStyleSheet()
        
        # Custom styles
        title_style = ParagraphStyle(
            'ReportTitle',
            parent=styles['Heading1'],
            fontName='Helvetica-Bold',
            fontSize=22,
            leading=26,
            textColor=colors.HexColor('#1E3A8A'),
            spaceAfter=6
        )
        
        subtitle_style = ParagraphStyle(
            'ReportSubtitle',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=11,
            leading=14,
            textColor=colors.HexColor('#4B5563'),
            spaceAfter=20
        )
        
        section_heading = ParagraphStyle(
            'SectionHeading',
            parent=styles['Heading2'],
            fontName='Helvetica-Bold',
            fontSize=14,
            leading=18,
            textColor=colors.HexColor('#1E3A8A'),
            spaceBefore=14,
            spaceAfter=8,
            keepWithNext=True
        )

        body_style = ParagraphStyle(
            'BodyStyle',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=10,
            leading=14,
            textColor=colors.HexColor('#374151')
        )
        
        metric_label_style = ParagraphStyle(
            'MetricLabel',
            parent=styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=10,
            leading=12,
            textColor=colors.HexColor('#1F2937'),
            alignment=1 # Center
        )
        
        metric_val_style = ParagraphStyle(
            'MetricVal',
            parent=styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=18,
            leading=22,
            textColor=colors.HexColor('#1E3A8A'),
            alignment=1 # Center
        )

        story = []
        
        # --- HEADER BAND ---
        story.append(Paragraph("Construction Site Safety Compliance Report", title_style))
        story.append(Paragraph(f"Date of Report: {date_str}  |  System Status: Active", subtitle_style))
        story.append(Spacer(1, 10))
        
        # --- EXECUTIVE SUMMARY TABLE ---
        compliance_pct = daily_stats['compliance_rate']
        compliance_color = '#10B981' if compliance_pct >= 90 else ('#F59E0B' if compliance_pct >= 75 else '#EF4444')
        
        summary_data = [
            [
                Paragraph("TOTAL WORKERS DETECTED", metric_label_style),
                Paragraph("TOTAL SAFETY VIOLATIONS", metric_label_style),
                Paragraph("OVERALL COMPLIANCE", metric_label_style)
            ],
            [
                Paragraph(str(daily_stats['total_workers']), metric_val_style),
                Paragraph(str(daily_stats['total_violations']), metric_val_style),
                Paragraph(f"<font color='{compliance_color}'>{compliance_pct}%</font>", metric_val_style)
            ]
        ]
        
        summary_table = Table(summary_data, colWidths=[2.2*inch, 2.2*inch, 2.2*inch])
        summary_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#F3F4F6')),
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#E5E7EB')),
            ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor('#E5E7EB')),
            ('TOPPADDING', (0,0), (-1,-1), 10),
            ('BOTTOMPADDING', (0,0), (-1,-1), 10),
        ]))
        
        story.append(summary_table)
        story.append(Spacer(1, 20))
        
        # --- CHARTS SECTION ---
        story.append(Paragraph("Analytics Summary", section_heading))
        chart_data = [
            [Image(chart_paths[0], width=3.2*inch, height=1.6*inch), 
             Image(chart_paths[1], width=3.2*inch, height=1.6*inch)]
        ]
        chart_table = Table(chart_data, colWidths=[3.3*inch, 3.3*inch])
        chart_table.setStyle(TableStyle([
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ]))
        story.append(chart_table)
        story.append(Spacer(1, 15))
        
        # --- RECENT VIOLATIONS LIST ---
        story.append(Paragraph("Recent Critical Violations", section_heading))
        if not df_events.empty:
            # Header
            table_header_style = ParagraphStyle(
                'TableHeader',
                parent=styles['Normal'],
                fontName='Helvetica-Bold',
                fontSize=9,
                textColor=colors.white
            )
            
            table_body_style = ParagraphStyle(
                'TableBody',
                parent=styles['Normal'],
                fontName='Helvetica',
                fontSize=8.5,
                leading=11,
                textColor=colors.HexColor('#374151')
            )
            
            headers = [
                Paragraph("Timestamp", table_header_style),
                Paragraph("Worker ID", table_header_style),
                Paragraph("Violation Type", table_header_style),
                Paragraph("Camera ID", table_header_style),
                Paragraph("Severity", table_header_style)
            ]
            
            violation_rows = [headers]
            for _, row in df_events.iterrows():
                # Severity styling
                sev = row['severity']
                sev_color = 'red' if sev == 'High' else ('orange' if sev == 'Medium' else 'blue')
                
                # Format timestamp
                ts = datetime.datetime.strptime(row['timestamp'], "%Y-%m-%d %H:%M:%S").strftime("%H:%M:%S")
                
                violation_rows.append([
                    Paragraph(ts, table_body_style),
                    Paragraph(f"Worker {row['worker_id']}", table_body_style),
                    Paragraph(row['violation_type'], table_body_style),
                    Paragraph(row['camera_id'], table_body_style),
                    Paragraph(f"<font color='{sev_color}'><b>{sev}</b></font>", table_body_style)
                ])
                
            violations_table = Table(violation_rows, colWidths=[1.1*inch, 1.1*inch, 2.2*inch, 1.1*inch, 1.1*inch])
            violations_table.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1E3A8A')),
                ('ALIGN', (0,0), (-1,-1), 'LEFT'),
                ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
                ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#F9FAFB')]),
                ('BOX', (0,0), (-1,-1), 0.5, colors.HexColor('#D1D5DB')),
                ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor('#E5E7EB')),
                ('TOPPADDING', (0,0), (-1,-1), 6),
                ('BOTTOMPADDING', (0,0), (-1,-1), 6),
            ]))
            story.append(violations_table)
        else:
            story.append(Paragraph("Excellent! No safety violations recorded during this reporting window.", body_style))
            
        story.append(Spacer(1, 20))
        
        # --- RECOMMENDATIONS & INSIGHTS ---
        story.append(Paragraph("Site Safety Recommendations", section_heading))
        
        # Dynamic recommendations based on data
        recs = []
        if compliance_pct < 90:
            recs.append("<b>Boost Safety Awareness Campaign:</b> Overall compliance score is below target (90%). Run tool-box talks and site-wide safety briefings.")
        
        # Check specific counts from db
        df_types = stats_db.get_violation_counts_by_type(date_str)
        if not df_types.empty:
            for _, row in df_types.iterrows():
                v_type = row['violation_type']
                v_count = row['count']
                if v_type == 'Helmet Missing' and v_count > 3:
                    recs.append(f"<b>Helmet Inspection Audit:</b> Detected {v_count} helmet violations. Establish a secondary check at gate entry points.")
                elif v_type == 'Vest Missing' and v_count > 3:
                    recs.append(f"<b>High-Visibility Audits:</b> {v_count} vest violations observed. Remind sub-contractors that high-visibility apparel is mandatory.")
                elif 'Zone' in v_type and v_count > 0:
                    recs.append(f"<b>Restricted Zone Control:</b> Intrusion detected in restricted areas. Inspect physical barriers and safety signs around hazard zones.")
                elif v_type == 'Falling' and v_count > 0:
                    recs.append("<b>Emergency Fall Protection:</b> Workers detected falling/slipping. Perform audits on harnesses, scaffolding platforms, and check for slippery patches.")
                elif v_type == 'Running' and v_count > 0:
                    recs.append("<b>Speed Policy Enforcement:</b> Workers detected running. Remind personnel that running on-site poses severe slip/trip hazards.")
        
        if not recs:
            recs.append("<b>General Vigilance:</b> Maintain the current safety levels. Continue daily audits of PPE gear and barrier layouts.")
            recs.append("<b>Routine Hardware Checks:</b> Perform routine camera lens cleanings to maintain optimal detection confidence levels.")
            
        rec_bullets = ""
        for rec in recs:
            rec_bullets += f"• {rec}<br/><br/>"
            
        story.append(Paragraph(rec_bullets, body_style))
        
        # 5. Build Document
        doc.build(story)
        
        # 6. Clean up temporary chart images
        for path in chart_paths:
            if os.path.exists(path):
                try:
                    os.remove(path)
                except Exception as e:
                    print(f"Could not remove temp file {path}: {e}")
                    
        return report_path
