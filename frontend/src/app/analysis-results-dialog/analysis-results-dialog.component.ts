import { Component, Inject } from '@angular/core';
import { MAT_DIALOG_DATA, MatDialogModule } from '@angular/material/dialog';
import { MatTabsModule } from '@angular/material/tabs';
import { CommonModule, NgFor } from '@angular/common';
import { MatIconModule } from '@angular/material/icon';
import { MatCardModule } from '@angular/material/card';
import { MatExpansionModule } from '@angular/material/expansion';
import { jsPDF } from 'jspdf';

@Component({
  selector: 'app-analysis-results-dialog',
  standalone: true,
  imports: [
    CommonModule,
    MatTabsModule,
    MatIconModule,
    MatCardModule,
    MatDialogModule,
    MatExpansionModule,
    
  ],
  templateUrl: './analysis-results-dialog.component.html',
  styleUrls: ['./analysis-results-dialog.component.scss']
})
export class AnalysisResultsDialogComponent {
  basicMetrics = [
    { label: 'Invalid geometries', value: this.data.basic?.invalid_geometry_count },
    { label: 'Self-intersections', value: this.data.basic?.self_intersection_count },
    { label: 'Null geometries', value: this.data.basic?.null_geometry_count }
  ];

  qualityMetrics = [
    { label: 'Avg Area', value: this.data.ai?.quality_metrics?.avg_area },
    { label: 'Area Variance', value: this.data.ai?.quality_metrics?.area_variance },
    { label: 'Compactness', value: this.data.ai?.quality_metrics?.compactness }
  ];

  constructor(@Inject(MAT_DIALOG_DATA) public data: any) {}

  getRiskLevel(score: number): string {
    if (score > 0.7) return 'high';
    if (score > 0.4) return 'medium';
    return 'low';
  }

  getRiskIcon(score: number): string {
    const level = this.getRiskLevel(score);
    switch(level) {
      case 'high': return 'error';
      case 'medium': return 'warning';
      default: return 'check_circle';
    }
  }

exportReport() {
  const pdf = new jsPDF('p', 'pt', 'a4');
  const margin = 40;
  let y = margin;

  pdf.setFontSize(20);
  pdf.text('Geometry Analysis Report', margin, y);
  y += 30;

  pdf.setFontSize(12);
  pdf.text(`File: ${this.data.metadata.file_name}`, margin, y);
  y += 20;
  pdf.text(`CRS: ${this.data.metadata.crs}`, margin, y);
  y += 20;
  pdf.text(`Feature Count: ${this.data.metadata.feature_count}`, margin, y);
  y += 30;

  pdf.setFontSize(14);
  pdf.text('Validation Summary', margin, y);
  y += 20;
  
  pdf.setFontSize(12);
  const basicIssues = [
    `• Invalid geometries: ${this.data.basic?.invalid_geometry_count || 0}`,
    `• Self-intersections: ${this.data.basic?.self_intersection_count || 0}`,
    `• Null geometries: ${this.data.basic?.null_geometry_count || 0}`
  ];
  
  basicIssues.forEach(issue => {
    pdf.text(issue, margin, y);
    y += 20;
  });
  y += 10;

  if (this.data.ai) {
    pdf.setFontSize(14);
    pdf.text('Advanced Analysis', margin, y);
    y += 20;
    
    pdf.setFontSize(12);
    pdf.text('Quality Metrics:', margin, y);
    y += 20;
    
    if (this.data.ai.quality_metrics) {
      const metrics = [
        `• Average area: ${this.data.ai.quality_metrics.avg_area?.toFixed(2) || 'N/A'}`,
        `• Area variance: ${this.data.ai.quality_metrics.area_variance?.toFixed(2) || 'N/A'}`,
        `• Compactness: ${this.data.ai.quality_metrics.compactness?.toFixed(2) || 'N/A'}`
      ];
      
      metrics.forEach(metric => {
        pdf.text(metric, margin + 20, y);
        y += 20;
      });
    }
    y += 10;

    if (this.data.ai.risk_assessment?.length) {
      pdf.setFontSize(14);
      pdf.text('Top Risks:', margin, y);
      y += 20;
      
      pdf.setFontSize(12);
      this.data.ai.risk_assessment.slice(0, 5).forEach((risk: any) => {
        pdf.text(`• ${risk.type} (Severity: ${(risk.severity * 100).toFixed(0)}%)`, margin, y);
        y += 15;
        pdf.text(`  ${risk.reason}`, margin + 20, y);
        y += 20;
      });
    }
    y += 10;

    if (this.data.ai.llm_repair_suggestions) {
      pdf.setFontSize(14);
      pdf.text('Repair Recommendations:', margin, y);
      y += 20;
      
      pdf.setFontSize(12);
      const suggestions = this.data.ai.llm_repair_suggestions.split('\n');
      
      suggestions.forEach((line: string) => {
        if (y > pdf.internal.pageSize.height - margin) {
          pdf.addPage();
          y = margin;
        }
        
        if (line.trim().startsWith('-') || line.trim().startsWith('*')) {
          pdf.text(line.trim(), margin + 20, y);
        } else {
          pdf.text(line.trim(), margin, y);
        }
        y += 15;
      });
    }
  }

  pdf.save('geometry-analysis-report.pdf');
}
}
