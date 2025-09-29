import { Component } from '@angular/core';
import { Feature, Geometry, GeoJsonProperties } from 'geojson';

type ErrorType = 'null_geometries' | 'invalid_features' | 'self_intersecting_features';
@Component({
    selector: 'app-root',
    templateUrl: './app.component.html',
    styleUrls: ['./app.component.scss'],
    standalone: false,
    styles: []
})
export class AppComponent {
  title = 'GeoAI';
  geojsonData: any;
  errorData: Record<ErrorType, Feature<Geometry, GeoJsonProperties>[]> = {
    null_geometries: [],
    invalid_features: [],
    self_intersecting_features: []
  };
  activeErrorType: ErrorType | null = null;



  handleGeoJSON(data: any) {
    console.log("📦 Received GeoJSON in AppComponent:", data);
    this.geojsonData = data;
    
  }
  
}
