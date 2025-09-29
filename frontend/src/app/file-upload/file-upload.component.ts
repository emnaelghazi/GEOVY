import { Component, EventEmitter, Output, ViewChild } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { CommonModule } from '@angular/common';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatDialog } from '@angular/material/dialog';
import { AnalysisResultsDialogComponent } from '../analysis-results-dialog/analysis-results-dialog.component';
import { MapViewComponent } from '../map-view/map-view.component';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatExpansionModule } from '@angular/material/expansion';
import { Feature, GeoJsonProperties, Geometry } from 'geojson';
type ErrorType = 'null_geometries' | 'invalid_features' | 'self_intersecting_features';

@Component({
  selector: 'app-file-upload',
  standalone: true,
  imports: [
    CommonModule,
    MatIconModule,
    MatProgressBarModule,
    MatButtonModule,
    MatCardModule,
    MatProgressSpinnerModule,
    MatExpansionModule
  ],
  templateUrl: './file-upload.component.html',
  styleUrls: ['./file-upload.component.scss']
})
export class FileUploadComponent {
  @ViewChild(MapViewComponent) mapView!: MapViewComponent;
  @Output() geojsonLoaded = new EventEmitter<any>();
  @Output() errorsLoaded = new EventEmitter<Record<ErrorType, Feature<Geometry, GeoJsonProperties>[]>>();

  selectedFile: File | null = null;
  fileName: string | null = null;
  errorMessage: string | null = null;
  isUploading = false;
  isAnalyzing = false;
  metadata: any = null;
  validation: any = null;
  analysisResults: any = null;
  activeErrorType: ErrorType | null = null;

  constructor(
    private http: HttpClient,
    public dialog: MatDialog
  ) {}

  uploadFile() {
    if (!this.selectedFile) return;

    this.isUploading = true;
    const formData = new FormData();
    formData.append('file', this.selectedFile);

    this.http.post<any>('http://localhost:8000/upload', formData).subscribe({
      next: (res) => {
        this.isUploading = false;
        this.handleUploadSuccess(res);
      },
      error: (err) => {
        this.handleUploadError(err);
      }
    });
  }

  private handleUploadSuccess(res: any) {
  this.geojsonLoaded.emit(res.geojson);
  this.metadata = res.metadata;
  this.validation = res.validation;
    const errorData: Record<ErrorType, Feature[]> = {
    null_geometries: res.validation?.null_geometries || [],
    invalid_features: res.validation?.invalid_features || [],
    self_intersecting_features: res.validation?.self_intersecting_features || []
  };
  this.errorsLoaded.emit(errorData);
}

  private handleUploadError(err: any) {
    this.isUploading = false;
    this.errorMessage = 'Upload failed: ' + (err.error?.detail || 'Unknown error');
    this.clearFile();
  }

  onFileSelected(event: any) {
    this.errorMessage = null;
    const file: File = event.target.files[0];
    
    if (!file) return;

    const validExtensions = ['.geojson', '.json', '.kml', '.zip'];
    const fileExt = file.name.split('.').pop()?.toLowerCase();
    
    if (!fileExt || !validExtensions.includes(`.${fileExt}`)) {
      this.errorMessage = 'Invalid file type. Please upload a GeoJSON, KML, or ZIP file.';
      return;
    }

    this.selectedFile = file;
    this.fileName = file.name;
  }

  analyzeFile() {
    if (!this.selectedFile) return;

    this.isAnalyzing = true;
    const formData = new FormData();
    formData.append('file', this.selectedFile);
    formData.append('enable_ai_validation', 'true');

    this.http.post<any>('http://localhost:8000/analyze', formData).subscribe({
      next: (res) => {
        this.isAnalyzing = false;
        this.analysisResults = res;
        this.emitErrorFeatures(res);
        this.openAnalysisDialog(res);
      },
      error: (err) => {
        this.isAnalyzing = false;
        this.errorMessage = 'Analysis failed: ' + (err.error?.detail || 'Unknown error');
      }
    });
  }

  private emitErrorFeatures(res: any): void {
    const errorData: Record<ErrorType, Feature[]> = {
      null_geometries: res.basic?.null_geometries || [],
      invalid_features: res.basic?.invalid_features || [],
      self_intersecting_features: res.basic?.self_intersecting_features || []
    };
    this.errorsLoaded.emit(errorData);
  }

  highlightErrors(type: ErrorType, features: Feature[]): void {
  this.activeErrorType = type;
  if (features && features.length > 0) {
    this.mapView?.highlightErrors(features, type);
  }
}

  getFeaturesForType(type: ErrorType): Feature[] {
    return this.analysisResults?.basic?.[type] || [];
  }

  clearHighlights() {
    this.activeErrorType = null;
    this.mapView?.clearHighlights();
  }

  openAnalysisDialog(results: any) {
    const dialogData = {
      basic: this.getBasicResults(results),
      ai: this.getAiData(results),
      metadata: this.getMetadata(results)
    };

    this.dialog.open(AnalysisResultsDialogComponent, {
      width: '800px',
      data: dialogData
    });
  }

  private getBasicResults(results: any): any {
    return {
      invalid_geometry_count: results.basic?.invalid_geometry_count || 0,
      self_intersection_count: results.basic?.self_intersection_count || 0,
      null_geometry_count: results.basic?.null_geometry_count || 0
    };
  }

  private getAiData(results: any): any {
    return results.ai || {};
  }

  private getMetadata(results: any): any {
    return results.metadata || {};
  }

  clearFile() {
    this.selectedFile = null;
    this.fileName = null;
    this.errorMessage = null;
    this.metadata = null;
    this.validation = null;
    this.analysisResults = null;
    this.clearHighlights();
  }

  getFileSize(bytes: number): string {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  }
}