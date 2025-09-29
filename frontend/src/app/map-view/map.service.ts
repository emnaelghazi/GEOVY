import { Injectable } from '@angular/core';
import { BehaviorSubject } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class MapService {
  private geoJSONSource = new BehaviorSubject<any>(null);
  geoJSON$ = this.geoJSONSource.asObservable();

  setGeoJSON(data: any) {
    this.geoJSONSource.next(data);
  }
}
