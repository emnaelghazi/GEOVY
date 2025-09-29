import { Component, Input, OnChanges, SimpleChanges } from '@angular/core';
import { LeafletModule } from '@asymmetrik/ngx-leaflet';
import * as L from 'leaflet';
import 'leaflet.markercluster';
import { GeoJsonObject, Feature, Geometry, GeoJsonProperties } from 'geojson';

type ErrorType = 'null_geometries' | 'invalid_features' | 'self_intersecting_features';

@Component({
  selector: 'app-map-view',
  standalone: true,
  imports: [LeafletModule],
  templateUrl: './map-view.component.html',
  styleUrls: ['./map-view.component.scss']
})
export class MapViewComponent implements OnChanges {
  @Input() geojsonData: GeoJsonObject | null = null;
  @Input() errorData: Record<ErrorType, Feature<Geometry, GeoJsonProperties>[]> = {
    null_geometries: [],
    invalid_features: [],
    self_intersecting_features: []
  };  @Input() activeErrorType: ErrorType | null = null;

  options = {
    layers: [
      L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '© OpenStreetMap contributors'
      })
    ],
    zoom: 6,
    center: L.latLng(36.8, 10.2)
  };

  map!: L.Map;
  currentLayer?: L.GeoJSON;
  highlightLayer: L.LayerGroup = L.layerGroup();

  onMapReady(map: L.Map) {
    this.map = map;
    this.highlightLayer.addTo(map);
  }

  ngOnChanges(changes: SimpleChanges): void {
    if (this.map) {
      if (changes['geojsonData'] && this.geojsonData) {
        this.renderGeoJSON();
      }
      if (changes['errorData'] && this.errorData) {
        this.processErrorFeatures();
      }
    }
  }

  private renderGeoJSON(): void {
    if (this.currentLayer) {
      this.map?.removeLayer(this.currentLayer);
    }

    try {
      this.currentLayer = L.geoJSON(this.geojsonData as any, {
        pointToLayer: (feature: Feature<Geometry, GeoJsonProperties>, latlng) => {
          return L.circleMarker(latlng, {
            radius: 5,
            fillColor: '#ff7800',
            color: '#000',
            weight: 1,
            opacity: 1,
            fillOpacity: 0.8
          });
        },
        onEachFeature: (feature, layer) => {
          if (feature.properties) {
            layer.bindPopup(this.createPopupContent(feature.properties));
          }
        }
      }).addTo(this.map!);

      const bounds = this.currentLayer.getBounds();
      if (bounds.isValid()) {
        this.map?.fitBounds(bounds);
      }
    } catch (e) {
      console.error('Failed to render GeoJSON on map', e);
    }
  }

  highlightErrors(features: Feature[], errorType: ErrorType): void {
    if (!this.map || !features?.length) return;

    this.highlightLayer.clearLayers();
    const style = this.getStyleForType(errorType);

    features.forEach(feature => {
      if (!feature.geometry) return;
      
      const layer = L.geoJSON(feature, {
        style: style,
        pointToLayer: (geoJsonPoint, latlng) => {
          return L.circleMarker(latlng, {
            radius: 8,
            ...style
          });
        },
        onEachFeature: (f, layer) => {
          if (f.properties) {
            layer.bindPopup(this.createErrorPopupContent(f.properties, errorType));
          }
        }
      });
      
      layer.addTo(this.highlightLayer);
    });

    this.fitBoundsToErrors();
  }

  private processErrorFeatures() {
    if (!this.map) return;

    this.highlightLayer.clearLayers();

    (Object.entries(this.errorData) as [ErrorType, Feature[]][]).forEach(([type, features]) => {
      features.forEach(feature => {
        try {
          if (!feature.geometry) return;
          
          L.geoJSON(feature, {
            style: this.getStyleForType(type),
            pointToLayer: (geoJsonPoint, latlng) => {
              return L.circleMarker(latlng, {
                radius: 8,
                ...this.getStyleForType(type)
              });
            },
            onEachFeature: (f, layer) => {
              if (f.properties) {
                layer.bindPopup(this.createErrorPopupContent(f.properties, type));
              }
            }
          }).addTo(this.highlightLayer);
        } catch (e) {
          console.error(`Error rendering ${type} feature:`, e);
        }
      });
    });

    this.fitBoundsToErrors();
  }

  private getStyleForType(type: ErrorType): L.PathOptions {
    const colorMap: Record<ErrorType, string> = {
      'null_geometries': '#ff0000',
      'invalid_features': '#ff9900',
      'self_intersecting_features': '#9900ff'
    };
    return {
      color: colorMap[type],
      weight: 3,
      opacity: 1,
      fillColor: colorMap[type],
      fillOpacity: 0.5
    };
  }

  private fitBoundsToErrors() {
    setTimeout(() => {
      if (this.highlightLayer.getLayers().length > 0) {
        const bounds = (this.highlightLayer as L.LayerGroup<any> & { getBounds: () => L.LatLngBounds }).getBounds();
        if (bounds.isValid()) {
          this.map?.fitBounds(bounds.pad(0.5));
        }
      }
    }, 100);
  }

  clearHighlights() {
    this.highlightLayer.clearLayers();
  }

  private createPopupContent(properties: any): string {
    let content = `<div style="max-width: 300px; padding: 8px;">`;
    
    if (properties.name) {
      content += `<h3 style="margin: 0 0 8px 0; font-size: 16px; border-bottom: 1px solid #eee; padding-bottom: 4px;">${this.escapeHtml(properties.name)}</h3>`;
    }

    for (const [key, value] of Object.entries(properties)) {
      if (key !== 'name' && value) {
        content += `
          <div style="margin-bottom: 4px; font-size: 14px;">
            <strong style="color: #555;">${this.escapeHtml(key)}:</strong> 
            <span>${this.escapeHtml(String(value))}</span>
          </div>`;
      }
    }

    content += `</div>`;
    return content;
  }

  private createErrorPopupContent(properties: any, errorType: string): string {
    let content = `<div style="max-width: 300px; padding: 8px;">`;
    content += `<h3 style="margin: 0 0 8px 0; font-size: 16px; color: #d32f2f; border-bottom: 1px solid #eee; padding-bottom: 4px;">`;
    content += `${this.formatErrorType(errorType)}</h3>`;
    
    if (properties.validity_reason) {
      content += `<p style="margin: 0 0 8px 0; font-size: 14px;"><strong>Reason:</strong> ${this.escapeHtml(properties.validity_reason)}</p>`;
    }
    
    if (properties.id) {
      content += `<p style="margin: 0 0 8px 0; font-size: 14px;"><strong>Feature ID:</strong> ${this.escapeHtml(String(properties.id))}</p>`;
    }
    
    content += `</div>`;
    return content;
  }

  private formatErrorType(errorType: string): string {
    return errorType
      .split('_')
      .map(word => word.charAt(0).toUpperCase() + word.slice(1))
      .join(' ');
  }

  private escapeHtml(unsafe: string): string {
    return unsafe
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');
  }
}